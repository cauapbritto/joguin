"""Marião, a psicóloga da turma: Capacete Psi (ondas que deixam lento, invertem o controle e travam),
Tridente Psi, a Sessão (suporte), os SUPERs dos esportes, o desconto na loja e a skin do cupom."""
import unittest

import pygame
from types import SimpleNamespace

from apoio import FakeInput, game

from soulstrike import cacos, config, progress
from soulstrike import psi
from soulstrike.basket_powers import BASKET_POWERS
from soulstrike.basket_ultra import ULTRAS
from soulstrike.data import CHARACTERS, roster
from soulstrike.fighter import BOW_FULL
from soulstrike.market import MARIAO_DISCOUNT, Entry, MarketMenu
from soulstrike.matches import BattleMatch, TeamBattleMatch
from soulstrike.projectiles import projectile_class
from soulstrike.session import Session, SlotSetup
from soulstrike.skins import SKINS
from soulstrike.soccer_powers import SOCCER_POWERS
from soulstrike.tenis_super import SUPERS

KEYS = [c.key for c in CHARACTERS]
MARIAO = CHARACTERS[KEYS.index("mariao")]


def duelo(a="mariao", b="guerreiro"):
    g = game()
    g.session = Session("duel", [SlotSetup(1, char=KEYS.index(a)), SlotSetup(2, char=KEYS.index(b))])
    match = BattleMatch(g, g.session)
    match.intro = 0
    p1, p2 = match.fighters
    match.controllers.clear()
    match.controllers[p1] = FakeInput()
    match.controllers[p2] = FakeInput()
    p1.x, p1.y, p2.x, p2.y = 600, 700, 1000, 700
    return match, p1, p2


def passo(match, frames):
    for _ in range(frames):
        match.update()


class FichaTest(unittest.TestCase):
    def test_entra_em_todos_os_modos_desde_o_comeco(self):
        progress.save({})
        self.assertIn("mariao", [c.key for c in roster()])
        self.assertIn("mariao", [c.key for c in roster(soccer=True)])
        self.assertFalse(MARIAO.soccer_only)

    def test_ficha(self):
        self.assertEqual((MARIAO.name, MARIAO.max_hp, MARIAO.speed, MARIAO.ability_name),
                         ("Marião", 115, 3.8, "Sessão"))
        capacete, tridente = MARIAO.weapons
        self.assertEqual((capacete.name, capacete.charge, capacete.damage), ("Capacete Psi", True, 7))
        self.assertIs(projectile_class(capacete.style), psi.PsiWave)
        self.assertEqual((tridente.name, tridente.damage, tridente.reach), ("Tridente Psi", 20, 72))

    def test_tem_super_em_todos_os_esportes(self):
        self.assertIn("mariao", SOCCER_POWERS)
        self.assertIn("mariao", BASKET_POWERS)
        self.assertIn("mariao", ULTRAS)
        self.assertEqual(SUPERS["mariao"].effect, "hipnose")


class CapaceteNaCabecaTest(unittest.TestCase):
    def test_vai_na_cabeca_e_a_mao_vai_na_tempora(self):
        match, ela, _ = duelo()
        self.assertTrue(psi.wears_helmet(ela))
        self.assertIsNotNone(ela.sprites.head("direita", "psi", 0))
        self.assertIsNotNone(psi.helmet_image("esquerda"))
        ela.bow_draw = BOW_FULL // 2
        self.assertEqual(ela._pose(), ("psi", 0))
        ela.moving = True
        self.assertEqual(ela._pose()[0], "psi_andar")
        match.draw(match.game.screen, match.game.ui)        # desenha sem erro, com os anéis carregando

    def test_a_onda_sai_da_cabeca(self):
        match, ela, alvo = duelo()
        ela.face(alvo)
        ela.bow_draw = BOW_FULL
        ela._release_bow(match)
        wave = [b for b in match.bullets if isinstance(b, psi.PsiWave)][-1]
        self.assertGreater(wave.lift, 15)
        self.assertLess(wave._draw_y(), wave.y)
        passo(match, 20)
        self.assertEqual(wave._draw_y(), wave.y)          # e desce para a altura dos tiros

    def test_com_o_tridente_nao_usa_capacete(self):
        _, ela, _ = duelo()
        ela.weapon_index = 1
        self.assertEqual(ela.weapon.name, "Tridente Psi")
        self.assertFalse(psi.wears_helmet(ela))

    def test_todo_heroi_veste_o_capacete_na_cor_dele(self):
        match, guerreiro, _ = duelo("guerreiro", "mariao")
        guerreiro.loadout = (MARIAO.weapons[0],)
        guerreiro.bag = None
        guerreiro.weapon_index = 0
        self.assertEqual(guerreiro.weapon.name, "Capacete Psi")
        self.assertTrue(psi.wears_helmet(guerreiro))
        self.assertEqual(psi.helmet_color(guerreiro), guerreiro.stats.color)
        lilas = pygame.image.tobytes(psi.helmet_image("frente"), "RGBA")
        dele = pygame.image.tobytes(psi.helmet_image("frente", guerreiro.stats.color), "RGBA")
        self.assertNotEqual(lilas, dele)
        guerreiro.bow_draw = BOW_FULL // 2
        self.assertEqual(guerreiro._pose(), ("psi", 0))
        match.draw(match.game.screen, match.game.ui)

    def test_todos_os_herois_tem_a_mao_na_tempora(self):
        assets = game().assets
        for c in CHARACTERS:
            sprites = assets.sprites[c.sprite]
            self.assertTrue(sprites.has_pose("psi"), c.key)
            self.assertIsNotNone(sprites.head("direita", "psi_andar", 3), c.key)


