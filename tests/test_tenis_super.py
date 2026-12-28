"""Tênis v1.69: os SUPERs dos 22, a barra no placar, o botão SUPER, a raquete em fogo, o rali quente e o
TÊNIS LIMPO."""
import math
import random
import unittest
from unittest import mock
from pathlib import Path

from apoio import FakeInput, game, run

from soulstrike import settings
from soulstrike import tenis as T
from soulstrike import tenis_super as S
from soulstrike.data import CHARACTERS
from soulstrike.session import Session, SlotSetup

INDEX = {c.key: i for i, c in enumerate(CHARACTERS)}
ROOT = Path(__file__).resolve().parent.parent
C = T.TCourt


class Parado:
    def update(self, me, match):
        me.steer(0, 0)


def partida(a="velocista", b="geada", limpo=False, cpu_ai=False, assist="alta"):
    """1 x 1 com os personagens `a` (P1, lado 0, controle falso) e `b` (lado 1, CPU parada ou jogando)."""
    g = game()
    old = settings.get("tenis_limpo"), settings.get("tenis_assistencia")
    settings.change("tenis_limpo", limpo)
    settings.change("tenis_assistencia", assist)
    try:
        g.session = Session("tenis1", [SlotSetup(1, char=INDEX[a]), SlotSetup(2, char=INDEX[b], cpu=True)])
        match = T.TennisMatch(g, g.session)
    finally:
        settings.change("tenis_limpo", old[0])
        settings.change("tenis_assistencia", old[1])
    p1, p2 = match.side_player(0), match.side_player(1)
    inp = FakeInput()
    match.controllers[p1] = inp
    if not cpu_ai:
        match.controllers[p2] = Parado()
    return match, p1, p2, inp


def ate(match, cond, inputs=(), limite=900):
    for _ in range(limite):
        if cond():
            return True
        run(match, 1, inputs)
    return cond()


def bola(match, de, alvo, z=40.0, speed=T.BASE_SPEED):
    """O lado `de` bate uma bola boa em `alvo` (no lado do outro)."""
    b = match.ball
    b.held_by = None
    f = match.side_player(de)
    b.x, b.y, b.z = f.x + C.toward(de) * 10, f.y, z
    b.vx, b.vy, b.vz, _ = T.plan_shot(b.x, b.y, b.z, alvo[0], alvo[1], speed)
    b.hidden = False
    match.state = "rali"
    match.serving = False
    match.dead = False
    match._launched(f)
    match.caos.launched(f, {"kind": "golpe"})


def cheio(match, f):
    f.t_super = 1.0
    return match.caos.use(f)


def bate(match, inp, action="attack", stick=(0.0, 0.0)):
    """P1 espera a hora certa e bate (o ímã leva até a bola)."""
    ideal = match.ideal
    assert ate(match, lambda: match.frame >= ideal[2] - T.SWING_LEAD - 1, [inp], 400)
    inp.stick = stick
    inp.tap(action)
    return ate(match, lambda: match.hitter == 0, [inp], 60)


def ate_o_quique(match, inputs=()):
    return ate(match, lambda: match.bounces >= 1 or match.dead, inputs, 300)


class TabelaTest(unittest.TestCase):
    def test_um_super_para_cada_um_dos_23(self):
        self.assertEqual(set(S.SUPERS), {c.key for c in CHARACTERS})
        self.assertEqual(len({p.name for p in S.SUPERS.values()}), 23)
        self.assertEqual(len({p.effect for p in S.SUPERS.values()}), 23)
        for p in S.SUPERS.values():
            self.assertIn(p.mode, ("golpe", "tempo", "auto", "saque"))
            self.assertTrue(p.desc and p.counter)
            self.assertEqual(p.seconds > 0, p.mode == "tempo", p.name)
        self.assertEqual(S.SUPERS["velocista"].frames, 4 * 60)
        self.assertEqual(S.SUPERS["tita"].frames, 6 * 60)

    def test_lista_dos_herois_do_celular_tem_o_super_do_tenis(self):
        from soulstrike.net.server import app
        data = app.test_client().get("/api/roster").get_json()
        self.assertEqual(data[INDEX["guerreiro"]]["tennis_power"], "CORTE DE ESPADA")
        self.assertIn("voleio", data[INDEX["guerreiro"]]["tennis_counter"].lower())


