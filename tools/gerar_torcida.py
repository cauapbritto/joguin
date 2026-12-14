"""O estádio do tênis desenhado como os heróis (Scale2x + volume + contorno fino, o mesmo caminho de
tools/gerar_pecas.py): a torcida, os gandulas, os juízes de linha e os fotógrafos.

Uso (na raiz do repositório):  python tools/gerar_torcida.py

Sai em assets/pecas/:
  torcida.png / torcida.json   os torcedores do saibro: uma linha por torcedor (pele, cabelo, roupa e acessório
                               sorteados), uma coluna por quadro: de frente (arquibancada de cima) e de
                               costas (a de baixo), cada um em ESTADOS (olhando para a esquerda, para o
                               meio e para a direita, as duas palmas, de pé com os braços para cima e o
                               "uuh" com as mãos na cabeça). Sentados: o colo fica na base do quadro.
  torcida_grama.png / .json    a torcida da grama: roupa clara e muito chapéu de sol
  torcida_soul.png / .json     a torcida da quadra Soul, à noite: roupa escura e bastão luminoso
  gandula_<cor>_<pose><n>.png   o gandula (2 tons de pele): agachado e de pé (de frente), correndo,
                               pegando a bola e jogando a bola (de lado, olhando para a direita)
  juiz_linha_<pose><n>.png      o juiz de linha sentado na cadeirinha (e com o braço para cima no FORA)
  fotografo_<pose>0.png         o fotógrafo agachado (mirando a câmera ou olhando o jogo)
"""
import json
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame  # noqa: E402

import gerar_pecas as P  # noqa: E402
from gerar_sprites import EYE, shade  # noqa: E402
from soulstrike import theme  # noqa: E402

OUT = ROOT / "assets" / "pecas"
B = P.B

# ═════════════════════════════════════════════
#  Torcida
# ═════════════════════════════════════════════
FAN_W, FAN_H = 16, 22            # desenho base (o arquivo sai no dobro: 32 x 44)
STATES = ("esq", "meio", "dir", "palmas0", "palmas1", "pe0", "pe1", "uuh")
VIEWS = ("frente", "costas")
FANS = 40                        # torcedores diferentes
SEED = 66

SKINS = ((236, 196, 160), (214, 160, 118), (178, 120, 84), (138, 90, 60), (100, 64, 44), (244, 210, 180))
HAIRS = ((34, 28, 34), (84, 52, 32), (204, 164, 84), (150, 66, 40), (70, 66, 76), (210, 210, 214))
STYLES = ("curto", "curto", "longo", "careca", "black", "coque", "rabo", "cacheado")
EXTRAS = ("nada", "nada", "nada", "bone", "chapeu", "oculos", "viseira")
CAPS = ((40, 70, 150), (200, 50, 50), (236, 236, 226), (40, 40, 46), (240, 180, 40), (60, 140, 80))
STRAW = (226, 196, 120)
PANTS = ((60, 80, 130), (46, 46, 56), (150, 130, 96), (90, 100, 120), (236, 236, 226))
OTHER_SHIRTS = ((236, 188, 62), (90, 170, 100), (236, 236, 226), (150, 90, 200), (240, 140, 60),
                (50, 50, 60), (230, 120, 170), (70, 170, 180))
MOUTH = (150, 70, 66)
OPEN = (70, 30, 40)

# grama: roupa clara, chapéu de sol e viseira
LIGHT_SHIRTS = ((244, 244, 236), (250, 236, 200), (200, 228, 250), (226, 248, 208), (250, 220, 230),
                (236, 226, 250), (250, 246, 180), (214, 240, 236))
