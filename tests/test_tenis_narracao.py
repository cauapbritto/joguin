"""Tênis v1.71: a voz da IARA no alto-falante (a entrada em quadra e o vencedor no fim da partida)."""
import math
import unittest
from unittest import mock

import pygame
from apoio import game
from test_tenis_entrada import partida

from soulstrike import config, settings
from soulstrike import tenis_entrada as TE
from soulstrike import tenis_narracao as N
from soulstrike.data import CHARACTERS


class FakeMixer:
    def __init__(self):
        self.levels, self.voices, self.stopped = [], [], 0

    def duck_ambience(self, level):
        self.levels.append(level)

    def voice(self, sound, volume=0.95, frames=None):
        self.voices.append(frames)

    def stop_voice(self):
        self.stopped += 1


class FakeAssets:
    def __init__(self):
        self.mixer = FakeMixer()


def frames(clip):
    return max(1, round(N.clips()[clip]["dur"] * config.FPS))


def ouvir(voz):
    """Troca o toque da voz por uma lista dos ids tocados (sem placa de som)."""
    played = []
    voz._play = lambda clip_id, n: played.append(clip_id)
    return played


class FalasTest(unittest.TestCase):
    def test_todas_as_falas_estao_no_jogo(self):
        clips = N.clips()
        for clip_id, (_text, caption, kind, _emotion) in N.all_lines().items():
            self.assertIn(clip_id, clips)
            path = N.DIR / clips[clip_id]["file"]
            with open(path, "rb") as fh:
                self.assertEqual(fh.read(4), b"OggS", clip_id)
            self.assertGreater(clips[clip_id]["dur"], 0.3, clip_id)
            self.assertLess(clips[clip_id]["dur"], 5.0, clip_id)
            self.assertEqual(clips[clip_id]["texto"], caption)

    def test_nome_de_cada_personagem(self):
        for c in CHARACTERS:
            self.assertIn(N.name_id(c.key), N.clips(), c.key)

    def test_as_falas_abrem_no_som_do_jogo(self):
        try:
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        except pygame.error:
            self.skipTest("sem mixer")
        for clip_id in ("bemvindos", "nome_cauanzera", "vestiario"):
            sound = pygame.mixer.Sound(str(N.DIR / N.clips()[clip_id]["file"]))
            self.assertGreater(sound.get_length(), N.clips()[clip_id]["dur"])     # a fala + o eco do estádio

    def test_nomes_inventados_lidos_do_jeito_certo(self):
        self.assertEqual(N.spoken_name("Borba Jr Corrompido"), "Borba Júnior Corrompido!")
        self.assertEqual(N.spoken_name("Cauanzera"), "Cauanzéra!")
        self.assertEqual(N.all_lines()["nome_borba"][1], "BORBA JR!")          # a legenda fica com o nome do jogo


class FilaTest(unittest.TestCase):
    def test_a_fila_anda_pelo_tempo_das_falas(self):
        assets = FakeAssets()
        v = N.Voz(assets, on=True)
        done = []
        v.say(["lado_azul", N.NAME_GAP, "nome_velocista"], "DO LADO AZUL... VELOCISTA!",
              after=lambda: done.append(v.frame))
        self.assertEqual(v.current_caption(), ("IARA", "DO LADO AZUL... VELOCISTA!"))
        n = 0
        while v.busy():
            v.update()
            n += 1
        total = frames("lado_azul") + round(N.NAME_GAP * config.FPS) + frames("nome_velocista")
        self.assertEqual(n, total)
        self.assertEqual(done, [total])
        self.assertEqual(assets.mixer.voices, [frames("lado_azul"), frames("nome_velocista")])
        self.assertIsNotNone(v.current_caption())                 # a legenda fica um pouquinho depois
        for _ in range(N.CAPTION_HOLD):
            v.update()
        self.assertIsNone(v.current_caption())

    def test_a_torcida_abaixa_e_volta(self):
        assets = FakeAssets()
        v = N.Voz(assets, on=True)
        v.say(["bemvindos"], "X")
        for _ in range(frames("bemvindos") + 60):
            v.update()
        self.assertAlmostEqual(min(assets.mixer.levels), N.DUCK)
        self.assertEqual(assets.mixer.levels[-1], 1.0)
        self.assertEqual(v.level, 1.0)

    def test_stop_cala_e_esquece_o_resto(self):
        assets = FakeAssets()
        v = N.Voz(assets, on=True)
        done = []
        v.say(["lado_vermelho", N.NAME_GAP, "nome_geada"], "X", after=lambda: done.append(1))
        for _ in range(10):
            v.update()
        v.stop()
        self.assertFalse(v.busy())
        self.assertIsNone(v.current_caption())
        for _ in range(400):
            v.update()
        self.assertEqual(done, [])
        self.assertEqual(assets.mixer.stopped, 1)
        self.assertEqual(len(assets.mixer.voices), 1)

    def test_desligada_nao_fala(self):
        old = settings.get("tenis_narracao")
        try:
            self.assertFalse(N.Voz(FakeAssets(), on=False).say(["bom_jogo"], "BOM JOGO!"))
            settings.change("tenis_narracao", False)
            self.assertFalse(N.enabled())
            self.assertFalse(N.Voz(FakeAssets()).on)
            settings.change("tenis_narracao", True)
            self.assertTrue(N.Voz(FakeAssets()).on)
        finally:
            settings.change("tenis_narracao", old)

    def test_sem_as_falas_no_jogo_fica_muda(self):
        with mock.patch.object(N, "_CLIPS", {}):
            self.assertFalse(N.Voz(FakeAssets(), on=True).on)


