"""Caça a bugs nos modos novos (tênis, luta, Coliseu e Estádio): consertos da 1.75.1."""
import time
import unittest

import pygame
from apoio import game

from soulstrike.matches import Result
from soulstrike.scenes.play import ResultsScene
from soulstrike.session import Session, SlotSetup


def tecla(key):
    return pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="")


class ResultadoTecladoTest(unittest.TestCase):
    """ESPAÇO (esquiva do P1) e ENTER (MARCAR do P2 no futebol) também escolhem no menu do resultado."""

    def setUp(self):
        self.g = game()
        self.g.session = Session("soccer1", [SlotSetup(1), SlotSetup(2)])
        self.addCleanup(setattr, self.g, "session", None)

    def test_espaco_e_enter_no_apito_nao_pulam_o_resultado(self):
        cena = ResultsScene(self.g, Result("P1 VENCEU", (255, 255, 255), []))
        self.g.change(cena)
        for i in range(ResultsScene.GRACE - 1):
            self.g.update([tecla(pygame.K_SPACE if i % 2 else pygame.K_RETURN)])
        self.assertIs(self.g.scene, cena)

    def test_depois_da_espera_enter_escolhe(self):
        cena = ResultsScene(self.g, Result("P1 VENCEU", (255, 255, 255), []))
        self.g.change(cena)
        for _ in range(ResultsScene.GRACE + 2):
            self.g.update([])
        self.g.update([tecla(pygame.K_RETURN)])
        self.assertIsNot(self.g.scene, cena)


class MusicaSemEngasgoTest(unittest.TestCase):
    """O pygame.mixer.music.load espera a música de antes sumir: o jogo congelava até 1 s."""

    def test_trocar_de_musica_logo_depois_de_parar_nao_trava(self):
        g = game()
        if pygame.mixer.get_init() is None:
            self.skipTest("sem som")
        a = g.assets
        a._music = None
        a.music("menu")
        pygame.time.wait(700)              # a música nova entra com fade de 600 ms
        a.stop_music(1200)
        inicio = time.perf_counter()
        a.music("arena")
        self.assertLess(time.perf_counter() - inicio, 0.3)
        a.stop_music(0)


if __name__ == "__main__":
    unittest.main()


class LutaSemTravarTest(unittest.TestCase):
    """Os quadros dos lutadores ficam prontos durante o PREPARANDO A PARTIDA, e não ao abrir a luta."""

    def test_quadros_prontos_antes_da_luta_abrir(self):
        from soulstrike.luta import Bank, FIGHTER_KEYS
        from soulstrike.data import CHARACTERS
        from soulstrike.scenes.select import CharSelectScene
        g = game()
        chars = [next(i for i, c in enumerate(CHARACTERS) if c.key == k) for k in FIGHTER_KEYS]
        g.session = Session("luta", [SlotSetup(1, char=chars[0]), SlotSetup(2, char=chars[1])])
        self.addCleanup(setattr, g, "session", None)
        guardados = dict(Bank._cache)
        self.addCleanup(Bank._cache.update, guardados)
        Bank._cache.clear()
        cena = CharSelectScene(g)
        g.change(cena)
        for card in cena.cards:
            card.ready = True
        while g.scene is cena:
            g.update([])
            if g.scene is cena:
                self.assertLess(cena.countdown, 50)
            else:
                break
            ultimo = {k: len(Bank.missing(k)) for k in FIGHTER_KEYS}
        self.assertEqual(ultimo, {k: 0 for k in FIGHTER_KEYS})