class BarraTest(unittest.TestCase):
    def test_barra_enche_e_o_super_liga(self):
        match, p1, p2, inp = partida("guerreiro")
        c = match.caos
        self.assertFalse(c.ready(p1))
        self.assertFalse(c.use(p1))                                        # vazia: nada
        for _ in range(30):
            c.gain(p1, S.GAIN_PERFECT)
        self.assertTrue(c.ready(p1))
        inp.tap("super")
        run(match, 1, [inp])
        self.assertTrue(c.on_for(p1, "corte"))
        self.assertEqual(p1.t_super, 0.0)
        self.assertIsNotNone(c.cutin)
        self.assertEqual(p1.t_supers, 1)
        c.gain(p1, 0.5)
        self.assertEqual(p1.t_super, 0.0)                                  # ligado: a barra não enche

    def test_ponto_winner_e_ace_enchem_a_barra(self):
        match, p1, p2, inp = partida()
        match.caos.point(0, "ACE!")
        self.assertAlmostEqual(p1.t_super, S.GAIN_WON + S.GAIN_ACE)
        self.assertAlmostEqual(p2.t_super, S.GAIN_LOST)
        match.caos.point(0, "PONTO!")
        self.assertAlmostEqual(p1.t_super, 2 * S.GAIN_WON + S.GAIN_ACE + S.GAIN_WINNER)
        match.caos.point(0, "FORA!")                                       # ponto por erro do outro
        self.assertAlmostEqual(p1.t_super, 3 * S.GAIN_WON + S.GAIN_ACE + S.GAIN_WINNER)

    def test_tenis_limpo_desliga_tudo(self):
        match, p1, p2, inp = partida("guerreiro", limpo=True)
        c = match.caos
        self.assertFalse(c.on)
        c.gain(p1, 1.0)
        self.assertFalse(c.use(p1))
        self.assertEqual(match.pad_state(p1)["super"], None)
        for _ in range(3):
            c.point(0, "PONTO!")
        self.assertFalse(p1.t_fire)
        match.rally = 20
        self.assertEqual(c.heat(), 1.0)
        rows = {k: v for k, _, _, v in T.rules_rows(match.session)}
        self.assertIn("tenis_limpo", rows)

    def test_placar_desenha_a_barra_e_o_recorte(self):
        import pygame
        g = game()
        match, p1, *_ = partida("tita")
        cheio(match, p1)
        screen = pygame.Surface((960, 540))
        run(match, 20)
        match.draw(screen, g.ui)
        self.assertNotEqual(screen.get_at((480, 102))[:3], (0, 0, 0))     # a faixa do recorte do SUPER
        bar = screen.get_at((40, 12 + 6 + 20 + 1))[:3]
        self.assertNotEqual(bar, (16, 18, 26))                             # a barra embaixo do nome

    def test_celular_e_legenda(self):
        match, p1, *_ = partida("ninja")
        state = match.pad_state(p1)
        self.assertEqual((state["super"], state["ready"], state["on"], state["name"]), (0.0, False, False, "SOMBRA"))
        p1.t_super = 1.0
        self.assertTrue(match.pad_state(p1)["ready"])
        match.caos.use(p1)
        self.assertTrue(match.pad_state(p1)["on"])
        self.assertIn("SUPER:", match.legend_entry(1)[2])                  # teclado: a tecla do SUPER
        html = (ROOT / "web" / "templates" / "controller.html").read_text(encoding="utf-8")
        self.assertIn('data-pos="dsup"', html)
        kt = (ROOT / "android" / "app" / "src" / "main" / "java" / "io" / "github" / "cauapbritto" / "soulstrike" /
              "controle" / "telas" / "Controle.kt").read_text(encoding="utf-8")
        self.assertIn('DefBotao("super", "dsup"', kt)

    def test_cpu_usa_o_super(self):
        match, p1, p2, inp = partida("velocista", "tita", cpu_ai=True)
        p2.t_super = 1.0
        bola(match, 0, (1300, C.MID_Y + 40))
        # sem sorteio: no jogo a CPU espera um pouco (CPU_USE por quadro) e o rali pode acabar antes
        with mock.patch.dict(S.CPU_USE, {"facil": 1.0, "normal": 1.0, "dificil": 1.0}):
            self.assertTrue(ate(match, lambda: p2.t_supers > 0, [inp], 400))


