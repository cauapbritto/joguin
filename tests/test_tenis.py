"""Modo TÊNIS: placar, física da bola, saque, golpe no tempo, golpes especiais (etapa 2), CPU, simulação e menus."""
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


def partida(assist="alta", placar="normal", human=True, cpu_ai=False, quadra=None):
    """1 x 1: P1 (lado 0) num controle falso e o P2 (lado 1) parado ou com a CPU."""
    g = game()
    old = settings.get("tenis_assistencia"), settings.get("tenis_placar")
    settings.change("tenis_assistencia", assist)
    settings.change("tenis_placar", placar)
    try:
        g.session = Session("tenis1", [SlotSetup(1, char=INDEX["velocista"]),
                                       SlotSetup(2, char=INDEX["geada"], cpu=True)])
        if quadra is not None:
            g.session.map_key = quadra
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


def bola_vindo(match, de=1, alvo=(500, T.TCourt.MID_Y + 60), z=40.0):
    """O lado `de` bate uma bola boa para o lado 0 (por padrão no meio do fundo)."""
    b = match.ball
    b.held_by = None
    f = match.side_player(de)
    b.x, b.y, b.z = f.x - 10, T.TCourt.MID_Y, z
    b.vx, b.vy, b.vz, _ = T.plan_shot(b.x, b.y, b.z, alvo[0], alvo[1], T.BASE_SPEED)
    match.state = "rali"
    match.serving = False
    match._launched(f)


def bate_na_hora(match, inp, action="attack", stick=(0.0, 0.0)):
    """Espera o aperto perfeito e aperta `action` (o ímã leva o P1 até a bola)."""
    ideal = match.ideal
    assert ate(match, lambda: match.frame >= ideal[2] - T.SWING_LEAD - 1, [inp], 400)
    inp.stick = stick
    inp.tap(action)
    return ate(match, lambda: match.hitter == 0, [inp], 60)


def altura_maxima(match):
    return max(z for _, _, z, b in match.path if b == 0)