LIGHT_PANTS = ((236, 236, 226), (214, 196, 150), (170, 196, 226), (240, 230, 206), (150, 170, 130))
EXTRAS_GRAMA = ("chapeu", "chapeu", "chapeu", "viseira", "viseira", "oculos", "bone", "nada")
LIGHT_CAPS = ((244, 244, 236), (200, 228, 250), (240, 220, 140), (60, 140, 80))
# Soul: roupa escura, luz de noite (tudo um pouco mais escuro e roxo) e o bastão luminoso
DARK_SHIRTS = ((44, 40, 60), (30, 30, 40), (70, 34, 96), (24, 22, 32), (50, 56, 76), (90, 40, 70))
DARK_PANTS = ((30, 30, 40), (40, 44, 60), (24, 22, 30), (56, 50, 70))
EXTRAS_SOUL = ("nada", "nada", "nada", "bone", "oculos", "nada")
STICKS = ((80, 255, 240), (255, 90, 220), (160, 255, 80), (200, 140, 255), (255, 210, 70))
STICK_TIP = (255, 255, 255)
LOOKS = ("saibro", "grama", "soul")
FILES = {"saibro": "torcida", "grama": "torcida_grama", "soul": "torcida_soul"}


def _mix(c, other, k):
    return tuple(round(a + (b - a) * k) for a, b in zip(c, other))


def _night(c):
    """A cor sob a luz da noite da quadra Soul."""
    return (round(c[0] * 0.72) + 6, round(c[1] * 0.66), min(255, round(c[2] * 0.86) + 14))


def _team_shirts(team, look="saibro"):
    base = theme.TEAM_COLORS[team]
    if look == "grama":                             # a cor do time, clarinha
        base = _mix(base, (255, 255, 255), 0.35)
    elif look == "soul":
        base = shade(base, -18)
    return (base, shade(base, -14), shade(base, 10))


def fan_specs(look="saibro"):
    """Os 40 torcedores de cada quadra (sempre os mesmos): 14 de azul (time 0), 14 de vermelho (time 1) e
    12 com outras cores. Uns poucos de cada time levam bandeirinha (desenhada no jogo, na cor do time).
    Na grama a roupa é clara e quase todo mundo usa chapéu de sol ou viseira; na quadra Soul a roupa é
    escura e 3 em cada 4 balançam um bastão luminoso."""
    rng = random.Random(SEED + LOOKS.index(look))
    others = {"grama": LIGHT_SHIRTS, "soul": DARK_SHIRTS}.get(look, OTHER_SHIRTS)
    extras = {"grama": EXTRAS_GRAMA, "soul": EXTRAS_SOUL}.get(look, EXTRAS)
    pants = {"grama": LIGHT_PANTS, "soul": DARK_PANTS}.get(look, PANTS)
    caps = LIGHT_CAPS if look == "grama" else CAPS
    specs = []
    for i in range(FANS):
        team = 0 if i < 14 else 1 if i < 28 else None
        if team is None:
            shirt = others[i % len(others)]
        else:
            shirt = _team_shirts(team, look)[i % 3]
        style = rng.choice(STYLES)
        extra = rng.choice(extras)
        if style == "black" and extra in ("bone", "chapeu", "viseira"):
            extra = "nada"
        spec = {
            "time": team,
            "tw": rng.choice((6, 8, 8, 10)),                # magro, médio, largo
            "skin": rng.choice(SKINS),
            "hair": rng.choice(HAIRS),
            "style": style,
            "extra": extra,
            "cap": rng.choice(caps),
            "shirt": shirt,
            "stripes": team is not None and rng.random() < 0.35 or team is None and rng.random() < 0.2,
            "pants": rng.choice(pants),
            "flag": team is not None and rng.random() < 0.3,
        }
        if look == "soul":
            spec["stick"] = rng.choice(STICKS) if rng.random() < 0.75 else None
            spec["flag"] = spec["flag"] and spec["stick"] is None       # a mão já está ocupada
            for k in ("skin", "hair", "cap", "shirt", "pants"):
                spec[k] = _night(spec[k])
        specs.append(spec)
    return specs


