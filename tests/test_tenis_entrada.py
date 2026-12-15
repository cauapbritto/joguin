"""Tênis v1.70: a entrada em quadra (vestiário, túnel, apresentação, a moeda da IARA e a subida da
câmera), por cima dos vídeos do estádio em assets/entrada/."""
import unittest
from unittest import mock

import pygame
from apoio import FakeInput, game

from soulstrike import settings
from soulstrike import tenis as T
from soulstrike import tenis_entrada as TE
from soulstrike.data import CHARACTERS
from soulstrike.net.remote import hub
from soulstrike.session import Session, SlotSetup

INDEX = {c.key: i for i, c in enumerate(CHARACTERS)}


def partida(a="velocista", b="geada", quadra="quadra_saibro", session=None):
    """1 x 1 com o P1 num controle falso e a CPU do outro lado (a entrada ainda não começou)."""
    g = game()
    if session is None:
        session = Session("tenis1", [SlotSetup(1, char=INDEX[a]), SlotSetup(2, char=INDEX[b], cpu=True)])
        session.map_key = quadra
    g.session = session
    match = T.TennisMatch(g, session)
    inp = FakeInput()
    match.controllers[match.side_player(0)] = inp
    return match, inp


def ate_o_fim(match, inp=None, limite=2400):
    """Roda a entrada até o 1º saque (quadros do jogo usados)."""
    for n in range(limite):
        if match.entrada is None:
            return n
        match.update()
        if inp is not None:
            inp.end_frame()
    return limite


class VideosTest(unittest.TestCase):
    def test_os_videos_das_tres_quadras_estao_no_jogo(self):
        for court in TE.COURTS:
            self.assertTrue(TE.available(court), court)
            for name in TE.PLATES:
                plate = TE.Plate(TE.plate_dir(name, court))
                self.assertEqual(plate.n, TE.PLATES[name], (court, name))
                img = plate.frame(plate.n - 1)
                self.assertEqual(img.get_size(), TE.SIZE)

    def test_o_fim_do_drone_bate_com_a_camera_do_jogo(self):
        """No último quadro da subida, a quadra do vídeo fica exatamente onde o jogo a desenha."""
        m, _ = partida()
        m.hold_top_camera()
        screen = pygame.Surface((960, 540))
        view = m.camera.begin()
        m.camera.end(view, screen)
        for court in TE.COURTS:
            cam = TE.Plate(TE.plate_dir("drone", court)).cam(TE.DRONE_END - 1)
            for p in ((T.TCourt.LEFT, T.TCourt.MID_Y - T.TCourt.HALF), (T.TCourt.RIGHT, T.TCourt.MID_Y + T.TCourt.HALF),
                      (T.TCourt.NET_X, T.TCourt.MID_Y), TE.NET_SPOTS[0], TE.NET_SPOTS[1]):
                gx, gy = m.camera.to_screen(*p)
                vx, vy, _ = cam.project((p[0], p[1], 0.0))
                self.assertAlmostEqual(gx, vx, delta=1.5, msg=(court, p))
                self.assertAlmostEqual(gy, vy, delta=1.5, msg=(court, p))

    def test_projecao_e_direcao_do_desenho(self):
        cam = TE.Cam(900, 1400, 300, -90, 30, fov=60)
        x, y, depth = cam.project((900, 600, 0))
        self.assertAlmostEqual(x, 480, delta=0.5)
        self.assertGreater(depth, 0)
        self.assertIsNone(cam.project((900, 2000, 0)))           # atrás da câmera
        self.assertEqual(TE.sprite_dir(cam, (0, -1)), "costas")  # andando para longe da câmera
        self.assertEqual(TE.sprite_dir(cam, (0, 1)), "frente")
        self.assertEqual(TE.sprite_dir(cam, (1, 0)), "direita")


