"""Arte da quadra de tênis: raquete em pixel art, arquibancada, telão, cadeira da IARA, gandulas, rede,
marca do quique, faixas da câmera lenta e a lupa do olho da IARA.

Só desenho: as regras ficam em tenis.py. As superfícies que não mudam (torcida, raquete de cada cor)
são montadas uma vez e guardadas.
"""
import math
import random

import pygame

from . import theme

# ângulo da raquete (graus: 0 = cabeça para cima, 90 = para a frente, 180 = para baixo, 270 = para trás)
# em cada quadro das poses do tênis. Entre um quadro e outro a raquete gira pelo caminho mais curto,
# por isso a preparação de alguns golpes fica um pouco além de 180 (o giro passa pelo lado certo).
RACKET_ANGLES = {
    "saque": (210, 20, 150),        # troféu (atrás da cabeça), bate no alto, termina embaixo
    "golpe_dir": (250, 80, 330),    # atrás e baixo, contato na frente, termina por cima do ombro
    "golpe_esq": (240, 95, 20),
    "voleio": (40, 70),
    "smash": (200, 10, 140),
    "balao": (200, 30),
    "vibra": (330, 0),
    "lamenta": (300,),
    "arremesso": (210,),
}
IDLE_ANGLE = 325                    # parado: cabeça para cima e um pouco para trás

CROWD_SHIRTS = ((48, 100, 220), (212, 54, 50), (236, 188, 62), (90, 170, 100), (236, 236, 226), (150, 90, 200),
                (60, 60, 70), (240, 140, 60))
CROWD_SKINS = ((232, 190, 150), (196, 140, 100), (150, 100, 70), (110, 72, 50), (240, 206, 170))
CROWD_HAIRS = ((30, 26, 30), (80, 50, 30), (200, 160, 80), (140, 60, 40), (60, 60, 70))
STANDS_H = 88                        # altura da arquibancada (em cima e embaixo da quadra)
IARA_BLUE = (110, 230, 255)
MARK_SIZE = (20, 8)                  # marca do quique no saibro (encostou na linha = dentro)

_RACKETS = {}
_CROWD = {}
_MARK = {}
_KIDS = {}


# ── raquete ─────────────────────────────────────────────────────────
def racket_art(color, scale=1.0):
    """Raquete em pixel art (cabeça oval com cordas, garganta e cabo com fita), em pé, na cor do time."""
    key = (tuple(color), round(scale, 2))
    art = _RACKETS.get(key)
    if art is not None:
        return art
    s = pygame.Surface((22, 46), pygame.SRCALPHA)
    dark = tuple(max(0, c - 70) for c in color)
    head = pygame.Rect(2, 0, 18, 24)
    pygame.draw.ellipse(s, (30, 26, 30), head.inflate(2, 2))
    pygame.draw.ellipse(s, color, head)
    inner = head.inflate(-6, -6)
    pygame.draw.ellipse(s, (226, 222, 206), inner)
    for k in range(inner.x + 2, inner.right - 1, 3):
        pygame.draw.line(s, (170, 166, 150), (k, inner.y + 1), (k, inner.bottom - 2))
    for k in range(inner.y + 2, inner.bottom - 1, 3):
        pygame.draw.line(s, (170, 166, 150), (inner.x + 1, k), (inner.right - 2, k))
    pygame.draw.ellipse(s, dark, head, 1)
    pygame.draw.polygon(s, color, [(8, 22), (14, 22), (12, 30), (10, 30)])     # garganta
    s.fill((30, 26, 30), (9, 29, 5, 17))
    s.fill((236, 236, 226), (10, 30, 3, 15))                                   # fita do cabo
    for k in range(31, 45, 3):
        s.fill((180, 180, 170), (10, k, 3, 1))
    s.fill(dark, (9, 44, 5, 2))
    if scale != 1.0:
        s = pygame.transform.scale(s, (round(22 * scale), round(46 * scale)))
    _RACKETS[key] = s
    return s


def racket_head(hand, angle, scale=1.0):
    """Meio da cabeça da raquete segura em `hand` com o ângulo `angle` (graus)."""
    v = pygame.math.Vector2(0, -30.4 * scale).rotate(angle)
    return hand[0] + v.x, hand[1] + v.y