def _hair_front(b, s, hx, hy):
    hair, style = s["hair"], s["style"]
    if style in ("curto", "rabo", "coque"):
        b.r(hx, hy, 6, 2, hair)
        b.p(hx, hy + 2, hair)
        b.p(hx + 5, hy + 2, hair)
        if style == "coque":
            b.r(hx + 2, hy - 2, 2, 2, hair)
    elif style == "longo":
        b.r(hx, hy, 6, 2, hair)
        b.r(hx - 1, hy + 1, 1, 6, hair)
        b.r(hx + 6, hy + 1, 1, 6, hair)
    elif style == "black":
        b.r(hx, hy - 3, 6, 1, hair)
        b.r(hx - 1, hy - 2, 8, 3, hair)
        b.r(hx - 1, hy + 1, 1, 3, hair)
        b.r(hx + 6, hy + 1, 1, 3, hair)
    elif style == "cacheado":
        b.r(hx - 1, hy - 1, 8, 2, hair)
        b.r(hx - 1, hy + 1, 1, 2, hair)
        b.r(hx + 6, hy + 1, 1, 2, hair)
        for x in range(hx, hx + 6, 2):
            b.p(x, hy - 2, hair)


def _hair_back(b, s, hx, hy, look):
    hair, style, skin = s["hair"], s["style"], s["skin"]
    if style == "careca":
        return
    if style == "black":
        b.r(hx, hy - 3, 6, 1, hair)
        b.r(hx - 1, hy - 2, 8, 7, hair)
    elif style == "cacheado":
        b.r(hx - 1, hy - 1, 8, 5, hair)
        for x in range(hx, hx + 6, 2):
            b.p(x, hy - 2, hair)
    else:
        b.r(hx, hy, 6, 5, hair)
        if style == "longo":
            b.r(hx, hy + 5, 6, 3, hair)
        elif style == "rabo":
            b.r(hx + 2, hy + 5, 2, 3, hair)
        elif style == "coque":
            b.r(hx + 2, hy - 2, 2, 2, hair)
    if look:                                        # virou a cabeça: aparece a bochecha e a orelha
        x = hx if look < 0 else hx + 5
        b.r(x, hy + 2, 1, 2, skin)


def _extra(b, s, hx, hy, view, ex):
    extra, cap = s["extra"], s["cap"]
    if extra == "bone":
        b.r(hx + 1, hy - 2, 4, 1, cap)
        b.r(hx, hy - 1, 6, 2, cap)
        if view == "frente":
            b.r(hx - 1, hy + 1, 8, 1, shade(cap, -12))
        else:
            b.r(hx + 2, hy + 1, 2, 1, shade(cap, -16))        # a fivela de trás
    elif extra == "chapeu":
        b.r(hx, hy - 3, 6, 3, STRAW)
        b.r(hx, hy - 1, 6, 1, (180, 70, 60))
        b.r(hx - 2, hy, 10, 1, STRAW)
        b.r(hx - 2, hy, 1, 1, shade(STRAW, -10))
        b.r(hx + 7, hy, 1, 1, shade(STRAW, -10))
    elif extra == "viseira":
        b.r(hx - (1 if view == "frente" else 0), hy + 1, 8 if view == "frente" else 6, 1, cap)
    elif extra == "oculos" and view == "frente":
        for x in ex:
            b.r(x - (1 if x == ex[0] else 0), hy + 2, 2, 1, (24, 24, 30))
        b.p(ex[0] + 1, hy + 2, (24, 24, 30))


