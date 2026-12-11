"""Modo TÊNIS, etapa 1: placar, física da bola, saque, golpe no tempo, CPU, simulação e menus."""
import random
import unittest
from pathlib import Path

from apoio import FakeInput, game, run

from soulstrike import settings
from soulstrike import tenis as T
from soulstrike.data import CHARACTERS
from soulstrike.session import MODES, Session, SlotSetup
from soulstrike.tenis_placar import Placar

INDEX = {c.key: i for i, c in enumerate(CHARACTERS)}
ROOT = Path(__file__).resolve().parent.parent


class Parado:
    def update(self, me, match):
        me.steer(0, 0)


def partida(assist="alta", placar="normal", human=True, cpu_ai=False):
    """1 x 1: P1 (lado 0) num controle falso e o P2 (lado 1) parado ou com a CPU."""
    g = game()
    old = settings.get("tenis_assistencia"), settings.get("tenis_placar")
    settings.change("tenis_assistencia", assist)
    settings.change("tenis_placar", placar)
    try:
        g.session = Session("tenis1", [SlotSetup(1, char=INDEX["velocista"]),
                                       SlotSetup(2, char=INDEX["geada"], cpu=True)])
        match = T.TennisMatch(g, g.session)
    finally:
        settings.change("tenis_assistencia", old[0])
        settings.change("tenis_placar", old[1])
    p1, p2 = match.side_player(0), match.side_player(1)
    inp = FakeInput()
    if human:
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


class PlacarTest(unittest.TestCase):
    def test_game_normal_15_30_40(self):
        p = Placar("normal")
        self.assertEqual((p.call(0), p.call(1)), ("0", "0"))
        for esperado in ("15", "30", "40"):
            self.assertEqual(p.point(0), "ponto")
            self.assertEqual(p.call(0), esperado)
        self.assertEqual(p.point(0), "game")
        self.assertEqual(p.games, [1, 0])
        self.assertEqual(p.server, 1)                      # o saque troca a cada game

    def test_40_iguais_ponto_decisivo(self):
        p = Placar("normal")
        for _ in range(3):
            p.point(0)
            p.point(1)
        self.assertTrue(p.decisive)
        self.assertEqual(p.point(1), "game")               # sem vantagem: quem fizer, leva
        self.assertEqual(p.games, [0, 1])

    def test_set_ate_4_e_tie_break_em_3_a_3(self):
        p = Placar("normal")
        for _ in range(3):
            for side in (0, 1):
                for _ in range(4):
                    p.point(side)
        self.assertEqual(p.games, [3, 3])
        self.assertTrue(p.tiebreak)
        for _ in range(6):
            p.point(0)
            p.point(1)
        self.assertIsNone(p.winner)                        # 6 a 6: precisa de 2 de diferença
        p.point(0)
        self.assertEqual(p.point(0), "fim")
        self.assertEqual(p.winner, 0)
        self.assertEqual(p.games, [4, 3])

    def test_4_a_1_acaba(self):
        p = Placar("normal")
        for side in (0, 1, 0, 0, 0):
            for _ in range(4):
                p.point(side)
        self.assertEqual(p.winner, 0)
        self.assertEqual(p.games, [4, 1])

    def test_saque_no_tie_break_1_e_depois_2(self):
        p = Placar("relampago", first_server=0)
        servers = [p.server]
        for i in range(6):
            p.point(i % 2)
            servers.append(p.server)
        self.assertEqual(servers, [0, 1, 1, 0, 0, 1, 1])

    def test_relampago_ate_11_com_2_de_diferenca(self):
        p = Placar("relampago")
        for _ in range(10):
            p.point(0)
            p.point(1)
        self.assertIsNone(p.winner)
        p.point(1)
        self.assertEqual(p.point(1), "fim")
        self.assertEqual(p.winner, 1)

    def test_lado_do_saque_segue_os_pontos(self):
        p = Placar("normal")
        self.assertTrue(p.deuce_side)
        p.point(0)
        self.assertFalse(p.deuce_side)