def draw_racket(surf, color, hand, angle, scale=1.0):
    """A raquete pelo cabo na mão, girada (0 = para cima, positivo = sentido do relógio)."""
    art = racket_art(color, scale)
    img = pygame.transform.rotate(art, -angle)
    grip = pygame.math.Vector2(0, art.get_height() * 0.42).rotate(angle)
    surf.blit(img, img.get_rect(center=(round(hand[0] - grip.x), round(hand[1] - grip.y))))


def draw_swing_trail(surf, hand, angles, scale, hot=False):
    """Rastro da cabeça da raquete nos últimos quadros (fogo na chapada e no smash)."""
    if len(angles) < 2:
        return
    n = len(angles)
    for i, ang in enumerate(angles[:-1]):
        t = (i + 1) / n
        x, y = racket_head(hand, ang, scale)
        r = max(2, round((3 + 5 * t) * scale))
        color = ((255, round(120 + 100 * t), 60) if hot else (255, 255, 255))
        dot = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(dot, (*color, round(40 + 130 * t)), (r + 1, r + 1), r)
        surf.blit(dot, (round(x) - r - 1, round(y) - r - 1))


def angle_step(current, target, k=0.6):
    """Gira `current` em direção a `target` pelo caminho mais curto (graus)."""
    d = (target - current + 180) % 360 - 180
    return (current + d * k) % 360