def fan(s, view, state):
    """Um torcedor sentado (base 16 x 22, o colo encostado embaixo)."""
    b = B(FAN_W, FAN_H)
    dy = {"pe0": -3, "pe1": -4}.get(state, 0)
    look = {"esq": -1, "dir": 1}.get(state, 0)
    skin, shirt, pants = s["skin"], s["shirt"], s["pants"]
    tw = s["tw"]
    tx = 8 - tw // 2
    hx, hy = 5 + look, 7 + dy
    top = 13 + dy                                    # ombros
    # colo (sentado) ou pernas (de pé)
    if dy:
        b.r(tx + 1, top + 6, tw - 2, FAN_H - (top + 6), pants)
        b.r(7, top + 8, 2, FAN_H - (top + 8), shade(pants, -10))
    elif view == "frente":
        b.r(tx, 19, tw, 3, pants)
    else:
        b.r(tx, 19, tw, 2, pants)
    # braços que ficam atrás do corpo (de pé: só os braços para cima)
    arm_l, arm_r = tx - 1, tx + tw
    if state in ("pe0", "pe1"):
        spread = 1 if state == "pe1" else 0
        for x0, side in ((arm_l, -1), (arm_r, 1)):
            b.line((x0, top), (x0 + side * spread, top - 9), skin, 1)
            b.r(x0, top, 1, 2, shirt)
            b.r(x0 + side * spread - (1 if side < 0 else 0), top - 10, 2, 2, skin)
    # tronco
    b.r(tx, top, tw, 6, shirt)
    if s["stripes"]:
        for yy in (top + 1, top + 3, top + 5):
            b.r(tx, yy, tw, 1, (240, 240, 232) if s["time"] is not None else shade(shirt, -18))
    if view == "frente":
        b.r(7, top, 2, 1, skin)                       # gola
        if s["time"] is not None:
            b.p(tx + tw - 2, top + 1, (240, 240, 232))     # escudinho do time
    elif s["time"] is not None and not s["stripes"]:
        b.r(7, top + 1, 2, 3, (240, 240, 232))         # número nas costas
    # braços na frente do corpo
    if state in ("esq", "meio", "dir"):
        for x in (arm_l, arm_r):
            b.r(x, top, 1, 2, shirt)
            b.r(x, top + 2, 1, 4, skin)
        if view == "frente":
            b.r(tx, top + 5, 2, 1, skin)
            b.r(tx + tw - 2, top + 5, 2, 1, skin)
    elif state in ("palmas0", "palmas1"):
        for x in (arm_l, arm_r):
            b.r(x, top, 1, 2, shirt)
        if view == "frente":
            if state == "palmas0":                    # mãos juntas na frente do peito
                b.line((arm_l, top + 2), (7, top + 1), skin, 1)
                b.line((arm_r, top + 2), (8, top + 1), skin, 1)
                b.r(7, top, 2, 2, skin)
            else:                                     # mãos abertas, indo bater
                b.line((arm_l, top + 2), (5, top + 2), skin, 1)
                b.line((arm_r, top + 2), (10, top + 2), skin, 1)
                b.r(5, top + 1, 1, 2, skin)
                b.r(10, top + 1, 1, 2, skin)
        else:                                         # de costas: só os cotovelos abrindo e fechando
            out = 1 if state == "palmas0" else 0
            b.r(arm_l - out, top + 2, 1, 2, skin)
            b.r(arm_r + out, top + 2, 1, 2, skin)
    # cabeça
    b.r(hx, hy, 6, 6, skin)
    ex = (hx + 1 + look, hx + 4 + look)
    if view == "frente":
        _hair_front(b, s, hx, hy)
        if look and s["style"] != "careca":           # virou a cabeça: o cabelo do lado de trás aparece
            x = hx + 5 if look < 0 else hx
            b.r(x, hy + 1, 1, 3, s["hair"])
        if state == "uuh":
            for x in ex:
                b.p(x, hy + 2, EYE)
            b.r(hx + 2, hy + 4, 2, 2, OPEN)            # boca de "uuh"
        else:
            for x in ex:
                b.p(x, hy + 2, EYE)
            if dy:
                b.r(hx + 2, hy + 4, 2, 1, OPEN)        # gritando
            else:
                b.p(hx + 2 + max(0, look), hy + 4, MOUTH)
    else:
        _hair_back(b, s, hx, hy, look)
    _extra(b, s, hx, hy, view, ex)
    if state == "uuh":                                # mãos na cabeça
        b.line((arm_l, top), (hx - 1, hy + 1), skin, 1)
        b.line((arm_r, top), (hx + 6, hy + 1), skin, 1)
        b.r(arm_l, top, 1, 2, shirt)
        b.r(arm_r, top, 1, 2, shirt)
        b.r(hx, hy - 1, 2, 1, skin)
        b.r(hx + 4, hy - 1, 2, 1, skin)
    if s.get("stick"):
        _stick(b, s["stick"], state, arm_r, top, hx, hy)
    return b.s