class BolaTest(unittest.TestCase):
    def test_golpe_planejado_quica_no_alvo_e_passa_a_rede(self):
        x0, y0, z0 = T.TCourt.LEFT - 30, 520, 40
        tx, ty = 1300, 420
        vx, vy, vz, frames = T.plan_shot(x0, y0, z0, tx, ty, T.BASE_SPEED)
        path = T.predict(x0, y0, z0, vx, vy, vz)
        first = next(p for p in path if p[3] >= 1)
        self.assertAlmostEqual(first[0], tx, delta=T.BASE_SPEED)
        self.assertAlmostEqual(first[1], ty, delta=6)
        # passando pela rede, a bola está acima dela com folga
        at_net = min(path, key=lambda p: abs(p[0] - T.TCourt.NET_X))
        self.assertGreater(at_net[2], T.TCourt.NET_H)

    def test_ponto_certo_e_depois_do_quique(self):
        vx, vy, vz, _ = T.plan_shot(300, 500, 40, 1300, 500, T.BASE_SPEED)
        path = T.predict(300, 500, 40, vx, vy, vz)
        i = T.ideal_contact(path)
        self.assertIsNotNone(i)
        self.assertEqual(path[i][3], 1)                    # já quicou uma vez
        self.assertLess(path[i][2], T.REACH_Z)             # ao alcance da raquete
        self.assertLess(path[i][0], T.TCourt.W - 60)       # antes da grade

    def test_quadra_de_simples_e_caixas(self):
        C = T.TCourt
        self.assertTrue(C.in_singles(1, 1400, C.MID_Y + C.HALF))       # a linha conta
        self.assertFalse(C.in_singles(1, 1400, C.MID_Y + C.HALF + 20))
        self.assertFalse(C.in_singles(1, C.RIGHT + 30, C.MID_Y))
        x0, y0, x1, y1 = C.service_box(1, upper=True)
        self.assertEqual((x0, x1), (C.NET_X, C.NET_X + C.SERVICE))
        self.assertEqual(y1, C.MID_Y)


class SaqueTest(unittest.TestCase):
    def test_p1_saca_com_a_barrinha_e_cai_na_caixa(self):
        match, p1, p2, inp = partida()
        self.assertIs(match.server, p1)
        self.assertEqual(match.state, "saque")
        inp.tap("attack")
        run(match, 1, [inp])
        self.assertEqual(match.state, "lance")
        ate(match, lambda: match.frame >= match.toss_apex(), [inp])
        inp.tap("attack")                                  # no alto: saque perfeito
        run(match, 1, [inp])
        self.assertEqual(match.state, "rali")
        self.assertTrue(match.serving)
        self.assertIsNotNone(match.mark)
        upper = p1.y > T.TCourt.MID_Y
        x0, y0, x1, y1 = T.TCourt.service_box(1, upper)
        mx, my = match.mark
        self.assertTrue(x0 <= mx <= x1 and y0 <= my <= y1, match.mark)
        self.assertTrue(ate(match, lambda: match.bounces >= 1, [inp]))
        self.assertEqual(p1.t_serves_in, 1)

    def test_sem_o_2o_toque_a_bola_volta_para_a_mao(self):
        match, p1, _, inp = partida()
        inp.tap("attack")
        run(match, 1, [inp])
        self.assertTrue(ate(match, lambda: match.state == "saque", [inp], 200))
        self.assertIs(match.ball.held_by, p1)
        self.assertFalse(match.second)                     # não conta como falta

    def test_dupla_falta_e_ponto_de_quem_recebe(self):
        match, p1, p2, inp = partida()
        match._fault("FORA!")
        self.assertTrue(match.second)
        self.assertEqual(match.banner[0], "FALTA!")
        run(match, T.FAULT_PAUSE + 1, [inp])
        self.assertEqual(match.state, "saque")
        self.assertTrue(match.second)
        match._fault("REDE!")
        self.assertEqual(match.placar.points, [0, 1])
        self.assertEqual(match.banner[0], "DUPLA FALTA!")
        self.assertEqual(p1.t_faults, 2)

    def test_quem_saca_fica_atras_da_linha(self):
        match, p1, _, inp = partida()
        inp.stick = (1.0, 0.0)
        run(match, 30, [inp])
        self.assertLess(p1.x, T.TCourt.LEFT)