class GolpeArmadoTest(unittest.TestCase):
    """Os SUPERs de golpe: ficam armados e saem no próximo golpe de quem usou."""

    def armado(self, key, alvo=(560, C.MID_Y + 60)):
        match, p1, p2, inp = partida(key)
        self.assertTrue(cheio(match, p1))
        random.seed(5)
        bola(match, 1, alvo)
        self.assertTrue(bate(match, inp))
        return match, p1, p2, inp

    def test_corte_sai_rente_e_foge_no_quique(self):
        match, p1, p2, inp = self.armado("guerreiro")
        self.assertIn("corte", match.caos.ball)
        self.assertEqual(p1.t_sup, 0)                                      # gastou
        self.assertEqual((match.ball.keep, match.ball.roll), (0.3, 0.97))   # quica rente e corre
        ate(match, lambda: match.bounces >= 1, [inp], 200)
        vy = match.ball.vy
        self.assertLess(max(z for _, _, z, b in match.path if b == 1), 40)
        self.assertNotIn("corte", match.caos.ball)
        away = 1 if p2.y < match.ball.y else -1
        self.assertGreater(vy * away, 2.0)                                 # foge para o lado aberto

    def test_mira_laser_vai_no_canto(self):
        match, p1, p2, inp = partida("atirador")
        cheio(match, p1)
        side, x, y = match.caos.laser
        self.assertEqual(side, 0)
        self.assertGreater(x, C.NET_X + 500)                               # no fundo do outro
        random.seed(2)
        bola(match, 1, (560, C.MID_Y))
        self.assertTrue(bate(match, inp))
        self.assertLess(math.hypot(match.mark[0] - x, match.mark[1] - y), 30)
        self.assertIsNone(match.caos.laser)

    def test_canhao_empurra_e_o_mergulho_anula(self):
        match, p1, p2, inp = partida("tanque")
        c = match.caos
        c.ball = {"canhao": True}
        shot = {"kind": "golpe", "q": 1.0, "volley": False, "tx": 0, "ty": 0, "miss": False, "speed": 10.0,
                "flight": None, "clearance": 12, "spin": (0.5, 0.7)}
        c.shot(p2, shot)
        self.assertLess(shot["speed"], 10.0)
        self.assertGreater(p2.knock[0], 0)                                 # empurrado para trás (lado 1: +x)
        p2.knock = [0.0, 0.0]
        shot.update(kind="mergulho", speed=10.0)
        c.shot(p2, shot)
        self.assertEqual(shot["speed"], 10.0)

    def test_grau_muda_de_lado_no_quique(self):
        match, p1, p2, inp = self.armado("aryel")
        self.assertIn("grau", match.caos.ball)
        before = match.ball.vy
        ate(match, lambda: match.bounces >= 1, [inp], 200)
        self.assertTrue(before * match.ball.vy < 0 or abs(before) <= 1.2)

    def test_bola_fantasma_some_mas_a_sombra_e_o_x_ficam(self):
        match, p1, p2, inp = self.armado("fantasma")
        a, z = match.caos.ball["fantasma"]
        self.assertTrue(ate(match, lambda: match.frame >= a + 6, [inp], 200))
        self.assertEqual(match.ball.cloak, 1.0)
        self.assertIsNotNone(match.caos.mark_at())                         # o X continua

    def test_bomba_explode_e_esconde(self):
        match, p1, p2, inp = self.armado("aryel_corrompido")
        ate(match, lambda: match.bounces >= 1, [inp], 200)
        c = match.caos
        self.assertTrue(c.smoke)
        self.assertTrue(c.is_blind(1))
        self.assertIsNone(c.mark_at())
        self.assertIsNone(match.spot_for(p2))
        self.assertIsNotNone(match.spot_for(p2, raw=True))

    def test_zigue_zague_no_ar_e_quica_no_lugar(self):
        match, p1, p2, inp = self.armado("faisca")
        mark = match.mark
        path = {match.path_frame + i: (x, y) for i, (x, y, z, b) in enumerate(match.path)}
        far = 0.0
        while match.bounces == 0 and not match.dead:
            run(match, 1, [inp])
            if match.frame in path:
                far = max(far, abs(match.ball.y - path[match.frame][1]))
        self.assertGreater(far, 15)                                        # saiu do caminho no ar
        self.assertLess(math.hypot(match.ball.x - mark[0], match.ball.y - mark[1]), 25)

    def test_bola_eletrica_da_choque_no_voleio(self):
        match, p1, p2, inp = partida("trovao")
        c = match.caos
        c.ball = {"eletrica": True}
        shot = {"kind": "golpe", "q": 1.0, "volley": True, "tx": 0, "ty": 0, "miss": False, "speed": 10.0,
                "flight": None, "clearance": 12, "spin": (0.5, 0.7)}
        c.shot(p2, shot)
        self.assertEqual(p2.stun_timer, S.SHOCK)
        p2.stun_timer = 0
        shot["volley"] = False
        c.shot(p2, shot)                                                   # deixou quicar: nada
        self.assertEqual(p2.stun_timer, 0)

    def test_caneta_mostra_o_x_do_lado_errado(self):
        match, p1, p2, inp = self.armado("ginga", alvo=(560, C.MID_Y + 150))
        fake = match.caos.mark_at()
        self.assertNotEqual(round(fake[1]), round(match.mark[1]))
        self.assertEqual(round(fake[0]), round(match.mark[0]))
        run(match, S.CANETA_FRAMES + 1, [inp])
        self.assertEqual(match.caos.mark_at(), match.mark)

    def test_faro_de_ponto_vai_longe_do_adversario(self):
        match, p1, p2, inp = partida("matador")
        p2.y = C.MID_Y + 180
        cheio(match, p1)
        random.seed(1)
        bola(match, 1, (560, C.MID_Y))
        p2.y = C.MID_Y + 180
        self.assertTrue(bate(match, inp))
        self.assertLess(match.mark[1], C.MID_Y - 100)                      # foi para o outro lado

    def test_virus_vira_duas_bolas(self):
        match, p1, p2, inp = self.armado("albeguinio_corrompido")
        d = match.caos.decoy
        self.assertIsNotNone(d)
        self.assertEqual(d["side"], 1)
        self.assertIsNotNone(d["mark"])
        ate(match, lambda: match.caos.decoy is None, [inp], 300)
        self.assertIsNone(match.caos.decoy)                                # a falsa some no quique

    def test_virus_tira_o_ima_da_pessoa(self):
        match, p1, p2, inp = partida("velocista", "albeguinio_corrompido")
        c = match.caos
        cheio(match, p2)
        random.seed(3)
        bola(match, 1, (560, C.MID_Y + 60))                                # a bola vem para o P1 (pessoa)
        c._spawn_decoy(p2, {"tx": 560, "ty": C.MID_Y + 60})
        self.assertIsNone(match.spot_for(p1))
        self.assertIsNotNone(match.spot_for(p1, raw=True))