def _stick(b, color, state, arm_r, top, hx, hy):
    """O bastão luminoso na mão direita: em pé na mão parada, balançando de um lado para o outro nas
    palmas, para fora com os braços para cima e encostado na cabeça no "uuh"."""
    if state in ("esq", "meio", "dir"):
        a, z = (arm_r + 1, top + 4), (arm_r + 1, top - 1)
    elif state == "palmas0":
        a, z = (8, top), (5, top - 4)
    elif state == "palmas1":
        a, z = (10, top + 1), (13, top - 3)
    elif state in ("pe0", "pe1"):
        x = arm_r + (1 if state == "pe1" else 0)
        a, z = (x, top - 8), (min(FAN_W - 1, x + 3), top - 5)
    else:
        a, z = (hx + 7, hy + 3), (hx + 7, hy - 1)
    b.line(a, z, color, 1)
    b.p(z[0], z[1], STICK_TIP)


def _glow(img, color):
    """Brilho do bastão: os pixels em volta dele (vazios ou do contorno) ganham a cor do bastão mais
    escura e opaca (a faixa da torcida usa colorkey, então o brilho não pode ser translúcido)."""
    w, h = img.get_size()
    lit = {color, STICK_TIP}
    stick = [(x, y) for y in range(h) for x in range(w) if tuple(img.get_at((x, y)))[:3] in lit]
    dim = _mix(color, (0, 0, 0), 0.5)
    on = set(stick)
    for x, y in stick:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                nx, ny = x + dx, y + dy
                if (nx, ny) in on or not (0 <= nx < w and 0 <= ny < h):
                    continue
                c = img.get_at((nx, ny))
                if c.a < 200 or max(c.r, c.g, c.b) < 40:            # vazio ou contorno
                    img.set_at((nx, ny), (*dim, 255))


def build_crowd(look="saibro"):
    specs = fan_specs(look)
    cw, ch = FAN_W * 2, FAN_H * 2
    cols = [(v, st) for v in VIEWS for st in STATES]
    atlas = pygame.Surface((cw * len(cols), ch * len(specs)), pygame.SRCALPHA)
    keep = [EYE, OPEN] + ([*STICKS, STICK_TIP] if look == "soul" else [])
    for row, s in enumerate(specs):
        for col, (view, state) in enumerate(cols):
            img = P.hd(fan(s, view, state), keep=keep)
            if s.get("stick"):
                _glow(img, s["stick"])
            atlas.blit(img, (col * cw, row * ch))
    info = {"cell": [cw, ch], "views": list(VIEWS), "states": list(STATES),
            "fans": [{"time": s["time"], "bandeira": s["flag"]} for s in specs]}
    return atlas, info


# ═════════════════════════════════════════════
#  Gandulas
# ═════════════════════════════════════════════
KID_W, KID_H = 18, 30
KID_SKINS = {"a": (196, 140, 100), "b": (236, 196, 160)}
KID_HAIR = {"a": (34, 28, 34), "b": (120, 76, 40)}
CAP, CAP_D = (30, 120, 64), (20, 90, 48)
SHIRT, SHIRT_D = (40, 150, 80), (24, 110, 58)
SHORTS, SOCK = (240, 240, 236), (250, 250, 250)
SHOE, SOLE = (246, 246, 246), (90, 90, 100)


