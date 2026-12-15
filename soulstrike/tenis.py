"""Modo TÊNIS, etapa 1: protótipo 1 x 1 contra a CPU (ou contra o P2).

A quadra (saibro, grama ou Soul, de tenis_quadras.py) fica deitada como a do basquete: um jogador na
esquerda, o outro na direita e a rede em pé no meio. Cada quadra tem o seu quique (lento e alto no
saibro, rápido e baixo na grama). A bola tem altura (z), gravidade e quique. O que faz o tênis caber num jogo de
sofá é a assistência:

- marca no chão: no instante do golpe aparece um X onde a bola vai quicar;
- ímã: perto da bola, o personagem é puxado para o ponto certo de bater;
- golpe no tempo: o jogador só aperta o botão; se a bola passa ao alcance da raquete, ela sai.
  Apertar na hora certa dá bola rápida e no alvo; cedo ou tarde deixa a bola lenta e torta.

O saque usa uma barrinha como a do arremesso do basquete: o 1º toque joga a bola para cima e o
2º, perto do alto, saca. São 2 tentativas.

Etapa 2, os golpes (nos botões do futebol, para os perfis do controle valerem sem nada novo):

- GOLPE (o CHUTAR): golpe normal. Segurar e soltar na hora = CHAPADA, rápida e baixa (arriscada de
  longe, boa contra bola alta ou curta);
- BALÃO (o PASSE): bola alta e funda, que passa por cima de quem subiu à rede;
- CURTA (o COLADO): curtinha com efeito, que cai logo depois da rede e quase não quica;
- MERGULHO (o CORTE): pulo de peixinho que alcança bola longe, mas deixa no chão meio segundo;
- SMASH: qualquer golpe numa bola alta (acima da altura normal da raquete) sai cravado;
- VOLEIO: perto da rede o ímã ajuda a pegar a bola antes de ela quicar.

As regras de ponto ficam em tenis_placar.py; aqui ficam a bola, a quadra, os golpes, a CPU e o
desenho (quadra, raquete, marca no chão, placar de TV e a IARA de juíza).
"""
import math
import random
from dataclasses import dataclass

import pygame

from . import config, pad_profiles, rumble, settings, theme
from . import tenis_arte as arte
from . import tenis_cerimonia as cerimonia
from . import tenis_entrada as entrada
from . import tenis_estadio as estadio
from . import tenis_narracao as narracao
from . import tenis_quadras as quadras
from . import tenis_super as supers
from .ai import BALL_DIFFICULTIES
from .controls import key_label
from .entities import Entity, Particle
from .fighter import FEET
from .matches import Match, Result, _separate
from .net.remote import hub
from .tenis_placar import LENGTH_LABELS, Placar

MAP_KEY = "quadra_saibro"            # sem escolha: saibro (as quadras ficam em tenis_quadras)


INTRO_JOG = 5.0                         # entrada: trote até o lugar do 1º saque (unidades por quadro)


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
    def in_singles(cls, side, x, y, slack=None):
        """(x, y) cai dentro da quadra de simples do lado `side` (a marca que encosta na linha conta)."""
        sx, sy = (SLACK_X, SLACK_Y) if slack is None else (slack, slack)
        if abs(y - cls.MID_Y) > cls.HALF + sy:
            return False
        if side == 0:
            return cls.LEFT - sx <= x <= cls.NET_X
        return cls.NET_X <= x <= cls.RIGHT + sx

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
BOUNCE_KEEP = quadras.SAIBRO.keep      # quanto do vz sobra no quique (no saibro; cada quadra tem o seu)
ROLL_KEEP = quadras.SAIBRO.roll        # e do vx/vy (o saibro segura a bola)
CLEARANCE = 12                  # folga mínima por cima da rede num golpe bom
HIT_Z = 34                      # altura da raquete no golpe
SERVE_Z = 110                   # altura do contato no saque
TOSS_VZ = 5.6                   # a bola sobe ~28 quadros no lançamento do saque
REACH_Z = 96                    # mais alto que isso a raquete não alcança
BALL_R = 7
BODY_SCALE = 1.4                # tamanho do desenho dos tenistas
BALL_COLOR = (214, 236, 70)
FIRE_NAME = (255, 150, 60)          # o nome no placar de quem está com a raquete em fogo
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
# a regra dos SUPERs: ligados (com raquete em fogo e rali quente) ou TÊNIS LIMPO (só o golpe no tempo)
CLEAN_LABELS = {False: "LIGADOS", True: "TÊNIS LIMPO"}
SWING_LEAD = 8                  # o golpe perfeito começa tantos quadros antes do ponto certo
SWING_ANIM = 16                 # quadros da animação da raquetada
SWING_RECOVER = 14              # depois de bater no vento, quanto tempo até poder bater de novo
BASE_SPEED = 14.5               # velocidade da bola num golpe normal (px por quadro, no chão)
SERVE_SPEED = (17.0, 14.0)      # 1º e 2º saque
MISS_SCATTER = 230              # tempo muito ruim: a bola sai bem torta
POINT_PAUSE = 100               # quadros entre o fim do ponto e o próximo saque
MARK_LIFE = 900                 # quadros até a marca do quique sumir do saibro
LINE_W = quadras.LINE_W               # largura das linhas da quadra (tenis_quadras.line_rects)
# a marca da bola (arte.MARK_SIZE, 20 x 8) que encosta na linha vale: dentro (a regra do saibro)
SLACK_X = LINE_W / 2 + 10
SLACK_Y = LINE_W / 2 + 4
EYE_FRAMES = 80                 # olho da IARA: a partida para esse tanto de quadros
EYE_CLOSE = 5                   # chama o olho quando a marca fica a até isso da borda da linha
SLOW_EVERY = 3                  # câmera lenta: 1 quadro do jogo a cada 3 da tela
SLOW_SMASH = 75                 # quadros de tela (no máximo) da câmera lenta do smash
SLOW_GAME = 66                  # quadros de tela da câmera lenta do ponto que fecha o game
NEAR_MISS = 0.12               # dos golpes errados, quantos saem por pouco (a marca perto da linha)
LINE_SHOT = 0.015               # dos golpes bons (tempo acima de 0,5), quantos pegam a linha
SLOW_EVERY_POINTS = 3           # câmera lenta do smash no máximo a cada 3 pontos
SWING_POSES = ("saque", "golpe_dir", "golpe_esq", "voleio", "smash", "balao", "vibra", "lamenta")
FAULT_PAUSE = 55
CPU_SERVE_WAIT = 45
SMASH_Z = 150                   # bola acima da altura da raquete, até aqui: SMASH (mais alto passa por cima)
NET_ZONE = 380                  # mais perto da rede que isso o ímã ajuda a pegar de voleio
HOLD_CHAPADA = 12               # segurar o GOLPE tantos quadros vira carga de CHAPADA (sai ao soltar)
HOLD_MAX = 150                  # segurando demais: a carga se perde
DIVE_FRAMES = 12                # o mergulho voa tantos quadros
DIVE_STEP = 11.0                # px por quadro no começo do mergulho (vai freando)
DIVE_REACH = 60                 # o mergulho alcança tanto mais longe
DIVE_DOWN = 30                  # depois fica no chão meio segundo
DIVE_COOLDOWN = 24
LOB_FRAMES = 104                # o balão fica tanto tempo no ar (alto: uns 270 px)
DROP_FRAMES = 62                # a curtinha
DROP_SPIN = quadras.SAIBRO.drop       # efeito da curtinha: o quique guarda pouco da altura e da velocidade
NEAR_LINE = 40                  # bola fora por até isso da linha (sem o olho): a torcida faz "uuh"
NOW_SLACK = 30                  # o GOLPE do celular pulsa com o tenista até tanto além do alcance
# o estádio (tenis_estadio): gandulas (o da rede agachado, os 4 do fundo de pé), juízes de linha e fotógrafos
KID_POSTS = ((850, 870, True), (130, 190, False), (1670, 190, False), (130, 830, False), (1670, 830, False))
KID_BOUNDS = (40, 120, 1760, 880)
LINE_JUDGES = ((95, 640), (1705, 360))           # um em cada fundo (o placar da TV cobre o canto de cima)
PHOTOGRAPHERS = ((770, 168), (1180, 168))
SHOT_NAMES = {"golpe": "GOLPE", "chapada": "CHAPADA", "balao": "BALÃO", "curta": "CURTINHA", "smash": "SMASH",
              "mergulho": "MERGULHO", "voleio": "VOLEIO"}


def _out_of_court(side, tx, ty):
    """Golpe errado: o alvo vai para fora da quadra do lado `side` (comprido ou aberto). Às vezes
    por pouco: a marca fica a um dedo da linha (e o olho da IARA confere)."""
    close = random.random() < NEAR_MISS
    if random.random() < 0.55:
        base = TCourt.baseline(side)                    # comprido: passa da linha de fundo
        out = SLACK_X + random.uniform(1, 9) if close else random.uniform(30, 110)
        tx = base + (out if side == 1 else -out)
    else:
        sign = 1 if ty >= TCourt.MID_Y else -1
        ty = TCourt.MID_Y + sign * (TCourt.HALF + (SLACK_Y + random.uniform(1, 9) if close else random.uniform(25, 90)))
    return tx, ty


def _on_the_line(side, tx, ty):
    """Golpe bom que pega a linha: o alvo vai para a linha mais perto (a marca encosta nela)."""
    base = TCourt.baseline(side)
    to_base = abs(tx - base)
    to_side = TCourt.HALF - abs(ty - TCourt.MID_Y)
    inside = random.uniform(0, 4)                       # quanto a marca entra na linha
    if to_base < to_side:
        tx = base + (SLACK_X - inside if side == 1 else -(SLACK_X - inside))
    else:
        sign = 1 if ty >= TCourt.MID_Y else -1
        ty = TCourt.MID_Y + sign * (TCourt.HALF + SLACK_Y - inside)
    return tx, ty


def _wide_of_box(tx, ty, x0, y0, x1, y1):
    """Saque errado: o alvo sai da caixa (comprido ou aberto), às vezes por pouco."""
    close = random.random() < NEAR_MISS
    if random.random() < 0.5:
        far = x1 if x1 > TCourt.NET_X else x0
        out = SLACK_X + random.uniform(1, 9) if close else random.uniform(25, 90)
        tx = far + (1 if far > TCourt.NET_X else -1) * out
    else:
        out = SLACK_Y + random.uniform(1, 9) if close else random.uniform(25, 80)
        if abs(y0 - TCourt.MID_Y) > abs(y1 - TCourt.MID_Y):
            ty = y0 - out
        else:
            ty = y1 + out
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
    """Um quadro da bola (lista [x, y, z, vx, vy, vz], e opcional o efeito: quanto o quique guarda
    da altura e da velocidade). Devolve True se quicou neste quadro.
    A mesma conta serve para a bola de verdade e para a previsão (marca no chão e ímã)."""
    s[5] -= GRAVITY
    s[0] += s[3]
    s[1] += s[4]
    s[2] += s[5]
    if s[2] <= 0:
        s[2] = 0.0
        if s[5] < -1.0:
            keep, roll = (s[6], s[7]) if len(s) > 7 else (BOUNCE_KEEP, ROLL_KEEP)
            s[5] = -s[5] * keep
            s[3] *= roll
            s[4] *= roll
            return True
        s[5] = 0.0
        s[3] *= 0.96
        s[4] *= 0.96
    return False