class GolpesTest(unittest.TestCase):
    """Etapa 2: balão, curtinha, chapada, smash, voleio e mergulho."""

    def test_balao_sobe_alto_e_cai_fundo(self):
        random.seed(3)
        match, p1, p2, inp = partida()
        bola_vindo(match)
        self.assertTrue(bate_na_hora(match, inp, "special"))
        self.assertEqual(p1.t_kinds.get("balao"), 1)
        self.assertGreater(altura_maxima(match), 200)                     # passa alto por cima da rede
        self.assertGreater(abs(match.mark[0] - T.TCourt.NET_X), 450)       # e cai no fundo
        self.assertTrue(T.TCourt.in_singles(1, *match.mark, slack=40))

    def test_curtinha_cai_perto_da_rede_e_quase_nao_quica(self):
        random.seed(3)
        match, p1, p2, inp = partida()
        bola_vindo(match)
        self.assertTrue(bate_na_hora(match, inp, "dribble"))
        self.assertEqual(p1.t_kinds.get("curta"), 1)
        self.assertLess(abs(match.mark[0] - T.TCourt.NET_X), 260)
        self.assertLess(match.ball.keep, T.BOUNCE_KEEP)
        depois = [z for _, _, z, b in match.path if b == 1]
        self.assertLess(max(depois), 30)                                   # quica baixinho

    def test_chapada_segurando_e_soltando_na_hora(self):
        random.seed(3)
        match, p1, p2, inp = partida()
        bola_vindo(match)
        ideal = match.ideal
        perfeito = ideal[2] - T.SWING_LEAD
        self.assertTrue(ate(match, lambda: match.frame >= perfeito - 30, [inp], 400))
        inp.hold("attack")
        self.assertTrue(ate(match, lambda: p1.t_charging, [inp], 30))      # carregando
        self.assertTrue(ate(match, lambda: match.frame >= perfeito, [inp], 40))
        self.assertEqual(p1.t_shots, 0)                                    # segurando, a raquete espera
        inp.release("attack")
        self.assertTrue(ate(match, lambda: match.hitter == 0, [inp], 40))
        self.assertEqual(p1.t_kinds.get("chapada"), 1)
        self.assertEqual(match.ball.hot, "chapada")
        self.assertGreater(abs(match.ball.vx), T.BASE_SPEED * 1.1)

    def test_toque_rapido_e_golpe_normal(self):
        random.seed(3)
        match, p1, p2, inp = partida()
        bola_vindo(match)
        self.assertTrue(bate_na_hora(match, inp))
        self.assertEqual(p1.t_kinds.get("golpe"), 1)
        self.assertIsNone(match.ball.hot)

    def test_perto_da_rede_o_ima_pega_de_voleio(self):
        random.seed(4)
        match, p1, p2, inp = partida()
        p1.x, p1.y = T.TCourt.NET_X - 220, T.TCourt.MID_Y + 40
        bola_vindo(match, alvo=(420, T.TCourt.MID_Y + 40))
        v = match.volley_point(p1)
        self.assertIsNotNone(v)                                            # o ponto é no ar, antes do quique
        self.assertLess(abs(match.spot_for(p1)[0] - v[0]), 10)
        self.assertTrue(ate(match, lambda: match.frame >= v[2] - T.SWING_LEAD - 1, [inp], 200))
        inp.tap("attack")
        self.assertTrue(ate(match, lambda: match.hitter == 0, [inp], 40))
        self.assertTrue(set(p1.t_kinds) & {"voleio", "smash"})
        self.assertEqual(p2.t_shots_in, 1)                                 # pegou no ar: a bola do outro valeu

    def test_bola_alta_perto_da_rede_vira_smash(self):
        random.seed(4)
        match, p1, p2, inp = partida()
        p1.x, p1.y = 760.0, float(T.TCourt.MID_Y)
        b = match.ball
        b.held_by = None
        b.x, b.y, b.z = 1200.0, float(T.TCourt.MID_Y), 60.0
        b.vx, b.vy, b.vz = -8.0, 0.0, 6.7
        match.state = "rali"
        match.serving = False
        match._launched(p2)
        v = match.volley_point(p1)
        self.assertIsNotNone(v)
        self.assertGreater(v[3], T.REACH_Z)                                # passa alta, mas ao alcance do pulo
        self.assertTrue(ate(match, lambda: match.frame >= v[2] - T.SWING_LEAD, [inp], 200))
        inp.tap("attack")
        self.assertTrue(ate(match, lambda: match.hitter == 0, [inp], 40))
        self.assertEqual(p1.t_kinds.get("smash"), 1)
        self.assertEqual(match.ball.hot, "smash")

    def test_balao_passa_por_cima_de_quem_esta_na_rede(self):
        random.seed(3)
        match, p1, p2, inp = partida()
        bola_vindo(match)
        self.assertTrue(bate_na_hora(match, inp, "special"))
        p2.x, p2.y = T.TCourt.NET_X + 200, match.mark[1]
        alto = [z for x, _, z, b in match.path if b == 0 and abs(x - p2.x) < 40]
        self.assertTrue(alto)
        self.assertGreater(min(alto), T.SMASH_Z)                           # nem o smash alcança

    def test_mergulho_alcanca_longe_e_deixa_no_chao(self):
        random.seed(3)
        match, p1, p2, inp = partida(assist="desligada")
        bola_vindo(match)
        ideal = match.ideal
        # o P1 fica parado longe do ponto certo (sem ímã) e mergulha na direção dele
        p1.x, p1.y = ideal[0] - 40, ideal[1] - 130
        self.assertTrue(ate(match, lambda: match.frame >= ideal[2] - 12, [inp], 400))
        inp.tap("dodge")
        self.assertTrue(ate(match, lambda: match.hitter == 0 or match.state == "ponto", [inp], 40))
        self.assertEqual(p1.t_kinds.get("mergulho"), 1)
        self.assertTrue(ate(match, lambda: p1.t_down > 0, [inp], 30))
        x, y = p1.x, p1.y
        inp.stick = (1.0, 0.0)
        run(match, 10, [inp])
        self.assertEqual((p1.x, p1.y), (x, y))                             # no chão não anda
        self.assertTrue(ate(match, lambda: p1.t_down == 0, [inp], 40))

    def test_cpu_escolhe_o_golpe_pela_jogada(self):
        match, p1, p2, _ = partida(cpu_ai=True)
        ai = T.TennisAI("dificil", rng=random.Random(1))
        bola_vindo(match, de=0, alvo=(1300, T.TCourt.MID_Y))
        p1.x = T.TCourt.NET_X - 150                                        # o P1 subiu à rede
        kinds = [ai._choose(p2, match, None)[1] for _ in range(60)]
        self.assertGreater(kinds.count("balao"), 30)
        p1.x = T.TCourt.LEFT - 20                                          # o P1 lá no fundo
        bola_vindo(match, de=0, alvo=(1100, T.TCourt.MID_Y))
        kinds = [ai._choose(p2, match, None)[1] for _ in range(80)]
        self.assertIn("curta", kinds)
        self.assertIn("chapada", kinds)

    def test_cpu_contra_cpu_usa_os_golpes(self):
        random.seed(6)
        match, p1, p2, _ = partida(placar="relampago", human=False, cpu_ai=True)
        match.controllers[p1] = T.TennisAI("dificil", rng=random.Random(3))
        match.controllers[p2] = T.TennisAI("dificil", rng=random.Random(4))
        for _ in range(60000):
            match.update()
            if match.finished:
                break
        self.assertTrue(match.finished)
        used = set(p1.t_kinds) | set(p2.t_kinds)
        self.assertTrue({"chapada", "balao"} <= used, used)

    def test_saque_so_no_golpe(self):
        match, p1, p2, inp = partida()
        self.assertIs(match.server, p1)
        self.assertFalse(match.press(p1, kind="balao"))
        self.assertEqual(match.state, "saque")
        self.assertTrue(match.press(p1))
        self.assertEqual(match.state, "lance")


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
        html = (ROOT / "web" / "templates" / "controller.html").read_text(encoding="utf-8")
        self.assertIn("tennis-only", html)
        for name in ("GOLPE", "BALÃO", "CURTA", "MERGULHO"):
            self.assertIn(f">{name}<", html)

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



