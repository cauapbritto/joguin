"""Gera os vídeos da entrada em quadra do tênis (assets/entrada/).

O estádio é montado em 3D com a arte do próprio jogo: o chão da quadra desenhado pelo jogo, a torcida
do atlas da torcida (cada fileira vira um cartão em pé no seu degrau, com as bandeirinhas e as faixas),
as placas de propaganda, os gandulas, os juízes de linha, os fotógrafos, a cadeira da IARA, a rede e o
túnel do vestiário. Um traçador de raios simples com numpy desenha cada quadro (planos com textura,
com níveis de mip para a torcida de longe não virar chuvisco, em 2x e reduzido) e grava WebP de
960 x 540 a 30 quadros por segundo, junto da câmera de cada quadro (cams.json): o jogo usa a câmera
para desenhar os tenistas escolhidos por cima, no lugar certo (soulstrike/tenis_entrada.py).

Ninguém joga nos vídeos: a quadra fica vazia, e a torcida, sem nome de ninguém nas faixas.

Também gera os vídeos da cerimônia do campeão (assets/cerimonia/, soulstrike/tenis_cerimonia.py): a
descida da câmera do jogo até o campeão (uma para cada lado da quadra) e os planos parados da rede,
da taça e da imprensa, num laço curto da torcida de pé batendo palma (a cadeira da IARA vazia na taça
e na imprensa: ela desceu para entregar a taça).

Uso:
    pip install numpy pillow
    python tools/gerar_entrada.py                       # tudo (uns 50 minutos com 4 processos)
    python tools/gerar_entrada.py --quadras saibro --planos moeda --jobs 4
    python tools/gerar_entrada.py --planos descida0,descida1,rede,taca,imprensa   # só a cerimônia
    python tools/gerar_entrada.py --quadro drone:120 --saida /tmp/x.png   # um quadro só, para conferir
    python tools/gerar_entrada.py --sons                # só os sons da torcida (precisa do ffmpeg)
"""
import argparse
import json
import math
import os
import random
import subprocess
import sys
import tempfile
import time
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SOULSTRIKE_PROGRESS", os.path.join(tempfile.mkdtemp(prefix="ss-entrada-"), "p.json"))
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pygame  # noqa: E402

from soulstrike import tenis_cerimonia as TC  # noqa: E402
from soulstrike import tenis_entrada as TE  # noqa: E402

SS = 2                      # desenha em 2x e reduz (menos serrilhado nas bordas)
QUALITY = 72                # qualidade do WebP
W, H = TE.SIZE
WORLD_W, WORLD_H = 1800, 1000


# ═══════════════════════════════════════════════════════════════════════
#  o motor 3D (mundo: x para a direita, y para baixo como no mapa do jogo, z para cima)
# ═══════════════════════════════════════════════════════════════════════
def vec(*a):
    return np.array(a, dtype=np.float32)


class Cam3:
    """A mesma câmera de tenis_entrada.Cam, com um raio por pixel (em `SS` vezes o tamanho)."""

    def __init__(self, row, ss=SS):
        x, y, z, yaw, pitch, roll, fov = row
        self.row = [round(float(v), 3) for v in row]
        c = TE.Cam(x, y, z, yaw, pitch, roll, fov, (W * ss, H * ss))
        self.pos = vec(x, y, z)
        self.F, self.R, self.U = vec(*c.F), vec(*c.R), vec(*c.U)
        self.w, self.h = W * ss, H * ss
        self.f = c.f
        self.ss = ss
        self.cx, self.cy = self.w / 2, self.h / 2
        xs = np.arange(self.w, dtype=np.float32) + 0.5 - self.cx
        ys = np.arange(self.h, dtype=np.float32) + 0.5 - self.cy
        dx, dy = np.meshgrid(xs, ys)
        self.D = (self.F[None, None, :] * self.f + self.R[None, None, :] * dx[..., None]
                  - self.U[None, None, :] * dy[..., None]).astype(np.float32)
        self.Dn = np.linalg.norm(self.D, axis=2)

    def project(self, p):
        v = vec(*p) - self.pos
        zc = float(v @ self.F)
        if zc <= 1:
            return None
        return (self.cx + self.f * float(v @ self.R) / zc, self.cy - self.f * float(v @ self.U) / zc, zc)

    def bbox(self, pts):
        """Retângulo da tela que os cantos cobrem (None = fora da tela; a tela toda se algum canto está
        atrás da câmera)."""
        xs, ys = [], []
        for p in pts:
            pr = self.project(p)
            if pr is None:
                return (0, 0, self.w, self.h)
            xs.append(pr[0])
            ys.append(pr[1])
        x0, x1 = max(0, int(min(xs)) - 2), min(self.w, int(max(xs)) + 3)
        y0, y1 = max(0, int(min(ys)) - 2), min(self.h, int(max(ys)) + 3)
        if x0 >= x1 or y0 >= y1:
            return None
        return (x0, y0, x1, y1)


