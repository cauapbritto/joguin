"""Gera os vídeos do Coliseu das Almas (assets/coliseu/), o começo e o fim do duelo (soulstrike/duelo_coliseu.py).

Usa o motor 3D de tools/gerar_entrada.py (o mesmo da entrada do tênis): o chão é a arte do mapa Coliseu
do próprio jogo (chão e paredes), os pilares sobem em 3D com pedra, as arquibancadas em volta com a
torcida do tênis (de noite, céu roxo do Soul) e tochas na mureta. Ninguém luta nos vídeos: a arena fica
vazia e o jogo desenha os lutadores por cima, usando a câmera de cada quadro (cams.json).

Planos: drone (o mergulho até o meio), apres0 e apres1 (a apresentação de cada lado), subida (até a
câmera de cima, como a do jogo), descida (de cima até o campeão no meio) e volta (a volta no campeão,
com papel picado e flashes).

Uso:
    pip install numpy pillow
    python tools/gerar_coliseu.py                    # tudo (uns 15 minutos com 4 processos)
    python tools/gerar_coliseu.py --planos volta --jobs 4
    python tools/gerar_coliseu.py --quadro volta:120 --saida /tmp/x.png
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

from soulstrike import duelo_coliseu as DC  # noqa: E402

SS = G.SS
QUALITY = G.QUALITY
W, H = DC.SIZE
MW, MH = DC.WORLD
CX, CY = DC.CENTER
PILLAR_H = 120              # pilar comum; paredes compridas ficam mais baixas
LOW_WALL_H = 60
LOOK = "soul"
FOG = ((26, 14, 44), 2200, 5600)
TOP_H = 900 / math.tan(math.radians(31))        # de cima, a arena inteira na largura (como a câmera do jogo)
TOP_ROW = [CX, CY, TOP_H, -90.0, 90.0, 0.0, 62.0]
ORBIT_R = 300


# ═══════════════════════════════════════════════════════════════════════
#  o Coliseu
# ═══════════════════════════════════════════════════════════════════════
def stone(w, h, base, seed):
    rng = random.Random(seed)
    s = pygame.Surface((w, h))
    s.fill(base)
    for y in range(0, h, 16):
        off = 0 if (y // 16) % 2 else 16
        for x in range(-off, w, 32):
            j = rng.randint(-10, 10)
            s.fill(tuple(max(0, min(255, c + j)) for c in base), (x + 1, y + 1, 30, 14))
        s.fill(tuple(max(0, c - 30) for c in base), (0, y, w, 1))
    return Tex.of(s)


def arches():
    """A parede do fundo das arquibancadas: arcos escuros como num coliseu."""
    s = pygame.Surface((128, 128))
    s.fill((78, 68, 56))
    for x in (16, 80):
        pygame.draw.rect(s, (24, 18, 26), (x, 40, 32, 88))
        pygame.draw.circle(s, (24, 18, 26), (x + 16, 40), 16)
    s.fill((60, 52, 42), (0, 0, 128, 10))
    return Tex.of(s)


BANNERS = {0: ("VAI AZUL!", "COLISEU DAS ALMAS", "OLÊ, OLÊ!"), 1: ("VAI VERMELHO!", "LUTEM!", "VAMOS!")}


class Coliseu:
    def __init__(self):
        G.BANNERS = BANNERS             # as faixas da torcida do Coliseu (não as do torneio de tênis)
        g = G.game()
        from soulstrike import arena as AR
        cfg = AR.MAPS_BY_KEY[DC.MAP_KEY]
        ar = AR.Arena(cfg, g.assets)
        full = ar.floor.copy()
        ar.draw_walls(full, G._FakeCam())
        rgb = pygame.surfarray.array3d(full).transpose(1, 0, 2)
        self.floor = Tex(rgb.copy())
        self.tops = [(r, Tex(rgb[r[1]:r[1] + r[3], r[0]:r[0] + r[2]].copy())) for r in cfg.walls]
        self.side = stone(64, 128, (104, 94, 78), 3)
        self.wallt = stone(128, 128, (70, 62, 52), 5)
        self.sky = G.sky_fn(LOOK)
        self.fog = FOG
        a = g.assets
        x0, x1, y0, y1 = -20, MW + 20, -20, MH + 20
        sx, sy = int(x1 - x0 + 2 * G.MITER), int(y1 - y0 + 2 * G.MITER)
        self.stands = [
            Stand("norte", (x0, y0), (x1, y0), (0, -1), Plateia(a, LOOK, sx, 11, left_team=0)),
            Stand("sul", (x1, y1), (x0, y1), (0, 1), Plateia(a, LOOK, sx, 12, left_team=1), shade=0.92),
            Stand("oeste", (x0, y1), (x0, y0), (-1, 0), Plateia(a, LOOK, sy, 13, team=0), shade=0.96),
            Stand("leste", (x1, y0), (x1, y1), (1, 0), Plateia(a, LOOK, sy, 14, team=1), shade=0.88),
        ]
        self.bg_low = G.stand_bg(LOOK, G.ROWS, G.RISE, None)
        self.bg_up = G.stand_bg(LOOK, G.ROWS, G.UP_RISE, None)
        self.static = self._static()
        self.torches = []
        for s in self.stands:
            for k in range(1, int(s.length // 300) + 1):
                self.torches.append(tuple(float(v) for v in s.at(k * 300 - 150, -4, G.WALL_H + 34)))

    def _static(self):
        def light(u, v):            # a arena mais clara no meio (as tochas e a lua), escurecendo nas beiradas
            d = np.sqrt(((u - 0.5) * 1.5) ** 2 + (v - 0.5) ** 2)
            return np.clip(1.45 - d * 1.3, 0.75, 1.45)
        q = [Quad((0, 0, 0), (MW, 0, 0), (0, MH, 0), self.floor, light=light)]
        dark = Tex.solid((20, 16, 24))
        for x0, x1 in ((-3000, -20), (MW + 20, MW + 3000)):
            q.append(Quad((x0, -2000, -0.3), (x1 - x0, 0, 0), (0, MH + 4000, 0), dark))
        for y0, y1 in ((-2000, -20), (MH + 20, MH + 2000)):
            q.append(Quad((-20, y0, -0.3), (MW + 40, 0, 0), (0, y1 - y0, 0), dark))
        for (x, y, w, h), top in self.tops:
            hh = PILLAR_H if max(w, h) <= 200 else LOW_WALL_H
            q.append(Quad((x, y, hh), (w, 0, 0), (0, h, 0), top))
            for o, a, sh in (((x, y + h, hh), (w, 0, 0), 1.0), ((x + w, y + h, hh), (0, -h, 0), 0.8),
                             ((x, y, hh), (0, h, 0), 0.7), ((x + w, y, hh), (-w, 0, 0), 0.6)):
                q.append(Quad(o, a, (0, 0, -hh), self.side, tile=(math.hypot(*a[:2]) / 64, hh / 128), shade=sh))
        E = G.Estadio.__new__(G.Estadio)
        arch = arches()
        for s in self.stands:
            for u0, u1 in s.segments(0, 0, split=False):
                q.append(Quad(s.at(u0, 0, G.WALL_H + 20), s.along * (u1 - u0), vec(0, 0, -(G.WALL_H + 20)),
                              self.wallt, tile=((u1 - u0) / 128, 0.4), shade=s.shade * 0.8))
            d_end = G.LOW_ROWS[-1][0] + G.DEPTH
            z_end = G.LOW_ROWS[-1][1] + G.RISE
            E._slope(q, s, 0, G.WALL_H, d_end, z_end, self.bg_low, s.shade * 0.95)
            led_d = d_end + G.GAP_D
            u0, u1 = s.segments(led_d, 1e9, split=False)[0]
            q.append(Quad(s.at(u0, d_end, z_end), s.along * (u1 - u0), s.out * G.GAP_D, self.wallt,
                          shade=s.shade * 0.7, tile=((u1 - u0) / 128, 0.3)))
            q.append(Quad(s.at(u0, led_d, z_end + G.FASCIA_H), s.along * (u1 - u0), vec(0, 0, -G.FASCIA_H),
                          self.wallt, tile=((u1 - u0) / 128, 0.3), shade=s.shade * 0.9))
            E._slope(q, s, led_d, z_end + G.FASCIA_H, G.STAND_D, G.STAND_TOP - 20, self.bg_up, s.shade * 0.78)
            u0, u1 = s.segments(G.STAND_D + 40, 1e9, split=False)[0]
            q.append(Quad(s.at(u0, G.STAND_D, G.ROOF_Z + 60), s.along * (u1 - u0), vec(0, 0, -(G.ROOF_Z + 60)),
                          arch, tile=((u1 - u0) / 128, 1), shade=s.shade * 0.85))
        return q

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


def torch_glow(sc, world, i):
    ss = sc.cam.ss
    for k, p in enumerate(world.torches):
        pr = sc.cam.project(p)
        if pr and sc.visible(pr, 60):
            fl = 0.8 + 0.2 * math.sin(i * 0.5 + k * 1.7)
            r = max(4.0, min(60.0, 9000 / pr[2])) * fl * ss
            sc.add(G.glow_disc(r, (255, 150, 60), 1.6), (int(pr[0] - r), int(pr[1] - r)))
            r2 = r * 0.35
            sc.add(G.glow_disc(r2, (255, 240, 180), 1.2), (int(pr[0] - r2), int(pr[1] - r2 - r * 0.2)))


FLASHES = None


def flashes(sc, i, every=1.0):
    global FLASHES
    if FLASHES is None:
        rng = random.Random(4)
        FLASHES = []
        for _ in range(110):
            side = rng.randrange(4)
            d = rng.uniform(30, 260)
            z = 40 + d * 0.75
            u = rng.random()
            p = ((u * MW, -20 - d, z), (u * MW, MH + 20 + d, z), (-20 - d, u * MH, z), (MW + 20 + d, u * MH, z))[side]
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
        x0, y0 = rng.uniform(CX - 700, CX + 700), rng.uniform(CY - 450, CY + 450)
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
#  as câmeras
# ═══════════════════════════════════════════════════════════════════════
def drone_cam(i):
    t = smooth(i / (DC.PLATES["drone"] - 1))
    ang = math.radians(-60 + 70 * t)
    rad = 2300 - 1300 * t
    pos = (CX + math.cos(ang) * rad, CY + 900 * (1 - t) + math.sin(ang) * rad * 0.2 + 500 * t, 900 - 640 * t)
    return cam_row(pos, (CX, CY, 40 * t), 60)


def apres_cam(side, i):
    t = smooth(i / (DC.PLATES[f"apres{side}"] - 1))
    fx, fy = DC.SPOTS[side]
    sx = 1 if side == 0 else -1
    pos = (fx + sx * (280 - 60 * t), fy + 400 - 80 * t, 100 - 15 * t)
    return cam_row(pos, (fx - sx * 80, fy, 64), 44 - 2 * t)          # o lutador de um lado, a faixa de TV do outro


def path_row(pos, target, fov):
    """Câmera olhando de `pos` para `target`; bem em cima do alvo, de norte para cima (como o jogo)."""
    if math.hypot(pos[0] - target[0], pos[1] - target[1]) < 1.0:
        return [pos[0], pos[1], pos[2], -90.0, 90.0, 0.0, fov]
    return cam_row(pos, target, fov)


def subida_cam(i):
    t = smooth(i / (DC.PLATES["subida"] - 1))
    pos = lerp((CX, CY + 640, 230), (CX, CY, TOP_H), t)
    pos = (pos[0], max(CY + 0.0, pos[1]), pos[2])
    target = lerp((CX, CY, 30), (CX, CY - 1, 0), t)
    fov = 60 + 2 * t
    if i == DC.PLATES["subida"] - 1:
        return list(TOP_ROW)
    return path_row(pos, target, fov)


VOLTA_START = ((CX, CY + ORBIT_R, 110), (CX, CY, 56), 48.0)


def descida_cam(i):
    t = smooth(i / (DC.PLATES["descida"] - 1))
    if i == 0:
        return list(TOP_ROW)
    pos = lerp((CX, CY + 1, TOP_H), VOLTA_START[0], t)
    target = lerp((CX, CY, 0), VOLTA_START[1], t)
    return path_row(pos, target, 62 - (62 - VOLTA_START[2]) * t)


def volta_cam(i):
    t = i / (DC.PLATES["volta"] - 1)
    ang = math.radians(90 - 120 * smooth(t))
    r = ORBIT_R + 40 * t
    pos = (CX + math.cos(ang) * r, CY + math.sin(ang) * r, 110 + 40 * t)
    return cam_row(pos, (CX, CY, 56), 48)


CAMS = {"drone": drone_cam, "apres0": lambda i: apres_cam(0, i), "apres1": lambda i: apres_cam(1, i),
        "subida": subida_cam, "descida": descida_cam, "volta": volta_cam}


# ═══════════════════════════════════════════════════════════════════════
#  a torcida de cada plano
# ═══════════════════════════════════════════════════════════════════════
def idle(s, ring, i):
    return ("esq", "meio", "dir")[(i // 20 + ring + len(s.name)) % 3] if i % 40 < 30 else "uuh"


def jump(ring, i):
    return "pe0" if (i // 6 + ring) % 2 else "pe1"


def crowd_state(plate, i):
    def st(s, half, ring):
        if plate == "drone":
            return jump(ring, i) if i > 70 else idle(s, ring, i)
        if plate in ("apres0", "apres1"):
            return jump(ring, i) if half == int(plate[-1]) and i > 6 else idle(s, ring, i)
        if plate == "subida":
            return jump(ring, i)
        if plate == "descida":
            return jump(ring, i + half)
        return ("palmas0", "palmas1")[(i // 5 + ring) % 2] if (i // 40) % 3 == 2 else jump(ring, i + half)
    return st


# ═══════════════════════════════════════════════════════════════════════
#  um quadro
# ═══════════════════════════════════════════════════════════════════════
APRES_DOF = (420, 1400)
_WORLD = None


def world():
    global _WORLD
    if _WORLD is None:
        _WORLD = Coliseu()
    return _WORLD


def render(plate, i, ss=SS):
    w = world()
    row = CAMS[plate](i)
    sc = w.scene(row, crowd_state(plate, i), ss)
    torch_glow(sc, w, i)
    dof = None
    if plate in ("apres0", "apres1"):
        flashes(sc, i, every=0.7)
        dof = APRES_DOF
    elif plate in ("descida", "volta"):
        flashes(sc, i, every=0.6)
        confetti(sc, i + (DC.PLATES["descida"] if plate == "volta" else 0))
    elif plate == "subida":
        flashes(sc, i, every=1.2)
    return G.finish(sc, 0.34, 0.36, dof=dof), row


def _job(args):
    plate, i, folder = args
    out = Path(folder) / f"{i:04d}.webp"
    arr, row = render(plate, i)
    from PIL import Image
    Image.fromarray(arr).save(out, "WEBP", quality=QUALITY, method=4)
    return i, [round(float(v), 3) for v in row]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--planos", default=",".join(DC.PLATES))
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 0))
    ap.add_argument("--quadro", help="plano:quadro (um só, em PNG)")
    ap.add_argument("--saida", default="/tmp/coliseu.png")
    args = ap.parse_args()
    if args.quadro:
        plate, i = args.quadro.split(":")
        arr, _ = render(plate, int(i))
        from PIL import Image
        Image.fromarray(arr).save(args.saida)
        print(args.saida)
        return
    for plate in args.planos.split(","):
        n = DC.PLATES[plate]
        folder = DC.plate_dir(plate)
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