class ArteTest(unittest.TestCase):
    """Gráficos: poses do tênis, raquete, marca do quique, olho da IARA e câmera lenta."""

    def test_herois_tem_as_poses_do_tenis(self):
        from soulstrike.assets import SPORT_POSES
        for pose in (("saque", 3), ("golpe_dir", 3), ("golpe_esq", 3), ("voleio", 2), ("smash", 3),
                     ("balao", 2), ("vibra", 2), ("lamenta", 1)):
            self.assertIn(pose, SPORT_POSES)
        s = game().assets.kit_sprites("velocista", 0)
        rest = s.hand("direita", "parado", 0)
        self.assertLess(s.hand("direita", "smash", 1)[1], rest[1] - 10)      # smash: mão lá no alto
        self.assertLess(s.hand("direita", "golpe_dir", 0)[0], 0)              # preparação: mão atrás
        self.assertGreater(s.hand("direita", "golpe_dir", 1)[0], rest[0])     # contato: mão à frente

    def test_prepara_bate_e_termina_de_lado(self):
        random.seed(5)
        match, p1, p2, inp = partida()
        bola_vindo(match)
        ideal = match.ideal
        self.assertTrue(ate(match, lambda: match.frame >= ideal[2] - T.SWING_LEAD - 1, [inp], 400))
        inp.tap("attack")
        run(match, 1, [inp])
        kind, i = p1._pose()
        self.assertIn(kind, ("golpe_dir", "golpe_esq"))
        self.assertEqual(i, 0)                                  # armado: preparação
        self.assertTrue(ate(match, lambda: match.hitter == 0, [inp], 60))
        self.assertTrue(ate(match, lambda: p1._pose() == (kind, 1), [inp], 3))     # contato
        self.assertTrue(ate(match, lambda: p1._pose() == (kind, 2), [inp], 12))    # terminação
        self.assertEqual(p1.facing, (1.0, 0.0))                 # golpeando de lado, para a rede
        self.assertEqual(p1._direction(), "direita")

    def test_saque_com_trofeu(self):
        match, p1, p2, inp = partida()
        inp.tap("attack")
        run(match, 2, [inp])
        self.assertEqual(match.state, "lance")
        self.assertEqual(p1._pose(), ("saque", 0))

    def test_fim_do_ponto_vibra_e_lamenta(self):
        match, p1, p2, inp = partida()
        match._point(0, "PONTO!")
        run(match, 1, [inp])
        self.assertEqual(p1._pose()[0], "vibra")
        self.assertEqual(p2._pose(), ("lamenta", 0))
        self.assertGreater(match.cheer, 0)                      # a torcida pula

    def test_raquete_gira_pelo_caminho_do_golpe(self):
        match, p1, *_ = partida()
        p1.t_anim, p1.t_swing_anim, p1.t_rang = "golpe_dir", T.SWING_ANIM, 250.0
        p1.sport_pose = match._pose_of(p1)
        self.assertEqual(p1.sport_pose, ("golpe_dir", 1))
        match._turn_racket(p1)
        self.assertTrue(80 < p1.t_rang < 180)                   # já passou por baixo (180), não por cima
        self.assertEqual(p1.t_rtrail, [250.0])                  # e deixa rastro
        for _ in range(10):
            match._turn_racket(p1)
        self.assertAlmostEqual(p1.t_rang, 80, delta=1)

    def test_marca_que_encosta_na_linha_vale(self):
        C = T.TCourt
        self.assertTrue(C.in_singles(1, C.RIGHT + T.SLACK_X - 1, C.MID_Y))
        self.assertFalse(C.in_singles(1, C.RIGHT + T.SLACK_X + 1, C.MID_Y))
        self.assertTrue(C.in_singles(0, 500, C.MID_Y - C.HALF - T.SLACK_Y + 1))
        self.assertFalse(C.in_singles(0, 500, C.MID_Y - C.HALF - T.SLACK_Y - 1))

    def test_quique_deixa_marca_que_some(self):
        match, p1, p2, inp = partida()
        bola_vindo(match)
        self.assertTrue(ate(match, lambda: bool(match.marks), [inp], 300))
        x, y, _ = match.marks[-1]
        self.assertTrue(T.TCourt.in_singles(0, x, y, slack=30))
        match.marks = [[x, y, T.MARK_LIFE - 1]]
        run(match, 1, [inp])
        self.assertEqual(match.marks, [])

    def _quase_na_linha(self, match, alvo):
        b = match.ball
        b.held_by = None
        f = match.side_player(1)
        b.x, b.y, b.z = f.x - 10, T.TCourt.MID_Y, 40.0
        b.vx, b.vy, b.vz, _ = T.plan_shot(b.x, b.y, b.z, alvo[0], alvo[1], T.BASE_SPEED)
        match.state = "rali"
        match.serving = False
        match._launched(f)

    def test_bola_quase_na_linha_abre_o_olho_da_iara(self):
        match, p1, p2, inp = partida()
        p1.y = T.TCourt.MID_Y - 200                              # longe: deixa a bola passar
        self._quase_na_linha(match, (T.TCourt.LEFT - T.SLACK_X + 2, T.TCourt.MID_Y + 100))
        self.assertTrue(ate(match, lambda: match.eye is not None, [inp], 300))
        self.assertTrue(match.eye["inside"])                    # a marca encostou na linha de fundo
        self.assertEqual(match.eye["axis"], "x")
        frame = match.frame
        run(match, T.EYE_FRAMES - 1, [inp])
        self.assertEqual(match.frame, frame)                    # a partida para
        run(match, 2, [inp])
        self.assertIsNone(match.eye)
        self.assertGreater(match.frame, frame)

    def test_bola_longe_da_linha_nao_abre_o_olho(self):
        match, p1, p2, inp = partida()
        p1.y = T.TCourt.MID_Y - 200
        self._quase_na_linha(match, (T.TCourt.LEFT + 120, T.TCourt.MID_Y + 100))
        self.assertTrue(ate(match, lambda: match.bounces >= 1, [inp], 300))
        self.assertIsNone(match.eye)
        self.assertEqual(match.eyes, 0)

    def test_ponto_que_fecha_o_game_em_camera_lenta(self):
        match, p1, p2, inp = partida()
        for _ in range(3):
            match.placar.point(0)
        match._point(0, "PONTO!")                               # 40 a 0 e ponto: game
        self.assertGreater(match.tslow, 0)
        self.assertEqual(match.slow_focus, ("game", p1))
        frame = match.frame
        run(match, 9, [inp])
        self.assertEqual(match.frame - frame, 3)                # um quadro do jogo a cada 3 da tela
        self.assertEqual(match.focus_points(), [(p1.x, p1.y - 30)])     # a câmera chega perto

    def test_aperto_na_camera_lenta_nao_se_perde(self):
        random.seed(5)
        match, p1, p2, _ = partida()
        inp = FakeInput()                                       # como o controle de verdade: o aperto
        match.controllers[p1] = inp                             # vale só no quadro de tela em que aconteceu
        bola_vindo(match)
        match._start_slow(30, ("game", p1))
        inp.tap("attack")
        match.update()                                          # quadro pulado pela câmera lenta
        inp.end_frame()
        self.assertIn("attack", match._latched.get(p1, ()))
        self.assertIsNone(p1.t_press)
        for _ in range(3):
            match.update()
            inp.end_frame()
        self.assertIsNotNone(p1.t_press)                        # o aperto guardado valeu

    def test_smash_em_camera_lenta_so_de_quem_joga(self):
        match, p1, p2, inp = partida()
        p2.x, p2.y = 1600, T.TCourt.MID_Y + 200
        match.mark = (1000, T.TCourt.MID_Y - 150)               # dentro e longe do P2
        match._maybe_slow_smash(p1)
        self.assertGreater(match.tslow, 0)
        match.tslow = 0
        match._maybe_slow_smash(p1)
        self.assertEqual(match.tslow, 0)                        # uma a cada 3 pontos
        match.stats["pontos"] += T.SLOW_EVERY_POINTS
        p1.x, p1.y = 300, T.TCourt.MID_Y + 200
        match.mark = (700, T.TCourt.MID_Y - 150)
        match._maybe_slow_smash(p2)
        self.assertEqual(match.tslow, 0)                        # smash da CPU: sem câmera lenta

    def test_desenha_estadio_olho_e_camera_lenta(self):
        import pygame
        g = game()
        match, p1, p2, inp = partida()
        screen = pygame.Surface((960, 540))
        match.marks = [[T.TCourt.RIGHT - 4, T.TCourt.MID_Y, 0]]
        match.cheer = 30
        match.eye = {"x": T.TCourt.RIGHT - 4, "y": T.TCourt.MID_Y, "axis": "x",
                     "edge": T.TCourt.RIGHT + T.LINE_W / 2, "inside": True, "t": 40}
        match._start_slow(30, ("game", p1))
        match.draw(screen, g.ui)
        match.eye = None
        match.camera.y = T.TCourt.H                             # lá embaixo: a outra arquibancada
        match.draw(screen, g.ui)


