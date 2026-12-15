"""Arte da quadra de tênis: raquete em pixel art, telão, cadeira da IARA, rede, marca do quique, faixas
da câmera lenta e a lupa do olho da IARA (a torcida, os gandulas, os juízes de linha e os fotógrafos
ficam em tenis_estadio.py).

Só desenho: as regras ficam em tenis.py. As superfícies que não mudam (raquete de cada cor, marca)
são montadas uma vez e guardadas.
"""
import math

import pygame

from . import pad_art, theme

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
    "joelhos": (350, 10),           # de joelhos na cerimônia: a raquete lá no alto
}
IDLE_ANGLE = 325                    # parado: cabeça para cima e um pouco para trás

IARA_BLUE = (110, 230, 255)
MARK_SIZE = (20, 8)                  # marca do quique no saibro (encostou na linha = dentro)

_RACKETS = {}
_MARK = {}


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


FIRE = ((255, 240, 150), (255, 190, 60), (255, 110, 30), (200, 50, 20))


def draw_racket_fire(surf, head, scale, tick):
    """Raquete em fogo: línguas de chama subindo da cabeça da raquete, piscando."""
    hx, hy = head
    for i in range(6):
        phase = (tick * 0.35 + i * 1.7) % 6.0
        up = phase * 4 * scale
        x = hx + math.sin(tick * 0.4 + i * 2.1) * 7 * scale
        r = max(1, round((7 - phase) * scale * 0.9))
        color = FIRE[min(len(FIRE) - 1, int(phase * 0.7))]
        pygame.draw.circle(surf, color, (round(x), round(hy - up)), r)
    pygame.draw.circle(surf, FIRE[0], (round(hx), round(hy)), max(2, round(4 * scale)))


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


