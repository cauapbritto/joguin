"""Simulação do tênis sem janela: mede a taxa de acerto de cada nível de assistência.

Um "jogador de sofá" falso (JogadorSimulado) joga pelo mesmo caminho do controle de verdade: empurra
o analógico na direção da bola com atraso e tremida, e aperta o GOLPE com um erro de tempo de pessoa
(desvio de ~7 quadros). Do outro lado fica a CPU. Para cada assistência a simulação conta:

- bola volta dentro: das bolas boas que chegaram (saque e golpes da CPU que quicaram dentro), quantas a
  pessoa devolveu dentro da quadra (errar o tempo, não alcançar ou mandar fora contam como erro);
- golpe dentro: dos golpes que a pessoa deu, quantos caíram dentro;
- saque dentro: saques que caíram na caixa certa;
- troca média: golpes por ponto (contando o saque).

Uso: ``python tools/simular_tenis.py`` (ou ``simulate(...)`` nos testes).
"""
import math
import random

from .tenis import ASSIST_ORDER, DIVE_REACH, HOLD_CHAPADA, SWING_LEAD, TCourt


class JogadorSimulado:
    """Faz o papel do controle de uma pessoa, quadro a quadro (mesma interface do FakeInput)."""

    double_tap = None
    analog = None

    def __init__(self, match, me, rng, timing=7.0, react=12):
        self.match = match
        self.me = me
        self.rng = rng
        self.timing = timing
        self.react = react
        self.stick = (0.0, 0.0)
        self._pressed = set()
        self._held = set()
        self._plan = None
        self._shot = "golpe"
        self._dove = None
        self._seen = None
        self._toss_at = None
        self.slot = me.slot
        self.layout = "soccer"

    def held(self, action):
        return action in self._pressed or action in self._held

    def pressed(self, action):
        return action in self._pressed

    def axis(self):
        return self.stick

    def set_layout(self, name):
        self.layout = name

    def think(self):
        """Decide o que apertar neste quadro (chamado antes do quadro da partida)."""
        m, me, r = self.match, self.me, self.rng
        self._pressed.clear()
        self._held.clear()
        self.stick = (0.0, 0.0)
        if m.caos.ready(me) and r.random() < 0.02:
            self._pressed.add("super")              # barra cheia: a pessoa aperta o SUPER logo
        if m.state == "saque" and m.server is me and m.ball.held_by is me:
            if r.random() < 0.05:
                self._pressed.add("attack")
            return
        if m.state == "lance" and m.server is me:
            if self._toss_at != m.toss_frame:
                self._toss_at = m.toss_frame
                self._serve_at = m.toss_apex() + round(r.gauss(0, self.timing * 0.8))
                self._serve_aim = (0.0, r.uniform(-1, 1))
            if m.frame >= self._serve_at:
                self._pressed.add("attack")
                self.stick = self._serve_aim
            return
        if m.state != "rali" or m.dead or m.target != me.side or m.ideal is None:
            # sem bola vindo: volta devagar para o meio do fundo
            hx = TCourt.baseline(me.side) - TCourt.toward(me.side) * 30
            dx, dy = hx - me.x, TCourt.MID_Y - me.y
            d = math.hypot(dx, dy)
            if d > 40:
                self.stick = (dx / d * 0.7, dy / d * 0.7)
            return
        key = (m.rally, m.ideal[2])
        if self._seen != key:
            self._seen = key
            self._start = m.frame + self.react
            self._plan = m.ideal[2] - SWING_LEAD + round(r.gauss(0, self.timing))
            self._aim = (r.choice((0.0, 0.0, 0.7, -0.5)) * TCourt.toward(me.side), r.choice((0.0, 0.9, -0.9, 0.4)))
            self._wobble = (r.uniform(-0.35, 0.35), r.uniform(-0.35, 0.35))
            self._guess = (r.gauss(0, 30), r.gauss(0, 30))
            # de vez em quando a pessoa usa os golpes especiais (balão contra quem subiu à rede)
            foe = m.side_player(1 - me.side)
            roll = r.random()
            if m.at_net(foe) and roll < 0.5:
                self._shot = "balao"
            elif roll < 0.1:
                self._shot = "chapada"
            elif roll < 0.13 and abs(m.ideal[0] - TCourt.NET_X) < 450:
                self._shot = "curta"
            else:
                self._shot = "golpe"
        if m.frame >= self._start:
            # empurra o analógico para onde a pessoa acha que vai rebater (o ponto certo, com erro)
            gx, gy = m.ideal[0] + self._guess[0], m.ideal[1] + self._guess[1]
            dx, dy = gx - me.x, gy - me.y
            d = math.hypot(dx, dy)
            if d > 50:
                wx, wy = self._wobble
                self.stick = (dx / d + wx, dy / d + wy)
            if d > 180:
                self._held.add("sprint")
            # atrasado e longe: mergulha (uma vez por bola)
            left = m.ideal[2] - m.frame
            reach = m.assist_of(me).reach
            if self._dove != key and left < 12 and reach < d < reach + DIVE_REACH + 90 and r.random() < 0.15:
                self._dove = key
                self._pressed.add("dodge")
        if self._shot == "chapada":
            if self._plan - HOLD_CHAPADA - 6 <= m.frame < self._plan:
                self._held.add("attack")
                if m.frame == self._plan - HOLD_CHAPADA - 6:
                    self._pressed.add("attack")
                self.stick = self._aim
            return
        if m.frame == self._plan:
            self._pressed.add({"golpe": "attack", "balao": "special", "curta": "dribble"}[self._shot])
            self.stick = self._aim if self._shot == "golpe" else (0.0, self._aim[1])


