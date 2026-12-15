"""Duelo v1.73: o Coliseu das Almas em 3D no começo (a entrada antes do ROUND 1) e no fim (o campeão no
meio da arena), por cima dos vídeos em assets/coliseu/."""
import unittest

import pygame
from apoio import FakeInput, game

from soulstrike import config, settings
from soulstrike import duelo_coliseu as DC
from soulstrike import tenis_entrada as TE
from soulstrike import tenis_narracao as N
from soulstrike.data import CHARACTERS
from soulstrike.matches import BattleMatch, TeamBattleMatch, create_match
from soulstrike.session import Session, SlotSetup

INDEX = {c.key: i for i, c in enumerate(CHARACTERS)}
KEYS = ("duelo_entrada", "duelo_fim", "duelo_narracao", "armas_por_round")


def duelo(a="aryel", b="ninja", mapa="coliseu", mode="cpu", session=None):
    g = game()
    if session is None:
        session = Session(mode, [SlotSetup(1, char=INDEX[a]), SlotSetup(2, char=INDEX[b], cpu=True)])
        session.map_key = mapa
    g.session = session
    m = create_match(g, session)
    inp = FakeInput()
    m.controllers[m.fighters[0]] = inp
    return m, inp


def dupla(mapa="calabouco"):
    g = game()
    slots = [SlotSetup(1, char=INDEX["aryel"]), SlotSetup(2, char=INDEX["ninja"], cpu=True),
             SlotSetup(3, char=INDEX["geada"], cpu=True), SlotSetup(4, char=INDEX["tita"], cpu=True)]
    session = Session("duel2", slots)
    session.map_key = mapa
    return duelo(session=session)


def rodar(m, inp=None, limite=3000):
    """Roda enquanto o Coliseu está na tela: (planos vistos, quadros usados)."""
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


def decidir(m, champion_index=0):
    """O duelo acabou de ser decidido: o lado `champion_index` ganhou 2 rounds."""
    sides = m.sides()
    m.wins[sides[champion_index]] = config.ROUNDS_TO_WIN
    m.rounds_played = 2
    m._next_round()


class Base(unittest.TestCase):
    def setUp(self):
        game()                          # nos testes o Coliseu vem desligado (apoio.py): liga aqui
        self.old = {k: settings.get(k) for k in KEYS}
        settings.change("duelo_entrada", "completa")
        settings.change("duelo_fim", "completa")
        settings.change("duelo_narracao", False)
        settings.change("armas_por_round", False)

    def tearDown(self):
        for k, v in self.old.items():
            settings.change(k, v)


class VideosTest(unittest.TestCase):
    def test_os_videos_estao_no_jogo_com_uma_camera_por_quadro(self):
        self.assertTrue(DC.available("entrada"))
        self.assertTrue(DC.available("fim"))
        for name, n in DC.PLATES.items():
            plate = TE.Plate(DC.plate_dir(name))
            self.assertTrue(plate.ok, name)
            self.assertEqual(plate.n, n, name)
            img = plate.frame(n - 1)
            self.assertEqual(img.get_size(), DC.SIZE, name)

    def test_a_subida_termina_de_cima_e_a_descida_comeca_de_cima(self):
        sub = TE.Plate(DC.plate_dir("subida"))
        desc = TE.Plate(DC.plate_dir("descida"))
        self.assertEqual(sub.cams[-1], desc.cams[0])
        self.assertAlmostEqual(sub.cams[-1][4], 90.0)       # olhando reto para baixo

    def test_a_descida_emenda_na_volta(self):
        desc = TE.Plate(DC.plate_dir("descida"))
        volta = TE.Plate(DC.plate_dir("volta"))
        for a, b in zip(desc.cams[-1], volta.cams[0]):
            self.assertAlmostEqual(a, b, delta=1.0)

    def test_os_lutadores_aparecem_no_meio_da_tela_na_apresentacao_e_na_volta(self):
        for name, spot in (("apres0", DC.SPOTS[0]), ("apres1", DC.SPOTS[1]), ("volta", DC.CENTER)):
            plate = TE.Plate(DC.plate_dir(name))
            cam = plate.cam(plate.n - 1)
            x, y, _ = cam.project((spot[0], spot[1], 0.0))
            self.assertTrue(0.15 * cam.w < x < 0.85 * cam.w, (name, x))
            self.assertTrue(0.3 * cam.h < y < cam.h * 1.05, (name, y))