class TempoTest(unittest.TestCase):
    """Os SUPERs de tempo: valem uns segundos com a bola em jogo."""

    def test_arrancada_turbo_por_4_segundos(self):
        match, p1, p2, inp = partida("velocista")
        reach = match.reach_of(p1)
        cheio(match, p1)
        bola(match, 1, (500, C.MID_Y))
        run(match, 2, [inp])
        self.assertGreater(p1.sprint_timer, 0)
        self.assertGreater(match.reach_of(p1), reach)
        p1.t_sup = 3
        run(match, 4, [inp])
        self.assertEqual(p1.t_sup, 0)
        self.assertEqual(p1.sprint_timer, 0)

    def test_tempo_nao_corre_fora_do_rali(self):
        match, p1, p2, inp = partida("tita")
        cheio(match, p1)
        left = p1.t_sup
        match.state = "saque"
        match.caos.step()
        self.assertEqual(p1.t_sup, left)

    def test_gigante_alcanca_mais(self):
        match, p1, p2, inp = partida("tita")
        reach, top = match.reach_of(p1), match.top_of(p1)
        cheio(match, p1)
        match.state = "rali"
        match.caos.step()
        self.assertGreater(p1.giant_timer, 0)
        self.assertEqual(match.reach_of(p1), reach + S.GIANT_REACH)
        p1.x = C.NET_X - 100
        match.bounces = 1
        self.assertEqual(match.top_of(p1), T.SMASH_Z + S.GIANT_TOP)

    def test_chao_congelado_escorrega(self):
        def andar(gelo):
            match, p1, p2, inp = partida("velocista", "geada")
            if gelo:
                cheio(match, p2)
            match.state = "rali"
            match.pause = 0
            inp.stick = (0.0, 1.0)
            run(match, 30, [inp])
            inp.stick = (0.0, -1.0)
            run(match, 8, [inp])
            return p1.vy
        self.assertLess(andar(False), 0)                                    # sem gelo já virou
        self.assertGreater(andar(True), 0)                                  # no gelo ainda escorrega

    def test_hack_tira_o_x_e_o_ima(self):
        match, p1, p2, inp = partida("velocista", "albeguinio")
        cheio(match, p2)
        self.assertEqual(match.assist_of(p1).magnet, 0.0)
        bola(match, 1, (500, C.MID_Y))
        self.assertIsNone(match.caos.mark_at())
        self.assertGreater(match.caos.cpu_timing(p1), 1.0)

    def test_exo_levanta_na_hora_e_anda_devagar_para_frente(self):
        match, p1, p2, inp = partida("borba")
        self.assertEqual(match.caos.dive_down(p1, T.DIVE_DOWN), T.DIVE_DOWN)
        cheio(match, p1)
        self.assertEqual(match.caos.dive_down(p1, T.DIVE_DOWN), 4)
        match.state = "rali"
        p1.vx = 4.0
        x = p1.x
        match.caos.after_move(p1)
        self.assertAlmostEqual(p1.x, x - 4.0 * (1 - S.EXO_FORWARD))

    def test_paredao_devolve_a_bola_baixa_no_meio(self):
        match, p1, p2, inp = partida("paredao")
        cheio(match, p1)
        random.seed(4)
        bola(match, 1, (500, C.MID_Y + 20))
        hits = p1.t_shots
        ate(match, lambda: match.hitter == 0 or match.dead, [inp], 200)
        self.assertEqual(match.hitter, 0)
        self.assertEqual(p1.t_shots, hits + 1)
        self.assertGreater(match.ball.vx, 0)                               # voltou para o outro lado

    def test_balao_passa_por_cima_do_paredao(self):
        match, p1, p2, inp = partida("paredao")
        cheio(match, p1)
        b = match.ball
        bola(match, 1, (450, C.MID_Y))
        b.vx, b.vy, b.vz, _ = T.plan_shot(b.x, b.y, b.z, 450, C.MID_Y, 6.0, clearance=200)
        match._launched(p2)
        ate(match, lambda: match.bounces >= 1 or match.dead, [inp], 300)
        self.assertEqual(match.hitter, 1)                                  # o muro não pegou

    def test_overclock_dobra_a_forca_e_erra_1_em_3(self):
        match, p1, p2, inp = partida("borba_corrompido")
        cheio(match, p1)
        random.seed(8)
        misses = 0
        for _ in range(300):
            shot = {"kind": "golpe", "q": 1.0, "volley": False, "tx": 0, "ty": 0, "miss": False, "speed": 10.0,
                    "flight": None, "clearance": 12, "spin": (0.5, 0.7)}
            match.caos.shot(p1, shot)
            misses += shot["miss"]
        self.assertAlmostEqual(shot["speed"], 18.0)
        self.assertTrue(80 < misses < 120, misses)


