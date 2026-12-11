"""Modo TÊNIS, etapa 1: protótipo 1 x 1 contra a CPU (ou contra o P2).

A quadra é de saibro, deitada como a do basquete: um jogador na esquerda, o outro na direita e a
rede em pé no meio. A bola tem altura (z), gravidade e quique. O que faz o tênis caber num jogo de
sofá é a assistência:

- marca no chão: no instante do golpe aparece um X onde a bola vai quicar;
- ímã: perto da bola, o personagem é puxado para o ponto certo de bater;
- golpe no tempo: o jogador só aperta o botão; se a bola passa ao alcance da raquete, ela sai.
  Apertar na hora certa dá bola rápida e no alvo; cedo ou tarde deixa a bola lenta e torta.

O saque usa uma barrinha como a do arremesso do basquete: o 1º toque joga a bola para cima e o
2º, perto do alto, saca. São 2 tentativas.

As regras de ponto ficam em tenis_placar.py; aqui ficam a bola, a quadra, os golpes, a CPU e o
desenho (quadra, raquete, marca no chão, placar de TV e a IARA de juíza).
"""
import math
import random
from dataclasses import dataclass

import pygame

from . import config, rumble, settings, theme
from .ai import BALL_DIFFICULTIES
from .entities import Entity
from .fighter import FEET
from .matches import Match, Result, _separate
from .net.remote import hub
from .tenis_placar import LENGTH_LABELS, Placar

MAP_KEY = "quadra_saibro"


class TCourt:
    """Medidas da quadra (mundo). Quadra de simples: 1300 x 450 (as medidas de verdade, em escala)."""
    W, H = 1800, 1000
    NET_X = 900
    LEFT, RIGHT = 250, 1550             # linhas de fundo
    MID_Y = 500
    HALF = 225                          # meia largura da quadra de simples
    DOUBLES_HALF = 300                  # corredor de duplas (só desenhado na etapa 1)
    SERVICE = 350                       # linha do saque, a partir da rede
    NET_H = 30                          # altura da rede no meio
    NET_POST = 330                      # postes da rede (meia distância do meio)

    @classmethod
    def baseline(cls, side):
        return cls.LEFT if side == 0 else cls.RIGHT

    @classmethod
    def toward(cls, side):
        """Para que lado do x o jogador do lado `side` bate (0 bate para a direita)."""
        return 1 if side == 0 else -1

    @classmethod
    def side_of_x(cls, x):
        return 0 if x < cls.NET_X else 1

    @classmethod
    def in_singles(cls, side, x, y, slack=4):
        """(x, y) cai dentro da quadra de simples do lado `side` (a linha conta)."""
        if abs(y - cls.MID_Y) > cls.HALF + slack:
            return False
        if side == 0:
            return cls.LEFT - slack <= x <= cls.NET_X
        return cls.NET_X <= x <= cls.RIGHT + slack

    @classmethod
    def service_box(cls, side, upper):
        """Caixa de saque do lado `side`: a de cima (y menor) ou a de baixo. (x0, y0, x1, y1)."""
        x0, x1 = (cls.NET_X - cls.SERVICE, cls.NET_X) if side == 0 else (cls.NET_X, cls.NET_X + cls.SERVICE)
        y0, y1 = (cls.MID_Y - cls.HALF, cls.MID_Y) if upper else (cls.MID_Y, cls.MID_Y + cls.HALF)
        return x0, y0, x1, y1

    @classmethod
    def walls(cls):
        """Paredes invisíveis em volta do mundo (a bola que sai quica nelas)."""
        W, H, E = cls.W, cls.H, 20
        return [(0, 0, W, E), (0, H - E, W, E), (0, 0, E, H), (W - E, 0, E, H)]

    @classmethod
    def spawns(cls):
        return [(cls.LEFT - 40, cls.MID_Y), (cls.RIGHT + 40, cls.MID_Y),
                (cls.LEFT - 40, cls.MID_Y + 120), (cls.RIGHT + 40, cls.MID_Y + 120)]


# ── a bola ────────────────────────────────────────────────────────────
GRAVITY = 0.2                   # a bola de tênis cai mais devagar que a de basquete (efeito de topspin)
BOUNCE_KEEP = 0.58              # quanto do vz sobra no quique
ROLL_KEEP = 0.72                # e do vx/vy (o saibro segura a bola)
CLEARANCE = 12                  # folga mínima por cima da rede num golpe bom
HIT_Z = 34                      # altura da raquete no golpe
SERVE_Z = 110                   # altura do contato no saque
TOSS_VZ = 5.6                   # a bola sobe ~28 quadros no lançamento do saque
REACH_Z = 96                    # mais alto que isso a raquete não alcança
BALL_R = 7
BODY_SCALE = 1.4                # tamanho do desenho dos tenistas
BALL_COLOR = (214, 236, 70)
SEAM = (150, 170, 40)


@dataclass(frozen=True)
class TennisAssist:
    label: str
    window: int          # quadros de folga para mais ou para menos no tempo do golpe
    reach: int           # alcance da raquete (px, no chão)
    margin: int          # a mira fica tantos px para dentro das linhas
    magnet: float        # força do ímã (0 = desligado)
    magnet_range: int    # a partir de que distância do ponto certo o ímã puxa
    scatter: int         # erro da mira (px) num golpe com o tempo ruim
    serve_window: int    # folga do tempo do saque (quadros)
    risk: float          # chance de errar (fora ou rede) que cresce com o tempo ruim: risk * (1 - q)²


# metas (a simulação de tools/simular_tenis.py mede): bola volta dentro 95/85/70%
TENNIS_ASSIST = {
    "alta": TennisAssist("ALTA", 20, 84, 70, 1.0, 340, 40, 14, 0.35),
    "media": TennisAssist("MÉDIA", 12, 70, 42, 0.55, 220, 50, 10, 0.2),
    "desligada": TennisAssist("DESLIGADA", 10, 66, 16, 0.0, 0, 60, 7, 0.2),
}
# a CPU não usa a assistência de quem joga: cada dificuldade tem a sua (sem ímã)
CPU_ASSIST = {
    "facil": TennisAssist("FÁCIL", 12, 72, 42, 0.0, 0, 50, 10, 0.6),
    "normal": TennisAssist("NORMAL", 14, 78, 50, 0.0, 0, 45, 12, 0.6),
    "dificil": TennisAssist("DIFÍCIL", 18, 84, 60, 0.0, 0, 40, 14, 0.3),
}
ASSIST_ORDER = ("alta", "media", "desligada")
SWING_LEAD = 8                  # o golpe perfeito começa tantos quadros antes do ponto certo
SWING_ANIM = 16                 # quadros da animação da raquetada
SWING_RECOVER = 14              # depois de bater no vento, quanto tempo até poder bater de novo
BASE_SPEED = 14.5               # velocidade da bola num golpe normal (px por quadro, no chão)
SERVE_SPEED = (17.0, 14.0)      # 1º e 2º saque
MISS_SCATTER = 230              # tempo muito ruim: a bola sai bem torta
POINT_PAUSE = 100               # quadros entre o fim do ponto e o próximo saque
FAULT_PAUSE = 55
CPU_SERVE_WAIT = 45


