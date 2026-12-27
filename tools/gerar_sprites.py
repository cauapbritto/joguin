"""Gera as folhas de sprite pixel art de todos os personagens e criaturas.

Uso:  python tools/gerar_sprites.py [nome ...]

Cada personagem vira assets/characters/<nome>.png: uma folha com uma linha por
direção (frente, costas, direita, esquerda) e as colunas na ordem de SHEET_POSES
(andar 8, parado 2, ataque 3, dano 1, esquiva 1). Junto vai <nome>.json com o
tamanho do quadro, onde fica a mão que segura a arma em cada quadro e as cores
dos olhos (que acendem de vermelho nas almas corrompidas).
Os heróis também ganham o uniforme dos dois times do futebol, em
assets/characters/uniformes/<nome>_azul.png e <nome>_vermelho.png (só a roupa muda
de cor; o resto do desenho e o .json são os mesmos da folha normal).
O jogo amplia 2x sem suavizar, então cada pixel daqui vira um bloco.
"""
import json
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame  # noqa: E402

from soulstrike.assets import SHEET_DIRECTIONS, SHEET_POSES, SPORT_POSES  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pixel_hd import fine_outline, scale2x, volume  # noqa: E402

OUT = ROOT / "assets" / "characters"
W, H = 24, 34
EYE = (28, 22, 34)            # pupila (cor exata: é por ela que a sombra acha os olhos)
WHITE = (240, 238, 230)       # brilho do olho

# ── ciclos de animação ─────────────────────────
# caminhada em 8 quadros: contato, desce, passa, sobe (e o mesmo com a outra perna)
WALK_BOB = (0, 1, 0, -1, 0, 1, 0, -1)          # corpo sobe e desce
WALK_STRIDE = (2, 1, 0, -1, -2, -1, 0, 1)      # quanto a perna da esquerda/de trás está à frente
WALK_LIFT = (0, 1, 2, 1, 0, 0, 0, 0)           # pé da perna que está passando sai do chão
WALK_WAVE = (0, 1, 1, 1, 0, -1, -1, -1)        # capa, cabelo e rabo balançam atrás
WALK_FLOAT = (-1, -2, -2, -2, -1, 0, 0, 0)     # quem flutua sobe e desce devagar
ATTACK = ((-1, -1, 0), (1, 3, 0), (1, 2, 1))   # (inclina, alcance da mão, desce): prepara, golpe, fim

# uniformes do futebol: a cor base de cada tom (sombras, brilhos e contorno saem dela, como no resto)
KITS = {
    "azul": {"main": (48, 100, 220), "dark": (28, 58, 150), "light": (112, 158, 244)},
    "vermelho": {"main": (212, 54, 50), "dark": (140, 28, 34), "light": (246, 116, 100)},
}
KIT_DETAIL = (240, 238, 230)   # estampa/raio que sumiria no uniforme vira branco


OUTLINE, OUTLINE_LIT = 0.18, 0.36   # força do contorno (fração da cor vizinha): mais leve no topo, onde bate a luz
MARGIN = 4      # sobra em volta da área do desenho: o que passa da borda (chapéu, escudo, braço) não é cortado


class _Area:
    """A superfície do desenho vista nas coordenadas da arte: (0, 0) é o canto da área de w x h,
    mas os pixels que passam dela caem na sobra (MARGIN) em vez de sumir. Faz o papel de
    pygame.Surface para os desenhos que mexem direto em ``c.surf``."""

    def __init__(self, big, w, h):
        self.big, self.w, self.h = big, w, h

    @staticmethod
    def _rect(r):
        r = pygame.Rect(r)
        return r.move(MARGIN, MARGIN)

    def fill(self, color, rect=None):
        if rect is None:
            rect = (-MARGIN, -MARGIN, self.big.get_width(), self.big.get_height())
        return self.big.fill(color, self._rect(rect))

    def get_at(self, pos):
        return self.big.get_at((pos[0] + MARGIN, pos[1] + MARGIN))

    def set_at(self, pos, color):
        return self.big.set_at((pos[0] + MARGIN, pos[1] + MARGIN), color)

    def blit(self, src, dest):
        if isinstance(src, _Area):                 # outro desenho (com a mesma sobra)
            return self.big.blit(src.big, dest)
        return self.big.blit(src, (dest[0] + MARGIN, dest[1] + MARGIN))

    def set_alpha(self, value):
        return self.big.set_alpha(value)

    def get_size(self):
        return self.w, self.h

    def get_width(self):
        return self.w

    def get_height(self):
        return self.h


def _shift(points):
    return [(x + MARGIN, y + MARGIN) for x, y in points]


class _Draw:
    """pygame.draw que entende a área do desenho (_Area): soma a sobra nas coordenadas."""

    @staticmethod
    def _target(surf):
        return (surf.big, True) if isinstance(surf, _Area) else (surf, False)

    def polygon(self, surf, color, points, width=0):
        s, a = self._target(surf)
        return pygame.draw.polygon(s, color, _shift(points) if a else points, width)

    def line(self, surf, color, start, end, width=1):
        s, a = self._target(surf)
        if a:
            start, end = _shift((start, end))
        return pygame.draw.line(s, color, start, end, width)

    def lines(self, surf, color, closed, points, width=1):
        s, a = self._target(surf)
        return pygame.draw.lines(s, color, closed, _shift(points) if a else points, width)

    def circle(self, surf, color, center, radius, width=0):
        s, a = self._target(surf)
        if a:
            center = (center[0] + MARGIN, center[1] + MARGIN)
        return pygame.draw.circle(s, color, center, radius, width)

    def ellipse(self, surf, color, rect, width=0):
        s, a = self._target(surf)
        return pygame.draw.ellipse(s, color, pygame.Rect(rect).move(MARGIN, MARGIN) if a else rect, width)

    def rect(self, surf, color, rect, width=0):
        s, a = self._target(surf)
        return pygame.draw.rect(s, color, pygame.Rect(rect).move(MARGIN, MARGIN) if a else rect, width)


draw = _Draw()


class Canvas:
    def __init__(self, w=W, h=H):
        self.w, self.h = w, h
        self.big = pygame.Surface((w + 2 * MARGIN, h + 2 * MARGIN), pygame.SRCALPHA)
        self.surf = _Area(self.big, w, h)
        self.hand = None                          # centro da mão da arma (pixels da arte)
        self.hd_details = []                      # desenhos que só entram no dobro de detalhe (recebem a imagem)

    def rect(self, x, y, w, h, color):
        if w > 0 and h > 0:
            self.surf.fill(color, (x, y, w, h))

    def px(self, x, y, color):
        if -MARGIN <= x < self.w + MARGIN and -MARGIN <= y < self.h + MARGIN:
            self.surf.set_at((x, y), color)

    def erase(self, x, y, w=1, h=1):
        self.surf.fill((0, 0, 0, 0), (x, y, w, h))

    def line(self, x0, y0, x1, y1, color, size=2):
        """Linha de pixels com pincel quadrado (braços dobrados, caudas)."""
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(steps + 1):
            x = x0 + round((x1 - x0) * i / steps)
            y = y0 + round((y1 - y0) * i / steps)
            self.rect(x, y, size, size, color)

    def finish(self):
        """Contorno de 1 px em volta do desenho, na cor escura do que está do lado
        (contorno "seletivo": a camisa rosa ganha borda vinho, o aço ganha borda chumbo).
        Devolve a superfície inteira, com a sobra (MARGIN) em volta."""
        src = self.big
        out = src.copy()
        get = src.get_at
        bw, bh = src.get_size()
        for y in range(bh):
            for x in range(bw):
                if get((x, y))[3]:
                    continue
                best = None
                lit = True              # contorno que só encosta no desenho por baixo: é o topo, onde bate a luz
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if 0 <= nx < bw and 0 <= ny < bh:
                        col = get((nx, ny))
                        if col[3]:
                            if ny != y + 1:
                                lit = False
                            if best is None or sum(col[:3]) < sum(best[:3]):
                                best = col
                if best is not None:
                    k = OUTLINE_LIT if lit else OUTLINE
                    out.set_at((x, y), (int(best[0] * k) + 10, int(best[1] * k) + 7,
                                        int(best[2] * k) + 14, 255))
        return out


# luz quente de cima e da esquerda, sombra fria: o tom escuro puxa para o azul/roxo e o claro para
# o amarelo, em vez de só escurecer ou clarear (é o que dá volume na pixel art)
WARM = (0.10, 0.04, -0.14)     # por unidade de claridade somada: + vermelho, + verde, - azul
COOL = (0.22, 0.10, -0.12)     # por unidade de escuridão: tira mais vermelho que azul


CONTRAST = 1.45


def shade(color, amount):
    """Mais claro (amount > 0) ou mais escuro (< 0), puxando o matiz: brilho quente, sombra fria."""
    k = abs(amount) * CONTRAST
    tilt = WARM if amount > 0 else COOL
    sign_ = 1 if amount > 0 else -1
    return tuple(max(0, min(255, round(c + sign_ * k + sign_ * k * t))) for c, t in zip(color[:3], tilt))


def sign(v):
    return (v > 0) - (v < 0)


def uni(p, color, tone="main"):
    """Cor da roupa: a do uniforme do time quando a pose tem um (futebol), senão a do personagem."""
    return p.kit[tone] if p.kit else color


# ── poses do tênis (só de lado: a quadra é vista de cima e o jogador bate de frente para a rede) ──
# Parâmetros do corpo de cada quadro. near_up novos: 3 = mão baixa atrás do corpo (preparação),
# 4 = mão alta do outro lado (terminação); far_up novo: 3 = mão de trás junto da da frente (esquerda de
# duas mãos). De frente e de costas o braço levantado vira raise (o jogo vira o boneco de lado no golpe).
TENNIS_POSES = {
    "saque": ({"bob": 1, "lean": -1, "near_up": -1, "far_up": 1, "stride": 1},      # troféu: joga a bola
              {"lift_a": 2, "lift_b": 2, "lean": 1, "near_up": 1},                  # bate lá no alto
              {"lean": 2, "stride": -2, "reach": 3, "far_swing": -2, "bob": 1}),    # termina
    "golpe_dir": ({"lean": -1, "stride": 2, "near_up": 3, "far_swing": 2},          # raquete atrás
                  {"lean": 1, "reach": 3, "far_swing": -1},                         # contato
                  {"lean": 2, "stride": -2, "near_up": 4, "far_swing": -2}),        # termina alto
    "golpe_esq": ({"lean": -2, "stride": 2, "near_up": 3, "far_up": 3},
                  {"reach": 2, "far_up": 3},
                  {"lean": 1, "stride": -2, "near_up": 2, "far_up": 2}),
    "voleio": ({"bob": 1, "stride": 3, "near_up": 2, "reach": 1},
               {"bob": 1, "stride": 3, "lean": 2, "reach": 3}),
    "smash": ({"lift_a": 3, "lift_b": 3, "near_up": -1, "far_up": 1, "lean": -1},
              {"lift_a": 3, "lift_b": 3, "near_up": 1, "lean": 1},
              {"bob": 1, "lean": 2, "reach": 3, "stride": -2}),
    "balao": ({"bob": 1, "stride": 2, "near_up": 3, "lean": -1},
              {"lift_a": 1, "lift_b": 1, "near_up": 2, "reach": 2, "lean": -1}),
    "vibra": ({"bob": 1, "near_up": 2, "far_swing": -2, "lean": 1},                 # punho cerrado
              {"lift_a": 1, "lift_b": 1, "near_up": 1, "far_swing": -2}),
    "lamenta": ({"bob": 1, "near_up": -1, "far_up": -1, "lean": -1},),               # mãos na cabeça
    # cerimônia do campeão: near_up 5 = mão à frente do peito (aperto de mão, taça, palmas)
    "joelhos": ({"bob": 4, "near_up": 1, "far_up": 1},                              # de joelhos, braços para cima
                {"bob": 3, "near_up": 1, "far_up": 1, "lean": -1}),
    "aperto": ({"near_up": 5, "lean": 1},),                                          # aperto de mão na rede
    "abraca": ({"near_up": 5, "far_up": 3, "hug": True},),                           # taça junto do peito
    "aplaude": ({"near_up": 5, "far_up": 3, "clap": 1},                              # palmas: mãos abertas
                {"near_up": 5, "far_up": 3, "clap": 2, "bob": 1}),                    # e batendo
}


class Pose:
    """Posição das partes do corpo numa direção, num tipo de pose e num quadro."""

    def __init__(self, direction, kind, frame, wide=False, kit=None):
        self.dir, self.kind, self.frame = direction, kind, frame
        self.kit = kit                                 # cores do uniforme do time (futebol) ou None
        self.side = direction == "direita"
        self.wide = wide
        bob = lean = reach = stride = 0
        lift_a = lift_b = 0
        wave = floaty = 0
        hurt = dash = False
        kick_dx = 0                # de frente/costas: a perna da direita da imagem vai de lado até o pé (chute)
        sole = hug = False         # sole: canela dobrada para trás (a sola aparece); hug: braços abraçando a bola
        clap = 0                   # palmas: 1 = mãos abertas na frente do peito, 2 = mãos batendo
        raise_a = raise_b = 0      # de frente/costas: braço levantado (1 = para cima)
        near_up = far_up = 0       # de lado: 1 = mão acima da cabeça, 2 = para cima e à frente, -1 = atrás da cabeça
        temple = kind in ("psi", "psi_andar")   # mão na têmpora (Capacete Psi da Marião)
        if kind in ("andar", "psi_andar"):
            bob, stride = WALK_BOB[frame], WALK_STRIDE[frame]
            lift_b, lift_a = WALK_LIFT[frame], WALK_LIFT[(frame + 4) % 8]
            wave, floaty = WALK_WAVE[frame], WALK_FLOAT[frame]
        elif kind == "parado":
            bob, floaty = frame, (-1, 0)[frame]
        elif kind == "psi":                      # parada, concentrada: (0) carregando, (1) soltando a onda
            bob, lean = 0, (0, 1)[frame]
        elif kind == "ataque":
            lean, reach, bob = ATTACK[frame]
            stride, wave = (-1, 1, 1)[frame], (-1, 1, 1)[frame]
        elif kind == "dano":
            lean, reach, bob, wave, floaty = -1, -1, 1, -1, 1
            hurt = True
        elif kind == "esquiva":
            lean, bob, stride, wave = 2, 1, 3, -1
            dash = True
        # ── poses do esporte ──
        elif kind == "pulo":                     # subindo / no topo
            lift_a = lift_b = (1, 3)[frame]
            raise_a = raise_b = frame
            near_up = far_up = frame
            wave = 1
        elif kind == "arremesso":                # bola acima da cabeça (agachado), soltando, mão dobrada
            bob = (1, 0, 0)[frame]
            lift_a = lift_b = (0, 2, 1)[frame]
            raise_a = raise_b = 1
            near_up, far_up = (1, 2, 2)[frame], (1, 1, 0)[frame]
            reach = (0, 1, 2)[frame]
        elif kind == "enterrada":                # bola atrás da cabeça, cravando, pendurado no aro
            lift_a = lift_b = (3, 3, 2)[frame]
            raise_a = raise_b = 1
            near_up, far_up = (-1, 2, 1)[frame], (-1, 0, 1)[frame]
            lean = (-1, 2, 0)[frame]
            stride = (0, -1, -2)[frame]
        elif kind == "toco":                     # braço esticado, tapa
            lift_a = lift_b = (3, 2)[frame]
            raise_b = 1
            raise_a = frame
            near_up, far_up = (1, 2)[frame], (0, 1)[frame]
            lean = (0, 2)[frame]
        elif kind == "chute":                    # perna atrás, contato, perna à frente
            stride = (3, -3, -4)[frame]
            lift_b = (0, 2, 4)[frame]
            lean = (-1, 1, 2)[frame]
            wave = (-1, 1, 1)[frame]
        elif kind == "bate":                     # pênalti de costas: apoio, perna atrás, contato, segue
            if direction in ("frente", "costas"):
                lift_b = (1, 4, 1, 5)[frame]
                kick_dx = (-1, 0, 4, 5)[frame]
                sole = frame == 1
                dash = frame in (1, 2)           # braços abertos para equilibrar
                bob = (0, 1, 0, 0)[frame]
            else:
                stride = (3, 3, -3, -4)[frame]
                lift_b = (0, 1, 2, 4)[frame]
                lean = (-1, -1, 1, 2)[frame]
        elif kind == "espera":                   # goleiro agachado, braços abertos, quicando
            bob = (1, 0)[frame]
            dash = True
        elif kind == "mergulho":                 # goleiro esticado (o jogo gira o quadro) / agarrando a bola
            lift_a = lift_b = 1
            if frame == 0:
                raise_a = raise_b = 1
                near_up = far_up = 1
            else:
                hug = True
        elif kind == "carrinho":                 # deslizando (o jogo deita o quadro)
            stride, lift_b, bob, lean = -4, 3, 1, -2
            dash = True
        elif kind in TENNIS_POSES:
            v = TENNIS_POSES[kind][frame]
            bob, lean, reach, stride = v.get("bob", 0), v.get("lean", 0), v.get("reach", 0), v.get("stride", 0)
            lift_a = lift_b = v.get("lift_a", 0)
            lift_b = v.get("lift_b", lift_b)
            near_up, far_up = v.get("near_up", 0), v.get("far_up", 0)
            hug, clap = v.get("hug", False), v.get("clap", 0)
            if direction in ("frente", "costas"):    # de frente/costas: braço do alto vira braço levantado
                raise_b = 1 if near_up in (1, 2, -1) else 0
                raise_a = 1 if far_up in (1, 2, -1) else 0
                if kind == "aperto":                 # de frente a mão do aperto vem para a câmera
                    reach = 2
        elif kind == "comemora":                 # braços para cima, pulinho
            raise_a = raise_b = 1
            near_up = far_up = 1
            lift_a = lift_b = (0, 2)[frame]
            bob = (1, 0)[frame]
            wave = (1, -1)[frame]
        self.raise_a, self.raise_b, self.near_up, self.far_up = raise_a, raise_b, near_up, far_up
        self.bob, self.lean, self.reach, self.stride = bob, lean, reach, stride
        self.lift_a, self.lift_b = lift_a, lift_b          # a: perna da esquerda da imagem / de trás
        self.wave, self.float, self.hurt, self.dash = wave, floaty, hurt, dash
        self.kick_dx, self.sole, self.hug, self.clap = kick_dx, sole, hug, clap
        self.temple = temple
        self.kneel = kind == "joelhos"                      # de joelhos: canelas no chão, pés para trás
        # de frente/costas cada braço desce um pouco quando vai à frente
        self.arm_a = 1 if lift_b else 0
        self.arm_b = 1 if lift_a else 0
        if hurt:
            self.arm_a = -1                              # leva a mão livre para perto do corpo
        self.near_swing = sign(stride) if kind == "andar" else 0
        self.far_swing = -stride if kind in ("andar", "esquiva") else 0
        if dash:
            self.far_swing = -2
        if kind in TENNIS_POSES:
            self.far_swing = TENNIS_POSES[kind][frame].get("far_swing", 0)
        self.head_dx = lean if self.side else 0
        self.torso_dx = int(lean / 2) if self.side else 0
        b = bob
        self.head = (7 + self.head_dx, 5 + b, 10, 10)
        tw = (8 if wide else 6) if self.side else (12 if wide else 8)
        tx = 12 - tw // 2 + self.torso_dx
        self.torso = (tx, 15 + b, tw, 8)
        self.belt = (tx, 23 + b, tw, 2)
        self.hip_x = tx + (tw - 3) // 2

    @property
    def reach_dy(self):
        """De frente a mão do golpe desce (vem para a câmera); de costas, sobe."""
        r = max(-1, min(2, self.reach))
        return r if self.dir == "frente" else -r


# ── partes básicas ────────────────────────────

def legs(c, p, pants, boots, wide=False):
    top = 25 + p.bob
    if p.kneel:
        kneel_legs(c, p, pants, boots, wide)
        return
    if p.side:
        for off, lift, col, bcol in ((p.stride, p.lift_a, shade(pants, -30), shade(boots, -26)),
                                     (-p.stride, p.lift_b, pants, boots)):
            bottom = 30 - lift
            n = bottom - top
            for i in range(n):
                x = p.hip_x + round(off * (i + 1) / n)
                c.rect(x, top + i, 3, 1, col)
                c.px(x, top + i, shade(col, -20))
            fx = p.hip_x + off
            c.rect(fx, bottom, 4, 2, bcol)
            c.px(fx + 3, bottom, shade(bcol, 22))
            c.rect(fx, bottom + 2, 4, 1, shade(bcol, -34))
        return
    gap = 4 if wide else 2
    spread = 1 if p.dash else 0
    lx, rx = 12 - gap // 2 - 3 - spread, 12 + gap // 2 + spread
    for x, lift, dx in ((lx, p.lift_a, 0), (rx, p.lift_b, p.kick_dx)):
        bottom = 30 - lift
        if dx:                                               # perna de lado (chute de costas)
            n = bottom - top
            for i in range(n):
                lx_ = x + round(dx * (i + 1) / n)
                c.rect(lx_, top + i, 3, 1, pants)
                c.px(lx_ + 2, top + i, shade(pants, -24))
            x += dx
        else:
            c.rect(x, top, 3, bottom - top, pants)
            c.rect(x + 2, top, 1, bottom - top, shade(pants, -24))
            c.rect(x, top, 2, 1, shade(pants, -16))               # sombra da camisa no alto da perna
            c.px(x, top + 1, shade(pants, 20))
        if p.sole and dx == 0 and x == rx:
            sole(c, x, bottom, boots)
            continue
        c.rect(x, bottom, 3, 2, boots)
        c.px(x, bottom, shade(boots, 26))
        c.rect(x, bottom + 2, 3, 1, shade(boots, -38))


def kneel_legs(c, p, pants, boots, wide=False):
    """De joelhos: de lado, a canela de trás deita no chão e a da frente fica em pé (um joelho para
    cima); de frente, os joelhos encostam no chão e só a ponta das botas aparece atrás."""
    top = 25 + p.bob
    if p.side:
        hx = p.hip_x
        c.rect(hx - 5, 30, 6, 2, shade(pants, -30))                     # canela de trás no chão
        c.rect(hx - 8, 30, 3, 2, shade(boots, -26))
        c.rect(hx - 8, 32, 9, 1, shade(boots, -40))
        c.rect(hx, top, 3, 31 - top, shade(pants, -30))                 # coxa de trás até o joelho
        c.rect(hx + 1, top, 4, 2, pants)                                # coxa da frente para a frente
        c.rect(hx + 3, top + 2, 3, 30 - top - 2, pants)                 # canela da frente em pé
        c.px(hx + 4, top, shade(pants, 24))
        c.rect(hx + 3, 30, 4, 2, boots)
        c.px(hx + 6, 30, shade(boots, 22))
        c.rect(hx + 3, 32, 4, 1, shade(boots, -34))
        return
    gap = 4 if wide else 2
    lx, rx = 12 - gap // 2 - 3, 12 + gap // 2
    for x in (lx, rx):
        c.rect(x - 1 if x == lx else x + 1, 31, 3, 2, shade(boots, -30))   # ponta da bota atrás
        c.rect(x, top, 3, 32 - top, pants)
        c.rect(x + 2, top, 1, 32 - top, shade(pants, -24))
        c.rect(x, 31, 3, 1, shade(pants, 22))                            # joelho no chão
        c.rect(x, 32, 3, 1, shade(pants, -40))


def sole(c, x, y, boots):
    """Sola da chuteira virada para a câmera (a canela dobrou para trás no chute)."""
    c.rect(x - 1, y, 5, 3, shade(boots, -40))
    c.rect(x, y, 3, 2, shade(boots, -10))
    for tx in (x, x + 2):
        c.px(tx, y + 1, (226, 226, 214))