class AutoTest(unittest.TestCase):
    """SOMBRA, GANCHO, SMASH VOADOR e o SAQUE DO FIM."""

    def test_sombra_some_e_aparece_no_ponto_de_bater(self):
        match, p1, p2, inp = partida("ninja")
        cheio(match, p1)
        p1.x, p1.y = C.LEFT + 60, C.MID_Y - 150
        bola(match, 1, (560, C.MID_Y + 150), speed=9.0)
        self.assertGreater(p1.t_shadow, 0)
        self.assertEqual(p1.cloak, 1.0)
        run(match, S.SHADOW_FRAMES + 1, [inp])
        spot = match.spot_for(p1, raw=True)
        self.assertLess(math.hypot(p1.x - spot[0], p1.y - spot[1]), 30)
        self.assertGreater(p1.t_armed, 0)
        self.assertEqual(match.timing_error(p1), 0)                        # já no tempo
        self.assertTrue(ate(match, lambda: match.hitter == 0, [inp], 200))

    def test_sombra_nao_da_tempo_na_chapada(self):
        match, p1, p2, inp = partida("ninja")
        cheio(match, p1)
        p1.x, p1.y = C.LEFT + 60, C.MID_Y - 150
        match.ball.hot = "chapada"
        b = match.ball
        b.held_by = None
        b.x, b.y, b.z = p2.x - 10, p2.y, 40.0
        b.vx, b.vy, b.vz, _ = T.plan_shot(b.x, b.y, b.z, 560, C.MID_Y + 150, 19.0)
        match.state, match.serving, match.dead = "rali", False, False
        match._launched(p2)
        match.caos._trigger_shadow(p1)
        self.assertEqual(p1.t_shadow, 0)
        self.assertTrue(match.caos.on_for(p1, "sombra"))                   # continua armada

    def test_gancho_puxa_a_bola_longe(self):
        match, p1, p2, inp = partida("pirata")
        cheio(match, p1)
        p1.x, p1.y = 420, C.MID_Y - 170
        bola(match, 1, (470, C.MID_Y + 40), speed=10.0)
        self.assertTrue(ate(match, lambda: match.hitter == 0 or match.dead, [], 300))
        self.assertEqual(match.hitter, 0)
        self.assertIsNotNone(match.caos.chain)
        self.assertFalse(match.caos.on_for(p1))                            # uma vez só

    def test_smash_voador_crava_bola_alta(self):
        match, p1, p2, inp = partida("cauanzera")
        cheio(match, p1)
        b = match.ball
        b.held_by = None
        b.hidden = False
        b.x, b.y, b.z = p1.x + 40, p1.y, 120.0
        b.vx, b.vy, b.vz = -1.0, 0.0, -1.0
        match.state, match.serving, match.dead = "rali", False, False
        match.hitter, match.target, match.bounces = 1, 0, 1
        match.caos.step()
        self.assertEqual(match.hitter, 0)
        self.assertGreater(p1.t_fly, 0)
        self.assertEqual(p1.t_kinds.get("smash"), 1)
        self.assertGreater(match.tslow, 0)

    def test_saque_do_fim_some_e_reaparece_quicando(self):
        match, p1, p2, inp = partida("cauanzera_corrompido")
        self.assertIs(match.server, p1)
        cheio(match, p1)
        random.seed(6)
        match.toss(p1)
        ate(match, lambda: match.frame >= match.toss_apex(), [inp], 60)
        match.serve(p1)
        c = match.caos
        run(match, 6, [inp])
        self.assertTrue(match.ball.vanish)
        self.assertTrue(c.is_blind(1))
        self.assertIsNone(c.mark_at())
        ate(match, lambda: match.bounces >= 1 or match.dead, [inp], 200)
        self.assertEqual(match.bounces, 1)                                 # caiu na caixa
        run(match, 1, [inp])
        self.assertFalse(match.ball.vanish)
        self.assertFalse(c.is_blind(1))