def _out_of_court(side, tx, ty):
    """Golpe errado: o alvo vai para fora da quadra do lado `side` (comprido ou aberto)."""
    if random.random() < 0.55:
        base = TCourt.baseline(side)                    # comprido: passa da linha de fundo
        tx = base + (random.uniform(30, 110) if side == 1 else -random.uniform(30, 110))
    else:
        sign = 1 if ty >= TCourt.MID_Y else -1
        ty = TCourt.MID_Y + sign * (TCourt.HALF + random.uniform(25, 90))
    return tx, ty


def _wide_of_box(tx, ty, x0, y0, x1, y1):
    """Saque errado: o alvo sai da caixa (comprido ou aberto)."""
    if random.random() < 0.5:
        far = x1 if x1 > TCourt.NET_X else x0
        tx = far + (1 if far > TCourt.NET_X else -1) * random.uniform(25, 90)
    else:
        if abs(y0 - TCourt.MID_Y) > abs(y1 - TCourt.MID_Y):
            ty = y0 - random.uniform(25, 80)
        else:
            ty = y1 + random.uniform(25, 80)
    return tx, ty


def plan_shot(x0, y0, z0, tx, ty, speed, clearance=CLEARANCE, gravity=GRAVITY):
    """Velocidade (vx, vy, vz) e quadros T para a bola sair de (x0, y0, z0) e quicar em (tx, ty).

    A bola anda `speed` px por quadro no chão; se assim ela não passa a rede com folga, o golpe fica
    mais lento e alto até passar (no máximo o dobro do tempo)."""
    d = math.hypot(tx - x0, ty - y0)
    frames = max(12.0, d / max(1.0, speed))
    crosses = (x0 - TCourt.NET_X) * (tx - TCourt.NET_X) < 0
    for _ in range(24):
        vz = (0.5 * gravity * frames * frames - z0) / frames
        if not crosses or clearance is None:
            break
        tn = (TCourt.NET_X - x0) / ((tx - x0) / frames)
        zn = z0 + vz * tn - 0.5 * gravity * tn * tn
        if zn >= TCourt.NET_H + clearance:
            break
        frames *= 1.06
    vz = (0.5 * gravity * frames * frames - z0) / frames
    return (tx - x0) / frames, (ty - y0) / frames, vz, frames


def step_ball(s):
    """Um quadro da bola (lista [x, y, z, vx, vy, vz]). Devolve True se quicou neste quadro.
    A mesma conta serve para a bola de verdade e para a previsão (marca no chão e ímã)."""
    s[5] -= GRAVITY
    s[0] += s[3]
    s[1] += s[4]
    s[2] += s[5]
    if s[2] <= 0:
        s[2] = 0.0
        if s[5] < -1.0:
            s[5] = -s[5] * BOUNCE_KEEP
            s[3] *= ROLL_KEEP
            s[4] *= ROLL_KEEP
            return True
        s[5] = 0.0
        s[3] *= 0.96
        s[4] *= 0.96
    return False


def predict(x, y, z, vx, vy, vz, bounces=0, frames=260):
    """Caminho da bola quadro a quadro até o 2º quique: [(x, y, z, quiques)]."""
    s = [x, y, z, vx, vy, vz]
    out = []
    for _ in range(frames):
        if step_ball(s):
            bounces += 1
        out.append((s[0], s[1], s[2], bounces))
        if bounces >= 2:
            break
    return out


def ideal_contact(path):
    """Índice do quadro ideal para rebater: o alto do quique (ou, se ele subir demais, quando a bola
    desce de novo até a altura da raquete). None se a bola não quica."""
    first = next((i for i, p in enumerate(path) if p[3] >= 1), None)
    if first is None:
        return None
    best, top = None, -1.0
    for i in range(first, len(path)):
        x, y, z, b = path[i]
        if b >= 2 or not (60 <= x <= TCourt.W - 60 and 60 <= y <= TCourt.H - 60):
            break                       # 2º quique ou longe demais (perto da grade): bate antes
        if z > top:
            best, top = i, z
        elif z < top:
            break                       # passou do alto
    if best is None:
        return None
    if top > REACH_Z - 20:              # quicou alto demais: espera ela descer
        for i in range(best, len(path)):
            x, y, z, b = path[i]
            if b >= 2 or not (60 <= x <= TCourt.W - 60 and 60 <= y <= TCourt.H - 60):
                break
            if z <= 60:
                return i
    return best