class EstadioTest(unittest.TestCase):
    """v1.66: torcida que segue a bola e reage, faixas, heróis na 1ª fila, gandulas, juízes e fotógrafos."""

    def test_arte_do_gerador(self):
        import json
        import pygame
        pecas = ROOT / "assets" / "pecas"
        info = json.loads((pecas / "torcida.json").read_text(encoding="utf-8"))
        atlas = pygame.image.load(str(pecas / "torcida.png"))
        cw, ch = info["cell"]
        self.assertEqual(info["states"], list(T.estadio.STATES))
        self.assertEqual(atlas.get_size(), (cw * 2 * len(info["states"]), ch * len(info["fans"])))
        self.assertEqual({f["time"] for f in info["fans"]}, {0, 1, None})     # camisa de cada time e neutras
        for name in ("gandula_a_agachado0", "gandula_b_de_pe1", "gandula_a_correndo3", "gandula_b_pegando0",
                     "gandula_a_jogando1", "juiz_linha_sentado0", "juiz_linha_braco0", "fotografo_mira0"):
            self.assertTrue((pecas / f"{name}.png").is_file(), name)

    def test_cabecas_seguem_a_bola(self):
        match, *_ = partida()
        c = match.crowd
        c.look_x = 400.0
        self.assertEqual(c.state_at(100, True, 0), "dir")          # a bola está à direita de quem senta em 100
        self.assertEqual(c.state_at(420, True, 0), "meio")
        self.assertEqual(c.state_at(900, False, 0), "esq")
        for _ in range(40):
            c.update(1500, False)
        self.assertGreater(c.look_x, 1450)                          # vai atrás da bola, com atraso
        row = c.top_rows[0]
        segs = c.segments(row, 0, T.TCourt.W, 0)
        self.assertEqual([s[2] for s in segs], ["dir", "meio", "esq"])
        for a, _, _ in segs[1:]:                                    # os cortes caem no vão entre dois torcedores
            self.assertIn(a, [round(m) for m in row.mids])

    def test_ponto_palmas_e_game_de_pe(self):
        match, *_ = partida()
        match._point(0, "PONTO!")
        self.assertEqual(match.crowd.react[0][0], "palmas")         # quem torce pelo lado 0 aplaude
        self.assertIsNone(match.crowd.react[1])
        match._point(0, "PONTO!")
        match._point(0, "PONTO!")
        match._point(0, "PONTO!")                                   # fecha o game
        self.assertEqual(match.crowd.react[0][0], "pe")
        self.assertEqual(match.crowd.react[1][0], "palmas")
        self.assertIn(match.crowd.state_at(200, True, 0), ("pe0", "pe1"))

    def test_uuh_na_bola_raspando_por_fora(self):
        match, *_ = partida()
        top, bottom = T.TCourt.MID_Y - T.TCourt.HALF, T.TCourt.MID_Y + T.TCourt.HALF
        court = (T.TCourt.NET_X, top, T.TCourt.RIGHT, bottom)
        far = T.TennisBall(T.TCourt.RIGHT + T.SLACK_X + 120, T.TCourt.MID_Y)
        match._check_line(far, court, 1, False)
        self.assertEqual(match.crowd.uuhs, 0)
        near = T.TennisBall(T.TCourt.RIGHT + T.SLACK_X + 20, T.TCourt.MID_Y)
        match._check_line(near, court, 1, False)
        self.assertIsNone(match.eye)                                # longe demais para o olho da IARA
        self.assertEqual(match.crowd.uuhs, 1)
        self.assertEqual(match.crowd.state_at(300, False, 0), "uuh")

    def test_ola_no_rali_longo(self):
        match, *_ = partida()
        match.state, match.rally = "rali", T.estadio.HOT_RALLY - 1
        run(match, 1)
        self.assertIsNone(match.crowd.ola)
        match.state, match.rally = "rali", T.estadio.HOT_RALLY
        run(match, 1)
        self.assertIsNotNone(match.crowd.ola)
        c = match.crowd
        c.ola = 600
        self.assertIn(c.state_at(600, True, 0), ("pe1",))
        self.assertIn(c.state_at(T.TCourt.W - 600, False, 0), ("pe1",))   # embaixo a OLA vai ao contrário
        for _ in range(300):
            c.update(900, False)
        self.assertIsNone(c.ola)
        self.assertEqual(c.olas, 1)

    def test_herois_de_fora_na_primeira_fila_e_faixas(self):
        match, *_ = partida()
        heroes = match.crowd.hero_keys
        self.assertEqual(len(heroes), len(T.estadio.HERO_X))
        self.assertEqual(len(set(heroes)), len(heroes))
        self.assertNotIn("velocista", heroes)
        self.assertNotIn("geada", heroes)
        texts = [b[1] for b in match.crowd.top_rows[1].banners]
        self.assertEqual(texts, ["VAI VELOCISTA!", "VAI GEADA!"])

    def test_gandula_busca_a_bola_depois_do_ponto(self):
        match, p1, p2, inp = partida()
        run(match, 30, [inp])
        b = match.ball
        b.held_by = None
        b.x, b.y, b.z = 300.0, 760.0, 0.0
        b.vx = b.vy = b.vz = 0.0
        match.state = "rali"
        match._point(0, "PONTO!")
        self.assertTrue(ate(match, lambda: match.crew.picked == 1, [inp], limite=T.POINT_PAUSE - 5))
        self.assertTrue(b.hidden)                                   # está na mão do gandula
        kid = match.crew.fetcher
        self.assertEqual(kid.post, (130.0, 830.0))                  # o do fundo de baixo, o mais perto
        self.assertTrue(ate(match, lambda: kid.state == "post", [inp], limite=300))
        self.assertIsNone(match.crew.fetcher)

    def test_bola_que_ficou_no_chao_e_buscada_depois(self):
        match, p1, p2, inp = partida()
        run(match, 30, [inp])
        b = match.ball
        b.held_by = None
        b.x, b.y, b.z = 900.0, 300.0, 0.0
        b.vx = b.vy = b.vz = 0.0
        match.state = "rali"
        match._point(0, "PONTO!")
        match.pause = 1                                             # o próximo ponto começa já
        run(match, 1, [inp])
        self.assertEqual(match.state, "saque")
        self.assertEqual(match.crew.loose, (900.0, 300.0))
        self.assertIs(b.held_by, match.server)
        self.assertTrue(ate(match, lambda: match.crew.loose is None, [inp], limite=400))
        self.assertEqual(match.crew.picked, 1)

    def test_gandula_joga_a_bola_para_quem_saca(self):
        import pygame
        match, p1, p2, inp = partida()
        crew, b = match.crew, match.ball
        self.assertIsNotNone(crew.throw)                            # a primeira bola já vem do gandula
        self.assertTrue(b.hidden)
        self.assertLess(crew.throw["kid"].post[0], T.TCourt.NET_X)  # o do fundo do lado de quem saca
        surf = pygame.Surface((200, 200))
        b.draw(surf, match.camera)                                  # escondida: não desenha
        run(match, T.estadio.THROW_WIND + 4, [inp])
        x, y, z = crew.thrown_ball(b)
        self.assertGreater(z, b.z)                                  # no alto, em arco
        run(match, T.estadio.THROW_FLY, [inp])
        self.assertIsNone(crew.throw)
        self.assertFalse(b.hidden)

    def test_apertar_antes_pega_a_bola_na_hora(self):
        match, p1, p2, inp = partida()
        self.assertTrue(match.ball.hidden)
        inp.tap("attack")
        run(match, 1, [inp])
        self.assertEqual(match.state, "lance")
        self.assertFalse(match.ball.hidden)
        self.assertIsNone(match.crew.throw)

    def test_segundo_saque_sem_gandula(self):
        match, p1, p2, inp = partida()
        run(match, 30, [inp])
        match._fault("FORA!")
        run(match, T.FAULT_PAUSE + 1, [inp])
        self.assertTrue(match.second)
        self.assertEqual(match.state, "saque")
        self.assertIsNone(match.crew.throw)
        self.assertFalse(match.ball.hidden)

    def test_juiz_de_linha_levanta_o_braco_no_fora(self):
        match, *_ = partida()
        match.ball.x = T.TCourt.RIGHT + 40
        match._say("FORA!")
        left, right = sorted(match.crew.judges, key=lambda j: j["x"])
        self.assertGreater(right["arm"], 0)
        self.assertEqual(left["arm"], 0)
        match._say("REDE!")
        self.assertEqual(match.crew.calls, 1)

    def test_flash_no_ace_e_no_game(self):
        match, p1, p2, inp = partida()
        match._point(0, "PONTO!")
        run(match, 30, [inp])
        self.assertEqual(match.crew.flashes, 0)
        match._point(0, "ACE!")
        run(match, 30, [inp])
        self.assertGreaterEqual(match.crew.flashes, 2)              # os dois fotógrafos

    def test_desenha_o_estadio_com_tudo_acontecendo(self):
        import pygame
        g = game()
        match, p1, p2, inp = partida()
        screen = pygame.Surface((960, 540))
        c, crew = match.crowd, match.crew
        c.react = [["pe", 30], ["uuh", 30]]
        c.ola, c.pet_mood = 700, ("feliz", 20)
        kids = crew.kids
        kids[0].state, kids[0].ball = "carry", True
        kids[1].state = "pick"
        kids[2].state, kids[2].t = "run", 5
        crew.judges[0]["arm"] = 20
        crew.photos[0]["flash"], crew.photos[0]["aim"] = 4, 10
        for y in (0, T.TCourt.H):
            match.camera.y = y
            match.draw(screen, g.ui)
        self.assertTrue(c.top_rows[0].strips)                       # as faixas foram montadas no 1º desenho