class FogoTest(unittest.TestCase):
    def test_raquete_em_fogo_com_3_pontos_seguidos(self):
        match, p1, p2, inp = partida()
        c = match.caos
        for _ in range(2):
            c.point(0, "PONTO!")
        self.assertFalse(p1.t_fire)
        c.point(0, "PONTO!")
        self.assertTrue(p1.t_fire)
        shot = {"kind": "golpe", "q": 1.0, "volley": False, "tx": 0, "ty": 0, "miss": False, "speed": 10.0,
                "flight": None, "clearance": 12, "spin": (0.5, 0.7)}
        c.shot(p1, shot)
        self.assertAlmostEqual(shot["speed"], 10.0 * S.FIRE_SPEED)
        c.point(1, "FORA!")
        self.assertFalse(p1.t_fire)                                        # perdeu um ponto: apagou

    def test_rali_quente_acelera(self):
        match, p1, p2, inp = partida()
        c = match.caos
        match.rally = 9
        self.assertEqual(c.heat(), 1.0)
        match.rally = 10
        self.assertGreater(c.heat(), 1.0)
        match.rally = 60
        self.assertEqual(c.heat(), S.HOT_MAX)


class TelasTest(unittest.TestCase):
    def test_cartao_da_escolha_mostra_o_super_e_o_contra(self):
        from soulstrike.scenes.select import CharSelectScene
        g = game()
        g.session = Session("tenis1", [SlotSetup(1, char=0), SlotSetup(2, char=1, cpu=True)])
        scene = CharSelectScene(g)
        old = settings.get("tenis_limpo")
        try:
            settings.change("tenis_limpo", False)
            blocks = scene._card_blocks(CHARACTERS[INDEX["paredao"]])
            self.assertEqual(blocks[0][0], "SUPER: PAREDÃO NA REDE")
            self.assertEqual(blocks[1][0], "CONTRA:")
            labels = [r[0] for r in scene.rule_rows()]
            self.assertIn("SUPERS", labels)
            row = next(r for r in scene.rule_rows() if r[0] == "SUPERS")
            row[2]()
            self.assertTrue(settings.get("tenis_limpo"))
            self.assertEqual(scene._card_blocks(CHARACTERS[0])[0][0], "TÊNIS LIMPO")
        finally:
            settings.change("tenis_limpo", old)

    def test_novidades_e_tv(self):
        import pygame
        from soulstrike.novidades import NEWS
        from soulstrike.scenes import plantao
        self.assertIn("1.69.0", NEWS)              # a 1.70.0 (entrada em quadra) veio depois
        self.assertEqual(NEWS["1.69.0"][0]["tv"], "tenis_super")
        g = game()
        screen = pygame.Surface((960, 540))
        rect = pygame.Rect(100, 60, 560, 320)
        for t in (0, 60, 160, 3300):
            plantao.FOOTAGE["tenis_super"](screen, g.ui, rect, t)

    def test_simulacao_com_supers(self):
        from soulstrike.tenis_simulacao import simulate
        r = simulate(game(), "alta", 12, seed=2, char_a=INDEX["tita"], char_b=INDEX["geada"], limpo=False)
        self.assertEqual(r["pontos"], 12)


if __name__ == "__main__":
    unittest.main()
