"""Tênis v1.72: a cerimônia do campeão no fim da partida (a descida até quem ganhou, o aperto de mão na
rede, a taça da IARA, a foto com a imprensa e a capa do jornal), por cima dos vídeos em assets/cerimonia/."""
import datetime
import unittest
from unittest import mock

import pygame
from apoio import game
from test_tenis_entrada import partida
from test_tenis_narracao import ouvir

from soulstrike import config, settings
from soulstrike import tenis as T
from soulstrike import tenis_cerimonia as TC
from soulstrike import tenis_entrada as TE
from soulstrike import tenis_narracao as N
from soulstrike.net.remote import hub


def fim(m, side=0):
    """O último ponto acabou: a pausa termina e vem o fim da partida."""
    m.result_side = side
    m.after = "fim"
    m._after_pause()
    return m


def rodar(m, inp=None, limite=4000):
    """Roda até o resultado: (planos vistos em ordem, quadros usados)."""
    seen = []
    for n in range(limite):
        if m.finished:
            return seen, n
        if m.cerimonia is not None and (not seen or seen[-1] != m.cerimonia.shot):
            seen.append(m.cerimonia.shot)
        m.update()
        if inp is not None:
            inp.end_frame()
    return seen, limite


class Base(unittest.TestCase):
    def setUp(self):
        self.old = {k: settings.get(k) for k in ("tenis_cerimonia", "tenis_narracao")}
        settings.change("tenis_cerimonia", "completa")
        settings.change("tenis_narracao", False)

    def tearDown(self):
        for k, v in self.old.items():
            settings.change(k, v)


class VideosTest(unittest.TestCase):
    def test_os_videos_das_tres_quadras_estao_no_jogo(self):
        for court in TE.COURTS:
            for side in (0, 1):
                self.assertTrue(TC.available(court, side), (court, side))
                self.assertTrue(TC.available(court, side, short=True), (court, side))
            for name, n in TC.PLATES.items():
                plate = TE.Plate(TC.plate_dir(name, court))
                self.assertEqual(plate.n, n, (court, name))
                self.assertEqual(plate.frame(n - 1).get_size(), TE.SIZE)

    def test_o_comeco_da_descida_e_a_camera_do_jogo(self):
        """No 1º quadro da descida a quadra do vídeo fica onde o jogo a desenha (a troca não pula)."""
        m, _ = partida()
        m.hold_top_camera()
        screen = pygame.Surface((960, 540))
        view = m.camera.begin()
        m.camera.end(view, screen)
        for court in TE.COURTS:
            for side in (0, 1):
                cam = TE.Plate(TC.plate_dir(f"descida{side}", court)).cam(0)
                for p in ((T.TCourt.LEFT, T.TCourt.MID_Y - T.TCourt.HALF), (T.TCourt.RIGHT, T.TCourt.MID_Y),
                          (T.TCourt.NET_X, T.TCourt.MID_Y)):
                    gx, gy = m.camera.to_screen(*p)
                    vx, vy, _ = cam.project((p[0], p[1], 0.0))
                    self.assertAlmostEqual(gx, vx, delta=1.5, msg=(court, side, p))
                    self.assertAlmostEqual(gy, vy, delta=1.5, msg=(court, side, p))

    def test_a_descida_termina_no_campeao(self):
        """No fim de cada descida o campeão (do lado certo) fica no meio da tela, inteiro."""
        for side in (0, 1):
            cam = TE.Plate(TC.plate_dir(f"descida{side}", "quadra_saibro")).cam(TC.DESCIDA_N - 1)
            x, y = TC.CHAMP_SPOTS[side]
            foot = cam.project((x, y, 0.0))
            head = cam.project((x, y, TE.BODY))
            self.assertTrue(300 < foot[0] < 660, (side, foot))
            self.assertLess(foot[1], 540 - TE.BAR)
            self.assertGreater(head[1], TE.BAR)


