"""As três quadras do tênis: saibro, grama e a quadra Soul.

Cada quadra muda o quique da bola (quanto ela guarda da altura e da velocidade), o mergulho, o que fica
no chão depois do quique, a torcida e o olho da IARA:

  SAIBRO  bola lenta e alta; o quique deixa marca e levanta poeira; o olho mostra a marca na linha.
  GRAMA   bola rápida e baixa; o mergulho escorrega mais longe; a grama vai ficando gasta perto da linha
          de fundo, onde se joga; a torcida vem de roupa clara e chapéu de sol; sem marca no chão, o olho
          mostra o rastro da bola e o ponto exato do quique.
  SOUL    a arena roxa da quadra Soul do basquete, à noite: holofotes, telão grande, a linha acende onde
          a bola quica, a torcida balança bastões luminosos, a bola forte pega fogo e, no olho da IARA,
          a linha neon pisca DENTRO (verde) ou FORA (vermelho).

O chão de cada uma é pintado por código (paint) uma vez por partida; o que muda durante o jogo (grama
gasta, linha acesa, holofotes) fica em Efeitos."""
import math
import random
from dataclasses import dataclass

import pygame

RANDOM = "aleatoria"


@dataclass(frozen=True)
class Quadra:
    key: str
    name: str               # como aparece na escolha e no telão
    title: str              # nome do mapa
    keep: float             # quanto do vz sobra no quique
    roll: float             # e do vx/vy
    drop: tuple             # efeito da curtinha: (keep, roll) da curtinha perfeita
    dive: float             # quanto o mergulho vai mais longe
    slide: float            # px que o corpo escorrega no chão depois do mergulho (no 1º quadro)
    marks: bool             # o quique deixa marca no chão
    dust: tuple             # cores das partículas do quique
    crowd: str              # visual da torcida e da arquibancada (tenis_estadio.LOOKS)
    eye: str                # olho da IARA: "marca" | "rastro" | "neon"
    fire: bool              # a bola forte pega fogo (rastro de chamas)
    big_board: bool         # telão grande
    floor: tuple            # as duas cores do MapConfig

    @property
    def spin(self):
        return self.keep, self.roll


SAIBRO = Quadra("quadra_saibro", "SAIBRO", "Quadra de Saibro", keep=0.58, roll=0.72, drop=(0.34, 0.45),
                dive=1.0, slide=0.0, marks=True,
                dust=((226, 156, 112), (206, 130, 90), (240, 190, 150)), crowd="saibro", eye="marca",
                fire=False, big_board=False, floor=((196, 104, 64), (176, 92, 56)))
GRAMA = Quadra("quadra_grama", "GRAMA", "Quadra de Grama", keep=0.47, roll=0.86, drop=(0.28, 0.5),
               dive=1.18, slide=7.0, marks=False,
               dust=((96, 170, 80), (70, 140, 60), (150, 200, 110)), crowd="grama", eye="rastro",
               fire=False, big_board=False, floor=((74, 150, 66), (62, 134, 58)))
SOUL = Quadra("quadra_tenis_soul", "SOUL", "Quadra Soul", keep=0.53, roll=0.79, drop=(0.31, 0.47),
              dive=1.0, slide=0.0, marks=False,
              dust=((190, 140, 255), (120, 230, 255), (255, 120, 230)), crowd="soul", eye="neon",
              fire=True, big_board=True, floor=((30, 24, 44), (74, 32, 118)))
QUADRAS = {q.key: q for q in (SAIBRO, GRAMA, SOUL)}
ORDER = tuple(QUADRAS)
CHOICES = ORDER + (RANDOM,)


def of(key):
    """A quadra do mapa `key` (qualquer outro mapa: saibro)."""
    return QUADRAS.get(key, SAIBRO)


def choose(choice, rng=random):
    """A quadra de verdade da escolha (ALEATÓRIA sorteia uma das três)."""
    return choice if choice in QUADRAS else rng.choice(ORDER)


def label(choice):
    return "ALEATÓRIA" if choice not in QUADRAS else QUADRAS[choice].name


# ── as linhas (as mesmas nas três quadras) ──────────────────
LINE_W = 5
LINE = (246, 244, 236)


