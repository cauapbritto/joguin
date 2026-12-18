"""Gera os vídeos do Estádio Soul Strike (assets/estadio/), o começo e o fim do futebol
(soulstrike/futebol_estadio.py).

Usa o motor 3D de tools/gerar_entrada.py (o mesmo da entrada do tênis e do Coliseu do duelo): o chão é o
campo de futebol do próprio jogo (gramado, linhas e muros), as traves sobem em 3D com rede, as
arquibancadas em volta têm a torcida do tênis (de dia, gramado), o telão no meio da arquibancada de cima e
o túnel do vestiário no meio da arquibancada de baixo, com os quadros do Hall da Fama. Ninguém joga nos
vídeos: o campo fica vazio e o jogo desenha por cima os jogadores, a IARA, a bola, a moeda e a taça, com a
câmera de cada quadro (cams.json).

Planos: drone (do alto até o gramado), tunel (atrás dos times andando no túnel), saida (a boca do túnel,
vista do gramado), apres0 e apres1 (cada time perfilado no meio-campo), moeda (o círculo central), subida
(até a câmera de cima, como a do jogo), descida (de cima até o meio-campo), taca (a volta devagar nos
campeões, com papel picado e flashes) e imprensa (atrás da fila de fotógrafos).

Uso:
    pip install numpy pillow
    python tools/gerar_estadio_futebol.py                     # tudo (uns 25 minutos com 4 processos)
    python tools/gerar_estadio_futebol.py --planos taca --jobs 4
    python tools/gerar_estadio_futebol.py --quadro moeda:40 --saida /tmp/x.png
"""
import argparse
import json
import math
import os
import random
import sys
import time
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gerar_entrada as G  # noqa: E402  (o motor 3D e a torcida; também ajeita o pygame sem janela)
import numpy as np  # noqa: E402
import pygame  # noqa: E402
from gerar_entrada import Cam3, Plateia, Quad, Scene, Stand, Tex, cam_row, lerp, smooth, vec  # noqa: E402

from soulstrike import futebol_estadio as FE  # noqa: E402

SS = G.SS
QUALITY = G.QUALITY
W, H = FE.SIZE
MW, MH = FE.W, FE.H
CX, CY = FE.CX, FE.CY
LOOK = "grama"
TX, TW, TH, TL = FE.TUNNEL_X, FE.TUNNEL_W, FE.TUNNEL_H, FE.TUNNEL_LEN
Y0 = FE.MOUTH_Y
TOP_H = (MW / 2 + 40) / math.tan(math.radians(31))      # de cima, o campo inteiro na largura
TOP_ROW = [CX, CY, TOP_H, -90.0, 90.0, 0.0, 62.0]
GOAL_H, GOAL_D = 64, 46