class EntradaTest(unittest.TestCase):
    def setUp(self):
        self.old = settings.get("tenis_entrada")

    def tearDown(self):
        settings.change("tenis_entrada", self.old)

    def test_completa_e_a_moeda_decide_quem_saca(self):
        for server in (0, 1):
            m, inp = partida()
            self.assertTrue(m.begin_intro("completa", server=server))
            self.assertEqual(m.entrada.shots, list(TE.SHOTS_FULL))
            self.assertEqual(m.state, "entrada")
            self.assertIsNone(m.music)                           # a música entra na subida
            seen = set()
            for _ in range(2400):
                if m.entrada is None:
                    break
                seen.add(m.entrada.shot)
                m.update()
            self.assertIsNone(m.entrada)
            self.assertEqual(seen, set(TE.SHOTS_FULL))
            self.assertEqual(m.placar.server, server)
            self.assertEqual(m.placar.tb_first, server)
            self.assertEqual(m.state, "saque")
            self.assertEqual(m.banner[0], "TEMPO!")
            self.assertIn(m.side_player(server).stats.name.upper(), m.banner[1])
            self.assertEqual(m.music, "futebol")
            srv = m.server
            sx, sy = m._serve_spot()[0]
            self.assertEqual((srv.x, srv.y), (sx, sy))           # no lugar do saque, pronto

    def test_moeda_sorteia_os_dois_lados(self):
        import random
        m, _ = partida()
        sides = {TE.Entrada(m, short=True, rng=random.Random(seed)).server for seed in range(16)}
        self.assertEqual(sides, {0, 1})

    def test_revanche_da_mesma_dupla_e_curta(self):
        m, inp = partida()
        self.assertTrue(m.begin_intro("completa"))
        m.skip_intro()
        self.assertEqual(m.session.entrada_de, m.intro_pair())
        again, _ = partida(session=m.session)                    # REVANCHE: a mesma sessão
        self.assertTrue(again.begin_intro("completa"))
        self.assertEqual(again.entrada.shots, list(TE.SHOTS_SHORT))
        other, _ = partida(b="pirata", session=None)
        other.session.entrada_de = m.session.entrada_de          # trocou de personagem: completa de novo
        self.assertTrue(other.begin_intro("completa"))
        self.assertEqual(other.entrada.shots, list(TE.SHOTS_FULL))

    def test_curta_e_desligada(self):
        m, _ = partida()
        self.assertTrue(m.begin_intro("curta"))
        self.assertEqual(m.entrada.shots, ["moeda", "subida", "posicoes"])
        m, _ = partida()
        self.assertFalse(m.begin_intro("desligada"))
        self.assertIsNone(m.entrada)
        self.assertEqual(m.placar.server, 0)                     # como antes: o P1 saca
        self.assertEqual(m.state, "saque")
        settings.change("tenis_entrada", "desligada")
        m, _ = partida()
        self.assertFalse(m.begin_intro())

    def test_sem_os_videos_nao_tem_entrada(self):
        m, _ = partida()
        with mock.patch.object(TE, "DIR", TE.DIR / "nao_existe"):
            self.assertFalse(TE.available("quadra_saibro", short=True))
            self.assertFalse(m.begin_intro("completa"))
        self.assertIsNone(m.entrada)
        self.assertEqual(m.state, "saque")

    def test_start_pula_e_a_iara_avisa_a_moeda(self):
        m, inp = partida()
        m.begin_intro("completa", server=1)
        m.update()
        inp.tap("pause")
        m.update()
        self.assertIsNone(m.entrada)
        self.assertEqual(m.state, "saque")
        self.assertEqual(m.placar.server, 1)
        self.assertTrue(m.call and "COROA" in m.call[0])
        self.assertIs(m.ball.held_by, m.server)

    def test_ok_avanca_um_plano_por_vez(self):
        m, inp = partida()
        m.begin_intro("completa", server=0)
        m.update()
        self.assertEqual(m.entrada.shot, "vestiario")
        inp.tap("attack")
        m.update()
        inp.end_frame()
        self.assertEqual(m.entrada.shot, "drone")
        inp.tap("confirm")                       # o mesmo aperto chegando de novo não pula dois planos
        m.update()
        inp.end_frame()
        self.assertEqual(m.entrada.shot, "drone")
        for _ in range(TE.NEXT_GAP):
            m.update()
        while m.entrada.shot != "moeda":
            inp.tap("attack")
            m.update()
            inp.end_frame()
            for _ in range(TE.NEXT_GAP):
                m.update()
        self.assertLess(m.entrada.pf, TE.RESULT)
        inp.tap("attack")                        # na moeda: o primeiro OK mostra o resultado
        m.update()
        inp.end_frame()
        self.assertEqual(m.entrada.shot, "moeda")
        self.assertGreaterEqual(m.entrada.pf, TE.RESULT)

    def test_desenha_todos_os_planos_nas_tres_quadras(self):
        g = game()
        screen = pygame.Surface((960, 540))
        for court, (a, b) in zip(TE.COURTS, (("velocista", "geada"), ("aryel_corrompido", "tita"),
                                            ("ninja", "pirata"))):
            m, _ = partida(a, b, court)
            m.begin_intro("completa")
            e = m.entrada
            for shot in TE.SHOTS_FULL:
                e._go(TE.SHOTS_FULL.index(shot))
                for t in (1, e.length(shot) // 2, e.length(shot) - 1):
                    e.t = t
                    screen.fill((255, 0, 255))
                    m.draw(screen, g.ui)
                    self.assertNotEqual(screen.get_at((480, 270))[:3], (255, 0, 255), (court, shot, t))

    def test_tenistas_aparecem_por_cima_do_video(self):
        """O desenho com os dois é diferente do vídeo sozinho onde eles estão."""
        g = game()
        m, _ = partida()
        m.begin_intro("completa")
        e = m.entrada
        e._go(TE.SHOTS_FULL.index("moeda"))
        e.t = 4
        plate = e.plates["moeda"]
        cam = plate.cam(int(e.pf))
        screen = pygame.Surface((960, 540))
        m.draw(screen, g.ui)
        bare = plate.frame(int(e.pf))
        for side in (0, 1):
            x, y = TE.NET_SPOTS[side]
            sx, sy, _ = cam.project((x, y, TE.BODY * 0.5))
            self.assertNotEqual(screen.get_at((round(sx), round(sy)))[:3], bare.get_at((round(sx), round(sy)))[:3])

    def test_celular_mostra_entrando_na_quadra(self):
        m, inp = partida()
        m.begin_intro("completa")
        m.update()
        self.assertEqual(hub._phase, "story")
        self.assertEqual(hub._banner, "ENTRANDO NA QUADRA")
        m.skip_intro()
        self.assertEqual(hub._phase, "playing")

    def test_a_cena_da_partida_pula_com_esc(self):
        from soulstrike.scenes.play import PlayScene
        g = game()
        settings.change("tenis_entrada", "completa")
        m, _ = partida()
        g.session = m.session
        scene = PlayScene(g, m)
        self.assertTrue(scene.had_intro)
        self.assertIsNone(scene.music)
        scene.update()
        self.assertTrue(m.in_intro)
        scene.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode=""))
        self.assertFalse(m.in_intro)
        self.assertFalse(scene.paused)                       # ESC na entrada pula, não pausa
        scene.update()
        self.assertEqual(scene.music, "futebol")

    def test_regra_entrada_nas_opcoes(self):
        keys = [row[0] for row in T.rules_rows(None)]
        self.assertIn("tenis_entrada", keys)
        self.assertNotIn("tenis_entrada", [row[0] for row in T.rules_rows(None, in_match=True)])
        self.assertEqual(settings.DEFAULTS["tenis_entrada"], "completa")

    def test_novidades_e_tv(self):
        from soulstrike import __version__
        from soulstrike.novidades import NEWS
        from soulstrike.scenes import plantao
        self.assertEqual(__version__, "1.70.0")
        self.assertEqual(NEWS["1.70.0"][0]["tv"], "tenis_entrada")
        g = game()
        screen = pygame.Surface((960, 540))
        rect = pygame.Rect(100, 60, 560, 320)
        for t in (0, 60, 200):
            plantao.FOOTAGE["tenis_entrada"](screen, g.ui, rect, t)
        self.assertTrue(TE.draw_tv(screen, g.assets, rect, 90))


if __name__ == "__main__":
    unittest.main()