def simulate(game, assist="alta", points=60, seed=1, difficulty="normal", char_a=0, char_b=1,
             quadra="quadra_saibro", limpo=True):
    """Joga `points` pontos (pessoa simulada no lado 0 contra a CPU) na `quadra` e devolve os números.
    As metas da assistência valem para o TÊNIS LIMPO (`limpo`); com os SUPERs ligados mede o caos."""
    from . import settings
    from .session import Session, SlotSetup
    from .tenis import TennisMatch
    old = settings.get("tenis_assistencia"), settings.get("tenis_placar"), settings.get("tenis_limpo")
    settings.change("tenis_assistencia", assist)
    settings.change("tenis_placar", "relampago")
    settings.change("tenis_limpo", limpo)
    random.seed(seed)
    try:
        game.session = Session("tenis1", [SlotSetup(1, char=char_a), SlotSetup(2, char=char_b, cpu=True)])
        game.session.difficulty = difficulty
        game.session.map_key = quadra
        match = TennisMatch(game, game.session)
    finally:
        settings.change("tenis_assistencia", old[0])
        settings.change("tenis_placar", old[1])
        settings.change("tenis_limpo", old[2])
    me = next(f for f in match.fighters if f.side == 0)
    cpu = next(f for f in match.fighters if f.side == 1)
    bot = JogadorSimulado(match, me, random.Random(seed))
    match.controllers[me] = bot
    cpu_ai = match.controllers[cpu]
    cpu_ai.rng = random.Random(seed + 99)
    frames = 0
    while match.stats["pontos"] < points and frames < points * 2400:
        if match.after == "fim":                # acabou o jogo: outro tie-break, sem tela de fim
            match.after = "ponto"
            match.placar = type(match.placar)("relampago", first_server=match.placar.server)
        bot.think()
        match.update()
        frames += 1
        if match.state == "ponto" and match.pause > 2:
            match.pause = 2                 # sem esperar a comemoração
    n = max(1, match.stats["pontos"])
    return {
        "assistencia": assist,
        "quadra": quadra,
        "pontos": match.stats["pontos"],
        "bola_dentro": me.t_shots_in / max(1, cpu.t_shots_in + cpu.t_serves_in),
        "golpe_dentro": me.t_shots_in / max(1, me.t_shots),
        "saque_dentro": me.t_serves_in / max(1, me.t_serves),
        "troca_media": sum(f.t_hits for f in match.fighters) / n,
        "golpes": me.t_shots,
        "cpu_dentro": cpu.t_shots_in / max(1, cpu.t_shots),
        "maior_rali": match.longest,
        "erros_no_vento": getattr(bot, "whiffs", 0),
        "supers": (me.t_supers, cpu.t_supers),
    }


def report(game, points=80, seeds=(1, 2, 3), quadra="quadra_saibro"):
    """Tabela das 3 assistências numa quadra (média de algumas sementes)."""
    rows = []
    for assist in ASSIST_ORDER:
        runs = [simulate(game, assist, points, seed, quadra=quadra) for seed in seeds]
        avg = {k: sum(r[k] for r in runs) / len(runs) for k in ("bola_dentro", "golpe_dentro", "saque_dentro",
                                                                 "troca_media", "cpu_dentro")}
        avg["assistencia"] = assist
        avg["quadra"] = quadra
        avg["maior_rali"] = max(r["maior_rali"] for r in runs)
        rows.append(avg)
    return rows