# ═══════════════════════════════════════════════════════════════════════
#  o estádio
# ═══════════════════════════════════════════════════════════════════════
class Estadio:
    def __init__(self):
        g = G.game()
        from soulstrike import arena as AR
        from soulstrike.data import CHARACTERS
        cfg = AR.MAPS_BY_KEY[AR.SOCCER_MAP]
        ar = AR.Arena(cfg, g.assets)
        full = ar.floor.copy()
        ar.draw_walls(full, G._FakeCam())
        rgb = pygame.surfarray.array3d(full).transpose(1, 0, 2)
        self.floor = Tex(rgb.copy())
        self.outer = Tex(rgb[300:364, 300:364].copy())
        a = g.assets
        self.sky = G.sky_fn(LOOK)
        self.fog = G.FOGS[LOOK]
        x0, x1, y0, y1 = -20, MW + 20, -20, MH + 20
        sx, sy = int(x1 - x0 + 2 * G.MITER), int(y1 - y0 + 2 * G.MITER)
        hole = (x1 - (TX + TW / 2), x1 - (TX - TW / 2), TH + 10)
        self.stands = [
            Stand("norte", (x0, y0), (x1, y0), (0, -1), Plateia(a, LOOK, sx, 11, left_team=0)),
            Stand("sul", (x1, y1), (x0, y1), (0, 1), Plateia(a, LOOK, sx, 12, left_team=1), shade=0.92,
                  holes=[hole]),
            Stand("oeste", (x0, y1), (x0, y0), (-1, 0), Plateia(a, LOOK, sy, 13, team=0), shade=0.96),
            Stand("leste", (x1, y0), (x1, y1), (1, 0), Plateia(a, LOOK, sy, 14, team=1), shade=0.88),
        ]
        self.bg_low = G.stand_bg(LOOK, G.ROWS, G.RISE, None)
        self.bg_up = G.stand_bg(LOOK, G.ROWS, G.UP_RISE, None)
        self.ads = {s.name: G.ads_tex(a, int(s.length)) for s in self.stands}
        self.led = led_tex(a)
        self.board = board_tex(a)
        self.tunnel = G.tunnel_texes(LOOK)
        names = {c.key: c.name for c in CHARACTERS}
        self.posters = [G.poster(a, k, names.get(k, k)) for k in ("aryel", "cauanzera", "borba", "albeguinio",
                                                                 "tita", "ninja")]
        sign = pygame.Surface((96, 16))
        sign.fill((22, 20, 30))
        t = a.text("CAMPO", 8, (236, 188, 62))
        sign.blit(t, t.get_rect(center=(48, 8)))
        self.sign = Tex.of(sign, mip=False)
        self.static = self._static()

    def _static(self):
        q = [Quad((0, 0, 0), (MW, 0, 0), (0, MH, 0), self.floor)]
        for x0, x1 in ((-3000, 0), (MW, MW + 3000)):
            q.append(Quad((x0, -2000, -0.2), (x1 - x0, 0, 0), (0, MH + 4000, 0), self.outer,
                          tile=((x1 - x0) / 64, (MH + 4000) / 64)))
        for y0, y1 in ((-2000, 0), (MH, MH + 2000)):
            q.append(Quad((0, y0, -0.2), (MW, 0, 0), (0, y1 - y0, 0), self.outer, tile=(MW / 64, (y1 - y0) / 64)))
        # as arquibancadas do tênis (Estadio._stand_static), com o túnel e o telão nos lugares do futebol
        E = G.Estadio.__new__(G.Estadio)
        E.ads, E.led, E.board, E.bg_low, E.bg_up = self.ads, self.led, self.board, self.bg_low, self.bg_up
        old = G.TE.TUNNEL_H, G.TE.NET_X
        G.TE.TUNNEL_H = TH
        G.TE.NET_X = CX + 20 + G.END_X[0] - 100          # o telão no meio da arquibancada de cima
        try:
            for s in self.stands:
                E._stand_static(q, s)
        finally:
            G.TE.TUNNEL_H, G.TE.NET_X = old
        self._goals(q)
        self._tunnel(q)
        return q

    def _goals(self, q):
        from soulstrike.arena import Pitch
        white = Tex.solid((246, 246, 246))
        net = G.net_tex()
        for x, back in ((Pitch.LINE, -1), (Pitch.W - Pitch.LINE, 1)):
            y0, y1 = Pitch.GOAL_TOP, Pitch.GOAL_BOTTOM
            for y in (y0, y1):
                q.append(Quad((x - 3, y, GOAL_H), (6, 0, 0), (0, 0, -GOAL_H), white))
                q.append(Quad((x, y - 3, GOAL_H), (0, 6, 0), (0, 0, -GOAL_H), white, shade=0.85))
            q.append(Quad((x, y0, GOAL_H + 3), (0, y1 - y0, 0), (0, 0, -6), white))
            q.append(Quad((x - 3, y0, GOAL_H + 3), (6, 0, 0), (0, y1 - y0, 0), white))
            bx = x + back * GOAL_D
            q.append(Quad((bx, y0, GOAL_H * 0.55), (0, y1 - y0, 0), (0, 0, -GOAL_H * 0.55), net, mul=True))
            q.append(Quad((x, y0, GOAL_H), (bx - x, 0, -GOAL_H * 0.45), (0, y1 - y0, 0), net, mul=True))
            for y in (y0, y1):
                q.append(Quad((x, y, GOAL_H), (bx - x, 0, -GOAL_H * 0.45), (0, 0, -GOAL_H * 0.55), net, mul=True))

    def _tunnel(self, q):
        wall, floor, ceil = self.tunnel
        x0, x1 = TX - TW / 2, TX + TW / 2
        y1 = Y0 + TL

        def dark(u, v):
            return np.clip(1.05 - v * 0.8, 0.22, 1.0)

        def dark_u(u, v):
            return np.clip(1.05 - u * 0.8, 0.22, 1.0)
        q.append(Quad((x0, Y0 - 20, 0.05), (x1 - x0, 0, 0), (0, TL + 20, 0), floor, tile=(1, TL / 64), light=dark))
        q.append(Quad((x0, Y0, TH), (0, TL, 0), (0, 0, -TH), wall, tile=(TL / 128, 1), light=dark_u))
        q.append(Quad((x1, Y0, TH), (0, TL, 0), (0, 0, -TH), wall, tile=(TL / 128, 1), light=dark_u))
        q.append(Quad((x0, Y0, TH), (x1 - x0, 0, 0), (0, TL, 0), ceil, tile=(1, TL / 64), light=dark))
        q.append(Quad((x0, y1, TH), (x1 - x0, 0, 0), (0, 0, -TH), Tex.solid((8, 8, 10))))
        for i, tex in enumerate(self.posters):
            side, k = i % 2, i // 2
            y = Y0 + 90 + k * 120
            x = x0 + 0.6 if side == 0 else x1 - 0.6
            a = (0, -46, 0) if side == 0 else (0, 46, 0)
            o = (x, y + 46, 104) if side == 0 else (x, y, 104)
            q.append(Quad(o, a, (0, 0, -58), tex))
        frame = Tex.solid((70, 66, 80))
        q.append(Quad((x0 - 8, Y0 - 1, TH + 8), (x1 - x0 + 16, 0, 0), (0, 0, -8), frame))
        for x in (x0 - 8, x1):
            q.append(Quad((x, Y0 - 1, TH + 8), (8, 0, 0), (0, 0, -(TH + 8)), frame))
        q.append(Quad((x1 + 6, Y0 - 2, TH + 24), (-(x1 - x0 + 12), 0, 0), (0, 0, -16), self.sign))
        # a laje em cima do túnel (onde a arquibancada de baixo foi cortada para a boca)
        q.append(Quad((x0 - 8, Y0 - 1, TH + 8), (x1 - x0 + 16, 0, 0), (0, 180, 0), Tex.solid((62, 58, 72))))

    def crowd_quads(self, state_of):
        return G.Estadio.crowd_quads(self, state_of)

    def scene(self, row, state_of, ss=SS):
        sc = Scene(Cam3(row, ss), sky=self.sky, fog=self.fog)
        for q in self.static:
            sc.quad(q)
        for q in self.crowd_quads(state_of):
            sc.quad(q)
        sc.flush()
        return sc