def predict(x, y, z, vx, vy, vz, bounces=0, frames=260, spin=(BOUNCE_KEEP, ROLL_KEEP)):
    """Caminho da bola quadro a quadro até o 2º quique: [(x, y, z, quiques)]."""
    s = [x, y, z, vx, vy, vz, spin[0], spin[1]]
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
        self.keep, self.roll = BOUNCE_KEEP, ROLL_KEEP       # efeito no quique (a curtinha quase não sobe)
        self.hot = None                 # golpe forte (chapada, smash): o rastro fica vermelho
        self.hidden = False             # na mão do gandula ou voando até quem saca (tenis_estadio)
        self.fire = False               # quadra Soul: a bola forte pega fogo
        self.cloak = 0.0                # SUPERs (tenis_super): 1 = a bola some (a sombra fica)
        self.vanish = False             # some de vez, sem sombra (SAQUE DO FIM)
        self.tint = None                # cor da bola com SUPER (elétrica, bomba, zigue-zague...)
        self.big = False                # CANHÃO: bola pesada, maior
        self.heat = 0.0                 # rali quente (0 a 1): brilho laranja em volta

    @property
    def sort_y(self):
        return self.y + (4000 if self.z > config.BODY_HEIGHT else 0)

    def state(self):
        return [self.x, self.y, self.z, self.vx, self.vy, self.vz, self.keep, self.roll]

    def set_state(self, s):
        self.x, self.y, self.z, self.vx, self.vy, self.vz = s[:6]

    def set_spin(self, keep=BOUNCE_KEEP, roll=ROLL_KEEP):
        self.keep, self.roll = keep, roll

    def update(self, match):
        pass                            # quem anda com a bola é a partida (TennisMatch._update_ball)

    def draw(self, surf, camera):
        if self.hidden or self.vanish:
            return
        gx, gy = round(self.x - camera.x), round(self.y - camera.y)
        shrink = max(0.45, 1 - self.z / 260)
        sw, sh = round(16 * shrink), max(3, round(6 * shrink))
        shadow = pygame.Surface((sw, sh), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 170 if self.cloak >= 1.0 else 100), shadow.get_rect())
        surf.blit(shadow, (gx - sw // 2, gy + 4 - sh // 2))
        sx, sy = gx, gy - round(self.z)
        if self.cloak >= 1.0:
            return                                  # BOLA FANTASMA: só a sombra
        r = self.radius + (3 if self.big else 0)
        if self.heat > 0:                           # rali quente: a bola brilha
            k = round(2 + 4 * self.heat)
            glow = pygame.Surface((k * 2 + r * 2, k * 2 + r * 2), pygame.SRCALPHA)
            pygame.draw.circle(glow, (255, 110, 30, round(50 + 60 * self.heat)), (k + r, k + r), k + r)
            surf.blit(glow, (sx - k - r, sy - k - r))
        if self.hot and self.fire:                  # quadra Soul: a bola forte pega fogo
            n = len(self.trail)
            for i, (tx, ty) in enumerate(self.trail):
                k = (i + 1) / (n + 1)
                c = quadras.FIRE[min(len(quadras.FIRE) - 1, round((1 - k) * 3))]
                pygame.draw.circle(surf, c, (round(tx - camera.x), round(ty - camera.y)), round(2 + 5 * k))
            pygame.draw.circle(surf, quadras.FIRE[1], (sx, sy), r + 4)
            pygame.draw.circle(surf, quadras.FIRE[0], (sx, sy), r + 2)
        else:
            trail = (255, 120, 60) if self.hot else BALL_COLOR
            for i, (tx, ty) in enumerate(self.trail):
                a = 30 + i * 18 + (30 if self.hot else 0)
                dot = pygame.Surface((10, 10), pygame.SRCALPHA)
                pygame.draw.circle(dot, (*trail, a), (5, 5), 4 if self.hot else 3)
                surf.blit(dot, (round(tx - camera.x) - 5, round(ty - camera.y) - 5))
        if self.squash:
            rect = pygame.Rect(0, 0, r * 2 + 3, r * 2 - 3)
            rect.center = (sx, sy + 1)
            pygame.draw.ellipse(surf, SEAM, rect.inflate(2, 2))
            pygame.draw.ellipse(surf, BALL_COLOR, rect)
            return
        pygame.draw.circle(surf, (40, 44, 20), (sx, sy), r + 1)
        pygame.draw.circle(surf, self.tint or BALL_COLOR, (sx, sy), r)
        if self.cloak > 0:                          # aparecendo e sumindo (borda da bola fantasma)
            pygame.draw.circle(surf, (230, 240, 255), (sx, sy), r, 1)
            return
        k = math.sin(self.spin)
        pygame.draw.arc(surf, (250, 252, 230), (sx - r + 1, sy - r + 1 + round(k * 2), r * 2 - 2, r * 2 - 2),
                        0.3, 2.8, 1)
        surf.fill((255, 255, 230), (sx - 2, sy - 3, 2, 2))


class RacketLayer(Entity):
    """A raquete na mão do jogador (desenhada logo depois dele, na mesma ordem do chão)."""

    def __init__(self, fighter):
        super().__init__(fighter.x, fighter.y)
        self.f = fighter
        self.caos = None                # tenis_super.Caos da partida (a raquete brilha com o SUPER)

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
        k = f.draw_scale
        scale = k / BODY_SCALE
        if direction in ("direita", "esquerda"):
            facing = 1 if direction == "direita" else -1
            ang = f.t_rang * facing
        else:
            facing = 1 if f.facing[0] >= 0 else -1
            ang = (f.t_rang if f.t_swing_anim > 0 else 40) * facing
        trail = [a * facing for a in f.t_rtrail]
        if f.t_dive or f.t_down:            # mergulho: braço esticado na direção do pulo
            ddx, ddy = f.t_dive_dir
            hand = (sx + ddx * 22 * k, sy - 14 * k + ddy * 10 * k)
            ang = math.degrees(math.atan2(ddx * 0.9, 0.3 - ddy * 0.5))
            trail = []
        hot = f.t_hot > 0 or f.t_fire
        if f.cloak >= 1.0:
            return                          # SOMBRA: sumiu junto com o tenista
        arte.draw_swing_trail(surf, hand, trail + [ang], scale, hot=hot)
        arte.draw_racket(surf, f.ring_color, hand, ang, scale)
        head = arte.racket_head(hand, ang, scale)
        if f.t_fire:                        # raquete em fogo: chamas saindo da cabeça
            arte.draw_racket_fire(surf, head, scale, f.age)
        if self.caos is not None:
            self.caos.draw_racket_glow(surf, f, head)


# ── a partida ─────────────────────────────────────────────────────────
class TennisMatch(Match):
    music = "futebol"
    min_zoom = 0.55
    INPUT_LAYOUT = "tennis"             # teclas do futebol; no controle, Y = CURTA e RB = SUPER

    def __init__(self, game, session):
        key = session.map_key if session.map_key in quadras.QUADRAS else MAP_KEY
        super().__init__(game, session, key)
        self.court = quadras.of(key)
        self.fx = quadras.Efeitos(self.court, self.arena.floor)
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
            f.t_kind = "golpe"          # golpe armado: golpe | chapada | balao | curta | mergulho
            f.t_sweet = None            # quadro do ponto certo, visto no aperto (quique ou voleio)
            f.t_hold = 0                # quadros segurando o GOLPE desde o aperto
            f.t_hold_ok = False         # ainda pode virar chapada (não soltou antes da carga)
            f.t_charging = False        # carregando a chapada (a raquetada sai ao soltar)
            f.t_dive = 0                # quadros de mergulho no ar
            f.t_dive_dir = (0.0, 0.0)
            f.t_down = 0                # quadros no chão depois do mergulho
            f.t_dive_cd = 0
            f.t_slide = 0.0             # grama: quanto ainda escorrega no chão depois do mergulho
            f.t_kinds = {}              # quantos de cada golpe (chapada, balão, curtinha...)
            f.t_anim = "golpe_dir"      # pose do último golpe (saque, golpe_dir, golpe_esq, voleio, smash, balao)
            f.t_rang = float(arte.IDLE_ANGLE)   # ângulo da raquete (olhando para a direita), gira suave
            f.t_rtrail = []             # ângulos dos últimos quadros do golpe (o rastro da raquete)
            f.t_hot = 0                 # quadros de rastro de fogo (chapada e smash)
            if setup.cpu:
                self.controllers[f] = TennisAI(session.difficulty)
                f.speed *= BALL_DIFFICULTIES[session.difficulty]["speed"]
            else:
                game.inputs[setup.slot].set_layout(self.INPUT_LAYOUT)
                self.controllers[f] = game.inputs[setup.slot]
            self.rackets.append(RacketLayer(f))
        self.ball = TennisBall(TCourt.NET_X, TCourt.MID_Y)
        self.ball.fire = self.court.fire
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
        self.path = []                  # caminho previsto da bola (o 1º ponto é o próximo quadro)
        self.path_frame = 0             # quadro do 1º ponto do caminho
        self.rally = 0                  # golpes no ponto
        self.longest = 0
        self.banner = None              # (texto grande, texto pequeno, cor)
        self.banner_age = 0
        self.call = None                # fala da IARA: (texto, quadros)
        self.toss_frame = 0             # quadro em que o saque foi lançado
        self.cpu_wait = CPU_SERVE_WAIT
        self.result_side = None
        self.stats = {"pontos": 0, "dentro": 0, "golpes": 0, "saques": 0, "saques_dentro": 0}
        self.marks = []                 # marcas do quique no saibro: [x, y, idade]
        self.eye = None                 # olho da IARA aberto: {x, y, axis, edge, inside, t, path}
        self.ball_path = []             # últimas posições da bola (x, y, z): o rastro no olho da IARA (grama)
        self.eyes = 0                   # quantas vezes o olho abriu
        self.tslow = 0                  # quadros de tela de câmera lenta que faltam
        self.tslow_len = 0
        self.slow_focus = None          # ("smash", quem bateu) ou ("game", quem ganhou)
        self.slows = 0                  # quantas câmeras lentas
        self._smash_slow_at = -SLOW_EVERY_POINTS
        self._latched = {}              # botões apertados nos quadros pulados da câmera lenta
        self.point_side = None          # quem ganhou o último ponto (comemora; o outro lamenta)
        self.cheer = 0                  # quadros de torcida pulando
        self._iara = {}
        players = [(f.side, f.stats.key, f.stats.name) for f in self.fighters]
        self.crowd = estadio.Torcida(self.assets, TCourt.W, TCourt.NET_X, players,
                                     seed=sum(ord(c) for _, key, _ in players for c in key), look=self.court.crowd)
        self.crew = estadio.Equipe(KID_POSTS, LINE_JUDGES, PHOTOGRAPHERS, KID_BOUNDS, TCourt.NET_X)
        # SUPERs, raquete em fogo e rali quente (tenis_super); a opção TÊNIS LIMPO desliga os três
        self.caos = supers.Caos(self, on=not settings.get("tenis_limpo"))
        self.effects.append(supers.CaosLayer(self.caos))
        for r in self.rackets:
            r.caos = self.caos
        self.entrada = None             # a entrada em quadra rodando (tenis_entrada), antes do 1º saque
        self.cerimonia = None           # a cerimônia do campeão rodando (tenis_cerimonia), depois do último ponto
        self.voz = narracao.Voz(self.assets)        # a IARA no alto-falante (opção NARRAÇÃO)
        self._setup_point()

    # ── a entrada em quadra (tenis_entrada) ──
    @property
    def in_intro(self):
        """Um vídeo na tela (a entrada ou a cerimônia): OK avança, START pula, a partida não anda."""
        return self.entrada is not None or self.cerimonia is not None

    def intro_pair(self):
        """Quem joga (lado e personagem): na revanche da mesma dupla a entrada é a CURTA."""
        return tuple(sorted((f.side, f.stats.key) for f in self.fighters))

    def begin_intro(self, mode=None, server=None):
        """Antes do 1º saque: a entrada em quadra. A PlayScene chama ao criar a partida. Regra ENTRADA:
        COMPLETA (CURTA na revanche da mesma dupla), CURTA ou DESLIGADA. Sem os vídeos do estádio no
        jogo, não acontece e o P1 saca primeiro, como antes. Devolve True se a entrada começou."""
        mode = mode or settings.get("tenis_entrada")
        if mode not in entrada.MODES or mode == "desligada" or self.entrada is not None or self.frame:
            return False
        rematch = getattr(self.session, "entrada_de", None) == self.intro_pair()
        short = mode == "curta" or rematch
        if not entrada.available(self.court.key, short):
            if short or not entrada.available(self.court.key, True):
                return False
            short = True
        self.entrada = entrada.Entrada(self, short=short, server=server, rematch=rematch)
        self.placar.server = self.placar.tb_first = self.entrada.server     # a moeda decide quem saca
        self.music = None               # a música da partida entra na subida da câmera
        self.state = "entrada"
        ball = self.ball
        ball.held_by = None
        ball.hidden = True              # a bola só aparece no 1º saque (o gandula joga)
        self.crew.throw = None
        for kid in self.crew.kids:
            if kid.state == "throw":
                kid.state, kid.t = "post", 0
        self.place_at_net()
        self.hold_top_camera()
        return True

    def _intro_input(self):
        """Quem joga: ATACAR ou OK avança um plano; START pula a entrada."""
        for f, ctrl in self.controllers.items():
            if f.is_cpu or not hasattr(ctrl, "pressed"):
                continue
            if ctrl.pressed("pause"):
                self.skip_intro()
                return
            if ctrl.pressed("attack") or ctrl.pressed("confirm"):
                self.next_intro()

    def next_intro(self):
        if self.entrada is not None:
            self.entrada.next_shot()
        elif self.cerimonia is not None:
            self.cerimonia.next_shot()

    def skip_intro(self):
        if self.entrada is not None:
            self.entrada.skip()
        elif self.cerimonia is not None:
            self.cerimonia.skip()

    def place_at_net(self):
        """Os dois na rede, de frente um para o outro (onde a moeda é jogada)."""
        for f in self.fighters:
            x, y = entrada.NET_SPOTS[f.side]
            f.x, f.y = float(x), float(y - entrada.FOOT)
            f.vx = f.vy = 0.0
            f.steer(0, 0)
            f.facing = (float(TCourt.toward(f.side)), 0.0)
            f.sport_pose = None
            f.t_walk = None

    def hold_top_camera(self):
        """A câmera do jogo parada no ponto onde o vídeo do drone termina (a quadra inteira)."""
        cam = self.camera
        cam.level = cam.levels[-1]
        cam.zoom = float(cam.level)
        vw, vh = cam.view_size
        cam.x = float(min(max(0, (TCourt.W - vw) / 2), max(0, cam.world_w - vw)))
        cam.y = float(min(max(0, (TCourt.H - vh) / 2), max(0, cam.world_h - vh)))

    def intro_world_step(self):
        """O mundo por baixo da entrada (torcida e efeitos da quadra) anda sem a partida andar."""
        self.frame += 1
        self.crowd.update(TCourt.NET_X, False)
        self.fx.update()

    def walk_to_serve(self):
        """Depois da subida: cada um vai trotando para o lugar do 1º saque. True quando os dois chegam."""
        self.intro_world_step()
        spots = self._serve_spot()
        srv = self.server
        done = True
        for f in self.fighters:
            tx, ty = spots[0] if f is srv else spots[1]
            dx, dy = tx - f.x, ty - f.y
            dist = math.hypot(dx, dy)
            if getattr(f, "t_walk", None) is None:
                f.t_walk = 0.0
            if dist <= INTRO_JOG:
                f.x, f.y = float(tx), float(ty)
                f.facing = (float(TCourt.toward(f.side)), 0.0)
                f.sport_pose = None
                continue
            done = False
            f.x += dx / dist * INTRO_JOG
            f.y += dy / dist * INTRO_JOG
            f.facing = (dx / dist, dy / dist)
            f.t_walk += INTRO_JOG
            f.sport_pose = ("andar", int(f.t_walk / 8))
            self._turn_racket(f)
        return done

    # ── a cerimônia do campeão (tenis_cerimonia) ──
    def begin_ceremony(self, side, mode=None):
        """Depois do último ponto: a cerimônia de quem ganhou (lado `side`). Regra CERIMÔNIA: COMPLETA
        (CURTA no JOGAR DE NOVO da mesma dupla), CURTA ou DESLIGADA. Sem os vídeos no jogo, não
        acontece (o fim de antes). Devolve True se começou."""
        mode = mode or settings.get("tenis_cerimonia")
        if mode not in cerimonia.MODES or mode == "desligada" or self.cerimonia is not None or side is None:
            return False
        short = mode == "curta" or getattr(self.session, "cerimonia_de", None) == self.intro_pair()
        if not cerimonia.available(self.court.key, side, short):
            if short or not cerimonia.available(self.court.key, side, True):
                return False
            short = True
        self.cerimonia = cerimonia.Cerimonia(self, side, short=short)
        self.state = "cerimonia"
        self.banner = None
        self.call = None
        self.ball.hidden = True
        self.hold_top_camera()          # o 1º quadro da descida é a câmera do jogo lá no alto
        return True

    def end_ceremony(self, skipped=False):
        """Fim da cerimônia: a tela de resultado."""
        if self.cerimonia is None:
            return
        self.cerimonia = None
        self.session.cerimonia_de = self.intro_pair()
        entrada.set_ambience(self.assets, None)
        self._finish()

    def end_intro(self, skipped=False):
        """Fim da entrada: quem ganhou na moeda saca o 1º ponto (TEMPO!)."""
        e = self.entrada
        if e is None:
            return
        self.entrada = None
        self.session.entrada_de = self.intro_pair()
        self.placar.server = self.placar.tb_first = e.server
        self.music = type(self).music
        self.assets.music(self.music)
        entrada.set_ambience(self.assets, None)
        for f in self.fighters:
            f.sport_pose = None
            f.t_walk = None
        self.state = "saque"
        self._setup_point()
        self.camera.focus(self.focus_points())
        srv = self.server
        self.banner = ("TEMPO!", f"{who(srv)} {srv.stats.name.upper()} SACA", theme.BRASS)
        self.banner_age = 0
        if skipped:
            self._say(f"MOEDA: {'CARA' if e.server == 0 else 'COROA'}!")
        self.assets.play("apito", 0.35)
        humans = [f.slot for f in self.fighters if not f.is_cpu and f.slot]
        hub.set_phase("playing", active=humans)
        for slot in humans:
            hub.buzz(slot, "go", force=True)

    # ── consultas ────────────────────────────
    def assist_of(self, f):
        """A ajuda de quem joga (a CPU usa a da dificuldade dela)."""
        if f.is_cpu:
            return CPU_ASSIST.get(self.session.difficulty, CPU_ASSIST["normal"])
        return self.caos.assist(f, self.assist)          # HACK: sem o ímã

    def side_player(self, side):
        return next(f for f in self.fighters if f.side == side)

    @property
    def server(self):
        return self.side_player(self.placar.server)

    def world_entities(self):
        return self.fighters + self.rackets + [self.ball]

    def focus_points(self):
        b = self.ball
        if self.tslow > 0 and self.slow_focus is not None:     # câmera lenta: chega perto do lance
            kind, f = self.slow_focus
            if kind == "smash":
                return [(b.x, b.y - b.z * 0.5), (f.x, f.y - 30)]
            return [(f.x, f.y - 30)]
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
        self.crew.release(self.ball)            # a bola do ponto que acabou fica no chão para o gandula
        (sx, sy), (rx, ry) = self._serve_spot()
        srv = self.server
        rcv = self.side_player(1 - srv.side)
        for f, (x, y) in ((srv, (sx, sy)), (rcv, (rx, ry))):
            f.x, f.y = float(x), float(y)
            f.vx = f.vy = 0.0
            f.facing = (float(TCourt.toward(f.side)), 0.0)
            f.t_armed = 0
            f.t_press = None
            f.t_charging = f.t_hold_ok = False
            f.t_dive = f.t_down = 0
        self.ball.held_by = srv
        self.ball.set_spin(*self.court.spin)
        self.ball.hot = None
        self.path = []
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
        self.crew.serve_ball(self, throw=not self.second)      # no 2º saque a bola já está no bolso

    def _hold_ball(self):
        f = self.ball.held_by
        if f is None:
            return
        self.ball.x = f.x + TCourt.toward(f.side) * 10
        self.ball.y = f.y + 2
        self.ball.z = 40.0

    # ── botões ───────────────────────────────
    def press(self, f, stick=(0.0, 0.0), kind="golpe"):
        """Um botão de golpe: no saque o GOLPE lança e bate; no rali arma a raquetada (`kind`: golpe,
        balao ou curta). Segurar o GOLPE depois do aperto vira carga de chapada (ver hold)."""
        if self.state == "saque" and f is self.server and self.ball.held_by is f:
            if kind != "golpe":
                return False
            self.toss(f)
            return True
        if self.state == "lance" and f is self.server:
            if kind != "golpe":
                return False
            self.serve(f, stick)
            return True
        if self.state != "rali" or f.t_armed > 0 or f.t_recover > 0 or f.t_charging or f.t_down or f.t_dive:
            return False
        self._arm(f, stick, kind)
        f.t_hold = 1
        f.t_hold_ok = kind == "golpe"
        return True

    def _arm(self, f, stick, kind):
        f.t_armed = self.assist_of(f).window + SWING_LEAD + 2
        f.t_press = self.frame
        f.t_aim = stick
        f.t_kind = kind
        v = self.volley_point(f)
        f.t_sweet = v[2] if v is not None else self.ideal[2] if self.ideal else None

    def hold(self, f, held, stick=(0.0, 0.0)):
        """Chamado a cada quadro com o GOLPE segurado ou não. Segurou além de HOLD_CHAPADA: a raquetada
        espera (carga) e sai como CHAPADA quando soltar, com o tempo contado do soltar."""
        if f.t_charging:
            f.t_hold += 1
            if held and f.t_hold < HOLD_MAX and self.state == "rali" and not self.dead:
                return
            f.t_charging = False
            f.t_hold_ok = False
            if not held and self.state == "rali" and not self.dead:
                self._arm(f, stick, "chapada")
            return
        if not f.t_hold_ok:
            return
        if not held or f.t_armed <= 0:
            f.t_hold_ok = False                 # soltou cedo: golpe normal
            return
        f.t_hold += 1
        if f.t_hold >= HOLD_CHAPADA:
            f.t_charging = True                 # a raquetada armada espera o soltar
            f.t_armed = 0
            if not f.is_cpu and f.slot:
                rumble.buzz(f.slot, rumble.TICK)    # tremidinha: a CHAPADA está carregada, é só soltar

    def dive(self, f, stick=(0.0, 0.0)):
        """MERGULHO: voa na direção do analógico (sem mexer, para a bola) e alcança mais longe; depois
        fica no chão meio segundo."""
        if self.state != "rali" or self.dead or f.t_dive or f.t_down or f.t_dive_cd:
            return False
        dx, dy = stick
        if math.hypot(dx, dy) < 0.3:
            spot = self.spot_for(f)
            tx, ty = spot if spot is not None else (self.ball.x, self.ball.y)
            dx, dy = tx - f.x, ty - f.y
        d = math.hypot(dx, dy)
        if d < 1:
            dx, dy, d = float(TCourt.toward(f.side)), 0.0, 1.0
        f.t_dive_dir = (dx / d, dy / d)
        f.t_dive = DIVE_FRAMES
        f.t_dive_cd = DIVE_COOLDOWN + DIVE_FRAMES + DIVE_DOWN
        f.t_charging = f.t_hold_ok = False
        if f.t_armed <= 0 and self.target == f.side:
            self._arm(f, (0.0, 0.0), "mergulho")
            f.t_armed = DIVE_FRAMES + 4
        f.facing = f.t_dive_dir if abs(f.t_dive_dir[0]) > 0.2 else (float(TCourt.toward(f.side)), 0.0)
        self.assets.play("dash", 0.35, at=f.x)
        self.dust(f.x, f.y + FEET, 4)
        return True

    def toss(self, f):
        self.crew.catch(self.ball)              # apertou antes da bola do gandula chegar: pega na hora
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
        f.t_anim = "saque"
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
        shot = {"kind": "saque", "q": q, "miss": miss, "speed": speed}
        self.caos.serve_shot(f, shot)               # SAQUE DO FIM: não erra e sai mais rápido
        miss, speed = shot["miss"], shot["speed"]
        if miss:
            tx, ty = _wide_of_box(tx, ty, x0, y0, x1, y1)
        elif shot.get("super"):                     # o SAQUE DO FIM cai sempre na caixa
            tx = min(max(tx, x0 + 12), x1 - 12)
            ty = min(max(ty, y0 + 12), y1 - 12)
        b = self.ball
        b.x = f.x + TCourt.toward(s) * 8
        b.y = f.y
        clearance = -14 if miss and random.random() < 0.45 else CLEARANCE
        b.vx, b.vy, b.vz, _ = plan_shot(b.x, b.y, max(60.0, b.z), tx, ty, speed, clearance=clearance)
        b.z = max(60.0, b.z)
        self.state = "rali"
        self.serving = True
        self._launched(f)
        self.caos.launched(f, shot)
        self.stats["saques"] += 1
        f.t_serves += 1
        self.assets.play("chute_forte" if q > 0.75 else "chute", 0.45, at=b.x)
        if q > 0.85:
            self.popup(f.x, f.y - 70, "SAQUE PERFEITO!", theme.BRASS)
            self.caos.gain(f, supers.GAIN_PERFECT)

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
        path = predict(b.x, b.y, b.z, b.vx, b.vy, b.vz, spin=(b.keep, b.roll))
        self.path, self.path_frame = path, self.frame + 1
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
    def reach_of(self, f):
        return self.assist_of(f).reach + (DIVE_REACH if f.t_dive else 0) + self.caos.reach_bonus(f)

    def at_net(self, f):
        return abs(f.x - TCourt.NET_X) <= NET_ZONE

    def top_of(self, f):
        """A raquete de `f` alcança até essa altura: pulando para o smash perto da rede ou depois do
        quique; no mergulho e no fundo antes do quique, só a altura normal."""
        if f.t_dive or (self.bounces == 0 and not self.at_net(f)):
            return REACH_Z
        return SMASH_Z + self.caos.top_bonus(f)

    def hittable(self, f):
        """A bola está ao alcance da raquete de `f` agora?"""
        b = self.ball
        if self.state != "rali" or self.dead or self.target != f.side:
            return False
        if self.serving and self.bounces == 0:
            return False                       # o saque precisa quicar antes
        if TCourt.side_of_x(b.x) != f.side or b.z > self.top_of(f):
            return False
        return math.hypot(b.x - f.x, b.y - (f.y + 4)) <= self.reach_of(f)

    def _next_ball(self):
        s = self.ball.state()
        step_ball(s)
        return s

    def _leaving(self, f):
        """A bola sai do alcance no próximo quadro?"""
        s = self._next_ball()
        return math.hypot(s[0] - f.x, s[1] - (f.y + 4)) > self.reach_of(f) or s[2] > self.top_of(f)

    def _closest(self, f):
        """A bola está no ponto mais perto de `f` (no próximo quadro ela já se afasta)?"""
        b, s = self.ball, self._next_ball()
        return math.hypot(s[0] - f.x, s[1] - (f.y + 4)) >= math.hypot(b.x - f.x, b.y - (f.y + 4))

    def _try_contact(self, f):
        if f.t_armed <= 0:
            return
        f.t_armed -= 1
        if self.hittable(f):
            sweet = self.ideal[2] if self.ideal else None
            if f.t_kind == "mergulho" or f.t_dive:
                self._strike(f)                             # mergulho: pega no que alcançar
                return
            if self.bounces == 0 and self.at_net(f):        # voleio ou smash: bate no ponto mais perto
                if self._closest(f) or self._leaving(f):
                    self._strike(f)
                    return
            elif sweet is None or self.frame >= sweet or self._leaving(f):
                self._strike(f)
                return
        if f.t_armed == 0:
            f.t_anim = self._ready_anim(f)
            f.t_swing_anim = SWING_ANIM                     # bateu no vento
            f.t_recover = SWING_RECOVER

    def timing_error(self, f):
        """Quadros de diferença entre o aperto e o aperto perfeito (negativo = cedo)."""
        sweet = f.t_sweet if f.t_sweet is not None else self.ideal[2] if self.ideal else None
        if sweet is None or f.t_press is None:
            return 0
        return f.t_press - (sweet - SWING_LEAD)

    def volley_point(self, f):
        """Perto da rede: o ponto do caminho antes do quique, ao alcance da raquete (até a altura do
        smash), mais perto de `f` na direção da quadra. None se `f` está no fundo ou a bola só passa
        alta. Devolve (x, y, quadro, z)."""
        if self.state != "rali" or self.dead or self.target != f.side or not self.path:
            return None
        if not self.at_net(f):
            return None
        if self.serving:
            return None
        if self.mark is not None and abs(f.x - TCourt.NET_X) > abs(self.mark[0] - TCourt.NET_X) - 20:
            return None                         # já está atrás do quique: rebate depois dele
        best = None
        for i, (x, y, z, bounces) in enumerate(self.path):
            frame = self.path_frame + i
            if bounces >= 1:
                break
            if frame <= self.frame or TCourt.side_of_x(x) != f.side or z > SMASH_Z or z < 6:
                continue
            gap = abs(x - f.x)
            if best is None or gap < best[0]:
                best = (gap, (x, y, frame, z))
        if best is None or best[0] > 150:
            return None                         # o lugar de pegar no ar fica longe: deixa quicar
        return best[1]

    def shot_kind(self, f):
        """Qual golpe sai agora: smash numa bola alta, mergulho no ar, senão o que foi armado."""
        if f.t_dive or f.t_kind == "mergulho":
            return "mergulho"
        if self.ball.z > REACH_Z:
            return "smash"
        return f.t_kind

    def _strike(self, f, force_kind=None, force_q=None):
        """A raquetada de `f` na bola. `force_kind` e `force_q` são dos SUPERs que batem sozinhos (o
        GANCHO e o SMASH VOADOR)."""
        b = self.ball
        err = self.timing_error(f)
        a = self.assist_of(f)
        window = a.window
        kind = force_kind or self.shot_kind(f)
        volley = self.bounces == 0
        if kind == "mergulho":
            q = 0.4
        elif volley:
            q = max(0.35, 1 - abs(err) / (window * 1.5))     # no ar é reflexo: nunca erra só pelo tempo
        else:
            q = 1 - abs(err) / window
        if force_q is not None:
            q, err = force_q, 0
        f.t_armed = 0
        f.t_charging = f.t_hold_ok = False
        f.t_swing_anim = SWING_ANIM
        f.t_recover = 6
        f.face(b)
        if kind in ("smash", "balao"):
            f.t_anim = kind
        elif kind != "mergulho":
            f.t_anim = "voleio" if volley else "golpe_esq" if b.y < f.y - 2 else "golpe_dir"
        f.t_hot = SWING_ANIM if kind in ("chapada", "smash") else 0
        s = f.side
        r = 1 - s
        stick = getattr(f, "t_aim", (0.0, 0.0)) or (0.0, 0.0)
        margin = a.margin
        toward = TCourt.toward(s)
        foe = self.side_player(r)
        away = -1 if foe.y > TCourt.MID_Y else 1
        base = TCourt.baseline(r)
        half = TCourt.HALF - margin
        # profundidade: para a frente = funda, para trás = curta; sem mexer, a de cada golpe
        push = stick[0] * toward
        aimed = abs(stick[1]) > 0.3 or abs(push) > 0.4
        court = self.court
        spin = court.spin
        clearance = CLEARANCE
        flight = None                       # quadros no ar (balão e curtinha), em vez da velocidade
        risk = 1.0
        spread_k = 1.0
        if kind == "balao":
            depth = 0.86 - 0.3 * (1 - max(0.0, q))          # balão ruim cai curto (e dá smash)
            flight = LOB_FRAMES * (0.78 + 0.22 * max(0.0, q))
            risk = 0.6
        elif kind == "curta":
            depth = 0.16 + 0.3 * (1 - max(0.0, q))          # curtinha ruim fica comprida e quica alto
            flight = DROP_FRAMES
            good = max(0.0, q)
            spin = (court.drop[0] + (court.keep - court.drop[0]) * (1 - good),
                    court.drop[1] + (court.roll - court.drop[1]) * (1 - good))
            clearance = 6
            risk = 1.3
        elif kind == "smash":
            depth = 0.55
            clearance = 0
            risk = 0.5
        elif kind == "mergulho":
            depth = 0.62
            clearance = CLEARANCE + 24
            risk = 0.5
        elif kind == "chapada":
            depth = 0.74
            clearance = 4
            close = abs(b.x - TCourt.NET_X) < 420
            risk = 0.8 if (b.z >= 50 or close or volley) else 1.8      # forte contra bola alta ou curta
            spread_k = 1.2
        else:
            depth = 0.78 if push > 0.4 else 0.4 if push < -0.4 else 0.62
        if kind in ("balao", "smash", "chapada", "mergulho") and abs(push) > 0.4:
            depth = min(0.9, depth + 0.12) if push > 0 else max(0.25, depth - 0.25)
        tx = TCourt.NET_X + (base - TCourt.NET_X) * depth
        if abs(stick[1]) > 0.3:
            ty = TCourt.MID_Y + half * max(-1.0, min(1.0, stick[1]))
        elif kind == "smash":
            ty = TCourt.MID_Y + away * half * 0.85
        elif kind == "mergulho":
            ty = TCourt.MID_Y + away * half * 0.2
        else:
            ty = TCourt.MID_Y + away * half * 0.55
        tx = min(max(tx, min(base, TCourt.NET_X) + margin), max(base, TCourt.NET_X) - margin)
        if kind == "curta":                 # a curtinha pode cair perto da rede (a margem é do fundo)
            tx = TCourt.NET_X + (base - TCourt.NET_X) * depth
        # o erro: tempo muito ruim sempre erra; no resto, a chance cresce com o tempo ruim
        miss = q < 0 or random.random() < a.risk * risk * (1 - q) ** 2
        spread = a.scatter * spread_k * (1 - max(0.0, q))
        ang = random.uniform(0, math.tau)
        k = random.random()
        tx += math.cos(ang) * spread * k
        ty += math.sin(ang) * spread * k
        if miss:
            tx, ty = _out_of_court(r, tx, ty)
            if kind == "curta" and random.random() < 0.6:
                tx, ty = TCourt.NET_X + toward * 30, ty     # curtinha errada morre na rede
        elif q > 0.5 and kind in ("golpe", "chapada") and random.random() < LINE_SHOT:
            tx, ty = _on_the_line(r, tx, ty)
        z0 = min(max(b.z, 16.0), SMASH_Z if kind == "smash" else 80.0)
        mult = {"chapada": 1.34, "smash": 1.75, "mergulho": 0.72}.get(kind, 1.0)
        speed = BASE_SPEED * mult * (0.8 + 0.25 * max(0.0, q) + (0.22 if q > 0.85 and aimed else 0.0))
        # os SUPERs (o de quem bate e o da bola que chegou), a raquete em fogo e o rali quente
        shot = {"kind": kind, "q": q, "volley": volley, "tx": tx, "ty": ty, "miss": miss, "speed": speed,
                "flight": flight, "clearance": clearance, "spin": spin}
        self.caos.shot(f, shot)
        if shot["miss"] and not miss:
            tx, ty = _out_of_court(r, shot["tx"], shot["ty"])
        else:
            tx, ty = shot["tx"], shot["ty"]
        miss, speed, flight, clearance, spin = (shot["miss"], shot["speed"], shot["flight"], shot["clearance"],
                                                shot["spin"])
        if flight is not None:
            dist = math.hypot(tx - b.x, ty - b.y)
            speed = dist / flight
        if miss and random.random() < 0.4:
            clearance = -12
        b.vx, b.vy, b.vz, _ = plan_shot(b.x, b.y, z0, tx, ty, speed, clearance=clearance)
        b.z = z0
        b.set_spin(*spin)
        b.hot = kind if kind in ("chapada", "smash") else None
        if volley and self.hitter is not None and self.hitter != s and not self.serving:
            h = self.side_player(self.hitter)        # pegou de voleio: a bola do outro valeu (estava em jogo)
            h.t_in += 1
            h.t_shots_in += 1
            self.stats["dentro"] += 1
        self.serving = False
        self.stats["golpes"] += 1
        f.t_shots += 1
        shown = "voleio" if volley and kind == "golpe" else kind
        f.t_kinds[shown] = f.t_kinds.get(shown, 0) + 1
        self._launched(f)
        self.caos.launched(f, shot)
        self._shot_effects(f, kind, q, err, volley)
        if q > 0.85 and kind != "mergulho" and force_q is None:
            self.caos.gain(f, supers.GAIN_PERFECT)
        if kind == "smash" and not miss:
            self._maybe_slow_smash(f)

    def _maybe_slow_smash(self, f):
        """Câmera lenta no smash de quem joga (não da CPU) que o outro não alcança: a bola cai dentro e
        longe dele. No máximo uma a cada SLOW_EVERY_POINTS pontos."""
        if f.is_cpu or self.stats["pontos"] - self._smash_slow_at < SLOW_EVERY_POINTS:
            return
        if self.mark is None or not TCourt.in_singles(1 - f.side, *self.mark):
            return
        foe = self.side_player(1 - f.side)
        if math.hypot(foe.x - self.mark[0], foe.y - self.mark[1]) < 220:
            return
        self._start_slow(SLOW_SMASH, ("smash", f))

    def _start_slow(self, frames, focus):
        self.tslow = self.tslow_len = frames
        self.slow_focus = focus
        self.slows += 1
        if focus[0] == "smash":
            self._smash_slow_at = self.stats["pontos"]

    def _shot_effects(self, f, kind, q, err, volley):
        """Som, letreiro e tremida de cada golpe."""
        b = self.ball
        y = f.y - 70
        if kind == "smash":
            self.assets.play("cravada", 0.5, at=b.x)
            self.camera.shake(5)
            self.popup(f.x, y, "SMASH!", (255, 120, 60))
            self.burst(b.x, b.y - b.z, (255, 200, 120), 10, speed=4)
            return
        if kind == "chapada":
            self.assets.play("chute_forte", 0.55, at=b.x)
            self.camera.shake(2)
            self.popup(f.x, y, "CHAPADA!", (255, 140, 70))
            return
        if kind == "mergulho":
            self.assets.play("chute", 0.4, at=b.x)
            self.popup(f.x, y, "MERGULHO!", theme.BONE)
            return
        if kind == "balao":
            self.assets.play("chute", 0.35, at=b.x)
            self.popup(f.x, y, "BALÃO!", (150, 210, 255))
            return
        if kind == "curta":
            self.assets.play("chute", 0.3, at=b.x)
            self.popup(f.x, y, "CURTINHA!", (200, 255, 160))
            return
        self.assets.play("chute_forte" if q > 0.8 else "chute", 0.4, at=b.x)
        if q > 0.85 and not volley:
            self.popup(f.x, y, "PERFEITO!", theme.BRASS)
        elif volley:
            self.popup(f.x, y, "VOLEIO!", theme.BONE)
        elif q < 0:
            self.popup(f.x, y, "CEDO!" if err < 0 else "TARDE!", (255, 140, 110))

    # ── laço ─────────────────────────────────
    def update(self):
        if self.finished:
            return
        self.voz.update()
        if self.entrada is not None:                # a entrada em quadra (vídeo, moeda, posições)
            self._intro_input()
            if self.entrada is not None:
                self.entrada.update()
            return
        if self.cerimonia is not None:              # a cerimônia do campeão (vídeo, taça, capa do jornal)
            self._intro_input()
            if self.cerimonia is not None:
                self.cerimonia.update()
            return
        if self.eye is not None:                    # olho da IARA: tudo parado olhando a marca
            self.eye["t"] += 1
            if self.eye["t"] >= EYE_FRAMES:
                self.eye = None
            self.camera.focus(self.focus_points())
            return
        if self.tslow > 0:
            self.tslow -= 1
            if self.tslow % SLOW_EVERY:             # câmera lenta: este quadro de tela não anda o jogo
                self._latch()
                self.camera.focus(self.focus_points())
                return
        super().update()

    def _latch(self):
        """Guarda os botões apertados nos quadros que a câmera lenta pula (senão o aperto se perde)."""
        for f, ctrl in self.controllers.items():
            if not hasattr(ctrl, "axis"):
                continue
            for action in ("attack", "special", "dribble", "dodge", "super"):
                if ctrl.pressed(action):
                    self._latched.setdefault(f, set()).add(action)

    def step(self):
        if self.cheer:
            self.cheer -= 1
        self.crowd.update(self.ball.x, self.state == "rali" and self.rally >= estadio.HOT_RALLY)
        self.crew.update(self)
        self.fx.update()
        if self.court.key == quadras.GRAMA.key and self.frame % 10 == 0:
            for f in self.fighters:                 # a grama vai gastando onde os pés passam
                if math.hypot(f.vx, f.vy) > 1.0:
                    self.fx.step_on(f.x, f.y + FEET)
        for m in self.marks:
            m[2] += 1
        if self.marks and self.marks[0][2] >= MARK_LIFE:
            self.marks = [m for m in self.marks if m[2] < MARK_LIFE]
        if self.banner:
            self.banner_age += 1
        if self.call:
            text, left = self.call
            self.call = (text, left - 1) if left > 1 else None
        if self.ending:
            if self.ending > 1 or not self.voz.busy():      # a tela de resultado espera a IARA terminar
                self.ending -= 1
            if self.frame % 4 == 0 and self.result_side is not None:
                self.burst(random.uniform(300, TCourt.W - 300), random.uniform(200, 600),
                           theme.TEAM_COLORS[self.result_side], 6, speed=3, gravity=0.15, size=5)
            if self.ending == 0:
                self._finish()
            return
        for f in self.fighters:
            for name in ("t_swing_anim", "t_recover", "t_dive_cd", "t_hot"):
                if getattr(f, name) > 0:
                    setattr(f, name, getattr(f, name) - 1)
            if f.t_meter is not None:
                e, w, n = f.t_meter
                f.t_meter = (e, w, n - 1) if n > 1 else None
        self.caos.step()
        for f, ctrl in self.controllers.items():
            if f.t_dive or f.t_down:
                f.steer(0, 0)
                f.sprint_held = False
                f.update(self)
                self._dive_step(f)
            else:
                if hasattr(ctrl, "axis"):
                    self._human(f, ctrl)
                else:
                    ctrl.update(f, self)
                f.update(self)
                self.caos.after_move(f)         # gelo, EXO e a SOMBRA parada
            if not (f.t_dive or f.t_down):
                f.spin = 0
            f.update_stamina()
            self._keep_in_half(f)
            f.sport_pose = self._pose_of(f)
            self._turn_racket(f)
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
        """O que o celular mostra: fôlego (a cada 6 quadros) e o losango do tênis (a cada 3)."""
        if self.frame % 3:
            return
        for f in self.fighters:
            if not f.is_cpu and f.slot:
                if self.frame % 6 == 0:
                    hub.publish_slot(f.slot, stamina=f.stamina, tired=f.exhausted)
                hub.publish_slot(f.slot, tennis=self.pad_state(f))

    def pad_state(self, f):
        """O losango do celular: carga da CHAPADA (0 a 1; 1 = carregada, é só soltar), MERGULHO
        recarregando (1 = acabou de mergulhar, 0 = pronto), GOLPE na hora certa e vez de sacar."""
        if f.t_charging:
            charge = 1.0
        elif f.t_hold_ok and f.t_hold > 1:
            charge = round(min(0.95, f.t_hold / HOLD_CHAPADA), 2)
        else:
            charge = 0.0
        state = {"charge": charge, "dive": round(f.t_dive_cd / (DIVE_COOLDOWN + DIVE_FRAMES + DIVE_DOWN), 2),
                 "now": self.swing_now(f), "serve": self.state in ("saque", "lance") and f is self.server}
        state.update(self.caos.pad(f))              # o botão SUPER: barra, pronto, ligado e o nome
        return state

    def swing_now(self, f):
        """Apertar o GOLPE agora sai no tempo bom? (o GOLPE do celular pulsa). No saque, perto do alto
        do lançamento; no rali, com a bola vindo e `f` perto do ponto de rebater."""
        if self.state == "lance":
            return f is self.server and abs(self.frame - self.toss_apex()) <= self.assist_of(f).serve_window
        if self.state != "rali" or self.dead or self.target != f.side:
            return False
        if f.t_armed > 0 or f.t_recover > 0 or f.t_charging or f.t_dive or f.t_down:
            return False
        v = self.volley_point(f)
        point = v if v is not None else self.ideal
        if point is None:
            return False
        x, y, sweet = point[0], point[1], point[2]
        if math.hypot(x - f.x, y - (f.y + 4)) > self.reach_of(f) + NOW_SLACK:
            return False
        return abs(self.frame - (sweet - SWING_LEAD)) <= self.assist_of(f).window

    def _dive_step(self, f):
        """Mergulho no ar (freando) e depois no chão, sem andar."""
        f.vx = f.vy = 0.0
        right = f.t_dive_dir[0] > 0.15 or (abs(f.t_dive_dir[0]) <= 0.15 and TCourt.toward(f.side) > 0)
        lean = -1 if right else 1                       # o desenho deita para o lado do pulo
        if f.t_dive:
            f.spin = lean * 75 * min(1.0, (DIVE_FRAMES - f.t_dive + 1) / 5)
        else:
            f.spin = lean * 85 if f.t_down > 4 else lean * 85 * f.t_down / 4
        if f.t_dive:
            t = 1 - f.t_dive / DIVE_FRAMES
            step = DIVE_STEP * self.court.dive * (1.3 - t)
            self._dive_move(f, step)
            f.t_dive -= 1
            if f.t_dive == 0:
                f.t_down = self.caos.dive_down(f, DIVE_DOWN)        # o EXO levanta na hora
                f.t_slide = self.court.slide
                self.dust(f.x, f.y + FEET, 6)
                self.assets.play("passo_pesado", 0.3, at=f.x)
        elif f.t_down:
            f.t_down -= 1
            slide = getattr(f, "t_slide", 0.0)
            if slide > 0.5:                             # grama: o corpo escorrega no chão
                self._dive_move(f, slide)
                f.t_slide = slide * 0.78
                for _ in range(3):
                    self.fx.step_on(f.x, f.y + FEET)
                if self.frame % 2 == 0:
                    self._bits(f.x, f.y + FEET, 2)

    def _dive_move(self, f, step):
        f.x += f.t_dive_dir[0] * step
        f.y += f.t_dive_dir[1] * step
        f.y = min(max(f.y, 60.0), TCourt.H - 60.0)
        f.x = min(max(f.x, 60.0), TCourt.W - 60.0)

    def _pose_of(self, f):
        """Pose do tenista: preparação com o golpe armado, contato e terminação depois da raquetada,
        troféu no lançamento do saque e, no fim do ponto, quem ganhou vibra e quem perdeu lamenta."""
        if f.t_dive or f.t_down:
            return "mergulho", 0 if f.t_dive else 1
        if f.t_fly:                                     # SMASH VOADOR: no ar, cravando
            return "smash", 1 if f.t_fly > supers.FLY_FRAMES // 2 else 2
        if f.t_swing_anim > 0:
            t = 1 - f.t_swing_anim / SWING_ANIM
            anim = f.t_anim
            if anim == "saque":
                return "saque", 1 if t < 0.4 else 2
            if len(arte.RACKET_ANGLES[anim]) == 3:
                return anim, 1 if t < 0.45 else 2
            return anim, 1
        if self.state == "lance" and f is self.server:
            return "saque", 0
        if f.t_charging or (f.t_armed > 0 and self.target == f.side and not self.dead):
            return self._ready_anim(f), 0
        if self.state == "ponto" and self.point_side is not None and self.pause > 25 and not f.moving:
            if f.side == self.point_side:
                return "vibra", (self.frame // 10) % 2
            return "lamenta", 0
        return None

    def _ready_anim(self, f):
        """Qual golpe o tenista prepara: balão, smash ou voleio perto da rede, senão direita ou esquerda
        (a bola passando do lado da raquete é direita; do outro lado, esquerda de duas mãos)."""
        b = self.ball
        if f.t_kind == "balao":
            return "balao"
        if self.bounces == 0 and self.at_net(f) and not self.serving:
            return "smash" if b.z > REACH_Z * 0.8 else "voleio"
        y = self.ideal[1] if self.ideal is not None else b.y
        return "golpe_esq" if y < f.y - 2 else "golpe_dir"

    def _turn_racket(self, f):
        """A raquete gira até o ângulo da pose (e guarda o rastro quando gira rápido)."""
        kind, index = f._pose()
        angles = arte.RACKET_ANGLES.get(kind)
        target = angles[min(index, len(angles) - 1)] if angles else arte.IDLE_ANGLE
        before = f.t_rang
        f.t_rang = arte.angle_step(f.t_rang, target, 0.6)
        if f.t_swing_anim > 0 and abs((f.t_rang - before + 180) % 360 - 180) > 6:
            f.t_rtrail.append(before)
            f.t_rtrail = f.t_rtrail[-5:]
        elif f.t_rtrail:
            f.t_rtrail.pop(0)
        if kind in SWING_POSES:                 # golpeando e comemorando: de lado, de frente para a rede
            f.facing = (float(TCourt.toward(f.side)), 0.0)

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

    def spot_for(self, f, raw=False):
        """Onde `f` deveria estar para rebater (o ímã puxa para cá), ou None. Os SUPERs do outro podem
        esconder ou trocar esse ponto (tenis_super.Caos.spot); `raw` dá o ponto de verdade."""
        if self.target != f.side or self.state != "rali" or self.dead:
            return None
        v = self.volley_point(f)
        if v is not None:                   # perto da rede: pega de voleio (ou smash), sem deixar quicar
            x, y = v[0], v[1]
            off = 18 if f.y >= y else -18
            spot = x - TCourt.toward(f.side) * 4, y + off
        elif self.ideal is None:
            return None
        else:
            x, y, _, _ = self.ideal
            off = 22 if f.y >= y else -22
            spot = x - TCourt.toward(f.side) * 6, y + off
        return spot if raw else self.caos.spot(f, spot)

    def repath(self):
        """A bola mudou no meio do caminho (SUPER no quique): refaz o caminho previsto e o ponto certo de
        rebater (a marca do quique fica onde a bola quicou)."""
        b = self.ball
        path = predict(b.x, b.y, b.z, b.vx, b.vy, b.vz, bounces=self.bounces, spin=(b.keep, b.roll))
        self.path, self.path_frame = path, self.frame + 1
        i = ideal_contact(path)
        if i is not None:
            x, y, z, _ = path[i]
            self.ideal = (x, y, self.frame + i + 1, z)
        else:
            self.ideal = None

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
        latched = self._latched.pop(f, ())

        def pressed(action):
            return inp.pressed(action) or action in latched
        if pressed("attack"):
            self.press(f, stick)
        elif pressed("special"):
            self.press(f, stick, "balao")
        elif pressed("dribble"):
            self.press(f, stick, "curta")
        if pressed("dodge"):
            self.dive(f, stick)
        if pressed("super"):
            self.caos.use(f)
        self.hold(f, inp.held("attack"), stick)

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
            b.trail = b.trail[-(6 if b.fire and b.hot else 4):]
        elif b.trail and self.frame % 4 == 0:
            b.trail.pop(0)
        self.caos.ball_step(b)                      # zigue-zague, bola que some, faíscas
        self.ball_path.append((b.x, b.y, b.z))
        self.ball_path = self.ball_path[-8:]
        for x, y, vx, vy, color in self.fx.embers(b):     # quadra Soul: brasas da bola em fogo
            self.particles.append(Particle(x, y, vx, vy, color, random.randint(10, 16), random.choice((2, 3)), -0.02))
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
        if self.caos.wall_check(b, before):           # PAREDÃO NA REDE: o muro devolve
            return
        if bounced:
            b.squash = 3
            if b.vz > 0.8:
                self._mark_bounce(b.x, b.y)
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
        if self.tslow > 0 and self.slow_focus and self.slow_focus[0] == "smash":
            self.tslow = min(self.tslow, 9)             # a câmera lenta do smash acaba no quique
        if self.bounces == 1:
            if self.serving:
                upper = self.server.y > TCourt.MID_Y
                box = TCourt.service_box(1 - hitter, upper)
                x0, y0, x1, y1 = box
                inside = x0 - SLACK_X <= b.x <= x1 + SLACK_X and y0 - SLACK_Y <= b.y <= y1 + SLACK_Y
                self._check_line(b, box, 1 - hitter, inside)
                if not inside:
                    self._fault("FORA!")
                    return
                self.stats["saques_dentro"] += 1
            else:
                inside = TCourt.in_singles(side, b.x, b.y)
                top, bottom = TCourt.MID_Y - TCourt.HALF, TCourt.MID_Y + TCourt.HALF
                court = (TCourt.LEFT, top, TCourt.NET_X, bottom) if side == 0 else \
                    (TCourt.NET_X, top, TCourt.RIGHT, bottom)
                self._check_line(b, court, side, inside)
                if not inside:
                    self._point(1 - hitter, "FORA!", error=hitter)
                    return
            self.stats["dentro"] += 1
            h = self.side_player(hitter)
            h.t_in += 1
            if self.serving:
                h.t_serves_in += 1
            else:
                h.t_shots_in += 1
            self.caos.first_bounce(b)               # CORTE, GRAU, BOMBA... mudam a bola no quique
        else:
            winner = self.side_player(hitter)
            if self.serving:
                winner.t_aces += 1
                self._point(hitter, "ACE!")
            else:
                winner.t_winners += 1
                self._point(hitter, "PONTO!")

    def line_gap(self, x, y, rect, side):
        """Quanto a marca da bola em (x, y) passa da borda de fora da linha mais perto, dentro do
        retângulo `rect` do lado `side` (a borda da rede não conta). Positivo = encostou (dentro).
        Devolve (folga, eixo, borda de fora da linha)."""
        x0, y0, x1, y1 = rect
        half = LINE_W / 2
        if side == 0:
            options = [(x - (x0 - SLACK_X), "x", x0 - half)]
        else:
            options = [((x1 + SLACK_X) - x, "x", x1 + half)]
        options.append((y - (y0 - SLACK_Y), "y", y0 - half))
        options.append(((y1 + SLACK_Y) - y, "y", y1 + half))
        return min(options)

    def _check_line(self, b, rect, side, inside):
        """Bola quase na linha: o olho da IARA abre (a partida para e mostra a marca de perto). Raspando
        por fora (sem o olho), a torcida faz "uuh"."""
        gap, axis, edge = self.line_gap(b.x, b.y, rect, side)
        if abs(gap) > EYE_CLOSE:
            if not inside and gap > -NEAR_LINE:
                self.crowd.uuh()
            return
        self.crowd.uuh()
        self.eye = {"x": b.x, "y": b.y, "axis": axis, "edge": edge, "inside": inside, "t": 0,
                    "path": list(self.ball_path)}
        self.eyes += 1
        self.assets.play("click", 0.45, at=b.x)

    def _mark_bounce(self, x, y):
        """O que o quique deixa: marca e poeira no saibro, folhinhas na grama, a linha acesa e a onda de
        neon na quadra Soul."""
        if not (60 < x < TCourt.W - 60 and 90 < y < TCourt.H - 90):
            return
        if self.court.marks:
            self.marks.append([x, y, 0])
            self.marks = self.marks[-16:]
        self.fx.bounce(x, y)
        self._bits(x, y, 6)

    def _bits(self, x, y, n):
        """Poeira do saibro, folhinhas da grama ou faíscas de neon, na cor da quadra."""
        for _ in range(n):
            self.particles.append(Particle(x + random.uniform(-6, 6), y + random.uniform(-3, 3),
                                           random.uniform(-1.4, 1.4), random.uniform(-1.6, -0.4),
                                           random.choice(self.court.dust), random.randint(16, 28),
                                           random.choice((3, 4)), 0.05))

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
        if text == "FORA!":
            self.crew.out_call(self.ball.x)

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
        self.point_side = side
        self.caos.point(side, why)                  # barra de SUPER, raquete em fogo
        self.cheer = 70 if self.rally >= 6 or event != "ponto" else 30
        self.crowd.point(side, big=event != "ponto" or self.rally >= estadio.HOT_RALLY)
        if event != "ponto" or why == "ACE!":
            self.crew.photo(big=True)
        if event != "ponto":
            self._start_slow(SLOW_GAME, ("game", winner))     # o ponto que fecha o game, em câmera lenta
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
            if self.begin_ceremony(self.result_side):
                return
            self.ending = 150
            winner = self.side_player(self.result_side)
            self.banner = ("FIM DE JOGO", f"{who(winner)} VENCEU!", theme.TEAM_COLORS[self.result_side])
            self.banner_age = 0
            self.assets.play("victory", 0.5)
            self.announce_winner(winner)
            return
        if after == "saque":
            self._setup_serve_again()
            return
        self._setup_point()

    def announce_winner(self, winner):
        """A IARA no alto-falante: "Fim de partida! Vitória de... NOME!", e a torcida explode."""
        assets = self.assets
        self.voz.say([narracao.AFTER_FANFARE, "fim_partida", narracao.SHORT_GAP, "vitoria_de", narracao.NAME_GAP,
                      narracao.name_id(winner.stats.key)],
                     f"FIM DE PARTIDA! VITÓRIA DE... {winner.stats.name.upper()}!",
                     after=lambda: assets.play("torcida", 0.7))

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
    def _iara_img(self, height, index=0):
        """A IARA (núcleo) do tamanho pedido, guardada para não reescalar todo quadro."""
        sprites = self.assets.sprites.get("iara_nucleo")
        if sprites is None:
            return None
        n = len(sprites.frames.get("frente") or ())
        key = (height, index % max(1, n))
        img = self._iara.get(key)
        if img is None:
            src = sprites.frame("frente", key[1])
            img = pygame.transform.scale(src, (max(1, round(src.get_width() * height / src.get_height())), height))
            self._iara[key] = img
        return img

    def _board_lines(self):
        p = self.placar
        name = self.court.name
        games = f"GAMES {p.games[0]}-{p.games[1]}  {name}" if p.length == "normal" else f"RELÂMPAGO  {name}"
        return [("SOUL STRIKE OPEN", theme.BRASS), (f"{p.call(0)}  -  {p.call(1)}", (120, 255, 140)),
                (games, (200, 210, 230))]

    def draw_under(self, view, cam):
        """Arquibancadas, telão e gandulas; marca no chão (X onde a bola vai quicar) e, na assistência
        alta, o ponto certo de bater."""
        t = self.frame
        self.crowd.draw(view, cam, t)
        self.fx.draw_spots(view, cam, t)
        flash = None
        if self.banner and self.banner_age < 70 and (t // 8) % 2 == 0 and self.eye is None:
            flash = (self.banner[0], self.banner[2])
        if self.court.big_board:
            arte.draw_big_board(view, cam, self.assets, TCourt.NET_X + 100, 2, self._board_lines(), flash, t)
        else:
            arte.draw_scoreboard(view, cam, self.assets, TCourt.NET_X + 130, 6, self._board_lines(), flash)
        self.crew.draw(view, cam, self.ball.x)
        mark = self.caos.mark_at()                      # os SUPERs escondem o X ou mostram no lado errado
        marks = [mark] if mark is not None and not self.dead else []
        decoy = self.caos.decoy
        if decoy is not None and decoy["mark"] is not None and marks:
            marks.append(decoy["mark"])                 # VÍRUS: dois X, um de cada bola
        for mx, my in marks:
            x, y = round(mx - cam.x), round(my - cam.y)
            color = theme.TEAM_COLORS[self.target] if self.target is not None else theme.BONE
            k = 10 + (t // 4) % 2
            shadow = pygame.Surface((40, 18), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (0, 0, 0, 80), shadow.get_rect())
            view.blit(shadow, (x - 20, y - 9))
            for c, w in (((20, 16, 24), 6), (color, 4)):
                pygame.draw.line(view, c, (x - k, y - k // 2), (x + k, y + k // 2), w)
                pygame.draw.line(view, c, (x - k, y + k // 2), (x + k, y - k // 2), w)
        if self.ideal is not None and not self.dead and not self.caos.is_blind(self.target) and marks:
            target = self.side_player(self.target)
            if not target.is_cpu and self.assist_of(target).magnet >= 1.0:
                x, y = round(self.ideal[0] - cam.x), round(self.ideal[1] - cam.y)
                r = 14 + (t // 3) % 4
                pygame.draw.ellipse(view, (250, 250, 230), (x - r, y - r // 2, r * 2, r), 1)

    def draw_over_walls(self, view, cam):
        """Marcas do quique (por cima das linhas: a bola risca o saibro), a rede de lado e a cadeira
        alta da IARA ao lado do poste de cima. Na quadra Soul, a linha acesa e a onda de neon do quique."""
        self.fx.draw_floor(view, cam, self.frame)
        self.caos.draw_floor(view, cam)                 # CHÃO CONGELADO
        arte.draw_marks(view, cam, self.marks, MARK_LIFE)
        arte.draw_net(view, cam, TCourt.NET_X, TCourt.MID_Y - TCourt.NET_POST, TCourt.MID_Y + TCourt.NET_POST,
                      TCourt.NET_H)
        arte.draw_umpire_chair(view, cam, TCourt.NET_X + 56, TCourt.MID_Y - TCourt.DOUBLES_HALF - 34,
                               self._iara_img(64, self.frame // 8), self.frame)
        self.crew.draw_ball(view, cam, self.ball)

    def draw(self, screen, ui):
        if self.cerimonia is not None:
            self.cerimonia.draw(screen, ui)         # o estádio da cerimônia (no começo, o jogo some por baixo)
            return
        e = self.entrada
        if e is not None and not e.shows_world():
            e.draw(screen, ui)                      # o vídeo do estádio com os tenistas por cima
            return
        self._draw_match(screen, ui)
        if e is not None:
            e.draw_over_world(screen, ui)           # o fim da subida: o vídeo some por cima do jogo

    def _draw_match(self, screen, ui):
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
            if f.t_charging:                    # carregando a chapada: anel que pulsa
                sx, sy = cam.to_screen(f.x, f.y + FEET)
                k = min(1.0, f.t_hold / 40)
                r = round(22 + 6 * k + 2 * math.sin(self.frame * 0.5))
                color = (255, round(200 - 90 * k), 80)
                pygame.draw.ellipse(screen, color, (round(sx) - r, round(sy) - r // 3, r * 2, r * 2 // 3), 2)
                tx, ty = cam.to_screen(f.x, f.y - 100)
                ui.text(screen, "SOLTE: CHAPADA", theme.XS, color, (round(tx), round(ty)))
        if self.state in ("saque", "lance") and self.placar.played < 2 and \
                any(not f.is_cpu for f in self.fighters):
            self._draw_legend(screen, ui)
        if self.eye is not None:
            e = self.eye
            arte.draw_eye(screen, ui, self.arena.floor, (e["x"], e["y"]), (e["axis"], e["edge"]), e["inside"],
                          e["inside"], cam.to_screen(e["x"], e["y"]), self._iara_img(30), e["t"] / EYE_FRAMES,
                          style=self.court.eye, path=e.get("path", ()), tick=e["t"])

    def _draw_hud_layer(self, screen, ui):
        # as faixas da câmera lenta ficam por baixo do placar (por cima, escondiam a linha do P1)
        if self.tslow > 0:
            done = self.tslow_len - self.tslow
            arte.draw_letterbox(screen, ui, min(1.0, done / 10, self.tslow / 10), "CÂMERA LENTA")
        super()._draw_hud_layer(screen, ui)
        self.caos.draw_cutin(screen, ui)            # o recorte do SUPER: por cima, sem apagar atrás de ninguém

    def _draw_legend(self, screen, ui):
        """Os golpes em losango nos primeiros pontos, com os botões do aparelho de cada jogador."""
        entries = [e for f in sorted(self.fighters, key=lambda o: o.side)
                   if not f.is_cpu and f.slot and (e := self.legend_entry(f.slot)) is not None]
        if entries:
            arte.draw_pad_legend(screen, ui, entries, (config.SCREEN_W - 12, 12))

    def legend_entry(self, slot):
        """(título, rótulos na ordem do losango, linha de baixo) do aparelho desta vaga."""
        tag = f"P{slot}"
        if slot in hub.connected_slots():
            return (f"{tag} · CELULAR", (("", None),) * 4, "NA BORDA: CORRE")
        pads = getattr(self.game, "gamepads", None)
        pad = pads.pad_of(slot) if pads is not None else None
        if pad is not None:
            fam = pad_profiles.family(pad.name)

            def label(action):
                found = pad_profiles.buttons_with(pad.name, "tenis", action)
                if not found:
                    return ("-", None)
                if fam == "playstation" and found[0] in ("a", "b", "x", "y"):
                    return ("", found[0])
                return (pad_profiles.label(pad.name, found[0]), None)
            run = pad_profiles.buttons_with(pad.name, "tenis", "sprint")
            sup = pad_profiles.buttons_with(pad.name, "tenis", "super")
            bottom = "CORRER: " + (pad_profiles.text_label(pad.name, run[0]) if run else "-")
            if self.caos.on and sup:
                bottom += " · SUPER: " + pad_profiles.text_label(pad.name, sup[0])
            return (f"{tag} · {pad_profiles.FAMILY_NAMES[fam]}", tuple(label(a) for a, _, _ in arte.DIAMOND), bottom)
        if slot > 2:
            return None
        rows = {"attack": "attack", "special": "special", "dodge": "soccer_dodge", "dribble": "dribble"}
        bottom = "CORRER: " + key_label(slot, "sprint")
        if self.caos.on:
            bottom += " · SUPER: " + key_label(slot, "switch")      # a tecla do TROCAR ARMA / SUPER
        return (f"{tag} · TECLADO", tuple((key_label(slot, rows[a]), None) for a, _, _ in arte.DIAMOND), bottom)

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
        umpire = 660 if self.ending else 340         # no fim, a caixa da IARA cresce com o que ela anuncia
        return [pygame.Rect(8, 8, 330, 74), pygame.Rect(config.SCREEN_W // 2 - 260, 180, 520, 140),
                pygame.Rect(config.SCREEN_W // 2 - umpire // 2, config.SCREEN_H - 70, umpire, 64)]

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
            name = FIRE_NAME if f.t_fire and (self.frame // 10) % 3 else theme.BONE      # raquete em fogo
            ui.text(screen, f"{who(f)} {f.stats.name.upper()}"[:18], theme.XS, name, (box.x + 22, y + 11),
                    anchor="midleft", shadow=False)
            self.caos.draw_meter(screen, ui, f, pygame.Rect(box.x + 22, y + 20, 172, 4))     # barra de SUPER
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
        if not self.banner or self.banner_age > 95 or self.eye is not None:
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
        """A IARA na cadeira de juíza: grita FORA, REDE e FALTA. No fim, a legenda do que ela anuncia."""
        said = self.voz.current_caption() if self.ending else None
        if (not self.call and not said) or self.eye is not None:
            return
        W, H = config.SCREEN_W, config.SCREEN_H
        if not self.call:                           # "FIM DE PARTIDA! VITÓRIA DE... NOME!" (a voz da IARA)
            text = said[1]
            wide = ui.assets.text(text, theme.S, theme.BONE).get_width()
            size = theme.S if wide <= 600 else theme.XS
            width = max(300, ui.assets.text(text, size, theme.BONE).get_width() + 96)
            box = pygame.Rect(W // 2 - width // 2, H - 64, width, 54)
            self._draw_iara_box(screen, ui, box, "IARA, NO ALTO-FALANTE")
            ui.text(screen, text, size, (255, 236, 120), (box.x + 64, box.y + 36), anchor="midleft")
            return
        text, left = self.call
        box = pygame.Rect(W // 2 - 150, H - 64, 300, 54)
        self._draw_iara_box(screen, ui, box, "IARA, JUÍZA")
        shake = 2 if left > 60 and left % 2 else 0
        ui.text(screen, text, theme.M, (255, 236, 120), (box.x + 64 + shake, box.y + 36), anchor="midleft")

    def _draw_iara_box(self, screen, ui, box, title):
        screen.fill((14, 16, 28), box)
        pygame.draw.rect(screen, (120, 200, 255), box, 2)
        sprites = self.assets.sprites.get("iara_nucleo")
        if sprites is not None:
            img = sprites.frame("frente", self.frame // 8)
            k = 50 / img.get_height()
            img = pygame.transform.scale(img, (round(img.get_width() * k), 50))
            screen.blit(img, img.get_rect(midbottom=(box.x + 32, box.bottom - 2)))
        ui.text(screen, title, theme.XS, (120, 200, 255), (box.x + 64, box.y + 14), anchor="midleft",
                shadow=False)


def who(f):
    return "CPU" if f.is_cpu else f"P{f.slot}"


# ── a CPU ─────────────────────────────────────────────────────────────
# erro do tempo (desvio, em quadros), quanto da quadra ela mira longe do meio, e a chance de cada
# golpe especial quando a jogada pede: balão contra quem está na rede, curtinha contra quem está no
# fundo, chapada em bola alta ou curta, subir à rede depois de um golpe forte, mergulho em bola longe
TENNIS_CPU = {
    "facil": {"timing": 9.0, "aim": 0.5, "react": 18, "lob": 0.3, "drop": 0.08, "flat": 0.18, "net": 0.06,
              "dive": 0.35},
    "normal": {"timing": 6.0, "aim": 0.75, "react": 10, "lob": 0.55, "drop": 0.15, "flat": 0.3, "net": 0.14,
               "dive": 0.6},
    "dificil": {"timing": 3.5, "aim": 0.95, "react": 5, "lob": 0.8, "drop": 0.25, "flat": 0.55, "net": 0.35,
                "dive": 0.85},
}
CHARGE_LEAD = HOLD_CHAPADA + 6          # a CPU começa a carregar a chapada tantos quadros antes


class TennisAI:
    """Tenista da CPU: corre para o ponto certo, aperta perto da hora, mira longe do adversário e
    escolhe o golpe pela jogada (balão, curtinha, chapada, smash, mergulho)."""

    def __init__(self, difficulty="normal", rng=None):
        self.difficulty = difficulty if difficulty in TENNIS_CPU else "normal"
        self.cfg = BALL_DIFFICULTIES.get(self.difficulty, BALL_DIFFICULTIES["normal"])
        self.rng = rng or random.Random()
        self.plan = None                # (quadro do aperto, mira, golpe) da bola que está vindo
        self.seen = None                # qual golpe já foi planejado (para não sortear de novo)
        self.toss_at = None
        self.hit_at = None
        self.holding = False            # segurando o GOLPE (carga da chapada)
        self.at_net = False             # subiu à rede depois do último golpe
        self.last_rally = None

    def set_difficulty(self, value):
        self.difficulty = value if value in TENNIS_CPU else "normal"
        self.cfg = BALL_DIFFICULTIES.get(self.difficulty, BALL_DIFFICULTIES["normal"])

    @property
    def tcfg(self):
        return TENNIS_CPU[self.difficulty]

    def update(self, me, match):
        if match.ending or match.state in ("ponto", "fim"):
            me.steer(0, 0)
            self.holding = False
            self.at_net = False
            return
        me.sprint_held = False
        match.caos.cpu(me, self)                    # SUPER com a barra cheia, quando a jogada pede
        if match.state in ("saque", "lance"):
            self.holding = False
            self.at_net = False
            self._serve(me, match)
            return
        spot = match.spot_for(me)
        if spot is not None:
            self._receive(me, match, spot)
            return
        self.holding = False
        match.hold(me, False)
        if match.hitter == me.side and self.last_rally != match.rally:
            self.last_rally = match.rally          # acabou de bater: decide se sobe à rede
            strong = match.ball.hot is not None or match.ball.keep < match.court.keep - 0.05
            chance = self.tcfg["net"] * (2.0 if strong else 0.3)
            self.at_net = self.rng.random() < chance
        # sem bola vindo: volta para o fundo (ou fica na rede, se subiu)
        toward = TCourt.toward(me.side)
        if self.at_net:
            hx = TCourt.NET_X - toward * 230
            hy = TCourt.MID_Y + (match.ball.y - TCourt.MID_Y) * 0.5
        else:
            hx = TCourt.baseline(me.side) - toward * 40
            hy = TCourt.MID_Y
        dx, dy = hx - me.x, hy - me.y
        d = math.hypot(dx, dy)
        me.sprint_held = self.at_net and d > 120
        me.steer(dx / d * min(1.0, d / 40), dy / d * min(1.0, d / 40)) if d > 10 else me.steer(0, 0)

    def _receive(self, me, match, spot):
        """A bola vem: corre para o ponto, escolhe o golpe e aperta (ou carrega a chapada)."""
        v = match.volley_point(me)
        sweet = v[2] if v is not None else match.ideal[2] if match.ideal else match.frame + 20
        key = (match.rally, sweet if v is None else "voleio")
        if self.seen != key:
            self.seen = key
            spread = self.tcfg["timing"] * (0.5 if v is not None else 1.0) * match.caos.cpu_timing(me)
            err = round(self.rng.gauss(0, spread))
            aim, kind = self._choose(me, match, v)
            self.plan = (err, aim, kind)
        err, aim, kind = self.plan
        at = sweet - SWING_LEAD + err               # no voleio o ponto do ar anda com ela
        if kind == "chapada":
            if match.frame >= at - CHARGE_LEAD and me.t_armed <= 0 and not me.t_charging and not self.holding:
                if match.press(me, aim):
                    self.holding = True
            if self.holding and match.frame >= at:
                self.holding = False
            match.hold(me, self.holding, aim)
        elif match.frame >= at and me.t_armed <= 0:
            match.press(me, aim, kind)
        dx, dy = spot[0] - me.x, spot[1] - me.y
        d = math.hypot(dx, dy)
        frames_left = sweet - match.frame
        # não chega a tempo: mergulha
        if (frames_left < 14 and d > match.assist_of(me).reach * 0.9 and d < DIVE_REACH + 110
                and not me.t_dive_cd and self.rng.random() < self.tcfg["dive"] / 8):
            match.dive(me, (dx / max(1.0, d), dy / max(1.0, d)))
            return
        me.sprint_held = d > 160
        if d > 6:
            k = min(1.0, d / 30)
            me.steer(dx / d * k, dy / d * k)
        else:
            me.steer(0, 0)
            me.face(match.ball)

    def _choose(self, me, match, volley):
        """Mira e golpe da CPU para a bola que vem."""
        r, c = self.rng, self.tcfg
        foe = match.side_player(1 - me.side)
        toward = TCourt.toward(me.side)
        away = -1 if foe.y > TCourt.MID_Y else 1
        sy = away * c["aim"] * r.uniform(0.5, 1.0) if r.random() < 0.8 else r.uniform(-0.5, 0.5)
        push = toward * (0.6 if r.random() < 0.7 else -0.6 if r.random() < 0.3 else 0.0)
        aim = (push, sy)
        if volley is not None:
            return aim, "golpe"                    # no ar: voleio (ou smash, se vier alta)
        x, z = (match.ideal[0], match.ideal[3]) if match.ideal else (me.x, 30)
        foe_net = match.at_net(foe)
        close = abs(x - TCourt.NET_X) < 450
        foe_deep = abs(foe.x - TCourt.NET_X) > 520
        if foe_net and r.random() < c["lob"]:
            return (0.0, sy * 0.6), "balao"
        if foe_deep and r.random() < (c["drop"] if close else c["drop"] * 0.35):
            return (0.0, sy * 0.5), "curta"             # curtinha: melhor de perto, mas surpreende do fundo
        if (z >= 50 or close) and r.random() < c["flat"]:
            return aim, "chapada"
        if r.random() < 0.04:
            return (0.0, sy), "balao"
        return aim, "golpe"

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
    rolando só a assistência muda (o placar e os SUPERs valem desde o 1º ponto)."""
    rows = [] if in_match else [
        ("tenis_placar", "PLACAR", [(k, v) for k, v in LENGTH_LABELS.items()], settings.get("tenis_placar")),
        ("tenis_limpo", "SUPERS", [(False, CLEAN_LABELS[False]), (True, CLEAN_LABELS[True])],
         settings.get("tenis_limpo"))]
    rows.append(("tenis_assistencia", "ASSISTÊNCIA", [(k, TENNIS_ASSIST[k].label) for k in ASSIST_ORDER],
                 settings.get("tenis_assistencia")))
    if not in_match:
        rows.append(("tenis_entrada", "ENTRADA", [(k, entrada.LABELS[k]) for k in entrada.MODES],
                     settings.get("tenis_entrada")))
        rows.append(("tenis_cerimonia", "CERIMÔNIA", [(k, cerimonia.LABELS[k]) for k in cerimonia.MODES],
                     settings.get("tenis_cerimonia")))
        rows.append(("tenis_narracao", "NARRAÇÃO", [(True, narracao.LABELS[True]), (False, narracao.LABELS[False])],
                     bool(settings.get("tenis_narracao"))))
    return rows


def apply_rule(match, key, value):
    """Troca uma regra do tênis (fica salva para as próximas partidas)."""
    settings.change(key, value)
    if key == "tenis_assistencia" and match is not None and hasattr(match, "assist_key"):
        match.assist_key = value
        match.assist = TENNIS_ASSIST.get(value, TENNIS_ASSIST["alta"])
