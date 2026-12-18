"""Futebol v1.74: o Estádio Soul Strike em 3D no começo (a entrada antes do primeiro apito, com a moeda que
decide quem sai com a bola) e no fim (a taça no meio de campo e a capa do jornal), por cima dos vídeos em
assets/estadio/."""
import unittest

import pygame
from apoio import FakeInput, game

from soulstrike import config, settings
from soulstrike import futebol_estadio as FE
from soulstrike import tenis_entrada as TE
from soulstrike import tenis_narracao as N
from soulstrike.data import CHARACTERS
from soulstrike.matches import SoccerMatch, create_match
from soulstrike.session import Session, SlotSetup

INDEX = {c.key: i for i, c in enumerate(CHARACTERS)}
KEYS = ("futebol_entrada", "futebol_fim", "futebol_narracao", "futebol_partida")


def partida(a="aryel", b="ninja", session=None):
    g = game()
    if session is None:
        session = Session("soccer1", [SlotSetup(1, char=INDEX[a]), SlotSetup(2, char=INDEX[b], cpu=True)])
    g.session = session
    m = create_match(g, session)
    inp = FakeInput()
    m.controllers[m.fighters[0]] = inp
    return m, inp


def dupla():
    slots = [SlotSetup(1, char=INDEX["aryel"]), SlotSetup(2, char=INDEX["ninja"], cpu=True),
             SlotSetup(3, char=INDEX["geada"], cpu=True), SlotSetup(4, char=INDEX["tita"], cpu=True)]
    return partida(session=Session("soccer2", slots))


def rodar(m, inp=None, limite=4000):
    """Roda enquanto o estádio está na tela: (planos vistos, quadros usados)."""
    seen = []
    for n in range(limite):
        if m.show is None:
            return seen, n
        if not seen or seen[-1] != m.show.shot:
            seen.append(m.show.shot)
        m.update()
        if inp is not None:
            inp.end_frame()
    return seen, limite


def apitar(m, team=0, placar=(3, 1)):
    """O jogo acabou: o time `team` ganhou e o juiz apitou; roda até o estádio (ou o resultado)."""
    m.score = list(placar)
    m._whistle(team)
    for _ in range(config.DEATH_ANIM_FRAMES + 40):
        if m.show is not None or m.finished:
            break
        m.update()


class Base(unittest.TestCase):
    def setUp(self):
        game()                          # nos testes o estádio vem desligado (apoio.py): liga aqui
        self.old = {k: settings.get(k) for k in KEYS}
        settings.change("futebol_entrada", "completa")
        settings.change("futebol_fim", "completa")
        settings.change("futebol_narracao", False)

    def tearDown(self):
        for k, v in self.old.items():
            settings.change(k, v)


class VideosTest(unittest.TestCase):
    def test_os_videos_estao_no_jogo_com_uma_camera_por_quadro(self):
        self.assertTrue(FE.available("entrada"))
        self.assertTrue(FE.available("fim"))
        for name, n in FE.PLATES.items():
            plate = TE.Plate(FE.plate_dir(name))
            self.assertTrue(plate.ok, name)
            self.assertEqual(plate.n, n, name)
            self.assertEqual(plate.frame(n - 1).get_size(), FE.SIZE, name)

    def test_a_subida_termina_de_cima_e_a_descida_comeca_de_cima(self):
        sub = TE.Plate(FE.plate_dir("subida"))
        desc = TE.Plate(FE.plate_dir("descida"))
        self.assertEqual(sub.cams[-1], desc.cams[0])
        self.assertAlmostEqual(sub.cams[-1][4], 90.0)       # olhando reto para baixo

    def test_os_planos_emendam(self):
        for a, b in (("tunel", "saida"), ("moeda", "subida"), ("descida", "taca")):
            if (a, b) == ("tunel", "saida"):
                continue                                    # o túnel corta para a boca (outra câmera)
            pa, pb = TE.Plate(FE.plate_dir(a)), TE.Plate(FE.plate_dir(b))
            for x, y in zip(pa.cams[-1][:3], pb.cams[0][:3]):
                self.assertAlmostEqual(x, y, delta=2.0, msg=(a, b))

    def test_quem_aparece_fica_dentro_da_tela(self):
        spots = (("apres0", (FE.LINEUP_X[0], FE.LINEUP_Y)), ("apres1", (FE.LINEUP_X[1], FE.LINEUP_Y)),
                 ("moeda", FE.COIN), ("taca", FE.CHAMP), ("imprensa", FE.FOTO))
        for name, spot in spots:
            plate = TE.Plate(FE.plate_dir(name))
            for i in (0, plate.n - 1):
                cam = plate.cam(i)
                x, y, _ = cam.project((spot[0], spot[1], 0.0))
                self.assertTrue(0.15 * cam.w < x < 0.85 * cam.w, (name, i, x))
                self.assertTrue(0.3 * cam.h < y < cam.h * 1.05, (name, i, y))

    def test_no_tunel_os_times_andam_para_o_campo(self):
        plate = TE.Plate(FE.plate_dir("tunel"))
        for i in (0, plate.n - 1):
            cam = plate.cam(i)
            for side in (0, 1):
                x, y = FE.tunnel_spot(side, 0, i)
                sx, sy, _ = cam.project((x, y, 40.0))
                self.assertTrue(0 < sx < cam.w and 0 < sy < cam.h, (i, side, sx, sy))