def led_tex(a):
    s = pygame.Surface((700, 18))
    s.fill((8, 8, 14))
    x, i = 10, 0
    for w in ("SOUL STRIKE", "FUTEBOL", "IARA", "CACOS", "AZUL x VERMELHO", "GOOOL!"):
        img = a.text(w, 12, (240, 240, 232) if i % 2 == 0 else (120, 230, 140))
        s.blit(img, (x, 3))
        x += img.get_width() + 40
        i += 1
    return Tex.of(s)


def board_tex(a):
    s = pygame.Surface((360, 150))
    s.fill((10, 10, 16))
    pygame.draw.rect(s, (60, 58, 70), s.get_rect(), 4)
    pygame.draw.rect(s, (24, 24, 34), (8, 8, 344, 134))
    for txt, size, col, x, y in (("ESTÁDIO SOUL STRIKE", 16, (240, 240, 232), 180, 34),
                                 ("AZUL", 24, (90, 140, 240), 80, 78), ("x", 16, (240, 240, 232), 160, 78),
                                 ("VERMELHO", 24, (230, 80, 70), 250, 78), ("BOM JOGO!", 8, (120, 230, 140), 180, 118)):
        t = a.text(txt, size, col)
        s.blit(t, t.get_rect(center=(x, y)))
    for x in range(12, 348, 6):
        s.fill((0, 0, 0), (x, 8, 1, 134))
    return Tex.of(s)