def torso(c, p, main, belt=None, buckle=None):
    x, y, w, h = p.torso
    c.rect(x, y, w, h, main)
    c.rect(x + w - 2, y + 1, 1, h - 2, shade(main, -14))          # meio-tom antes da sombra
    c.rect(x, y, 1, h, shade(main, 28))
    c.rect(x + 1, y, 1, 1, shade(main, 16))                       # ombro pegando luz
    c.rect(x + w - 1, y, 1, h, shade(main, -34))
    c.rect(x, y + h - 1, w, 1, shade(main, -22))
    if not p.side:
        c.rect(x + 2, y, w - 4, 1, shade(main, -18))              # sombra do queixo no peito
    if not p.side:
        c.px(x + w // 2 - 1, y + h - 3, shade(main, -16))     # dobra do pano
    if belt:
        bx, by, bw, bh = p.belt
        c.rect(bx, by, bw, bh, belt)
        c.rect(bx, by + bh - 1, bw, 1, shade(belt, -30))
        if buckle and p.dir == "frente":
            c.rect(bx + bw // 2 - 1, by, 2, 2, buckle)
            c.px(bx + bw // 2 - 1, by, shade(buckle, 40))
        elif buckle and p.side:
            c.rect(bx + bw - 2, by, 2, 2, buckle)


def arms(c, p, sleeve, hand, thick=2, cuff=None):
    """De frente e de costas: um braço de cada lado do tronco (o da direita da imagem segura a arma).
    De lado: só o braço da frente (o de trás é far_arm, desenhado antes do tronco)."""
    if p.temple:                                 # mão na têmpora: o braço vem depois da cabeça (build_sheet)
        c.temple_args = (sleeve, hand, thick, cuff)
    if p.side:
        if not p.temple:
            near_arm(c, p, sleeve, hand, thick, cuff)
        return
    x, y, w, h = p.torso
    if p.clap and p.dir == "frente":                              # palmas na frente do peito
        cx = x + w // 2
        gap = 3 if p.clap == 1 else 1
        for ax in (x - thick, x + w):
            c.rect(ax, y, thick, 1, shade(sleeve, 18))
            c.rect(ax, y + 1, thick, 3, sleeve)
        c.rect(x - thick, y + 3, cx - gap - (x - thick), 2, sleeve)      # antebraços subindo para o meio
        c.rect(cx + gap, y + 3, x + w + thick - cx - gap, 2, sleeve)
        c.rect(cx - gap - 2, y + 1, 2, 3, hand)
        c.rect(cx + gap, y + 1, 2, 3, hand)
        c.px(cx - gap - 2, y + 3, shade(hand, -30))
        c.px(cx + gap + 1, y + 3, shade(hand, -30))
        c.hand = (cx, y + 2)
        return
    if p.hug:                                                      # abraçando a bola no peito
        cx = x + w // 2
        for ax in (x - thick, x + w):
            c.rect(ax, y, thick, 1, shade(sleeve, 18))
            c.rect(ax, y + 1, thick, 4, sleeve)
        c.rect(x - thick, y + 4, cx - (x - thick), 2, sleeve)            # antebraços cruzando o peito
        c.rect(cx, y + 4, x + w + thick - cx, 2, sleeve)
        c.rect(cx - 3, y + 3, 2, 2, hand)
        c.rect(cx + 1, y + 3, 2, 2, hand)
        c.hand = (cx, y + 4)
        return
    out = 1 if p.dash else 0
    for ax, dy, light, weapon, up in ((x - thick - out, p.arm_a, 24, False, p.raise_a),
                                      (x + w + out, p.arm_b + p.reach_dy, -30, True, p.raise_b)):
        if weapon and p.temple:                  # esse braço vai na têmpora (temple_arm, por cima da cabeça)
            continue
        if up:                                                     # braço levantado acima da cabeça
            top = y - 6
            sh = ax
            ax += -2 if light > 0 else 2                           # abre para fora, para não sumir atrás da cabeça
            c.rect(min(sh, ax), y, thick + 2, 2, sleeve)           # ombro até o braço
            c.rect(ax, top, thick, y + 1 - top, sleeve)
            edge = ax if light > 0 else ax + thick - 1
            c.rect(edge, top, 1, y + 1 - top, shade(sleeve, light))
            if cuff:
                c.rect(ax, top, thick, 1, cuff)
            c.rect(ax, top - 2, thick, 2, hand)
            c.px(ax + (0 if light > 0 else thick - 1), top - 1, shade(hand, -30))
            if weapon:
                c.hand = (ax + thick / 2, top - 1)
            continue
        length = max(2, 5 + dy)
        c.rect(ax, y + 1, thick, length, sleeve)
        edge = ax if light > 0 else ax + thick - 1
        c.rect(edge, y + 1, 1, length, shade(sleeve, light))
        if light > 0:                                              # lado que encosta no tronco: linha interna
            c.rect(ax + thick - 1, y + 2, 1, length - 1, shade(sleeve, -20))
        c.rect(ax, y, thick, 1, shade(sleeve, 18))                 # ombro
        hy = y + 1 + length
        if cuff:
            c.rect(ax, hy - 1, thick, 1, cuff)
        c.rect(ax, hy, thick, 2, hand)
        c.px(ax + (0 if light > 0 else thick - 1), hy + 1, shade(hand, -30))
        if weapon:
            c.hand = (ax + thick / 2, hy + 1)


def temple_arm(c, p, sleeve, hand, thick=2, cuff=None):
    """Braço com os dedos na têmpora, como quem lê mentes (desenhado depois da cabeça).
    De frente/costas é o braço da direita da imagem; de lado, o da frente."""
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    if p.side:
        sx = x + w // 2 - 1
        ex, ey = x + w + 2, y + 3                # cotovelo para a frente
        tx, ty = hx + 4, hy + 5                  # dedos na têmpora, logo abaixo da peça do capacete
        c.line(sx, y + 1, ex, ey, sleeve, thick)
        c.line(ex, ey, tx + 1, ty + 2, sleeve, 2)
        c.rect(sx, y + 1, 1, 2, shade(sleeve, 24))
    else:
        sx = x + w
        ex, ey = sx + 3, y + 3                   # cotovelo aberto para fora
        tx, ty = hx + hw - 1, hy + 5
        c.line(sx, y + 1, ex, ey, sleeve, thick)
        c.line(ex, ey, tx + 1, ty + 2, sleeve, 2)
        c.rect(sx, y, thick, 1, shade(sleeve, 18))
    if cuff:
        c.rect(tx + 1, ty + 2, 2, 1, cuff)
    c.rect(tx, ty, 2, 2, hand)
    c.px(tx, ty - 1, hand)                       # dedos esticados
    c.px(tx + 1, ty + 1, shade(hand, -30))
    c.hand = (tx + 1, ty)
    c.temple_done = True


def near_arm(c, p, sleeve, hand, thick=2, cuff=None):
    """Braço da frente na vista de lado: dobrado, com a mão à frente do corpo (onde fica a arma)."""
    x, y, w, h = p.torso
    sx = x + w // 2 - 1
    if p.near_up:
        # braço levantado: acima da cabeça (1), para cima e à frente (2) ou atrás da cabeça (-1)
        # 3 = mão baixa atrás do corpo, 4 = mão alta do outro lado (tênis: preparação e terminação)
        # 5 = mão à frente do peito (aperto de mão, taça, palmas: com clap 1 a mão vai mais longe)
        hx, hy = {1: (x + w + 2, y - 10), 2: (x + w + 4 + max(0, p.reach - 1), y - 5), -1: (x - 4, y - 6),
                  3: (x - 4, y + 4), 4: (x - 2, y - 7),
                  5: (x + w + 3 + (2 if p.clap == 1 else 0) - (1 if p.hug else 0), y + 3)}[p.near_up]
        ex, ey = (sx + hx) // 2 + (1 if p.near_up == 2 else 0), (y + hy) // 2 + (1 if p.near_up in (3, 4, 5) else 0)
        c.line(sx, y + 1, ex, ey, sleeve, thick)
        c.line(ex, ey, hx, hy, sleeve, 2)
        c.rect(sx, y + 1, 1, 2, shade(sleeve, 24))
        if cuff:
            c.rect(hx, hy + 2, 2, 1, cuff)
        c.rect(hx, hy, 2, 2, hand)
        c.px(hx, hy + 1, shade(hand, -30))
        c.hand = (hx + 1, hy + 1)
        return
    reach = p.reach + p.near_swing
    hx = x + w - 1 + reach
    hy = y + 5 - (1 if p.reach >= 3 else 0) + (1 if p.hurt else 0)
    ex = sx + (1 if reach >= 0 else 0)
    c.line(sx, y + 2, ex, y + 4, shade(sleeve, -36), thick)       # sombra do braço no tronco (separa os dois)
    c.line(sx, y + 1, ex, y + 3, sleeve, thick)
    c.line(ex, y + 3, hx, hy, sleeve, 2)
    c.rect(sx, y + 1, 1, 2, shade(sleeve, 24))
    if cuff:
        c.rect(hx - 1, hy, 1, 2, cuff)
    c.rect(hx, hy, 2, 2, hand)
    c.px(hx, hy + 1, shade(hand, -30))
    c.hand = (hx + 1, hy + 1)


def far_arm(c, p, sleeve, hand, thick=2):
    """Braço de trás na vista lateral (desenhado antes do tronco, mais escuro)."""
    if not p.side:
        return
    x, y, w, h = p.torso
    sx = x + w // 2 - 1
    if p.far_up == 3:                            # junto da mão da frente (esquerda de duas mãos)
        hx, hy = (x - 3, y + 4) if p.near_up == 3 else (x + w + 1, y + 4)
        c.line(sx, y + 1, hx, hy, shade(sleeve, -40), thick)
        c.rect(hx, hy, 2, 2, shade(hand, -40))
        return
    if p.far_up:
        hx, hy = {1: (x - 2, y - 9), 2: (x + w + 2, y - 7), -1: (x - 5, y - 5)}[p.far_up]
        c.line(sx, y + 1, hx, hy + 2, shade(sleeve, -40), thick)
        c.rect(hx, hy, 2, 2, shade(hand, -40))
        return
    c.line(sx, y + 1, sx + p.far_swing, y + 5, shade(sleeve, -40), thick)
    c.rect(sx + p.far_swing, y + 6, 2, 2, shade(hand, -40))


def head(c, p, skin, nose=True):
    x, y, w, h = p.head
    c.rect(x, y, w, h, skin)
    c.rect(x + w - 2, y + 2, 1, h - 4, shade(skin, -7))           # meio-tom
    c.rect(x, y + h - 1, w, 1, shade(skin, -28))
    c.rect(x + 1, y + h - 2, w - 2, 1, shade(skin, -12))          # queixo
    c.rect(x + w - 1, y + 1, 1, h - 2, shade(skin, -16))
    c.rect(x + 1, y + 1, 1, h - 3, shade(skin, 14))
    for cx, cy in ((x, y), (x + w - 1, y), (x, y + h - 1), (x + w - 1, y + h - 1)):
        c.erase(cx, cy)
    if p.side and nose:
        c.px(x + w, y + 6, skin)
        c.px(x + w, y + 7, shade(skin, -24))


def eyes(c, p, pupil=EYE, glint=WHITE):
    """Olhos 2x2 com brilho. Levando dano, fecham (um risco)."""
    x, y, w, h = p.head
    ey = y + 5
    spots = []
    if p.dir == "frente":
        spots = [x + 2, x + w - 4]
    elif p.side:
        spots = [x + w - 4]
    for ex in spots:
        if p.hurt:
            c.rect(ex, ey + 1, 2, 1, pupil)
            c.px(ex + (1 if ex < x + w // 2 else 0), ey, pupil)
        else:
            c.rect(ex, ey, 2, 2, pupil)
            c.px(ex, ey, glint)


def mouth(c, p, skin):
    x, y, w, h = p.head
    dark = shade(skin, -90)
    if p.dir == "frente":
        if p.hurt:
            c.rect(x + 4, y + 7, 2, 2, dark)
        else:
            c.rect(x + 4, y + 8, 2, 1, shade(skin, -60))
    elif p.side:
        c.px(x + w - 2, y + 8, dark if p.hurt else shade(skin, -60))


def blush(c, p, color):
    x, y, w, h = p.head
    if p.dir == "frente":
        c.px(x + 1, y + 7, color)
        c.px(x + w - 2, y + 7, color)
    elif p.side:
        c.px(x + w - 4, y + 7, color)


def hair(c, p, color, style="short"):
    x, y, w, h = p.head
    hi, lo = shade(color, 30), shade(color, -30)
    if p.dir == "costas":
        c.rect(x, y, w, h - 2, color)
        c.rect(x + 1, y + 1, w - 3, 1, hi)
        c.rect(x, y + h - 3, w, 1, lo)
        c.px(x + 3, y + 3, lo)
        c.px(x + 6, y + 4, lo)
    else:
        c.rect(x, y, w, 3, color)
        c.rect(x + 1, y, w - 3, 1, hi)
        if p.dir == "frente":
            c.rect(x, y + 3, 1, 3, color)
            c.rect(x + w - 1, y + 3, 1, 3, color)
            if style == "fringe":
                c.rect(x + 1, y + 3, 3, 1, color)
                c.px(x + 5, y + 3, color)
            c.px(x + 3, y + 2, lo)
            c.px(x + 7, y + 2, lo)
        else:
            c.rect(x, y, 4, h - 3, color)
            c.rect(x + 4, y + 3, 1, 1, color)
            c.px(x + 1, y + 4, lo)
    if style == "spiky":
        for sx in range(x, x + w, 2):
            c.px(sx, y - 1, color)
        if p.side:
            c.px(x - 1, y + 1, color)
            c.px(x - 1 - (1 if p.wave < 0 or p.dash else 0), y + 2, color)


# ── heróis ────────────────────────────────────

def guerreiro(p):
    """Cavaleiro de elmo fechado com viseira em T, tabardo azul e escudo."""
    c = Canvas()
    steel, steel_d, steel_l = (134, 140, 156), (86, 92, 110), (184, 190, 204)
    shine = (226, 230, 238)
    slit = (24, 24, 34)
    blue, blue_d, blue_l = uni(p, (54, 92, 196)), uni(p, (34, 58, 134), "dark"), uni(p, (96, 134, 226), "light")
    gold, leather, glove = (226, 184, 80), (102, 64, 38), (118, 76, 46)
    mail = (126, 130, 146)
    plume, plume_d = (236, 236, 242), (176, 178, 196)
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head

    def shield(sx, sy, side=False):
        # escudo em formato de pipa: aro de aço, campo azul e um losango dourado
        rows = (6, 6, 6, 6, 6, 4, 2) if not side else (3, 3, 3, 3, 3, 2, 1)
        for i, n in enumerate(rows):
            off = (6 - n) // 2 if not side else 0
            c.rect(sx + off, sy + i, n, 1, steel)
        if not side:
            c.rect(sx + 1, sy + 1, 4, 4, blue_d)
            c.rect(sx + 2, sy + 5, 2, 1, blue_d)
            c.rect(sx + 2, sy + 2, 2, 2, gold)
            c.px(sx + 2, sy + 2, shade(gold, 40))
            c.rect(sx, sy, 6, 1, steel_l)
        else:
            c.rect(sx, sy, 3, 1, steel_l)
            c.rect(sx + 1, sy + 1, 1, 4, steel_d)

    if p.side:
        shield(x - 2, y + 1, side=True)                  # escudo nas costas
    legs(c, p, (86, 90, 106), (82, 54, 34))
    far_arm(c, p, mail, glove)
    # aba do tabardo abaixo do cinto
    if p.side:
        c.rect(x + 1 + min(0, p.wave), y + h + 2, 3, 3, blue_d)
    elif p.dir == "frente":
        c.rect(x + 2, y + h + 2, w - 4, 3, blue)
        c.rect(x + 2, y + h + 4, w - 4, 1, blue_d)
    torso(c, p, blue, belt=leather, buckle=gold)
    if p.dir == "frente":
        c.rect(x + 3, y + 2, 2, 3, gold)                 # emblema
        c.px(x + 3, y + 2, shade(gold, 40))
        c.rect(x + 1, y, w - 2, 1, mail)                 # cota de malha no pescoço
    elif p.dir == "costas":
        c.rect(x - 1, y, w + 2, h + 3, blue)             # capa curta
        c.rect(x - 1, y, 1, h + 3, blue_l)
        c.rect(x + w, y, 1, h + 3, blue_d)
        c.rect(x - 1, y + h + 2, w + 2, 1, blue_d)
        c.px(x + 2 + p.wave, y + h + 2, blue)
        c.rect(x + 3, y + 2, 2, 6, blue_d)
    arms(c, p, mail, glove, cuff=leather)
    # ombreiras
    if p.side:
        c.rect(x + 1, y - 1, 4, 3, steel)
        c.rect(x + 1, y - 1, 4, 1, steel_l)
    else:
        for sx in (x - 3, x + w):
            c.rect(sx, y - 1, 3, 3, steel)
            c.rect(sx, y - 1, 3, 1, steel_l)
            c.px(sx + (2 if sx < x else 0), y + 1, steel_d)
    if p.dir == "frente":
        shield(x - 7 - (1 if p.dash else 0), y + 1 + p.arm_a)
    elif p.dir == "costas":
        shield(x - 7 - (1 if p.dash else 0), y + 1 + p.arm_a)
    # elmo: cúpula com brilho em cima, faixa escura na testa e viseira em T
    c.rect(hx, hy - 1, hw, hh + 1, steel)
    c.rect(hx + 1, hy - 1, hw - 3, 2, steel_l)
    c.rect(hx + 2, hy - 1, 2, 1, shine)
    c.rect(hx, hy, 1, hh - 2, steel_l)
    c.rect(hx + hw - 2, hy + 1, 2, hh - 1, steel_d)
    c.rect(hx, hy + hh - 1, hw, 1, steel_d)
    c.rect(hx, hy + 3, hw, 1, steel_d)
    c.erase(hx, hy - 1)
    c.erase(hx + hw - 1, hy - 1)
    if p.dir == "frente":
        c.rect(hx + 4, hy - 1, 2, 4, steel_l)            # crista do elmo
        c.px(hx + 4, hy - 1, shine)
        c.rect(hx + 1, hy + 4, hw - 2, 2, slit)          # viseira em T
        c.rect(hx + 4, hy + 6, 2, 2, slit)
        c.rect(hx + 1, hy + 4, hw - 2, 1, shade(slit, 10))
        if not p.hurt:
            c.px(hx + 2, hy + 5, EYE)
            c.px(hx + 7, hy + 5, EYE)
        c.rect(hx + 1, hy + 6, 2, 2, steel)              # bochechas
        c.rect(hx + hw - 3, hy + 6, 2, 2, steel_d)
        for rx in (hx + 1, hx + hw - 2):
            c.px(rx, hy + 8, shine)                      # rebites
    elif p.side:
        c.rect(hx + 5, hy + 4, 5, 2, slit)
        c.rect(hx + 8, hy + 6, 2, 1, slit)
        c.px(hx + 9, hy + 7, slit)
        if not p.hurt:
            c.px(hx + 8, hy + 5, EYE)
        c.rect(hx + 3, hy - 1, 2, 4, steel_l)
        c.px(hx + 3, hy - 1, shine)
        c.px(hx + 2, hy + 7, shine)
        c.rect(hx, hy + 4, 4, 1, steel_d)
    else:
        c.rect(hx + 4, hy - 1, 2, hh - 1, steel_d)
        c.rect(hx + 4, hy - 1, 1, 3, steel_l)
        c.rect(hx + 1, hy + hh - 3, hw - 2, 1, steel_d)
    # penacho
    if p.side:
        tail = -1 if p.wave < 0 or p.dash else 0
        c.rect(hx + 3, hy - 4, 2, 3, plume)
        c.rect(hx + 1 + tail, hy - 3, 2, 2, plume)
        c.px(hx + tail, hy - 1 + (1 if p.wave > 0 else 0), plume_d)
        c.px(hx + 4, hy - 4, (255, 255, 255))
    else:
        c.rect(hx + 4, hy - 4, 2, 3, plume)
        c.px(hx + 4, hy - 4, (255, 255, 255))
        c.px(hx + 5, hy - 2, plume_d)
        if p.dir == "costas":
            c.rect(hx + 4, hy - 2, 2, 3, plume)
            c.px(hx + 5, hy, plume_d)
    return c


def aryel(p):
    """Aryel: cabelo castanho bagunçado, óculos, camisa rosa com estampa azul, calça bege."""
    c = Canvas()
    skin = (238, 190, 150)
    hair_c, hair_d, hair_l = (112, 68, 42), (78, 46, 30), (152, 98, 62)
    shirt, shirt_d, shirt_l = uni(p, (236, 150, 172)), uni(p, (198, 108, 138), "dark"), uni(p, (250, 190, 204), "light")
    print_c = KIT_DETAIL if p.kit else (78, 118, 184)
    pants, shoes = (226, 212, 172), (118, 72, 42)
    frame, lens, lens_l = (48, 40, 50), (176, 206, 228), (226, 240, 250)
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    legs(c, p, pants, shoes)
    far_arm(c, p, shirt, skin)
    torso(c, p, shirt)
    c.rect(x, y + h - 1, w, 1, shirt_d)
    if p.dir == "frente":
        c.rect(x + 1, y + 2, 2, 2, print_c)              # estampa
        c.rect(x + 4, y + 2, 2, 1, print_c)
        c.px(x + 5, y + 3, print_c)
        c.px(x + 1, y + 2, shade(print_c, 40))
        c.rect(x + 2, y, w - 4, 1, shirt_l)              # gola
        c.px(x + w // 2 - 1, y, shade(skin, -10))
        c.px(x + w // 2, y, shade(skin, -10))
    elif p.side:
        c.rect(x + w - 3, y + 2, 2, 2, print_c)
        c.rect(x + 1, y, w - 2, 1, shirt_l)
    else:
        c.rect(x + 1, y, w - 2, 1, shirt_l)
        c.px(x + 2, y + 4, shirt_d)
        c.px(x + w - 3, y + 3, shirt_d)
    # barra da camisa por cima da calça
    c.rect(x, y + h, w, 1, shirt_d)
    arms(c, p, shirt, skin)
    head(c, p, skin)
    # cabelo bagunçado com volume
    if p.dir == "costas":
        c.rect(hx - 1, hy - 1, hw + 2, hh - 1, hair_c)
        c.rect(hx, hy - 2, hw - 2, 1, hair_c)
        c.rect(hx + 1, hy - 1, hw - 4, 1, hair_l)
        c.rect(hx + 2, hy + 1, 3, 1, hair_l)
        c.px(hx + 6, hy + 2, hair_l)
        c.rect(hx, hy + hh - 3, hw, 1, hair_d)
        c.px(hx + 3, hy + 4, hair_d)
        c.px(hx + 7, hy + 5, hair_d)
        for tx in (hx, hx + 3, hx + 6, hx + 9):
            c.px(tx, hy + hh - 2, hair_d)                # pontas na nuca
    elif p.side:
        c.rect(hx - 1, hy - 1, hw - 1, 4, hair_c)
        c.rect(hx - 1, hy + 3, 5, 5, hair_c)
        c.rect(hx, hy - 2, hw - 3, 1, hair_c)
        c.rect(hx + 1, hy - 1, hw - 5, 1, hair_l)
        c.px(hx + hw - 2, hy, hair_c)                    # franja na testa
        c.px(hx + hw - 2, hy + 1, hair_c)
        c.px(hx + hw - 3, hy + 2, hair_c)
        c.px(hx - 2 - (1 if p.wave < 0 or p.dash else 0), hy + 1, hair_c)
        c.px(hx - 2, hy + 4, hair_d)
        c.rect(hx + 1, hy + 4, 2, 1, hair_d)
        c.px(hx + 4, hy + 5, shade(skin, -26))           # orelha
    else:
        c.rect(hx - 1, hy - 1, hw + 2, 4, hair_c)
        c.rect(hx, hy - 2, hw - 2, 1, hair_c)
        c.rect(hx + 1, hy - 1, hw - 4, 1, hair_l)
        c.px(hx + 2, hy - 2, hair_l)
        c.rect(hx - 1, hy + 3, 2, 4, hair_c)             # costeletas
        c.rect(hx + hw - 1, hy + 3, 2, 4, hair_c)
        c.rect(hx + 1, hy + 3, 3, 1, hair_c)             # franja jogada de lado
        c.px(hx + 4, hy + 3, hair_d)
        c.px(hx + 7, hy + 3, hair_c)
        c.px(hx + 3, hy + 2, hair_d)
        c.px(hx + 6, hy + 1, hair_d)
    # óculos
    if p.dir == "frente":
        c.rect(hx + 1, hy + 4, hw - 2, 1, frame)
        for lx in (hx + 1, hx + hw - 4):
            c.rect(lx, hy + 5, 3, 2, lens)
            c.px(lx, hy + 5, lens_l)
            if p.hurt:
                c.rect(lx, hy + 6, 3, 1, EYE)
            else:
                c.rect(lx + 1, hy + 5, 1, 2, EYE)
        c.rect(hx + 1, hy + 7, 3, 1, frame)
        c.rect(hx + hw - 4, hy + 7, 3, 1, frame)
        c.px(hx, hy + 5, frame)
        c.px(hx + hw - 1, hy + 5, frame)
        if p.hurt:
            mouth(c, p, skin)
        else:
            c.rect(hx + 4, hy + 8, 2, 1, shade(skin, -60))   # sorriso
        blush(c, p, (236, 150, 140))
    elif p.side:
        c.rect(hx + 5, hy + 4, 5, 1, frame)
        c.rect(hx + 6, hy + 5, 3, 2, lens)
        c.px(hx + 6, hy + 5, lens_l)
        c.px(hx + 7, hy + 6, EYE)
        c.rect(hx + 6, hy + 7, 3, 1, frame)
        c.rect(hx + 3, hy + 4, 2, 1, frame)              # haste até a orelha
        mouth(c, p, skin)
        blush(c, p, (236, 150, 140))
    return c


def atirador(p):
    c = Canvas()
    skin, hair_c = (234, 184, 142), (96, 60, 38)
    coat, pants, boots = uni(p, (64, 152, 164)), (66, 60, 78), (98, 62, 38)
    hat, band, scarf = (124, 82, 46), (44, 116, 128), (198, 70, 58)
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    legs(c, p, pants, boots)
    far_arm(c, p, coat, skin)
    # cauda do casaco (balança atrás ao andar)
    if p.side:
        back = 1 if p.wave < 0 or p.dash else 0
        c.rect(x - 1 - back, y + h, 3, 4 - back, shade(coat, -30))
        c.px(x - 1 - back, y + h + 3 - back, shade(coat, -50))
    else:
        c.rect(x, y + h + 2, 2, 2, shade(coat, -10))
        c.rect(x + w - 2, y + h + 2, 2, 2, shade(coat, -40))
    torso(c, p, coat, belt=(84, 54, 32), buckle=(206, 170, 90))
    if p.dir == "frente":
        c.rect(x + w // 2, y + 1, 1, h - 2, shade(coat, -28))   # abertura do casaco
        c.rect(x + w - 1, y + h, 1, 3, (84, 54, 32))             # coldre
    elif p.side:
        c.rect(x + 1, y + h, 2, 3, (84, 54, 32))
    arms(c, p, coat, skin, cuff=shade(coat, -36))
    head(c, p, skin)
    hair(c, p, hair_c)
    eyes(c, p)
    mouth(c, p, skin)
    # lenço
    if p.dir != "costas":
        c.rect(x + 1, y, w - 2, 2, scarf)
        c.px(x + 2, y, shade(scarf, 40))
        if p.dir == "frente":
            c.rect(x + 3, y + 2, 2, 1, scarf)
    else:
        c.rect(x + 1, y, w - 2, 1, scarf)
        c.rect(x + 3 + p.wave, y + 1, 2, 2, shade(scarf, -20))  # ponta do lenço
    # chapéu de aba larga
    c.rect(hx - 3, hy + 1, hw + 6, 2, hat)
    c.rect(hx - 3, hy + 2, hw + 6, 1, shade(hat, -30))
    c.px(hx - 3, hy + 1, shade(hat, 26))
    c.rect(hx + 1, hy - 4, hw - 2, 5, hat)
    c.rect(hx + 2, hy - 4, hw - 5, 1, shade(hat, 30))
    c.rect(hx + 1, hy - 1, hw - 2, 1, band)
    c.px(hx + 4, hy - 3, shade(hat, -26))                        # amassado no topo
    c.px(hx + 5, hy - 3, shade(hat, -26))
    return c


def tanque(p):
    c = Canvas()
    steel, steel_d, steel_l = (150, 158, 172), (96, 102, 118), (196, 204, 216)
    plate, plate_d, plate_l = uni(p, steel), uni(p, steel_d, "dark"), uni(p, steel_l, "light")   # peitoral e mangas
    visor = (120, 232, 244)
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    legs(c, p, steel_d, (64, 66, 78), wide=True)
    far_arm(c, p, plate, steel, thick=3)
    torso(c, p, plate, belt=(80, 66, 52), buckle=(196, 160, 90))
    if not p.side:
        c.rect(x + 2, y + 2, w - 4, 3, shade(plate, 20))         # placa do peito
        c.rect(x + 2, y + 4, w - 4, 1, plate_d)
        c.rect(x + w // 2 - 1, y + 2, 2, 2, plate_l if p.dir == "frente" else plate_d)
    else:
        c.rect(x + w - 3, y + 2, 2, 3, shade(plate, 20))
    arms(c, p, plate_d, steel, thick=3)
    # ombreiras
    if p.side:
        c.rect(x + 1, y - 1, 6, 4, steel)
        c.rect(x + 1, y - 1, 6, 1, steel_l)
        c.rect(x + 1, y + 2, 6, 1, steel_d)
    else:
        for sx in (x - 3, x + w - 2):
            c.rect(sx, y - 1, 5, 4, steel)
            c.rect(sx, y - 1, 5, 1, steel_l)
            c.rect(sx, y + 2, 5, 1, steel_d)
            c.px(sx + 2, y, (255, 255, 255))
    # elmo fechado
    c.rect(hx, hy - 1, hw, hh + 1, steel)
    c.rect(hx + 1, hy - 1, hw - 3, 1, steel_l)
    c.rect(hx, hy, 1, hh - 1, steel_l)
    c.rect(hx + hw - 1, hy, 1, hh, steel_d)
    c.rect(hx, hy + hh - 1, hw, 1, steel_d)
    if p.dir == "frente":
        c.rect(hx + 1, hy + 4, hw - 2, 2, (30, 34, 44))
        c.rect(hx + 2, hy + 4, hw - 4, 1, visor)
        c.px(hx + 2, hy + 4, (220, 252, 255))
        for gx in range(hx + 2, hx + hw - 2, 2):
            c.px(gx, hy + 7, steel_d)                            # grade da boca
    elif p.side:
        c.rect(hx + 5, hy + 4, 5, 2, (30, 34, 44))
        c.rect(hx + 6, hy + 4, 4, 1, visor)
        c.px(hx + 9, hy + 4, (220, 252, 255))
        c.px(hx + 3, hy + 5, steel_l)
    else:
        c.rect(hx + 4, hy, 2, hh - 2, steel_d)
    # penacho vermelho (balança)
    plume = (196, 64, 56)
    if p.side:
        back = -1 if p.wave < 0 or p.dash else 0
        c.rect(hx + 4, hy - 3, 2, 2, plume)
        c.rect(hx + 2 + back, hy - 2, 2, 1, shade(plume, -30))
    else:
        c.rect(hx + 4, hy - 3, 2, 2, plume)
        c.px(hx + 4, hy - 3, shade(plume, 40))
    return c


def ninja(p):
    c = Canvas()
    cloth, cloth_d = (46, 50, 60), (30, 32, 40)
    skin, sash, band = (232, 186, 146), (64, 168, 124), (204, 58, 58)
    top = uni(p, cloth)                                          # parte de cima da roupa
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    legs(c, p, cloth, cloth_d)
    far_arm(c, p, top, cloth)
    torso(c, p, top, belt=sash)
    if p.dir == "frente":
        c.rect(x + 2, y + 1, 1, 4, shade(top, 24))               # gola cruzada
        c.rect(x + 3, y + 3, 1, 2, shade(top, 24))
        c.rect(x + w - 3, y + 1, 1, 4, shade(top, -12))
    elif p.side:
        c.rect(x + w - 2, y + 1, 1, 4, shade(top, 24))
    if p.dir in ("frente", "costas"):
        bx, by, bw, bh = p.belt
        c.rect(bx + bw - 2, by + 1, 2, 3, sash)                 # ponta da faixa
    arms(c, p, top, cloth_d, cuff=(80, 86, 98))
    head(c, p, cloth, nose=False)
    # faixa de pele nos olhos
    if p.dir == "frente":
        c.rect(hx + 1, hy + 4, hw - 2, 3, skin)
    elif p.side:
        c.rect(hx + 4, hy + 4, hw - 4, 3, skin)
    eyes(c, p)
    # faixa vermelha com pontas (balançam)
    c.rect(hx, hy + 2, hw, 2, band)
    c.rect(hx, hy + 3, hw, 1, shade(band, -40))
    c.px(hx + 1, hy + 2, shade(band, 40))
    t = p.wave
    if p.side:
        back = 1 if p.dash else 0
        c.line(hx - 1, hy + 2, hx - 3 - back, hy + 2 + t, band, 1)
        c.line(hx - 1, hy + 3, hx - 5 - back, hy + 4 - t, shade(band, -20), 1)
    elif p.dir == "costas":
        c.rect(hx + 4, hy + 4, 2, 3, band)
        c.rect(hx + 3 + t, hy + 7, 2, 2, band)
    return c


def velocista(p):
    c = Canvas()
    skin, hair_c = (184, 124, 86), (34, 28, 30)
    jacket = uni(p, (238, 200, 66))
    shorts, shoes = (46, 44, 66), (236, 236, 228)
    bolt = KIT_DETAIL if p.kit else (214, 64, 48)
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    legs(c, p, skin, shoes)
    c.rect(x, y + h, w, 3, shorts)                               # bermuda
    c.rect(x, y + h + 2, w, 1, shade(shorts, -20))
    if p.side:
        c.rect(x + w - 2, y + h, 1, 3, bolt)
    else:
        c.rect(x, y + h, 1, 3, bolt)
        c.rect(x + w - 1, y + h, 1, 3, bolt)
    far_arm(c, p, jacket, skin)
    torso(c, p, jacket)
    if p.dir == "frente":
        for px_, py_ in ((4, 1), (3, 2), (2, 3), (3, 3), (4, 3), (3, 4), (2, 5)):
            c.px(x + px_ - 1, y + py_, bolt)
        c.rect(x + w - 2, y, 1, h - 1, shade(jacket, -40))       # zíper
    elif p.side:
        c.rect(x, y + 3, w, 1, bolt)
    else:
        c.rect(x + 1, y + 2, w - 2, 1, bolt)
        c.rect(x + 3, y + 3, 2, 1, bolt)
    arms(c, p, jacket, skin, cuff=bolt)
    head(c, p, skin)
    hair(c, p, hair_c, style="spiky")
    eyes(c, p)
    mouth(c, p, skin)
    # óculos de corrida na testa
    goggle = (120, 220, 240)
    c.rect(hx, hy + 3, hw, 1, (60, 60, 70))
    if p.dir == "frente":
        c.rect(hx + 1, hy + 2, 3, 2, goggle)
        c.rect(hx + hw - 4, hy + 2, 3, 2, goggle)
        c.px(hx + 1, hy + 2, (230, 250, 255))
        c.px(hx + hw - 4, hy + 2, (230, 250, 255))
    elif p.side:
        c.rect(hx + hw - 4, hy + 2, 3, 2, goggle)
        c.px(hx + hw - 4, hy + 2, (230, 250, 255))
    return c


def fantasma(p):
    c = Canvas()
    cloak, cloak_d, cloak_l = uni(p, (128, 86, 188)), uni(p, (82, 50, 128), "dark"), uni(p, (176, 138, 232), "light")
    void, glow = (20, 14, 32), (150, 244, 255)
    hand = (210, 200, 230)
    fy = p.float + (1 if p.hurt else 0)
    x, y, w, h = 7 + p.head_dx, 6 + fy, 10, 22
    # manto com cauda ondulada
    c.rect(x + 1, y, w - 2, 1, cloak)
    c.rect(x, y + 1, w, h, cloak)
    c.rect(x - 1, y + 9, w + 2, h - 9, cloak)
    c.rect(x - 1, y + 9, 1, h - 9, cloak_l)
    c.rect(x + w, y + 9, 1, h - 9, cloak_d)
    c.rect(x + w - 2, y + 1, 2, h, cloak_d)
    c.rect(x + 1, y + 1, 1, 8, cloak_l)
    c.rect(x + 2, y + 12, 1, 6, cloak_d)                         # dobras do manto
    c.rect(x + 6, y + 13, 1, 5, cloak_d)
    phase = p.frame if p.kind == "andar" else (p.frame + 1) * 2
    base = y + h + 1
    for i, tx in enumerate(range(x - 1, x + w + 1, 3)):
        drop = ((i + phase // 2) % 2)
        c.rect(tx, base - 1, 2, 1 + drop, cloak if i % 2 else cloak_d)
    if p.side:
        tail = 1 if p.wave < 0 or p.dash else 0
        c.rect(x - 2 - tail, y + 14, 1 + tail, 6, cloak_d)        # o manto fica para trás
    # capuz e rosto
    if p.dir == "frente":
        c.rect(x + 2, y + 3, w - 4, 6, void)
        if p.hurt:
            c.rect(x + 3, y + 6, 1, 1, glow)
            c.rect(x + w - 4, y + 6, 1, 1, glow)
        else:
            c.rect(x + 3, y + 5, 1, 2, glow)
            c.rect(x + w - 4, y + 5, 1, 2, glow)
        c.rect(x + 1, y + 2, w - 2, 1, cloak_l)
    elif p.side:
        c.rect(x + 5, y + 3, w - 5, 6, void)
        c.rect(x + w - 2, y + 5 + (1 if p.hurt else 0), 1, 2 - (1 if p.hurt else 0), glow)
        c.rect(x + 4, y + 2, w - 4, 1, cloak_l)
    else:
        c.rect(x + 4, y + 1, 2, 9, cloak_d)
        c.px(x + 4, y, cloak_l)
    # mangas (a da direita da imagem / a da frente segura a arma)
    if p.side:
        r = p.reach + p.near_swing
        sx = x + 4 + r
        sy = y + 11 - (1 if p.reach >= 3 else 0)
        c.line(x + 4, y + 10, sx, sy, cloak_d, 3)
        c.rect(sx + 1, sy + 6 - 3, 2, 1, hand)
        c.rect(sx, sy + 2, 3, 2, cloak_d)
        c.rect(sx + 1, sy + 4, 2, 1, hand)
        c.hand = (sx + 2, sy + 4)
    elif p.dir in ("frente", "costas"):
        da = p.arm_a
        db = p.arm_b + p.reach_dy
        c.rect(x - 2, y + 11, 2, 6 + da, cloak_d)
        c.rect(x - 2, y + 17 + da, 2, 1, hand)
        c.rect(x + w, y + 11, 2, 6 + db, cloak_d)
        c.rect(x + w, y + 17 + db, 2, 1, hand)
        c.hand = (x + w + 1, y + 18 + db)
    return c


def tita(p):
    c = Canvas()
    gold, gold_d, gold_l = (220, 172, 66), (150, 108, 34), (255, 226, 132)
    cape, skin, beard = uni(p, (164, 38, 42)), (226, 170, 128), (118, 70, 40)
    tunic, tunic_d = uni(p, gold), uni(p, gold_d, "dark")      # túnica por baixo das ombreiras
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    # capa atrás do corpo (balança)
    if p.side:
        back = 1 if p.wave < 0 or p.dash else 0
        c.rect(x - 3 - back, y, 4, 13, cape)
        c.rect(x - 3 - back, y + 12, 3, 2, shade(cape, -30))
        c.px(x - 4 - back, y + 10 + p.wave, shade(cape, -30))
    elif p.dir == "frente":
        c.rect(x - 1, y + 1, w + 2, 12, shade(cape, -30))
    legs(c, p, gold_d, (86, 58, 30), wide=True)
    far_arm(c, p, tunic, skin, thick=3)
    torso(c, p, tunic, belt=(110, 74, 28), buckle=gold_l)
    if p.dir == "frente":
        c.rect(x + 3, y + 2, w - 6, 1, gold_l)
        c.rect(x + 5, y + 3, 2, 3, gold_d)
        c.px(x + 3, y + 5, gold_d)
        c.px(x + w - 4, y + 5, gold_d)
    arms(c, p, tunic_d, skin, thick=3, cuff=gold)
    if p.dir == "costas":
        c.rect(x - 1, y, w + 2, 13, cape)
        c.rect(x, y, 1, 13, shade(cape, 30))
        c.rect(x - 1, y + 12, w + 2, 1, shade(cape, -40))
        c.rect(x + 3, y + 2, 1, 9, shade(cape, -24))
        c.rect(x + w - 4, y + 2, 1, 9, shade(cape, -24))
        c.px(x + 2 + p.wave, y + 13, cape)
    # ombreiras grandes
    if p.side:
        c.rect(x + 1, y - 1, 7, 4, gold)
        c.rect(x + 2, y - 1, 4, 1, gold_l)
        c.rect(x + 1, y + 2, 7, 1, gold_d)
    else:
        for sx in (x - 4, x + w - 1):
            c.rect(sx, y - 1, 5, 4, gold)
            c.rect(sx + 1, y - 1, 3, 1, gold_l)
            c.rect(sx, y + 2, 5, 1, gold_d)
    head(c, p, skin)
    if p.dir == "costas":
        c.rect(hx, hy, hw, hh - 2, (96, 58, 34))
        c.rect(hx + 1, hy + 1, hw - 3, 1, (124, 80, 48))
    else:
        eyes(c, p)
        if p.dir == "frente":
            c.rect(hx + 1, hy + 7, hw - 2, 3, beard)             # barba
            c.rect(hx + 3, hy + 10, hw - 6, 1, beard)
            c.rect(hx + 3, hy + 8, hw - 6, 1, shade(skin, -40) if not p.hurt else (60, 30, 24))
            c.rect(hx + 2, hy + 4, 2, 1, beard)                  # sobrancelhas
            c.rect(hx + hw - 4, hy + 4, 2, 1, beard)
        else:
            c.rect(hx + 4, hy + 7, hw - 4, 3, beard)
            c.rect(hx + 6, hy + 10, hw - 7, 1, beard)
            c.rect(hx + hw - 4, hy + 4, 2, 1, beard)
            c.rect(hx + 1, hy + 2, 3, 6, (96, 58, 34))
    # coroa
    c.rect(hx, hy, hw, 2, gold)
    c.rect(hx, hy + 1, hw, 1, gold_d)
    for sx in range(hx, hx + hw, 3):
        c.rect(sx, hy - 2, 1, 2, gold)
        c.px(sx, hy - 3, gold_l)
    if p.dir == "frente":
        c.px(hx + hw // 2, hy, (210, 50, 60))
    elif p.side:
        c.px(hx + hw - 2, hy, (210, 50, 60))
    return c


def pirata(p):
    c = Canvas()
    skin, beard, hair_c = (226, 170, 128), (72, 42, 30), (60, 36, 28)
    coat, coat_d = uni(p, (176, 48, 56)), uni(p, (118, 30, 40), "dark")
    shirt, gold = (236, 230, 214), (226, 180, 72)
    pants, boots = (52, 44, 58), (38, 30, 36)
    hat = (40, 32, 44)
    patch = (20, 16, 22)
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    legs(c, p, pants, boots)
    # abas do casaco abaixo do cinto (balançam)
    if p.side:
        back = 1 if p.wave < 0 or p.dash else 0
        c.rect(x - 1 - back, y + h, 4, 4, coat_d)
        c.px(x - 1 - back, y + h + 3, shade(coat_d, -30))
    elif p.dir == "frente":
        c.rect(x - 1, y + h, 3, 4, coat)
        c.rect(x + w - 2, y + h, 3, 4, coat_d)
        c.px(x - 1, y + h + 3 + max(0, p.wave), gold)
    else:
        c.rect(x - 1, y + h, w + 2, 4, coat_d)
        c.rect(x + w // 2, y + h, 1, 4, shade(coat_d, -24))
    far_arm(c, p, coat, skin)
    torso(c, p, coat, belt=(96, 60, 36), buckle=gold)
    if p.dir == "frente":
        c.rect(x + 3, y, 2, 4, shirt)                            # camisa no decote
        c.px(x + 2, y, shirt)
        c.px(x + 5, y, shirt)
        c.px(x + 1, y + 5, gold)                                 # botões
        c.px(x + w - 2, y + 5, gold)
        c.px(x + 1, y + 3, gold)
        c.px(x + w - 2, y + 3, gold)
    elif p.side:
        c.rect(x + w - 2, y, 2, 3, shirt)
    arms(c, p, coat, skin, cuff=gold)
    head(c, p, skin)
    if p.dir == "costas":
        c.rect(hx, hy + 1, hw, hh - 3, hair_c)
        c.rect(hx + 4, hy + hh - 2, 2, 3, hair_c)               # rabo de cavalo
        c.rect(hx + 4, hy + hh - 2, 2, 1, coat)
        c.px(hx + 4 + p.wave, hy + hh + 1, hair_c)
    else:
        eyes(c, p)
        if p.dir == "frente":
            c.rect(hx + 1, hy + 7, hw - 2, 3, beard)
            c.rect(hx + 3, hy + 7, hw - 6, 1, shade(skin, -45) if not p.hurt else (40, 20, 18))
            c.rect(hx + 1, hy + 4, 3, 3, patch)                  # tapa-olho
            c.rect(hx, hy + 3, hw, 1, patch)
            c.px(hx + 1, hy + 10, beard)
            c.px(hx + hw - 2, hy + 10, beard)
        else:
            c.rect(hx + 4, hy + 7, hw - 4, 3, beard)
            c.rect(hx, hy + 3, hw, 1, patch)
            c.rect(hx + 1, hy + 1, 3, 6, hair_c)
            c.px(hx + 2, hy + 7, gold)                           # brinco
    # chapéu tricórnio com debrum dourado
    c.rect(hx - 2, hy, hw + 4, 2, hat)
    c.rect(hx - 2, hy + 1, hw + 4, 1, gold)
    c.rect(hx, hy - 3, hw, 3, hat)
    c.rect(hx + 1, hy - 3, hw - 3, 1, shade(hat, 34))
    if p.dir == "frente":
        c.px(hx - 3, hy - 1, hat)
        c.px(hx + hw + 2, hy - 1, hat)
        c.rect(hx + hw // 2 - 1, hy - 2, 2, 2, shirt)           # caveirinha
        c.px(hx + hw // 2 - 1, hy - 1, patch)
    elif p.side:
        c.px(hx + hw + 2, hy - 1, hat)
        c.px(hx - 3, hy - 1, hat)
    return c


def geada(p):
    c = Canvas()
    skin, hair_c = (236, 198, 178), (178, 210, 238)
    robe, robe_d, robe_l = uni(p, (104, 164, 216)), uni(p, (62, 106, 160), "dark"), uni(p, (196, 230, 250), "light")
    fur, ice, ice_l = (244, 248, 252), (150, 212, 240), (230, 248, 255)
    iris = (40, 84, 150)
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    # cabelo comprido atrás do corpo (balança)
    if p.side:
        back = 1 if p.wave < 0 or p.dash else 0
        c.rect(hx - 1 - back, hy + 2, 4, 11, hair_c)
        c.rect(hx - 1 - back, hy + 12, 3, 1, shade(hair_c, -30))
    elif p.dir == "costas":
        c.rect(hx, hy + hh - 3, hw, 7, hair_c)
        c.rect(hx + 1, hy + hh + 3, hw - 2, 1, shade(hair_c, -30))
        c.px(hx + 2 + p.wave, hy + hh + 4, hair_c)
        c.px(hx + hw - 3 - p.wave, hy + hh + 4, hair_c)
    legs(c, p, robe_d, (210, 230, 244))
    far_arm(c, p, robe, skin)
    torso(c, p, robe, belt=robe_l)
    if p.dir == "frente":
        c.rect(x + w // 2 - 1, y + 2, 2, 2, ice)                 # broche de gelo
        c.px(x + w // 2 - 1, y + 2, ice_l)
    # saia longa do manto (os pés aparecem embaixo)
    sk = y + h
    c.rect(x - 1, sk, w + 2, 5, robe)
    if p.side:
        c.rect(x + w, sk, 1, 5, robe_d)
        c.rect(x - 1 - (1 if p.wave < 0 or p.dash else 0), sk + 2, 1, 3, robe_d)
    else:
        c.rect(x - 1, sk + 4, w + 2, 1, robe_d)
        c.rect(x - 1, sk, 1, 5, robe_l)
        if p.dir == "frente":
            c.rect(x + w // 2 - 1, sk, 2, 5, robe_l)
            c.rect(x - 1, sk + 4, w + 2, 1, ice)                 # barra de gelo
    arms(c, p, robe, skin, cuff=fur)
    # gola de pele
    if p.side:
        c.rect(x, y - 1, w + 1, 2, fur)
    else:
        c.rect(x - 1, y - 1, w + 2, 2, fur)
        c.px(x, y, (214, 224, 236))
    head(c, p, skin)
    hair(c, p, hair_c, style="fringe" if p.dir == "frente" else "short")
    if p.dir == "frente":
        c.rect(hx - 1, hy + 2, 2, 9, hair_c)
        c.rect(hx + hw - 1, hy + 2, 2, 9, hair_c)
        c.px(hx - 1, hy + 10, shade(hair_c, -30))
        c.px(hx + hw, hy + 10, shade(hair_c, -30))
        c.px(hx - 1, hy + 4, shade(hair_c, 30))
    elif p.side:
        c.rect(hx - 1, hy + 2, 4, 10, hair_c)
        c.rect(hx - 1, hy + 11, 4, 1, shade(hair_c, -30))
    if p.dir != "costas":
        eyes(c, p, pupil=iris, glint=(200, 244, 255))
        mouth(c, p, skin)
        blush(c, p, (236, 168, 176))
    # tiara de pontas de gelo
    c.rect(hx + 1, hy, hw - 2, 1, ice)
    for sx, tall in ((hx + 2, 2), (hx + hw // 2 - 1, 3), (hx + hw - 3, 2)):
        if p.side and sx < hx + 3:
            continue
        c.rect(sx, hy - tall, 1, tall, ice)
        c.px(sx, hy - tall, ice_l)
    return c


# ── a turma do Aryel: Cauanzera, Albeguinio e Borba Jr ──

LENS, LENS_L = (176, 206, 228), (226, 240, 250)


def feet(p, wide=False):
    """Onde ficam os pés nesta pose (x, linha do chão, largura) — as mesmas contas do legs()."""
    if p.side:
        return [(p.hip_x + off, 30 - lift, 4) for off, lift in ((p.stride, p.lift_a), (-p.stride, p.lift_b))]
    gap = 4 if wide else 2
    spread = 1 if p.dash else 0
    lx, rx = 12 - gap // 2 - 3 - spread, 12 + gap // 2 + spread
    return [(lx, 30 - p.lift_a, 3), (rx + p.kick_dx, 30 - p.lift_b, 3)]


def curly_hair(c, p, color, puff=2, wide=False, fade=False, fringe=False):
    """Cabelo cacheado e volumoso: mais alto que a cabeça, cantos redondos, bolinhas de cacho na
    borda e uma textura de cachos (pontos claros e escuros). ``wide`` = ainda mais volume dos lados;
    ``fade`` = lados raspados (o volume fica só em cima); ``fringe`` = franja de cachos até a sobrancelha."""
    x, y, w, h = p.head
    hi, lo = shade(color, 44), shade(color, -16)
    g = 1 if wide else 0
    top = y - puff
    cells = set()

    def fill(x0, y0, ww, hh):
        for yy in range(y0, y0 + hh):
            for xx in range(x0, x0 + ww):
                cells.add((xx, yy))

    if p.dir == "costas":
        fill(x - 1 - g, top, w + 2 + 2 * g, (y + (3 if fade else h - 2)) - top)
        if fade:                                                   # nuca raspada (cabelo bem curtinho)
            c.rect(x, y + 3, w, h - 5, shade(color, 26))
    elif p.side:
        if not fade:
            fill(x - 1 - g, top, w - 1 + g, y + 3 - top)           # topo
            fill(x - 1 - g, y + 3, 4 + g, 3 + 2 * g)               # nuca
        else:
            fill(x - 1 - g, top, w + g, y + 3 - top)               # topo até a frente da cabeça
            fill(x + w - 4, y + 3, 3, 1)                           # cachos caindo na testa
            cells.add((x + w - 3, y + 4))
            fill(x - 1, y + 3, 2, 3)                               # volume atrás, na nuca
            short = shade(color, 12)                               # lado no degradê: cabelo bem curto
            c.rect(x + 1, y + 3, 4, 2, short)
            c.rect(x, y + 5, 2, 2, short)                          # nuca
            c.rect(x + 5, y + 3, 1, 2, short)                      # costeleta
            for sx in range(x, x + 5):
                for sy in range(y + 3, y + 7):
                    if (sx + sy) % 2 == 0 and c.surf.get_at((sx, sy)) == (*short, 255):
                        c.px(sx, sy, shade(color, 26))
            ear = shade(tuple(c.surf.get_at((x + 6, y + 6))[:3]), -18)    # orelha, num tom de pele mais escuro
            c.rect(x + 3, y + 5, 2, 2, ear)
        cells.add((x + w - 2, y + 3))                              # cacho caindo na testa
        if fringe:
            fill(x + 4, y + 3, w - 5, 1)
    else:
        fill(x - 1 - g, top, w + 2 + 2 * g, y + 3 - top)           # topo até a testa
        if not fade:
            fill(x - 1 - g, y + 3, 1 + g, 2 + 3 * g)               # lados
            fill(x + w, y + 3, 1 + g, 2 + 3 * g)
        if fringe:
            fill(x + 1, y + 3, w - 2, 1)                           # franja de cachos
            for fx in range(x + 1, x + w - 1, 3):
                cells.add((fx, y + 4))
        else:
            cells.add((x + 2, y + 3))                              # cachinhos na testa
            cells.add((x + w - 3, y + 3))
    xs = [cx for cx, _ in cells]
    left, right = min(xs), max(xs)
    cells.discard((left, top))                                     # cantos redondos
    cells.discard((right, top))
    for bx in range(left + 1, right, 2):                           # bolinhas de cacho em cima
        cells.add((bx, top - 1))
    if not fade:
        for by in range(top + 1, top + 4 + g, 2):                  # e dos lados
            cells.add((left - 1, by))
            if not p.side:
                cells.add((right + 1, by))
    for cx, cy in cells:
        col = color
        if (cx * 2 + cy * 3) % 7 == 0:
            col = hi
        elif (cx * 3 + cy) % 6 == 0:
            col = lo
        c.px(cx, cy, col)


def glasses(c, p, frame=(36, 30, 40), thick=False):
    """Óculos (as lentes acendem de vermelho na alma corrompida, como as do Aryel).
    ``thick`` = armação grossa (com as laterais e a ponte marcadas)."""
    hx, hy, hw, hh = p.head
    if p.dir == "frente":
        c.rect(hx + 1, hy + 4, hw - 2, 1, frame)
        if thick:
            c.rect(hx, hy + 4, 1, 3, frame)
            c.rect(hx + hw - 1, hy + 4, 1, 3, frame)
            c.rect(hx + 4, hy + 5, 2, 1, frame)                    # ponte
        for lx in (hx + 1, hx + hw - 4):
            c.rect(lx, hy + 5, 3, 2, LENS)
            c.px(lx, hy + 5, LENS_L)
            if p.hurt:
                c.rect(lx, hy + 6, 3, 1, EYE)
            else:
                c.rect(lx + 1, hy + 5, 1, 2, EYE)
        c.rect(hx + 1, hy + 7, 3, 1, frame)
        c.rect(hx + hw - 4, hy + 7, 3, 1, frame)
        c.px(hx, hy + 5, frame)
        c.px(hx + hw - 1, hy + 5, frame)
    elif p.side:
        c.rect(hx + 5, hy + 4, 5, 1, frame)
        if thick:
            c.rect(hx + 9, hy + 4, 1, 4, frame)
        c.rect(hx + 6, hy + 5, 3, 2, LENS)
        c.px(hx + 6, hy + 5, LENS_L)
        c.px(hx + 7, hy + 6, EYE)
        c.rect(hx + 6, hy + 7, 3, 1, frame)
        c.rect(hx + 3, hy + 4, 2, 1, frame)


def cacheado_degrade(c, p, color):
    """Cabelo do Cauanzera: cachos arredondados em cima (com brilho, para não virar um bloco preto),
    franja de cachos na testa e degradê bem curto nos lados e na nuca."""
    x, y, w, h = p.head
    hi, mid, lo = shade(color, 58), shade(color, 26), shade(color, -12)
    short, short_d = shade(color, 22), shade(color, 8)              # degradê (cabelo raspado curtinho)
    top = y - 3
    cells = set()

    def fill(x0, y0, ww, hh):
        for yy in range(y0, y0 + hh):
            for xx in range(x0, x0 + ww):
                cells.add((xx, yy))

    if p.side:
        fill(x, top + 1, w - 1, y + 3 - top - 1)                    # volume em cima, até a testa
        fill(x + 1, top, w - 3, 1)
        fill(x + w - 4, y + 3, 3, 1)                                # cachos caindo na testa
        cells.add((x + w - 3, y + 4))
        fill(x - 1, top + 2, 1, y + 3 - top - 2)                    # volume de trás
    else:
        fill(x - 1, top + 1, w + 2, y + 3 - top - 1)
        fill(x + 1, top, w - 2, 1)
        if p.dir == "frente":
            for fx in range(x + 1, x + w - 1):                      # franja de cachos
                if fx % 3 != 0:
                    cells.add((fx, y + 3))
        else:
            fill(x, y + 3, w, 1)
    # contorno de cima ondulado (bolinhas de cacho)
    xs = [cx for cx, _ in cells]
    left, right = min(xs), max(xs)
    for bx in range(left + 1, right, 2):
        cells.add((bx, top - 1))
    for cx, cy in ((left, top + 1), (right, top + 1)):
        cells.discard((cx, cy))
    # degradê: lados/nuca curtinhos (antes dos cachos, que ficam por cima)
    if p.side:
        c.rect(x + 1, y + 3, 4, 2, short)
        c.rect(x, y + 5, 2, 2, short_d)
        c.rect(x + 5, y + 3, 1, 2, short)                           # costeleta
        ear = shade(tuple(c.surf.get_at((x + 6, y + 6))[:3]), -18)
        c.rect(x + 3, y + 5, 2, 2, ear)                             # orelha
    elif p.dir == "frente":
        for sx in (x, x + w - 1):                                   # costeletas curtinhas
            c.rect(sx, y + 3, 1, 2, short)
    else:
        c.rect(x, y + 4, w, 3, short)                               # nuca no degradê
        c.rect(x + 1, y + 7, w - 2, 1, short_d)
        for sx in range(x, x + w, 2):
            c.px(sx + (1 if (sx // 2) % 2 else 0), y + 5, short_d)
    for cx, cy in cells:
        col = color
        k = (cx * 5 + cy * 3) % 7
        if k == 0:
            col = hi                                                # brilho no alto do cacho
        elif k in (1, 4):
            col = mid
        elif (cx + cy * 2) % 5 == 0:
            col = lo
        c.px(cx, cy, col)
    for bx in range(left + 1, right, 2):                            # as bolinhas de cima pegam luz
        c.px(bx, top - 1, mid)


def hair_volume(c, p, color, top_rows=3):
    """Volume no cabelo já pintado (luz de cima e da esquerda): o alto da cabeça clareia, a nuca e o
    lado direito escurecem. Mexe só nos pixels de cabelo (cor de ``color`` ou perto dela)."""
    x, y, w, h = p.head
    base = sum(color)
    for yy in range(y - 5, y + 8):
        for xx in range(x - 2, x + w + 2):
            col = c.surf.get_at((xx, yy))
            if not col[3] or abs(sum(col[:3]) - base) > 180 or max(col[:3]) - min(col[:3]) > 40:
                continue
            up = yy - (y - 4)                                     # 0 no topo dos cachos
            right = xx - x - w // 2
            amount = 0
            if up < top_rows:
                amount += (top_rows - up) * 3
            if right > 1:
                amount -= 6
            if right < -2:
                amount += 4
            if amount:
                c.px(xx, yy, shade(col, amount))


def _hd(x, y):
    """Ponto da arte base (pixels de 24 x 34) no quadro em dobro de detalhe."""
    return (x + MARGIN) * 2, (y + MARGIN) * 2


CURL = ("..hh", ".h.l", "h..l", ".ll.")      # um cacho em anel: luz em cima à esquerda, sombra embaixo


def _hd_curls(img, p, color, below):
    """Cachos em anel por cima do cabelo (só nos pixels escuros do cabelo, acima de ``below``)."""
    x, y, w, h = p.head
    x0, y0 = _hd(x - 2, y - 6)
    x1, _ = _hd(x + w + 2, y)
    hi, lo = shade(color, 70), shade(color, -14)
    for yy in range(y0, below):
        for xx in range(x0, x1):
            col = img.get_at((xx, yy))
            if not col[3] or max(col[:3]) > 120:
                continue
            row = (yy - y0) // 4
            ch = CURL[(yy - y0) % 4][(xx - x0 + row * 2) % 4]
            if ch == "h":
                img.set_at((xx, yy), (*shade(col, 20), 255))
            elif ch == "l":
                img.set_at((xx, yy), (*lo, 255))
    del hi


def _cauanzera_hd(img, p, hair_c, jacket_l):
    x, y, w, h = p.head
    tx, ty, tw, th = p.torso
    _hd_curls(img, p, hair_c, _hd(0, y + 3)[1] + (2 if p.dir == "costas" else 0))
    if p.dir == "frente":
        for lx in (x + 1, x + w - 4):                          # brilho na lente, na diagonal
            gx, gy = _hd(lx, y + 5)
            img.set_at((gx + 1, gy), (255, 255, 255, 255))
            img.set_at((gx + 2, gy + 1), (236, 246, 255, 255))
        zx, zy = _hd(tx + 2, ty + 1)                           # dentes do zíper
        for k in range(0, (th - 2) * 2, 2):
            img.set_at((zx + 1, zy + k), (*shade(jacket_l, 16), 255))
    elif p.side:
        gx, gy = _hd(x + 6, y + 5)
        img.set_at((gx + 1, gy), (255, 255, 255, 255))


def cauanzera(p):
    """Cauanzera: o mais alto da turma — cabelo cacheado, óculos, jaqueta preta aberta sobre a
    camiseta cinza, calça preta e tênis branco de listras pretas."""
    c = Canvas()
    skin, hair_c = (196, 142, 104), (30, 26, 30)
    jacket, jacket_d, jacket_l = uni(p, (46, 46, 56)), uni(p, (28, 28, 36), "dark"), uni(p, (78, 78, 92), "light")
    jacket_hl = shade(jacket_l, 24)
    tee, pants, shoes = (156, 158, 166), (34, 34, 42), (240, 240, 236)
    tee_d, tee_l = shade(tee, -26), shade(tee, 18)
    stripe = (40, 40, 48)
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    legs(c, p, pants, shoes)
    for fx, fy, fw in feet(p):                                # listras pretas e sola cinza no tênis branco
        if p.side:
            c.px(fx + 1, fy + 1, stripe)
            c.px(fx + 2, fy, stripe)
            c.rect(fx, fy + 2, 4, 1, (150, 150, 160))
        else:
            c.px(fx + 1, fy, stripe)
            c.rect(fx, fy + 1, 3, 1, (206, 206, 214))
    if not p.side:                                            # joelho da calça pegando luz
        for kx in (12 - 1 - 3, 12 + 1):
            ky = 27 + p.bob
            c.px(kx, ky, shade(pants, 26))
    far_arm(c, p, jacket, skin)
    torso(c, p, jacket, belt=(52, 46, 50), buckle=(176, 178, 188))   # cinto separa a jaqueta da calça
    if p.dir == "frente":
        c.rect(x + 3, y, w - 6, h - 1, tee)                     # jaqueta aberta: a camiseta aparece
        c.rect(x + 3, y + 1, 1, h - 3, tee_l)                   # lado da luz
        c.rect(x + 3, y, w - 6, 1, tee_d)                       # sombra da gola
        c.px(x + w - 4, y + h - 2, tee_d)
        c.rect(x + 2, y + 1, 1, h - 2, jacket_l)                # zíper / borda da jaqueta aberta
        c.rect(x + w - 3, y + 1, 1, h - 2, jacket_d)
        c.rect(x + 1, y, 2, 1, jacket_l)                        # gola virada
        c.rect(x + w - 3, y, 2, 1, jacket_l)
        c.px(x + 2, y + 2, jacket_d)                            # lapela
        c.px(x + w - 3, y + 2, jacket_d)
        c.px(x + 1, y + h - 3, jacket_d)                        # bolsos
        c.px(x + w - 2, y + h - 3, jacket_d)
    elif p.side:
        c.rect(x + w - 2, y, 1, h - 2, tee)
        c.rect(x + w - 1, y + 1, 1, h - 3, tee_d)
        c.rect(x, y, w - 2, 1, jacket_d)
        c.rect(x + 1, y, 2, 1, jacket_l)                        # gola
        c.px(x + 1, y + h - 3, jacket_d)                        # bolso
        c.rect(x, y + h - 1, w, 1, jacket_d)
    else:
        c.rect(x + 1, y, w - 2, 2, jacket_d)
        c.rect(x + 1, y, w - 2, 1, jacket_l)                    # gola de trás
        c.rect(x + w // 2, y + 2, 1, h - 3, jacket_d)           # costura das costas
        c.px(x + 1, y + 2, jacket_hl)                           # ombro pegando luz
        c.rect(x, y + h - 1, w, 1, jacket_d)
    arms(c, p, jacket, skin, cuff=jacket_d)
    if not p.side:
        for ax in (x - 2 - (1 if p.dash else 0),):              # dobra da manga no cotovelo (braço livre)
            if not p.raise_a:
                c.px(ax, y + 4, jacket_l)
    if not p.side:                                             # smartwatch no pulso da mão livre
        wy = y + 1 + max(2, 5 + p.arm_a) - 1
        wx = x - 2 - (1 if p.dash else 0)
        c.rect(wx, wy, 2, 1, (24, 24, 30))
        c.px(wx + (1 if p.dir == "frente" else 0), wy, (90, 220, 200))
    head(c, p, skin)
    if p.dir == "frente":                                       # sombra do cabelo na testa e nariz
        c.rect(hx + 1, hy + 4, hw - 2, 1, shade(skin, -20))
        c.px(hx + hw // 2, hy + 7, shade(skin, -26))
    elif p.side:
        c.rect(hx + 5, hy + 4, 4, 1, shade(skin, -20))
    cacheado_degrade(c, p, hair_c)                             # cachos em cima, degradê nos lados
    hair_volume(c, p, hair_c)
    c.hd_details.append(lambda img: _cauanzera_hd(img, p, hair_c, jacket_l))
    glasses(c, p, frame=(150, 152, 164))
    if p.dir != "costas":
        mouth(c, p, skin)
        if p.dir == "frente" and not p.hurt:                   # canto da boca subindo: meio sorriso
            c.px(hx + 6, hy + 7, shade(skin, -40))
    return c


def albeguinio(p):
    """Albeguinio: cabelo curto castanho com topete, barba rala, terno claro com camiseta preta."""
    c = Canvas()
    skin, hair_c = (238, 198, 168), (118, 78, 48)
    stubble = shade(skin, -34)
    blazer, blazer_d, blazer_l = uni(p, (226, 212, 182)), uni(p, (184, 166, 132), "dark"), uni(p, (246, 238, 216), "light")
    tee, pants, shoes = (36, 34, 42), (218, 204, 172), (62, 44, 34)
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    legs(c, p, pants, shoes)
    far_arm(c, p, blazer, skin)
    torso(c, p, blazer)
    if p.dir == "frente":
        c.rect(x + 3, y, w - 6, h - 1, tee)                     # camiseta preta no meio do terno
        c.px(x + 3, y + 3, (226, 226, 226))                     # estampa
        c.px(x + 4, y + 4, (226, 226, 226))
        c.px(x + 2, y, blazer_l)                                # lapelas
        c.px(x + w - 3, y, blazer_l)
        c.px(x + 2, y + 1, blazer_d)
        c.px(x + w - 3, y + 1, blazer_d)
        c.px(x + 2, y + 5, blazer_d)                            # botão
    elif p.side:
        c.rect(x + w - 2, y, 1, h - 3, tee)
        c.px(x + w - 3, y + 1, blazer_l)
    else:
        c.rect(x + 1, y, w - 2, 1, blazer_d)
        c.rect(x + w // 2, y + 4, 1, h - 5, blazer_d)           # abertura do paletó
    arms(c, p, blazer, skin, cuff=blazer_d)
    head(c, p, skin)
    hair(c, p, hair_c)
    if p.dir != "costas":                                        # topete
        c.rect(hx + 2, hy - 1, 5, 1, hair_c)
        c.px(hx + 3, hy - 2, hair_c)
        c.px(hx + 4, hy - 1, shade(hair_c, 30))
        eyes(c, p)
        if p.dir == "frente":
            c.rect(hx + 1, hy + 8, hw - 2, 1, stubble)          # barba rala
            c.rect(hx + 2, hy + 9, hw - 4, 1, stubble)
            c.rect(hx + 3, hy + 7, 4, 1, stubble)
        else:
            c.rect(hx + 4, hy + 8, hw - 5, 1, stubble)
            c.rect(hx + 5, hy + 9, hw - 6, 1, stubble)
        mouth(c, p, skin)
    else:
        c.rect(hx, hy + 1, hw, 2, hair_c)
    return c


def borba(p):
    """Borba Jr: o cabeludinho e o mais forte da turma — corpo largo (ombros e braços grossos),
    cacheado castanho bem volumoso em "cogumelo" com franja, óculos de armação grossa e camisa
    preta de zíper com gola branca."""
    c = Canvas()
    skin, hair_c = (214, 164, 124), (78, 50, 34)
    polo, polo_d, polo_l = uni(p, (40, 40, 48)), uni(p, (24, 24, 30), "dark"), uni(p, (74, 74, 88), "light")
    trim, pants, shoes = (232, 232, 226), (32, 32, 40), (34, 34, 40)
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    legs(c, p, pants, shoes, wide=True)
    for fx, fy, fw in feet(p, wide=True):                     # tênis preto de sola branca
        c.rect(fx, fy + 2, fw, 1, trim)
        c.px(fx + 1, fy, (220, 220, 220))
    far_arm(c, p, polo, skin, thick=3)
    torso(c, p, polo)
    if p.dir == "frente":
        c.rect(x + 2, y, w - 4, 1, trim)                        # gola com friso branco
        c.rect(x + w // 2, y + 1, 1, h - 2, trim)               # zíper até embaixo
        c.px(x + w // 2 - 1, y + 1, trim)
        c.rect(x + 2, y + 3, 3, 1, polo_l)                      # peitoral
        c.rect(x + w - 5, y + 3, 3, 1, polo_l)
    else:
        c.rect(x + 1, y, w - 2, 1, trim)
    if not p.side:                                             # ombros largos
        for sx in (x - 1, x + w - 1):
            c.rect(sx, y, 2, 2, polo)
            c.px(sx + (0 if sx < x else 1), y, polo_l)
    arms(c, p, polo, skin, thick=3, cuff=trim)
    head(c, p, skin)
    curly_hair(c, p, hair_c, puff=3, wide=True, fringe=True)
    glasses(c, p, frame=(20, 16, 22), thick=True)
    if p.dir != "costas":
        mouth(c, p, skin)
    return c


METAL, METAL_L, METAL_D = (150, 160, 178), (206, 214, 228), (92, 100, 120)
EXO_GLOW, EXO_GLOW_L = (80, 170, 255), (210, 244, 255)


def borba_exo(p):
    """Borba Jr de exoesqueleto: placa no peito com a luz azul, ombreiras, cinta de metal,
    manoplas e caneleiras por cima da roupa de sempre (ou do uniforme)."""
    c = borba(p)
    x, y, w, h = p.torso
    if p.dir == "frente":
        c.rect(x + 1, y + 1, w - 2, h - 3, METAL)
        c.rect(x + 1, y + 1, w - 2, 1, METAL_L)
        c.rect(x + 1, y + h - 3, w - 2, 1, METAL_D)
        c.rect(x + w // 2 - 1, y + 3, 2, 2, EXO_GLOW)              # luz azul no peito
        c.px(x + w // 2 - 1, y + 3, EXO_GLOW_L)
        c.rect(x + 2, y + 6, 2, 1, METAL_D)
        c.rect(x + w - 4, y + 6, 2, 1, METAL_D)
    elif p.dir == "costas":
        c.rect(x + 1, y + 1, w - 2, h - 3, METAL)
        c.rect(x + 1, y + 1, w - 2, 1, METAL_L)
        for vx in (x + 3, x + w - 4):                              # saídas de vapor
            c.rect(vx, y + 2, 1, 4, METAL_D)
        c.rect(x + w // 2 - 1, y + 2, 2, 1, EXO_GLOW)
    else:
        c.rect(x, y + 1, w, h - 3, METAL)
        c.rect(x, y + 1, w, 1, METAL_L)
        c.rect(x + w - 2, y + 3, 2, 2, EXO_GLOW)
        c.px(x + w - 2, y + 3, EXO_GLOW_L)
    if p.side:                                                     # ombreira
        sx = x + w // 2 - 3
        c.rect(sx, y - 1, 5, 3, METAL)
        c.rect(sx, y - 1, 5, 1, METAL_L)
        c.rect(sx, y + 1, 5, 1, METAL_D)
    else:
        for sx in (x - 3, x + w - 1):
            c.rect(sx, y - 1, 4, 3, METAL)
            c.rect(sx, y - 1, 4, 1, METAL_L)
            c.rect(sx, y + 1, 4, 1, METAL_D)
    bx, by, bw, bh = p.belt                                        # cinta
    c.rect(bx - 1, by - 1, bw + 2, 2, METAL_D)
    if p.dir == "frente":
        c.px(bx + bw // 2, by - 1, EXO_GLOW)
    if c.hand is not None:                                         # manopla da mão da arma
        hx, hy = round(c.hand[0]), round(c.hand[1])
        c.rect(hx - 2, hy - 2, 4, 3, METAL)
        c.rect(hx - 2, hy - 2, 4, 1, METAL_L)
    if not p.side:                                                 # manopla da outra mão
        length = max(2, 5 + p.arm_a)
        c.rect(x - 3 - (1 if p.dash else 0), y + length - 1, 3, 3, METAL)
    for fx, fy, fw in feet(p, wide=True):                          # caneleiras
        c.rect(fx, fy - 3, fw, 2, METAL)
        c.px(fx, fy - 3, METAL_L)
    return c


# ── craques do futebol ────────────────────────

NUMBER = (244, 242, 236)            # número nas costas
DIGITS = {                          # algarismos 3x5
    "3": ("###", "..#", ".##", "..#", "###"),
    "4": ("#.#", "#.#", "###", "..#", "..#"),
    "5": ("###", "#..", "###", "..#", "###"),
    "6": ("###", "#..", "###", "#.#", "###"),
    "8": ("###", "#.#", "###", "#.#", "###"),
}


def digit(c, x, y, ch, color):
    for row, line in enumerate(DIGITS[ch]):
        for col, mark in enumerate(line):
            if mark == "#":
                c.px(x + col, y + row, color)


def soccer_legs(c, p, skin, sock, boots, wide=False):
    """Pernas de jogador: joelho de fora e meião até a chuteira."""
    top = 25 + p.bob
    if p.side:
        for off, lift, dark in ((p.stride, p.lift_a, True), (-p.stride, p.lift_b, False)):
            sk = shade(skin, -30) if dark else skin
            so = shade(sock, -30) if dark else sock
            bcol = shade(boots, -26) if dark else boots
            bottom = 30 - lift
            n = bottom - top
            for i in range(n):
                col = sk if i < n // 2 else so
                x = p.hip_x + round(off * (i + 1) / n)
                c.rect(x, top + i, 3, 1, col)
                c.px(x, top + i, shade(col, -20))
            fx = p.hip_x + off
            c.rect(fx, bottom, 4, 2, bcol)
            c.px(fx + 3, bottom, shade(bcol, 22))
            c.rect(fx, bottom + 2, 4, 1, shade(bcol, -34))
        return
    gap = 4 if wide else 2
    spread = 1 if p.dash else 0
    lx, rx = 12 - gap // 2 - 3 - spread, 12 + gap // 2 + spread
    for x, lift, dx in ((lx, p.lift_a, 0), (rx, p.lift_b, p.kick_dx)):
        bottom = 30 - lift
        mid = top + (bottom - top) // 2
        if dx:                                               # perna de lado (chute de costas)
            n = bottom - top
            for i in range(n):
                col = skin if top + i < mid else sock
                lx_ = x + round(dx * (i + 1) / n)
                c.rect(lx_, top + i, 3, 1, col)
                c.px(lx_ + 2, top + i, shade(col, -24))
            x += dx
        else:
            c.rect(x, top, 3, mid - top, skin)
            c.rect(x + 2, top, 1, mid - top, shade(skin, -24))
            c.rect(x, mid, 3, bottom - mid, sock)
            c.rect(x + 2, mid, 1, bottom - mid, shade(sock, -24))
            c.px(x, mid, shade(sock, 22))                      # dobra do meião
        if p.sole and dx == 0 and x == rx:
            sole(c, x, bottom, boots)
            continue
        c.rect(x, bottom, 3, 2, boots)
        c.px(x, bottom, shade(boots, 26))
        c.rect(x, bottom + 2, 3, 1, shade(boots, -38))


def footballer(c, p, skin, shirt, shirt_d, shirt_l, shorts, sock, boots, number, wide=False, stripes=None,
               gloves=None):
    """Corpo de jogador: chuteira, meião, calção e camisa (número nas costas, escudo no peito).
    ``gloves`` = cor das luvas de goleiro (sem luva, a mão fica na cor da pele)."""
    hand = gloves or skin
    x, y, w, h = p.torso
    soccer_legs(c, p, skin, sock, boots, wide)
    c.rect(x, y + h, w, 3, shorts)                               # calção
    c.rect(x, y + h + 2, w, 1, shade(shorts, -24))
    if not p.side:
        c.rect(x + w // 2, y + h + 1, 1, 2, shade(shorts, -30))  # entre as pernas
    far_arm(c, p, shirt, hand)
    torso(c, p, shirt)
    if stripes is not None and not p.side:
        for sx in range(x + 1, x + w - 1, 3):
            c.rect(sx, y + 1, 1, h - 2, stripes)
    elif stripes is not None:
        c.rect(x + w // 2, y + 1, 1, h - 2, stripes)
    c.rect(x, y + h - 1, w, 1, shirt_d)                          # barra da camisa
    if p.dir == "frente":
        c.rect(x + 2, y, w - 4, 1, shirt_l)                      # gola
        c.px(x + w // 2 - 1, y, shade(skin, -10))
        c.px(x + w // 2, y, shade(skin, -10))
        c.rect(x + 1, y + 2, 2, 2, shirt_l)                      # escudo
        c.px(x + 1, y + 2, NUMBER)
    elif p.dir == "costas":
        c.rect(x + 1, y, w - 2, 1, shirt_l)
        digit(c, x + (w - 3) // 2, y + 1, number, NUMBER)
    else:
        c.rect(x + 1, y, w - 2, 1, shirt_l)
    arms(c, p, shirt, hand, thick=3 if wide else 2, cuff=skin)  # manga curta


def faisca(p):
    """Faísca: baixinho driblador, cabelo ruivo espetado, bandana vermelha e sardas."""
    c = Canvas()
    skin, hair_c, band = (232, 182, 140), (214, 96, 52), (206, 44, 52)
    shirt, shirt_d, shirt_l = uni(p, (92, 176, 70)), uni(p, (52, 118, 44), "dark"), uni(p, (150, 214, 110), "light")
    hx, hy, hw, hh = p.head
    footballer(c, p, skin, shirt, shirt_d, shirt_l, (236, 234, 226), shirt_d, (236, 128, 40), "8")
    head(c, p, skin)
    hair(c, p, hair_c, style="spiky")
    eyes(c, p)
    mouth(c, p, skin)
    if p.dir == "frente":
        for fx in (hx + 1, hx + 2, hx + hw - 3, hx + hw - 2):  # sardas
            c.px(fx, hy + 7, shade(skin, -36))
    elif p.side:
        c.px(hx + hw - 4, hy + 7, shade(skin, -36))
        c.px(hx + hw - 5, hy + 8, shade(skin, -36))
    # bandana na testa, com o nó balançando atrás
    c.rect(hx, hy + 2, hw, 2, band)
    c.rect(hx, hy + 3, hw, 1, shade(band, -40))
    c.px(hx + 1, hy + 2, shade(band, 40))
    if p.side:
        back = 1 if p.dash else 0
        c.line(hx - 1, hy + 2, hx - 3 - back, hy + 3 + p.wave, band, 1)
        c.px(hx - 2 - back, hy + 4, shade(band, -30))
    elif p.dir == "costas":
        c.rect(hx + 4, hy + 4, 2, 2, band)
        c.px(hx + 3 + p.wave, hy + 6, band)
    return c


def trovao(p):
    """Trovão: grandão, cabeça raspada com um raio desenhado, sobrancelha grossa."""
    c = Canvas()
    skin, brow = (122, 78, 54), (52, 34, 28)
    shaved = (168, 120, 92)
    shirt, shirt_d, shirt_l = uni(p, (120, 72, 190)), uni(p, (78, 44, 132), "dark"), uni(p, (168, 124, 226), "light")
    hx, hy, hw, hh = p.head
    footballer(c, p, skin, shirt, shirt_d, shirt_l, (40, 36, 48), shirt_d, (240, 206, 60), "5", wide=True)
    head(c, p, skin)
    c.rect(hx + 1, hy, hw - 3, 1, shade(skin, 18))               # brilho da careca
    if p.dir == "costas":
        for bx, by in ((5, 1), (4, 2), (5, 2), (5, 3), (4, 4)):  # raio raspado na nuca
            c.px(hx + bx, hy + by, shaved)
    else:
        bolt = ((3, 1), (4, 1), (4, 2), (3, 2)) if p.dir == "frente" else ((1, 1), (2, 1), (2, 2), (1, 3))
        for bx, by in bolt:
            c.px(hx + bx, hy + by, shaved)
        eyes(c, p)
        mouth(c, p, skin)
        if p.dir == "frente":
            c.rect(hx + 1, hy + 4, 3, 1, brow)
            c.rect(hx + hw - 4, hy + 4, 3, 1, brow)
        else:
            c.rect(hx + hw - 5, hy + 4, 3, 1, brow)
            c.px(hx + 3, hy + 5, shade(skin, -24))               # orelha
    return c


def ginga(p):
    """Ginga: tranças presas num coque alto com miçangas amarelas."""
    c = Canvas()
    skin, hair_c, bead = (176, 116, 78), (40, 30, 34), (246, 206, 70)
    shirt, shirt_d, shirt_l = uni(p, (236, 132, 48)), uni(p, (186, 88, 30), "dark"), uni(p, (250, 180, 110), "light")
    hx, hy, hw, hh = p.head
    footballer(c, p, skin, shirt, shirt_d, shirt_l, (40, 52, 96), shirt, (240, 240, 236), "6")
    head(c, p, skin)
    hair(c, p, hair_c)
    # tranças: risquinhos no cabelo e o coque no alto
    if p.dir != "costas":
        for tx in range(hx + 1, hx + hw - 1, 2):
            c.px(tx, hy + 1, shade(hair_c, 30))
    else:
        for tx in range(hx + 1, hx + hw - 1, 2):
            c.rect(tx, hy + 1, 1, hh - 4, shade(hair_c, 26))
    bun = hx + hw // 2 - 2 - (1 if p.side else 0)
    sway = 1 if p.side and (p.wave < 0 or p.dash) else 0
    c.rect(bun - sway, hy - 3, 4, 3, hair_c)
    c.rect(bun + 1 - sway, hy - 4, 2, 1, hair_c)
    c.px(bun - sway, hy - 2, bead)
    c.px(bun + 3 - sway, hy - 3, bead)
    c.px(bun + 1 - sway, hy - 4, shade(bead, 30))
    if p.dir != "costas":
        eyes(c, p)
        mouth(c, p, skin)
    return c


def matador(p):
    """Matador: ruivo de bigodão, camisa listrada e munhequeira."""
    c = Canvas()
    skin, hair_c, stache = (240, 200, 170), (196, 98, 48), (170, 80, 40)
    shirt, shirt_d, shirt_l = uni(p, (196, 52, 52)), uni(p, (120, 30, 34), "dark"), uni(p, (232, 110, 100), "light")
    stripes = uni(p, (60, 36, 40), "dark")
    hx, hy, hw, hh = p.head
    footballer(c, p, skin, shirt, shirt_d, shirt_l, (36, 32, 40), shirt, (36, 30, 34), "3", stripes=stripes)
    head(c, p, skin)
    hair(c, p, hair_c)
    if p.dir == "frente":
        c.rect(hx + 1, hy + 3, 4, 1, hair_c)                     # repartido de lado
        eyes(c, p)
        c.rect(hx + 2, hy + 7, hw - 4, 1, stache)                # bigodão
        c.px(hx + 2, hy + 8, stache)
        c.px(hx + hw - 3, hy + 8, stache)
        if p.hurt:
            c.rect(hx + 4, hy + 8, 2, 1, shade(skin, -90))
    elif p.side:
        eyes(c, p)
        c.rect(hx + hw - 5, hy + 7, 4, 1, stache)
        c.px(hx + hw - 5, hy + 8, stache)
    return c


# ── criaturas da campanha ─────────────────────

def diabrete(p):
    """Diabinho vermelho que voa baixo: chifres, asas de morcego e rabo de ponta."""
    c = Canvas(24, 28)
    red, red_d, red_l = (204, 64, 58), (140, 36, 40), (240, 112, 92)
    wing, wing_d = (112, 40, 64), (74, 24, 44)
    horn, eye, dark = (236, 220, 180), (255, 214, 80), (40, 16, 22)
    flap = WALK_STRIDE[p.frame] if p.kind == "andar" else {"parado": (1, -1), "ataque": (2, -2, -2),
                                                             "dano": (-2,), "esquiva": (-2,)}[p.kind][p.frame]
    fly = p.float + (1 if p.hurt else 0)
    lean = p.head_dx
    hx, hy = 8 + lean, 6 + fly
    bx, by = 9 + p.torso_dx, 13 + fly

    def wing_poly(cx, side, front):
        tip_y = by - 2 - flap * 2
        pts = [(cx, by + 1), (cx + side * 7, tip_y), (cx + side * 8, tip_y + 3), (cx + side * 4, by + 5)]
        draw.polygon(c.surf, wing if front else wing_d, pts)
        draw.line(c.surf, wing_d if front else (50, 16, 30), (cx, by + 1), (cx + side * 7, tip_y))
        c.px(cx + side * 3, by + 3, shade(wing if front else wing_d, -20))

    def tail(x0, side):
        sway = p.wave
        for dx, dy in ((0, 0), (side, 1), (side * 2, 1 + sway), (side * 3, sway), (side * 3, -1 + sway)):
            c.px(x0 + dx, by + 6 + dy, red_d)
        c.rect(x0 + side * 3 - (1 if side < 0 else 0), by + 3 + sway, 2, 2, red_d)

    if p.side:
        wing_poly(bx + 1, -1, False)
        tail(bx, -1)
    elif p.dir == "frente":
        wing_poly(bx, -1, True)
        wing_poly(bx + 6, 1, True)
        tail(bx + 5, 1)
    # pernas curtas penduradas
    kick = 1 if p.kind == "andar" and p.frame % 4 in (1, 2) else 0
    if p.side:
        c.rect(bx + 1 - kick, by + 6, 2, 3, red_d)
        c.rect(bx + 3 + kick, by + 6, 2, 2, red_d)
    else:
        c.rect(bx, by + 6, 2, 3 - kick, red_d)
        c.rect(bx + 4, by + 6, 2, 2 + kick, red_d)
    # corpo
    w = 5 if p.side else 6
    c.rect(bx, by, w, 6, red)
    c.rect(bx, by, 1, 6, red_l)
    c.rect(bx + w - 1, by, 1, 6, red_d)
    if p.dir == "frente":
        c.rect(bx + 2, by + 2, 2, 3, red_l)                      # barriga
        claw = 1 if p.kind == "ataque" and p.frame else 0
        c.rect(bx - 1 - claw, by + 1, 1, 3 + claw, red_d)        # braços
        c.rect(bx + 6 + claw, by + 1, 1, 3 + claw, red_d)
        if claw:
            c.px(bx - 2, by + 4, horn)
            c.px(bx + 7, by + 4, horn)
    elif p.side:
        r = max(0, p.reach)
        c.rect(bx + 3, by + 1, 2 + r, 2, red_d)                  # braço na frente
        if r:
            c.px(bx + 5 + r - 1, by + 3, horn)                   # garras
    # cabeça
    c.rect(hx, hy, 8, 7, red)
    c.rect(hx, hy + 6, 8, 1, red_d)
    for cx, cy in ((hx, hy), (hx + 7, hy), (hx, hy + 6), (hx + 7, hy + 6)):
        c.erase(cx, cy)
    c.rect(hx + 1, hy, 5, 1, red_l)
    # chifres
    if p.side:
        c.rect(hx + 4, hy - 2, 2, 2, horn)
        c.px(hx + 6, hy - 3, horn)
        c.px(hx + 1, hy - 1, horn)
        c.px(hx - 1, hy + 2, red)                                # orelha
    else:
        c.rect(hx, hy - 2, 2, 2, horn)
        c.px(hx - 1, hy - 3, horn)
        c.rect(hx + 6, hy - 2, 2, 2, horn)
        c.px(hx + 8, hy - 3, horn)
        c.px(hx - 1, hy + 2, red)
        c.px(hx + 8, hy + 2, red)
    if p.dir == "frente":
        for ex in (hx + 1, hx + 5):
            if p.hurt:
                c.rect(ex, hy + 3, 2, 1, dark)
            else:
                c.rect(ex, hy + 3, 2, 1, eye)
                c.px(ex + (1 if ex < hx + 4 else 0), hy + 3, dark)
        c.rect(hx + 2, hy + 5, 4, 1, dark)                       # boca com presas
        c.px(hx + 2, hy + 5, horn)
        c.px(hx + 5, hy + 5, horn)
    elif p.side:
        c.rect(hx + 5, hy + 3, 2, 1, dark if p.hurt else eye)
        c.px(hx + 6, hy + 3, dark)
        c.rect(hx + 5, hy + 5, 3, 1, dark)
        c.px(hx + 6, hy + 5, horn)
    else:
        wing_poly(bx, -1, True)                                  # de costas as asas ficam na frente
        wing_poly(bx + 6, 1, True)
        tail(bx + 2, 1)
    c.hand = (bx + 3, by + 3)
    return c


def esqueleto(p):
    """Esqueleto arqueiro de capuz, com aljava nas costas e olhos acesos."""
    c = Canvas()
    bone, bone_d = (226, 220, 200), (162, 154, 136)
    cloth, cloth_d = (70, 52, 84), (44, 32, 56)
    socket, glow = (30, 22, 34), (255, 86, 70)
    quiver, feather = (110, 72, 44), (214, 64, 58)
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    if p.side:
        c.rect(x - 2, y - 1, 2, 8, quiver)                       # aljava nas costas
        c.px(x - 2, y - 2, feather)
        c.px(x - 1, y - 3, feather)
    legs(c, p, bone_d, (86, 70, 60))
    far_arm(c, p, bone, bone)
    # tronco: costelas por cima de um pano escuro
    c.rect(x, y, w, h, cloth_d)
    if p.dir != "costas":
        for k in range(3):
            c.rect(x + 1, y + 1 + k * 2, w - 2, 1, bone)
        if p.dir == "frente":
            c.rect(x + w // 2 - 1, y, 2, h, bone_d)               # esterno
    else:
        c.rect(x + w // 2 - 1, y, 2, h, bone)                     # coluna
        c.rect(x + 1, y - 2, 3, 9, quiver)                        # aljava
        c.px(x + 1, y - 3, feather)
        c.px(x + 3, y - 3, feather)
    c.rect(x, y + h - 1, w, 1, cloth)
    bx, by, bw, bh = p.belt
    c.rect(bx, by, bw, bh, cloth)
    c.rect(bx + 1, by + bh, bw - 2, 2, cloth_d)                   # tanga
    arms(c, p, bone, bone)
    # caveira
    head(c, p, bone, nose=False)
    c.rect(hx, hy + hh - 2, hw, 1, bone_d)
    lit = glow if not p.hurt else socket
    if p.dir == "frente":
        for ex in (hx + 1, hx + hw - 4):
            c.rect(ex, hy + 4, 3, 2, socket)
            c.px(ex + 1, hy + 4, lit)
        c.px(hx + hw // 2, hy + 6, socket)                       # nariz
        for tx in range(hx + 2, hx + hw - 2, 2):                 # dentes
            c.px(tx, hy + 8, socket)
    elif p.side:
        c.rect(hx + hw - 4, hy + 4, 3, 2, socket)
        c.px(hx + hw - 3, hy + 4, lit)
        c.px(hx + hw - 1, hy + 6, socket)
        for tx in range(hx + 5, hx + hw, 2):
            c.px(tx, hy + 8, socket)
    # capuz
    if p.dir == "costas":
        c.rect(hx - 1, hy - 1, hw + 2, hh - 1, cloth)
        c.rect(hx, hy - 1, hw - 2, 1, shade(cloth, 26))
        c.rect(hx + 2, hy + hh - 3, hw - 4, 2, cloth_d)
    elif p.dir == "frente":
        c.rect(hx - 1, hy - 1, hw + 2, 3, cloth)
        c.rect(hx, hy - 1, hw - 2, 1, shade(cloth, 26))
        c.rect(hx - 1, hy + 2, 1, 7, cloth)
        c.rect(hx + hw, hy + 2, 1, 7, cloth_d)
    else:
        c.rect(hx - 1, hy - 1, hw, 3, cloth)
        c.rect(hx - 1, hy + 2, 5, 7, cloth)
        c.rect(hx, hy - 1, hw - 3, 1, shade(cloth, 26))
        c.px(hx - 2 - (1 if p.wave < 0 else 0), hy + 3, cloth)
    return c


def golem(p):
    """Golem de pedra: ombros de rocha com musgo, punhos enormes e runas acesas.
    No ataque ergue os punhos acima da cabeça e martela o chão."""
    c = Canvas(36, 40)
    stone, stone_d, stone_l = (132, 122, 108), (88, 80, 72), (170, 160, 142)
    moss, moss_d = (88, 128, 62), (60, 92, 44)
    glow, glow_d = (255, 160, 64), (200, 92, 40)
    b = p.bob
    hurt = p.hurt
    if p.kind == "ataque":
        fist = ("cima", "meio", "chao")[p.frame]
    elif p.dash:
        fist = "meio"
    else:
        fist = None
    lit = (255, 236, 180) if fist == "chao" else glow

    def block(x, y, w, h, base=stone):
        c.rect(x, y, w, h, base)
        c.rect(x, y, w, 1, shade(base, 34))
        c.rect(x, y, 1, h, shade(base, 18))
        c.rect(x + w - 1, y, 1, h, shade(base, -34))
        c.rect(x, y + h - 1, w, 1, shade(base, -40))

    if p.side:
        stride = p.stride + (1 if p.stride > 0 else -1 if p.stride < 0 else 0)
        block(14 - stride, 30 + b - p.lift_a, 7, 8 + (0 if p.lift_a else 0), stone_d)   # perna de trás
        block(15 + stride, 30 + b - p.lift_b, 7, 8)
        swing = p.far_swing
        block(11 + swing, 20 + b, 6, 9, stone_d)                  # braço de trás
        lean = p.head_dx
        block(11 + p.torso_dx, 15 + b, 14, 16)                    # tronco
        c.rect(19 + p.torso_dx, 21 + b, 4, 1, glow_d)
        c.rect(21 + p.torso_dx, 22 + b, 1, 3, lit)
        block(14 + lean, 8 + b, 10, 9)                            # cabeça
        c.rect(21 + lean, 12 + b, 2, 1 if hurt else 2, lit)
        c.rect(14 + lean, 8 + b, 10, 2, moss)
        block(12 + p.torso_dx, 13 + b, 9, 8, stone_l)             # ombro
        c.rect(12 + p.torso_dx, 13 + b, 9, 2, moss)
        c.rect(14 + p.torso_dx, 12 + b, 3, 1, moss_d)
        if fist == "cima":
            c.line(16, 15 + b, 15, 7 + b, stone, 5)               # braço erguido atrás da cabeça
            block(12, 1 + b, 9, 7, stone_l)
            c.rect(14, 4 + b, 5, 1, stone_d)
        elif fist in ("meio", "chao"):
            reach = 3 if fist == "meio" else 4
            block(15 + reach, 19 + b, 6, 9)
            block(16 + reach, 27 + b + (3 if fist == "chao" else 0), 8, 7, stone_l)
            c.rect(18 + reach, 29 + b + (3 if fist == "chao" else 0), 4, 1, stone_d)
        else:
            s = -p.near_swing * 2
            block(15 + s, 21 + b, 6, 10)                          # braço da frente
            block(14 + s, 30 + b, 8, 7, stone_l)                  # punho
            c.rect(16 + s, 32 + b, 4, 1, stone_d)
        c.hand = (18, 33 + b)
        return c

    for x, lifted in ((10, p.lift_a), (20, p.lift_b)):
        block(x - (1 if p.dash and x < 15 else 0) + (1 if p.dash and x > 15 else 0),
              30 + b - lifted, 7, 8, stone_d)
    block(9, 15 + b, 18, 16)                                      # tronco
    if p.dir == "frente":
        # runas acesas no peito
        c.rect(15, 19 + b, 6, 1, glow_d)
        c.rect(17, 19 + b, 2, 6, lit)
        c.rect(14, 23 + b, 8, 1, glow_d)
        c.px(17, 21 + b, (255, 236, 180))
    else:
        c.rect(12, 18 + b, 12, 3, moss_d)
        c.rect(14, 21 + b, 8, 2, moss)
        c.px(16, 24 + b, moss_d)
    if fist == "cima":
        # os dois punhos juntos acima da cabeça
        for x0, x1 in ((5, 11), (26, 20)):
            c.line(x0, 15 + b, x1, 6 + b, stone_d, 5)
            c.line(x0, 15 + b, x1, 6 + b, stone, 4)
        block(10, 1 + b, 16, 7, stone_l)
        c.rect(17, 2 + b, 1, 5, stone_d)
        c.rect(12, 5 + b, 12, 1, stone_d)
    elif fist in ("meio", "chao"):
        drop = 3 if fist == "chao" else 0
        for x in (3, 27):
            block(x, 21 + b, 6, 11 + drop)
            block(x - 1, 31 + b + drop - (2 if drop else 0), 8, 7 - (1 if drop else 0), stone_l)
    else:
        for x, dy in ((3, p.arm_a), (27, p.arm_b)):
            block(x, 21 + b + dy, 6, 11)
            block(x - 1, 31 + b + dy, 8, 7, stone_l)
            c.rect(x + 1, 33 + b + dy, 4, 1, stone_d)
    block(13, 8 + b + (1 if hurt else 0), 10, 9)                  # cabeça encaixada nos ombros
    hb = b + (1 if hurt else 0)
    if p.dir == "frente":
        c.rect(15, 12 + hb, 2, 1 if hurt else 2, lit)
        c.rect(19, 12 + hb, 2, 1 if hurt else 2, lit)
        c.rect(16, 15 + hb, 4, 1, stone_d)
    c.rect(13, 8 + hb, 10, 2, moss)
    for x in (2, 25):                                             # ombros de rocha com musgo
        block(x, 13 + b, 9, 9, stone_l)
        c.rect(x, 13 + b, 9, 2, moss)
        c.rect(x + 2, 12 + b, 4, 1, moss_d)
        c.px(x + 3, 15 + b, moss_d)
    c.hand = (30, 33 + b)
    return c


def paredao(p):
    """Paredão: zagueiro grandão de cabelo black, faixa na testa e luvas de goleiro."""
    c = Canvas()
    skin, hair_c, band = (104, 66, 46), (26, 20, 24), (240, 238, 230)
    gloves = (196, 232, 72)
    shirt, shirt_d, shirt_l = uni(p, (44, 150, 128)), uni(p, (24, 98, 84), "dark"), uni(p, (110, 204, 180), "light")
    hx, hy, hw, hh = p.head
    footballer(c, p, skin, shirt, shirt_d, shirt_l, (30, 34, 44), shirt_d, (40, 40, 48), "4", wide=True,
               gloves=gloves)
    head(c, p, skin)
    curly_hair(c, p, hair_c, puff=2)
    c.rect(hx, hy + 2, hw, 1, band)                              # faixa na testa
    if p.dir != "costas":
        eyes(c, p)
        mouth(c, p, skin)
        if p.dir == "frente":
            c.rect(hx + 1, hy + 4, 3, 1, hair_c)                 # sobrancelha fechada
            c.rect(hx + hw - 4, hy + 4, 3, 1, hair_c)
        else:
            c.rect(hx + hw - 5, hy + 4, 3, 1, hair_c)
    return c


# ── Patrulha Cinza (capítulo 2, Lag Lobby) ─────
PATROL_VEST, PATROL_VEST_D, PATROL_VEST_L = (78, 82, 90), (50, 54, 60), (110, 116, 126)
PATROL_MASK = (28, 28, 32)
PATROL_LED, PATROL_LED_L = (255, 60, 52), (255, 190, 170)
LAG_CYAN = (64, 200, 230)
GRAFITE, GRAFITE_D, GRAFITE_L = (62, 66, 76), (36, 38, 46), (104, 110, 124)


def drone(p):
    """Drone da Patrulha: carcaça grafite com quatro hélices e o olho de LED vermelho
    (é ele que acende antes do rasante)."""
    c = Canvas(24, 22)
    fly = p.float + (1 if p.hurt else 0)
    spin = p.frame % 2 if p.kind == "andar" else 0
    tilt = 1 if p.dash or (p.kind == "ataque" and p.frame) else 0
    by = 8 + fly
    blade = (180, 186, 200)
    if p.side:
        # de lado: corpo comprido, duas hélices à vista
        for hx in (3, 15):
            c.rect(hx + 2, by - 3 - (1 if hx > 10 and tilt else 0), 2, 3, GRAFITE_D)       # haste
            w = 7 if (spin + hx) % 2 else 4
            c.rect(hx + 3 - w // 2, by - 4 - (1 if hx > 10 and tilt else 0), w, 1, blade)
        c.rect(3, by, 18, 6, GRAFITE)
        c.rect(3, by, 18, 1, GRAFITE_L)
        c.rect(3, by + 5, 18, 1, GRAFITE_D)
        c.rect(17, by + 1, 4, 3, PATROL_MASK)                       # olho
        c.rect(18, by + 2, 2, 1, PATROL_LED)
        c.px(19, by + 2, PATROL_LED_L)
        c.rect(6, by + 6, 2, 3, GRAFITE_D)                          # pé
        c.rect(15, by + 6, 2, 3, GRAFITE_D)
        c.rect(5, by + 2, 6, 1, LAG_CYAN if not p.hurt else GRAFITE_D)   # faixa (logo riscado)
        c.px(8, by + 1, PATROL_LED)
        c.px(7, by + 3, PATROL_LED)
        c.hand = (12, by + 3)
        return c
    for hx, hy in ((2, by - 3), (16, by - 3), (4, by + 7), (14, by + 7)):     # quatro hélices
        c.rect(hx + 2, hy, 2, 2, GRAFITE_D)
        w = 7 if (spin + hx) % 2 else 4
        c.rect(hx + 3 - w // 2, hy - 1, w, 1, blade)
    c.line(6, by, 9, by + 2, GRAFITE_D, 1)
    c.line(18, by, 15, by + 2, GRAFITE_D, 1)
    c.rect(7, by, 10, 7, GRAFITE)
    c.rect(7, by, 10, 1, GRAFITE_L)
    c.rect(7, by + 6, 10, 1, GRAFITE_D)
    if p.dir == "frente":
        c.rect(9, by + 2, 6, 3, PATROL_MASK)                        # olho de LED
        c.rect(10, by + 3, 4, 1, PATROL_LED if not p.hurt else (120, 30, 30))
        c.px(11, by + 3, PATROL_LED_L)
    else:
        c.rect(9, by + 2, 6, 2, GRAFITE_D)                          # bateria
        c.rect(10, by + 2, 2, 1, LAG_CYAN)
        c.px(13, by + 2, PATROL_LED)
    c.hand = (12, by + 4)
    return c


def patrol_arm_band(c, p):
    """Braçadeira com o logo da Lag Lobby riscado."""
    x, y, w, h = p.torso
    if p.side:
        bx = x + w // 2 - 1
        c.rect(bx, y + 2, 3, 2, LAG_CYAN)
        c.px(bx + 1, y + 2, PATROL_LED)
        c.px(bx + 2, y + 3, PATROL_LED)
    elif p.dir == "frente":
        c.rect(x - 2, y + 2, 2, 2, LAG_CYAN)
        c.px(x - 2, y + 3, PATROL_LED)


def miliciano(p):
    """Miliciano da Patrulha Cinza: colete tático cinza-chumbo, balaclava preta e o visor de LED
    vermelho no lugar dos olhos; na braçadeira o logo da Lag Lobby riscado."""
    c = Canvas()
    pants, boots = (46, 48, 54), (26, 26, 30)
    shirt = (60, 62, 68)
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    legs(c, p, pants, boots)
    far_arm(c, p, shirt, PATROL_MASK)
    torso(c, p, PATROL_VEST, belt=(36, 36, 40), buckle=(140, 140, 150))
    if p.dir == "frente":
        for k in range(2):                                         # bolsos do colete
            c.rect(x + 1 + k * (w - 4), y + 3, 2, 3, PATROL_VEST_D)
            c.px(x + 1 + k * (w - 4), y + 3, PATROL_VEST_L)
        c.rect(x + w // 2 - 1, y + 1, 2, 2, (30, 30, 34))          # rádio
        c.px(x + w // 2 - 1, y + 1, PATROL_LED)
    elif p.dir == "costas":
        c.rect(x + 1, y + 1, w - 2, 4, PATROL_VEST_D)              # placa das costas
        c.rect(x + 2, y + 2, w - 4, 1, (120, 120, 126))
    else:
        c.rect(x + 1, y + 2, 2, 3, PATROL_VEST_D)
    arms(c, p, shirt, PATROL_MASK)
    patrol_arm_band(c, p)
    head(c, p, PATROL_MASK, nose=False)                            # balaclava
    c.rect(hx, hy, hw, 1, (40, 40, 46))
    if p.dir == "frente":
        c.rect(hx + 1, hy + 4, hw - 2, 2, (16, 16, 20))           # visor
        lit = PATROL_LED if not p.hurt else (120, 30, 30)
        c.rect(hx + 2, hy + 4, hw - 4, 1, lit)
        c.px(hx + 3, hy + 4, PATROL_LED_L)
    elif p.side:
        c.rect(hx + hw - 5, hy + 4, 5, 2, (16, 16, 20))
        c.rect(hx + hw - 4, hy + 4, 4, 1, PATROL_LED if not p.hurt else (120, 30, 30))
    else:
        c.rect(hx + 1, hy + 4, hw - 2, 1, (16, 16, 20))           # tira do visor atrás
    return c


def torreta(p):
    """Torreta: tripé, base giratória e o cano duplo; a luz vermelha em cima acende antes do tiro.
    Não anda: as poses só mexem o cano (recuo no ataque, tremida no dano)."""
    c = Canvas(28, 30)
    shake = 1 if p.hurt else 0
    recoil = (0, 2, 1)[p.frame] if p.kind == "ataque" else 0
    # tripé
    for x0, x1 in ((14, 5), (14, 23), (14, 14)):
        c.line(x0, 20, x1, 28, GRAFITE_D, 2)
    c.rect(4, 28, 3, 1, GRAFITE_L)
    c.rect(22, 28, 3, 1, GRAFITE_L)
    # base
    c.rect(8 + shake, 16, 13, 5, GRAFITE_D)
    c.rect(8 + shake, 16, 13, 1, GRAFITE)
    # cabeça
    hx = 7 + shake
    c.rect(hx, 8, 15, 9, GRAFITE)
    c.rect(hx, 8, 15, 1, GRAFITE_L)
    c.rect(hx, 16, 15, 1, GRAFITE_D)
    c.rect(hx + 5, 5, 5, 3, GRAFITE_D)                              # luz em cima
    c.rect(hx + 6, 5, 3, 2, PATROL_LED)
    c.px(hx + 6, 5, PATROL_LED_L)
    if p.side:
        c.rect(hx + 14 - recoil, 10, 7, 2, (40, 42, 50))           # cano duplo para a frente
        c.rect(hx + 14 - recoil, 13, 7, 2, (40, 42, 50))
        c.rect(hx + 20 - recoil, 10, 1, 5, (90, 94, 104))
        c.rect(hx + 1, 11, 4, 3, LAG_CYAN)                         # logo riscado
        c.px(hx + 2, 12, PATROL_LED)
        c.hand = (hx + 20 - recoil, 12)
    elif p.dir == "frente":
        c.rect(hx + 3, 10, 3, 3 + recoil, (40, 42, 50))            # bocas dos canos (vindo para cá)
        c.rect(hx + 9, 10, 3, 3 + recoil, (40, 42, 50))
        c.px(hx + 4, 11, (14, 14, 18))
        c.px(hx + 10, 11, (14, 14, 18))
        c.rect(hx + 6, 14, 3, 1, PATROL_LED)
        c.hand = (hx + 7, 13)
    else:
        c.rect(hx + 3, 9, 9, 6, GRAFITE_D)                          # caixa de munição
        c.rect(hx + 4, 10, 7, 1, (180, 150, 50))
        c.hand = (hx + 7, 9)
    return c


def miliciano_exo(p):
    """Miliciano de Exo (elite): o miliciano dentro de uma armação de exoesqueleto cinza, com as
    juntas e o visor vermelhos, ombreiras grossas e punhos de metal."""
    c = Canvas(30, 38)
    base = miliciano(p)
    c.surf.blit(base.surf, (3, 2))
    b = p.bob
    frame_c, frame_d, frame_l = (120, 126, 140), (72, 76, 88), (170, 176, 190)
    joint = PATROL_LED
    if p.side:
        tx = 3 + 12 - 4 + p.torso_dx
        c.rect(tx - 1, 16 + b, 10, 9, frame_c)                     # placa do peito/costas
        c.rect(tx - 1, 16 + b, 10, 1, frame_l)
        c.rect(tx + 6, 18 + b, 2, 2, joint)
        c.rect(tx + 1, 13 + b, 7, 4, frame_l)                      # ombreira
        c.rect(tx + 1, 16 + b, 7, 1, frame_d)
        c.rect(tx - 3, 14 + b, 2, 12, frame_d)                     # coluna do exo nas costas
        for fx, fy, fw in feet(p):
            c.rect(fx + 3, fy + 2 - 3, fw, 2, frame_c)
        hx, hy = base.hand
        c.rect(round(hx) + 3 - 2, round(hy) + 2 - 2, 5, 4, frame_c)   # punho de metal
        c.rect(round(hx) + 3 - 2, round(hy) + 2 - 2, 5, 1, frame_l)
        c.hand = (hx + 3, hy + 2)
        return c
    tx = 3 + 8
    c.rect(tx - 1, 17 + b, 10, 7, frame_c)
    c.rect(tx - 1, 17 + b, 10, 1, frame_l)
    if p.dir == "frente":
        c.rect(tx + 3, 19 + b, 2, 2, joint)                        # núcleo aceso
        c.px(tx + 3, 19 + b, PATROL_LED_L)
    else:
        for vx in (tx + 1, tx + 6):                                # saídas de vapor
            c.rect(vx, 18 + b, 1, 4, frame_d)
    for sx in (tx - 5, tx + 9):                                    # ombreiras
        c.rect(sx, 14 + b, 6, 4, frame_l)
        c.rect(sx, 17 + b, 6, 1, frame_d)
        c.px(sx + 2, 15 + b, joint)
    for side, dy in ((tx - 5, p.arm_a), (tx + 10, p.arm_b + p.reach_dy)):     # punhos
        length = max(2, 5 + dy)
        c.rect(side, 17 + b + length + 1, 5, 4, frame_c)
        c.rect(side, 17 + b + length + 1, 5, 1, frame_l)
    for fx, fy, fw in feet(p):
        c.rect(fx + 3, fy + 2 - 3, fw, 2, frame_c)
        c.px(fx + 3, fy - 1, joint)
    hx, hy = base.hand
    c.hand = (hx + 3, hy + 2)
    return c


# ── Clínica Clepalovers (capítulo 3) ───────────
CLEPA, CLEPA_D, CLEPA_L = (255, 110, 190), (184, 56, 128), (255, 192, 226)
PORCELAIN, PORCELAIN_D = (240, 238, 236), (196, 192, 198)
GOLD, GOLD_D, GOLD_L = (226, 186, 92), (160, 120, 50), (252, 228, 150)
CACO, CACO_L = (170, 90, 230), (230, 190, 255)       # roxo do caco do fragmento


def _by(p, table, default=0):
    """Valor da pose atual numa tabela {tipo: número ou tupla por quadro}."""
    v = table.get(p.kind, default)
    return v[p.frame % len(v)] if isinstance(v, tuple) else v


def _pulse(p):
    """0..2: o quanto a luz de aviso está acesa (só no ataque)."""
    return (1, 2, 1)[p.frame] if p.kind == "ataque" else 0


def mascara_argila(p):
    """Máscara de Argila: gosma verde de máscara facial que pula, com duas rodelas de pepino no
    lugar dos olhos. Esmaga quando cai e espicha quando pula."""
    c = Canvas(24, 22)
    clay, clay_d, clay_l = (128, 168, 92), (84, 120, 60), (178, 212, 132)
    squash = _by(p, {"andar": (0, 1, 0, -1, 0, 1, 0, -1), "parado": (0, 1), "ataque": (1, -2, -1),
                     "dano": 2, "esquiva": 2})
    lift = WALK_LIFT[p.frame] * 2 if p.kind == "andar" else (0, 4, 2)[p.frame] if p.kind == "ataque" else 0
    w, h = 16 + squash * 2, 12 - squash * 2
    x, y = 12 - w // 2, 20 - h - lift
    c.rect(x + 2, y, w - 4, 1, clay_l)
    c.rect(x + 1, y + 1, w - 2, h - 1, clay)
    c.rect(x, y + 2, w, h - 3, clay)
    c.rect(x + 2, y + 1, w // 2, 1, clay_l)
    c.rect(x, y + h - 2, w, 1, clay_d)
    c.rect(x + 1, y + h - 1, w - 2, 1, clay_d)
    for dx in (2, w // 2, w - 4):                                 # pingos de argila
        c.px(x + dx, y + h, clay_d)
    if lift == 0:
        c.px(x + w // 2 + 2, y + h + 1, clay_d)

    def cucumber(cx, cy):
        draw.circle(c.surf, (66, 120, 50), (cx, cy), 3)
        draw.circle(c.surf, (196, 230, 150), (cx, cy), 2)
        if p.hurt:
            c.rect(cx - 2, cy, 5, 1, (40, 70, 30))
        else:
            c.px(cx, cy, (232, 246, 200))
            for sx, sy in ((cx - 1, cy - 1), (cx + 1, cy + 1), (cx + 1, cy - 1)):
                c.px(sx, sy, (120, 160, 80))

    ey = y + max(3, h // 2 - 1)
    if p.dir == "frente":
        cucumber(x + 4, ey)
        cucumber(x + w - 5, ey)
        c.rect(x + w // 2 - 1, ey + 3, 3, 1, clay_d)              # boquinha
    elif p.side:
        cucumber(x + w - 5, ey)
        c.px(x + w - 2, ey + 3, clay_d)
    else:
        c.px(x + 4, y + 3, clay_l)
        c.px(x + w - 6, y + 4, clay_l)
    c.hand = (12, y + h // 2)
    return c


def seringuinha(p):
    """Seringuinha: seringa de pé que pula no próprio êmbolo, com o "botox" rosa dentro.
    A agulha mira para a frente e brilha antes do dardo."""
    c = Canvas(18, 32)
    glass, glass_d = (226, 236, 244), (160, 176, 192)
    hop = WALK_LIFT[p.frame] * 2 if p.kind == "andar" else 0
    squish = 2 if p.kind == "andar" and p.frame in (0, 4) else 1 if p.kind == "dano" else 0
    top = 1 - hop + squish + (1 if p.kind == "ataque" and p.frame == 0 else 0)
    bx = 4
    # êmbolo (a "perna"): haste e o apoio no chão
    rod_top = top + 20
    c.rect(8, rod_top, 2, 28 - rod_top, (200, 204, 212))
    c.px(8, rod_top, (240, 242, 246))
    c.rect(5, 28, 8, 2, (150, 156, 168))
    c.rect(5, 28, 8, 1, (210, 214, 222))
    # corpo de vidro com o líquido rosa e a escala
    c.rect(bx, top + 8, 10, 13, glass)
    c.rect(bx, top + 8, 1, 13, (250, 252, 255))
    c.rect(bx + 9, top + 8, 1, 13, glass_d)
    c.rect(bx + 1, top + 12, 8, 8, CLEPA)
    c.rect(bx + 1, top + 12, 8, 1, CLEPA_L)
    c.rect(bx + 1, top + 19, 8, 1, CLEPA_D)
    for k in range(4):
        c.px(bx + 1, top + 10 + k * 3, glass_d)
    c.rect(bx - 2, top + 20, 14, 2, glass_d)                       # aba de segurar
    c.rect(bx - 2, top + 20, 14, 1, (236, 240, 246))
    # bico e agulha
    glow = _pulse(p)
    tip = (255, 240, 250) if glow == 2 else CLEPA_L if glow else (210, 214, 222)
    if p.side:
        c.rect(bx + 3, top + 5, 4, 3, glass_d)
        for k in range(6):
            c.px(bx + 7 + k, top + 5 - k // 2, (200, 204, 212))
        c.px(bx + 13, top + 2, tip)
        c.hand = (bx + 13, top + 3)
    else:
        c.rect(bx + 3, top + 5, 4, 3, glass_d)
        c.rect(bx + 4, top, 2, 5, (200, 204, 212))
        c.px(bx + 4, top, tip)
        c.hand = (bx + 5, top + 1)
    # carinha no vidro
    ey = top + 14
    dark = (60, 20, 44)
    if p.dir == "frente":
        for ex in (bx + 2, bx + 6):
            if p.hurt:
                c.rect(ex, ey + 1, 2, 1, dark)
            else:
                c.rect(ex, ey, 2, 2, dark)
                c.px(ex, ey, (255, 240, 250))
        c.rect(bx + 4, ey + 3, 2, 1, dark)
    elif p.side:
        c.rect(bx + 6, ey, 2, 2, dark if not p.hurt else CLEPA_D)
        c.px(bx + 6, ey, (255, 240, 250))
    return c


def rolinho_jade(p):
    """Rolinho de Jade: o rolo de pedra verde de massagem facial, com o cabo de metal pra cima
    como um rabo. Rola rápido em linha reta."""
    c = Canvas(26, 20)
    jade, jade_d, jade_l = (92, 178, 132), (52, 120, 88), (168, 228, 190)
    metal = (196, 200, 210)
    roll = p.frame % 4 if p.kind == "andar" else 0
    bump = 1 if p.kind == "andar" and p.frame % 2 else 0
    y = 9 - bump + (1 if p.hurt else 0)
    if p.side:
        cx, cy = 11, y + 4
        draw.circle(c.surf, jade_d, (cx, cy), 6)
        draw.circle(c.surf, jade, (cx, cy), 5)
        draw.circle(c.surf, jade_l, (cx - 1, cy - 1), 2)
        a = roll * math.pi / 2
        c.px(cx + round(math.cos(a) * 4), cy + round(math.sin(a) * 4), (230, 250, 236))
        c.rect(cx - 1, cy - 1, 2, 2, metal)                        # eixo
        c.line(cx, cy, cx - 7, cy - 6, metal, 2)                   # cabo pra trás
        c.rect(cx - 10, cy - 8, 4, 3, (236, 236, 240))
        c.rect(cx + 3, cy - 2, 2, 2, (30, 40, 34) if not p.hurt else jade_d)   # olho
        c.px(cx + 3, cy - 2, (240, 255, 246))
        c.hand = (cx + 5, cy)
        return c
    x0 = 5
    c.rect(x0, y, 16, 8, jade)
    c.rect(x0, y, 16, 1, jade_l)
    c.rect(x0, y + 7, 16, 1, jade_d)
    for k in range(4):                                             # veios do jade girando
        vx = x0 + 2 + (k * 4 + roll) % 15
        c.px(vx, y + 2 + k % 3, jade_l)
        c.px(vx, y + 5 - k % 2, jade_d)
    c.rect(x0 - 2, y + 2, 2, 4, metal)                             # tampas de metal
    c.rect(x0 + 16, y + 2, 2, 4, metal)
    c.line(x0 + 17, y + 2, x0 + 19, y - 6, metal, 1)               # cabo em U subindo
    c.line(x0 - 2, y + 2, x0 - 4, y - 6, metal, 1)
    c.rect(x0 - 4, y - 8, 24, 2, (236, 236, 240))
    if p.dir == "frente":
        for ex in (x0 + 4, x0 + 10):
            if p.hurt:
                c.rect(ex, y + 4, 2, 1, (30, 40, 34))
            else:
                c.rect(ex, y + 3, 2, 2, (30, 40, 34))
                c.px(ex, y + 3, (240, 255, 246))
    c.hand = (13, y + 4)
    return c


def toalha_fantasma(p):
    """Toalha Fantasma: toalha branca felpuda flutuando, com a toalhinha de turbante (listra rosa)
    na cabeça e a barra franjada balançando. Some no vapor do spa."""
    c = Canvas(24, 30)
    towel, towel_d, towel_l = (236, 234, 230), (186, 182, 182), (255, 255, 252)
    fly = p.float + (1 if p.hurt else 0)
    x, y = 5, 5 + fly
    w = 14
    # corpo (pano caído)
    c.rect(x + 1, y + 6, w - 2, 15, towel)
    c.rect(x, y + 8, w, 12, towel)
    c.rect(x, y + 8, 1, 12, towel_l)
    c.rect(x + w - 1, y + 8, 1, 12, towel_d)
    for k in range(3):                                             # dobras do pano
        c.rect(x + 3 + k * 4, y + 12, 1, 7, towel_d)
    # barra com franja balançando
    for k in range(w):
        dy = (k + p.wave + p.frame) % 3
        c.rect(x + k, y + 20, 1, 1 + dy, towel if k % 2 else towel_d)
    c.rect(x, y + 18, w, 1, CLEPA_L)
    # braços (pontas da toalha)
    reach = max(0, p.reach)
    if p.side:
        c.rect(x + w - 2, y + 11, 4 + reach, 3, towel)
        c.px(x + w + 1 + reach, y + 13, towel_d)
    else:
        c.rect(x - 2, y + 10 - (1 if p.kind == "ataque" else 0), 2, 6, towel)
        c.rect(x + w, y + 10 - (1 if p.kind == "ataque" else 0), 2, 6, towel)
    # cabeça com o turbante de toalhinha
    c.rect(x + 2, y + 1, w - 4, 8, towel)
    c.rect(x + 1, y - 1, w - 2, 4, CLEPA_L)
    c.rect(x + 2, y - 2, w - 5, 2, towel_l)
    c.rect(x + 1, y + 1, w - 2, 1, CLEPA)
    c.px(x + w - 3, y - 3, towel_l)
    eye = (40, 34, 50)
    if p.dir == "frente":
        for ex in (x + 4, x + w - 6):
            if p.hurt:
                c.rect(ex, y + 5, 2, 1, eye)
            else:
                c.rect(ex, y + 4, 2, 3, eye)
                c.px(ex, y + 4, (120, 110, 140))
        c.rect(x + 6, y + 8, 2, 2 if p.kind == "ataque" else 1, eye)
    elif p.side:
        c.rect(x + w - 5, y + 4, 2, 3, eye if not p.hurt else towel_d)
    c.surf.set_alpha(None)
    c.hand = (x + w // 2, y + 12)
    return c


def esteti_bot(p):
    """Esteti-bot: o aparelho de laser da cabine, num carrinho de rodinhas, com a tela rosa e o
    braço articulado. A ponteira acende antes do disparo."""
    c = Canvas(28, 34)
    body, body_d, body_l = (232, 230, 236), (176, 172, 184), (252, 252, 255)
    shake = 1 if p.hurt else 0
    recoil = (0, 2, 1)[p.frame] if p.kind == "ataque" else 0
    x = 6 + shake
    # rodinhas e base
    for wx in (x + 1, x + 12):
        c.rect(wx, 30, 3, 3, (60, 60, 70))
        c.px(wx + 1, 31, (150, 150, 160))
    c.rect(x, 27, 16, 3, body_d)
    # gabinete
    c.rect(x + 1, 13, 14, 15, body)
    c.rect(x + 1, 13, 14, 1, body_l)
    c.rect(x + 14, 13, 1, 15, body_d)
    c.rect(x + 3, 15, 10, 6, (40, 30, 48))                         # tela
    c.rect(x + 4, 16, 8, 4, CLEPA_D)
    c.px(x + 6, 17, CLEPA_L)
    c.px(x + 8, 17, CLEPA_L)
    c.rect(x + 6, 18, 3, 1, CLEPA_L)                                # coraçãozinho
    c.px(x + 7, 19, CLEPA_L)
    c.rect(x + 3, 23, 10, 1, CLEPA)                                 # faixa da marca
    c.px(x + 4, 25, (120, 230, 140))
    c.px(x + 6, 25, CLEPA)
    # braço articulado
    glow = _pulse(p)
    tip = (255, 250, 254) if glow == 2 else CLEPA_L if glow else CLEPA
    arm = (150, 154, 166)
    if p.side:
        c.line(x + 8, 13, x + 12, 6, arm, 2)
        c.line(x + 12, 6, x + 20 - recoil, 8, arm, 2)
        c.rect(x + 19 - recoil, 7, 3, 3, (90, 90, 100))
        c.px(x + 21 - recoil, 8, tip)
        c.hand = (x + 21 - recoil, 8)
    elif p.dir == "frente":
        c.line(x + 8, 13, x + 4, 6, arm, 2)
        c.line(x + 4, 6, x + 8, 3 + recoil, arm, 2)
        c.rect(x + 7, 2 + recoil, 4, 4, (90, 90, 100))
        c.rect(x + 8, 3 + recoil, 2, 2, tip)
        c.hand = (x + 9, 4 + recoil)
    else:
        c.line(x + 8, 13, x + 8, 5, arm, 2)
        c.rect(x + 7, 3, 4, 3, (90, 90, 100))
        c.rect(x + 2, 14, 12, 12, body_d)                          # traseira com as aberturas
        for k in range(4):
            c.rect(x + 4, 16 + k * 2, 8, 1, (130, 126, 140))
        c.hand = (x + 9, 4)
    return c


def cadeira(p):
    """Cadeira de Procedimento (elite): a cadeira reclinável estofada de rosa, de base hidráulica
    e rodinhas, com duas luzinhas no encosto de cabeça. No ataque ela deita e "puxa" o paciente."""
    c = Canvas(32, 32)
    seat, seat_d, seat_l = CLEPA, CLEPA_D, CLEPA_L
    metal, metal_d = (210, 212, 220), (140, 144, 156)
    roll = p.frame % 2 if p.kind == "andar" else 0
    shake = 1 if p.hurt else 0
    recline = (0, 3, 2)[p.frame] if p.kind == "ataque" else 0
    bx = 6 + shake
    # base: rodinhas, estrela e coluna
    for wx in (bx, bx + 9, bx + 18):
        c.rect(wx + roll, 29, 3, 3, (60, 60, 70))
    c.rect(bx + 1, 28, 19, 2, metal_d)
    c.rect(bx + 9, 21, 3, 7, metal)
    c.px(bx + 9, 21, (240, 240, 246))
    if p.side:
        # assento e encosto (deita para trás no ataque)
        c.rect(bx + 2, 17, 15, 4, seat)
        c.rect(bx + 2, 17, 15, 1, seat_l)
        c.rect(bx + 2, 20, 15, 1, seat_d)
        top = 4 + recline
        c.line(bx + 2, 18, bx + 1 - recline * 2, top, seat, 4)
        c.rect(bx - 1 - recline * 2, top - 3, 5, 4, seat_l)          # apoio de cabeça
        c.rect(bx + 16, 16, 6, 2, seat)                              # apoio dos pés
        c.line(bx + 21, 17, bx + 24, 23, seat_d, 2)
        c.rect(bx + 5, 14, 9, 2, metal)                              # braço da cadeira
        lit = (255, 240, 250) if p.kind == "ataque" else (255, 80, 150)
        c.px(bx + 1 - recline * 2, top - 2, lit if not p.hurt else seat_d)
        c.hand = (bx + 20, 16)
        return c
    # de frente/costas
    c.rect(bx + 1, 16, 19, 5, seat)
    c.rect(bx + 1, 16, 19, 1, seat_l)
    c.rect(bx + 1, 20, 19, 1, seat_d)
    top = 3 + recline
    c.rect(bx + 4, top + 4, 13, 13 - recline, seat)
    c.rect(bx + 4, top + 4, 13, 1, seat_l)
    c.rect(bx + 16, top + 4, 1, 13 - recline, seat_d)
    c.rect(bx + 6, top, 9, 4, seat_l)
    if p.dir == "frente":
        for k in range(3):                                           # botões do estofado
            c.px(bx + 7 + k * 3, top + 9, seat_d)
        lit = (255, 240, 250) if p.kind == "ataque" else (255, 70, 140)
        for ex in (bx + 7, bx + 12):
            if p.hurt:
                c.rect(ex, top + 2, 2, 1, seat_d)
            else:
                c.rect(ex, top + 1, 2, 2, (60, 20, 44))
                c.px(ex, top + 1, lit)
    else:
        c.rect(bx + 5, top + 6, 11, 9, seat_d)
    reach = max(0, p.reach)
    for ax in (bx - 1 - reach, bx + 19 + reach):                     # braços (apoios)
        c.rect(ax, 13, 3, 6, metal)
        c.rect(ax, 13, 3, 1, (240, 240, 246))
    c.hand = (bx + 21 + reach, 15)
    return c


def espelho_vivo(p):
    """Espelho Vivo (elite): espelho oval de pé com moldura dourada. O reflexo dentro pisca rosa
    antes de soltar a cópia de um herói; levando dano, o vidro racha."""
    c = Canvas(26, 36)
    glow = _pulse(p)
    shake = 1 if p.hurt else 0
    cx = 13 + shake
    # pé
    c.rect(cx - 6, 32, 12, 2, GOLD_D)
    c.rect(cx - 1, 26, 3, 6, GOLD)
    c.line(cx - 5, 33, cx - 1, 29, GOLD_D, 1)
    c.line(cx + 5, 33, cx + 1, 29, GOLD_D, 1)
    # moldura e vidro
    w = 18 if not p.side else 10
    rect = pygame.Rect(cx - w // 2, 2, w, 25)
    draw.ellipse(c.surf, GOLD_D, rect.inflate(2, 2))
    draw.ellipse(c.surf, GOLD, rect)
    inner = rect.inflate(-4, -4)
    if p.dir == "costas":
        draw.ellipse(c.surf, (120, 90, 60), inner)            # costas de madeira
        c.rect(inner.centerx - 1, inner.y + 3, 2, inner.h - 6, (90, 66, 44))
    else:
        glass = (200, 214, 230) if not glow else (255, 170, 220) if glow == 1 else (255, 220, 240)
        draw.ellipse(c.surf, glass, inner)
        draw.ellipse(c.surf, (150, 166, 190) if not glow else CLEPA, inner.inflate(-4, -6))
        c.line(inner.x + 3, inner.y + 5, inner.x + 6, inner.y + 2, (250, 252, 255), 1)    # reflexo
        c.line(inner.x + 3, inner.y + 9, inner.x + 8, inner.y + 4, (236, 242, 250), 1)
        if p.dir == "frente" or p.side:                              # o olhar dentro do espelho
            ey = inner.centery
            for ex in ((inner.centerx - 3, inner.centerx + 2) if not p.side else (inner.centerx,)):
                c.rect(ex, ey, 2, 1, (60, 20, 60) if not glow else (255, 255, 255))
        if p.hurt:                                                   # rachadura
            c.line(inner.centerx, inner.y + 3, inner.centerx - 3, inner.centery, (90, 96, 110), 1)
            c.line(inner.centerx - 3, inner.centery, inner.centerx + 2, inner.bottom - 4, (90, 96, 110), 1)
    c.px(cx, 1, GOLD_L)                                               # enfeite em cima
    c.rect(cx - 1, 0, 3, 2, GOLD)
    c.hand = (cx, 14)
    return c


def grampeador(p):
    """Grampeador Vivo: o grampeador da mesa do administrativo, que abre a boca (cheia de grampos)
    e cospe rajadas. Depois de 3 rajadas fica de boca aberta, recarregando."""
    c = Canvas(24, 18)
    top, top_d, top_l = (52, 50, 60), (30, 28, 36), (96, 94, 110)
    base = (40, 38, 46)
    hop = WALK_LIFT[p.frame] if p.kind == "andar" else 0
    gape = _by(p, {"ataque": (2, 4, 3), "dano": 1})
    y = 9 - hop
    if p.side:
        c.rect(3, y + 5, 18, 3, base)                               # base
        c.rect(3, y + 7, 18, 1, (20, 20, 26))
        c.rect(3, y - gape + 1, 4, gape + 4, top_d)                 # dobradiça atrás
        for k in range(16):                                         # parte de cima abrindo
            yy = y + 1 - round(gape * (k / 15))
            c.rect(4 + k, yy, 1, 3, top if k % 5 else top_l)
        c.rect(5, y + 1 - gape, 14, 1, top_l)
        if gape:
            for k in range(3):                                      # grampos
                c.rect(15 + k, y + 3, 1, 2, (220, 224, 232))
            c.rect(18, y + 4 - gape // 2, 2, 1, CLEPA)              # língua rosa
        c.rect(15, y - gape + 1, 2, 2, (250, 250, 250))             # olho
        c.px(16, y - gape + 2, (20, 20, 26) if not p.hurt else top)
        c.hand = (20, y + 3)
        return c
    c.rect(4, y + 5, 16, 3, base)
    c.rect(4, y + 7, 16, 1, (20, 20, 26))
    c.rect(5, y - gape, 14, 5, top)
    c.rect(5, y - gape, 14, 1, top_l)
    c.rect(5, y + 4 - gape, 14, 1, top_d)
    if p.dir == "frente":
        if gape:
            c.rect(6, y + 5 - gape, 12, gape, (24, 18, 26))         # boca aberta
            for k in range(5):
                c.px(7 + k * 2, y + 5 - gape, (220, 224, 232))
        for ex in (8, 14):
            if p.hurt:
                c.rect(ex, y + 1 - gape, 2, 1, (250, 250, 250))
            else:
                c.rect(ex, y - gape, 2, 2, (250, 250, 250))
                c.px(ex + 1, y + 1 - gape, (20, 20, 26))
        c.rect(10, y + 2 - gape, 4, 1, CLEPA)                       # etiqueta rosa da clínica
    c.hand = (12, y + 4)
    return c


def maquina(p):
    """Máquina corrompida (objetivo do Corredor dos Consultórios): o aparelho de estética alto, de
    tela rosa, com o caco roxo rachando a lateral e as mangueiras. Enquanto está ligada, solta
    monstros; no ataque as luzes piscam forte."""
    c = Canvas(30, 38)
    body, body_d, body_l = (234, 232, 238), (178, 174, 188), (252, 252, 255)
    glow = _pulse(p)
    shake = 1 if p.hurt else 0
    x = 7 + shake
    c.rect(x - 1, 34, 18, 3, body_d)
    for wx in (x, x + 13):
        c.rect(wx, 36, 3, 2, (60, 60, 70))
    c.rect(x, 6, 16, 28, body)
    c.rect(x, 6, 16, 1, body_l)
    c.rect(x + 15, 6, 1, 28, body_d)
    c.rect(x, 33, 16, 1, body_d)
    c.rect(x + 2, 2, 12, 5, body_d)                                 # tampa de cima
    c.rect(x + 2, 2, 12, 1, body_l)
    if p.dir != "costas":
        c.rect(x + 2, 9, 12, 8, (34, 26, 40))                        # tela
        c.rect(x + 3, 10, 10, 6, CLEPA_D if not glow else CLEPA)
        for k in range(5):                                           # gráfico subindo
            c.px(x + 4 + k * 2, 14 - (k * 3 + p.frame) % 4, CLEPA_L)
        c.rect(x + 2, 19, 12, 1, CLEPA)
        for k in range(3):                                           # botões
            c.rect(x + 3 + k * 4, 21, 2, 2, ((120, 230, 140), CLEPA, (255, 210, 90))[k])
        # caco roxo rachando a lateral
        lit = CACO_L if glow else CACO
        c.line(x + 12, 24, x + 14, 31, lit, 1)
        c.line(x + 13, 27, x + 10, 30, lit, 1)
        c.rect(x + 11, 25, 3, 3, lit)
    else:
        for k in range(6):
            c.rect(x + 3, 9 + k * 3, 10, 1, body_d)
    # mangueiras saindo dos lados
    hose = (200, 200, 210)
    c.line(x - 1, 22, x - 5, 30, hose, 2)
    c.rect(x - 7, 30, 4, 3, CLEPA_D)
    if not p.side:
        c.line(x + 16, 22, x + 20, 30, hose, 2)
        c.rect(x + 19, 30, 4, 3, CLEPA_D)
    if p.hurt:
        c.px(x + 4, 4, (255, 240, 120))
        c.px(x + 9, 1, (255, 200, 80))
    c.hand = (x + 8, 12)
    return c


def cabo(p):
    """Cabo da máquina (luta do chefe): tomada grossa presa no chão, com o cabo roxo pulsando.
    Cortar os três tira o brilho da Harmonização."""
    c = Canvas(22, 22)
    glow = _pulse(p) or (1 if p.kind == "andar" and p.frame % 4 < 2 else 0)
    shake = 1 if p.hurt else 0
    x = 4 + shake
    c.rect(x, 12, 14, 8, (60, 58, 70))
    c.rect(x, 12, 14, 1, (110, 108, 124))
    c.rect(x + 2, 14, 10, 4, (230, 230, 236))
    c.rect(x + 4, 15, 2, 2, (40, 40, 48))
    c.rect(x + 8, 15, 2, 2, (40, 40, 48))
    lit = CACO_L if glow else CACO
    c.line(x + 7, 12, x + 7, 4, lit, 3)
    c.line(x + 7, 4, x + 1, 0, lit, 3)
    c.px(x + 8, 7, (255, 255, 255) if glow else CACO_L)
    c.hand = (x + 7, 10)
    return c


def daiwone(p):
    """Daiwone: a influenciadora parceira da clínica, bem pequenininha (menor que a diabrete).
    O que marca ela é o celular sempre na mão e o ring light; de óculos escuros na cabeça e
    conjunto de moletom rosa. No ataque ela levanta o celular para mandar mensagem."""
    c = Canvas(20, 28)
    skin = (236, 196, 170)
    hair_c, hair_d = (110, 70, 46), (78, 48, 32)
    suit, suit_d, suit_l = (250, 160, 206), (206, 102, 160), (255, 214, 236)
    phone, screen = (34, 30, 40), (150, 220, 255)
    walk = p.kind == "andar"
    bob = WALK_BOB[p.frame] if walk else (0, 1)[p.frame] if p.kind == "parado" else 1 if p.hurt else 0
    step = WALK_STRIDE[p.frame] if walk else 0
    hx, hy = 5, 3 + bob
    tx, ty = 7, 14 + bob
    # pernas e tênis
    if p.side:
        for off, col in ((step, suit_d), (-step, suit)):
            c.rect(9 + off // 2, ty + 6, 2, 4 - bob, col)
            c.rect(9 + off // 2, 25, 3, 2, (250, 250, 250))
    else:
        for lx, lift in ((7, 1 if step > 0 else 0), (11, 1 if step < 0 else 0)):
            c.rect(lx, ty + 6, 2, 5 - bob - lift, suit_d)
            c.rect(lx, 25 - lift, 3, 2, (250, 250, 250))
    # moletom
    c.rect(tx, ty, 7, 7, suit)
    c.rect(tx, ty, 7, 1, suit_l)
    c.rect(tx, ty + 6, 7, 1, suit_d)
    if p.dir == "frente":
        c.rect(tx + 3, ty + 1, 1, 5, suit_l)                          # zíper
    # braços: um com o celular
    up = p.kind == "ataque"
    if p.side:
        if up:
            c.line(tx + 4, ty + 1, tx + 8, ty - 4, suit, 2)
            c.rect(tx + 8, ty - 8, 3, 5, phone)
            c.rect(tx + 9, ty - 7, 1, 3, screen)
            c.hand = (tx + 9, ty - 6)
        else:
            c.line(tx + 4, ty + 1, tx + 7, ty + 4, suit, 2)
            c.rect(tx + 7, ty + 1, 3, 5, phone)
            c.px(tx + 8, ty + 2, screen)
            c.hand = (tx + 8, ty + 3)
    else:
        c.rect(tx - 2, ty + 1, 2, 5, suit)
        c.rect(tx - 2, ty + 6, 2, 1, skin)
        if up:
            c.rect(tx + 7, ty - 3, 2, 5, suit)
            c.rect(tx + 7, ty - 8, 3, 5, phone)
            c.rect(tx + 8, ty - 7, 1, 3, screen if p.dir == "costas" else phone)
            # ring light atrás do celular
            draw.circle(c.surf, (255, 250, 236), (tx + 9, ty - 6), 4, 1)
            c.hand = (tx + 8, ty - 6)
        else:
            c.rect(tx + 7, ty + 1, 2, 4, suit)
            c.rect(tx + 7, ty + 4, 3, 4, phone)
            c.px(tx + 8, ty + 5, screen if p.dir == "frente" else phone)
            c.hand = (tx + 8, ty + 6)
    # cabeça
    c.rect(hx, hy, 10, 10, skin)
    for cx, cy in ((hx, hy), (hx + 9, hy), (hx, hy + 9), (hx + 9, hy + 9)):
        c.erase(cx, cy)
    # cabelo comprido e coque alto
    if p.dir == "costas":
        c.rect(hx, hy, 10, 10, hair_c)
        c.rect(hx + 1, hy + 9, 8, 4, hair_c)
        c.rect(hx + 3, hy - 3, 4, 3, hair_d)
    else:
        c.rect(hx, hy, 10, 3, hair_c)
        c.rect(hx + 3, hy - 3, 4, 3, hair_d)                          # coque
        c.rect(hx + 4, hy - 3, 2, 1, hair_c)
        if p.side:
            c.rect(hx, hy, 4, 10, hair_c)
            c.rect(hx + 1, hy + 10, 3, 3, hair_c)
        else:
            c.rect(hx - 1, hy + 2, 2, 9, hair_c)
            c.rect(hx + 9, hy + 2, 2, 9, hair_c)
        # óculos escuros em cima da cabeça
        c.rect(hx + 2, hy + 1, 6, 1, (30, 26, 34))
        c.px(hx + 2, hy + 1, (120, 110, 140))
        dark = (40, 28, 40)
        if p.dir == "frente":
            for ex in (hx + 2, hx + 6):
                if p.hurt:
                    c.rect(ex, hy + 6, 2, 1, dark)
                else:
                    c.rect(ex, hy + 5, 2, 2, dark)
                    c.px(ex, hy + 5, (255, 255, 255))
            c.px(hx + 1, hy + 7, (246, 150, 170))
            c.px(hx + 8, hy + 7, (246, 150, 170))
            c.rect(hx + 4, hy + 8, 2, 1, (200, 90, 120))
        else:
            c.rect(hx + 7, hy + 5, 2, 2, dark)
            c.px(hx + 7, hy + 5, (255, 255, 255))
            c.px(hx + 6, hy + 8, (200, 90, 120))
    return c


def albeguinio_adm(p):
    """Albeguinio do administrativo da Clepalovers (o chefe do capítulo 3 e o Albeguinio
    Corrompido do duelo): camisa social lilás com gravata rosa, crachá da clínica no peito, calça
    cinza-chumbo e o caco roxo brilhando no bolso."""
    c = Canvas()
    skin, hair_c = (238, 198, 168), (118, 78, 48)
    stubble = shade(skin, -34)
    shirt, shirt_d, shirt_l = uni(p, (206, 190, 236)), uni(p, (160, 140, 200), "dark"), uni(p, (232, 222, 250), "light")
    tie, pants, shoes = CLEPA_D, (70, 70, 82), (40, 30, 30)
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    legs(c, p, pants, shoes)
    far_arm(c, p, shirt, skin)
    torso(c, p, shirt, belt=(40, 36, 44), buckle=GOLD)
    if p.dir == "frente":
        c.rect(x + w // 2 - 1, y, 2, 1, shirt_l)                    # colarinho
        c.rect(x + w // 2 - 1, y + 1, 2, h - 2, tie)                # gravata
        c.px(x + w // 2 - 1, y + 1, CLEPA)
        c.rect(x + 1, y + 2, 2, 3, (250, 250, 250))                 # crachá
        c.px(x + 1, y + 2, CLEPA)
        c.px(x + 2, y + 4, (40, 40, 48))
        c.px(x + w - 2, y + 2, CACO_L)                              # caco no bolso
        c.px(x + w - 3, y + 3, CACO)
    elif p.side:
        c.rect(x + w - 2, y + 1, 1, h - 3, tie)
        c.px(x + 1, y + 2, (250, 250, 250))
    else:
        c.rect(x + 1, y, w - 2, 1, shirt_d)
    arms(c, p, shirt, skin, cuff=shirt_l)
    head(c, p, skin)
    hair(c, p, hair_c)
    if p.dir != "costas":
        c.rect(hx + 2, hy - 1, 5, 1, hair_c)                         # topete
        c.px(hx + 3, hy - 2, hair_c)
        c.px(hx + 4, hy - 1, shade(hair_c, 30))
        eyes(c, p)
        if p.dir == "frente":
            c.rect(hx + 1, hy + 8, hw - 2, 1, stubble)
            c.rect(hx + 2, hy + 9, hw - 4, 1, stubble)
            c.rect(hx + 3, hy + 7, 4, 1, stubble)
        else:
            c.rect(hx + 4, hy + 8, hw - 5, 1, stubble)
            c.rect(hx + 5, hy + 9, hw - 6, 1, stubble)
        mouth(c, p, skin)
    else:
        c.rect(hx, hy + 1, hw, 2, hair_c)
    return c


# ── Mansão do Carimbo (capítulo 4): os objetos do órgão que a IARA ligou ──
IARA, IARA_D, IARA_L = (60, 230, 255), (20, 130, 170), (200, 250, 255)   # ciano elétrico da IA
MANILA, MANILA_D, MANILA_L = (226, 192, 120), (170, 134, 70), (246, 222, 166)   # pasta de processo
STEEL, STEEL_D, STEEL_L = (150, 158, 170), (96, 102, 116), (200, 206, 216)
PAPER, PAPER_D = (244, 242, 234), (196, 194, 186)
INK_RED = (210, 44, 50)


def _iara_eyes(c, x, y, p, gap=4, color=None):
    """Dois olhinhos de LED ciano (a marca de quem a IARA controla); levando dano viram traço."""
    color = color or (IARA_L if p.kind == "ataque" else IARA)
    for ex in (x, x + gap):
        if p.hurt:
            c.rect(ex, y + 1, 2, 1, IARA_D)
        else:
            c.rect(ex, y, 2, 2, color)


def _processo(p, small=False):
    """Processo Ambulante: pasta de processo parda com perninhas, folhas saindo, elástico vermelho
    e a etiqueta com o número. No ataque a capa abre e morde (as folhas viram dentes)."""
    s = 1 if not small else 0
    c = Canvas(20 if not small else 14, 20 if not small else 15)
    fw, fh = (14, 11) if not small else (10, 8)
    hop = WALK_LIFT[p.frame] if p.kind == "andar" else 0
    bite = (0, 3, 1)[p.frame] if p.kind == "ataque" else 0
    shake = 1 if p.hurt else 0
    x = (c.w - fw) // 2 + shake
    y = c.h - fh - 4 - hop
    # perninhas (pauzinhos pretos com sapatinho)
    step = WALK_STRIDE[p.frame] if p.kind == "andar" else 0
    for k, lx in enumerate((x + 3, x + fw - 4)):
        dx = step // 2 if k == 0 else -step // 2
        c.rect(lx + dx, y + fh, 1, 3 + hop, (40, 36, 44))
        c.rect(lx + dx - (1 if p.side else 0), y + fh + 3 + hop, 2, 1, (40, 36, 44))
    if p.side:
        # de lado: lombada fina e a capa abrindo para a frente
        c.rect(x + 3, y + 1, 6, fh - 1, MANILA)
        c.rect(x + 3, y + 1, 6, 1, MANILA_L)
        c.rect(x + 9, y + 2, 1, fh - 3, PAPER)
        c.line(x + 9, y + fh - 1, x + 9 + bite * 2, y + fh - 3 - bite, MANILA_D, 1)
        if bite:
            for k in range(3):
                c.px(x + 10 + k, y + fh - 3 - k, PAPER)
        c.rect(x + 3, y + fh // 2, 6, 1, INK_RED)                       # elástico
        _iara_eyes(c, x + 6, y + 3, p, gap=0) if not small else c.px(x + 7, y + 3, IARA)
        c.hand = (x + 10, y + fh // 2)
        return c
    # de frente: a capa da pasta com a aba de cima e as folhas aparecendo
    c.rect(x + 1, y - 1 - bite, fw - 2, 2, PAPER)                         # folhas saindo
    c.rect(x + 3, y - 2 - bite, 4, 1, PAPER_D)
    c.rect(x, y, fw, fh, MANILA)
    c.rect(x, y, fw, 1, MANILA_L)
    c.rect(x, y + fh - 1, fw, 1, MANILA_D)
    c.rect(x + fw - 1, y, 1, fh, MANILA_D)
    if bite:                                                              # boca: a capa abre e mostra as folhas
        c.rect(x + 1, y + fh - 3 - bite, fw - 2, bite + 1, (60, 40, 30))
        for k in range(x + 2, x + fw - 2, 2):
            c.px(k, y + fh - 3 - bite, PAPER)
            c.px(k + 1, y + fh - 2, PAPER)
    c.rect(x, y + fh // 2 + s, fw, 1, INK_RED)                            # elástico vermelho
    if p.dir == "frente":
        lw = 6 if not small else 4
        c.rect(x + (fw - lw) // 2, y + 2, lw, 3 + s, PAPER)               # etiqueta com o número
        c.rect(x + (fw - lw) // 2 + 1, y + 4 + s, lw - 2, 1, (60, 60, 80))
        _iara_eyes(c, x + (fw - lw) // 2, y + 2, p, gap=lw - 2)
    else:
        c.rect(x + 2, y + 3, fw - 4, 1, MANILA_D)
    c.hand = (x + fw // 2, y + fh // 2)
    return c


def processo(p):
    return _processo(p)


def apenso(p):
    """Apenso: o processinho que sai de dentro do Processo Ambulante quando ele cai."""
    return _processo(p, small=True)


def carimbador(p):
    """Carimbo Indeferidor: carimbo de mesa gigante com cabo de madeira, corpo preto e a borracha
    vermelha de INDEFERIDO. No ataque ele pula alto e desce de borracha no chão."""
    c = Canvas(22, 32)
    wood, wood_d, wood_l = (150, 96, 54), (100, 60, 30), (196, 140, 86)
    body, body_d = (46, 44, 54), (28, 26, 34)
    lift = (0, 6, 0)[p.frame] if p.kind == "ataque" else WALK_LIFT[p.frame] * 2 if p.kind == "andar" else 0
    squash = 2 if (p.kind == "ataque" and p.frame == 2) or (p.kind == "andar" and p.frame in (0, 4)) else 0
    shake = 1 if p.hurt else 0
    cx = 11 + shake
    base = 29 - lift
    # borracha vermelha embaixo
    c.rect(cx - 8 - squash // 2, base - 3, 16 + squash, 3, INK_RED)
    c.rect(cx - 8 - squash // 2, base - 1, 16 + squash, 1, shade(INK_RED, -50))
    # corpo
    top = base - 12 + squash
    c.rect(cx - 7, top, 14, base - 3 - top, body)
    c.rect(cx - 7, top, 14, 1, (90, 88, 100))
    c.rect(cx + 6, top, 1, base - 3 - top, body_d)
    # cabo de madeira com a bola em cima
    c.rect(cx - 2, top - 6, 4, 6, wood)
    c.rect(cx - 2, top - 6, 1, 6, wood_l)
    c.rect(cx - 4, top - 11, 8, 6, wood)
    c.rect(cx - 3, top - 12, 6, 1, wood_l)
    c.rect(cx - 4, top - 6, 8, 1, wood_d)
    c.px(cx - 2, top - 10, wood_l)
    if p.dir != "costas":
        if p.side:
            _iara_eyes(c, cx + 2, top + 3, p, gap=0)
            c.rect(cx + 1, top + 7, 4, 1, INK_RED)
        else:
            _iara_eyes(c, cx - 4, top + 3, p, gap=6)
            c.rect(cx - 2, top + 7, 4, 1, INK_RED)                         # boquinha vermelha de tinta
    else:
        c.rect(cx - 5, top + 3, 10, 1, body_d)
    if lift and p.kind == "ataque":                                       # sombra do pulo no chão
        c.rect(cx - 6, 30, 12, 1, (20, 18, 24))
    c.hand = (cx, base - 2)
    return c


def impressora(p):
    """Impressora Possuída: impressora laser bege do órgão, com o visorzinho virando cara.
    Atira folhas pela boca; levando dano a luz vermelha de ATOLOU PAPEL acende."""
    c = Canvas(28, 24)
    beige, beige_d, beige_l = (214, 206, 186), (160, 152, 134), (236, 230, 214)
    jitter = 1 if p.kind == "andar" and p.frame % 4 == 1 else 0
    shake = 1 if p.hurt else 0
    x, y = 3 + shake, 6 - jitter
    w, h = 22, 14
    out = (0, 4, 2)[p.frame] if p.kind == "ataque" else 0
    c.rect(x + 1, y + h, w - 2, 2, (60, 56, 52))                          # pezinhos
    c.rect(x, y, w, h, beige)
    c.rect(x, y, w, 2, beige_l)
    c.rect(x, y + h - 1, w, 1, beige_d)
    c.rect(x + w - 1, y, 1, h, beige_d)
    if p.side:
        c.rect(x + w - 6, y + 3, 5, 3, (70, 70, 80))                      # bandeja de saída
        if out:
            c.rect(x + w - 2, y + 2, out + 2, 4, PAPER)
        c.rect(x + 2, y + 4, 4, 2, (40, 44, 54))
        _iara_eyes(c, x + 3, y + 4, p, gap=0)
        c.hand = (x + w + out, y + 4)
        return c
    # bandeja de papel em cima e o rasgo da saída na frente
    c.rect(x + 3, y - 3, w - 6, 3, PAPER)
    c.rect(x + 3, y - 3, w - 6, 1, PAPER_D)
    if p.dir == "frente":
        c.rect(x + 4, y + 8, w - 8, 2, (50, 46, 52))                      # boca (saída do papel)
        if out:
            c.rect(x + 5, y + 9, w - 10, out, PAPER)
            for k in range(x + 6, x + w - 6, 3):
                c.px(k, y + 9 + out - 1, PAPER_D)
        c.rect(x + 6, y + 3, 10, 4, (36, 40, 50))                         # visor
        _iara_eyes(c, x + 8, y + 4, p, gap=4)
        warn = INK_RED if p.hurt else (90, 200, 120)
        c.px(x + w - 3, y + 3, warn)
        c.px(x + w - 3, y + 5, (230, 180, 60))
    else:
        for k in range(x + 3, x + w - 3, 3):                              # grade de ventilação
            c.rect(k, y + 4, 1, 6, beige_d)
    c.hand = (x + w // 2, y + 10 + out)
    return c


def garrafa_termica(p):
    """Garrafa Térmica da Copa: a garrafa de café florida com bomba em cima. Ela anda pulando e,
    no ataque, aperta a própria bomba e cospe café quente."""
    c = Canvas(18, 30)
    red, red_d, red_l = (196, 52, 52), (130, 30, 34), (232, 104, 96)
    hop = WALK_LIFT[p.frame] if p.kind == "andar" else 0
    press = (0, 2, 1)[p.frame] if p.kind == "ataque" else 0
    shake = 1 if p.hurt else 0
    cx = 9 + shake
    bottom = 28 - hop
    c.rect(cx - 5, bottom - 2, 10, 2, (60, 56, 60))                       # base
    c.rect(cx - 5, bottom - 17, 10, 15, red)
    c.rect(cx - 5, bottom - 17, 2, 15, red_l)
    c.rect(cx + 4, bottom - 17, 1, 15, red_d)
    for fx, fy in ((cx - 2, bottom - 13), (cx + 1, bottom - 8), (cx - 3, bottom - 6)):   # florzinhas
        c.px(fx, fy, (250, 236, 230))
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            c.px(fx + dx, fy + dy, (244, 190, 200))
    c.rect(cx - 4, bottom - 20, 8, 3, (230, 228, 222))                    # tampa
    c.rect(cx - 2, bottom - 23 + press, 4, 3 - press, (230, 228, 222))    # bomba (afunda no ataque)
    c.rect(cx - 3, bottom - 24 + press, 6, 1, (200, 198, 192))
    if p.side:
        c.rect(cx + 4, bottom - 19, 3, 2, (230, 228, 222))                # bico
        if press:
            c.rect(cx + 7, bottom - 19, 2 + press, 2, (110, 70, 40))      # jato de café
        c.rect(cx - 7, bottom - 15, 2, 9, red_d)                          # alça
        _iara_eyes(c, cx + 1, bottom - 15, p, gap=0)
        c.hand = (cx + 8, bottom - 18)
    elif p.dir == "frente":
        c.rect(cx - 2, bottom - 19, 4, 2, (230, 228, 222))
        _iara_eyes(c, cx - 3, bottom - 15, p, gap=4)
        c.hand = (cx, bottom - 18)
    else:
        c.rect(cx - 2, bottom - 15, 4, 9, red_d)                          # alça atrás
        c.hand = (cx, bottom - 18)
    if press:                                                             # vapor saindo
        for k in range(press + 1):
            c.px(cx - 1 + k, bottom - 26 - k, (236, 236, 240))
    return c


def tuiuiu_drone(p):
    """Tuiuiú-Drone: o tuiuiú do Pantanal virou drone da IARA. Corpo branco, pescoço preto, o
    colar vermelho, bico comprido e hélices nas asas. No ataque ele estica o bico (mergulho)."""
    c = Canvas(30, 28)
    white, white_d = (240, 240, 236), (190, 192, 196)
    black, red = (30, 30, 36), (210, 50, 50)
    bob = (-1, -2, -2, -1, 0, 1, 1, 0)[p.frame] if p.kind == "andar" else (0, -1)[p.frame] if p.kind == "parado" else 0
    dive = (0, 3, 2)[p.frame] if p.kind == "ataque" else 0
    shake = 1 if p.hurt else 0
    cx, cy = 15 + shake, 15 + bob
    spin = p.frame % 2
    # hélices nas pontas das asas
    for hx in (cx - 12, cx + 9):
        c.rect(hx, cy - 7, 1, 2, STEEL_D)
        c.rect(hx - 2 + spin, cy - 8, 5 - spin * 2, 1, STEEL_L)
    # asas (com o metal do drone)
    c.rect(cx - 11, cy - 5, 8, 3, white_d)
    c.rect(cx + 3, cy - 5, 8, 3, white_d)
    c.rect(cx - 11, cy - 3, 8, 1, black)
    c.rect(cx + 3, cy - 3, 8, 1, black)
    # corpo
    c.rect(cx - 5, cy - 4, 10, 8, white)
    c.rect(cx - 5, cy + 3, 10, 1, white_d)
    # perninhas penduradas (finas, pretas)
    c.rect(cx - 2, cy + 4, 1, 5, black)
    c.rect(cx + 1, cy + 4, 1, 5, black)
    if p.side:
        c.rect(cx + 3, cy - 10, 3, 7, black)                              # pescoço
        c.rect(cx + 3, cy - 4, 3, 2, red)                                 # colar vermelho
        c.rect(cx + 4, cy - 12, 4, 3, black)                              # cabeça
        c.line(cx + 8, cy - 11, cx + 14 + dive, cy - 9 + dive, (60, 56, 60), 1)   # bico comprido
        c.line(cx + 8, cy - 10, cx + 13 + dive, cy - 8 + dive, (40, 38, 44), 1)
        _iara_eyes(c, cx + 6, cy - 12, p, gap=0)
        c.hand = (cx + 14 + dive, cy - 8 + dive)
        return c
    c.rect(cx - 2, cy - 11, 4, 8, black)
    c.rect(cx - 2, cy - 4, 4, 2, red)
    c.rect(cx - 3, cy - 14, 6, 4, black)
    if p.dir == "frente":
        c.rect(cx - 1, cy - 10, 2, 4 + dive, (60, 56, 60))                # bico vindo para a câmera
        _iara_eyes(c, cx - 3, cy - 13, p, gap=4)
    c.hand = (cx, cy - 6 + dive)
    return c


def ponto_eletronico(p):
    """Ponto Eletrônico: o relógio de ponto biométrico num pedestal, com o leitor de digital e o
    visor do horário. No ataque o visor fica vermelho e mostra FALTA."""
    c = Canvas(18, 32)
    shake = 1 if p.hurt else 0
    glow = _pulse(p)
    x = 3 + shake
    c.rect(x + 4, 22, 4, 8, STEEL_D)                                      # pedestal
    c.rect(x + 1, 29, 10, 2, (60, 62, 72))
    c.rect(x, 4, 12, 18, (54, 58, 70))
    c.rect(x, 4, 12, 1, (110, 114, 128))
    c.rect(x + 11, 4, 1, 18, (34, 36, 44))
    if p.dir == "costas":
        c.rect(x + 2, 8, 8, 1, (34, 36, 44))
        c.hand = (x + 6, 10)
        return c
    if p.side:
        c.rect(x + 9, 7, 3, 6, (24, 28, 36))
        c.px(x + 10, 8, INK_RED if glow else IARA)
        c.hand = (x + 12, 10)
        return c
    screen = (120, 30, 40) if glow else (20, 50, 60)
    c.rect(x + 2, 6, 8, 5, screen)                                        # visor
    if glow:
        for k in range(4):                                                # "FALTA" (risquinhos)
            c.rect(x + 3 + k * 2, 8, 1, 2, (255, 120, 120))
    else:
        c.rect(x + 3, 8, 2, 1, IARA)                                      # 07:58
        c.rect(x + 6, 8, 3, 1, IARA)
        c.px(x + 5, 7, IARA)
    _iara_eyes(c, x + 3, 12, p, gap=4, color=INK_RED if glow else None)
    c.rect(x + 3, 16, 6, 4, (90, 96, 110))                                # leitor de digital
    c.rect(x + 4, 17, 4, 2, (60, 180, 120) if not glow else (230, 60, 60))
    c.hand = (x + 6, 9)
    return c


def popup_iara(p):
    """Pop-up da IARA: janelinha de holograma ciano flutuando, com a barra de título, o X e um
    sorrisinho de assistente. Pisca quando teleporta."""
    c = Canvas(22, 22)
    float_y = (0, -1, -1, -1, 0, 1, 1, 1)[p.frame] if p.kind == "andar" else (0, -1)[p.frame] if p.kind == "parado" else 0
    flick = p.kind == "esquiva" or (p.kind == "dano")
    a = 150 if flick else 210
    x, y = 2, 4 + float_y
    w, h = 18, 13
    c.rect(x, y, w, h, (*IARA_D, a))
    c.rect(x + 1, y + 3, w - 2, h - 4, (10, 40, 56, a))
    c.rect(x, y, w, 3, (*IARA, a))                                        # barra de título
    c.rect(x + w - 4, y, 3, 3, (220, 70, 80, 230))                        # o X
    c.px(x + w - 3, y + 1, (255, 255, 255))
    if p.dir != "costas":
        _iara_eyes(c, x + 5, y + 5, p, gap=6, color=IARA_L)
        smile = (0, 1, 1)[p.frame] if p.kind == "ataque" else 0
        c.rect(x + 6, y + 9 + smile, 6, 1, IARA_L)
        c.px(x + 5, y + 8 + smile, IARA_L)
        c.px(x + 12, y + 8 + smile, IARA_L)
    for k in range(y + 4, y + h - 1, 2):                                  # linhas de varredura
        c.rect(x + 1, k, w - 2, 1, (60, 230, 255, 40))
    c.rect(x + 6, y + h, 6, 1, (*IARA, 120))                              # feixe embaixo
    c.rect(x + 8, y + h + 1, 2, 3, (*IARA, 80))
    c.hand = (x + w // 2, y + h // 2)
    return c


def projetor(p):
    """Projetor de Slides: o projetor velho da sala de reunião num carrinho. A lente acende antes
    de projetar o gráfico de pizza no chão."""
    c = Canvas(26, 26)
    glow = _pulse(p)
    roll = p.frame % 2 if p.kind == "andar" else 0
    shake = 1 if p.hurt else 0
    x = 4 + shake
    for wx in (x, x + 14):                                                # carrinho com rodinhas
        c.rect(wx + roll, 23, 3, 3, (50, 50, 60))
    c.rect(x + 1, 21, 16, 2, STEEL_D)
    c.rect(x + 7, 14, 3, 7, STEEL)
    c.rect(x - 1, 6, 20, 9, (64, 66, 76))                                 # corpo do projetor
    c.rect(x - 1, 6, 20, 1, (110, 112, 124))
    c.rect(x + 18, 6, 1, 9, (40, 42, 50))
    lens = IARA_L if glow == 2 else IARA if glow else (90, 120, 140)
    if p.side:
        c.rect(x + 17, 8, 4, 5, (30, 32, 40))
        c.rect(x + 19, 9, 2, 3, lens)
        if glow:
            c.rect(x + 21, 9, 3, 3, (*IARA_L, 110))
        c.hand = (x + 22, 10)
        return c
    if p.dir == "frente":
        draw.circle(c.surf, (30, 32, 40), (x + 9, 10), 4)
        draw.circle(c.surf, lens, (x + 9, 10), 2)
        _iara_eyes(c, x + 1, 9, p, gap=13)
        c.rect(x + 2, 13, 3, 1, (180, 180, 190))                          # botões
    else:
        for k in range(x + 1, x + 17, 3):
            c.rect(k, 9, 1, 4, (40, 42, 50))
    c.hand = (x + 9, 10)
    return c


def arquivo_aco(p):
    """Arquivo de Aço (elite): arquivo de 4 gavetas cinza com etiqueta virando cara. Dá investida
    e, no ataque, as gavetas abrem atirando pastas (e ficam abertas: é a hora de bater)."""
    c = Canvas(26, 38)
    shake = 1 if p.hurt else 0
    hop = WALK_LIFT[p.frame] if p.kind == "andar" else 0
    open_ = (0, 3, 3)[p.frame] if p.kind == "ataque" else 0
    x, y = 5 + shake, 4 - hop
    w, h = 16, 32
    c.rect(x, y, w, h, STEEL)
    c.rect(x, y, w, 2, STEEL_L)
    c.rect(x + w - 1, y, 1, h, STEEL_D)
    c.rect(x, y + h - 1, w, 1, STEEL_D)
    c.rect(x + 1, y + h, 3, 2 + hop, (60, 62, 72))                        # pezinhos
    c.rect(x + w - 4, y + h, 3, 2 + hop, (60, 62, 72))
    if p.side:
        for k in range(4):
            dy = y + 3 + k * 7
            c.rect(x + w - 1, dy, 1 + (open_ if k in (1, 2) else 0), 6, STEEL_D)
            if open_ and k in (1, 2):
                c.rect(x + w, dy - 1, open_, 2, MANILA)
        _iara_eyes(c, x + w - 5, y + 4, p, gap=0)
        c.hand = (x + w + open_, y + 14)
        return c
    for k in range(4):                                                    # gavetas
        dy = y + 3 + k * 7
        opened = open_ and k in (1, 2) and p.dir == "frente"
        c.rect(x + 2, dy, w - 4, 6, STEEL_D if opened else (136, 144, 156))
        c.rect(x + 2, dy, w - 4, 1, STEEL_L)
        if opened:                                                        # gaveta aberta com as pastas
            c.rect(x + 1, dy + 1, w - 2, 5, (70, 74, 86))
            for fx in range(x + 2, x + w - 2, 3):
                c.rect(fx, dy - 1, 2, 3, rng_color(fx))
        elif p.dir == "frente":
            c.rect(x + w // 2 - 2, dy + 4, 4, 1, (60, 62, 72))           # puxador
    if p.dir == "frente":
        c.rect(x + 4, y + 4, 8, 3, PAPER)                                 # etiqueta = cara
        _iara_eyes(c, x + 5, y + 4, p, gap=4)
    c.hand = (x + w // 2, y + 14)
    return c


def rng_color(k):
    return (MANILA, (120, 180, 220), (240, 200, 90), (220, 120, 120))[k % 4]


def cauanzera_ti(p):
    """Cauanzera do Setor de TI da Mansão do Carimbo (o chefe do capítulo 4 e o Cauanzera
    Corrompido do duelo): camisa social azul-clara de manga dobrada, crachá do órgão, calça
    preta, o tênis de sempre e dois cabos de rede ciano saindo da nuca, ligados na IARA."""
    c = Canvas()
    skin, hair_c = (196, 142, 104), (30, 26, 30)
    shirt, shirt_d, shirt_l = uni(p, (168, 200, 232)), uni(p, (118, 150, 190), "dark"), uni(p, (210, 228, 246), "light")
    pants, shoes = (34, 34, 42), (240, 240, 236)
    x, y, w, h = p.torso
    hx, hy, hw, hh = p.head
    # cabos atrás da cabeça (aparecem dos lados e de costas)
    if p.dir == "costas":
        c.line(hx + 3, hy + 8, hx - 3, hy + 20, IARA_D, 1)
        c.line(hx + 6, hy + 8, hx + 12, hy + 20, IARA_D, 1)
    elif p.side:
        c.line(hx + 1, hy + 7, hx - 5, hy + 16, IARA_D, 1)
        c.line(hx + 1, hy + 8, hx - 4, hy + 19, IARA, 1)
    legs(c, p, pants, shoes)
    for fx, fy, fw in feet(p):
        if p.side:
            c.px(fx + 1, fy + 1, (40, 40, 48))
            c.px(fx + 2, fy, (40, 40, 48))
        else:
            c.px(fx + 1, fy, (40, 40, 48))
    far_arm(c, p, shirt, skin)
    torso(c, p, shirt, belt=(30, 30, 36), buckle=(150, 152, 164))
    if p.dir == "frente":
        c.rect(x + w // 2 - 1, y, 2, 1, shirt_l)                         # colarinho
        c.rect(x + w // 2, y + 1, 1, h - 2, shirt_d)                     # botões
        c.rect(x + 1, y + 2, 2, 3, (250, 250, 250))                      # crachá do órgão
        c.px(x + 1, y + 2, GOLD)
        c.px(x + 2, y + 4, (40, 40, 48))
        c.rect(x + 1, y, 1, 2, IARA_D)                                   # cordão do crachá
        c.px(x + w - 2, y + 2, IARA_L)                                   # a lasca brilhando no bolso
        c.px(x + w - 3, y + 3, IARA)
    elif p.side:
        c.rect(x + w - 2, y + 1, 1, h - 3, shirt_d)
        c.px(x + w - 2, y + 2, (250, 250, 250))
    else:
        c.rect(x + 1, y, w - 2, 1, shirt_d)
    arms(c, p, shirt, skin, cuff=shirt_l)
    head(c, p, skin)
    cacheado_degrade(c, p, hair_c)
    glasses(c, p, frame=(150, 152, 164))
    if p.dir != "costas":
        mouth(c, p, skin)
    return c


def iara(p):
    """IARA: uma água-viva de holograma, um sino de holograma ciano flutuando, com um olho só lá dentro
    (a lasca brilhando no lugar da pupila) e oito cabos de rede pendurados como tentáculos, cada
    um com o conector na ponta. No ataque o sino pulsa e o olho acende branco."""
    c = Canvas(48, 64)
    t = p.frame
    sway = WALK_FLOAT[t] if p.kind == "andar" else (-1, 0)[t] if p.kind == "parado" else 0
    pulse = (0, 2, 1)[t] if p.kind == "ataque" else (t % 2 if p.kind == "parado" else 0)
    a = 150 if p.hurt else 215
    deep, dark, mid = (8, 60, 96, a), (18, 120, 168, a), (44, 196, 238, a)
    light, white = (150, 240, 255, 235), (236, 255, 255, 250)
    cx, top = 24, 6 + sway
    bw, bh = 30 + pulse * 2, 20 - pulse
    # sino (meia elipse) com a borda franjada
    draw.ellipse(c.surf, mid, (cx - bw // 2, top, bw, bh * 2))
    c.surf.fill((0, 0, 0, 0), (0, top + bh, c.w, bh + 2))
    # tentáculos (saem da borda do sino)
    for k in range(8):
        x0 = cx - bw // 2 + 3 + k * (bw - 6) // 7
        length = 22 + (k * 5) % 11
        for d in range(length):
            x = x0 + round(math.sin(d * 0.3 + t * 0.9 + k) * (1 + d * 0.06))
            col = mid if d < 4 else (dark if k % 2 else deep)
            c.rect(x, top + bh + d, 2 if k % 3 == 0 else 1, 1, col)
        ex = x0 + round(math.sin(length * 0.3 + t * 0.9 + k) * (1 + length * 0.06))
        c.rect(ex, top + bh + length, 2, 2, light)
        c.px(ex, top + bh + length + 1, white)
    draw.ellipse(c.surf, light, (cx - bw // 2 + 4, top + 2, bw - 8, 8), 1)
    for x in range(cx - bw // 2, cx + bw // 2, 3):                      # franja da borda
        c.rect(x, top + bh - 1, 2, 2 + (x + t) % 2, dark)
    for k in range(4):                                                  # nervuras do sino
        x = cx - bw // 2 + 5 + k * (bw - 10) // 3
        c.line(cx, top + 2, x, top + bh - 2, dark, 1)
    # o olho
    if p.dir != "costas":
        ox = cx + (4 if p.side else 0)
        draw.ellipse(c.surf, white, (ox - 6, top + 7, 12, 8))
        iris = (255, 255, 255) if pulse == 2 else (170, 90, 230)
        draw.circle(c.surf, iris, (ox + (2 if p.side else 0), top + 11), 3)
        c.rect(ox + (2 if p.side else 0) - 1, top + 10, 2, 2, (30, 10, 50) if not p.hurt else white)
        c.px(ox + 1, top + 9, white)
        if p.hurt:
            c.rect(ox - 6, top + 11, 12, 1, dark)
    for yy in range(top, c.h, 3):
        for xx in range(c.w):
            col = c.surf.get_at((xx, yy))
            if col[3]:
                c.surf.set_at((xx, yy), (*shade(col, 30), col[3]))
    c.hand = (cx, top + bh)
    return c


# ── Marião (psicóloga da turma; a skin rara sai com o cupom dela) ──

MARIAO_SKIN = (214, 164, 128)
MARIAO_HAIR, MARIAO_HAIR_END = (64, 40, 30), (140, 96, 60)   # castanho escuro com luzes caramelo nas pontas
MARIAO_PSI = (255, 236, 140)


def _mariao_hair_back(c, p):
    """Cabelo comprido atrás do corpo (de frente e de lado; de costas ele vai por cima, em _mariao_hair_top)."""
    hx, hy, hw, hh = p.head
    top, end = MARIAO_HAIR, MARIAO_HAIR_END
    if p.side:
        back = 1 if p.wave < 0 or p.dash else 0
        c.rect(hx - 1 - back, hy + 2, 4, 11, top)
        c.rect(hx - 1 - back, hy + 13, 3, 2, end)
        c.px(hx - back, hy + 15, shade(end, -20))
    elif p.dir == "frente":
        c.rect(hx - 1, hy + 3, 1, 9, top)                       # aparece por fora dos ombros
        c.rect(hx + hw, hy + 3, 1, 9, top)
        c.px(hx - 1, hy + 12, end)
        c.px(hx + hw, hy + 12, end)


def _mariao_hair_top(c, p):
    hx, hy, hw, hh = p.head
    top, end = MARIAO_HAIR, MARIAO_HAIR_END
    hi, lo = shade(top, 34), shade(top, -26)
    if p.dir == "costas":
        c.rect(hx, hy, hw, hh - 2, top)
        c.rect(hx + 1, hy + 1, hw - 3, 1, hi)
        c.rect(hx + hw // 2, hy, 1, hh - 2, lo)                 # risca do meio
        c.rect(hx, hy + hh - 4, hw, 8, top)                      # comprido nas costas, luzes nas pontas
        c.rect(hx + hw // 2, hy + hh - 2, 1, 6, lo)
        c.rect(hx + 1, hy + hh + 4, hw - 2, 2, end)
        c.rect(hx + 2, hy + hh + 6, hw - 4, 1, shade(end, -24))
        c.px(hx + 2 + p.wave, hy + hh + 6, end)
        return
    c.rect(hx, hy - 1, hw, 3, top)
    c.rect(hx + 1, hy - 1, hw - 2, 1, hi)
    if p.dir == "frente":
        c.px(hx + hw // 2, hy - 1, lo)                           # risca do meio
        c.px(hx + hw // 2, hy, lo)
        c.rect(hx + 1, hy + 2, 2, 1, top)
        c.rect(hx + hw - 3, hy + 2, 2, 1, top)
        for sx in (hx - 1, hx + hw - 1):                        # mechas da frente até os ombros
            c.rect(sx, hy + 1, 2, 8, top)
            c.rect(sx, hy + 9, 2, 2, end)
            c.px(sx + (1 if sx < hx else 0), hy + 10, shade(end, 26))
        c.px(hx - 1, hy + 3, hi)
    else:
        c.rect(hx, hy, 5, hh - 1, top)
        c.rect(hx + 5, hy + 2, 2, 1, top)
        c.px(hx + 2, hy + 4, lo)
        c.rect(hx + 1, hy + 9, 3, 1, shade(top, 10))


def _mariao_face(c, p):
    hx, hy, hw, hh = p.head
    lips, lash = (198, 92, 110), shade(MARIAO_HAIR, -10)
    eyes(c, p)
    if p.dir == "frente":
        c.px(hx + 1, hy + 4, lash)                                # cílios
        c.px(hx + hw - 2, hy + 4, lash)
        if p.hurt:
            mouth(c, p, MARIAO_SKIN)
        else:
            c.rect(hx + 4, hy + 8, 2, 1, lips)
        c.px(hx - 1, hy + 7, GOLD_EARRING)                       # brincos dourados
        c.px(hx + hw, hy + 7, GOLD_EARRING)
    else:
        c.px(hx + hw - 2, hy + 4, lash)
        c.px(hx + hw - 2, hy + 8, lips)
        c.px(hx + 3, hy + 8, GOLD_EARRING)
    blush(c, p, (226, 136, 130))


GOLD_EARRING = (232, 196, 96)


def mariao(p):
    """Marião: a psicóloga da turma — cabelo longo castanho com luzes, sobretudo claro sobre a blusa
    lilás com o broche Ψ, caneta no bolso, calça escura e prancheta na mão livre."""
    c = Canvas()
    skin = MARIAO_SKIN
    coat, coat_d = uni(p, (236, 234, 240)), uni(p, (200, 198, 212), "dark")
    blouse, pants, shoes = (118, 86, 160), (58, 56, 76), (60, 40, 40)
    x, y, w, h = p.torso
    _mariao_hair_back(c, p)
    legs(c, p, pants, shoes)
    far_arm(c, p, coat, skin)
    torso(c, p, coat)
    if p.dir == "frente":
        c.rect(x + 3, y, w - 6, h, blouse)                       # blusa lilás por dentro do sobretudo aberto
        c.px(x + 3, y, shade(blouse, 30))
        c.px(x + 4, y + 2, MARIAO_PSI)                          # broche Ψ
        c.rect(x - 1, y + h, 3, 4, coat)                         # barra do sobretudo longo
        c.rect(x + w - 2, y + h, 3, 4, coat_d)
        c.rect(x - 1, y + h + 3, 3, 1, shade(coat, -22))
        c.px(x + 1, y + 4, shade(coat, -30))                     # bolso com a caneta
        c.px(x + 1, y + 3, (60, 110, 200))
    elif p.side:
        c.rect(x - 1, y + h, w + 1, 4, coat)
        c.rect(x - 1, y + h + 3, w + 1, 1, shade(coat, -22))
        c.rect(x + w - 1, y, 1, h, blouse)
    else:
        c.rect(x - 1, y + h, w + 2, 4, coat_d)
        c.rect(x + w // 2, y + 3, 1, h + 1, shade(coat, -26))   # abertura atrás
    arms(c, p, coat, skin, cuff=uni(p, (214, 212, 222), "dark"))
    if p.dir == "frente" and p.kind in ("parado", "andar", "espera", "dano", "psi", "psi_andar") and not p.raise_a:
        c.rect(x - 4, y + 4, 4, 5, (164, 116, 70))               # prancheta na mão livre
        c.rect(x - 3, y + 5, 2, 3, (248, 248, 242))
        c.px(x - 3, y + 4, (190, 190, 200))
    head(c, p, skin)
    _mariao_hair_top(c, p)
    if p.dir != "costas":
        _mariao_face(c, p)
    return c


# mão na têmpora com o Capacete Psi vestido (só dos heróis; vêm depois das outras na folha)
PSI_POSES = (("psi", 2), ("psi_andar", 8))


def draw_pose(draw_char, pose):
    """Desenha o quadro; na pose da têmpora, o braço da arma vai por cima da cabeça no fim."""
    c = draw_char(pose)
    args = getattr(c, "temple_args", None)
    if pose.temple and args and not getattr(c, "temple_done", False):
        sleeve, hand, thick, cuff = args
        temple_arm(c, pose, sleeve, hand, thick, cuff)
    return c


# ── catálogo ──────────────────────────────────
# nome → (desenho, largo, cores que acendem de vermelho na alma corrompida)
CHARACTERS = {
    "guerreiro": (guerreiro, False, [EYE]),
    "atirador": (atirador, False, [EYE, WHITE]),
    "tanque": (tanque, True, [(120, 232, 244), (220, 252, 255)]),
    "ninja": (ninja, False, [EYE, WHITE]),
    "velocista": (velocista, False, [EYE, WHITE]),
    "aryel": (aryel, False, [EYE, (176, 206, 228), (226, 240, 250)]),
    "fantasma": (fantasma, False, [(150, 244, 255)]),
    "tita": (tita, True, [EYE, WHITE]),
    "pirata": (pirata, False, [EYE, WHITE]),
    "geada": (geada, False, [(40, 84, 150), (200, 244, 255)]),
    "faisca": (faisca, False, [EYE, WHITE]),
    "trovao": (trovao, True, [EYE, WHITE]),
    "ginga": (ginga, False, [EYE, WHITE]),
    "matador": (matador, False, [EYE, WHITE]),
    "paredao": (paredao, True, [EYE, WHITE]),
    "cauanzera": (cauanzera, False, [EYE, LENS, LENS_L]),
    "albeguinio": (albeguinio, False, [EYE, WHITE]),
    "borba": (borba, True, [EYE, LENS, LENS_L]),             # corpo largo: o mais forte da turma
    "borba_exo": (borba_exo, True, [EYE, LENS, LENS_L, EXO_GLOW]),     # Borba Jr de exoesqueleto
    "diabrete": (diabrete, False, []),
    "esqueleto": (esqueleto, False, []),
    "golem": (golem, False, []),
    "drone": (drone, False, []),
    "miliciano": (miliciano, False, []),
    "torreta": (torreta, False, []),
    "miliciano_exo": (miliciano_exo, False, []),
    # Clínica Clepalovers (capítulo 3)
    "albeguinio_adm": (albeguinio_adm, False, [EYE, WHITE]),
    "mascara_argila": (mascara_argila, False, []),
    "seringuinha": (seringuinha, False, []),
    "rolinho_jade": (rolinho_jade, False, []),
    "toalha_fantasma": (toalha_fantasma, False, []),
    "esteti_bot": (esteti_bot, False, []),
    "cadeira": (cadeira, False, []),
    "espelho_vivo": (espelho_vivo, False, []),
    "grampeador": (grampeador, False, []),
    "maquina": (maquina, False, []),
    "cabo": (cabo, False, []),
    "daiwone": (daiwone, False, []),
    # Mansão do Carimbo (capítulo 4)
    "cauanzera_ti": (cauanzera_ti, False, [EYE, LENS, LENS_L]),
    "iara": (iara, False, []),
    "processo": (processo, False, []),
    "apenso": (apenso, False, []),
    "carimbador": (carimbador, False, []),
    "impressora": (impressora, False, []),
    "garrafa_termica": (garrafa_termica, False, []),
    "tuiuiu_drone": (tuiuiu_drone, False, []),
    "ponto_eletronico": (ponto_eletronico, False, []),
    "popup_iara": (popup_iara, False, []),
    "projetor": (projetor, False, []),
    "arquivo_aco": (arquivo_aco, False, []),
    # personagem secreta (cupom)
    "mariao": (mariao, False, [EYE, WHITE]),
}
HEROES = ("guerreiro", "atirador", "tanque", "ninja", "velocista", "aryel", "fantasma", "tita", "pirata", "geada",
          "faisca", "trovao", "ginga", "matador", "cauanzera", "albeguinio", "borba", "paredao", "mariao")
KIT_DIR = OUT / "uniformes"
VARIANTS = ("borba_exo", "albeguinio_adm", "cauanzera_ti")   # não são personagens, mas também ganham uniforme (futebol)


# ── dobro de detalhe ─────────────────────────
# Personagens desenhados com o dobro de pixels (48 x 68 em vez de 24 x 34), do mesmo tamanho na tela
# (o jogo não amplia essas folhas). O desenho base é o mesmo de sempre, então as 39 poses e as
# 4 direções continuam batendo; em cima dele entram as bordas arredondadas (scale2x), o volume de
# cada parte (luz de cima e da esquerda), o contorno fino e os detalhes que só cabem no dobro.
HD = set(CHARACTERS)      # quem sai em dobro de detalhe: hoje, todos os personagens e criaturas


def hd_frame(canvas, glow=(), guide=None):
    """O quadro em dobro de detalhe: desenho base dobrado, com volume, detalhes e contorno fino."""
    img = volume(scale2x(canvas.big, guide.big if guide is not None else None), shade, glow)
    for detail in canvas.hd_details:
        detail(img)
    return fine_outline(img)


def build_sheet(name, kit=None):
    """Folha do personagem (linhas = direções, colunas = quadros das poses) e os dados dela.
    Com ``kit`` (um item de KITS), a roupa sai na cor do uniforme do time.

    O quadro tem o tamanho da arte (ex.: 24 x 34) mais a folga que o desenho pedir: se alguma pose
    passa da borda (chapéu, escudo, braço levantado), o quadro cresce para cima e para os dois lados
    por igual, nunca para baixo. Assim os pés continuam na base e a mão no mesmo ponto em relação ao
    centro e aos pés, e o jogo (que desenha pelo meio da base) não precisa saber da folga."""
    draw_char, wide, glow = CHARACTERS[name]
    detail = 2 if name in HD else 1
    probe = draw_char(Pose("frente", "parado", 0, wide, kit))
    w, h = probe.w, probe.h
    hero = name in HEROES or name in VARIANTS
    poses = SHEET_POSES + (SPORT_POSES + PSI_POSES if hero else ())
    columns = [(kind, i) for kind, n in poses for i in range(n)]
    drawn = {}
    for direction in SHEET_DIRECTIONS:
        if direction == "esquerda":
            continue
        for col, (kind, i) in enumerate(columns):
            canvas = draw_pose(draw_char, Pose(direction, kind, i, wide, kit))
            if detail > 1:
                guide = draw_pose(draw_char, Pose(direction, kind, i, wide)) if kit else None
                img = hd_frame(canvas, glow, guide)
            else:
                img = canvas.finish()
            pose = Pose(direction, kind, i, wide, kit)
            drawn[direction, col] = (img, canvas.hand, (pose.head[0] + pose.head[2] / 2, pose.head[1]))
    side, top = _overflow([img for img, _, _ in drawn.values()], w * detail, h * detail, MARGIN * detail)
    cw, ch = w * detail + 2 * side, h * detail + top
    crop = pygame.Rect(MARGIN * detail - side, MARGIN * detail - top, cw, ch)
    sheet = pygame.Surface((cw * len(columns), ch * len(SHEET_DIRECTIONS)), pygame.SRCALPHA)
    hands, heads = {}, {}
    for row, direction in enumerate(SHEET_DIRECTIONS):
        if direction == "esquerda":
            continue
        hands[direction], heads[direction] = [], []
        for col in range(len(columns)):
            img, hand, crown = drawn[direction, col]
            sheet.blit(img, (col * cw, row * ch), crop)
            hx, hy = hand or (w / 2, h / 2)
            hands[direction].append([round(hx * detail + side, 1), round(hy * detail + top, 1)])
            heads[direction].append([round(crown[0] * detail + side, 1), round(crown[1] * detail + top, 1)])
    # esquerda = direita espelhada
    right, left = SHEET_DIRECTIONS.index("direita"), SHEET_DIRECTIONS.index("esquerda")
    for col in range(len(columns)):
        cell = sheet.subsurface((col * cw, right * ch, cw, ch))
        sheet.blit(pygame.transform.flip(cell, True, False), (col * cw, left * ch))
    info = {"cell": [cw, ch], "poses": [list(p) for p in poses], "hand": hands,
            "eyes": [list(g) for g in glow]}
    if hero:
        info["head"] = heads                         # topo da cabeça (o capacete vai aí)
    if detail > 1:
        info["detail"] = detail
    return sheet, info


def _overflow(images, w, h, margin=MARGIN):
    """Quanto o desenho (com contorno) passa da área w x h: (para cada lado, para cima), em pixels."""
    left = right = up = 0
    for img in images:
        box = img.get_bounding_rect()
        if not box.w:
            continue
        left = max(left, margin - box.left)
        right = max(right, box.right - (margin + w))
        up = max(up, margin - box.top)
    return max(left, right, 0), max(up, 0)


def main():
    pygame.init()
    OUT.mkdir(parents=True, exist_ok=True)
    only = sys.argv[1:] or list(CHARACTERS)
    for name in only:
        sheet, info = build_sheet(name)
        pygame.image.save(sheet, str(OUT / f"{name}.png"))
        (OUT / f"{name}.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        if name in HEROES or name in VARIANTS:
            KIT_DIR.mkdir(parents=True, exist_ok=True)
            for team, kit in KITS.items():
                kit_sheet, _ = build_sheet(name, kit)
                pygame.image.save(kit_sheet, str(KIT_DIR / f"{name}_{team}.png"))
        print("ok", name)


if __name__ == "__main__":
    main()