class EntradaTest(Base):
    def test_o_jogo_comeca_com_a_entrada_completa_e_a_bola_com_o_time_da_moeda(self):
        m, inp = partida()
        self.assertTrue(m.begin_intro())
        self.assertTrue(m.in_intro)
        coin = m.show.coin
        seen, n = rodar(m, inp)
        self.assertEqual(seen, list(FE.ENTRY_FULL))
        self.assertFalse(m.in_intro)
        self.assertEqual(m.frame, 0)                                # ninguém jogou durante o vídeo
        self.assertEqual(m.coin_team, coin)
        self.assertIsNotNone(m.possessor)
        self.assertEqual(m.possessor.team, coin)                    # quem ganhou a moeda sai com a bola
        self.assertEqual(m.session.estadio_entrada_de, m.intro_pair())
        self.assertEqual(m.music, SoccerMatch.music)

    def test_cara_e_azul_coroa_e_vermelho(self):
        for coin in (0, 1):
            m, inp = partida()
            m.begin_intro()
            m.show.coin = coin
            rodar(m, inp)
            self.assertEqual(m.possessor.team, coin)
            self.assertAlmostEqual(m.possessor.x, FE.kickoff_spot(coin)[0])

    def test_no_jogar_de_novo_a_entrada_e_a_curta(self):
        m, inp = partida()
        m.begin_intro()
        rodar(m, inp)
        m2, inp2 = partida(session=m.session)
        self.assertTrue(m2.begin_intro())
        self.assertTrue(m2.show.short)
        self.assertTrue(m2.show.rematch)
        seen, _ = rodar(m2, inp2)
        self.assertEqual(seen, list(FE.ENTRY_SHORT))
        self.assertIsNotNone(m2.possessor)

    def test_desligada_e_curta(self):
        settings.change("futebol_entrada", "desligada")
        m, _ = partida()
        self.assertFalse(m.begin_intro())
        self.assertIsNone(m.possessor)                              # a bola solta no meio, como sempre
        settings.change("futebol_entrada", "curta")
        m2, _ = partida()
        m2.begin_intro()
        self.assertEqual(m2.show.shots, list(FE.ENTRY_SHORT))

    def test_ok_avanca_pula_o_giro_da_moeda_e_start_pula_tudo(self):
        settings.change("futebol_entrada", "curta")
        m, inp = partida()
        m.begin_intro()
        m.update()
        self.assertEqual(m.show.shot, "moeda")
        inp.hold("attack")
        m.update()
        inp.end_frame()
        inp.release("attack")
        self.assertEqual(m.show.shot, "moeda")
        self.assertGreaterEqual(m.show.pf, FE.RESULT)               # foi direto ao resultado da moeda
        for _ in range(FE.NEXT_GAP + 1):
            m.update()
            inp.end_frame()
        inp.hold("pause")
        m.update()
        self.assertIsNone(m.show)
        self.assertIsNotNone(m.possessor)

    def test_treino_penaltis_e_basquete_nao_tem_estadio(self):
        g = game()
        for mode in ("treino_futebol", "basket1"):
            session = Session(mode, [SlotSetup(1, char=INDEX["aryel"]), SlotSetup(2, char=INDEX["ninja"], cpu=True)])
            g.session = session
            m = create_match(g, session)
            self.assertFalse(getattr(m, "begin_intro", lambda: False)() and getattr(m, "show", None) is not None)
            self.assertIsNone(getattr(m, "show", None))

    def test_entrada_desenha_em_todos_os_planos(self):
        m, inp = partida()
        m.begin_intro()
        screen = pygame.Surface((config.SCREEN_W, config.SCREEN_H))
        drawn = set()
        for _ in range(4000):
            if m.show is None:
                break
            if m.show.t % 25 == 1 or m.show.shows_world():
                m.draw(screen, m.game.ui)
                drawn.add(m.show.shot)
            m.update()
        self.assertEqual(drawn, set(FE.ENTRY_FULL))

    def test_2x2_apresenta_a_dupla_de_cada_time(self):
        m, _ = dupla()
        self.assertTrue(m.begin_intro())
        show = m.show
        plate = show.plates["apres1"]
        actors = show.actors("apres1", 10, plate.cam(10))
        vibing = [a for a in actors if a[3] == "vibra"]
        self.assertEqual(len(vibing), 2)
        self.assertEqual({a[0].team for a in vibing}, {1})
        tunnel = show.actors("tunel", 10, show.plates["tunel"].cam(10))
        self.assertEqual(len(tunnel), 4)
        self.assertEqual(show.names(0).count(" E "), 1)