# ── arquibancada ────────────────────────────────────────────────────
def _crowd(width, top, phase):
    """Arquibancada (3 degraus de gente e as placas de propaganda): `phase` 0 parada, 1 e 2 pulando."""
    key = (width, top, phase)
    surf = _CROWD.get(key)
    if surf is not None:
        return surf
    surf = pygame.Surface((width, STANDS_H + 12), pygame.SRCALPHA)
    rng = random.Random(5 if top else 9)
    oy = 0 if top else 12                         # a placa fica do lado da quadra
    surf.fill((40, 38, 48), (0, oy, width, STANDS_H))
    for row in range(3):
        ry = oy + row * 29
        surf.fill((62, 60, 72) if row % 2 else (54, 52, 64), (0, ry + 20, width, 9))
        for x in range(14, width - 10, 22):
            if rng.random() < 0.12:
                continue
            shirt, skin, hair = rng.choice(CROWD_SHIRTS), rng.choice(CROWD_SKINS), rng.choice(CROWD_HAIRS)
            dx = rng.randint(-3, 3)
            group = (x // 22 + row) % 3
            hop = 4 if phase and group == phase - 1 else 2 if phase and group == (phase % 3) else 0
            px, py = x + dx, ry + 4 - hop
            surf.fill(shirt, (px - 7, py + 9, 14, 10))
            if phase and group == phase - 1:          # braços para cima na hora do ponto
                surf.fill(skin, (px - 9, py - 1, 3, 9))
                surf.fill(skin, (px + 6, py - 1, 3, 9))
            surf.fill(skin, (px - 5, py, 10, 10))
            if top:
                surf.fill(hair, (px - 5, py, 10, 3))
                surf.fill((30, 26, 34), (px - 3, py + 4, 2, 2))
                surf.fill((30, 26, 34), (px + 1, py + 4, 2, 2))
            else:
                surf.fill(hair, (px - 5, py, 10, 8))        # de costas: só o cabelo
    by = STANDS_H if top else 0
    surf.fill((20, 22, 34), (0, by, width, 12))
    for i, x in enumerate(range(40, width, 300)):
        surf.fill((236, 188, 62) if i % 2 else (120, 200, 255), (x, by + 3, 150, 6))
    _CROWD[key] = surf
    return surf


def draw_stands(view, cam, world_w, world_h, frame, cheering):
    """As duas arquibancadas (a de baixo só aparece com a câmera lá embaixo). Torcida pula no ponto."""
    phase = 1 + (frame // 6) % 2 if cheering else 0
    vw, vh = view.get_size()
    if cam.y < STANDS_H + 12:
        view.blit(_crowd(world_w, True, phase), (-round(cam.x), -round(cam.y)))
    y0 = world_h - STANDS_H - 12
    if cam.y + vh > y0:
        view.blit(_crowd(world_w, False, phase), (-round(cam.x), y0 - round(cam.y)))


def draw_scoreboard(view, cam, assets, x, y, lines, flash=None):
    """Telão do fundo: nome do torneio, o ponto como a IARA chama e os games."""
    r = pygame.Rect(round(x - cam.x), round(y - cam.y), 250, 68)
    if r.bottom < -10 or r.right < -10 or r.x > view.get_width() + 10:
        return
    view.fill((14, 14, 20), r.inflate(10, 10))
    view.fill((26, 28, 40), r)
    for yy in range(r.y, r.bottom, 3):                  # linhas de tela de LED
        view.fill((20, 22, 32), (r.x, yy, r.w, 1))
    pygame.draw.rect(view, (236, 188, 62), r.inflate(10, 10), 3)
    if flash is not None:                               # ACE!, GAME! etc. piscando
        text, color = flash
        img = assets.text(text, 24, color)
        view.blit(img, img.get_rect(center=r.center))
        return
    for i, (text, color) in enumerate(lines):
        img = assets.text(text, 14, color)
        view.blit(img, img.get_rect(midtop=(r.centerx, r.y + 7 + i * 20)))


def draw_umpire_chair(view, cam, x, y, iara, frame):
    """Cadeira alta de juíza (pés em x, y) com a IARA flutuando no assento."""
    x, y = round(x - cam.x), round(y - cam.y)
    wood, dark = (150, 110, 70), (90, 64, 40)
    pygame.draw.ellipse(view, (60, 30, 20), (x - 30, y - 6, 60, 14))          # sombra no saibro
    for dx in (-20, 20):
        pygame.draw.line(view, dark, (x + dx, y), (x + dx // 2, y - 58), 5)
    for k in (14, 30, 46):                                                     # degraus
        view.fill(wood, (x - 18 + k // 6, y - k, 36 - k // 3, 4))
    view.fill(wood, (x - 26, y - 64, 52, 10))
    view.fill(dark, (x - 26, y - 56, 52, 3))
    view.fill(wood, (x - 26, y - 98, 6, 36))
    view.fill(wood, (x + 20, y - 98, 6, 36))
    view.fill((60, 120, 170), (x - 20, y - 96, 40, 30))                        # encosto
    view.fill((90, 160, 210), (x - 20, y - 96, 40, 4))
    if iara is not None:
        bob = round(3 * math.sin(frame * 0.08))
        view.blit(iara, iara.get_rect(midbottom=(x, y - 62 + bob)))


def _kid(up):
    """Gandula (boné e camiseta verdes, short branco): agachado com as mãos nos joelhos ou de pé."""
    surf = _KIDS.get(up)
    if surf is not None:
        return surf
    surf = pygame.Surface((30, 52), pygame.SRCALPHA)
    x, y = 15, 50
    lift = 6 if up else 0
    skin, shirt, cap = (196, 140, 100), (40, 150, 80), (30, 120, 64)
    pygame.draw.ellipse(surf, (90, 44, 28, 160), (x - 14, y - 4, 28, 8))
    view = surf
    view.fill((240, 240, 236), (x - 9, y - 14 - lift, 18, 8))                 # short
    view.fill(skin, (x - 9, y - 6 - lift, 5, 6 + lift))                       # pernas
    view.fill(skin, (x + 4, y - 6 - lift, 5, 6 + lift))
    view.fill((250, 250, 250), (x - 11, y - 2, 7, 3))                         # tênis
    view.fill((250, 250, 250), (x + 4, y - 2, 7, 3))
    view.fill(shirt, (x - 9, y - 28 - lift, 18, 15))                          # camiseta
    view.fill((20, 100, 50), (x - 9, y - 28 - lift, 18, 2))
    if up:
        view.fill(skin, (x - 12, y - 28 - lift, 4, 12))                       # braços para baixo
        view.fill(skin, (x + 8, y - 28 - lift, 4, 12))
    else:
        view.fill(skin, (x - 12, y - 22, 4, 10))                              # mãos nos joelhos
        view.fill(skin, (x + 8, y - 22, 4, 10))
    view.fill(skin, (x - 6, y - 40 - lift, 12, 12))                           # cabeça
    view.fill((30, 26, 34), (x - 1, y - 35 - lift, 2, 2))
    view.fill((30, 26, 34), (x + 3, y - 35 - lift, 2, 2))
    view.fill(cap, (x - 7, y - 43 - lift, 14, 5))                             # boné
    view.fill(cap, (x + 3, y - 40 - lift, 7, 2))                              # aba
    _KIDS[up] = surf
    return surf


def draw_ball_kid(view, cam, x, y, facing, up):
    img = _kid(bool(up))
    if facing < 0:
        img = pygame.transform.flip(img, True, False)
    view.blit(img, img.get_rect(midbottom=(round(x - cam.x), round(y - cam.y) + 2)))


def draw_net(view, cam, net_x, top, bottom, h):
    """Rede de lado com postes, faixa branca e cinta do meio (top/bottom = pontas no chão, mundo)."""
    x = round(net_x - cam.x)
    top, bottom = round(top - cam.y), round(bottom - cam.y)
    mid = (top + bottom) // 2
    shade = pygame.Surface((12, bottom - top), pygame.SRCALPHA)
    shade.fill((40, 20, 10, 45))
    view.blit(shade, (x + 4, top))
    net = pygame.Surface((14, bottom - top + h), pygame.SRCALPHA)
    for yy in range(0, net.get_height(), 4):
        net.fill((24, 24, 30, 170), (0, yy, 14, 1))
    for xx in range(0, 14, 3):
        net.fill((24, 24, 30, 140), (xx, 0, 1, net.get_height()))
    view.blit(net, (x - 7, top - h))
    pygame.draw.line(view, (250, 250, 246), (x, top - h), (x, bottom - h), 4)          # faixa branca
    pygame.draw.line(view, (200, 200, 196), (x + 2, top - h), (x + 2, bottom - h), 1)
    view.fill((236, 236, 226), (x - 2, mid - h - 14, 5, 14))                          # cinta do meio
    for py in (top, bottom):                                                          # postes
        view.fill((30, 60, 44), (x - 6, py - h - 12, 12, h + 16))
        view.fill((70, 120, 90), (x - 6, py - h - 12, 4, h + 16))
        view.fill((220, 220, 210), (x - 7, py - h - 16, 14, 5))


def mark_image(alpha):
    """Marca da bola no saibro (elipse escura com o meio mais claro), desenhada ponto a ponto para
    ficar igual dos dois lados."""
    alpha = max(0, min(255, alpha)) // 15 * 15
    img = _MARK.get(alpha)
    if img is not None:
        return img
    w, h = MARK_SIZE
    img = pygame.Surface((w, h), pygame.SRCALPHA)
    for yy in range(h):
        for xx in range(w):
            d = ((xx + 0.5 - w / 2) / (w / 2)) ** 2 + ((yy + 0.5 - h / 2) / (h / 2)) ** 2
            if d <= 1:
                img.set_at((xx, yy), (196, 110, 70, alpha * 3 // 4) if d < 0.45 else (120, 56, 32, alpha))
    _MARK[alpha] = img
    return img


def draw_marks(view, cam, marks, life):
    for x, y, age in marks:
        img = mark_image(round(210 * (1 - age / life)))
        view.blit(img, (round(x - MARK_SIZE[0] / 2 - cam.x), round(y - MARK_SIZE[1] / 2 - cam.y)))


# ── câmera lenta e olho da IARA (por cima da tela) ──────────────────
def draw_letterbox(screen, ui, k, text):
    """Faixas de cinema (k de 0 a 1 = entrando/saindo) com o aviso de câmera lenta."""
    if k <= 0:
        return
    w, h = screen.get_size()
    bar = round(46 * k)
    screen.fill((0, 0, 0), (0, 0, w, bar))
    screen.fill((0, 0, 0), (0, h - bar, w, bar))
    if k > 0.8:
        pygame.draw.circle(screen, (230, 50, 50), (24, h - 23), 6)
        ui.text(screen, text, theme.S, (240, 240, 236), (38, h - 23), anchor="midleft", shadow=False)


def draw_eye(screen, ui, floor, mark, line, inside, touched, mark_screen, iara, t):
    """A lupa do olho da IARA: o chão em volta do quique ampliado 6x, a marca, a borda da linha e o
    veredito. `line` = ("x" ou "y", coordenada da borda de dentro da linha); `t` vai de 0 a 1."""
    w, h = screen.get_size()
    veil = pygame.Surface((w, h), pygame.SRCALPHA)
    veil.fill((6, 10, 22, round(140 * min(1.0, t * 4))))
    screen.blit(veil, (0, 0))
    mx, my = mark_screen
    pygame.draw.circle(screen, IARA_BLUE, (round(mx), round(my)), 18, 2)
    R = 105
    zoom_k = 6
    cx = mx - 260 if mx > w / 2 else mx + 260
    cy = min(max(my - 120, R + 40), h - R - 90)
    cx = min(max(cx, R + 12), w - R - 12)
    center = (round(cx), round(cy))
    pygame.draw.line(screen, IARA_BLUE, center, (round(mx), round(my)), 2)
    # o chão de perto (1:1 do mundo) com a marca, ampliado
    half = R // zoom_k + 1
    area = pygame.Rect(round(mark[0]) - half, round(mark[1]) - half, half * 2, half * 2)
    patch = pygame.Surface(area.size)
    patch.blit(floor, (0, 0), area)
    mw, mh = MARK_SIZE
    patch.blit(mark_image(235), (round(mark[0] - mw / 2) - area.x, round(mark[1] - mh / 2) - area.y))
    lens = pygame.transform.scale(patch, (area.w * zoom_k, area.h * zoom_k)).convert_alpha()
    lens = lens.subsurface(pygame.Rect(0, 0, 2 * R, 2 * R).clip(lens.get_rect())).copy()
    scan = pygame.Surface((2 * R, 2 * R), pygame.SRCALPHA)
    for yy in range(0, 2 * R, 4):
        scan.fill((*IARA_BLUE, 22), (0, yy, 2 * R, 1))
    ox, oy = (mark[0] - area.x) * zoom_k, (mark[1] - area.y) * zoom_k        # a marca dentro da lupa
    pygame.draw.line(scan, (*IARA_BLUE, 110), (round(ox), 10), (round(ox), 2 * R - 10), 1)
    pygame.draw.line(scan, (*IARA_BLUE, 110), (10, round(oy)), (2 * R - 10, round(oy)), 1)
    ell = pygame.Rect(0, 0, mw * zoom_k, mh * zoom_k)
    ell.center = (round(ox), round(oy))
    pygame.draw.ellipse(scan, (255, 240, 120, 255), ell, 3)
    axis, edge = line
    if axis == "x":
        ex = round((edge - area.x) * zoom_k)
        for yy in range(12, 2 * R - 12, 12):
            pygame.draw.line(scan, (*IARA_BLUE, 230), (ex, yy), (ex, yy + 6), 2)
    else:
        ey = round((edge - area.y) * zoom_k)
        for xx in range(12, 2 * R - 12, 12):
            pygame.draw.line(scan, (*IARA_BLUE, 230), (xx, ey), (xx + 6, ey), 2)
    lens.blit(scan, (0, 0))
    mask = pygame.Surface((2 * R, 2 * R), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255, 255), (R, R), R)
    lens.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    screen.blit(lens, lens.get_rect(center=center))
    pygame.draw.circle(screen, (10, 14, 24), center, R + 4, 5)
    pygame.draw.circle(screen, IARA_BLUE, center, R + 2, 3)
    # selo e veredito
    pill = pygame.Rect(0, 0, 200, 26)
    pill.center = (center[0], center[1] - R - 12)
    pygame.draw.rect(screen, (10, 14, 24), pill, border_radius=13)
    pygame.draw.rect(screen, IARA_BLUE, pill, 2, border_radius=13)
    ui.text(screen, "OLHO DA IARA", theme.S, IARA_BLUE, pill.center, shadow=False)
    if iara is not None:
        screen.blit(iara, iara.get_rect(midright=(pill.x - 4, pill.centery - 2)))
    if t > 0.35:
        sub = "TOCOU NA LINHA!" if inside and touched else "POR POUCO!" if inside else "POR UM TRIZ!"
        ui.text(screen, sub, theme.S, (255, 240, 120), (center[0], center[1] + R + 16))
        ui.text(screen, "DENTRO" if inside else "FORA", theme.XL, (120, 255, 140) if inside else (255, 110, 100),
                (center[0], center[1] + R + 50))