class RaliTest(unittest.TestCase):
    def _bola_vindo(self, match, de=1):
        """A CPU (lado 1) bate uma bola boa para o meio do fundo do lado 0."""
        b = match.ball
        b.held_by = None
        f = match.side_player(de)
        b.x, b.y, b.z = f.x - 10, T.TCourt.MID_Y, 40.0
        b.vx, b.vy, b.vz, _ = T.plan_shot(b.x, b.y, b.z, 500, T.TCourt.MID_Y + 60, T.BASE_SPEED)
        match.state = "rali"
        match.serving = False
        match._launched(f)

    def test_apertar_na_hora_devolve_para_dentro(self):
        random.seed(5)
        match, p1, p2, inp = partida()
        self._bola_vindo(match)
        ideal = match.ideal
        self.assertIsNotNone(ideal)
        # o ímã leva o P1 para o ponto certo; ele aperta no tempo perfeito
        self.assertTrue(ate(match, lambda: match.frame >= ideal[2] - T.SWING_LEAD - 1, [inp], 400))
        inp.tap("attack")
        self.assertTrue(ate(match, lambda: match.hitter == 0, [inp], 60))
        self.assertEqual(match.target, 1)
        self.assertEqual(p1.t_shots, 1)
        self.assertTrue(T.TCourt.in_singles(1, *match.mark))

    def test_sem_apertar_a_bola_passa_e_e_ponto_de_quem_bateu(self):
        match, p1, p2, inp = partida()
        self._bola_vindo(match)
        self.assertTrue(ate(match, lambda: match.state == "ponto", [inp], 400))
        self.assertEqual(match.placar.points, [0, 1])

    def test_bola_fora_e_ponto_do_outro(self):
        match, p1, p2, inp = partida()
        b = match.ball
        b.held_by = None
        b.x, b.y, b.z = 400, T.TCourt.MID_Y, 40.0
        b.vx, b.vy, b.vz, _ = T.plan_shot(b.x, b.y, b.z, T.TCourt.RIGHT + 80, T.TCourt.MID_Y, T.BASE_SPEED)
        match.state = "rali"
        match.serving = False
        match._launched(p1)
        self.assertTrue(ate(match, lambda: match.state == "ponto", [inp], 300))
        self.assertEqual(match.placar.points, [0, 1])
        self.assertEqual(match.call[0], "FORA!")
        self.assertEqual(p1.t_errors, 1)

    def test_bola_na_rede_e_ponto_do_outro(self):
        match, p1, p2, inp = partida()
        b = match.ball
        b.held_by = None
        b.x, b.y, b.z = 700, T.TCourt.MID_Y, 10.0
        b.vx, b.vy, b.vz = 12.0, 0.0, 0.5
        match.state = "rali"
        match.serving = False
        match._launched(p1)
        self.assertTrue(ate(match, lambda: match.state == "ponto", [inp], 120))
        self.assertEqual(match.call[0], "REDE!")
        self.assertEqual(match.placar.points, [0, 1])

    def test_ninguem_passa_da_rede(self):
        match, p1, _, inp = partida()
        match.state = "rali"
        p1.x = T.TCourt.NET_X - 40
        inp.stick = (1.0, 0.0)
        run(match, 40, [inp])
        self.assertLess(p1.x, T.TCourt.NET_X)


class CpuTest(unittest.TestCase):
    def test_cpu_contra_cpu_joga_um_relampago_inteiro(self):
        random.seed(2)
        match, p1, p2, _ = partida(placar="relampago", human=False, cpu_ai=True)
        match.controllers[p1] = T.TennisAI("normal", rng=random.Random(1))
        match.controllers[p2].rng = random.Random(2)
        for _ in range(60000):
            match.update()
            if match.finished:
                break
        self.assertTrue(match.finished)
        self.assertIsNotNone(match.placar.winner)
        self.assertGreaterEqual(max(match.placar.points), 11)
        self.assertGreater(match.longest, 2)               # teve rali de verdade

    def test_trocar_a_dificuldade_no_meio(self):
        from soulstrike.host import ai_class, set_difficulty
        match, p1, p2, _ = partida(cpu_ai=True)
        self.assertIs(ai_class(match), T.TennisAI)
        g = game()
        set_difficulty(g, match, "dificil")
        self.assertEqual(match.controllers[p2].difficulty, "dificil")
        self.assertEqual(match.assist_of(p2), T.CPU_ASSIST["dificil"])