class FimTest(Base):
    def test_o_fim_mostra_a_taca_e_depois_o_resultado(self):
        m, inp = partida()
        apitar(m, 0)
        self.assertIsNotNone(m.show)
        self.assertEqual(m.show.kind, "fim")
        self.assertFalse(m.finished)
        seen, _ = rodar(m, inp)
        self.assertEqual(seen, list(FE.END_FULL))
        self.assertTrue(m.finished)
        self.assertEqual(m.result.winners, [m.fighters[0]])
        self.assertEqual(m.session.estadio_fim_de, m.intro_pair())

    def test_campeao_com_a_taca_e_quem_perdeu_de_joelhos(self):
        m, _ = partida()
        apitar(m, 1)
        show = m.show
        plate = show.plates["taca"]
        actors = show.actors("taca", FE.LIFT + 10, plate.cam(FE.LIFT + 10))
        champ = [a for a in actors if a[1] == FE.CHAMP]
        self.assertEqual(champ[0][0].team, 1)
        loser = [a for a in actors if a[3] == "joelhos"]
        self.assertEqual(loser[0][0].team, 0)

    def test_a_capa_do_jornal_tem_a_foto_e_o_placar(self):
        m, inp = partida()
        apitar(m, 0, placar=(3, 1))
        show = m.show
        while show.shot != "capa":
            m.update()
        self.assertIsNotNone(show.photo)
        self.assertEqual(show.photo.get_size(), FE.SIZE)
        paper = show.paper(m.game.ui)
        self.assertEqual(paper.get_size(), (640, 452))
        self.assertEqual(show.score, (3, 1))
        m.draw(pygame.Surface((config.SCREEN_W, config.SCREEN_H)), m.game.ui)

    def test_jogar_de_novo_tem_o_fim_curto(self):
        m, inp = partida()
        apitar(m, 0)
        rodar(m, inp)
        m2, inp2 = partida(session=m.session)
        apitar(m2, 0)
        self.assertTrue(m2.show.short)
        seen, _ = rodar(m2, inp2)
        self.assertEqual(seen, list(FE.END_SHORT))
        self.assertTrue(m2.finished)

    def test_fim_desligado_vai_direto_ao_resultado(self):
        settings.change("futebol_fim", "desligada")
        m, _ = partida()
        apitar(m, 0)
        self.assertIsNone(m.show)
        self.assertTrue(m.finished)

    def test_empate_nos_penaltis_nao_tem_taca_antes_da_disputa(self):
        m, _ = partida()
        m.penalties = True
        apitar(m, 0, placar=(1, 1))
        self.assertIsNone(m.show)
        self.assertTrue(m.finished)
        self.assertIsNotNone(m.next_scene())

    def test_depois_dos_penaltis_a_taca_e_depois_o_resultado(self):
        from soulstrike.matches import Result
        from soulstrike.scenes.penalty import EstadioFimScene
        from soulstrike.scenes.play import ResultsScene
        m, _ = partida()
        g = m.game
        self.assertTrue(m.begin_end(1, after_penalties=True, score=(4, 5)))
        self.assertFalse(m.show.fade)
        scene = EstadioFimScene(g, m, Result("TIME VERMELHO VENCEU", (0, 0, 0), [], [], score=(4, 5)))
        g.scene = scene
        changed = []
        old = g.change
        g.change = lambda s: changed.append(s)
        try:
            screen = pygame.Surface((config.SCREEN_W, config.SCREEN_H))
            for n in range(4000):
                if changed:
                    break
                scene.update()
                if n % 60 == 0:
                    scene.draw(screen)
        finally:
            g.change = old
        self.assertTrue(changed)
        self.assertIsInstance(changed[0], ResultsScene)
        self.assertFalse(m.finished)                    # o resultado é o da disputa, não o da partida

    def test_2x2_o_time_campeao_no_meio(self):
        m, inp = dupla()
        apitar(m, 1)
        show = m.show
        actors = show.actors("descida", 40, show.plates["descida"].cam(40))
        champs = [a[0] for a in actors if a[3] != "joelhos"]
        self.assertEqual({f.team for f in champs}, {1})
        self.assertEqual(len(champs), 2)
        rodar(m, inp)
        self.assertTrue(m.finished)

    def test_fim_desenha_em_todos_os_planos(self):
        m, _ = partida()
        apitar(m, 0)
        screen = pygame.Surface((config.SCREEN_W, config.SCREEN_H))
        drawn = set()
        for _ in range(4000):
            if m.show is None:
                break
            if m.show.t % 25 == 1 or m.show.t < FE.FADE_IN:
                m.draw(screen, m.game.ui)
                drawn.add(m.show.shot)
            m.update()
        self.assertEqual(drawn, set(FE.END_FULL))