class CerimoniaTest(Base):
    def test_completa_e_depois_o_resultado(self):
        m, inp = partida()
        fim(m, 0)
        self.assertIsNotNone(m.cerimonia)
        self.assertTrue(m.in_intro)
        self.assertEqual(m.state, "cerimonia")
        self.assertEqual(m.cerimonia.shots, list(TC.SHOTS_FULL))
        seen, n = rodar(m, inp)
        self.assertEqual(seen, list(TC.SHOTS_FULL))
        self.assertTrue(m.finished)
        self.assertIsNone(m.cerimonia)
        self.assertIn("VENCEU", m.result.title)
        self.assertIn(m.side_player(0), m.result.winners)
        self.assertEqual(m.session.cerimonia_de, m.intro_pair())
        self.assertGreater(n, 15 * config.FPS)                   # sem pular: uns 18 segundos

    def test_jogar_de_novo_e_a_curta(self):
        m, _ = partida()
        fim(m, 0)
        m.skip_intro()
        self.assertTrue(m.finished)
        again, _ = partida(session=m.session)                    # JOGAR DE NOVO: a mesma sessão
        fim(again, 1)
        self.assertEqual(again.cerimonia.shots, list(TC.SHOTS_SHORT))
        seen, n = rodar(again)
        self.assertEqual(seen, ["taca", "capa"])
        self.assertLess(n, 10 * config.FPS)

    def test_curta_e_desligada(self):
        m, _ = partida()
        settings.change("tenis_cerimonia", "curta")
        fim(m, 0)
        self.assertEqual(m.cerimonia.shots, ["taca", "capa"])
        settings.change("tenis_cerimonia", "desligada")
        m, _ = partida()
        fim(m, 0)
        self.assertIsNone(m.cerimonia)                           # o fim de antes
        self.assertEqual(m.ending, 150)
        self.assertEqual(m.banner[0], "FIM DE JOGO")

    def test_sem_os_videos_e_o_fim_de_antes(self):
        m, _ = partida()
        with mock.patch.object(TC, "available", return_value=False):
            fim(m, 0)
        self.assertIsNone(m.cerimonia)
        self.assertEqual(m.ending, 150)

    def test_ok_avanca_e_start_pula(self):
        m, inp = partida()
        fim(m, 0)
        m.update()
        self.assertEqual(m.cerimonia.shot, "descida")
        inp.tap("attack")
        m.update()
        inp.end_frame()
        self.assertEqual(m.cerimonia.shot, "rede")
        inp.tap("attack")                                        # o mesmo aperto não pula dois planos
        m.update()
        inp.end_frame()
        self.assertEqual(m.cerimonia.shot, "rede")
        for _ in range(TC.NEXT_GAP):
            m.update()
        inp.tap("pause")
        m.update()
        inp.end_frame()
        self.assertTrue(m.finished)
        self.assertIsNone(m.cerimonia)

    def test_campeao_do_lado_direito_usa_a_outra_descida(self):
        m, _ = partida()
        fim(m, 1)
        c = m.cerimonia
        self.assertIs(c.champ, m.side_player(1))
        self.assertIn("descida1", c.plates)
        self.assertNotIn("descida0", c.plates)
        self.assertEqual(c.names, ("GEADA", "VELOCISTA"))

    def test_celular_mostra_a_cerimonia(self):
        m, _ = partida()
        fim(m, 0)
        m.update()
        self.assertEqual(hub._phase, "story")
        self.assertEqual(hub._banner, "CERIMÔNIA DO CAMPEÃO")

    def test_placar_e_data_no_jornal(self):
        m, _ = partida()
        m.placar.games = [2, 4]
        fim(m, 1)
        self.assertEqual(m.cerimonia.score, (4, 2))              # o do campeão primeiro
        self.assertEqual(TC.dateline(datetime.date(2026, 12, 15)), "TERÇA, 15 DE DEZEMBRO")
        self.assertEqual(TC.dateline(datetime.date(2027, 3, 7)), "DOMINGO, 7 DE MARÇO")