if __name__ == "__main__":
    unittest.main()


class LosangoTest(unittest.TestCase):
    """v1.67: o controle do tênis em losango (celular, app, controle físico e a legenda da TV)."""

    def tearDown(self):
        from soulstrike.gamepads import Gamepads
        from soulstrike.net.remote import hub
        g = game()
        g.gamepads = Gamepads(enabled=False)
        for inp in g.inputs.values():
            inp.set_layout("battle")
        hub.hud = "battle"

    def test_quem_joga_usa_o_perfil_do_tenis(self):
        from soulstrike.controls import build_keymap
        g = game()
        match, *_ = partida()
        self.assertEqual(g.inputs[1].layout, "tennis")
        self.assertEqual(build_keymap(1, "tennis"), build_keymap(1, "soccer"))   # teclas do futebol
        self.assertEqual(build_keymap(2, "tennis"), build_keymap(2, "soccer"))

    def test_no_controle_o_y_vira_curta_e_o_rb_vira_super(self):
        from test_controle_usb import controles
        pads, (r,) = controles()
        r.buttons = {"y"}
        held, pressed, _ = pads.poll({1: "tennis"})
        self.assertIn("p1_dribble", pressed)
        self.assertNotIn("p1_super", pressed)
        r.buttons = set()
        pads.poll({1: "tennis"})
        r.buttons = {"rb"}
        held, pressed, _ = pads.poll({1: "tennis"})
        self.assertIn("p1_super", pressed)
        self.assertNotIn("p1_dribble", pressed)
        r.buttons = set()
        pads.poll({1: "soccer"})
        r.buttons = {"y"}
        held, pressed, _ = pads.poll({1: "soccer"})                         # no futebol nada muda
        self.assertIn("p1_super", pressed)
        for button, action in (("a", "attack"), ("x", "special"), ("b", "dodge"), ("rt", "sprint")):
            self.assertEqual(T.pad_profiles.mapping("Xbox", "tenis")[button], action)

    def test_celular_recebe_carga_mergulho_e_vez_de_sacar(self):
        from soulstrike.net import rapido
        from soulstrike.net.remote import hub
        hub.publish_slot(1, tennis=None)
        match, p1, p2, inp = partida()
        hub.hud = "tennis"                                                  # a tela da partida faz isso
        self.assertTrue(ate(match, lambda: hub.status(1)["me"]["tennis"] is not None, [inp], 300))
        me = hub.status(1)["me"]
        self.assertEqual({k: me["tennis"][k] for k in ("charge", "dive", "now", "serve")},
                         {"charge": 0.0, "dive": 0.0, "now": False, "serve": True})
        self.assertEqual(me["tennis"]["super"], 0.0)                         # a barra do botão SUPER
        self.assertIn("tennis", rapido.FAST_ME)                             # vai no pulso do app
        hub.hud = "soccer"
        self.assertIsNone(hub.status(1)["me"]["tennis"])                     # fora do tênis não manda
        hub.hud = "tennis"
        random.seed(3)
        bola_vindo(match)
        self.assertFalse(match.pad_state(p1)["serve"])
        p1.t_hold, p1.t_hold_ok = 6, True
        self.assertEqual(match.pad_state(p1)["charge"], 0.5)                 # segurando, a carga enche
        p1.t_hold_ok, p1.t_charging = False, True
        self.assertEqual(match.pad_state(p1)["charge"], 1.0)                 # carregada: é só soltar
        p1.t_charging = False
        self.assertTrue(match.dive(p1))
        self.assertEqual(match.pad_state(p1)["dive"], 1.0)
        self.assertTrue(ate(match, lambda: match.pad_state(p1)["dive"] == 0, [inp], 200))

    def test_vibra_quando_a_chapada_carrega(self):
        from unittest import mock
        random.seed(3)
        match, p1, p2, inp = partida()
        bola_vindo(match)
        perfeito = match.ideal[2] - T.SWING_LEAD
        self.assertTrue(ate(match, lambda: match.frame >= perfeito - 30, [inp], 400))
        with mock.patch.object(T.rumble, "buzz") as buzz:
            inp.hold("attack")
            self.assertTrue(ate(match, lambda: p1.t_charging, [inp], 30))
        buzz.assert_any_call(1, T.rumble.TICK)

    def test_golpe_pulsa_na_hora_certa(self):
        random.seed(3)
        match, p1, p2, inp = partida()
        bola_vindo(match)
        ideal = match.ideal
        perfeito = ideal[2] - T.SWING_LEAD
        window = match.assist_of(p1).window
        self.assertFalse(match.swing_now(p1))                               # a bola acabou de sair
        self.assertTrue(ate(match, lambda: match.frame >= perfeito, [inp], 400))
        self.assertTrue(match.swing_now(p1))                                 # o ímã levou o P1 até a bola
        self.assertFalse(match.swing_now(p2))                                # a bola não vai para o P2
        run(match, window + 1, [inp])
        self.assertFalse(match.swing_now(p1))                                # passou da hora
        # no saque: perto do alto do lançamento
        match2, q1, *_ = partida()
        inp2 = match2.controllers[q1]
        self.assertFalse(match2.swing_now(q1))
        inp2.tap("attack")
        run(match2, 1, [inp2])
        self.assertEqual(match2.state, "lance")
        self.assertTrue(ate(match2, lambda: match2.swing_now(q1), [inp2], 60))

    def test_legenda_com_o_aparelho_de_cada_um(self):
        from soulstrike.net.remote import hub
        from unittest import mock
        match, *_ = partida()

        class PadFalso:
            def __init__(self, name):
                self.name = name
        teclado = match.legend_entry(1)
        self.assertEqual(teclado[0], "P1 · TECLADO")
        self.assertEqual([t for t, _ in teclado[1]], ["E", "F", "ESPAÇO", "G"])   # CURTA, BALÃO, MERGULHO, GOLPE
        self.assertEqual(teclado[2], "CORRER: SHIFT · SUPER: Q")              # v1.69: a tecla do SUPER
        with mock.patch.object(match.game.gamepads, "pad_of", lambda slot: PadFalso("Xbox Wireless Controller")):
            xbox = match.legend_entry(1)
        self.assertEqual(xbox[0], "P1 · XBOX")
        self.assertEqual([t for t, _ in xbox[1]], ["Y", "X", "B", "A"])
        self.assertEqual(xbox[2], "CORRER: RT · SUPER: RB")
        with mock.patch.object(match.game.gamepads, "pad_of", lambda slot: PadFalso("PS5 Controller")):
            ps = match.legend_entry(1)
        self.assertEqual([sym for _, sym in ps[1]], ["y", "x", "b", "a"])     # símbolos desenhados
        with mock.patch.object(hub, "connected_slots", lambda: {1}):
            cel = match.legend_entry(1)
        self.assertEqual(cel[0], "P1 · CELULAR")
        self.assertIsNone(match.legend_entry(3))                             # vaga 3 sem aparelho

    def test_legenda_desenha_em_losango(self):
        import pygame
        g = game()
        match, *_ = partida()
        screen = pygame.Surface((960, 540))
        match._draw_legend(screen, g.ui)
        entries = [match.legend_entry(1), ("P2 · PLAYSTATION", (("", "y"), ("", "x"), ("", "b"), ("", "a")), "CORRER: R2")]
        T.arte.draw_pad_legend(screen, g.ui, entries, (948, 12))
        self.assertNotEqual(screen.get_at((900, 60))[:3], (0, 0, 0))

    def test_icones_do_losango(self):
        from PIL import Image
        for name in ("raquete", "balao", "curta", "mergulho"):
            for folder in (ROOT / "web" / "static" / "ic", ROOT / "android" / "app" / "src" / "main" / "res" / "drawable-nodpi"):
                with Image.open(folder / f"i_{name}.png") as im:
                    self.assertEqual(im.size, (16, 16))
        kt = (ROOT / "android" / "app" / "src" / "main" / "java" / "io" / "github" / "cauapbritto" / "soulstrike" /
              "controle" / "telas" / "Controle.kt").read_text(encoding="utf-8")
        for name in ("i_raquete", "i_balao", "i_curta", "i_mergulho"):
            self.assertIn(f"R.drawable.{name}", kt)