def _kid_front(b, skin, hair, y0, crouch, bob=0, look=0):
    """Gandula de frente: agachado (mãos nos joelhos) ou de pé (mãos para trás)."""
    if crouch:
        for x in (3, 11):
            b.r(x, 28, 4, 2, SHOE)
            b.r(x, 29, 4, 1, SOLE)
            b.r(x + 1, 26, 3, 2, SOCK)
            b.r(x + 1, 21, 3, 5, skin)
        b.r(5, 19, 8, 3, SHORTS)
        t = 12 + bob
        b.r(5, t, 8, 8, SHIRT)
        b.r(5, t, 8, 1, SHIRT_D)
        b.r(4, t, 1, 3, SHIRT)
        b.r(13, t, 1, 3, SHIRT)
        b.r(4, t + 3, 1, 5 - bob, skin)
        b.r(13, t + 3, 1, 5 - bob, skin)
        b.r(3, 20, 2, 2, skin)                        # mãos nos joelhos
        b.r(13, 20, 2, 2, skin)
        hy = 5 + bob
    else:
        for x in (5, 10):
            b.r(x, 28, 3, 2, SHOE)
            b.r(x, 29, 3, 1, SOLE)
            b.r(x, 26, 3, 2, SOCK)
            b.r(x, 22, 3, 4, skin)
        b.r(5, 18, 8, 4, SHORTS)
        b.r(5, 10, 8, 9, SHIRT)
        b.r(5, 10, 8, 1, SHIRT_D)
        b.r(4, 10, 1, 4, SHIRT)                      # braços para trás: só o ombro e o braço
        b.r(13, 10, 1, 4, SHIRT)
        b.r(4, 14, 1, 2, skin)
        b.r(13, 14, 1, 2, skin)
        hy = 3
    b.r(5, hy, 8, 7, skin)
    b.p(5, hy + 2, hair)
    b.p(12, hy + 2, hair)
    b.r(5, hy - 2, 8, 3, CAP)
    b.r(4, hy + 1, 10, 1, CAP_D)
    for x in (7 + look, 10 + look):
        b.p(x, hy + 3, EYE)
    b.r(8 + look, hy + 5, 2, 1, MOUTH)


def _kid_side_head(b, skin, hair, hx, hy):
    b.r(hx, hy, 7, 7, skin)
    b.r(hx, hy + 1, 2, 3, hair)
    b.r(hx, hy - 2, 7, 3, CAP)
    b.r(hx + 6, hy + 1, 3, 1, CAP_D)                 # aba do boné para a frente
    b.p(hx + 5, hy + 3, EYE)
    b.p(hx + 6, hy + 5, MOUTH)
    b.p(hx + 2, hy + 3, shade(skin, -14))           # orelha


def _leg(b, skin, hip, knee, foot, far):
    k = shade(skin, -14) if far else skin
    b.line(hip, knee, k, 2)
    b.line(knee, foot, k, 2)
    fx, fy = foot
    b.r(fx - 1, fy + 1, 2, 1, SOCK)
    b.r(fx - 1, fy + 2, 4, 2, SHOE if not far else (220, 220, 220))
    b.r(fx - 1, fy + 3, 4, 1, SOLE)


def _kid_run(b, skin, hair, i):
    """Correndo para a direita (4 quadros): pernas e braços trocam, o corpo sobe na passada."""
    up = 1 if i % 2 else 0
    hip = (8, 19 - up)
    open_ = i % 2 == 0
    if open_:
        a = ((11, 22 - up), (13, 25 - up))
        c = ((6, 22 - up), (3, 24 - up))
    else:
        a = ((9, 23 - up), (9, 25 - up))
        c = ((7, 22 - up), (5, 23 - up))
    front, back = (a, c) if i < 2 else (c, a)
    _leg(b, skin, (hip[0] - 1, hip[1]), *back, far=True)
    arm = ((5, 15 - up), (12, 13 - up)) if open_ else ((8, 16 - up), (8, 16 - up))
    far_hand, near_hand = (arm[1], arm[0]) if i < 2 else (arm[0], arm[1])
    b.line((9, 11 - up), far_hand, shade(skin, -14), 2)
    b.r(6, 10 - up, 6, 8, SHIRT)
    b.r(6, 10 - up, 6, 1, SHIRT_D)
    b.r(6, 17 - up, 6, 3, SHORTS)
    _leg(b, skin, hip, *front, far=False)
    b.r(8, 10 - up, 3, 3, SHIRT)
    b.line((9, 12 - up), near_hand, skin, 2)
    _kid_side_head(b, skin, hair, 7, 3 - up)