class VozTest(Base):
    def test_a_iara_fala_em_cada_plano_e_a_taca_sobe_no_nome(self):
        settings.change("tenis_narracao", True)
        m, _ = partida()
        m.voz = N.Voz(m.assets)
        played = ouvir(m.voz)
        fim(m, 0)
        c = m.cerimonia
        tl = c.tl["taca"]
        self.assertEqual(tl["lift"], tl["at"] + TC.speech(["campeao", 0.45, "nome_velocista"]) + 3)
        lifted_at = []
        real_lift = c._lift
        c._lift = lambda: (lifted_at.append(len(played)), real_lift())
        rodar(m)
        self.assertEqual(played, ["fim_partida", "vitoria_de", "nome_velocista", "palmas", "nome_geada",
                                  "campeao", "nome_velocista", "sorriam"])
        self.assertEqual(lifted_at, [7])                         # a taça sobe depois do nome, antes do "sorriam"

    def test_cada_plano_espera_a_fala(self):
        settings.change("tenis_narracao", True)
        m, _ = partida()
        m.voz = N.Voz(m.assets)
        ouvir(m.voz)
        fim(m, 0)
        c = m.cerimonia
        for shot in ("descida", "rede", "taca", "imprensa"):
            self.assertGreaterEqual(c.length(shot), c.tl[shot]["end"] + TC.TAIL - 1, shot)

    def test_sem_narracao_a_legenda_aparece(self):
        g = game()
        m, _ = partida()
        fim(m, 0)
        c = m.cerimonia
        self.assertIsNone(c.voz)
        c.update()
        c._go(TC.SHOTS_FULL.index("rede"))
        c.t = c.tl["rede"]["at"] + 5
        screen = pygame.Surface((960, 540))
        with mock.patch.object(TE.Entrada, "_subtitle") as sub:
            m.draw(screen, g.ui)
        sub.assert_called_once()
        self.assertIn("UMA SALVA DE PALMAS PARA... GEADA!", sub.call_args[0])