def draw_big_board(view, cam, assets, x, y, lines, flash, frame):
    """Telão grande da quadra Soul: moldura de neon roxo, tela de LED escura com uma faixa de luz
    passando e o texto maior."""
    r = pygame.Rect(round(x - cam.x), round(y - cam.y), 330, 84)
    if r.bottom < -10 or r.right < -10 or r.x > view.get_width() + 10:
        return
    view.fill((8, 6, 14), r.inflate(14, 14))
    view.fill((16, 12, 28), r)
    for yy in range(r.y, r.bottom, 3):                  # linhas de tela de LED
        view.fill((22, 16, 38), (r.x, yy, r.w, 1))
    band = r.x + (frame * 3) % (r.w + 60) - 60          # faixa de luz atravessando a tela
    glow = pygame.Rect(band, r.y, 40, r.h).clip(r)
    if glow.w > 0:
        view.fill((34, 26, 60), glow)
    pygame.draw.rect(view, (60, 30, 95), r.inflate(14, 14), 5)
    pygame.draw.rect(view, (176, 128, 255), r.inflate(8, 8), 2)
    for cx in (r.x - 4, r.right + 3):                   # leds nos cantos
        for cy in (r.y - 4, r.bottom + 3):
            on = (frame // 10 + cx + cy) % 2 == 0
            view.fill((255, 140, 220) if on else (120, 60, 110), (cx - 1, cy - 1, 3, 3))
    if flash is not None:
        text, color = flash
        img = assets.text(text, 32, color)
        view.blit(img, img.get_rect(center=r.center))
        return
    for i, (text, color) in enumerate(lines):
        img = assets.text(text, 18 if i == 1 else 16, color)
        view.blit(img, img.get_rect(midtop=(r.centerx, r.y + 6 + i * 26)))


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


EYE_BALL = (214, 236, 70)
EYE_IN, EYE_OUT = (120, 255, 140), (255, 110, 100)
EYE_NEON = (176, 128, 255)


def draw_eye(screen, ui, floor, mark, line, inside, touched, mark_screen, iara, t, style="marca", path=(),
             tick=0):
    """A lupa do olho da IARA: o chão em volta do quique ampliado 6x, a borda da linha e o veredito.
    `line` = ("x" ou "y", coordenada da borda de fora da linha); `t` vai de 0 a 1.

    O que aparece no lugar do quique depende da quadra (`style`): "marca" (saibro) é a marca da bola no
    chão; "rastro" (grama, que não marca) são as últimas posições da bola (`path`: [(x, y, z)] do mundo)
    chegando e o ponto exato do quique; "neon" (quadra Soul) é a onda de neon no quique e a linha que
    pisca verde (DENTRO) ou vermelho (FORA) depois do veredito."""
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
    if style == "marca":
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
    if style == "rastro":
        _eye_path(scan, path, area, zoom_k, ell)
    elif style == "neon":
        k = (tick % 20) / 20
        ring = ell.inflate(round(40 * k), round(16 * k))
        pygame.draw.ellipse(scan, (*EYE_NEON, round(230 * (1 - k))), ring, 3)
        pygame.draw.ellipse(scan, (*EYE_NEON, 120), ell)
    pygame.draw.ellipse(scan, (255, 240, 120, 255), ell, 3)
    axis, edge = line
    verdict = t > 0.35
    if style == "neon":                             # a linha inteira acesa, piscando a cor do veredito
        on = verdict and (tick // 6) % 2 == 0
        color = ((EYE_IN if inside else EYE_OUT) if on else EYE_NEON) + (240,)
        if axis == "x":
            ex = round((edge - area.x) * zoom_k)
            pygame.draw.line(scan, color, (ex, 0), (ex, 2 * R), 5)
        else:
            ey = round((edge - area.y) * zoom_k)
            pygame.draw.line(scan, color, (0, ey), (2 * R, ey), 5)
    elif axis == "x":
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
    if verdict:
        sub = "TOCOU NA LINHA!" if inside and touched else "POR POUCO!" if inside else "POR UM TRIZ!"
        ui.text(screen, sub, theme.S, (255, 240, 120), (center[0], center[1] + R + 16))
        ui.text(screen, "DENTRO" if inside else "FORA", theme.XL, (120, 255, 140) if inside else (255, 110, 100),
                (center[0], center[1] + R + 50))


def _eye_path(scan, path, area, zoom_k, contact):
    """Grama: a sombra do caminho da bola no chão (tracejada), a bola nas últimas posições (as mais
    velhas mais apagadas) e o ponto exato do quique."""
    pts = [((x - area.x) * zoom_k, (y - area.y) * zoom_k, z * zoom_k) for x, y, z in path]
    for (ax, ay, _), (bx, by, _) in zip(pts, pts[1:]):
        steps = max(1, round(math.hypot(bx - ax, by - ay) / 10))
        for i in range(0, steps, 2):
            k0, k1 = i / steps, min(1.0, (i + 1) / steps)
            pygame.draw.line(scan, (20, 30, 20, 150), (ax + (bx - ax) * k0, ay + (by - ay) * k0),
                             (ax + (bx - ax) * k1, ay + (by - ay) * k1), 3)
    r = round(7 * zoom_k * 0.7)
    n = len(pts)
    for i, (x, y, z) in enumerate(pts[:-1]):
        a = round(60 + 120 * (i + 1) / max(1, n - 1))
        pygame.draw.circle(scan, (*EYE_BALL, a), (round(x), round(y - z)), r)
        pygame.draw.circle(scan, (40, 44, 20, a), (round(x), round(y - z)), r, 2)
    pygame.draw.ellipse(scan, (*EYE_BALL, 200), contact)
    cx, cy = contact.center
    pygame.draw.line(scan, (255, 255, 255, 230), (cx - 8, cy), (cx + 8, cy), 2)
    pygame.draw.line(scan, (255, 255, 255, 230), (cx, cy - 8), (cx, cy + 8), 2)


# ── o losango dos golpes (legenda da TV) ──────
# o mesmo losango do celular e dos botões da frente do controle (A, X, B e Y nas cores do Xbox)
DIAMOND = (("dribble", "CURTA", (0, -1)), ("special", "BALÃO", (-1, 0)), ("dodge", "MERGULHO", (1, 0)),
           ("attack", "GOLPE", (0, 1)))
DIAMOND_COLORS = {"attack": pad_art.FACE_COLORS["a"], "special": pad_art.FACE_COLORS["x"],
                  "dodge": pad_art.FACE_COLORS["b"], "dribble": pad_art.FACE_COLORS["y"]}
DIAMOND_STEP = 19                   # do meio do losango ao meio de cada botão
BALL_YELLOW = (214, 236, 70)
DIAMOND_R = 10
_LEGENDS = {}


def draw_pad_legend(screen, ui, entries, topright):
    """Legenda dos golpes nos primeiros pontos: um losango por jogador, com o botão de cada golpe no
    aparelho dele. ``entries`` = [(título, rótulos, linha de baixo)], com os rótulos na ordem de DIAMOND:
    (texto, símbolo do PlayStation ou None); texto vazio e sem símbolo = só a cor (o celular)."""
    key = tuple(entries)
    img = _LEGENDS.get(key)
    if img is None:
        if len(_LEGENDS) > 8:
            _LEGENDS.clear()
        img = _LEGENDS[key] = _pad_legend(ui, entries)
    screen.blit(img, img.get_rect(topright=topright))


def _cap_half(ui, label):
    """Meia largura do botão desenhado: bolinha para 1 ou 2 letras, plaquinha para nomes de tecla."""
    text, symbol = label
    if symbol or ui.assets.text_width(text, theme.XS) <= DIAMOND_R * 2 - 6:
        return DIAMOND_R
    return (ui.assets.text_width(text, theme.XS) + 10) // 2


def _side_step(half):
    """Do meio do losango ao botão da esquerda ou da direita (a plaquinha larga vai mais para fora)."""
    return max(DIAMOND_STEP, half + 4)


def _pad_entry_size(ui, entry):
    title, labels, foot = entry
    halves = [_cap_half(ui, lb) for lb in labels]
    name = ui.assets.text_width
    left = name("BALÃO", theme.XS) + 5 + halves[1] + _side_step(halves[1])
    right = _side_step(halves[2]) + halves[2] + 5 + name("MERGULHO", theme.XS)
    width = max(left + right, name(title, theme.XS), name(foot, theme.XS))
    return width, left + (width - left - right) // 2


def _pad_legend(ui, entries):
    pad, gap = 8, 14
    sizes = [_pad_entry_size(ui, e) for e in entries]
    tip = "SEGURE O GOLPE E SOLTE: CHAPADA"
    inner = max(sum(w for w, _ in sizes) + gap * (len(sizes) - 1), ui.assets.text_width(tip, theme.XS))
    surf = pygame.Surface((inner + pad * 2, 132), pygame.SRCALPHA)
    surf.fill((12, 14, 22, 240))
    x = pad + (inner - sum(w for w, _ in sizes) - gap * (len(sizes) - 1)) // 2
    for (title, labels, foot), (w, mid) in zip(entries, sizes):
        ui.text(surf, title, theme.XS, theme.BRASS, (x + w // 2, 11), shadow=False)
        _diamond(surf, ui, (x + mid, 62), labels)
        ui.text(surf, foot, theme.XS, theme.MUTED, (x + w // 2, 112), shadow=False)
        x += w + gap
    ui.text(surf, tip, theme.XS, BALL_YELLOW, (surf.get_width() // 2, surf.get_height() - 8), shadow=False)
    return surf


def _diamond(surf, ui, center, labels):
    cx, cy = center
    for (action, name, (dx, dy)), label in zip(DIAMOND, labels):
        color = DIAMOND_COLORS[action]
        bx, by = cx + dx * DIAMOND_STEP, cy + dy * DIAMOND_STEP
        half = _cap_half(ui, label)
        if dx:
            bx = cx + dx * _side_step(half)
        text, symbol = label
        dark = tuple(c // 2 for c in color)
        if half == DIAMOND_R:
            pygame.draw.circle(surf, theme.SHADOW, (bx, by + 2), DIAMOND_R)
            pygame.draw.circle(surf, dark, (bx, by), DIAMOND_R)
            pygame.draw.circle(surf, color, (bx, by - 1), DIAMOND_R - 2)
        else:
            rect = pygame.Rect(bx - half, by - 8, half * 2, 16)
            surf.fill(theme.SHADOW, rect.move(0, 2))
            pygame.draw.rect(surf, dark, rect, border_radius=4)
            pygame.draw.rect(surf, color, rect.inflate(-4, -4).move(0, -1), border_radius=3)
        if symbol:
            pad_art.draw_symbol(surf, "playstation", symbol, (bx, by - 1), size=4, color=theme.BONE)
        elif text:
            ui.text(surf, text, theme.XS, theme.BONE, (bx, by), shadow=True)
        if dy:
            ui.text(surf, name, theme.XS, color, (bx, by + dy * (DIAMOND_R + 9)), shadow=False)
        else:
            anchor = "midright" if dx < 0 else "midleft"
            ui.text(surf, name, theme.XS, color, (bx + dx * (half + 5), by), anchor=anchor, shadow=False)