def _kid_pick(b, skin, hair):
    """Abaixado, pegando a bola no chão à frente."""
    _leg(b, skin, (6, 19), (6, 23), (6, 26), far=True)
    _leg(b, skin, (8, 19), (9, 23), (9, 26), far=False)
    b.r(4, 16, 6, 4, SHORTS)
    b.poly([(5, 16), (11, 10), (15, 13), (10, 19)], SHIRT)
    b.line((13, 13), (14, 24), skin, 2)
    b.r(14, 25, 2, 2, skin)
    _kid_side_head(b, skin, hair, 11, 6)


def _kid_throw(b, skin, hair, i):
    """Jogando a bola por baixo para quem vai sacar: braço atrás (0) e soltando lá na frente (1)."""
    _leg(b, skin, (7, 20), (5, 23), (4, 26), far=True)
    _leg(b, skin, (9, 20), (11, 23), (12, 26), far=False)
    b.r(6, 17, 6, 3, SHORTS)
    if i == 0:
        b.r(6, 10, 6, 8, SHIRT)
        b.r(6, 10, 6, 1, SHIRT_D)
        b.line((8, 12), (4, 18), skin, 2)            # braço lá atrás, embaixo
        b.r(3, 18, 2, 2, skin)
        _kid_side_head(b, skin, hair, 7, 3)
    else:
        b.r(7, 10, 6, 8, SHIRT)
        b.r(7, 10, 6, 1, SHIRT_D)
        b.line((10, 12), (15, 13), skin, 2)          # soltou: braço esticado para a frente
        b.r(16, 12, 2, 2, skin)
        _kid_side_head(b, skin, hair, 8, 3)


def build_kids():
    out = {}
    for tone, skin in KID_SKINS.items():
        hair = KID_HAIR[tone]
        frames = {}
        for i in range(2):
            b = B(KID_W, KID_H)
            _kid_front(b, skin, hair, 0, True, bob=i)
            frames[f"agachado{i}"] = b.s
            b = B(KID_W, KID_H)
            _kid_front(b, skin, hair, 0, False, look=(0, 1)[i])
            frames[f"de_pe{i}"] = b.s
        for i in range(4):
            b = B(KID_W, KID_H)
            _kid_run(b, skin, hair, i)
            frames[f"correndo{i}"] = b.s
        b = B(KID_W, KID_H)
        _kid_pick(b, skin, hair)
        frames["pegando0"] = b.s
        for i in range(2):
            b = B(KID_W, KID_H)
            _kid_throw(b, skin, hair, i)
            frames[f"jogando{i}"] = b.s
        for name, base in frames.items():
            out[f"gandula_{tone}_{name}"] = P.hd(base, keep=[EYE])
    return out


# ═════════════════════════════════════════════
#  Juízes de linha e fotógrafos
# ═════════════════════════════════════════════
BLAZER, NAVY = (36, 52, 96), (28, 34, 60)
HAT, HAT_BAND = (236, 230, 206), (36, 52, 96)
WOOD = (150, 110, 70)