class EntradaComVozTest(unittest.TestCase):
    def setUp(self):
        self.old = settings.get("tenis_narracao")
        settings.change("tenis_narracao", True)

    def tearDown(self):
        settings.change("tenis_narracao", self.old)

    def rodar(self, m, limite=4000):
        captions = []
        for _ in range(limite):
            if m.entrada is None:
                break
            said = m.voz.current_caption()
            if said and said[1] not in captions:
                captions.append(said[1])
            m.update()
        self.assertIsNone(m.entrada)
        return captions

    def test_a_iara_fala_em_cada_plano(self):
        m, _ = partida()
        played = ouvir(m.voz)
        self.assertTrue(m.begin_intro("completa", server=0))
        captions = self.rodar(m)
        self.assertEqual(played, ["vestiario", "bemvindos", "lado_azul", "nome_velocista", "lado_vermelho",
                                  "nome_geada", "cara_coroa", "deu_cara", "saque_de", "nome_velocista", "bom_jogo"])
        self.assertEqual(captions, ["ATENÇÃO, JOGADORES... À QUADRA!",
                                    "SENHORAS E SENHORES... BEM-VINDOS AO SOUL STRIKE OPEN!",
                                    "DO LADO AZUL... VELOCISTA!", "DO LADO VERMELHO... GEADA!", "CARA OU COROA?",
                                    "DEU CARA! SAQUE DE... VELOCISTA!", "BOM JOGO!"])
        self.assertEqual(m.placar.server, 0)

    def test_coroa_anuncia_o_lado_vermelho(self):
        m, _ = partida()
        played = ouvir(m.voz)
        m.begin_intro("completa", server=1)
        self.rodar(m)
        self.assertEqual(played[7:10], ["deu_coroa", "saque_de", "nome_geada"])

    def test_apresentacao_mais_lenta_e_espera_a_fala(self):
        m, _ = partida()
        ouvir(m.voz)
        m.begin_intro("completa", server=0)
        e = m.entrada
        self.assertEqual(e.length("apres0"), math.ceil(TE.PLATES["apres0"] * TE.STEP * 3 / 2))
        e._go(TE.SHOTS_FULL.index("apres0"))
        for _ in range(8):
            m.update()
        m.voz.say(["bemvindos"])                                 # uma fala mais longa que o vídeo
        while e.shot == "apres0" and not e.held:
            m.update()
        self.assertEqual(e.shot, "apres0")                       # o vídeo acabou e a IARA ainda fala
        self.assertTrue(m.voz.busy())
        pf = e.pf
        m.update()
        self.assertEqual(e.pf, pf)                               # parado no último quadro
        while m.voz.busy():
            m.update()
        m.update()
        self.assertEqual(e.shot, "apres1")

    def test_ok_corta_a_fala_e_start_cala(self):
        m, inp = partida()
        played = ouvir(m.voz)
        m.begin_intro("completa", server=0)
        e = m.entrada
        e._go(TE.SHOTS_FULL.index("apres0"))
        for _ in range(12):
            m.update()
        self.assertEqual(played, ["lado_azul"])
        inp.tap("attack")
        m.update()
        inp.end_frame()
        self.assertEqual(e.shot, "apres1")
        self.assertNotIn(("clip", "nome_velocista"), m.voz.queue)
        for _ in range(12):
            m.update()
        self.assertEqual(played, ["lado_azul", "lado_vermelho"])
        inp.tap("pause")
        m.update()
        self.assertIsNone(m.entrada)
        self.assertFalse(m.voz.busy())
        for _ in range(300):
            m.update()
        self.assertEqual(played, ["lado_azul", "lado_vermelho"])

    def test_revanche(self):
        m, _ = partida()
        m.begin_intro("completa")
        m.skip_intro()
        again, _ = partida(session=m.session)
        played = ouvir(again.voz)
        self.assertTrue(again.begin_intro("completa", server=1))
        self.assertTrue(again.entrada.rematch)
        self.rodar(again)
        self.assertEqual(played, ["revanche", "cara_coroa", "deu_coroa", "saque_de", "nome_geada", "bom_jogo"])
        curta, _ = partida()                                     # CURTA na regra, primeira partida: sem revanche
        played = ouvir(curta.voz)
        curta.begin_intro("curta", server=0)
        self.rodar(curta)
        self.assertEqual(played[0], "cara_coroa")

    def test_corrompido_entra_sob_vaia(self):
        m, _ = partida("aryel_corrompido", "tita")
        ouvir(m.voz)
        m.begin_intro("completa", server=0)
        captions = self.rodar(m)
        self.assertIn("DO LADO AZUL... ARYEL CORROMPIDO! (a torcida vaia)", captions)

    def test_desenha_a_apresentacao_misturando_quadros(self):
        g = game()
        m, _ = partida()
        ouvir(m.voz)
        m.begin_intro("completa")
        e = m.entrada
        e._go(TE.SHOTS_FULL.index("apres0"))
        e.t = 4                                                  # entre dois quadros do vídeo
        self.assertGreater(e.pf - int(e.pf), 0.05)
        screen = pygame.Surface((960, 540))
        m.draw(screen, g.ui)
        plate = e.plates["apres0"]
        a, b = plate.frame(int(e.pf)), plate.frame(int(e.pf) + 1)
        self.assertIsNone(a.get_alpha())                         # o quadro guardado não fica transparente
        self.assertIsNone(b.get_alpha())

    def test_desligada_e_a_entrada_de_antes(self):
        settings.change("tenis_narracao", False)
        m, _ = partida()
        self.assertFalse(m.voz.on)
        m.begin_intro("completa", server=0)
        e = m.entrada
        self.assertIsNone(e.voz)
        self.assertEqual(e.length("apres0"), TE.PLATES["apres0"] * TE.STEP)
        played = ouvir(m.voz)
        self.rodar(m)
        self.assertEqual(played, [])