# ═══════════════════════════════════════════════════════════════════════
#  as câmeras
# ═══════════════════════════════════════════════════════════════════════
def path_row(pos, target, fov):
    """Câmera olhando de `pos` para `target`; bem em cima do alvo, de norte para cima (como o jogo)."""
    if math.hypot(pos[0] - target[0], pos[1] - target[1]) < 1.0:
        return [pos[0], pos[1], pos[2], -90.0, 90.0, 0.0, fov]
    return cam_row(pos, target, fov)


def drone_cam(i):
    t = smooth(i / (FE.PLATES["drone"] - 1))
    x = lerp((CX - 1900, CY + 2300, 0), (CX - 380, CY + 520, 0), t)
    z = 1300 + (220 - 1300) * t ** 1.8
    target = lerp((CX, CY - 100, 0), (CX, CY, 30), t)
    return cam_row((x[0], x[1], z), target, 60 - 4 * t)


def tunel_cam(i):
    return cam_row((TX + 6, Y0 + 575 - FE.WALK * i, 78), (TX, Y0 - 200 - FE.WALK * i, 58), 62)


def saida_cam(i):
    t = smooth(i / (FE.PLATES["saida"] - 1))
    pos = (TX + 330 - 60 * t, Y0 - 420 - 40 * t, 70)
    target = lerp((TX - 90, Y0 + 20, 66), (TX - 40, Y0 - 260, 56), t)
    return cam_row(pos, target, 50)


def apres_cam(side, i):
    t = smooth(i / (FE.PLATES[f"apres{side}"] - 1))
    xc = FE.LINEUP_X[side]
    sgn = 1 if side == 0 else -1
    pos = (xc + sgn * (60 - 20 * t), FE.LINEUP_Y + 380 - 70 * t, 64 - 4 * t)
    return cam_row(pos, (xc, FE.LINEUP_Y, 56), 40)


MOEDA_END = ((CX + 10, CY + 410, 62), (CX, CY, 62), 44.0)


def moeda_cam(i):
    t = smooth(i / (FE.PLATES["moeda"] - 1))
    pos = lerp((CX + 10, CY + 480, 60), MOEDA_END[0], t)
    return cam_row(pos, MOEDA_END[1], MOEDA_END[2])


def subida_cam(i):
    n = FE.PLATES["subida"]
    if i == n - 1:
        return list(TOP_ROW)
    t = smooth(i / (n - 1))
    pos = lerp(MOEDA_END[0], (CX, CY, TOP_H), t)
    pos = (pos[0], max(CY + 0.0, pos[1]), pos[2])
    target = lerp(MOEDA_END[1], (CX, CY - 1, 0), t)
    return path_row(pos, target, MOEDA_END[2] + (62 - MOEDA_END[2]) * t)


PIVOT = (CX + 30, CY - 20, 60)
ORBIT = (490.0, 110.0, 100.0)       # raio, ângulo (graus) e altura do começo da volta na taça


def taca_cam(i):
    t = i / (FE.PLATES["taca"] - 1)
    r0, a0, z0 = ORBIT
    ang = math.radians(a0 - 40 * smooth(t))
    r = r0 - 60 * t
    pos = (PIVOT[0] + math.cos(ang) * r, PIVOT[1] + math.sin(ang) * r, z0 + 20 * t)
    return cam_row(pos, PIVOT, 50)