class Tex:
    """Textura (cores e transparência) com os níveis de mip: cada nível é a média 2x2 do anterior."""

    def __init__(self, rgb, alpha=None, mip=True):
        self.levels = [(np.ascontiguousarray(rgb, dtype=np.uint8), alpha)]
        if not mip:
            return
        r = rgb.astype(np.float32)
        a = None if alpha is None else alpha.astype(np.float32)
        while min(r.shape[:2]) >= 4 and len(self.levels) < 7:
            h, w = r.shape[0] // 2 * 2, r.shape[1] // 2 * 2
            r = r[:h, :w]
            if a is None:
                r = r.reshape(h // 2, 2, w // 2, 2, 3).mean(axis=(1, 3))
            else:
                a = a[:h, :w]
                ws = a.reshape(h // 2, 2, w // 2, 2).sum(axis=(1, 3))
                r = ((r * a[..., None]).reshape(h // 2, 2, w // 2, 2, 3).sum(axis=(1, 3))
                     / np.maximum(ws, 1e-6)[..., None])
                a = ws / 4.0
            self.levels.append((r.astype(np.uint8), None if a is None else a > 0.42))

    @property
    def size(self):
        h, w = self.levels[0][0].shape[:2]
        return w, h

    @classmethod
    def of(cls, surf, mip=True, key=None):
        rgb = pygame.surfarray.array3d(surf).transpose(1, 0, 2).copy()
        alpha = None
        if key is not None:
            alpha = np.any(rgb != np.array(key, np.uint8), axis=2)
        elif surf.get_flags() & pygame.SRCALPHA:
            alpha = pygame.surfarray.array_alpha(surf).T > 40
        return cls(rgb, alpha, mip)

    @classmethod
    def solid(cls, color, size=(4, 4)):
        return cls(np.full((size[1], size[0], 3), color, np.uint8), None, mip=False)


class Quad:
    def __init__(self, origin, a, b, tex, shade=1.0, tile=(1.0, 1.0), off=(0.0, 0.0), glow=False, light=None,
                 mul=False):
        """Retângulo origin + u*a + v*b (u, v em [0, 1)); a textura vai de `off` até `off + tile`
        (repetindo). `light(u, v)` dá a luz de cada pixel; `glow` não some na névoa; `mul` só escurece
        o que já está desenhado (rede e sombras)."""
        self.O, self.a, self.b = vec(*origin), vec(*a), vec(*b)
        self.tex = tex
        self.N = np.cross(self.a, self.b)
        self.nlen = float(np.linalg.norm(self.N))
        self.aa, self.bb = float(self.a @ self.a), float(self.b @ self.b)
        tw, th = tex.size
        self.dens = max(tw * tile[0] / max(1e-6, math.sqrt(self.aa)), th * tile[1] / max(1e-6, math.sqrt(self.bb)))
        self.shade, self.tile, self.off, self.glow, self.light, self.mul = shade, tile, off, glow, light, mul

    def corners(self):
        return (self.O, self.O + self.a, self.O + self.b, self.O + self.a + self.b)


class Scene:
    def __init__(self, cam, sky=None, fog=None):
        self.cam = cam
        h, w = cam.h, cam.w
        self.color = np.zeros((h, w, 3), np.float32)
        if sky is not None:
            self.color[:] = sky(cam)
        self.depth = np.full((h, w), np.inf, np.float32)
        self.fog = fog                      # (cor, começo, fim) na profundidade da câmera
        self.deferred = []

    def flush(self):
        todo, self.deferred = self.deferred, []
        for q in todo:
            self.quad(q, now=True)

    def quad(self, q, now=False):
        if q.mul and not now:
            self.deferred.append(q)
            return
        cam = self.cam
        box = cam.bbox(q.corners())
        if box is None:
            return
        x0, y0, x1, y1 = box
        D = cam.D[y0:y1, x0:x1]
        rel = cam.pos - q.O
        denom = D @ q.N
        num = -float(rel @ q.N)
        with np.errstate(divide="ignore", invalid="ignore"):
            t = num / denom
        zc = t * cam.f
        dep = self.depth[y0:y1, x0:x1]
        ok = (t > 0) & (zc < dep) & np.isfinite(t)
        iy, ix = np.nonzero(ok)
        if not len(iy):
            return
        tt = t[iy, ix]
        Dk = D[iy, ix]
        u = (float(rel @ q.a) + tt * (Dk @ q.a)) / q.aa
        v = (float(rel @ q.b) + tt * (Dk @ q.b)) / q.bb
        inside = (u >= 0) & (u < 1) & (v >= 0) & (v < 1)
        if not inside.any():
            return
        iy, ix, u, v, tt = iy[inside], ix[inside], u[inside], v[inside], tt[inside]
        levels = q.tex.levels
        if len(levels) > 1:
            cos = np.abs(denom[iy, ix]) / (cam.Dn[y0:y1, x0:x1][iy, ix] * q.nlen)
            texels = tt * q.dens / np.maximum(cos, 0.32)           # tt = profundidade / f
            lod = np.clip(np.floor(np.log2(np.maximum(texels, 1.0)) + 0.35), 0, len(levels) - 1).astype(np.int8)
        else:
            lod = None
        su = u * q.tile[0] + q.off[0]
        sv = v * q.tile[1] + q.off[1]
        col = np.empty((len(iy), 3), np.float32)
        keep = np.ones(len(iy), bool)
        for k in (range(len(levels)) if lod is not None else (0,)):
            sel = (lod == k) if lod is not None else slice(None)
            if lod is not None and not sel.any():
                continue
            rgb, alpha = levels[k]
            th, tw = rgb.shape[:2]
            tx = (su[sel] * tw).astype(np.int32) % tw
            ty = (sv[sel] * th).astype(np.int32) % th
            col[sel] = rgb[ty, tx]
            if alpha is not None:
                keep[sel] = alpha[ty, tx]
        if not keep.all():
            iy, ix, u, v, tt, col = iy[keep], ix[keep], u[keep], v[keep], tt[keep], col[keep]
        col *= q.shade
        if q.light is not None:
            col *= q.light(u, v)[:, None]
        zc = tt * cam.f
        sub = self.color[y0:y1, x0:x1]
        if q.mul:
            front = zc < dep[iy, ix]
            sub[iy[front], ix[front]] *= col[front] / 255.0
            return
        if self.fog is not None and not q.glow:
            fc, z0, z1 = self.fog
            k = np.clip((zc - z0) / (z1 - z0), 0, 1)[:, None]
            col = col * (1 - k) + np.array(fc, np.float32) * k
        sub[iy, ix] = col
        dep[iy, ix] = zc

    def sprite(self, img, foot, height, tint=None):
        """Boneco em pé de frente para a câmera, com o pé em `foot` e `height` de altura no mundo."""
        cam = self.cam
        p = cam.project(foot)
        if p is None:
            return None
        sx, sy, zc = p
        s = height * cam.f / zc / img.get_height()
        w, h = max(1, round(img.get_width() * s)), max(1, round(img.get_height() * s))
        if w > 3000 or h > 3000:
            return None
        im = pygame.transform.scale(img, (w, h))
        x0, y0 = round(sx - w / 2), round(sy - h)
        X0, Y0 = max(0, x0), max(0, y0)
        X1, Y1 = min(cam.w, x0 + w), min(cam.h, y0 + h)
        if X0 >= X1 or Y0 >= Y1:
            return p
        rgb = pygame.surfarray.array3d(im).transpose(1, 0, 2).astype(np.float32)[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
        al = (pygame.surfarray.array_alpha(im).T.astype(np.float32) / 255.0)[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
        if tint is not None:
            rgb = rgb * np.array(tint, np.float32)
        if self.fog is not None:
            fc, z0, z1 = self.fog
            k = min(1.0, max(0.0, (zc - z0) / (z1 - z0)))
            rgb = rgb * (1 - k) + np.array(fc, np.float32) * k
        reg = self.color[Y0:Y1, X0:X1]
        dep = self.depth[Y0:Y1, X0:X1]
        m = (al > 0.05) & (zc < dep)
        a = (al * m)[..., None]
        reg[:] = reg * (1 - a) + rgb * a
        dep[m & (al > 0.5)] = zc
        return p

    def add(self, img, pos):
        """Luz por cima (soma, sem profundidade)."""
        x0, y0 = pos
        h, w = img.shape[:2]
        X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(self.cam.w, x0 + w), min(self.cam.h, y0 + h)
        if X0 < X1 and Y0 < Y1:
            self.color[Y0:Y1, X0:X1] += img[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]

    def visible(self, pr, slack=30):
        """O ponto projetado está na frente do que já foi desenhado ali?"""
        x, y, zc = pr
        X, Y = int(x), int(y)
        return 0 <= X < self.cam.w and 0 <= Y < self.cam.h and zc <= self.depth[Y, X] + slack


def glow_disc(radius, color, power=2.0):
    r = max(1, int(radius))
    ys, xs = np.mgrid[-r:r, -r:r].astype(np.float32) + 0.5
    k = np.clip(1 - np.sqrt(xs * xs + ys * ys) / r, 0, 1) ** power
    return k[..., None] * np.array(color, np.float32)


def downsample(arr, ss):
    if ss == 1:
        return arr
    h, w = arr.shape[0] // ss, arr.shape[1] // ss
    return arr[:h * ss, :w * ss].reshape(h, ss, w, ss, 3).mean(axis=(1, 3))


def bloom(arr, threshold=236, strength=0.35):
    h, w = arr.shape[:2]
    lum = arr.max(axis=2)
    bright = np.where((lum > threshold)[..., None], arr, 0)
    small = np.clip(bright[::4, ::4], 0, 255).astype(np.uint8)
    surf = pygame.surfarray.make_surface(small.transpose(1, 0, 2))
    for _ in range(2):
        surf = pygame.transform.smoothscale(surf, (max(1, surf.get_width() // 2), max(1, surf.get_height() // 2)))
    surf = pygame.transform.smoothscale(surf, (w, h))
    return arr + pygame.surfarray.array3d(surf).transpose(1, 0, 2).astype(np.float32) * strength


def vignette(arr, amount=0.35):
    h, w = arr.shape[:2]
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    d = ((xs - w / 2) / (w / 2)) ** 2 + ((ys - h / 2) / (h / 2)) ** 2
    return arr * (1 - amount * np.clip(d, 0, 1.4) / 1.4)[..., None]


# ═══════════════════════════════════════════════════════════════════════
#  o jogo (só para pegar a arte: nada aqui muda o jogo)
# ═══════════════════════════════════════════════════════════════════════
_GAME = None


def game():
    global _GAME
    if _GAME is None:
        pygame.init()
        from soulstrike.game import Game
        _GAME = Game(fullscreen=False, headless=True)
        _GAME.assets.load()
    return _GAME


class _FakeCam:
    def __init__(self, x=0, y=0):
        self.x, self.y = x, y

    def shake(self, *a):
        pass


def match_for(court_key):
    """Uma partida de tênis de mentira na quadra pedida (só para desenhar o chão, a equipe e a cadeira)."""
    from soulstrike import settings
    from soulstrike import tenis as T
    from soulstrike.data import CHARACTERS
    from soulstrike.session import Session, SlotSetup
    g = game()
    settings.change("tenis_limpo", True)
    keys = [c.key for c in CHARACTERS]
    g.session = Session("tenis1", [SlotSetup(1, char=keys.index("geada")), SlotSetup(2, char=keys.index("paredao"),
                                                                                    cpu=True)])
    g.session.map_key = court_key
    m = T.TennisMatch(g, g.session)
    m.ball.hidden = True
    return m


def _crop_alpha(surf):
    a = pygame.surfarray.array_alpha(surf)
    cols = np.nonzero(a.max(axis=1) > 0)[0]
    rows = np.nonzero(a.max(axis=0) > 0)[0]
    r = pygame.Rect(cols.min(), rows.min(), cols.max() - cols.min() + 1, rows.max() - rows.min() + 1)
    img = pygame.Surface(r.size, pygame.SRCALPHA)
    img.blit(surf, (0, 0), r)
    return r, img


# ═══════════════════════════════════════════════════════════════════════
#  a torcida: uma faixa por fileira, de frente para a quadra, como no jogo
# ═══════════════════════════════════════════════════════════════════════
KEY = (255, 0, 255)
ROW_H = 68
SEAT = 22
STATES = ("esq", "meio", "dir", "palmas0", "palmas1", "pe0", "pe1", "uuh")
BANNERS = {0: ("VAI AZUL!", "SOUL STRIKE OPEN", "OLÊ, OLÊ!"), 1: ("VAI VERMELHO!", "IARA, A JUÍZA!", "VAMOS!")}


class Plateia:
    """As faixas de torcedores de uma arquibancada (cada fileira usa uma delas, com um deslocamento).
    `left_team`: o time da metade esquerda (vista da quadra); None = a arquibancada toda de `team`."""

    def __init__(self, assets, look, length, seed, left_team=0, team=None, kinds=5):
        from soulstrike import pecas
        from soulstrike import tenis_estadio as est
        atlas_name = est.LOOKS[look]["atlas"]
        info = est.Torcida._info(atlas_name) or est.Torcida._info("torcida")
        atlas = pecas.image(atlas_name) or pecas.image("torcida")
        self.length = length
        cw, ch = info["cell"]
        states = info["states"]
        fans = info["fans"]
        by_team = {0: [], 1: [], None: []}
        for i, f in enumerate(fans):
            by_team[f["time"]].append(i)
        flags = {i for i, f in enumerate(fans) if f.get("bandeira")}
        rng = random.Random(seed)
        cells = {}

        def cell(fan, state):
            k = (fan, state)
            if k not in cells:
                cells[k] = atlas.subsurface(((states.index(state)) * cw, fan * ch, cw, ch))
            return cells[k]
        self.kinds = []
        for k in range(kinds):
            seats = []
            x = 12 + (k % 2) * (SEAT // 2)
            while x < length - 10:
                if rng.random() >= 0.06:
                    if team is not None:
                        half = team
                    else:
                        half = left_team if x < length / 2 else 1 - left_team
                    roll = rng.random()
                    t = half if roll < 0.6 else (1 - half) if roll < 0.7 else None
                    pool = by_team[t] or by_team[None] or list(range(len(fans)))
                    fan = rng.choice(pool)
                    seats.append((x + rng.randint(-2, 2), fan, rng.randint(0, 1), fan in flags and rng.random() < 0.4,
                                  half))
                x += SEAT
            banners = []
            if k in (0, 3):
                for half in ((team,) if team is not None else (0, 1)):
                    if team is not None:
                        bx = rng.uniform(0.25, 0.75) * length
                        t_half = team
                    else:
                        lo = 0.12 if (half == left_team) else 0.6
                        bx = rng.uniform(lo, lo + 0.28) * length
                        t_half = half
                    banners.append((bx, rng.choice(BANNERS[t_half]), t_half))
            strips = {}
            for state in STATES:
                strip = pygame.Surface((length, ROW_H))
                strip.fill(KEY)
                for x, fan, phase, flag, half in seats:
                    st = state
                    if phase and state[-1] in "01":
                        st = state[:-1] + ("1" if state[-1] == "0" else "0")
                    strip.blit(cell(fan, st), (x - cw // 2, ROW_H - ch))
                    if flag and not any(abs(x - b[0]) < 110 for b in banners):
                        est.Torcida._flag(strip, x, st, half)
                for bx, text, half in banners:
                    self._banner(assets, strip, bx, text, half)
                strips[state] = Tex.of(strip, key=KEY)
            self.kinds.append(strips)

    @staticmethod
    def _banner(assets, strip, x, text, side):
        from soulstrike import theme
        color = theme.TEAM_COLORS[side]
        img = assets.text(text, 12, (250, 250, 246))
        w = img.get_width() + 18
        r = pygame.Rect(0, 0, w, 18)
        r.midbottom = (round(x), ROW_H - 12)
        for px in (r.x + 2, r.right - 4):
            strip.fill((210, 200, 180), (px, r.y - 6, 2, 30))
        strip.fill((18, 16, 24), r.inflate(2, 2))
        strip.fill(color, r)
        strip.fill(tuple(max(0, c - 40) for c in color), (r.x, r.bottom - 3, r.w, 3))
        strip.blit(img, img.get_rect(center=(r.centerx, r.centery - 1)))


# ═══════════════════════════════════════════════════════════════════════
#  o estádio
# ═══════════════════════════════════════════════════════════════════════
WALL_H = 26                 # placa de propaganda em pé
ROWS = 9                    # fileiras em cada anel
DEPTH, RISE = 30, 21        # cada fileira: quanto vai para trás e quanto sobe
CARD_H = ROW_H              # o cartão da fileira (o torcedor tem 44 e sobra lugar para braço e bandeira)
LEAN = 10                   # o cartão deita um pouco para trás (de cima ainda aparece gente)
GAP_D, FASCIA_H = 34, 34    # o corredor entre os anéis e a faixa de LED na frente do anel de cima
UP_RISE = 25                # o anel de cima é mais em pé
END_X = (-60, WORLD_W + 60)      # a frente das arquibancadas das pontas
ROOF_OVER = 120             # quanto o teto avança por cima da torcida

SKIES = {
    "saibro": ((88, 146, 222), (238, 214, 176)),
    "grama": ((100, 158, 226), (226, 228, 210)),
    "soul": ((6, 4, 18), (62, 26, 92)),
}
FOGS = {"saibro": ((214, 200, 186), 1900, 5200), "grama": ((206, 216, 214), 1900, 5200),
        "soul": ((30, 16, 52), 1700, 4800)}
LED = {"saibro": ((236, 188, 62), (110, 230, 255)), "grama": ((240, 240, 232), (120, 230, 140)),
       "soul": ((200, 120, 255), (110, 230, 255))}


def sky_fn(look):
    top, horizon = SKIES.get(look, SKIES["saibro"])

    def sky(cam):
        el = cam.D[..., 2] / cam.Dn
        k = np.clip(el / 0.6, 0, 1)[..., None]
        out = np.array(horizon, np.float32) * (1 - k) + np.array(top, np.float32) * k
        if look == "soul":                      # céu de noite: estrelinhas
            rng = np.random.default_rng(7)
            stars = rng.random(cam.D.shape[:2]) > 0.9993
            out[stars & (el > 0.05)] = (230, 220, 255)
        return out
    return sky


def lower_rows():
    """(distância da frente, altura do degrau) de cada fileira do anel de baixo e do de cima."""
    low = [(12 + i * DEPTH, WALL_H + 6 + i * RISE) for i in range(ROWS)]
    d0 = low[-1][0] + DEPTH + GAP_D
    z0 = low[-1][1] + RISE + FASCIA_H
    up = [(d0 + 10 + i * DEPTH, z0 + 6 + i * UP_RISE) for i in range(ROWS)]
    return low, up


LOW_ROWS, UP_ROWS = lower_rows()
STAND_D = UP_ROWS[-1][0] + DEPTH + 10           # do muro até o fundo do anel de cima
STAND_TOP = UP_ROWS[-1][1] + CARD_H + 20        # altura do fundo do anel de cima
ROOF_Z = STAND_TOP + 50


MITER = STAND_D + 60        # quanto as faixas da torcida passam do canto (as pontas se encontram na diagonal)


class Stand:
    """Uma arquibancada com a frente (a placa) de `a` até `b`, da esquerda para a direita vista da
    quadra; `out` aponta para longe da quadra. Cada fileira na distância d vai de -d até o comprimento
    + d: as quatro se encontram certinho na diagonal dos cantos."""

    def __init__(self, name, a, b, out, crowd, shade=1.0, holes=()):
        self.name = name
        self.a = vec(a[0], a[1], 0)
        ab = vec(b[0] - a[0], b[1] - a[1], 0)
        self.length = float(np.linalg.norm(ab))
        self.along = ab / self.length
        self.out = vec(out[0], out[1], 0)
        self.crowd = crowd
        self.shade = shade
        self.holes = holes              # [(u0, u1, z0)]: trechos sem nada abaixo de z0 (a boca do túnel)

    def at(self, u, d, z):
        return self.a + self.along * u + self.out * d + vec(0, 0, z)

    def tex_u(self, u):
        return (u + MITER) / (self.length + 2 * MITER)

    def segments(self, d, z, split=True):
        """Pedaços [u0, u1) da fileira na distância d e altura z (sem os buracos), cortados no meio
        (metade de cada time)."""
        u0, u1 = -d, self.length + d
        cuts = [u0, u1]
        if split:
            cuts.append(self.length / 2)
        holes = [(a, b) for a, b, top in self.holes if z < top]
        for a, b in holes:
            cuts += [a, b]
        cuts = sorted(set(c for c in cuts if u0 <= c <= u1))
        out = []
        for a, b in zip(cuts, cuts[1:]):
            mid = (a + b) / 2
            if b - a > 1 and not any(h0 <= mid < h1 for h0, h1 in holes):
                out.append((a, b))
        return out


def stand_bg(look, rows, rise, colors):
    """A textura dos degraus (espelho escuro, piso claro e as cadeiras), repetida a cada cadeira."""
    from soulstrike import tenis_estadio as est
    L = est.LOOKS[look]
    bg, even, odd, edge = L["stand"]
    seats = L["seats"]
    tw, per = SEAT * 2, 12
    s = pygame.Surface((tw, rows * per))
    s.fill(bg)
    for i in range(rows):
        y = i * per
        s.fill(even if i % 2 else odd, (0, y, tw, per - 4))
        s.fill(edge, (0, y + per - 4, tw, 4))
        for k in range(2):
            c = seats[(i + k) % 2]
            s.fill(c, (k * SEAT + 3, y + 2, SEAT - 6, 5))
    return Tex.of(s)


def ads_tex(assets, length, back=False):
    from soulstrike import tenis_estadio as est
    s = pygame.Surface((length, 24))
    s.fill((20, 22, 34))
    for i, x in enumerate(range(20, length, 250)):
        text, fg, bg = est.ADS[i % len(est.ADS)]
        s.fill(bg, (x, 2, 226, 20))
        img = assets.text(text, 12, fg)
        s.blit(img, img.get_rect(center=(x + 113, 12)))
    s.fill((170, 176, 190), (0, 0, length, 2))
    return Tex.of(s)


def led_tex(assets, look, length):
    """A faixa de LED na frente do anel de cima: SOUL STRIKE OPEN, IARA e o placar de boas-vindas."""
    a, b = LED[look]
    s = pygame.Surface((length // 2, 18))
    s.fill((8, 8, 14))
    words = ("SOUL STRIKE OPEN", "BEM-VINDOS!", "IARA", "CACOS", "SOUL STRIKE OPEN", "TÊNIS")
    x = 10
    i = 0
    while x < s.get_width():
        img = assets.text(words[i % len(words)], 12, a if i % 2 == 0 else b)
        s.blit(img, (x, 3))
        x += img.get_width() + 40
        i += 1
    return Tex.of(s)


def board_tex(assets, look, court_name):
    """O telão do estádio (fica no meio da arquibancada de cima)."""
    a, b = LED[look]
    s = pygame.Surface((360, 150))
    s.fill((10, 10, 16))
    pygame.draw.rect(s, (60, 58, 70), s.get_rect(), 4)
    pygame.draw.rect(s, (24, 24, 34), (8, 8, 344, 134))
    t = assets.text("SOUL STRIKE OPEN", 16, a)
    s.blit(t, t.get_rect(center=(180, 34)))
    t = assets.text("BEM-VINDOS!", 24, (240, 240, 232))
    s.blit(t, t.get_rect(center=(180, 76)))
    t = assets.text(f"QUADRA CENTRAL · {court_name}", 8, b)
    s.blit(t, t.get_rect(center=(180, 114)))
    for x in range(12, 348, 6):                    # pontinhos do LED
        s.fill((0, 0, 0), (x, 8, 1, 134))
    return Tex.of(s)


def net_tex():
    s = pygame.Surface((660, 50))
    s.fill((150, 150, 156))
    for x in range(0, 660, 6):
        pygame.draw.line(s, (110, 110, 118), (x, 0), (x, 49))
    for y in range(0, 50, 6):
        pygame.draw.line(s, (110, 110, 118), (0, y), (659, y))
    return Tex.of(s, mip=False)


def tunnel_texes(look):
    stripe = {"saibro": (196, 92, 54), "grama": (60, 140, 70), "soul": (170, 80, 255)}.get(look, (196, 92, 54))
    wall = pygame.Surface((128, 64))
    wall.fill((92, 88, 104))
    for x in range(0, 128, 32):
        pygame.draw.line(wall, (76, 72, 88), (x, 0), (x, 63))
    for y in range(0, 52, 13):
        pygame.draw.line(wall, (82, 78, 94), (0, y), (127, y))
    pygame.draw.rect(wall, stripe, (0, 46, 128, 3))
    pygame.draw.rect(wall, (40, 38, 48), (0, 56, 128, 8))
    pygame.draw.rect(wall, (255, 238, 190), (60, 8, 10, 4))
    floor = pygame.Surface((64, 64))
    floor.fill((40, 38, 46))
    for y in range(0, 64, 16):
        pygame.draw.line(floor, (34, 32, 40), (0, y), (63, y))
    pygame.draw.rect(floor, stripe, (28, 0, 8, 64))
    ceil = pygame.Surface((64, 64))
    ceil.fill((28, 26, 34))
    pygame.draw.rect(ceil, (255, 246, 214), (20, 24, 24, 8))
    return Tex.of(wall), Tex.of(floor), Tex.of(ceil)


def poster(assets, key, name):
    """Quadro do HALL DA FAMA: o herói de frente numa moldura dourada, com o nome."""
    s = pygame.Surface((46, 58))
    s.fill((150, 112, 44))
    pygame.draw.rect(s, (24, 20, 34), (3, 3, 40, 52))
    pygame.draw.rect(s, (52, 44, 78), (3, 3, 40, 40))
    img = assets.sprites[key].pose("frente", "parado", 0)
    img = pygame.transform.scale(img, (round(img.get_width() * 38 / img.get_height()), 38))
    s.blit(img, img.get_rect(midbottom=(23, 44)))
    t = assets.text(name.upper().split()[0], 8, (236, 188, 62))
    if t.get_width() > 40:
        t = pygame.transform.scale(t, (40, t.get_height()))
    s.blit(t, t.get_rect(center=(23, 50)))
    return Tex.of(s, mip=False)


class Estadio:
    """O estádio de uma quadra, montado uma vez; `quads(frame)` troca só a pose da torcida."""

    def __init__(self, court_key):
        from soulstrike import tenis_quadras as quadras
        self.court_key = court_key
        self.m = m = match_for(court_key)
        self.assets = m.assets
        self.look = m.court.crowd
        self.sky = sky_fn(self.look)
        self.fog = FOGS[self.look]
        for _ in range(30):
            m.crowd.update(900, False)
        # o chão de verdade do jogo (quadra, linhas, marcas)
        floor = pygame.Surface((WORLD_W, WORLD_H))
        cam = _FakeCam()
        m.arena.draw_floor(floor, cam, (WORLD_W, WORLD_H))
        m.fx.draw_spots(floor, cam, 0)
        m.arena.draw_walls(floor, cam)
        m.fx.draw_floor(floor, cam, 0)
        rgb = pygame.surfarray.array3d(floor).transpose(1, 0, 2)
        self.floor = Tex(rgb[100:900].copy())
        self.outer = Tex(rgb[130:194, 60:124].copy())
        # a equipe e a cadeira da IARA, recortadas do desenho do jogo
        crew = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
        m.crew.draw(crew, cam, 900)
        self.crew = []
        for kid in m.crew.kids:
            self.crew.append(self._cut(crew, kid.x, kid.y + 6, 70, 80))
        for j in m.crew.judges:
            self.crew.append(self._cut(crew, j["x"], j["y"] + 6, 70, 90))
        for p in m.crew.photos:
            self.crew.append(self._cut(crew, p["x"], p["y"] + 6, 80, 90))
        chair = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
        from soulstrike import tenis as T
        from soulstrike import tenis_arte as arte
        arte.draw_umpire_chair(chair, cam, T.TCourt.NET_X + 56, T.TCourt.MID_Y - T.TCourt.DOUBLES_HALF - 34,
                               m._iara_img(64, 0), 0)
        r, img = _crop_alpha(chair)
        self.chair = self.chair_full = (r.centerx, r.bottom, img)
        chair = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)      # a cadeira vazia (cerimônia)
        arte.draw_umpire_chair(chair, cam, T.TCourt.NET_X + 56, T.TCourt.MID_Y - T.TCourt.DOUBLES_HALF - 34,
                               None, 0)
        r, img = _crop_alpha(chair)
        self.chair_empty = (r.centerx, r.bottom, img)
        # as arquibancadas
        a = self.assets
        x0, x1 = END_X
        len_x, len_y = x1 - x0, 800
        strip_x, strip_y = int(len_x + 2 * MITER), int(len_y + 2 * MITER)
        tunnel = (x1 - (TE.TUNNEL_X + TE.TUNNEL_W / 2), x1 - (TE.TUNNEL_X - TE.TUNNEL_W / 2), TE.TUNNEL_H + 10)
        self.stands = [
            Stand("norte", (x0, 100), (x1, 100), (0, -1), Plateia(a, self.look, strip_x, 11, left_team=0)),
            Stand("sul", (x1, 900), (x0, 900), (0, 1), Plateia(a, self.look, strip_x, 12, left_team=1),
                  shade=0.92, holes=[tunnel]),
            Stand("oeste", (x0, 900), (x0, 100), (-1, 0), Plateia(a, self.look, strip_y, 13, team=0), shade=0.96),
            Stand("leste", (x1, 100), (x1, 900), (1, 0), Plateia(a, self.look, strip_y, 14, team=1), shade=0.88),
        ]
        self.bg_low = stand_bg(self.look, ROWS, RISE, None)
        self.bg_up = stand_bg(self.look, ROWS, UP_RISE, None)
        self.ads = {s.name: ads_tex(a, int(s.length)) for s in self.stands}
        self.led = led_tex(a, self.look, 1400)
        self.board = board_tex(a, self.look, quadras.of(court_key).name.upper())
        self.net = net_tex()
        self.tunnel = tunnel_texes(self.look)
        from soulstrike.data import CHARACTERS
        names = {c.key: c.name for c in CHARACTERS}
        self.posters = [poster(a, k, names.get(k, k)) for k in ("aryel", "cauanzera", "borba", "albeguinio",
                                                               "tita", "ninja")]
        sign = pygame.Surface((96, 16))
        sign.fill((22, 20, 30))
        t = a.text("VESTIÁRIO", 8, (236, 188, 62))
        sign.blit(t, t.get_rect(center=(48, 8)))
        self.sign = Tex.of(sign, mip=False)
        self.static = self._static()

    @staticmethod
    def _cut(surf, x, y, w, h):
        r = pygame.Rect(round(x - w / 2), round(y - h), w, h)
        img = pygame.Surface((w, h), pygame.SRCALPHA)
        img.blit(surf, (0, 0), r)
        return (x, y, img)

    # ── o que não muda de um quadro para o outro ──
    def _static(self):
        q = []
        q.append(Quad((0, 100, 0), (WORLD_W, 0, 0), (0, 800, 0), self.floor))
        for x0, x1 in ((-2600, 0), (WORLD_W, WORLD_W + 2600)):
            q.append(Quad((x0, -1600, -0.2), (x1 - x0, 0, 0), (0, 4200, 0), self.outer,
                          tile=((x1 - x0) / 64, 4200 / 64)))
        for y0, y1 in ((-1600, 100), (900, 2600)):
            q.append(Quad((0, y0, -0.2), (WORLD_W, 0, 0), (0, y1 - y0, 0), self.outer,
                          tile=(WORLD_W / 64, (y1 - y0) / 64)))
        for s in self.stands:
            self._stand_static(q, s)
        # rede, fita e postes
        x, y0, y1 = TE.NET_X, TE.NET_Y0, TE.NET_Y1
        mesh = Quad((x, y0, 50), (0, y1 - y0, 0), (0, 0, -50), self.net, mul=True)
        q.append(mesh)
        tape = Tex.solid((246, 246, 246))
        q.append(Quad((x - 0.5, y0, TE.NET_TOP), (0, y1 - y0, 0), (0, 0, -4), tape))
        q.append(Quad((x + 0.5, y0, TE.NET_TOP), (0, y1 - y0, 0), (0, 0, -4), tape))
        post = Tex.solid((40, 70, 52))
        for y in (y0, y1):
            q.append(Quad((x - 4, y, 60), (8, 0, 0), (0, 0, -60), post))
            q.append(Quad((x, y - 4, 60), (0, 8, 0), (0, 0, -60), post))
        self._tunnel(q)
        return q

    def _slope(self, q, s, d0, z0, d1, z1, tex, shade, cut=None):
        """Os degraus de (d0, z0) até (d1, z1), num retângulo que passa dos cantos (o de cima ganha na
        diagonal). `cut`: altura até onde os buracos (a boca do túnel) valem."""
        if cut is not None and z0 < cut < z1:
            k = (cut - z0) / (z1 - z0)
            dm = d0 + (d1 - d0) * k
            self._slope(q, s, d0, z0, dm, cut, tex, shade, cut=None if not s.holes else -1)
            self._slope(q, s, dm, cut, d1, z1, tex, shade)
            return
        z_test = z0 if cut == -1 else z1 + 1000
        rows = tex.size[1] / 12
        n = max(1.0, (d1 - d0) / DEPTH) / rows
        for u0, u1 in s.segments(d1, z_test, split=False):
            q.append(Quad(s.at(u0, d0, z0), s.along * (u1 - u0), s.out * (d1 - d0) + vec(0, 0, z1 - z0), tex,
                          tile=((u1 - u0) / (SEAT * 2), n), shade=shade))

    def _stand_static(self, q, s):
        ads = self.ads[s.name]
        # placa de propaganda (de frente para a quadra), de canto a canto
        for u0, u1 in s.segments(0, 0, split=False):
            q.append(Quad(s.at(u0, 0, WALL_H), s.along * (u1 - u0), vec(0, 0, -WALL_H), ads,
                          tile=((u1 - u0) / ads.size[0], 1), off=(u0 / ads.size[0], 0), shade=s.shade))
        # os degraus do anel de baixo, o corredor e a faixa de LED do anel de cima
        d_end = LOW_ROWS[-1][0] + DEPTH
        z_end = LOW_ROWS[-1][1] + RISE
        self._slope(q, s, 0, WALL_H, d_end, z_end, self.bg_low, s.shade * 0.95, cut=TE.TUNNEL_H)
        led_d = d_end + GAP_D
        u0, u1 = s.segments(led_d, 1e9, split=False)[0]
        q.append(Quad(s.at(u0, d_end, z_end), s.along * (u1 - u0), s.out * GAP_D, Tex.solid((44, 42, 54)),
                      shade=s.shade))
        q.append(Quad(s.at(u0, led_d, z_end + FASCIA_H), s.along * (u1 - u0), vec(0, 0, -FASCIA_H), self.led,
                      tile=((u1 - u0) / (self.led.size[0] * 2.6), 1), glow=True))
        # o anel de cima
        self._slope(q, s, led_d, z_end + FASCIA_H, STAND_D, STAND_TOP - 20, self.bg_up, s.shade * 0.78)
        # a parede do fundo e o teto (só a beirada, com os refletores)
        u0, u1 = s.segments(STAND_D + 40, 1e9, split=False)[0]
        q.append(Quad(s.at(u0, STAND_D, ROOF_Z + 30), s.along * (u1 - u0), vec(0, 0, -(ROOF_Z + 30)),
                      Tex.solid((40, 40, 52))))
        roof_front = STAND_D - ROOF_OVER
        q.append(Quad(s.at(u0, roof_front, ROOF_Z), s.along * (u1 - u0), s.out * (STAND_D + 40 - roof_front)
                      + vec(0, 0, 30), Tex.solid((84, 86, 98)), shade=0.9))
        u0, u1 = s.segments(roof_front, 1e9, split=False)[0]
        q.append(Quad(s.at(u0, roof_front, ROOF_Z + 10), s.along * (u1 - u0), vec(0, 0, -10),
                      Tex.solid((120, 122, 136))))
        lamp = np.zeros((10, 40, 3), np.uint8)
        lamp[:] = (255, 250, 228)
        lamp[:, ::5] = (150, 150, 150)
        lamp_t = Tex(lamp, mip=False)
        for i in range(int((u1 - u0) // 300)):
            u = u0 + 150 + i * 300
            q.append(Quad(s.at(u, roof_front - 1, ROOF_Z + 2), s.along * 90, vec(0, 0, -12), lamp_t, glow=True))
        if s.name == "norte":                   # o telão, em cima do meio da quadra
            u = (TE.NET_X + 100) - END_X[0] - 180
            q.append(Quad(s.at(u, led_d - 2, z_end + 165), s.along * 360, vec(0, 0, -150), self.board, glow=True))

    def _tunnel(self, q):
        wall, floor, ceil = self.tunnel
        x0, x1 = TE.TUNNEL_X - TE.TUNNEL_W / 2, TE.TUNNEL_X + TE.TUNNEL_W / 2
        y0, y1 = 900, 900 + TE.TUNNEL_LEN
        H_, L_ = TE.TUNNEL_H, TE.TUNNEL_LEN

        def dark(u, v):
            return np.clip(1.05 - v * 0.8, 0.22, 1.0)

        def dark_u(u, v):
            return np.clip(1.05 - u * 0.8, 0.22, 1.0)
        q.append(Quad((x0, y0, 0.05), (x1 - x0, 0, 0), (0, L_, 0), floor, tile=(1, L_ / 64), light=dark))
        q.append(Quad((x0, y0, H_), (0, L_, 0), (0, 0, -H_), wall, tile=(L_ / 128, 1), light=dark_u))
        q.append(Quad((x1, y0, H_), (0, L_, 0), (0, 0, -H_), wall, tile=(L_ / 128, 1), light=dark_u))
        q.append(Quad((x0, y0, H_), (x1 - x0, 0, 0), (0, L_, 0), ceil, tile=(1, L_ / 64), light=dark))
        q.append(Quad((x0, y1, H_), (x1 - x0, 0, 0), (0, 0, -H_), Tex.solid((8, 8, 10))))
        for i, tex in enumerate(self.posters):
            side, k = i % 2, i // 2
            y = y0 + 90 + k * 96
            x = x0 + 0.6 if side == 0 else x1 - 0.6
            a = (0, -46, 0) if side == 0 else (0, 46, 0)
            o = (x, y + 46, 104) if side == 0 else (x, y, 104)
            q.append(Quad(o, a, (0, 0, -58), tex))
        frame = Tex.solid((70, 66, 80))
        q.append(Quad((x0 - 8, 899, H_ + 8), (x1 - x0 + 16, 0, 0), (0, 0, -8), frame))
        for x in (x0 - 8, x1):
            q.append(Quad((x, 899, H_ + 8), (8, 0, 0), (0, 0, -(H_ + 8)), frame))
        q.append(Quad((x1 + 6, 898, H_ + 24), (-(x1 - x0 + 12), 0, 0), (0, 0, -16), self.sign))

    # ── a torcida do quadro ──
    def crowd_quads(self, state_of):
        """Um cartão por fileira e por metade; `state_of(stand, half, ring)` dá a pose."""
        q = []
        for s in self.stands:
            crowd = s.crowd
            for ring, rows, shade in ((0, LOW_ROWS, 1.0), (1, UP_ROWS, 0.8)):
                for i, (d, z) in enumerate(rows):
                    kind = crowd.kinds[(i * 2 + ring * 3 + len(s.name)) % len(crowd.kinds)]
                    zb = z - 8
                    dc = d + 6
                    for u0, u1 in s.segments(dc, zb):
                        half = 0 if (u0 + u1) / 2 < s.length / 2 else 1
                        tex = kind[state_of(s, half, ring)]
                        t0, t1 = s.tex_u(u0), s.tex_u(u1)
                        q.append(Quad(s.at(u0, dc + LEAN, zb + CARD_H), s.along * (u1 - u0),
                                      s.out * -LEAN + vec(0, 0, -CARD_H), tex, tile=(t1 - t0, 1), off=(t0, 0),
                                      shade=s.shade * shade))
        return q

    def billboards(self, sc, crew=True):
        if crew:
            for x, y, img in self.crew:
                sc.sprite(img, (x, y, 0), img.get_height())
        x, y, img = self.chair
        sc.sprite(img, (x, y, 0), img.get_height())

    def scene(self, row, state_of, crew=True, ss=SS):
        cam = Cam3(row, ss)
        sc = Scene(cam, sky=self.sky, fog=self.fog)
        for q in self.static:
            sc.quad(q)
        for q in self.crowd_quads(state_of):
            sc.quad(q)
        self.billboards(sc, crew)
        sc.flush()
        return sc


# ═══════════════════════════════════════════════════════════════════════
#  o vestiário (um só para as três quadras)
# ═══════════════════════════════════════════════════════════════════════
BLUE, RED = (64, 104, 196), (190, 62, 56)


def locker_wall(assets, n=TE.LOCKERS, width=TE.VEST_ROOM[0], height=TE.VEST_ROOM[2]):
    """Armários com a plaquinha em branco (o jogo escreve os nomes por cima) e o letreiro em cima."""
    s = pygame.Surface((width, height))
    s.fill((58, 54, 70))
    for y in range(0, height, 10):
        pygame.draw.line(s, (52, 48, 64), (0, y), (width, y))
    lw = width // n
    p0, p1 = TE.PLATE_ROW
    for i in range(n):
        x = i * lw
        col = BLUE if i < n // 2 else RED
        dark = tuple(round(c * 0.7) for c in col)
        pygame.draw.rect(s, (30, 28, 38), (x, 40, lw, height - 40))
        pygame.draw.rect(s, col, (x + 2, 42, lw - 4, height - 44))
        pygame.draw.rect(s, dark, (x + 2, 42, 3, height - 44))
        for k in range(3):
            pygame.draw.rect(s, dark, (x + 10, 52 + k * 6, lw - 20, 2))
        for k in range(3):
            pygame.draw.rect(s, dark, (x + 10, 132 + k * 6, lw - 20, 2))
        pygame.draw.rect(s, (220, 220, 220), (x + lw - 12, 100, 3, 16))
        pygame.draw.rect(s, (236, 226, 206), (x + 5, p0, lw - 10, p1 - p0))
    logo = assets.text("SOUL STRIKE OPEN", 16, (236, 188, 62))
    s.blit(assets.text("SOUL STRIKE OPEN", 16, (80, 50, 20)), logo.get_rect(center=(width // 2 + 2, 22)))
    s.blit(logo, logo.get_rect(center=(width // 2, 20)))
    return s


def side_wall(assets, door=False):
    s = pygame.Surface((420, 190))
    s.fill((70, 66, 84))
    for y in range(0, 190, 10):
        pygame.draw.line(s, (62, 58, 76), (0, y), (420, y))
    if door:
        pygame.draw.rect(s, (40, 34, 30), (60, 40, 90, 150))
        pygame.draw.rect(s, (120, 84, 50), (64, 44, 82, 146))
        pygame.draw.rect(s, (230, 210, 120), (130, 110, 6, 6))
        sign = assets.text("QUADRA", 8, (236, 188, 62))
        pygame.draw.rect(s, (20, 18, 28), (64, 22, 82, 14))
        s.blit(sign, sign.get_rect(center=(105, 29)))
        board = pygame.Rect(200, 50, 170, 90)
        pygame.draw.rect(s, (60, 60, 64), board.inflate(6, 6))
        pygame.draw.rect(s, (236, 236, 232), board)
        c = pygame.Rect(board.x + 20, board.y + 15, 130, 60)
        pygame.draw.rect(s, (40, 110, 60), c, 2)
        pygame.draw.line(s, (40, 110, 60), (c.centerx, c.top), (c.centerx, c.bottom), 2)
        pygame.draw.line(s, (200, 50, 50), (c.x + 20, c.bottom - 12), (c.right - 18, c.top + 10), 2)
        pygame.draw.circle(s, (200, 50, 50), (c.right - 18, c.top + 10), 4)
        pygame.draw.line(s, (40, 80, 200), (c.x + 10, c.top + 14), (c.centerx + 30, c.bottom - 8), 2)
        t = assets.text("CRUZADA!", 8, (200, 50, 50))
        s.blit(t, (board.x + 8, board.bottom - 14))
    else:
        for i in range(7):
            x = 10 + i * 58
            pygame.draw.rect(s, (30, 28, 38), (x, 40, 56, 150))
            pygame.draw.rect(s, BLUE, (x + 2, 42, 52, 146))
            for k in range(3):
                pygame.draw.rect(s, (44, 72, 140), (x + 10, 52 + k * 6, 36, 2))
    return s


def bag(color):
    s = pygame.Surface((40, 22), pygame.SRCALPHA)
    pygame.draw.rect(s, color, (0, 4, 40, 18), border_radius=6)
    pygame.draw.rect(s, (30, 28, 38), (0, 4, 40, 18), 2, border_radius=6)
    pygame.draw.rect(s, (236, 226, 206), (4, 10, 32, 3))
    pygame.draw.arc(s, (30, 28, 38), (10, 0, 20, 12), 0, math.pi, 2)
    return s


class Vestiario:
    def __init__(self):
        a = game().assets
        self.assets = a
        Wr, D, Hh = TE.VEST_ROOM
        self.room = (Wr, D, Hh)
        q = []

        def lamp_light(u, v):
            return 0.55 + 0.6 * np.exp(-((u - 0.5) ** 2) / 0.08) * (0.7 + 0.3 * np.cos(v * 6.28))
        tiles = pygame.Surface((64, 64))
        for y in range(4):
            for x in range(4):
                tiles.fill((150, 156, 170) if (x + y) % 2 else (128, 134, 150), (x * 16, y * 16, 16, 16))
        q.append(Quad((0, 0, 0), (Wr, 0, 0), (0, D + 200, 0), Tex.of(tiles), tile=(Wr / 64, (D + 200) / 64),
                      light=lamp_light))
        q.append(Quad((0, 0, Hh), (Wr, 0, 0), (0, 0, -Hh), Tex.of(locker_wall(a)),
                      light=lambda u, v: 0.75 + 0.4 * np.exp(-((u - 0.5) ** 2) / 0.12)))
        q.append(Quad((0, D + 200, Hh), (0, -(D + 200), 0), (0, 0, -Hh), Tex.of(side_wall(a)), tile=(1.5, 1),
                      shade=0.8))
        q.append(Quad((Wr, 0, Hh), (0, D + 200, 0), (0, 0, -Hh), Tex.of(side_wall(a, door=True)), shade=0.85))
        q.append(Quad((0, 0, Hh), (Wr, 0, 0), (0, D + 200, 0), Tex.solid((30, 28, 38))))
        tube = Tex(np.full((4, 16, 3), (255, 250, 236), np.uint8), mip=False)
        for y in (90, 260):
            q.append(Quad((140, y, Hh - 1), (240, 0, 0), (0, 12, 0), tube, glow=True))
        # o banco de madeira encostado nos armários (os dois ficam na frente dele)
        wood = pygame.Surface((64, 16))
        wood.fill((150, 100, 56))
        for x in range(0, 64, 16):
            pygame.draw.line(wood, (120, 80, 44), (x, 0), (x, 15))
        wood_t = Tex.of(wood)
        q.append(Quad((40, 56, 30), (440, 0, 0), (0, 32, 0), wood_t, tile=(6, 1)))
        q.append(Quad((40, 88, 30), (440, 0, 0), (0, 0, -6), wood_t, tile=(6, 0.4), shade=0.7))
        leg = Tex.solid((60, 56, 70))
        for x in (60, 250, 470):
            q.append(Quad((x, 86, 24), (8, 0, 0), (0, 0, -24), leg))
        q.append(Quad((210, 60, 30.5), (34, 0, 0), (0, 24, 0), Tex.solid((236, 236, 236))))   # toalha
        self.quads = q
        self.bags = [(110, 74, 30, bag(BLUE)), (420, 72, 30, bag(RED))]

    def scene(self, row, ss=SS):
        cam = Cam3(row, ss)
        sc = Scene(cam, fog=((14, 12, 20), 700, 1400))
        for q in self.quads:
            sc.quad(q)
        for x, y, z, img in self.bags:
            sc.sprite(img, (x, y, z), 22)
        sc.flush()
        Hh = self.room[2]
        for y in (90, 260):
            pr = cam.project((260, y + 6, Hh - 2))
            if pr:
                r = 90 * ss
                sc.add(glow_disc(r, (90, 86, 70), 2.0), (int(pr[0] - r), int(pr[1] - r)))
        return sc


# ═══════════════════════════════════════════════════════════════════════
#  os planos: a câmera de cada quadro e o que a torcida faz
# ═══════════════════════════════════════════════════════════════════════
def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def cam_row(pos, target, fov, roll=0.0):
    yaw, pitch = TE.look_at(pos, target)
    return [pos[0], pos[1], pos[2], yaw, pitch, roll, fov]


def vestiario_cam(i):
    d = smooth(i / (TE.PLATES["vestiario"] - 1))
    pos = (300 - d * 40, 470 - d * 110, 60 + d * 6)
    return cam_row(pos, (262, 40, 76), 64, 2.0)


TOP_H = 873 / math.tan(math.radians(31))      # a câmera do jogo no zoom 0,55 (1746 x 982, canto em 20, 0)
FOLLOW_END = 100
# depois de seguir os dois pelo túnel: sai pela boca, baixinho (sem bater no teto), e só então sobe
KEYS_LATE = [(120, (596, 878, 92), (700, 680, 40), 60.0), (152, (720, 860, 560), (780, 590, 0), 62.0),
             (200, (893, 491, TOP_H), (-90.0, 90.0), 62.0)]


def _mid(t):
    a, b = TE.walker(0, t)[0], TE.walker(1, t)[0]
    return np.array([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2])


def _follow(t):
    """Atrás dos dois, olhando para onde eles andam, sem sair das paredes do túnel."""
    mid = _mid(t)
    d = _mid(t + 14) - _mid(max(0, t - 14))
    n = np.linalg.norm(d)
    d = d / n if n > 1e-6 else np.array([0.0, -1.0])
    back = 250 + t * 0.5
    cx, cy = mid - d * back
    if cy > 902:
        cx = min(max(cx, TE.TUNNEL_X - 44), TE.TUNNEL_X + 44)
    cz = 80 + max(0.0, 905 - cy) * 0.45
    if cy > 902:
        cz = min(cz, 112)
    return (float(cx), float(cy), float(cz)), (mid[0] + d[0] * 320, mid[1] + d[1] * 320, 52)


def drone_cam(i):
    if i <= FOLLOW_END:
        pos, look = _follow(i)
        return cam_row(pos, look, 60.0)
    f = min(i, KEYS_LATE[-1][0])
    p0, l0 = _follow(FOLLOW_END - 8)
    p1, l1 = _follow(FOLLOW_END)
    keys = [(FOLLOW_END - 8, p0, l0, 60.0), (FOLLOW_END, p1, l1, 60.0)] + KEYS_LATE
    for k in range(1, len(keys) - 1):
        a, b = keys[k], keys[k + 1]
        if a[0] <= f <= b[0]:
            break
    t = (f - a[0]) / (b[0] - a[0])
    P0 = np.array(keys[k - 1][1], float)
    P1, P2 = np.array(a[1], float), np.array(b[1], float)
    P3 = np.array(keys[min(len(keys) - 1, k + 2)][1], float)
    s = smooth(t)
    pos = 0.5 * ((2 * P1) + (-P0 + P2) * s + (2 * P0 - 5 * P1 + 4 * P2 - P3) * s * s
                 + (-P0 + 3 * P1 - 3 * P2 + P3) * s ** 3)

    def angles(key):
        look = key[2]
        return look if len(look) == 2 else TE.look_at(key[1], look)
    ya, pa = angles(a)
    yb, pb = angles(b)
    while yb - ya > 180:
        yb -= 360
    while ya - yb > 180:
        yb += 360
    return [float(pos[0]), float(pos[1]), float(pos[2]), ya + (yb - ya) * s, pa + (pb - pa) * s, 0.0,
            a[3] + (b[3] - a[3]) * s]


APRES_CAMS = {0: ((806, 790, 28), (760, 760, 34), (392, 596, 64), 3.0),
              1: ((1046, 730, 28), (1000, 700, 34), (1494, 530, 64), -3.0)}


def apres_cam(side, i):
    p0, p1, target, roll = APRES_CAMS[side]
    t = smooth(i / (TE.PLATES[f"apres{side}"] - 1))
    return cam_row(lerp(p0, p1, t), target, 34, roll)


APRES_DOF = (720, 1400)               # desfoque: começa logo atrás de quem é apresentado (~540 da câmera)
MOEDA_DOF = (520, 1100)               # na moeda os dois estão a ~330 da câmera


def moeda_cam(i):
    t = smooth(i / (TE.PLATES["moeda"] - 1))
    return cam_row(lerp((676, 664, 102), (700, 640, 110), t), (915, 405, 80), 50, -2.0)


# ── a cerimônia do campeão ──
# a descida: da câmera do jogo (lá no alto, olhando para baixo) até o campeão de joelhos no lado
# esquerdo (descida0); a descida1 é a mesma, espelhada, para o lado direito
DESCIDA_KEYS = [(0, (893, 491, TOP_H), (-90.0, 90.0), 62.0),
                (46, (780, 660, 640), (520, 545, 0), 56.0),
                (96, (700, 812, 250), (440, 560, 40), 50.0),
                (134, (606, 846, 104), (420, 560, 58), 52.0)]
DESCIDA_DOF = ((3200, 6400), (480, 1150))  # a câmera chegando no campeão: a torcida lá atrás desfoca
# os planos parados: posição, para onde olha, abertura, inclinação, desfoque (perto, longe)
CER_STATIC = {
    "rede": ((900, 872, 74), (900, 478, 54), 44.0, 0.0, (470, 1100)),
    "taca": ((868, 868, 92), (900, 500, 74), 50.0, -1.5, (420, 1000)),
    "imprensa": ((866, 872, 80), (862, 530, 70), 48.0, 1.5, (420, 980)),
}


def _mirror(p):
    return (WORLD_W - p[0],) + tuple(p[1:])


def descida_cam(side, i):
    keys = DESCIDA_KEYS
    if side == 1:          # o primeiro ponto é a câmera do jogo (no meio): não espelha
        keys = [keys[0]] + [(f, _mirror(pos), _mirror(look), fov) for f, pos, look, fov in keys[1:]]
    i = min(i, keys[-1][0])
    for k in range(len(keys) - 1):
        a, b = keys[k], keys[k + 1]
        if a[0] <= i <= b[0]:
            break
    t = (i - a[0]) / (b[0] - a[0])
    P0 = np.array(keys[max(0, k - 1)][1], float)
    P1, P2 = np.array(a[1], float), np.array(b[1], float)
    P3 = np.array(keys[min(len(keys) - 1, k + 2)][1], float)
    s = smooth(t)
    pos = 0.5 * ((2 * P1) + (-P0 + P2) * s + (2 * P0 - 5 * P1 + 4 * P2 - P3) * s * s
                 + (-P0 + 3 * P1 - 3 * P2 + P3) * s ** 3)

    def angles(key):
        look = key[2]
        return look if len(look) == 2 else TE.look_at(key[1], look)
    ya, pa = angles(a)
    yb, pb = angles(b)
    while yb - ya > 180:
        yb -= 360
    while ya - yb > 180:
        yb += 360
    return [float(pos[0]), float(pos[1]), float(pos[2]), ya + (yb - ya) * s, pa + (pb - pa) * s, 0.0,
            a[3] + (b[3] - a[3]) * s]


def cer_crowd(i):
    """Todo mundo de pé: as pontas e o anel de cima pulando, os lados batendo palma (período de 12
    quadros: o laço de 24 dos planos parados fecha sem emenda)."""
    def state_of(stand, half, ring):
        beat = (i // 6 + half + ring) % 2
        if stand.name in ("oeste", "leste") or ring == 1:
            return ("pe0", "pe1")[beat]
        return ("palmas0", "palmas1")[beat]
    return state_of


def render_cerimonia(world, plate, i, ss=SS):
    if plate.startswith("descida"):
        row = descida_cam(int(plate[-1]), i)
        world.chair = world.chair_full
        sc = world.scene(row, cer_crowd(i), ss=ss)
        add_flashes(sc, i, every=0.8)
        k = smooth((i - 50) / (DESCIDA_N_LAST - 50))
        (n0, f0), (n1, f1) = DESCIDA_DOF
        return finish(sc, 0.32, 0.36, dof=(n0 + (n1 - n0) * k, f0 + (f1 - f0) * k)), row
    pos, look, fov, roll, dof = CER_STATIC[plate]
    row = cam_row(pos, look, fov, roll)
    world.chair = world.chair_full if plate == "rede" else world.chair_empty   # a IARA desceu com a taça
    sc = world.scene(row, cer_crowd(i), crew=False, ss=ss)
    add_flashes(sc, i, every=0.5 if plate == "imprensa" else 0.8)
    out = finish(sc, 0.32, 0.36, dof=dof)
    world.chair = world.chair_full
    return out, row


DESCIDA_N_LAST = DESCIDA_KEYS[-1][0]
assert DESCIDA_N_LAST + 1 == TC.DESCIDA_N


def crowd_state(plate, i):
    """A pose de cada pedaço da torcida no quadro `i` do vídeo `plate`."""
    def state_of(stand, half, ring):
        if plate == "drone":
            if i < 60:
                return "meio"
            if i < 72:
                return "uuh" if ring == 0 and (i // 4) % 3 == 0 else "meio"
            if i < 150:
                return ("pe0", "pe1")[(i // 8 + half) % 2]
            if i < 196:
                return ("palmas0", "palmas1")[(i // 6 + half) % 2]
            return "meio"
        if plate.startswith("apres"):
            side = int(plate[-1])
            team = half if stand.name in ("norte", "sul") else (0 if stand.name == "oeste" else 1)
            if stand.name == "sul":
                team = 1 - half
            if team == side:
                return ("pe0", "pe1")[(i // 8) % 2]
            return ("palmas0", "palmas1")[(i // 6) % 2]
        return "meio"
    return state_of


def flashes_for(seed=4, n=110):
    """Flashes de celular presos na arquibancada (posição, atraso, período)."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        ring = 0 if rng.random() < 0.7 else 1
        rows = LOW_ROWS if ring == 0 else UP_ROWS
        d, z = rows[rng.randrange(len(rows))]
        side = rng.random()
        if side < 0.45:
            p = (rng.uniform(-200, 2000), 100 - d, z + 30)
        elif side < 0.7:
            p = (rng.uniform(-200, 2000), 900 + d, z + 30)
            if abs(p[0] - TE.TUNNEL_X) < 80 and z < TE.TUNNEL_H + 20:
                continue
        elif side < 0.85:
            p = (END_X[0] - d, rng.uniform(100, 900), z + 30)
        else:
            p = (END_X[1] + d, rng.uniform(100, 900), z + 30)
        out.append((p, rng.randrange(60), rng.randrange(24, 70)))
    return out


FLASHES = flashes_for()


def add_flashes(sc, i, after=0, every=1.0):
    ss = sc.cam.ss
    for p, off, period in FLASHES:
        if i >= after and (i + off) % max(2, int(period * every)) < 2:
            pr = sc.cam.project(p)
            if pr and sc.visible(pr, 40):
                r = max(2.0, min(8.0, 1400 / pr[2])) * ss
                sc.add(glow_disc(r * 2.4, (255, 255, 255), 1.5), (int(pr[0] - r * 2.4), int(pr[1] - r * 2.4)))


CONFETTI = [(146, 136, 232), (226, 80, 70), (236, 188, 62), (240, 240, 240)]


def add_confetti(sc, i, start=70):
    """Papel picado caindo depois que eles saem (só os pedaços longe da câmera: de perto vira borrão)."""
    if i <= start:
        return
    rng = random.Random(9)
    cam = sc.cam
    ss = cam.ss
    for _ in range(320):
        x0, y0 = rng.uniform(340, 1060), rng.uniform(520, 900)
        z0 = rng.uniform(90, 460)
        speed = rng.uniform(1.0, 2.0)
        col = rng.choice(CONFETTI)
        z = z0 - (i - start) * speed
        if z < 0:
            continue
        sway = math.sin((i + x0) * 0.08) * 8
        pr = cam.project((x0 + sway, y0, z))
        if pr is None or pr[2] < 160:
            continue
        X, Y, zc = int(pr[0]), int(pr[1]), pr[2]
        s = max(1, min(3 * ss, round(3.2 * cam.f / zc)))
        w = max(1, round(s * abs(math.sin(i * 0.2 + x0))))
        if 0 <= X < cam.w - w and 0 <= Y < cam.h - s and zc < sc.depth[Y, X]:
            sc.color[Y:Y + s, X:X + w] = col


# ═══════════════════════════════════════════════════════════════════════
#  um quadro de cada vídeo
# ═══════════════════════════════════════════════════════════════════════
def depth_blur(arr, sc, near, far, down=2):
    """Profundidade de campo de câmera de TV: o que está longe (a torcida atrás de quem aparece) fica
    desfocado. Também deixa o quadro bem mais leve no WebP."""
    h, w = arr.shape[:2]
    ss = sc.cam.ss
    dep = sc.depth[::ss, ::ss][:h, :w]
    k = np.where(np.isfinite(dep), np.clip((dep - near) / (far - near), 0, 1), 1.0)
    k = (k * k * (3 - 2 * k))[..., None]
    surf = pygame.surfarray.make_surface(np.clip(arr, 0, 255).astype(np.uint8).transpose(1, 0, 2))
    sizes = [(w // down, h // down), (w // (down * 2), h // (down * 2))]
    for size in sizes:
        surf = pygame.transform.smoothscale(surf, size)
    for size in sizes[-2::-1] + [(w, h)]:
        surf = pygame.transform.smoothscale(surf, size)
    blurred = pygame.surfarray.array3d(surf).transpose(1, 0, 2).astype(np.float32)
    return arr * (1 - k) + blurred * k


def finish(sc, bloom_k=0.32, vig=0.34, threshold=236, dof=None):
    arr = downsample(sc.color, sc.cam.ss)
    if dof:
        arr = depth_blur(arr, sc, *dof)
    if bloom_k:
        arr = bloom(arr, threshold, bloom_k)
    if vig:
        arr = vignette(arr, vig)
    return np.clip(arr, 0, 255).astype(np.uint8)


def render(world, plate, i, ss=SS):
    """O quadro `i` do vídeo `plate`: (imagem 540x960x3, câmera)."""
    if plate == "vestiario":
        row = vestiario_cam(i)
        sc = world.scene(row, ss)
        return finish(sc, 0.3, 0.46), row
    if plate == "drone":
        row = drone_cam(i)
        sc = world.scene(row, crowd_state("drone", i), ss=ss)
        cam = sc.cam
        inside = row[1] > 905 and row[2] < 130
        if inside:                                  # dentro do túnel: lá fora estourado de luz
            mouth = cam.project((TE.TUNNEL_X, 900, 60))
            if mouth:
                out = sc.depth > (mouth[2] + 4)
                sc.color[out] = sc.color[out] * 1.16 + 22
        add_flashes(sc, i, after=40)
        add_confetti(sc, i)
        return finish(sc, 0.5 if inside else 0.32, 0.36, 215 if inside else 236), row
    if plate.startswith("apres"):
        side = int(plate[-1])
        row = apres_cam(side, i)
        sc = world.scene(row, crowd_state(plate, i), crew=False, ss=ss)
        add_flashes(sc, i, every=0.7)
        return finish(sc, 0.32, 0.38, dof=APRES_DOF), row
    if plate in TC.PLATES:
        return render_cerimonia(world, plate, i, ss)
    if plate == "moeda":
        row = moeda_cam(i)
        sc = world.scene(row, crowd_state("moeda", i), ss=ss)
        add_flashes(sc, i, every=1.6)
        return finish(sc, 0.32, 0.34, dof=MOEDA_DOF), row
    raise ValueError(plate)


_WORLDS = {}


def world_for(court_key):
    if court_key not in _WORLDS:
        _WORLDS[court_key] = Vestiario() if court_key is None else Estadio(court_key)
    return _WORLDS[court_key]


def _job(args):
    court_key, plate, frames, out = args
    world = world_for(court_key)
    rows = {}
    from PIL import Image
    for i in frames:
        t = time.time()
        img, row = render(world, plate, i)
        Image.fromarray(img).save(Path(out) / f"{i:04d}.webp", "WEBP", quality=QUALITY, method=5)
        rows[i] = [round(float(v), 3) for v in row]
        print(f"{court_key or 'vestiario'} {plate} {i} {time.time() - t:.1f}s", flush=True)
    return rows


ALL_PLATES = {**TE.PLATES, **TC.PLATES}


def plate_folder(plate, court):
    return TC.plate_dir(plate, court) if plate in TC.PLATES else TE.plate_dir(plate, court)


def generate(courts, plates, jobs):
    tasks = []
    for plate in plates:
        for court in (courts if plate != "vestiario" else [None]):
            folder = plate_folder(plate, court)
            folder.mkdir(parents=True, exist_ok=True)
            for old in folder.glob("*.webp"):
                old.unlink()
            n = ALL_PLATES[plate]
            for k in range(jobs):
                tasks.append(((court, plate, list(range(k, n, jobs)), str(folder)), folder, n))
    with Pool(jobs) as pool:
        results = pool.map(_job, [t[0] for t in tasks], chunksize=1)
    by_folder = {}
    for (args, folder, n), rows in zip(tasks, results):
        by_folder.setdefault(folder, ({}, n))[0].update(rows)
    for folder, (rows, n) in by_folder.items():
        cams = [rows[i] for i in range(n)]
        (folder / "cams.json").write_text(json.dumps({"fps": TE.PLATE_FPS, "size": list(TE.SIZE), "cams": cams},
                                                     separators=(",", ":")), encoding="utf-8")


# ═══════════════════════════════════════════════════════════════════════
#  os sons da torcida (laços de 8 segundos)
# ═══════════════════════════════════════════════════════════════════════
def crowd_loop(seconds=8.0, rate=22050, muffled=False, seed=3):
    rng = np.random.default_rng(seed)
    n = int(seconds * rate)
    noise = rng.standard_normal(n + rate).astype(np.float32)

    def lowpass(x, k):
        y = np.empty_like(x)
        acc = 0.0
        for j in range(len(x)):          # filtro simples de 1 polo (devagar, mas só roda aqui)
            acc += k * (x[j] - acc)
            y[j] = acc
        return y
    base = lowpass(noise, 0.06 if muffled else 0.22)
    t = np.arange(len(base)) / rate
    swell = 0.75 + 0.25 * np.sin(t * 2 * math.pi / seconds) + 0.1 * np.sin(t * 2 * math.pi * 3 / seconds)
    out = base * swell
    # vozes: grupos de "êêê" e "uôô" desafinados (serra com vibrato, como a torcida de gerar_sons.py)
    voices = np.zeros_like(out)
    for _ in range(18):
        f0 = rng.uniform(170, 360)
        start = rng.uniform(0, seconds)
        dur = rng.uniform(0.8, 2.2)
        tt = (t - start) % seconds
        env = np.clip(1 - np.abs(tt - dur / 2) / (dur / 2), 0, 1) ** 1.5
        for _ in range(5):                           # cinco pessoas na mesma nota, cada uma um pouco fora
            f = f0 * rng.uniform(0.95, 1.05) * (1 + rng.uniform(0.01, 0.03) * np.sin(2 * math.pi * 5.5 * t
                                                                                  + rng.uniform(0, 6)))
            phase = np.cumsum(f / rate)
            voices += 0.016 * env * (2 * (phase % 1.0) - 1)
    out += lowpass(voices.astype(np.float32), 0.25)
    if not muffled:                                  # palmas
        for _ in range(int(seconds * 40)):
            p = int(rng.uniform(0, seconds) * rate)
            m = min(len(out) - p, 300)
            out[p:p + m] += rng.standard_normal(m).astype(np.float32) * np.exp(-np.arange(m) / 40) * 0.18
    else:
        out = lowpass(out, 0.05)
    # emenda o fim no começo (laço sem estalo)
    fade = rate // 2
    loop = out[:n].copy()
    loop[:fade] = loop[:fade] * np.linspace(0, 1, fade) + out[n:n + fade] * np.linspace(1, 0, fade)
    loop /= max(1e-6, np.abs(loop).max()) / 0.7
    return (loop * 32767).astype(np.int16), rate


def make_sounds():
    import wave
    from soulstrike import config
    for name, muffled in (("ambiente_estadio", False), ("ambiente_estadio_abafado", True)):
        pcm, rate = crowd_loop(muffled=muffled)
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "x.wav"
            with wave.open(str(wav), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes(pcm.tobytes())
            out = config.SOUNDS_DIR / f"{name}.ogg"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-c:a", "libvorbis", "-q:a", "3",
                            str(out)], check=True)
            print("som:", out)


# ═══════════════════════════════════════════════════════════════════════
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--quadras", default="saibro,grama,soul")
    ap.add_argument("--planos", default=",".join(ALL_PLATES))
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--quadro", help="plano:quadro (com --quadra-de) para gravar só uma imagem")
    ap.add_argument("--quadra-de", default="saibro")
    ap.add_argument("--saida", default="quadro.png")
    ap.add_argument("--ss", type=int, default=SS)
    ap.add_argument("--sons", action="store_true")
    args = ap.parse_args()
    names = {v: k for k, v in TE.COURTS.items()}
    if args.sons:
        make_sounds()
        return
    if args.quadro:
        plate, i = args.quadro.split(":")
        court = None if plate == "vestiario" else names[args.quadra_de]
        t = time.time()
        img, row = render(world_for(court), plate, int(i), ss=args.ss)
        from PIL import Image
        Image.fromarray(img).save(args.saida)
        print(args.saida, row, f"{time.time() - t:.1f}s")
        return
    courts = [names[c] for c in args.quadras.split(",") if c]
    generate(courts, [p for p in args.planos.split(",") if p], args.jobs)


if __name__ == "__main__":
    main()