class VencedorTest(unittest.TestCase):
    """O fim sem a cerimônia do campeão (CERIMÔNIA DESLIGADA): a IARA anuncia e vem o resultado."""
    def setUp(self):
        self.old = settings.get("tenis_narracao")
        self.old_cer = settings.get("tenis_cerimonia")
        settings.change("tenis_cerimonia", "desligada")

    def tearDown(self):
        settings.change("tenis_narracao", self.old)
        settings.change("tenis_cerimonia", self.old_cer)

    def fim(self, side):
        m, _ = partida()
        m.result_side = side
        m.after = "fim"
        m._after_pause()
        return m

    def test_a_iara_anuncia_o_vencedor_e_o_resultado_espera(self):
        settings.change("tenis_narracao", True)
        m, _ = partida()
        played = ouvir(m.voz)
        m.result_side = 1
        m.after = "fim"
        m._after_pause()
        self.assertEqual(m.voz.current_caption(), ("IARA", "FIM DE PARTIDA! VITÓRIA DE... GEADA!"))
        speech = sum(frames(c) for c in ("fim_partida", "vitoria_de", "nome_geada")) + round(N.AFTER_FANFARE * 60)
        n = 0
        while not m.finished and n < 2000:
            m.update()
            n += 1
        self.assertTrue(m.finished)
        self.assertEqual(played, ["fim_partida", "vitoria_de", "nome_geada"])
        self.assertGreaterEqual(n, max(150, speech))
        self.assertIn("VENCEU", m.result.title)

    def test_legenda_do_anuncio_na_caixa_da_iara(self):
        settings.change("tenis_narracao", True)
        g = game()
        m = self.fim(0)
        ouvir(m.voz)
        for _ in range(130):                                     # o letreiro FIM DE JOGO já saiu
            m.update()
        self.assertIsNotNone(m.voz.current_caption())
        screen = pygame.Surface((config.SCREEN_W, config.SCREEN_H))
        screen.fill((255, 0, 255))
        m._draw_hud_layer(screen, g.ui)                          # só as áreas do HUD chegam na tela
        self.assertEqual(screen.get_at((config.SCREEN_W // 2 - 200, config.SCREEN_H - 20))[:3], (14, 16, 28))
        self.assertEqual(screen.get_at((config.SCREEN_W // 2 + 200, config.SCREEN_H - 20))[:3], (14, 16, 28))

    def test_sem_narracao_o_fim_e_como_antes(self):
        settings.change("tenis_narracao", False)
        m = self.fim(0)
        n = 0
        while not m.finished and n < 2000:
            m.update()
            n += 1
        self.assertLessEqual(n, 152)


class OpcaoTest(unittest.TestCase):
    def test_regra_narracao_nas_opcoes_e_novidades(self):
        from soulstrike import tenis as T
        from soulstrike.novidades import NEWS
        rows = {row[0]: row for row in T.rules_rows(None)}
        self.assertIn("tenis_narracao", rows)
        self.assertEqual(rows["tenis_narracao"][1], "NARRAÇÃO")
        self.assertIs(settings.DEFAULTS["tenis_narracao"], True)
        self.assertEqual([p["title"] for p in NEWS["1.71.0"]], ["A VOZ DA IARA NO TÊNIS", "O VENCEDOR NO ALTO-FALANTE"])


if __name__ == "__main__":
    unittest.main()