class QuadrasTest(unittest.TestCase):
    """v1.68: as quadras de grama e Soul (e a escolha da quadra, com ALEATÓRIA)."""

    def test_tres_quadras_e_a_aleatoria(self):
        from soulstrike import tenis_quadras as Q
        from soulstrike.arena import MAPS_BY_KEY, TENNIS_MAPS
        self.assertEqual(TENNIS_MAPS, Q.ORDER)
        for key in Q.ORDER:
            self.assertFalse(MAPS_BY_KEY[key].battle)
        self.assertEqual([Q.label(k) for k in Q.CHOICES], ["SAIBRO", "GRAMA", "SOUL", "ALEATÓRIA"])
        rng = random.Random(4)
        self.assertEqual({Q.choose(Q.RANDOM, rng) for _ in range(60)}, set(Q.ORDER))
        self.assertEqual(Q.choose("quadra_grama"), "quadra_grama")
        self.assertIs(Q.of("arena_classica"), Q.SAIBRO)

    def test_partida_usa_a_quadra_da_sessao(self):
        from soulstrike import tenis_quadras as Q
        for key in Q.ORDER:
            match, *_ = partida(quadra=key)
            self.assertIs(match.court, Q.QUADRAS[key])
            self.assertEqual(match.arena.cfg.key, key)
            self.assertEqual((match.ball.keep, match.ball.roll), Q.QUADRAS[key].spin)
            self.assertIn(Q.QUADRAS[key].name, match._board_lines()[2][0])
        match, *_ = partida(quadra="arena_classica")          # qualquer outro mapa: saibro
        self.assertIs(match.court, Q.SAIBRO)

    def test_grama_e_rapida_e_baixa(self):
        from soulstrike import tenis_quadras as Q

        def quique(q):
            vx, vy, vz, _ = T.plan_shot(300, 500, 40, 1300, 520, T.BASE_SPEED)
            path = T.predict(300, 500, 40, vx, vy, vz, spin=q.spin)
            first = next(i for i, p in enumerate(path) if p[3] >= 1)
            second = next(i for i, p in enumerate(path) if p[3] >= 2)
            top = max(p[2] for p in path[first:second])
            return top, path[second][0] - path[first][0]
        saibro, grama, soul = quique(Q.SAIBRO), quique(Q.GRAMA), quique(Q.SOUL)
        self.assertLess(grama[0], soul[0])          # sobe menos
        self.assertLess(soul[0], saibro[0])
        self.assertGreater(grama[1] / grama[0], saibro[1] / saibro[0])  # baixa e comprida: corre rente ao chão

    def test_mergulho_escorrega_na_grama(self):
        def distancia(quadra):
            match, p1, *_ = partida(quadra=quadra)
            p1.x, p1.y = 400.0, 500.0
            p1.t_dive_dir = (0.0, 1.0)
            p1.t_dive = T.DIVE_FRAMES
            while p1.t_dive or p1.t_down:
                match._dive_step(p1)
            return p1.y - 500.0
        self.assertGreater(distancia("quadra_grama"), distancia("quadra_saibro") * 1.25)

    def test_grama_nao_marca_e_vai_gastando_no_fundo(self):
        from soulstrike import tenis_quadras as Q
        match, *_ = partida(quadra="quadra_grama")
        match.particles.clear()
        match._mark_bounce(700, 520)
        self.assertEqual(match.marks, [])
        self.assertTrue(match.particles)
        self.assertTrue(all(p.color in Q.GRAMA.dust for p in match.particles))
        floor = match.arena.floor
        before = floor.get_at((T.TCourt.LEFT - 40, 500))
        for _ in range(300):
            match.fx.step_on(T.TCourt.LEFT - 40, 500, random.Random(1))
        self.assertEqual(match.fx.wear, 300)
        self.assertNotEqual(floor.get_at((T.TCourt.LEFT - 40, 500)), before)
        match.fx.step_on(T.TCourt.NET_X, 500)                 # no meio da quadra a grama não gasta
        self.assertEqual(match.fx.wear, 300)
        saibro, *_ = partida(quadra="quadra_saibro")
        saibro._mark_bounce(700, 520)
        self.assertEqual(len(saibro.marks), 1)

    def test_quadra_soul_acende_a_linha_do_quique(self):
        from soulstrike import tenis_quadras as Q
        match, *_ = partida(quadra="quadra_tenis_soul")
        match._mark_bounce(T.TCourt.LEFT + 6, 560)            # do lado da linha de fundo
        self.assertEqual(match.marks, [])
        self.assertEqual(len(match.fx.glows), 1)
        x, y, w, h, _ = match.fx.glows[0]
        self.assertLessEqual(x, T.TCourt.LEFT)
        self.assertGreater(h, w)                             # a linha de fundo (em pé) acende
        self.assertEqual(len(match.fx.ripples), 1)
        match._mark_bounce(700, 380)                         # longe das linhas: só a onda
        self.assertEqual(len(match.fx.glows), 1)
        self.assertEqual(len(match.fx.ripples), 2)
        for _ in range(Q.GLOW_FRAMES):
            match.fx.update()
        self.assertEqual(match.fx.glows, [])
        self.assertEqual(match.fx.ripples, [])

    def test_bola_forte_pega_fogo_so_na_soul(self):
        for quadra, fogo in (("quadra_tenis_soul", True), ("quadra_saibro", False)):
            match, *_ = partida(quadra=quadra)
            b = match.ball
            b.held_by = None
            b.hidden = False
            b.x, b.y, b.z, b.vx, b.vy = 600.0, 500.0, 40.0, 12.0, 0.0
            b.hot = "chapada"
            self.assertEqual(b.fire, fogo)
            self.assertEqual(bool(match.fx.embers(b)), fogo)
            b.hot = None
            self.assertEqual(match.fx.embers(b), [])

    def test_olho_da_iara_de_cada_quadra(self):
        import pygame
        g = game()
        screen = pygame.Surface((960, 540))
        for quadra, style in (("quadra_saibro", "marca"), ("quadra_grama", "rastro"), ("quadra_tenis_soul", "neon")):
            match, *_ = partida(quadra=quadra)
            self.assertEqual(match.court.eye, style)
            match.ball_path = [(T.TCourt.LEFT + 40 - 9 * i, 500.0, 8.0 * i) for i in range(6, -1, -1)]
            b = match.ball
            b.x, b.y = T.TCourt.LEFT - T.SLACK_X + 2, 500.0
            match.hitter = 1
            match._check_line(b, (T.TCourt.LEFT, 275, T.TCourt.NET_X, 725), 0, True)
            self.assertIsNotNone(match.eye)
            self.assertEqual(len(match.eye["path"]), 7)
            for t in (5, 40, 70):
                match.eye["t"] = t
                match.draw(screen, g.ui)

    def test_telao_e_holofotes_da_soul(self):
        import pygame
        g = game()
        view = pygame.Surface((960, 540))
        for quadra in ("quadra_saibro", "quadra_grama", "quadra_tenis_soul"):
            match, *_ = partida(quadra=quadra)
            match.camera.x = match.camera.y = 0
            match.draw_under(view, match.camera)
            match.draw_over_walls(view, match.camera)
            match.draw(view, g.ui)
        self.assertTrue(match.court.big_board)

    def test_torcida_de_cada_quadra(self):
        import json
        from soulstrike import tenis_estadio as E
        for look, atlas in (("saibro", "torcida"), ("grama", "torcida_grama"), ("soul", "torcida_soul")):
            info = json.loads((ROOT / "assets" / "pecas" / f"{atlas}.json").read_text(encoding="utf-8"))
            self.assertEqual(len(info["fans"]), 40)
            self.assertTrue((ROOT / "assets" / "pecas" / f"{atlas}.png").is_file())
            crowd = E.Torcida(game().assets, T.TCourt.W, T.TCourt.NET_X, [(0, "velocista", "Velocista")], look=look)
            self.assertEqual(crowd.atlas_name, atlas)
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        try:
            import gerar_torcida as G
        finally:
            sys.path.remove(str(ROOT / "tools"))
        soul = G.fan_specs("soul")
        self.assertGreater(sum(1 for s in soul if s["stick"]), 20)       # bastão luminoso
        grama = G.fan_specs("grama")
        self.assertGreater(sum(1 for s in grama if s["extra"] in ("chapeu", "viseira")), 15)
        self.assertNotIn("stick", G.fan_specs("saibro")[0])

    def test_escolhe_a_quadra_na_tela_dos_personagens(self):
        import pygame
        from soulstrike import tenis_quadras as Q
        from soulstrike.scenes.select import CharSelectScene
        old = settings.get("tenis_quadra")
        try:
            settings.change("tenis_quadra", "quadra_saibro")
            g = game()
            g.session = Session("tenis1", [SlotSetup(1, char=0), SlotSetup(2, char=1, cpu=True)])
            scene = CharSelectScene(g)
            self.assertEqual(scene.rule_rows()[0][:2], ("QUADRA", "SAIBRO"))
            scene.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHTBRACKET, mod=0, unicode="]"))
            self.assertEqual(settings.get("tenis_quadra"), "quadra_grama")
            scene.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFTBRACKET, mod=0, unicode="["))
            scene.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFTBRACKET, mod=0, unicode="["))
            self.assertEqual(settings.get("tenis_quadra"), Q.RANDOM)
            scene.draw(g.screen)                            # a miniatura das três com o "?"
            for card in scene.cards:
                card.ready = True
            for _ in range(60):
                scene.update()
            self.assertIn(g.session.map_key, Q.ORDER)       # ALEATÓRIA: sorteou uma das três
            settings.change("tenis_quadra", "quadra_tenis_soul")
            g.session = Session("tenis1", [SlotSetup(1, char=0), SlotSetup(2, char=1, cpu=True)])
            scene = CharSelectScene(g)
            scene.draw(g.screen)
            for card in scene.cards:
                card.ready = True
            for _ in range(60):
                scene.update()
            self.assertEqual(g.session.map_key, "quadra_tenis_soul")
        finally:
            settings.change("tenis_quadra", old)

    def test_assistencia_vale_nas_tres_quadras(self):
        from soulstrike.tenis_simulacao import simulate
        g = game()
        for quadra in ("quadra_grama", "quadra_tenis_soul"):
            alta = simulate(g, "alta", points=40, seed=1, quadra=quadra)
            desligada = simulate(g, "desligada", points=40, seed=1, quadra=quadra)
            self.assertGreaterEqual(alta["bola_dentro"], 0.85, quadra)
            self.assertGreater(alta["bola_dentro"], desligada["bola_dentro"], quadra)