class EntradaTest(Base):
    def test_o_duelo_comeca_com_a_entrada_completa_e_depois_o_round_1(self):
        m, inp = duelo()
        self.assertTrue(m.begin_intro())
        self.assertTrue(m.in_intro)
        seen, n = rodar(m, inp)
        self.assertEqual(seen, list(DC.ENTRY_FULL))
        self.assertFalse(m.in_intro)
        self.assertEqual(m.round_no, 1)
        self.assertEqual(m.intro, config.ROUND_INTRO_FRAMES)        # o ROUND 1 de sempre começa agora
        self.assertEqual(m.frame, 0)                                # ninguém lutou durante o vídeo
        self.assertEqual(m.session.coliseu_entrada_de, m.intro_pair())

    def test_na_revanche_a_entrada_e_a_curta(self):
        m, inp = duelo()
        m.begin_intro()
        rodar(m, inp)
        m2, inp2 = duelo(session=m.session)
        self.assertTrue(m2.begin_intro())
        self.assertTrue(m2.show.short)
        self.assertTrue(m2.show.rematch)
        seen, _ = rodar(m2, inp2)
        self.assertEqual(seen, list(DC.ENTRY_SHORT))

    def test_outros_lutadores_voltam_a_ver_a_completa(self):
        m, inp = duelo()
        m.begin_intro()
        rodar(m, inp)
        session = m.session
        session.slots[1].char = INDEX["geada"]
        m2, _ = duelo(session=session)
        m2.begin_intro()
        self.assertFalse(m2.show.short)

    def test_desligada_nao_tem_entrada(self):
        settings.change("duelo_entrada", "desligada")
        m, _ = duelo()
        self.assertFalse(m.begin_intro())
        self.assertFalse(m.in_intro)

    def test_curta_sempre(self):
        settings.change("duelo_entrada", "curta")
        m, _ = duelo()
        m.begin_intro()
        self.assertEqual(m.show.shots, list(DC.ENTRY_SHORT))

    def test_start_pula_e_ok_avanca(self):
        m, inp = duelo()
        m.begin_intro()
        m.update()
        inp.hold("attack")
        m.update()
        inp.end_frame()
        inp.release("attack")
        self.assertEqual(m.show.shot, "apres0")
        for _ in range(DC.NEXT_GAP + 1):
            m.update()
            inp.end_frame()
        inp.hold("pause")
        m.update()
        self.assertIsNone(m.show)
        self.assertEqual(m.music, BattleMatch.music)

    def test_treino_e_campanha_nao_tem_coliseu(self):
        g = game()
        session = Session("treino", [SlotSetup(1, char=INDEX["aryel"]), SlotSetup(2, char=INDEX["ninja"], cpu=True)])
        session.map_key = "arena_classica"
        g.session = session
        m = create_match(g, session)
        self.assertFalse(getattr(m, "begin_intro", lambda: False)())

    def test_entrada_desenha_em_todos_os_planos(self):
        m, inp = duelo(mapa="floresta")
        m.begin_intro()
        screen = pygame.Surface((config.SCREEN_W, config.SCREEN_H))
        drawn = set()
        for _ in range(3000):
            if m.show is None:
                break
            if m.show.t % 25 == 1 or m.show.shows_world():
                m.draw(screen, m.game.ui)
                drawn.add(m.show.shot)
            m.update()
        self.assertEqual(drawn, set(DC.ENTRY_FULL))
        self.assertTrue(DC.Show(m, "entrada").portal)       # fora do Coliseu: o clarão do portal

    def test_2x2_desenha_o_coliseu_no_lugar_do_jogo(self):
        m, _ = dupla()
        m.begin_intro()
        m.update()
        calls = []
        m.show.draw = lambda screen, ui: calls.append(m.show.shot)
        m.draw(pygame.Surface((config.SCREEN_W, config.SCREEN_H)), m.game.ui)
        self.assertEqual(calls, ["drone"])

    def test_2x2_apresenta_a_dupla_de_cada_lado(self):
        m, inp = dupla()
        self.assertIsInstance(m, TeamBattleMatch)
        self.assertTrue(m.begin_intro())
        show = m.show
        show._go(1)
        plate = show.plates["apres0"]
        actors = show.actors("apres0", 10, plate.cam(10))
        vibing = [a for a in actors if a[3] == "vibra"]
        self.assertEqual(len(vibing), 2)
        self.assertEqual({a[0].team for a in vibing}, {0})
        self.assertEqual(show.side_name(0).count(" E "), 1)