class CapacetePsiTest(unittest.TestCase):
    def onda(self, power):
        match, p1, p2 = duelo()
        p1.weapon_index = 0
        word = psi.apply_wave(p2, power, match)
        return match, p2, word

    def test_toque_rapido_deixa_lento(self):
        _, alvo, word = self.onda(0.2)
        self.assertGreater(alvo.slow_timer, 0)
        self.assertEqual((alvo.mind_timer, alvo.mute_timer, word), (0, 0, None))

    def test_meia_carga_inverte_o_controle(self):
        match, alvo, word = self.onda(0.6)
        self.assertEqual((alvo.mind_timer, word), (psi.CONFUSE, "CONFUSO!"))
        alvo.input = (1.0, 0.0)
        x0 = alvo.x
        alvo.update(match)
        alvo.update(match)
        self.assertLess(alvo.x, x0)                 # mandou ir para a direita, foi para a esquerda

    def test_carga_cheia_trava_e_deixa_sem_atacar(self):
        match, alvo, word = self.onda(1.0)
        self.assertEqual(word, "TRAVADO!")
        self.assertTrue(alvo.stunned)
        self.assertEqual(alvo.mute_timer, psi.MUTE)
        alvo.stun_timer = 0                         # já pode andar, mas ainda não ataca
        self.assertTrue(alvo.busy)
        self.assertFalse(alvo.attack(match, match.fighters[0]))

    def test_nao_trava_de_novo_logo_em_seguida(self):
        match, alvo, _ = self.onda(1.0)
        alvo.stun_timer = alvo.mute_timer = 0
        self.assertEqual(psi.apply_wave(alvo, 1.0, match), "CONFUSO!")
        self.assertFalse(alvo.stunned)

    def test_dano_cresce_com_a_carga(self):
        match, p1, p2 = duelo()
        p1.weapon_index = 0
        p1.face(p2)
        p1.bow_draw = BOW_FULL
        n = len(match.bullets)
        p1._release_bow(match)
        onda = match.bullets[n]
        self.assertIsInstance(onda, psi.PsiWave)
        self.assertEqual(onda.damage, round(7 * 1.9))


class SessaoTest(unittest.TestCase):
    def test_fortalece_e_cura_ela_e_o_amigo_perto(self):
        g = game()
        chars = (KEYS.index("mariao"), KEYS.index("guerreiro"), KEYS.index("tanque"), KEYS.index("ninja"))
        g.session = Session("duel2", [SlotSetup(i + 1, char=c) for i, c in enumerate(chars)])
        match = TeamBattleMatch(g, g.session)
        match.intro = 0
        ela = next(f for f in match.fighters if f.slot == 1)
        amigo = next(f for f in match.fighters if f is not ela and not match.hostile(ela, f))
        inimigo, longe = match.opponents_of(ela)
        ela.x, ela.y, amigo.x, amigo.y = 600, 700, 700, 700
        inimigo.x, inimigo.y, longe.x, longe.y = 650, 760, 1400, 700
        amigo.hp = 50
        ela.ability_cd = 0
        self.assertTrue(ela.use_ability(match, inimigo))
        for f in (ela, amigo):
            self.assertGreater(f.fury_timer, 0)
            self.assertGreater(f.haste_timer, 0)
        self.assertGreater(amigo.hp, 50)
        self.assertEqual(inimigo.fury_timer, 0)          # o inimigo perto não ganha nada


class LojaTest(unittest.TestCase):
    def test_desconto_de_empreendedora(self):
        class Loja(MarketMenu):
            def _shop(self):
                return [Entry("POÇÃO", 100, "", True, None)]

        stall = SimpleNamespace(kind="loja")
        run = SimpleNamespace()
        caro = Loja(SimpleNamespace(run=run), SimpleNamespace(stats=CHARACTERS[0]), stall).entries()
        barato = Loja(SimpleNamespace(run=run), SimpleNamespace(stats=MARIAO), stall).entries()
        self.assertEqual(caro[0].cost, 100)
        self.assertEqual(barato[0].cost, round(100 * MARIAO_DISCOUNT))

    def test_cupom_mariao_da_mil_cacos_e_a_skin_rara(self):
        progress.save({})
        self.assertEqual(cacos.redeem("Marião"), ("ok", 1000, "mariao_psi"))
        self.assertIn("mariao_psi", cacos.owned())
        self.assertEqual(SKINS["mariao_psi"].hero, "mariao")
        text = (config.ROOT / "soulstrike" / "cacos.py").read_text(encoding="utf-8").upper() \
            if hasattr(config, "ROOT") else ""
        self.assertNotIn('"MARIAO"', text)


if __name__ == "__main__":
    unittest.main()