def line_rects():
    """Retângulos (x, y, w, h) das linhas da quadra, no mundo."""
    from .tenis import TCourt as T
    w = LINE_W
    top, bottom = T.MID_Y - T.DOUBLES_HALF, T.MID_Y + T.DOUBLES_HALF
    stop, sbottom = T.MID_Y - T.HALF, T.MID_Y + T.HALF
    out = []
    for x in (T.LEFT, T.RIGHT):                     # linhas de fundo
        out.append((x - w // 2, top, w, bottom - top))
    for y in (top, bottom, stop, sbottom):          # laterais de duplas e de simples
        out.append((T.LEFT, y - w // 2, T.RIGHT - T.LEFT, w))
    for x in (T.NET_X - T.SERVICE, T.NET_X + T.SERVICE):     # linhas do saque
        out.append((x - w // 2, stop, w, sbottom - stop))
    out.append((T.NET_X - T.SERVICE, T.MID_Y - w // 2, 2 * T.SERVICE, w))    # linha central do saque
    for x in (T.LEFT, T.RIGHT):                     # marquinha do meio na linha de fundo
        inward = 1 if x == T.LEFT else -1
        out.append((min(x, x + inward * 16), T.MID_Y - w // 2, 16, w))
    return out


def _outer():
    from .tenis import TCourt as T
    return pygame.Rect(T.LEFT - 190, T.MID_Y - T.DOUBLES_HALF - 110, (T.RIGHT - T.LEFT) + 380,
                       2 * T.DOUBLES_HALF + 220)


def _jit(color, rng, lo, hi):
    j = rng.randint(lo, hi)
    return tuple(max(0, min(255, c + j)) for c in color)


# ── pintura do chão ──────────────────────────────────────
def paint(surf, key, colors=None):
    """Pinta a quadra `key` inteira em `surf` (1800 x 1000)."""
    q = of(key)
    colors = colors or q.floor
    {"quadra_grama": _grass, "quadra_tenis_soul": _soul}.get(q.key, _clay)(surf, colors)


def _clay(surf, colors):
    """Saibro: terra batida com marcas de vassoura, linhas brancas e o piso verde em volta."""
    from .tenis import TCourt as T
    clay, dark = colors
    rng = random.Random(11)
    surf.fill((52, 96, 70))                         # o lado de fora: piso verde
    for y in range(0, surf.get_height(), 24):
        surf.fill((48, 90, 66), (0, y, surf.get_width(), 12))
    outer = _outer()
    surf.fill(clay, outer)
    for x in range(outer.x, outer.right, 6):        # marcas da vassoura no saibro
        tone = tuple(max(0, min(255, c + rng.randint(-8, 6))) for c in clay)
        surf.fill(tone, (x, outer.y, 3, outer.h))
    for _ in range(900):
        x, y = rng.randrange(outer.x, outer.right), rng.randrange(outer.y, outer.bottom)
        surf.fill(dark, (x, y, rng.randint(2, 5), 2))
    for r in line_rects():
        surf.fill(LINE, r)
    for x in (T.LEFT - 50, T.RIGHT + 50):           # saibro mais gasto onde se joga (marcas de pé)
        for _ in range(160):
            px = x + rng.gauss(0, 40)
            py = T.MID_Y + rng.gauss(0, 110)
            surf.fill(tuple(max(0, c - 18) for c in clay), (round(px), round(py), 4, 2))


GRASS_STRIPE = 64                   # largura de cada faixa do cortador


def _grass(surf, colors):
    """Grama: faixas claras e escuras do cortador (paralelas à rede), folhinhas e linhas brancas."""
    light, dark = colors
    rng = random.Random(12)
    w, h = surf.get_size()
    surf.fill((40, 98, 52))                         # o lado de fora: grama mais escura e alta
    for x in range(0, w, 32):
        surf.fill((36, 90, 48), (x, 0, 16, h))
    outer = _outer()
    for i, x in enumerate(range(outer.x, outer.right, GRASS_STRIPE)):
        base = light if i % 2 == 0 else dark
        surf.fill(base, (x, outer.y, min(GRASS_STRIPE, outer.right - x), outer.h))
    for _ in range(5200):                           # folhinhas: tracinhos um pouco mais claros ou escuros
        x, y = rng.randrange(outer.x, outer.right), rng.randrange(outer.y, outer.bottom)
        stripe = (x - outer.x) // GRASS_STRIPE
        base = light if stripe % 2 == 0 else dark
        surf.fill(_jit(base, rng, -14, 12), (x, y, 1, rng.choice((2, 2, 3))))
    for _ in range(1400):
        x, y = rng.randrange(0, w), rng.randrange(0, h)
        if not outer.collidepoint(x, y):
            surf.fill(_jit((40, 98, 52), rng, -10, 10), (x, y, 1, 3))
    pygame.draw.rect(surf, (32, 78, 42), outer, 2)
    for r in line_rects():
        surf.fill(LINE, r)


# grama gasta: o desenho de terra batida que aparece onde os pés passam
WEAR = ((150, 140, 84), (132, 124, 74), (118, 132, 70), (164, 152, 96))
WEAR_MAX = 2200                     # pisadas por partida (depois disso o desenho não muda mais)


SOUL_TILE = 40
SOUL_TILES = ((23, 19, 35), (26, 21, 38), (33, 26, 48), (29, 23, 44), (20, 16, 30), (28, 22, 41))
SOUL_MORTAR = (12, 8, 19)
SOUL_OUT = (13, 10, 21)
NEON = (176, 128, 255)
NEON_CORE = (154, 112, 224)
NEON_GLOW = (60, 30, 95)
NEON_MID = (110, 70, 170)
POOLS = ((560, 360), (560, 640), (1240, 360), (1240, 640))     # onde os holofotes batem no chão


def _soul(surf, colors):
    """Quadra Soul: o piso de lajotas roxas da arena do basquete, as poças de luz dos holofotes e as
    linhas em neon (com o brilho em volta), rachaduras acesas e o hexágono da Soul atrás do fundo."""
    from .tenis import TCourt as T
    rng = random.Random(13)
    w, h = surf.get_size()
    surf.fill(SOUL_OUT)
    for y in range(0, h, 8):                        # o lado de fora: grade fininha
        surf.fill((15, 12, 24), (0, y, w, 1))
    outer = _outer()
    for row, y in enumerate(range(outer.y, outer.bottom, SOUL_TILE)):
        off = (SOUL_TILE // 2) * (row % 2)
        for x in range(outer.x - off, outer.right, SOUL_TILE):
            r = pygame.Rect(x, y, SOUL_TILE, SOUL_TILE).clip(outer)
            if r.w <= 0 or r.h <= 0:
                continue
            surf.fill(rng.choice(SOUL_TILES), r)
            surf.fill(SOUL_MORTAR, (r.x, r.y, r.w, 2))
            surf.fill(SOUL_MORTAR, (r.x, r.y, 2, r.h))
            if rng.random() < 0.3:                  # lajota com um risco mais claro em cima
                surf.fill(_jit(SOUL_TILES[2], rng, 0, 8), (r.x + 2, r.y + 2, r.w - 4, 1))
    # poças de luz dos holofotes (luz somada, mais forte no meio)
    for px, py in POOLS:
        pool = _light_pool(300, 190, (26, 20, 38))
        surf.blit(pool, pool.get_rect(center=(px, py)), special_flags=pygame.BLEND_ADD)
    # rachaduras acesas
    for _ in range(14):
        x, y = rng.randrange(outer.x + 30, outer.right - 30), rng.randrange(outer.y + 30, outer.bottom - 30)
        pts = [(x, y)]
        for _ in range(rng.randint(3, 6)):
            x += rng.randint(-9, 9)
            y += rng.randint(-7, 7)
            pts.append((x, y))
        pygame.draw.lines(surf, (120, 80, 200), False, pts, 2)
        pygame.draw.lines(surf, (170, 130, 250), False, pts, 1)
    # o hexágono da Soul atrás de cada linha de fundo
    for cx in (T.LEFT - 110, T.RIGHT + 110):
        _hex(surf, (cx, T.MID_Y), 46)
    # borda da quadra e linhas em neon: brilho largo, meio e o miolo claro
    pygame.draw.rect(surf, NEON_MID, outer, 2)
    rects = line_rects()
    for grow, color in ((8, NEON_GLOW), (4, NEON_MID)):
        for x, y, rw, rh in rects:
            glow = pygame.Surface((rw + grow, rh + grow))
            glow.fill(color)
            surf.blit(glow, (x - grow // 2, y - grow // 2), special_flags=pygame.BLEND_MAX)
    for r in rects:
        surf.fill(NEON_CORE, r)
    for x, y, rw, rh in rects:                      # filete claro no meio da linha
        if rw > rh:
            surf.fill(NEON, (x, y + rh // 2, rw, 1))
        else:
            surf.fill(NEON, (x + rw // 2, y, 1, rh))


def _light_pool(w, h, color):
    """Elipse de luz (para somar com BLEND_ADD): mais forte no meio, some na borda."""
    img = pygame.Surface((w, h))
    img.fill((0, 0, 0))
    steps = 12
    for i in range(steps, 0, -1):
        k = i / steps
        c = tuple(round(v * (1 - k) ** 0.8 * 1.0) for v in color)
        r = pygame.Rect(0, 0, round(w * k), round(h * k))
        r.center = (w // 2, h // 2)
        pygame.draw.ellipse(img, c, r)
    return img


def _hex(surf, center, r):
    cx, cy = center
    pts = [(cx + r * math.cos(math.radians(60 * i + 30)), cy + r * math.sin(math.radians(60 * i + 30)))
           for i in range(6)]
    inner = [(cx + (r - 14) * math.cos(math.radians(60 * i + 30)),
              cy + (r - 14) * math.sin(math.radians(60 * i + 30))) for i in range(6)]
    pygame.draw.polygon(surf, (40, 24, 66), pts)
    pygame.draw.polygon(surf, NEON_MID, pts, 3)
    pygame.draw.polygon(surf, NEON_CORE, inner, 2)
    pygame.draw.circle(surf, (255, 140, 60), (round(cx), round(cy)), 5)


# ── o que muda durante a partida ─────────────────────────
GLOW_NEAR = 70              # a linha acende se a bola quica a até isso dela
GLOW_LEN = 240              # comprimento do trecho aceso
GLOW_FRAMES = 36
GLOW_LEVELS = 8
RIPPLE_FRAMES = 20
FIRE = ((255, 236, 120), (255, 170, 60), (240, 90, 40), (180, 40, 30))
SPOT_W, SPOT_H = 230, 120


class Efeitos:
    """Grama gasta (pisadas no chão da partida), linhas que acendem e ondas de neon no quique e os
    holofotes da quadra Soul."""

    def __init__(self, quadra, floor):
        self.q = quadra
        self.floor = floor              # o chão da arena desta partida (a grama gasta fica nele)
        self.wear = 0
        self.glows = []                 # [x, y, w, h (o trecho aceso), quadros]
        self.ripples = []               # [x, y, quadros]
        self._rects = line_rects() if quadra.eye == "neon" else []
        self._strips = {}
        self._spot = None
        self._wear_imgs = []
        if quadra.key == GRAMA.key:
            rng = random.Random(5)
            for _ in range(6):
                img = pygame.Surface((14, 8), pygame.SRCALPHA)
                for _ in range(10):
                    img.fill((*rng.choice(WEAR), rng.randint(40, 90)),
                             (rng.randrange(0, 12), rng.randrange(0, 7), rng.randint(1, 3), 1))
                self._wear_imgs.append(img)

    # grama
    def step_on(self, x, y, rng=random):
        """Uma pisada em (x, y) gasta um pouco a grama (só perto das linhas de fundo, onde se joga)."""
        if not self._wear_imgs or self.wear >= WEAR_MAX:
            return
        from .tenis import TCourt as T
        if not (abs(x - T.LEFT) < 150 or abs(x - T.RIGHT) < 150) or abs(y - T.MID_Y) > T.DOUBLES_HALF + 40:
            return
        img = rng.choice(self._wear_imgs)
        self.floor.blit(img, (round(x - 7 + rng.uniform(-6, 6)), round(y - 4 + rng.uniform(-3, 3))))
        self.wear += 1

    # quadra Soul
    def bounce(self, x, y):
        """A bola quicou: a linha mais perto acende e sai uma onda de neon (quadra Soul)."""
        if self.q.eye != "neon":
            return
        self.ripples.append([x, y, 0])
        self.ripples = self.ripples[-4:]
        best, gap = None, GLOW_NEAR
        for r in self._rects:
            rx, ry, rw, rh = r
            dx = max(rx - x, 0, x - (rx + rw))
            dy = max(ry - y, 0, y - (ry + rh))
            d = math.hypot(dx, dy)
            if d < gap:
                best, gap = r, d
        if best is None:
            return
        rx, ry, rw, rh = best
        if rw >= rh:                                # linha deitada: acende um trecho em volta do x
            a = max(rx, round(x - GLOW_LEN / 2))
            b = min(rx + rw, round(x + GLOW_LEN / 2))
            part = (a, ry, b - a, rh)
        else:
            a = max(ry, round(y - GLOW_LEN / 2))
            b = min(ry + rh, round(y + GLOW_LEN / 2))
            part = (rx, a, rw, b - a)
        self.glows = [g for g in self.glows if g[:4] != list(part)][-5:]
        self.glows.append([*part, 0])

    def embers(self, ball):
        """Brasas que soltam da bola forte (quadra Soul): [(x, y, vx, vy, cor)]."""
        if not self.q.fire or ball.hot is None or ball.hidden or ball.held_by is not None:
            return []
        if math.hypot(ball.vx, ball.vy) < 4:
            return []
        return [(ball.x + random.uniform(-3, 3), ball.y - ball.z + random.uniform(-3, 3),
                 -ball.vx * 0.12 + random.uniform(-0.6, 0.6), random.uniform(-1.2, -0.2), random.choice(FIRE))
                for _ in range(2)]

    def update(self):
        for g in self.glows:
            g[4] += 1
        if self.glows and self.glows[0][4] >= GLOW_FRAMES:
            self.glows = [g for g in self.glows if g[4] < GLOW_FRAMES]
        for r in self.ripples:
            r[2] += 1
        if self.ripples and self.ripples[0][2] >= RIPPLE_FRAMES:
            self.ripples = [r for r in self.ripples if r[2] < RIPPLE_FRAMES]

    # desenho
    def draw_floor(self, view, cam, frame):
        """Por cima do chão: o trecho aceso das linhas e as ondas de neon do quique."""
        for x, y, w, h, t in self.glows:
            level = GLOW_LEVELS - 1 - min(GLOW_LEVELS - 1, t * GLOW_LEVELS // GLOW_FRAMES)
            strip = self._strip(w >= h, level)
            if w >= h:
                full = strip.get_width()
                ax = (full - w) // 2
                view.blit(strip, (x - cam.x, y + h / 2 - strip.get_height() / 2 - cam.y),
                          (ax, 0, w, strip.get_height()), special_flags=pygame.BLEND_ADD)
            else:
                full = strip.get_height()
                ay = (full - h) // 2
                view.blit(strip, (x + w / 2 - strip.get_width() / 2 - cam.x, y - cam.y),
                          (0, ay, strip.get_width(), h), special_flags=pygame.BLEND_ADD)
        for x, y, t in self.ripples:
            k = t / RIPPLE_FRAMES
            rw = round(10 + 60 * k)
            rect = pygame.Rect(0, 0, rw, max(4, rw // 2))
            rect.center = (round(x - cam.x), round(y - cam.y))
            c = tuple(round(v * (1 - k)) for v in (190, 150, 255))
            pygame.draw.ellipse(view, c, rect, 2 if k < 0.6 else 1)

    def _strip(self, flat, level):
        key = (flat, level)
        img = self._strips.get(key)
        if img is None:
            k = (level + 1) / GLOW_LEVELS
            length, thick = GLOW_LEN, 26
            img = pygame.Surface((length, thick))
            img.fill((0, 0, 0))
            for i in range(length):                 # mais forte no meio do trecho
                along = 1 - abs(i - length / 2) / (length / 2)
                for j in range(thick):
                    across = max(0.0, 1 - abs(j - thick / 2) / (thick / 2))
                    a = k * along ** 0.7 * across ** 1.6
                    img.set_at((i, j), (round(150 * a), round(200 * a), round(255 * a)))
            if not flat:
                img = pygame.transform.rotate(img, 90)
            self._strips[key] = img
        return img

    def draw_spots(self, view, cam, frame):
        """Holofotes passeando pela arquibancada (quadra Soul, à noite)."""
        if not self.q.big_board:
            return
        if self._spot is None:
            self._spot = _light_pool(SPOT_W, SPOT_H, (70, 58, 96))
        for i, (base, amp, speed, y) in enumerate(((450, 380, 0.011, 40), (1350, 380, 0.009, 40),
                                                   (900, 700, 0.007, 960))):
            x = base + amp * math.sin(frame * speed + i * 2.1)
            sx, sy = round(x - cam.x - SPOT_W / 2), round(y - cam.y - SPOT_H / 2)
            if sx > view.get_width() or sx + SPOT_W < 0 or sy > view.get_height() or sy + SPOT_H < 0:
                continue
            view.blit(self._spot, (sx, sy), special_flags=pygame.BLEND_ADD)