class DesenhoTest(Base):
    def test_desenha_todos_os_planos_nas_tres_quadras(self):
        g = game()
        screen = pygame.Surface((960, 540))
        for court, (a, b), side in zip(TE.COURTS, (("velocista", "geada"), ("aryel_corrompido", "tita"),
                                                   ("ninja", "pirata")), (0, 0, 1)):
            m, _ = partida(a, b, court)
            fim(m, side)
            c = m.cerimonia
            c.update()
            for i, shot in enumerate(TC.SHOTS_FULL):
                c._go(i)
                for t in (1, c.length(shot) // 2, c.length(shot) - 1):
                    c.t = t
                    screen.fill((255, 0, 255))
                    m.draw(screen, g.ui)
                    self.assertNotEqual(screen.get_at((480, 270))[:3], (255, 0, 255), (court, shot, t))
            self.assertIsNotNone(c.photo)                        # a foto da capa

    def test_campeao_e_taca_por_cima_do_video(self):
        game()
        m, _ = partida()
        fim(m, 0)
        c = m.cerimonia
        c.update()
        c._go(TC.SHOTS_FULL.index("taca"))
        c.t = c.tl["taca"]["lift"] + 30
        screen = pygame.Surface((960, 540))
        c._draw_scene(screen, "taca", c.t)
        plate, i = c._plate_index("taca", c.t)
        cam = plate.cam(i)
        bare = plate.frame(i)
        z = 1.0 + TC.ZOOM * TC.smooth(c.t / c.length("taca"))
        for pt in ((TC.TACA_SPOT[0], TC.TACA_SPOT[1], TE.BODY * 0.5),           # o campeão
                   (TC.TACA_SPOT[0], TC.TACA_SPOT[1] + 2, TE.BODY * 0.86 + 20)):   # a taça lá no alto
            sx, sy, _ = cam.project(pt)
            zx, zy = 480 + (sx - 480) * z, 270 + (sy - 270) * z             # o zoom lento de TV
            self.assertNotEqual(screen.get_at((round(zx), round(zy)))[:3], bare.get_at((round(sx), round(sy)))[:3])

    def test_comeco_mistura_o_jogo_com_o_video(self):
        g = game()
        m, _ = partida()
        fim(m, 0)
        c = m.cerimonia
        c.update()
        with mock.patch.object(m, "_draw_match", wraps=m._draw_match) as world:
            m.draw(pygame.Surface((960, 540)), g.ui)
            self.assertEqual(world.call_count, 1)                 # o jogo por baixo, sumindo
            c.t = TC.FADE_IN + 1
            m.draw(pygame.Surface((960, 540)), g.ui)
            self.assertEqual(world.call_count, 1)

    def test_corrompido_ganha_sob_vaia_e_fumaca(self):
        g = game()
        m, _ = partida("aryel_corrompido", "tita")
        fim(m, 0)
        c = m.cerimonia
        self.assertTrue(c.bad)
        with mock.patch.object(m.assets, "play") as play:
            c._lift()
        self.assertIn("vaia", [call.args[0] for call in play.call_args_list])
        self.assertTrue(all(p[8] for p in c.parts.ps))           # fumaça roxa, não papel picado
        paper = c._paper(g.ui)
        self.assertEqual(paper.get_size(), (640, 452))


class OpcoesTest(unittest.TestCase):
    def test_regra_cerimonia_nas_opcoes(self):
        rows = {row[0]: row for row in T.rules_rows(None)}
        self.assertIn("tenis_cerimonia", rows)
        self.assertEqual(rows["tenis_cerimonia"][1], "CERIMÔNIA")
        self.assertEqual([v for v, _ in rows["tenis_cerimonia"][2]], list(TC.MODES))
        self.assertNotIn("tenis_cerimonia", [row[0] for row in T.rules_rows(None, in_match=True)])
        self.assertEqual(settings.DEFAULTS["tenis_cerimonia"], "completa")

    def test_poses_novas_na_folha_dos_herois(self):
        from soulstrike.assets import SPORT_POSES
        poses = dict(SPORT_POSES)
        for kind, n in (("joelhos", 2), ("aperto", 1), ("abraca", 1), ("aplaude", 2)):
            self.assertEqual(poses.get(kind), n, kind)
        g = game()
        sprites = g.assets.kit_sprites("velocista", 0)
        idle = pygame.image.tostring(sprites.pose("frente", "parado", 0), "RGBA")
        for kind in ("joelhos", "abraca", "aplaude"):
            self.assertNotEqual(pygame.image.tostring(sprites.pose("frente", kind, 0), "RGBA"), idle, kind)

    def test_novidades_e_tv(self):
        from soulstrike import __version__
        from soulstrike.novidades import NEWS
        from soulstrike.scenes import plantao
        self.assertTrue(__version__ >= "1.72.0")
        self.assertEqual([p["title"] for p in NEWS["1.72.0"]], ["A CERIMÔNIA DO CAMPEÃO", "FOTO COM A IMPRENSA"])
        g = game()
        screen = pygame.Surface((960, 540))
        rect = pygame.Rect(100, 60, 560, 320)
        for t in (0, 60, 200):
            plantao.FOOTAGE["tenis_cerimonia"](screen, g.ui, rect, t)
        self.assertTrue(TC.draw_tv(screen, g.assets, rect, 90))

    def test_falas_novas_da_iara(self):
        for clip in ("palmas", "campeao", "sorriam"):
            self.assertIn(clip, N.clips())
        self.assertEqual(TC.speech(["campeao", 0.5]), round((N.clips()["campeao"]["dur"] + 0.5) * config.FPS))


if __name__ == "__main__":
    unittest.main()