class SimulacaoTest(unittest.TestCase):
    """As metas do plano (bola volta dentro 95/85/70%), medidas com uma pessoa simulada."""

    def test_assistencia_alta_media_e_desligada(self):
        from soulstrike.tenis_simulacao import simulate
        g = game()
        alta = simulate(g, "alta", points=50, seed=1)
        media = simulate(g, "media", points=50, seed=1)
        desligada = simulate(g, "desligada", points=50, seed=1)
        self.assertGreaterEqual(alta["bola_dentro"], 0.88)
        self.assertGreaterEqual(media["bola_dentro"], 0.72)
        self.assertGreaterEqual(desligada["bola_dentro"], 0.5)
        self.assertGreater(alta["bola_dentro"], desligada["bola_dentro"])
        self.assertGreater(alta["troca_media"], desligada["troca_media"])
        self.assertGreaterEqual(alta["troca_media"], 6)


class MenuTest(unittest.TestCase):
    def test_cartao_tenis_teste_no_menu(self):
        from soulstrike.scenes.menus import CATEGORY_KEYS, COVER_SCENES, MODE_GROUPS, MODE_TEXT, category_of
        self.assertIn("tenis", CATEGORY_KEYS)
        self.assertEqual(category_of("tenis1"), "tenis")
        self.assertIn("tenis1", MODE_TEXT)
        self.assertIn("tenis", COVER_SCENES)
        self.assertIn("tenis1", [m for _, ms in MODE_GROUPS["tenis"] for m in ms])
        self.assertTrue(MODES["tenis1"]["tennis"])

    def test_sem_o_p2_a_cpu_entra(self):
        from soulstrike.scenes.menus import start_mode
        g = game()
        start_mode(g, "tenis1")
        self.assertTrue(g.session.tennis)
        self.assertEqual([s.cpu for s in g.session.slots], [False, True])

    def test_partida_vem_do_create_match(self):
        from soulstrike.matches import create_match
        g = game()
        g.session = Session("tenis1", [SlotSetup(1), SlotSetup(2, cpu=True)])
        self.assertIsInstance(create_match(g, g.session), T.TennisMatch)

    def test_regras_na_pausa_so_a_assistencia(self):
        from soulstrike.host import change_rule, rules
        match, *_ = partida(cpu_ai=True)
        g = game()
        keys = [r[0] for r in rules(g, match)]
        self.assertIn("tenis_assistencia", keys)
        self.assertNotIn("tenis_placar", keys)
        old = settings.get("tenis_assistencia")
        try:
            change_rule(g, match, "tenis_assistencia", "desligada")
            self.assertEqual(match.assist, T.TENNIS_ASSIST["desligada"])
        finally:
            settings.change("tenis_assistencia", old)

    def test_celular_e_estatisticas(self):
        from soulstrike import resumo, stats
        self.assertEqual(stats.category("tenis1"), "tenis")
        match, p1, *_ = partida()
        p1.t_winners, p1.t_aces, p1.t_errors = 3, 1, 2
        lines = dict(resumo._lines(p1, "tenis", False))
        self.assertEqual(lines, {"WINNERS": "3", "ACES": "1", "ERROS": "2"})
        js = (ROOT / "web" / "static" / "controller.js").read_text(encoding="utf-8")
        self.assertIn("tennisPad", js)
        self.assertIn('"GOLPE"', js)

    def test_desenha_sem_erro(self):
        import pygame
        g = game()
        match, p1, *_ = partida()
        screen = pygame.Surface((960, 540))
        match.draw(screen, g.ui)
        inp = FakeInput()
        match.controllers[p1] = inp
        inp.tap("attack")
        run(match, 10, [inp])
        match.draw(screen, g.ui)                          # com a barrinha do saque
        match._point(0, "FORA!", error=1)
        match.draw(screen, g.ui)                          # com a IARA e a faixa


if __name__ == "__main__":
    unittest.main()