class TennisBall(Entity):
    radius = BALL_R

    def __init__(self, x, y):
        super().__init__(x, y)
        self.z = 0.0
        self.vx = self.vy = self.vz = 0.0
        self.spin = 0.0
        self.squash = 0
        self.held_by = None             # quem segura (saque)
        self.trail = []

    @property
    def sort_y(self):
        return self.y + (4000 if self.z > config.BODY_HEIGHT else 0)

    def state(self):
        return [self.x, self.y, self.z, self.vx, self.vy, self.vz]

    def set_state(self, s):
        self.x, self.y, self.z, self.vx, self.vy, self.vz = s

    def update(self, match):
        pass                            # quem anda com a bola é a partida (TennisMatch._update_ball)

    def draw(self, surf, camera):
        gx, gy = round(self.x - camera.x), round(self.y - camera.y)
        shrink = max(0.45, 1 - self.z / 260)
        sw, sh = round(16 * shrink), max(3, round(6 * shrink))
        shadow = pygame.Surface((sw, sh), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 100), shadow.get_rect())
        surf.blit(shadow, (gx - sw // 2, gy + 4 - sh // 2))
        for i, (tx, ty) in enumerate(self.trail):
            a = 30 + i * 18
            dot = pygame.Surface((8, 8), pygame.SRCALPHA)
            pygame.draw.circle(dot, (*BALL_COLOR, a), (4, 4), 3)
            surf.blit(dot, (round(tx - camera.x) - 4, round(ty - camera.y) - 4))
        sx, sy = gx, gy - round(self.z)
        r = self.radius
        if self.squash:
            rect = pygame.Rect(0, 0, r * 2 + 3, r * 2 - 3)
            rect.center = (sx, sy + 1)
            pygame.draw.ellipse(surf, SEAM, rect.inflate(2, 2))
            pygame.draw.ellipse(surf, BALL_COLOR, rect)
            return
        pygame.draw.circle(surf, (40, 44, 20), (sx, sy), r + 1)
        pygame.draw.circle(surf, BALL_COLOR, (sx, sy), r)
        k = math.sin(self.spin)
        pygame.draw.arc(surf, (250, 252, 230), (sx - r + 1, sy - r + 1 + round(k * 2), r * 2 - 2, r * 2 - 2),
                        0.3, 2.8, 1)
        surf.fill((255, 255, 230), (sx - 2, sy - 3, 2, 2))


class RacketLayer(Entity):
    """A raquete na mão do jogador (desenhada logo depois dele, na mesma ordem do chão)."""

    def __init__(self, fighter):
        super().__init__(fighter.x, fighter.y)
        self.f = fighter

    @property
    def sort_y(self):
        return self.f.y + 0.5

    def update(self, match):
        pass

    def draw(self, surf, camera):
        f = self.f
        direction = f._dir if f._dir else "direita"
        kind, index = f._pose()
        sx, sy = round(f.x - camera.x), round(f.y - camera.y)
        base = (sx, sy + FEET + 2 - round(f.lift))
        spot = f.sprites.hand(direction, kind, index) if hasattr(f.sprites, "hand") else None
        if spot is None:
            side = {"direita": 1, "esquerda": -1}.get(direction, 1)
            hand = (sx + 10 * side, sy + 2 - round(f.lift))
        else:
            hand = (base[0] + spot[0] * f.draw_scale, base[1] + spot[1] * f.draw_scale)
        facing = 1 if f.facing[0] >= 0 else -1
        swing = f.t_swing_anim
        if swing > 0:
            t = 1 - swing / SWING_ANIM
            ang = math.radians(-120 + 240 * min(1.0, t * 1.4)) * facing
        else:
            ang = math.radians(-35) * facing
        dx, dy = math.sin(ang) * facing, -math.cos(ang)
        if direction in ("frente", "costas"):
            dx, dy = (0.7 * facing, -0.7) if swing <= 0 else (dx, dy)
        k = f.draw_scale
        handle = (hand[0] + dx * 10 * k, hand[1] + dy * 10 * k)
        head = (hand[0] + dx * 23 * k, hand[1] + dy * 23 * k)
        pygame.draw.line(surf, (40, 30, 26), hand, handle, 5)
        pygame.draw.line(surf, (226, 220, 210), hand, handle, 3)
        rect = pygame.Rect(0, 0, round(16 * k), round(20 * k))
        rect.center = (round(head[0]), round(head[1]))
        pygame.draw.ellipse(surf, (40, 30, 26), rect.inflate(2, 2))
        pygame.draw.ellipse(surf, f.ring_color, rect, 3)
        inner = rect.inflate(-6, -6)
        for k in range(1, 3):
            x = inner.x + inner.w * k // 3
            pygame.draw.line(surf, (236, 236, 226), (x, inner.y + 1), (x, inner.bottom - 2), 1)
            y = inner.y + inner.h * k // 3
            pygame.draw.line(surf, (236, 236, 226), (inner.x + 1, y), (inner.right - 2, y), 1)


# ── a partida ─────────────────────────────────────────────────────────
class TennisMatch(Match):
    music = "futebol"
    min_zoom = 0.55

    def __init__(self, game, session):
        super().__init__(game, session, MAP_KEY)
        self.assist_key = settings.get("tenis_assistencia")
        self.assist = TENNIS_ASSIST.get(self.assist_key, TENNIS_ASSIST["alta"])
        self.placar = Placar(settings.get("tenis_placar"), first_server=0)
        self.rackets = []
        for setup in session.slots[:2]:
            side = 0 if setup.slot == session.slots[0].slot else 1
            pos = TCourt.spawns()[side]
            f = self._add_fighter(setup, pos, team=side, color=theme.TEAM_COLORS[side] if setup.cpu else None)
            f.ring_color = theme.TEAM_COLORS[side]
            f.sprites = self.assets.kit_sprites(f.stats.key, side)
            f.kit = side
            f.armed = False
            f.side = side
            f.draw_scale = BODY_SCALE           # a quadra é grande: os tenistas aparecem maiores
            f.t_armed = 0               # quadros em que a raquetada ainda pega a bola
            f.t_press = None            # quadro em que apertou
            f.t_swing_anim = 0
            f.t_recover = 0
            f.t_meter = None            # resultado do saque para a barrinha: (erro, folga, quadros)
            f.t_hits = f.t_winners = f.t_errors = f.t_aces = f.t_faults = 0
            f.t_in = 0                  # golpes que caíram dentro
            f.t_serves = f.t_serves_in = 0      # saques e saques na caixa certa
            f.t_shots = f.t_shots_in = 0        # golpes do rali (sem o saque) e os que caíram dentro
            if setup.cpu:
                self.controllers[f] = TennisAI(session.difficulty)
                f.speed *= BALL_DIFFICULTIES[session.difficulty]["speed"]
            else:
                game.inputs[setup.slot].set_layout("soccer")      # mesmas teclas do futebol
                self.controllers[f] = game.inputs[setup.slot]
            self.rackets.append(RacketLayer(f))
        self.ball = TennisBall(TCourt.NET_X, TCourt.MID_Y)
        self.state = "saque"            # saque | lance | rali | ponto | fim
        self.pause = 0                  # quadros até o próximo saque
        self.after = None               # o que vem depois da pausa: "saque" (mesmo ponto) | "ponto" | "fim"
        self.second = False             # já errou o 1º saque
        self.hitter = None              # lado de quem bateu por último
        self.target = None              # lado para onde a bola vai
        self.serving = False            # a bola no ar é um saque
        self.bounces = 0                # quiques do lado de quem recebe
        self.dead = False               # a bola não vale mais nada (ponto já decidido)
        self.mark = None                # (x, y): onde a bola vai quicar (marca no chão)
        self.ideal = None               # (x, y, quadro): ponto certo de rebater, do lado de quem recebe
        self.rally = 0                  # golpes no ponto
        self.longest = 0
        self.banner = None              # (texto grande, texto pequeno, cor)
        self.banner_age = 0
        self.call = None                # fala da IARA: (texto, quadros)
        self.toss_frame = 0             # quadro em que o saque foi lançado
        self.cpu_wait = CPU_SERVE_WAIT
        self.result_side = None
        self.stats = {"pontos": 0, "dentro": 0, "golpes": 0, "saques": 0, "saques_dentro": 0}
        self._setup_point()

    # ── consultas ────────────────────────────
    def assist_of(self, f):
        """A ajuda de quem joga (a CPU usa a da dificuldade dela)."""
        if f.is_cpu:
            return CPU_ASSIST.get(self.session.difficulty, CPU_ASSIST["normal"])
        return self.assist

    def side_player(self, side):
        return next(f for f in self.fighters if f.side == side)

    @property
    def server(self):
        return self.side_player(self.placar.server)

    def world_entities(self):
        return self.fighters + self.rackets + [self.ball]

    def focus_points(self):
        b = self.ball
        pts = [(b.x, b.y - b.z * 0.5)]
        pts += [(f.x, f.y - 20) for f in self.fighters]
        return pts

    def mates_of(self, f):
        return []

    def foes_of(self, f):
        return [o for o in self.fighters if o.side != f.side]

    def ball_bounced(self, ball):
        pass

    # ── começo de cada ponto ─────────────────
    def _serve_spot(self):
        """(x, y) de quem saca e de quem recebe, conforme o lado do saque."""
        s = self.placar.server
        deuce = self.placar.deuce_side
        # lado direito de quem saca: para o lado 0 (que olha para a direita) é para baixo (+y)
        sign = (1 if s == 0 else -1) * (1 if deuce else -1)
        sx = TCourt.baseline(s) - TCourt.toward(s) * 26
        sy = TCourt.MID_Y + sign * 70
        r = 1 - s
        rx = TCourt.baseline(r) - TCourt.toward(r) * 30
        ry = TCourt.MID_Y - sign * 120
        return (sx, sy), (rx, ry)

    def _setup_point(self):
        (sx, sy), (rx, ry) = self._serve_spot()
        srv = self.server
        rcv = self.side_player(1 - srv.side)
        for f, (x, y) in ((srv, (sx, sy)), (rcv, (rx, ry))):
            f.x, f.y = float(x), float(y)
            f.vx = f.vy = 0.0
            f.facing = (float(TCourt.toward(f.side)), 0.0)
            f.t_armed = 0
            f.t_press = None
        self.ball.held_by = srv
        self.ball.vx = self.ball.vy = self.ball.vz = 0.0
        self.ball.trail.clear()
        self._hold_ball()
        self.state = "saque"
        self.hitter = self.target = None
        self.serving = False
        self.bounces = 0
        self.dead = False
        self.mark = self.ideal = None
        self.rally = 0
        self.cpu_wait = CPU_SERVE_WAIT

    def _hold_ball(self):
        f = self.ball.held_by
        if f is None:
            return
        self.ball.x = f.x + TCourt.toward(f.side) * 10
        self.ball.y = f.y + 2
        self.ball.z = 40.0

    # ── botões ───────────────────────────────
    def press(self, f, stick=(0.0, 0.0)):
        """O botão de GOLPE: no saque lança e bate; no rali arma a raquetada."""
        if self.state == "saque" and f is self.server and self.ball.held_by is f:
            self.toss(f)
            return True
        if self.state == "lance" and f is self.server:
            self.serve(f, stick)
            return True
        if self.state != "rali" or f.t_armed > 0 or f.t_recover > 0:
            return False
        f.t_armed = self.assist_of(f).window + SWING_LEAD + 2
        f.t_press = self.frame
        f.t_aim = stick
        return True

    def toss(self, f):
        self.state = "lance"
        self.toss_frame = self.frame
        self.ball.held_by = None
        self.ball.vz = TOSS_VZ
        self.assets.play("click", 0.3, at=self.ball.x)

    def toss_apex(self):
        """Quadro do alto do lançamento (o saque perfeito sai aqui)."""
        return self.toss_frame + round(TOSS_VZ / GRAVITY)

    def serve(self, f, stick=(0.0, 0.0)):
        err = self.frame - self.toss_apex()
        a = self.assist_of(f)
        window = a.serve_window
        q = 1 - abs(err) / window
        f.t_meter = (err, window, 40)
        f.t_swing_anim = SWING_ANIM
        s = f.side
        r = 1 - s
        upper = f.y > TCourt.MID_Y              # sacou de baixo: a bola vai para a caixa de cima
        x0, y0, x1, y1 = TCourt.service_box(r, upper)
        m = a.margin * 0.45
        # mira: para cima/baixo escolhe aberto ou no meio ("T"); sem mexer, no meio da caixa
        wide = (y0 + m) if upper else (y1 - m)
        tee = (y1 - m) if upper else (y0 + m)
        aim = stick[1] * (-1 if upper else 1)      # empurrar para fora da quadra = aberto
        ty = (wide + tee) / 2 + (wide - tee) / 2 * max(-1.0, min(1.0, aim))
        tx = x0 + (x1 - x0) * (0.72 if r == 1 else 0.28)
        speed = SERVE_SPEED[1 if self.second else 0] * (0.86 + 0.2 * max(0.0, q))
        risk = a.risk * (1.4 if not self.second else 0.7)
        miss = q < 0 or random.random() < risk * (1 - q) ** 2
        spread = a.scatter * 0.6 * (1 - max(0.0, q))
        ang = random.uniform(0, math.tau)
        k = random.random()
        tx += math.cos(ang) * spread * k
        ty += math.sin(ang) * spread * k
        if miss:
            tx, ty = _wide_of_box(tx, ty, x0, y0, x1, y1)
        b = self.ball
        b.x = f.x + TCourt.toward(s) * 8
        b.y = f.y
        clearance = -14 if miss and random.random() < 0.45 else CLEARANCE
        b.vx, b.vy, b.vz, _ = plan_shot(b.x, b.y, max(60.0, b.z), tx, ty, speed, clearance=clearance)
        b.z = max(60.0, b.z)
        self.state = "rali"
        self.serving = True
        self._launched(f)
        self.stats["saques"] += 1
        f.t_serves += 1
        self.assets.play("chute_forte" if q > 0.75 else "chute", 0.45, at=b.x)
        if q > 0.85:
            self.popup(f.x, f.y - 70, "SAQUE PERFEITO!", theme.BRASS)

    def _launched(self, f):
        """A bola acabou de sair da raquete de `f`: marca no chão e ponto certo de quem recebe."""
        self.hitter = f.side
        self.target = 1 - f.side
        self.bounces = 0
        self.rally += 1
        self.longest = max(self.longest, self.rally)
        f.t_hits += 1
        for o in self.fighters:
            o.t_armed = 0
            o.t_press = None
        b = self.ball
        b.trail.clear()
        path = predict(b.x, b.y, b.z, b.vx, b.vy, b.vz)
        first = next((p for p in path if p[3] >= 1), None)
        self.mark = (first[0], first[1]) if first else None
        i = ideal_contact(path)
        if i is not None:
            x, y, z, _ = path[i]
            self.ideal = (x, y, self.frame + i + 1, z)
        else:
            self.ideal = None
        rumble_slot = f.slot if not f.is_cpu else None
        if rumble_slot:
            try:
                rumble.buzz(rumble_slot, rumble.HIT)
            except Exception:
                pass

    # ── o golpe no rali ──────────────────────
    def hittable(self, f):
        """A bola está ao alcance da raquete de `f` agora?"""
        b = self.ball
        if self.state != "rali" or self.dead or self.target != f.side:
            return False
        if self.serving and self.bounces == 0:
            return False                       # o saque precisa quicar antes
        if TCourt.side_of_x(b.x) != f.side or b.z > REACH_Z:
            return False
        return math.hypot(b.x - f.x, b.y - (f.y + 4)) <= self.assist_of(f).reach

    def _leaving(self, f):
        """A bola sai do alcance no próximo quadro?"""
        s = self.ball.state()
        step_ball(s)
        return math.hypot(s[0] - f.x, s[1] - (f.y + 4)) > self.assist_of(f).reach or s[2] > REACH_Z

    def _try_contact(self, f):
        if f.t_armed <= 0:
            return
        f.t_armed -= 1
        if self.hittable(f):
            sweet = self.ideal[2] if self.ideal else None
            if sweet is None or self.frame >= sweet or self._leaving(f):
                self._strike(f)
                return
        if f.t_armed == 0:
            f.t_swing_anim = SWING_ANIM                     # bateu no vento
            f.t_recover = SWING_RECOVER

    def timing_error(self, f):
        """Quadros de diferença entre o aperto e o aperto perfeito (negativo = cedo)."""
        if self.ideal is None or f.t_press is None:
            return 0
        return f.t_press - (self.ideal[2] - SWING_LEAD)

    def _strike(self, f):
        b = self.ball
        err = self.timing_error(f)
        a = self.assist_of(f)
        window = a.window
        volley = self.bounces == 0
        q = 0.7 if volley else 1 - abs(err) / window
        f.t_armed = 0
        f.t_swing_anim = SWING_ANIM
        f.t_recover = 6
        f.face(b)
        s = f.side
        r = 1 - s
        stick = getattr(f, "t_aim", (0.0, 0.0)) or (0.0, 0.0)
        margin = a.margin
        toward = TCourt.toward(s)
        # profundidade: para a frente = funda, para trás = curta; sem mexer, funda
        push = stick[0] * toward
        depth = 0.78 if push > 0.4 else 0.4 if push < -0.4 else 0.62
        base = TCourt.baseline(r)
        tx = TCourt.NET_X + (base - TCourt.NET_X) * depth
        half = TCourt.HALF - margin
        if abs(stick[1]) > 0.3:
            ty = TCourt.MID_Y + half * max(-1.0, min(1.0, stick[1]))
        else:
            foe = self.side_player(r)
            away = -1 if foe.y > TCourt.MID_Y else 1
            ty = TCourt.MID_Y + away * half * 0.55
        tx = min(max(tx, min(base, TCourt.NET_X) + margin), max(base, TCourt.NET_X) - margin)
        # o erro: tempo muito ruim sempre erra; no resto, a chance cresce com o tempo ruim
        miss = q < 0 or random.random() < a.risk * (1 - q) ** 2
        spread = a.scatter * (1 - max(0.0, q))
        ang = random.uniform(0, math.tau)
        k = random.random()
        tx += math.cos(ang) * spread * k
        ty += math.sin(ang) * spread * k
        if miss:
            tx, ty = _out_of_court(r, tx, ty)
        # perfeito e mirando: bola bem mais rápida (é assim que sai o winner)
        aimed = abs(stick[1]) > 0.3 or abs(push) > 0.4
        speed = BASE_SPEED * (0.8 + 0.25 * max(0.0, q) + (0.22 if q > 0.85 and aimed else 0.0))
        z0 = min(max(b.z, 16.0), 80.0)
        clearance = -12 if miss and random.random() < 0.4 else CLEARANCE
        b.vx, b.vy, b.vz, _ = plan_shot(b.x, b.y, z0, tx, ty, speed, clearance=clearance)
        b.z = z0
        self.serving = False
        self.stats["golpes"] += 1
        f.t_shots += 1
        self._launched(f)
        self.assets.play("chute_forte" if q > 0.8 else "chute", 0.4, at=b.x)
        if q > 0.85 and not volley:
            self.popup(f.x, f.y - 70, "PERFEITO!", theme.BRASS)
        elif volley:
            self.popup(f.x, f.y - 70, "VOLEIO!", theme.BONE)
        elif q < 0:
            self.popup(f.x, f.y - 70, "CEDO!" if err < 0 else "TARDE!", (255, 140, 110))

    # ── laço ─────────────────────────────────
    def step(self):
        if self.banner:
            self.banner_age += 1
        if self.call:
            text, left = self.call
            self.call = (text, left - 1) if left > 1 else None
        if self.ending:
            self.ending -= 1
            if self.frame % 4 == 0 and self.result_side is not None:
                self.burst(random.uniform(300, TCourt.W - 300), random.uniform(200, 600),
                           theme.TEAM_COLORS[self.result_side], 6, speed=3, gravity=0.15, size=5)
            if self.ending == 0:
                self._finish()
            return
        for f in self.fighters:
            for name in ("t_swing_anim", "t_recover"):
                if getattr(f, name) > 0:
                    setattr(f, name, getattr(f, name) - 1)
            if f.t_meter is not None:
                e, w, n = f.t_meter
                f.t_meter = (e, w, n - 1) if n > 1 else None
        for f, ctrl in self.controllers.items():
            if hasattr(ctrl, "axis"):
                self._human(f, ctrl)
            else:
                ctrl.update(f, self)
            f.update(self)
            f.update_stamina()
            self._keep_in_half(f)
            f.sport_pose = self._pose_of(f)
        a, b = self.fighters
        _separate(a, b)
        for f in self.fighters:
            self._try_contact(f)
        self._update_ball()
        if self.pause:
            self.pause -= 1
            if self.pause == 0:
                self._after_pause()
        self._publish()

    def _publish(self):
        if self.frame % 6:
            return
        for f in self.fighters:
            if not f.is_cpu and f.slot:
                hub.publish_slot(f.slot, stamina=f.stamina, tired=f.exhausted)

    def _pose_of(self, f):
        if f.t_swing_anim > 0:
            t = 1 - f.t_swing_anim / SWING_ANIM
            return "ataque", 0 if t < 0.25 else 1 if t < 0.6 else 2
        if self.state == "lance" and f is self.server:
            return "arremesso", 0
        return None

    def _keep_in_half(self, f):
        """Ninguém passa da rede. Quem saca fica atrás da linha de fundo até sacar."""
        side = f.side
        if side == 0:
            f.x = min(f.x, TCourt.NET_X - 24)
        else:
            f.x = max(f.x, TCourt.NET_X + 24)
        if self.state in ("saque", "lance") and f is self.server:
            sx, sy = self._serve_spot()[0]
            f.x = float(sx)
            lo, hi = (TCourt.MID_Y + 20, TCourt.MID_Y + TCourt.HALF - 10) if sy > TCourt.MID_Y else \
                (TCourt.MID_Y - TCourt.HALF + 10, TCourt.MID_Y - 20)
            f.y = min(max(f.y, lo), hi)
            if self.state == "saque" and self.ball.held_by is f:
                self._hold_ball()

    def spot_for(self, f):
        """Onde `f` deveria estar para rebater (o ímã puxa para cá), ou None."""
        if self.ideal is None or self.target != f.side or self.state != "rali" or self.dead:
            return None
        x, y, _, _ = self.ideal
        off = 22 if f.y >= y else -22
        return x - TCourt.toward(f.side) * 6, y + off

    def _human(self, f, inp):
        stick = inp.axis()
        f.sprint_held = inp.held("sprint")
        mx, my = stick
        spot = self.spot_for(f)
        a = self.assist_of(f)
        if spot is not None and a.magnet > 0:
            dx, dy = spot[0] - f.x, spot[1] - f.y
            d = math.hypot(dx, dy)
            if 4 < d < a.magnet_range:
                pull = a.magnet * min(1.0, d / 36)
                ux, uy = dx / d, dy / d
                if math.hypot(mx, my) < 0.25:
                    mx, my = ux * pull, uy * pull
                else:
                    mx, my = mx * (1 - 0.5 * a.magnet) + ux * pull * 0.5 * a.magnet, \
                        my * (1 - 0.5 * a.magnet) + uy * pull * 0.5 * a.magnet
        f.steer(mx, my)
        if inp.pressed("attack"):
            self.press(f, stick)

    def _update_ball(self):
        b = self.ball
        if self.state == "saque":
            if b.held_by is not None:
                self._hold_ball()
            return
        if self.state == "lance":
            b.vz -= GRAVITY
            b.z += b.vz
            f = self.server
            b.x = f.x + TCourt.toward(f.side) * 8
            b.y = f.y
            if b.z <= 40 and b.vz < 0:                  # não bateu: pega a bola de volta
                self.state = "saque"
                b.held_by = f
                b.vz = 0.0
                self._hold_ball()
            return
        if b.held_by is not None:
            return
        before = b.x
        s = b.state()
        bounced = step_ball(s)
        b.set_state(s)
        b.spin += math.hypot(b.vx, b.vy) * 0.2
        if b.squash:
            b.squash -= 1
        if self.frame % 2 == 0 and math.hypot(b.vx, b.vy) > 6:
            b.trail.append((b.x, b.y - b.z))
            b.trail = b.trail[-4:]
        elif b.trail and self.frame % 4 == 0:
            b.trail.pop(0)
        # rede: a bola que passa por ela baixa demais bate e cai
        if (before - TCourt.NET_X) * (b.x - TCourt.NET_X) <= 0 and before != b.x \
                and abs(b.y - TCourt.MID_Y) < TCourt.NET_POST and b.z < TCourt.NET_H:
            b.x = TCourt.NET_X - math.copysign(4, b.vx)
            b.vx = -b.vx * 0.15
            b.vy *= 0.3
            b.vz = min(b.vz, 0.0)
            self.assets.play("gol_rede", 0.35, at=b.x)
            if not self.dead:
                self._net()
            return
        if bounced:
            b.squash = 3
            if b.vz > 1.2:
                self.assets.play("quique", min(0.4, b.vz * 0.08), at=b.x)
            if not self.dead:
                self._bounce(b)
        elif not self.dead and b.z == 0 and b.vz == 0 and self.hitter is not None:
            self._bounce(b)                         # bola rolando sem quicar (caiu mole): conta como quique
        # bola parada ou longe demais: acabou
        if not self.dead and (b.x < 30 or b.x > TCourt.W - 30 or b.y < 30 or b.y > TCourt.H - 30):
            self._out_of_world()

    # ── regras do ponto ──────────────────────
    def _bounce(self, b):
        side = TCourt.side_of_x(b.x)
        hitter = self.hitter
        if hitter is None:
            return
        if side == hitter:                              # caiu do lado de quem bateu
            if self.serving:
                self._fault("REDE!")
            else:
                self._point(1 - hitter, "REDE!", error=hitter)
            return
        self.bounces += 1
        if self.bounces == 1:
            if self.serving:
                upper = self.server.y > TCourt.MID_Y
                x0, y0, x1, y1 = TCourt.service_box(1 - hitter, upper)
                inside = x0 - 4 <= b.x <= x1 + 4 and y0 - 4 <= b.y <= y1 + 4
                if not inside:
                    self._fault("FORA!")
                    return
                self.stats["saques_dentro"] += 1
            elif not TCourt.in_singles(side, b.x, b.y):
                self._point(1 - hitter, "FORA!", error=hitter)
                return
            self.stats["dentro"] += 1
            h = self.side_player(hitter)
            h.t_in += 1
            if self.serving:
                h.t_serves_in += 1
            else:
                h.t_shots_in += 1
        else:
            winner = self.side_player(hitter)
            if self.serving:
                winner.t_aces += 1
                self._point(hitter, "ACE!")
            else:
                winner.t_winners += 1
                self._point(hitter, "PONTO!")

    def _out_of_world(self):
        if self.bounces == 0 and self.hitter is not None:
            if self.serving:
                self._fault("FORA!")
            else:
                self._point(1 - self.hitter, "FORA!", error=self.hitter)
        elif self.hitter is not None:
            self._point(self.hitter, "PONTO!")

    def _net(self):
        if self.serving:
            self._fault("REDE!")
        else:
            self._point(1 - self.hitter, "REDE!", error=self.hitter)

    def _fault(self, why):
        self.dead = True
        srv = self.server
        srv.t_faults += 1
        self.mark = self.ideal = None
        if not self.second:
            self.second = True
            self._say(why)
            self.banner = ("FALTA!", "2º SAQUE", theme.BRASS)
            self.banner_age = 0
            self.pause = FAULT_PAUSE
            self.after = "saque"
            self.assets.play("apito", 0.25)
        else:
            self._point(1 - srv.side, why, banner="DUPLA FALTA!")

    def _say(self, text):
        self.call = (text, 70)

    def _point(self, side, why, error=None, banner=None):
        """Ponto para o lado `side`."""
        self.dead = True
        self.second = False
        self.mark = self.ideal = None
        self.stats["pontos"] += 1
        if error is not None:
            self.side_player(error).t_errors += 1
        if why in ("FORA!", "REDE!"):
            self._say(why)
        winner = self.side_player(side)
        event = self.placar.point(side)
        title = banner or why
        if event == "fim":
            sub = f"{who(winner)} VENCEU!"
        elif event == "game":
            sub = f"GAME {who(winner)}"
            if self.placar.tiebreak:
                sub = "TIE-BREAK!"
        else:
            sub = self.placar.text()
        self.banner = (title, sub, theme.TEAM_COLORS[side])
        self.banner_age = 0
        winner.celebrate = 40 if event != "ponto" else 0
        self.assets.play("torcida" if self.rally >= 6 or event != "ponto" else "ooh", 0.35)
        if not winner.is_cpu and winner.slot:
            try:
                rumble.buzz(winner.slot, rumble.SCORE)
            except Exception:
                pass
        if event == "fim":
            self.state = "ponto"
            self.result_side = side
            self.after = "fim"
            self.pause = POINT_PAUSE
        else:
            self.state = "ponto"
            self.after = "ponto"
            self.pause = POINT_PAUSE

    def _after_pause(self):
        after, self.after = self.after, None
        if after == "fim":
            self.ending = 150
            self.banner = ("FIM DE JOGO", f"{who(self.side_player(self.result_side))} VENCEU!",
                           theme.TEAM_COLORS[self.result_side])
            self.banner_age = 0
            self.assets.play("victory", 0.5)
            return
        if after == "saque":
            self._setup_serve_again()
            return
        self._setup_point()

    def _setup_serve_again(self):
        """2º saque: volta a bola para quem saca (o lugar continua o mesmo)."""
        second = self.second
        self._setup_point()
        self.second = second

    def _finish(self):
        side = self.result_side
        winner = self.side_player(side)
        p = self.placar
        lines = [("PLACAR", f"{p.games[0]} x {p.games[1]}" if p.length == "normal"
                  else f"{p.points[0]} x {p.points[1]}")]
        for f in self.fighters:
            lines.append((f"{who(f)} {f.stats.name.upper()}",
                          f"{f.t_winners} WINNERS · {f.t_aces} ACES · {f.t_errors} ERROS"))
        lines.append(("MAIOR RALI", f"{self.longest} GOLPES"))
        self.result = Result(f"{who(winner)} VENCEU", theme.TEAM_COLORS[side], [winner], lines,
                             score=tuple(p.games) if p.length == "normal" else tuple(p.points))
        self.finished = True

    # ── desenho ──────────────────────────────
    def draw_under(self, view, cam):
        """Marca no chão (X onde a bola vai quicar) e, na assistência alta, o ponto certo de bater."""
        t = self.frame
        if self.mark is not None and not self.dead:
            x, y = round(self.mark[0] - cam.x), round(self.mark[1] - cam.y)
            color = theme.TEAM_COLORS[self.target] if self.target is not None else theme.BONE
            k = 10 + (t // 4) % 2
            shadow = pygame.Surface((40, 18), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (0, 0, 0, 80), shadow.get_rect())
            view.blit(shadow, (x - 20, y - 9))
            for c, w in (((20, 16, 24), 6), (color, 4)):
                pygame.draw.line(view, c, (x - k, y - k // 2), (x + k, y + k // 2), w)
                pygame.draw.line(view, c, (x - k, y + k // 2), (x + k, y - k // 2), w)
        if self.ideal is not None and not self.dead:
            target = self.side_player(self.target)
            if not target.is_cpu and self.assist_of(target).magnet >= 1.0:
                x, y = round(self.ideal[0] - cam.x), round(self.ideal[1] - cam.y)
                r = 14 + (t // 3) % 4
                pygame.draw.ellipse(view, (250, 250, 230), (x - r, y - r // 2, r * 2, r), 1)

    def draw_over_walls(self, view, cam):
        """A rede (de lado, como uma parede baixa no meio)."""
        x = round(TCourt.NET_X - cam.x)
        top = round(TCourt.MID_Y - TCourt.NET_POST - cam.y)
        bottom = round(TCourt.MID_Y + TCourt.NET_POST - cam.y)
        h = TCourt.NET_H
        shade = pygame.Surface((14, bottom - top), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 60))
        view.blit(shade, (x + 2, top))
        net = pygame.Surface((10, bottom - top + h), pygame.SRCALPHA)
        for yy in range(0, net.get_height(), 4):
            net.fill((30, 30, 34, 150), (0, yy, 10, 1))
        for xx in range(0, 10, 3):
            net.fill((30, 30, 34, 120), (xx, 0, 1, net.get_height()))
        view.blit(net, (x - 5, top - h))
        pygame.draw.line(view, (246, 246, 240), (x, top - h), (x, bottom - h), 3)
        for py in (top, bottom):
            pygame.draw.line(view, (60, 60, 66), (x, py), (x, py - h - 6), 4)

    def draw(self, screen, ui):
        super().draw(screen, ui)
        cam = self.camera
        for f in self.fighters:
            if f.is_cpu:
                continue
            if self.state == "saque" and f is self.server and (self.frame // 20) % 3:
                sx, sy = cam.to_screen(f.x, f.y - 74)
                ui.text(screen, "GOLPE: SACAR", theme.XS, theme.BRASS, (round(sx), round(sy)))
            if self.state == "lance" and f is self.server:
                self._draw_meter(screen, ui, f, live=True)
            elif f.t_meter is not None:
                self._draw_meter(screen, ui, f, live=False)

    def _draw_meter(self, screen, ui, f, live):
        cam = self.camera
        sx, sy = cam.to_screen(f.x, f.y - 70)
        w = 70
        bar = pygame.Rect(0, 0, w, 10)
        bar.center = (round(sx), round(sy))
        screen.fill((14, 12, 20), bar.inflate(4, 4))
        window = self.assist_of(f).serve_window
        span = 2 * (window + 16)            # a barrinha mostra do lançamento até depois do alto
        apex = round(TOSS_VZ / GRAVITY)
        def at(frame):
            return bar.x + round(w * max(0.0, min(1.0, frame / span)))
        start = apex - window - 16
        g0, g1 = at(apex - window - start), at(apex + window - start)
        screen.fill((60, 56, 70), bar)
        screen.fill((90, 170, 90), (g0, bar.y, max(2, g1 - g0), bar.h))
        p0, p1 = at(apex - 3 - start), at(apex + 3 - start)
        screen.fill((236, 220, 120), (p0, bar.y, max(2, p1 - p0), bar.h))
        if live:
            now = self.frame - self.toss_frame - start
        else:
            now = f.t_meter[0] + apex - start
        x = at(now)
        screen.fill((250, 250, 250), (x - 1, bar.y - 3, 3, bar.h + 6))
        if not live:
            err = f.t_meter[0]
            text = "PERFEITO" if abs(err) <= 3 else "CEDO" if err < 0 else "TARDE"
            ui.text(screen, text, theme.XS, theme.BRASS if abs(err) <= 3 else theme.BONE, (bar.centerx, bar.y - 12))

    def hud_regions(self):
        return [pygame.Rect(8, 8, 330, 74), pygame.Rect(config.SCREEN_W // 2 - 260, 180, 520, 140),
                pygame.Rect(config.SCREEN_W // 2 - 170, config.SCREEN_H - 70, 340, 64)]

    def draw_hud(self, screen, ui):
        self._draw_scoreboard(screen, ui)
        self._draw_banner(screen, ui)
        self._draw_umpire(screen, ui)

    def _draw_scoreboard(self, screen, ui):
        """Placar de TV: nome, games e pontos de cada um, com a bolinha de quem saca."""
        p = self.placar
        box = pygame.Rect(12, 12, 322, 66)
        screen.fill((16, 18, 26), box)
        screen.fill((236, 188, 62), (box.x, box.y, 4, box.h))
        for row, f in enumerate(sorted(self.fighters, key=lambda o: o.side)):
            y = box.y + 6 + row * 30
            color = theme.TEAM_COLORS[f.side]
            screen.fill(color, (box.x + 10, y + 4, 6, 18))
            ui.text(screen, f"{who(f)} {f.stats.name.upper()}"[:18], theme.XS, theme.BONE, (box.x + 22, y + 13),
                    anchor="midleft", shadow=False)
            if p.server == f.side and self.state != "fim":
                pygame.draw.circle(screen, BALL_COLOR, (box.x + 204, y + 13), 5)
            if p.length == "normal":
                cell = pygame.Rect(box.x + 216, y + 1, 40, 24)
                screen.fill((34, 38, 52), cell)
                ui.text(screen, str(p.games[f.side]), theme.S, theme.BONE, cell.center, shadow=False)
            cell = pygame.Rect(box.right - 58, y + 1, 52, 24)
            screen.fill((236, 188, 62) if p.tiebreak else (226, 226, 214), cell)
            ui.text(screen, p.call(f.side), theme.S, (20, 20, 26), cell.center, shadow=False)
        label = "TIE-BREAK" if p.tiebreak and p.length == "normal" else "RELÂMPAGO" if p.length != "normal" \
            else ("PONTO DECISIVO" if p.decisive else "")
        if label:
            ui.text(screen, label, theme.XS, theme.BRASS, (box.x + 4, box.bottom + 12), anchor="midleft")
        if self.second and self.state in ("saque", "lance"):
            ui.text(screen, "2º SAQUE", theme.XS, theme.BONE, (box.right, box.bottom + 12), anchor="midright")

    def _draw_banner(self, screen, ui):
        if not self.banner or self.banner_age > 95:
            return
        big, small, color = self.banner
        W = config.SCREEN_W
        t = self.banner_age
        x = W // 2 + int((1 - min(1, t / 8)) * W * 0.6)
        band = pygame.Rect(0, 214, W, 76)
        veil = pygame.Surface(band.size, pygame.SRCALPHA)
        veil.fill((0, 0, 0, 140))
        screen.blit(veil, band)
        ui.text(screen, big, theme.L, color, (x, band.y + 28))
        ui.text(screen, small, theme.S, theme.BONE, (x, band.y + 58))

    def _draw_umpire(self, screen, ui):
        """A IARA na cadeira de juíza: grita FORA, REDE e FALTA."""
        if not self.call:
            return
        text, left = self.call
        W, H = config.SCREEN_W, config.SCREEN_H
        box = pygame.Rect(W // 2 - 150, H - 64, 300, 54)
        screen.fill((14, 16, 28), box)
        pygame.draw.rect(screen, (120, 200, 255), box, 2)
        sprites = self.assets.sprites.get("iara_nucleo")
        if sprites is not None:
            img = sprites.frame("frente", self.frame // 8)
            k = 50 / img.get_height()
            img = pygame.transform.scale(img, (round(img.get_width() * k), 50))
            screen.blit(img, img.get_rect(midbottom=(box.x + 32, box.bottom - 2)))
        ui.text(screen, "IARA, JUÍZA", theme.XS, (120, 200, 255), (box.x + 64, box.y + 14), anchor="midleft",
                shadow=False)
        shake = 2 if left > 60 and left % 2 else 0
        ui.text(screen, text, theme.M, (255, 236, 120), (box.x + 64 + shake, box.y + 36), anchor="midleft")


def who(f):
    return "CPU" if f.is_cpu else f"P{f.slot}"


# ── a CPU ─────────────────────────────────────────────────────────────
# erro do tempo (desvio, em quadros) e quanto da quadra ela mira longe do meio
TENNIS_CPU = {
    "facil": {"timing": 9.0, "aim": 0.5, "react": 18},
    "normal": {"timing": 6.0, "aim": 0.75, "react": 10},
    "dificil": {"timing": 3.5, "aim": 0.95, "react": 5},
}


class TennisAI:
    """Tenista da CPU: corre para o ponto certo, aperta perto da hora e mira longe do adversário."""

    def __init__(self, difficulty="normal", rng=None):
        self.difficulty = difficulty if difficulty in TENNIS_CPU else "normal"
        self.cfg = BALL_DIFFICULTIES.get(self.difficulty, BALL_DIFFICULTIES["normal"])
        self.rng = rng or random.Random()
        self.plan = None                # (quadro do aperto, mira) da bola que está vindo
        self.seen = None                # qual golpe já foi planejado (para não sortear de novo)
        self.toss_at = None
        self.hit_at = None

    def set_difficulty(self, value):
        self.difficulty = value if value in TENNIS_CPU else "normal"
        self.cfg = BALL_DIFFICULTIES.get(self.difficulty, BALL_DIFFICULTIES["normal"])

    @property
    def tcfg(self):
        return TENNIS_CPU[self.difficulty]

    def update(self, me, match):
        if match.ending or match.state in ("ponto", "fim"):
            me.steer(0, 0)
            return
        me.sprint_held = False
        if match.state in ("saque", "lance"):
            self._serve(me, match)
            return
        spot = match.spot_for(me)
        if spot is not None:
            key = (match.rally, match.ideal[2])
            if self.seen != key:
                self.seen = key
                err = self.rng.gauss(0, self.tcfg["timing"])
                aim = self._aim(me, match)
                self.plan = (match.ideal[2] - SWING_LEAD + round(err), aim)
            if match.frame >= self.plan[0] and me.t_armed <= 0:
                match.press(me, self.plan[1])
            dx, dy = spot[0] - me.x, spot[1] - me.y
            d = math.hypot(dx, dy)
            me.sprint_held = d > 160
            if d > 6:
                k = min(1.0, d / 30)
                me.steer(dx / d * k, dy / d * k)
            else:
                me.steer(0, 0)
                me.face(match.ball)
            return
        # sem bola vindo: volta para o meio, atrás da linha de fundo
        hx = TCourt.baseline(me.side) - TCourt.toward(me.side) * 40
        hy = TCourt.MID_Y
        dx, dy = hx - me.x, hy - me.y
        d = math.hypot(dx, dy)
        me.steer(dx / d * min(1.0, d / 40), dy / d * min(1.0, d / 40)) if d > 10 else me.steer(0, 0)

    def _aim(self, me, match):
        """Para onde a CPU mira: longe do adversário, às vezes curta."""
        r = self.rng
        foe = match.side_player(1 - me.side)
        away = -1 if foe.y > TCourt.MID_Y else 1
        sy = away * self.tcfg["aim"] * r.uniform(0.5, 1.0) if r.random() < 0.8 else r.uniform(-0.5, 0.5)
        push = TCourt.toward(me.side) * (0.6 if r.random() < 0.7 else -0.6 if r.random() < 0.3 else 0.0)
        return (push, sy)

    def _serve(self, me, match):
        me.steer(0, 0)
        if match.server is not me:
            # recebe: fica no lugar
            return
        if match.state == "saque":
            self.hit_at = None
            if match.cpu_wait > 0:
                match.cpu_wait -= 1
                return
            match.press(me)
            apex = match.toss_apex()
            w = match.assist_of(me).serve_window
            err = self.rng.gauss(0, self.tcfg["timing"] * 0.6)
            if match.second:
                err *= 0.6
            self.hit_at = apex + max(-w - 2, min(w + 2, round(err)))
        elif match.state == "lance" and self.hit_at is not None and match.frame >= self.hit_at:
            aim = (0.0, self.rng.uniform(-0.8, 0.8))
            match.press(me, aim)
            self.hit_at = None


def rules_rows(session, in_match=False):
    """Linhas das regras do tênis: [(chave, rótulo, [(valor, texto)], valor atual)]. Com a partida
    rolando só a assistência muda (o placar vale desde o 1º ponto)."""
    rows = [] if in_match else [
        ("tenis_placar", "PLACAR", [(k, v) for k, v in LENGTH_LABELS.items()], settings.get("tenis_placar"))]
    rows.append(("tenis_assistencia", "ASSISTÊNCIA", [(k, TENNIS_ASSIST[k].label) for k in ASSIST_ORDER],
                 settings.get("tenis_assistencia")))
    return rows


def apply_rule(match, key, value):
    """Troca uma regra do tênis (fica salva para as próximas partidas)."""
    settings.change(key, value)
    if key == "tenis_assistencia" and match is not None and hasattr(match, "assist_key"):
        match.assist_key = value
        match.assist = TENNIS_ASSIST.get(value, TENNIS_ASSIST["alta"])