class FimTest(Base):
    def test_o_fim_mostra_o_campeao_e_depois_o_resultado(self):
        m, inp = duelo()
        decidir(m, 0)
        self.assertIsNotNone(m.show)
        self.assertEqual(m.show.kind, "fim")
        self.assertFalse(m.finished)
        seen, _ = rodar(m, inp)
        self.assertEqual(seen, list(DC.END_FULL))
        self.assertTrue(m.finished)
        self.assertEqual(m.result.winners, [m.fighters[0]])
        self.assertEqual(m.session.coliseu_fim_de, m.intro_pair())

    def test_campeao_no_meio_e_quem_perdeu_de_joelhos(self):
        m, _ = duelo()
        decidir(m, 1)
        show = m.show
        plate = show.plates["volta"]
        actors = show.actors("volta", 20, plate.cam(20))
        champ = [a for a in actors if a[1] == DC.CENTER]
        self.assertEqual(champ[0][0], m.fighters[1])
        loser = [a for a in actors if a[3] == "joelhos"]
        self.assertEqual(loser[0][0], m.fighters[0])

    def test_jogar_de_novo_tem_o_fim_curto(self):
        m, inp = duelo()
        decidir(m, 0)
        rodar(m, inp)
        m2, inp2 = duelo(session=m.session)
        decidir(m2, 0)
        self.assertTrue(m2.show.short)
        seen, _ = rodar(m2, inp2)
        self.assertEqual(seen, list(DC.END_SHORT))
        self.assertTrue(m2.finished)

    def test_empate_e_fim_desligado_vao_direto_ao_resultado(self):
        m, _ = duelo()
        m.rounds_played = config.MAX_ROUNDS
        m._next_round()
        self.assertIsNone(m.show)
        self.assertTrue(m.finished)
        settings.change("duelo_fim", "desligada")
        m2, _ = duelo()
        decidir(m2, 0)
        self.assertIsNone(m2.show)
        self.assertTrue(m2.finished)

    def test_2x2_o_time_campeao_no_meio(self):
        m, inp = dupla()
        decidir(m, 1)
        show = m.show
        plate = show.plates["descida"]
        actors = show.actors("descida", 40, plate.cam(40))
        champs = [a[0] for a in actors if a[3] != "joelhos"]
        self.assertEqual({f.team for f in champs}, {1})
        self.assertEqual(len(champs), 2)
        seen, _ = rodar(m, inp)
        self.assertTrue(m.finished)

    def test_fim_desenha_e_comeca_pelo_jogo(self):
        m, _ = duelo()
        decidir(m, 0)
        screen = pygame.Surface((config.SCREEN_W, config.SCREEN_H))
        for _ in range(DC.FADE_IN + 3):
            m.draw(screen, m.game.ui)
            m.update()


class VozTest(Base):
    def test_a_iara_fala_as_falas_do_coliseu(self):
        for clip in ("coliseu", "que_venca", "fim_duelo", "time_azul", "time_vermelho"):
            self.assertIn(clip, N.clips(), clip)

    def test_com_a_narracao_a_iara_apresenta_e_anuncia(self):
        settings.change("duelo_narracao", True)
        m, inp = duelo()
        said = []
        orig = N.Voz.say

        def spy(self, parts, caption=None, after=None, speaker=N.SPEAKER):
            said.append(tuple(p for p in parts if isinstance(p, str)))
            return orig(self, parts, caption, after, speaker)
        N.Voz.say = spy
        try:
            m.begin_intro()
            rodar(m, inp)
            decidir(m, 0)
            rodar(m, inp)
        finally:
            N.Voz.say = orig
        self.assertIn(("coliseu",), said)
        self.assertIn(("lado_azul", "nome_aryel"), said)
        self.assertIn(("lado_vermelho", "nome_ninja"), said)
        self.assertIn(("que_venca",), said)
        self.assertIn(("fim_duelo", "vitoria_de", "nome_aryel"), said)
        self.assertIn(("palmas", "nome_aryel"), said)


if __name__ == "__main__":
    unittest.main()