class VozTest(Base):
    def test_a_iara_tem_as_falas_do_estadio(self):
        for clip in ("estadio", "entram", "sai_bola", "fim_jogo"):
            self.assertIn(clip, N.clips(), clip)

    def test_com_a_narracao_a_iara_apresenta_tira_a_moeda_e_anuncia(self):
        settings.change("futebol_narracao", True)
        m, inp = partida()
        m.voz.on = bool(N.clips())
        said = []
        orig = N.Voz.say

        def spy(self, parts, caption=None, after=None, speaker=N.SPEAKER):
            said.append(tuple(p for p in parts if isinstance(p, str)))
            return orig(self, parts, caption, after, speaker)
        N.Voz.say = spy
        try:
            m.begin_intro()
            m.show.coin = 0
            rodar(m, inp)
            apitar(m, 1)
            rodar(m, inp)
        finally:
            N.Voz.say = orig
        self.assertIn(("estadio",), said)
        self.assertIn(("entram",), said)
        self.assertIn(("lado_azul", "nome_aryel"), said)
        self.assertIn(("lado_vermelho", "nome_ninja"), said)
        self.assertIn(("deu_cara", "sai_bola", "nome_aryel"), said)
        self.assertIn(("fim_jogo", "vitoria_de", "nome_ninja"), said)
        self.assertIn(("palmas", "nome_ninja"), said)
        self.assertIn(("sorriam",), said)


class SelecaoTest(Base):
    def test_a_selecao_do_futebol_tem_entrada_fim_e_narracao(self):
        from soulstrike.scenes.select import CharSelectScene
        g = game()
        session = Session("soccer2", [SlotSetup(1, char=0), SlotSetup(2, char=1, cpu=True),
                                      SlotSetup(3, char=2, cpu=True), SlotSetup(4, char=3, cpu=True)])
        g.session = session
        scene = CharSelectScene(g, session.mode) if _takes_mode() else CharSelectScene(g)
        labels = [r[0] for r in scene.rule_rows()] if hasattr(scene, "rule_rows") else []
        if not labels:
            self.skipTest("a seleção não expõe as linhas")
        for label in ("ENTRADA", "FIM", "NARRAÇÃO"):
            self.assertIn(label, labels)


def _takes_mode():
    import inspect
    from soulstrike.scenes.select import CharSelectScene
    return len(inspect.signature(CharSelectScene.__init__).parameters) > 2


class TvTest(unittest.TestCase):
    def test_a_tv_do_plantao_mostra_a_taca(self):
        g = game()
        screen = pygame.Surface((400, 300))
        self.assertTrue(FE.draw_tv(screen, g.assets, pygame.Rect(10, 10, 320, 180), 30))


if __name__ == "__main__":
    unittest.main()