def _judge(arm_up, look=0):
    """Juiz de linha sentado (de frente), de chapéu panamá e blazer azul-marinho."""
    b = B(18, 32)
    skin = (214, 160, 118)
    b.r(3, 25, 12, 2, WOOD)                          # cadeirinha
    b.r(4, 27, 1, 5, shade(WOOD, -20))
    b.r(13, 27, 1, 5, shade(WOOD, -20))
    for x in (5, 10):
        b.r(x, 26, 3, 4, NAVY)
        b.r(x, 30, 3, 2, (30, 26, 30))
    b.r(5, 23, 8, 3, NAVY)
    b.r(4, 14, 10, 10, BLAZER)
    b.r(8, 14, 2, 4, (240, 240, 236))
    b.r(8, 15, 2, 3, (200, 50, 50))                  # gravata
    b.r(3, 15, 1, 7, BLAZER)
    b.r(3, 22, 2, 2, skin)
    if arm_up:                                       # braço para cima: FORA!
        b.r(14, 4, 1, 11, BLAZER)
        b.r(14, 2, 2, 2, skin)
        b.r(15, 4, 1, 2, skin)
    else:
        b.r(14, 15, 1, 7, BLAZER)
        b.r(13, 22, 2, 2, skin)
    b.r(5, 7, 8, 7, skin)
    b.r(6, 4, 6, 3, HAT)
    b.r(6, 6, 6, 1, HAT_BAND)
    b.r(4, 7, 10, 1, HAT)
    for x in (7 + look, 10 + look):
        b.p(x, 9, EYE)
    if arm_up:
        b.r(8, 11, 2, 2, OPEN)
    else:
        b.r(8 + max(0, look), 12, 2, 1, MOUTH)
    return b.s


def _photographer(aim):
    """Fotógrafo agachado de frente: colete cáqui, boné e a câmera grande com a lente para a quadra."""
    b = B(20, 28)
    skin = (178, 120, 84)
    vest, shirt, cap = (176, 150, 100), (46, 46, 54), (46, 46, 54)
    for x in (4, 12):
        b.r(x, 25, 4, 2, (60, 50, 44))
        b.r(x + 1, 20, 3, 5, (70, 80, 100))
    b.r(5, 18, 10, 3, (70, 80, 100))
    b.r(5, 11, 10, 8, shirt)
    b.r(5, 11, 3, 8, vest)
    b.r(12, 11, 3, 8, vest)
    b.r(6, 13, 2, 2, shade(vest, -16))               # bolsos do colete
    b.r(12, 13, 2, 2, shade(vest, -16))
    b.r(6, 4, 8, 7, skin)
    b.r(6, 2, 8, 3, cap)
    b.r(5, 5, 10, 1, shade(cap, -10))
    if aim:                                          # câmera no rosto
        b.r(4, 9, 3, 4, skin)
        b.r(13, 9, 3, 4, skin)
        b.r(6, 6, 8, 5, (36, 36, 42))
        b.r(8, 7, 4, 4, (70, 70, 80))
        b.r(9, 8, 2, 2, (120, 170, 220))
        b.r(11, 5, 2, 1, (200, 200, 210))            # o flash em cima da câmera
    else:                                            # câmera no peito, olhando o jogo
        for x in (8, 11):
            b.p(x, 7, EYE)
        b.r(9, 9, 2, 1, MOUTH)
        b.r(7, 13, 6, 4, (36, 36, 42))
        b.r(9, 14, 2, 2, (120, 170, 220))
        b.r(4, 12, 2, 5, skin)
        b.r(14, 12, 2, 5, skin)
    return b.s


def build_staff():
    out = {}
    for i in range(2):
        out[f"juiz_linha_sentado{i}"] = P.hd(_judge(False, look=(0, -1)[i]), keep=[EYE])
    out["juiz_linha_braco0"] = P.hd(_judge(True), keep=[EYE, OPEN])
    out["fotografo_mira0"] = P.hd(_photographer(True), keep=[EYE])
    out["fotografo_olha0"] = P.hd(_photographer(False), keep=[EYE])
    return out


def main():
    pygame.init()
    OUT.mkdir(parents=True, exist_ok=True)
    for look in LOOKS:
        atlas, info = build_crowd(look)
        name = FILES[look]
        pygame.image.save(atlas, str(OUT / f"{name}.png"))
        (OUT / f"{name}.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        print("ok", name, atlas.get_size())
    for name, img in {**build_kids(), **build_staff()}.items():
        pygame.image.save(img, str(OUT / f"{name}.png"))
        print("ok", name, img.get_size())


if __name__ == "__main__":
    main()