def descida_cam(i):
    n = FE.PLATES["descida"]
    if i == 0:
        return list(TOP_ROW)
    if i == n - 1:
        return taca_cam(0)
    t = smooth(i / (n - 1))
    r0, a0, z0 = ORBIT
    end = (PIVOT[0] + math.cos(math.radians(a0)) * r0, PIVOT[1] + math.sin(math.radians(a0)) * r0, z0)
    pos = lerp((CX, CY + 1, TOP_H), end, t)
    target = lerp((CX, CY, 0), PIVOT, t)
    return path_row(pos, target, 62 - 12 * t)


def imprensa_cam(i):
    t = smooth(i / (FE.PLATES["imprensa"] - 1))
    fx, fy = FE.FOTO
    return cam_row((fx + 4, fy + 342 - 12 * t, 80), (fx, fy, 70), 48)


CAMS = {"drone": drone_cam, "tunel": tunel_cam, "saida": saida_cam, "apres0": lambda i: apres_cam(0, i),
        "apres1": lambda i: apres_cam(1, i), "moeda": moeda_cam, "subida": subida_cam, "descida": descida_cam,
        "taca": taca_cam, "imprensa": imprensa_cam}


# ═══════════════════════════════════════════════════════════════════════
#  a torcida de cada plano
# ═══════════════════════════════════════════════════════════════════════
def idle(s, ring, i):
    return ("esq", "meio", "dir")[(i // 20 + ring + len(s.name)) % 3] if i % 40 < 30 else "uuh"


def jump(ring, i):
    return "pe0" if (i // 6 + ring) % 2 else "pe1"


def team_of(s, half):
    if s.name == "oeste":
        return 0
    if s.name == "leste":
        return 1
    return half if s.name == "norte" else 1 - half


def crowd_state(plate, i):
    def st(s, half, ring):
        if plate == "drone":
            return jump(ring, i) if i > 70 else idle(s, ring, i)
        if plate == "tunel":
            return idle(s, ring, i)
        if plate == "saida":
            return jump(ring, i)
        if plate in ("apres0", "apres1"):
            return jump(ring, i) if team_of(s, half) == int(plate[-1]) and i > 6 else idle(s, ring, i)
        if plate == "moeda":
            return "uuh" if 14 <= i < 50 else (jump(ring, i) if i >= 56 else idle(s, ring, i))
        if plate == "subida":
            return jump(ring, i)
        if plate == "descida":
            return jump(ring, i + half)
        return ("palmas0", "palmas1")[(i // 5 + ring) % 2] if (i // 40) % 3 == 2 else jump(ring, i + half)
    return st


FLASHES = None


def flashes(sc, i, every=1.0):
    global FLASHES
    if FLASHES is None:
        rng = random.Random(4)
        FLASHES = []
        for _ in range(140):
            side = rng.randrange(4)
            d = rng.uniform(30, 260)
            z = 40 + d * 0.75
            u = rng.random()
            p = ((u * MW, -20 - d, z), (u * MW, MH + 20 + d, z), (-20 - d, u * MH, z), (MW + 20 + d, u * MH, z))[side]
            if side == 1 and abs(p[0] - TX) < TW / 2 + 30 and z < TH + 30:
                continue
            FLASHES.append((p, rng.randrange(60), rng.randint(14, 40)))
    ss = sc.cam.ss
    for p, off, period in FLASHES:
        if (i + off) % max(2, int(period * every)) < 2:
            pr = sc.cam.project(p)
            if pr and sc.visible(pr, 40):
                r = max(2.0, min(8.0, 1400 / pr[2])) * ss
                sc.add(G.glow_disc(r * 2.4, (255, 255, 255), 1.5), (int(pr[0] - r * 2.4), int(pr[1] - r * 2.4)))


def confetti(sc, i, start=4):
    if i <= start:
        return
    rng = random.Random(9)
    cam = sc.cam
    ss = cam.ss
    for _ in range(420):
        x0, y0 = rng.uniform(CX - 800, CX + 800), rng.uniform(CY - 500, CY + 450)
        z0 = rng.uniform(150, 650)
        speed = rng.uniform(1.0, 2.0)
        col = rng.choice(G.CONFETTI)
        z = (z0 - (i - start) * speed) % 650
        pr = cam.project((x0 + math.sin((i + x0) * 0.08) * 8, y0, z))
        if pr is None or pr[2] < 140:
            continue
        X, Y, zc = int(pr[0]), int(pr[1]), pr[2]
        s = max(1, min(3 * ss, round(3.2 * cam.f / zc)))
        wd = max(1, round(s * abs(math.sin(i * 0.2 + x0))))
        if 0 <= X < cam.w - wd and 0 <= Y < cam.h - s and zc < sc.depth[Y, X]:
            sc.color[Y:Y + s, X:X + wd] = col


# ═══════════════════════════════════════════════════════════════════════
#  um quadro
# ═══════════════════════════════════════════════════════════════════════
DOF = {"apres0": (560, 1500), "apres1": (560, 1500), "moeda": (520, 1300), "taca": (640, 1700),
       "imprensa": (460, 1200)}
_WORLD = None


def world():
    global _WORLD
    if _WORLD is None:
        _WORLD = Estadio()
    return _WORLD


def inside_tunnel(row):
    x, y, z = row[:3]
    return y > Y0 + 5 and abs(x - TX) < TW / 2 and z < TH


def render(plate, i, ss=SS):
    w = world()
    row = CAMS[plate](i)
    sc = w.scene(row, crowd_state(plate, i), ss)
    inside = inside_tunnel(row)
    if inside:                                  # dentro do túnel: lá fora estourado de luz
        mouth = sc.cam.project((TX, Y0, 60))
        if mouth:
            out = sc.depth > (mouth[2] + 4)
            sc.color[out] = sc.color[out] * 1.16 + 22
    if plate in ("drone", "saida", "subida"):
        flashes(sc, i, every=1.0 if plate == "drone" else 0.7)
    elif plate in ("apres0", "apres1", "moeda"):
        flashes(sc, i, every=0.8)
    elif plate in ("descida", "taca"):
        flashes(sc, i, every=0.6)
        if plate == "taca":
            confetti(sc, i - FE.LIFT + 40, start=40)
    elif plate == "imprensa":
        flashes(sc, i, every=0.5)
    return G.finish(sc, 0.5 if inside else 0.32, 0.42 if inside else 0.34, 215 if inside else 236,
                    dof=DOF.get(plate)), row


def _job(args):
    plate, i, folder = args
    out = Path(folder) / f"{i:04d}.webp"
    arr, row = render(plate, i)
    from PIL import Image
    Image.fromarray(arr).save(out, "WEBP", quality=QUALITY, method=4)
    return i, [round(float(v), 3) for v in row]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--planos", default=",".join(FE.PLATES))
    ap.add_argument("--jobs", type=int, default=max(1, os.cpu_count() or 2))
    ap.add_argument("--quadro", help="plano:quadro (um só, em PNG)")
    ap.add_argument("--saida", default="/tmp/estadio.png")
    args = ap.parse_args()
    if args.quadro:
        plate, i = args.quadro.split(":")
        arr, _ = render(plate, int(i))
        from PIL import Image
        Image.fromarray(arr).save(args.saida)
        print(args.saida)
        return
    for plate in args.planos.split(","):
        n = FE.PLATES[plate]
        folder = FE.plate_dir(plate)
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.webp"):
            old.unlink()
        t0 = time.time()
        with Pool(args.jobs) as pool:
            rows = dict(pool.map(_job, [(plate, i, str(folder)) for i in range(n)], chunksize=2))
        cams = [rows[i] for i in range(n)]
        (folder / "cams.json").write_text(json.dumps({"size": [W, H], "fps": 30, "cams": cams}), encoding="utf-8")
        print(f"{plate}: {n} quadros em {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
