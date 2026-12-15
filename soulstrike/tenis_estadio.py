"""O estádio vivo do tênis: a torcida, os gandulas, os juízes de linha e os fotógrafos.

A torcida (arte em assets/pecas/torcida.png, de tools/gerar_torcida.py) vira a cabeça atrás da bola,
aplaude o ponto, levanta com os braços para cima no game, faz "uuh" com a bola raspando a linha e
puxa a OLA no rali longo. Cada lado da arquibancada torce para um jogador (camisas e bandeirinhas na
cor do time e as faixas VAI <NOME>!), os heróis que não estão jogando assistem da primeira fila e os
pets ficam na grade.

Para não pesar, cada fileira é montada uma vez por partida em faixas (uma por quadro de animação), e
o quadro do jogo só recorta pedaços delas: quem está à esquerda da bola usa a faixa "olhando para a
direita", quem está perto dela a "olhando para o meio" e assim por diante. Os cortes caem sempre no
meio do vão entre dois torcedores, para ninguém ficar com meia cabeça de cada jeito.

Os gandulas buscam a bola depois do ponto e jogam a bola nova para quem vai sacar (ela chega na mão
dele; apertar o GOLPE antes pega a bola na hora). Os juízes de linha levantam o braço no FORA, e os
fotógrafos disparam o flash no ponto que fecha o game e no ace."""
import bisect
import json
import math
import random

import pygame

from . import mascotes, pecas, theme
from .data import CHARACTERS

STATES = ("esq", "meio", "dir", "palmas0", "palmas1", "pe0", "pe1", "uuh")
KEY = (255, 0, 255)             # cor transparente das faixas (blit com colorkey é bem mais rápido)
ROW_H = 68                      # altura da faixa de uma fileira (o torcedor tem 44: sobra para braço e bandeira)
SEAT = 22                       # distância entre duas cadeiras
TOP_ROWS = (34, 62, 90)         # base (o colo) das 3 fileiras de cima, de trás para a frente
BOTTOM_ROWS = (944, 972, 1000)  # e das de baixo (de costas), da frente (perto da quadra) para trás
TOP_H = 100                     # a arquibancada de cima vai de 0 a 100; a placa fica em 88-100
TOP_WALL = 88
BOTTOM_Y = 900                  # a de baixo começa em 900 (placa em 900-912)
WALL_H = 12
TOP_AISLES = (340, 1460)        # escadinhas (sem cadeira)
BOTTOM_AISLES = (560, 1240)
LOOK_BAND = 110                 # até essa distância da bola, a torcida olha para o meio
HERO_X = (180, 430, 640, 1400, 1580, 1730)   # onde os heróis que não estão jogando sentam (1ª fila de cima)
HERO_SCALE = 0.75              # de pé na grade, um pouco maiores que a torcida sentada
OLA_SPEED = 16                  # px por quadro
OLA_HALF = (55, 105)            # meia largura da OLA: no meio de pé com tudo, nas pontas levantando
OLA_GAP = 70                    # quadros entre uma OLA e a próxima
HOT_RALLY = 10                  # a partir de tantos golpes no ponto a torcida puxa a OLA
PETS = (("gato", "top", 830, TOP_WALL + 1), ("papagaio", "top", 1620, TOP_WALL - 1),
        ("cachorro", "bottom", 760, BOTTOM_Y + 4))
PET_SCALE = 0.75
ADS = (("SOUL STRIKE", (236, 188, 62), (30, 26, 46)), ("IARA", (110, 230, 255), (16, 30, 46)),
       ("CACOS", (240, 240, 232), (120, 40, 60)), ("LAG LOBBY", (64, 200, 230), (20, 24, 34)),
       ("CLEPALOVERS", (255, 150, 220), (50, 20, 44)), ("SOUL STRIKE OPEN", (236, 188, 62), (24, 60, 44)))
SEATS = ((46, 92, 160), (38, 78, 140))
# o jeito da arquibancada em cada quadra (tenis_quadras.Quadra.crowd): a arte da torcida, o concreto
# (fundo, degrau par, degrau ímpar, beirada), as cadeiras, a escadinha, a placa vista por trás e o
# fundo das placas de propaganda
LOOKS = {
    "saibro": {"atlas": "torcida", "stand": ((36, 34, 46), (46, 44, 58), (42, 40, 54), (28, 26, 36)),
               "seats": SEATS, "steps": ((70, 68, 80), (54, 52, 64)), "back": ((22, 20, 30), (50, 48, 60)),
               "wall": (20, 22, 34)},
    "grama": {"atlas": "torcida_grama", "stand": ((58, 62, 62), (72, 76, 76), (66, 70, 70), (42, 46, 46)),
              "seats": ((44, 112, 70), (36, 98, 60)), "steps": ((104, 108, 106), (84, 88, 86)),
              "back": ((30, 44, 36), (62, 74, 66)), "wall": (24, 64, 42)},
    "soul": {"atlas": "torcida_soul", "stand": ((14, 10, 24), (24, 18, 40), (20, 15, 34), (9, 7, 16)),
             "seats": ((70, 38, 120), (56, 30, 100)), "steps": ((46, 34, 70), (30, 24, 50)),
             "back": ((10, 8, 18), (60, 40, 100)), "wall": (12, 10, 24)},
}
BALL = (214, 236, 70)
BALL_SEAM = (150, 170, 40)

# gandulas
KID_SPEED = 6.0
KID_BACK = 4.5                  # voltando com a bola
FETCH_DELAY = 18                # quadros depois do ponto até o gandula sair correndo
PICK = 10
THROW_WIND = 8                  # braço para trás
THROW_FLY = 20                  # a bola no ar até a mão de quem saca
THROW_END = 26
THROW_PEAK = 70
OUT_ARM = 45                    # quadros com o braço levantado no FORA
FLASH = 7


def _snap(mids, x):
    """O meio de vão (entre dois torcedores) mais perto de x."""
    i = bisect.bisect_left(mids, x)
    best = None
    for j in (i - 1, i):
        if 0 <= j < len(mids) and (best is None or abs(mids[j] - x) < abs(best - x)):
            best = mids[j]
    return x if best is None else best


class _Row:
    def __init__(self, base, top):
        self.base = base
        self.y = base - ROW_H           # topo da faixa no mundo
        self.top = top                  # True: de frente (arquibancada de cima)
        self.seats = []                 # [x, torcedor, fase]
        self.heroes = []                # [x, chave]
        self.banners = []               # [x, texto, cor]
        self.strips = {}
        self.mids = []


class Torcida:
    def __init__(self, assets, width, net_x, players, seed=0, look="saibro"):
        """`players`: [(lado, chave do personagem, nome)] de quem está jogando; `look`: o jeito da torcida
        e da arquibancada (LOOKS: saibro, grama ou soul)."""
        self.assets = assets
        self.look = LOOKS.get(look, LOOKS["saibro"])
        self.atlas_name = self.look["atlas"] if self._info(self.look["atlas"]) is not None else "torcida"
        self.width, self.net_x = width, net_x
        self.look_x = float(net_x)
        self.react = [None, None]       # por metade (0 = esquerda, torce para o lado 0): [tipo, quadros]
        self.ola = None                 # x da OLA na arquibancada de cima (a de baixo vai ao contrário)
        self.ola_wait = 0
        self.olas = 0
        self.uuhs = 0
        self.pet_mood = None            # (estado, quadros)
        self._built = False
        self._pets = {}
        rng = random.Random(seed)
        info = self._info(self.atlas_name)
        fans = info["fans"] if info else []
        by_team = {0: [], 1: [], None: []}
        for i, f in enumerate(fans):
            by_team[f["time"]].append(i)
        self.flags = {i for i, f in enumerate(fans) if f.get("bandeira")}
        playing = {key for _, key, _ in players}
        others = [c.key for c in CHARACTERS if c.key not in playing]
        heroes = rng.sample(others, min(len(HERO_X), len(others)))
        self.top_rows, self.bottom_rows = [], []
        for top, bases, aisles, rows in ((True, TOP_ROWS, TOP_AISLES, self.top_rows),
                                         (False, BOTTOM_ROWS, BOTTOM_AISLES, self.bottom_rows)):
            for r, base in enumerate(bases):
                row = _Row(base, top)
                x = 14 + (r % 2) * (SEAT // 2)
                while x < width - 10:
                    if fans and rng.random() >= 0.08 and all(abs(x - a) > 14 for a in aisles):
                        half = 0 if x < net_x else 1
                        roll = rng.random()
                        team = half if roll < 0.55 else (1 - half) if roll < 0.65 else None
                        pool = by_team[team] or by_team[None] or list(range(len(fans)))
                        row.seats.append([x + rng.randint(-2, 2), rng.choice(pool), rng.randint(0, 1)])
                    x += SEAT
                rows.append(row)
        front = self.top_rows[-1]
        for x, key in zip(HERO_X, heroes):
            front.heroes.append([x, key])
            front.seats = [s for s in front.seats if abs(s[0] - x) > 20]
        names = {side: name for side, _, name in players}
        mid = self.top_rows[1]
        self.noflag = []                # trechos da 1ª fila sem bandeirinha (o mastro cortaria a faixa)
        for side, x in ((0, 720), (1, 1480)):
            if side in names:
                text = f"VAI {names[side].upper()}!"
                mid.banners.append([x, text, theme.TEAM_COLORS[side]])
                half = len(text) * 6 + 22
                self.noflag.append((x - half, x + half))
        for row in self.top_rows + self.bottom_rows:
            xs = sorted([s[0] for s in row.seats] + [h[0] for h in row.heroes])
            row.mids = [(a + b) / 2 for a, b in zip(xs, xs[1:])]

    @staticmethod
    def _info(name="torcida"):
        path = pecas.PECAS_DIR / f"{name}.json"
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    @property
    def hero_keys(self):
        return [key for _, key in self.top_rows[-1].heroes]

    # ── o que a torcida faz ──────────────────
    def update(self, ball_x, hot):
        """Um quadro: as cabeças vão atrás da bola (com um pouco de atraso) e o rali longo puxa a OLA."""
        self.look_x += (ball_x - self.look_x) * 0.18
        for half in (0, 1):
            r = self.react[half]
            if r is not None:
                r[1] -= 1
                if r[1] <= 0:
                    self.react[half] = None
        if self.pet_mood is not None:
            mood, left = self.pet_mood
            self.pet_mood = (mood, left - 1) if left > 1 else None
        if self.ola is not None:
            self.ola += OLA_SPEED
            if self.ola > self.width + OLA_HALF[1]:
                self.ola = None
                self.ola_wait = OLA_GAP
        elif self.ola_wait > 0:
            self.ola_wait -= 1
        elif hot:
            self.ola = -OLA_HALF[1]
            self.olas += 1

    def point(self, side, big):
        """Ponto do lado `side`: a metade que torce por ele aplaude (ou levanta, se `big`: game ou
        rali longo); no grande a outra metade aplaude também, mais curto."""
        self.react[side] = ["pe" if big else "palmas", 80 if big else 60]
        if big:
            self.react[1 - side] = ["palmas", 40]
        self.pet_mood = ("feliz", 60)

    def uuh(self):
        """Bola raspando a linha (ou o olho da IARA): mãos na cabeça."""
        self.react = [["uuh", 50], ["uuh", 50]]
        self.pet_mood = ("susto", 40)
        self.uuhs += 1

    def state_at(self, x, top, frame):
        """O quadro de quem está sentado em x (sem a fase de cada um)."""
        if self.ola is not None:
            ox = self.ola if top else self.width - self.ola
            d = abs(x - ox)
            if d < OLA_HALF[0]:
                return "pe1"
            if d < OLA_HALF[1]:
                return "pe0"
        half = 0 if x < self.net_x else 1
        r = self.react[half]
        if r is not None:
            if r[0] == "uuh":
                return "uuh"
            if r[0] == "palmas":
                return ("palmas0", "palmas1")[(frame // 6 + half) % 2]
            return ("pe0", "pe1")[(frame // 8 + half) % 2]
        if x < self.look_x - LOOK_BAND:
            return "dir"
        if x > self.look_x + LOOK_BAND:
            return "esq"
        return "meio"

    def segments(self, row, x0, x1, frame):
        """Os pedaços [a, b) da fileira entre x0 e x1, cada um com o quadro dele."""
        cuts = [self.look_x - LOOK_BAND, self.look_x + LOOK_BAND, self.net_x]
        if self.ola is not None:
            ox = self.ola if row.top else self.width - self.ola
            cuts += [ox - OLA_HALF[1], ox - OLA_HALF[0], ox + OLA_HALF[0], ox + OLA_HALF[1]]
        pts = sorted({round(_snap(row.mids, c)) for c in cuts if x0 < c < x1})
        pts = [x0] + [p for p in pts if x0 < p < x1] + [x1]
        out = []
        for a, b in zip(pts, pts[1:]):
            st = self.state_at((a + b) / 2, row.top, frame)
            if out and out[-1][2] == st:
                out[-1][1] = b
            else:
                out.append([a, b, st])
        return out

    # ── montagem (uma vez, no primeiro desenho) ──
    def _build(self):
        self._built = True
        atlas = pecas.image(self.atlas_name)
        info = self._info(self.atlas_name)
        self._top_bg = self._stand_bg(True)
        self._bottom_bg = self._stand_bg(False)
        self._wall = self._ads()
        if atlas is None or info is None:
            return
        cw, ch = info["cell"]
        states = info["states"]
        cells = {}

        def cell(fan, view, state):
            k = (fan, view, state)
            if k not in cells:
                col = (0 if view == "frente" else len(states)) + states.index(state)
                cells[k] = atlas.subsurface((col * cw, fan * ch, cw, ch))
            return cells[k]

        display = pygame.display.get_surface() is not None
        for row in self.top_rows + self.bottom_rows:
            view = "frente" if row.top else "costas"
            for state in STATES:
                strip = pygame.Surface((self.width, ROW_H))
                strip.fill(KEY)
                for x, fan, phase in row.seats:
                    st = state
                    if phase and state[-1] in "01":          # metade da torcida bate palma no contratempo
                        st = state[:-1] + ("1" if state[-1] == "0" else "0")
                    strip.blit(cell(fan, view, st), (x - cw // 2, ROW_H - ch))
                    if fan in self.flags and not (row is self.top_rows[-1] and
                                                  any(a < x < b for a, b in self.noflag)):
                        self._flag(strip, x, st, 0 if x < self.net_x else 1)
                for x, key in row.heroes:
                    img = self._hero(key, state)
                    if img is not None:
                        strip.blit(img, img.get_rect(midbottom=(x, ROW_H + 6)))
                for x, text, color in row.banners:
                    self._banner(strip, x, text, color, state)
                if display:
                    strip = strip.convert()
                strip.set_colorkey(KEY, pygame.RLEACCEL)
                row.strips[state] = strip

    def _hero(self, key, state):
        sprites = self.assets.sprites.get(key)
        if sprites is None:
            return None
        if state in ("esq", "meio", "dir"):
            direction = {"esq": "esquerda", "meio": "frente", "dir": "direita"}[state]
            img = sprites.pose(direction, "parado", 0)
        elif state.startswith("palmas"):
            img = sprites.pose("frente", "vibra", int(state[-1]))
        elif state.startswith("pe"):
            img = sprites.pose("frente", "comemora", int(state[-1]))
        else:
            img = sprites.pose("frente", "lamenta", 0)
        w, h = img.get_size()
        return pygame.transform.scale(img, (max(1, round(w * HERO_SCALE)), max(1, round(h * HERO_SCALE))))

    @staticmethod
    def _flag(strip, x, state, side):
        """Bandeirinha na cor do time: em pé ela sobe e balança."""
        color = theme.TEAM_COLORS[side]
        up = 8 if state.startswith("pe") else -4 if state == "uuh" else 0
        sx, top = x + 9, ROW_H - 52 - up
        pygame.draw.line(strip, (210, 200, 180), (sx, ROW_H - 16 - up), (sx, top), 2)
        wave = 2 if state in ("pe1", "palmas1") else 0
        pts = [(sx + 1, top), (sx + 15, top + wave), (sx + 15, top + 10 + wave), (sx + 1, top + 10)]
        pygame.draw.polygon(strip, color, pts)
        pygame.draw.line(strip, (240, 240, 232), (sx + 1, top + 5), (sx + 15, top + 5 + wave), 2)
        pygame.draw.polygon(strip, (20, 18, 26), pts, 1)

    def _banner(self, strip, x, text, color, state):
        """Faixa segurada por dois torcedores, na cor do time, com o nome de quem joga. Fica igual em
        todos os quadros (a faixa passa por cima de vários vãos, e os cortes não podem aparecer nela)."""
        img = self.assets.text(text, 12, (250, 250, 246))
        w = img.get_width() + 18
        r = pygame.Rect(0, 0, w, 18)
        r.midbottom = (x, ROW_H - 12)
        for px in (r.x + 2, r.right - 4):
            strip.fill((210, 200, 180), (px, r.y - 6, 2, 30))
        strip.fill((18, 16, 24), r.inflate(2, 2))
        strip.fill(color, r)
        strip.fill(tuple(max(0, c - 40) for c in color), (r.x, r.bottom - 3, r.w, 3))
        strip.blit(img, img.get_rect(center=(r.centerx, r.centery - 1)))

    def _stand_bg(self, top):
        """O concreto, os degraus e as cadeiras (as vazias aparecem entre os torcedores)."""
        h = TOP_H if top else 1000 - BOTTOM_Y
        look = self.look
        bg, even, odd, edge = look["stand"]
        surf = pygame.Surface((self.width, h))
        surf.fill(bg)
        rows = self.top_rows if top else self.bottom_rows
        oy = 0 if top else BOTTOM_Y
        for i, row in enumerate(rows):
            base = row.base - oy
            surf.fill(even if i % 2 else odd, (0, base - 26, self.width, 22))
            surf.fill(edge, (0, base - 4, self.width, 4))
            x = 14 + (i % 2) * (SEAT // 2)
            aisles = TOP_AISLES if top else BOTTOM_AISLES
            while x < self.width - 10:
                if all(abs(x - a) > 14 for a in aisles):
                    c = look["seats"][(x // SEAT) % 2]
                    surf.fill(c, (x - 8, base - 20, 16, 9) if top else (x - 8, base - 14, 16, 6))
                    surf.fill(tuple(max(0, v - 16) for v in c), (x - 8, base - 9, 16, 4))
                x += SEAT
        for a in (TOP_AISLES if top else BOTTOM_AISLES):        # escadinhas
            surf.fill(look["steps"][0], (a - 10, 0, 20, h))
            for y in range(4, h, 8):
                surf.fill(look["steps"][1], (a - 10, y, 20, 2))
        if not top:
            surf.fill(look["back"][0], (0, 0, self.width, WALL_H))      # placa vista por trás
            for x in range(20, self.width, 60):
                surf.fill(look["back"][1], (x, 2, 3, WALL_H - 2))
        if pygame.display.get_surface() is not None:
            surf = surf.convert()
        return surf

    def _ads(self):
        """Placas de propaganda e a grade da arquibancada de cima."""
        surf = pygame.Surface((self.width, WALL_H + 3), pygame.SRCALPHA)
        surf.fill(self.look["wall"], (0, 3, self.width, WALL_H))
        for i, x in enumerate(range(30, self.width, 250)):
            text, fg, bg = ADS[i % len(ADS)]
            surf.fill(bg, (x, 4, 220, WALL_H - 2))
            img = self.assets.text(text, 12, fg)
            surf.blit(img, img.get_rect(center=(x + 110, 3 + WALL_H // 2)))
        surf.fill((170, 176, 190), (0, 0, self.width, 2))          # a grade
        for x in range(0, self.width, 40):
            surf.fill((130, 136, 150), (x, 0, 2, 4))
        return surf

    # ── desenho ──────────────────────────────
    def draw(self, view, cam, frame):
        if not self._built:
            self._build()
        vw, vh = view.get_size()
        x0 = max(0, int(cam.x))
        x1 = min(self.width, int(cam.x + vw) + 1)
        if x1 <= x0:
            return
        cx, cy = round(cam.x), round(cam.y)
        if cam.y < TOP_H + 4:
            view.blit(self._top_bg, (x0 - cx, -cy), (x0, 0, x1 - x0, TOP_H))
            self._rows(view, self.top_rows, x0, x1, cx, cy, vh, frame)
            view.blit(self._wall, (x0 - cx, TOP_WALL - 3 - cy), (x0, 0, x1 - x0, WALL_H + 3))
            self._draw_pets(view, cam, frame, True)
        if cam.y + vh > BOTTOM_Y:
            view.blit(self._bottom_bg, (x0 - cx, BOTTOM_Y - cy), (x0, 0, x1 - x0, 1000 - BOTTOM_Y))
            self._draw_pets(view, cam, frame, False)
            self._rows(view, self.bottom_rows, x0, x1, cx, cy, vh, frame)

    def _rows(self, view, rows, x0, x1, cx, cy, vh, frame):
        for row in rows:
            if not row.strips or row.y > cy + vh or row.base < cy:        # fileira fora da tela
                continue
            for a, b, st in self.segments(row, x0, x1, frame):
                view.blit(row.strips[st], (a - cx, row.y - cy), (a, 0, b - a, ROW_H))

    def _pet(self, pet, mood, i):
        key = (pet, mood, i)
        img = self._pets.get(key)
        if img is None:
            frames = mascotes.frames(pet, mood) or mascotes.frames(pet, "parado")
            if frames:
                src = frames[i % len(frames)]
            else:
                src = pecas.image(f"mascote_{pet}_sentado")
                if src is None:
                    return None
            w, h = src.get_size()
            img = pygame.transform.scale(src, (max(1, round(w * PET_SCALE)), max(1, round(h * PET_SCALE))))
            self._pets[key] = img
        return img

    def _draw_pets(self, view, cam, frame, top):
        mood = self.pet_mood[0] if self.pet_mood else "parado"
        speed = mascotes.SPEED.get(mood, 14)
        for pet, stand, x, y in PETS:
            if (stand == "top") != top:
                continue
            img = self._pet(pet, mood, frame // speed)
            if img is not None:
                view.blit(img, img.get_rect(midbottom=(round(x - cam.x), round(y - cam.y))))


class _Kid:
    def __init__(self, x, y, crouch, tone):
        self.post = (float(x), float(y))
        self.x, self.y = float(x), float(y)
        self.crouch = crouch            # o da rede fica agachado; os do fundo, de pé com as mãos para trás
        self.tone = tone
        self.state = "post"             # post | run | pick | carry | throw
        self.t = 0
        self.facing = 1
        self.ball = False


class Equipe:
    """Gandulas, juízes de linha e fotógrafos."""

    def __init__(self, kid_posts, judges, photographers, bounds, net_x):
        """`kid_posts`: [(x, y, agachado?)]; `judges` e `photographers`: [(x, y)];
        `bounds`: (x0, y0, x1, y1), até onde o gandula corre atrás da bola."""
        self.net_x = net_x
        self.kids = [_Kid(x, y, crouch, "ab"[i % 2]) for i, (x, y, crouch) in enumerate(kid_posts)]
        self.judges = [{"x": x, "y": y, "arm": 0} for x, y in judges]
        self.photos = [{"x": x, "y": y, "aim": 0, "shots": [], "flash": 0} for x, y in photographers]
        self.bounds = bounds
        self.fetcher = None
        self.pending = False            # a bola do ponto que acabou ainda está no chão (ninguém pegou)
        self.loose = None               # (x, y) dessa bola depois que o próximo ponto começou
        self.wait = 0
        self.throw = None               # {"kid", "t", "from"}: a bola nova voando para quem saca
        self.picked = self.thrown = self.calls = self.flashes = 0
        self.t = 0
        self._rng = random.Random(7)
        self._next_photo = 400

    # ── bola ─────────────────────────────────
    def _clamp(self, x, y):
        x0, y0, x1, y1 = self.bounds
        return min(x1, max(x0, x)), min(y1, max(y0, y))

    def _send(self, x, y):
        idle = [k for k in self.kids if k.state == "post" and (self.throw is None or k is not self.throw["kid"])]
        if not idle:
            return
        tx, ty = self._clamp(x, y)
        kid = min(idle, key=lambda k: math.hypot(k.x - tx, k.y - ty))
        kid.state, kid.t = "run", 0
        self.fetcher = kid

    def release(self, ball):
        """Começo do ponto: se a bola do ponto que acabou ainda está no chão, ela fica lá para o
        gandula pegar (a bola da partida vai para quem saca)."""
        if self.pending and not ball.hidden:
            self.loose = self._clamp(ball.x, ball.y)
            if self.fetcher is None:
                self._send(*self.loose)
        self.pending = False
        self.wait = 0

    def serve_ball(self, match, throw):
        """A bola nova: o gandula do fundo do lado de quem saca joga para ele (no 2º saque, não)."""
        ball = match.ball
        ball.hidden = False
        self.throw = None
        if not throw:
            return
        srv = match.server
        left = srv.x < self.net_x
        kids = [k for k in self.kids if not k.crouch and k.state == "post" and (k.post[0] < self.net_x) == left]
        if not kids:
            return
        kid = min(kids, key=lambda k: abs(k.y - srv.y))
        kid.state, kid.t = "throw", 0
        kid.facing = 1 if srv.x > kid.x else -1
        self.throw = {"kid": kid, "t": 0, "from": (kid.x + kid.facing * 14, kid.y)}
        ball.hidden = True
        self.thrown += 1

    def catch(self, ball):
        """Quem saca pegou a bola (chegou ou ele apertou o GOLPE antes)."""
        if self.throw is not None:
            self.throw = None
            ball.hidden = False

    def thrown_ball(self, ball):
        """(x, y, z) da bola no ar, ou None."""
        th = self.throw
        if th is None or th["t"] < THROW_WIND:
            return None
        k = min(1.0, (th["t"] - THROW_WIND) / THROW_FLY)
        fx, fy = th["from"]
        x = fx + (ball.x - fx) * k
        y = fy + (ball.y - fy) * k
        z = 26 + (ball.z - 26) * k + THROW_PEAK * 4 * k * (1 - k)
        return x, y, z

    # ── juízes e fotógrafos ──────────────────
    def out_call(self, x):
        """FORA!: o juiz de linha daquele lado levanta o braço."""
        if not self.judges:
            return
        j = min(self.judges, key=lambda j: abs(j["x"] - x))
        j["arm"] = OUT_ARM
        self.calls += 1

    def photo(self, big=True):
        """Flashes: no ponto grande os dois fotógrafos disparam algumas vezes."""
        for i, p in enumerate(self.photos):
            if not big and i:
                break
            start = self._rng.randint(0, 6)
            p["shots"] = [start + k * self._rng.randint(6, 9) for k in range(3 if big else 1)]
            p["aim"] = max(p["aim"], p["shots"][-1] + 16)

    # ── um quadro ────────────────────────────
    def update(self, match):
        self.t += 1
        ball = match.ball
        if match.dead and ball.held_by is None and not ball.hidden:
            self.pending = True
            if self.fetcher is None:
                self.wait += 1
                if self.wait >= FETCH_DELAY:
                    self._send(ball.x, ball.y)
        for kid in self.kids:
            self._kid_step(kid, match)
        th = self.throw
        if th is not None:
            th["t"] += 1
            if match.state != "saque" or ball.held_by is None or th["t"] >= THROW_WIND + THROW_FLY:
                self.catch(ball)
        for j in self.judges:
            if j["arm"] > 0:
                j["arm"] -= 1
        for p in self.photos:
            if p["aim"] > 0:
                p["aim"] -= 1
            if p["flash"] > 0:
                p["flash"] -= 1
            if p["shots"]:
                p["shots"] = [s - 1 for s in p["shots"]]
                if p["shots"][0] <= 0:
                    p["shots"].pop(0)
                    p["flash"] = FLASH
                    self.flashes += 1
        self._next_photo -= 1
        if self._next_photo <= 0 and self.photos:             # de vez em quando, uma foto qualquer
            self._next_photo = self._rng.randint(300, 700)
            p = self._rng.choice(self.photos)
            if not p["shots"]:
                p["shots"] = [10]
                p["aim"] = max(p["aim"], 26)

    def _kid_step(self, kid, match):
        kid.t += 1
        ball = match.ball
        if kid.state == "run":
            live = self.loose is None and match.dead and ball.held_by is None and not ball.hidden
            target = self._clamp(ball.x, ball.y) if live else self.loose
            if target is None:                  # a bola sumiu (outro pegou): volta
                kid.state = "carry"
                return
            if self._move(kid, target, KID_SPEED):
                kid.state, kid.t, kid.ball = "pick", 0, True
                if live:
                    ball.hidden = True
                    ball.vx = ball.vy = ball.vz = 0.0
                    ball.z = 0.0
                    ball.trail.clear()
                else:
                    self.loose = None
                self.pending = False
                self.picked += 1
        elif kid.state == "pick":
            if kid.t >= PICK:
                kid.state, kid.t = "carry", 0
        elif kid.state == "carry":
            if self._move(kid, kid.post, KID_BACK):
                kid.state, kid.t, kid.ball = "post", 0, False
                kid.x, kid.y = kid.post
                if self.fetcher is kid:
                    self.fetcher = None
        elif kid.state == "throw":
            if kid.t >= THROW_END:
                kid.state, kid.t = "post", 0

    @staticmethod
    def _move(kid, target, speed):
        dx, dy = target[0] - kid.x, target[1] - kid.y
        d = math.hypot(dx, dy)
        if abs(dx) > 2:
            kid.facing = 1 if dx > 0 else -1
        if d <= speed:
            kid.x, kid.y = target
            return True
        kid.x += dx / d * speed
        kid.y += dy / d * speed
        return False

    # ── desenho ──────────────────────────────
    def _kid_img(self, kid):
        if kid.state in ("run", "carry"):
            name, flip = f"correndo{(kid.t // 4) % 4}", kid.facing < 0
        elif kid.state == "pick":
            name, flip = "pegando0", kid.facing < 0
        elif kid.state == "throw":
            name, flip = f"jogando{0 if kid.t < THROW_WIND else 1}", kid.facing < 0
        elif kid.crouch:
            name, flip = f"agachado{(self.t // 30) % 2}", False
        else:
            name, flip = f"de_pe{1 if (self.t // 90 + int(kid.post[0])) % 4 == 3 else 0}", False
        return _flipped(f"gandula_{kid.tone}_{name}", flip)

    def draw(self, view, cam, ball_x):
        for j in self.judges:
            if j["arm"] > 0:                    # o braço levantado fica do lado da bola
                img = _flipped("juiz_linha_braco0", j["x"] > ball_x)
            elif abs(ball_x - j["x"]) <= 150:
                img = _flipped("juiz_linha_sentado0", False)
            else:                               # olhando para o lado da bola
                img = _flipped("juiz_linha_sentado1", ball_x > j["x"])
            if img is None:
                continue
            view.blit(img, img.get_rect(midbottom=(round(j["x"] - cam.x), round(j["y"] - cam.y))))
        for p in self.photos:
            img = pecas.image("fotografo_mira0" if p["aim"] > 0 else "fotografo_olha0")
            if img is None:
                continue
            x, y = round(p["x"] - cam.x), round(p["y"] - cam.y)
            view.blit(img, img.get_rect(midbottom=(x, y)))
            if p["flash"] > 0:
                _flash(view, x, y - 38, p["flash"] / FLASH)
        for kid in self.kids:
            img = self._kid_img(kid)
            x, y = round(kid.x - cam.x), round(kid.y - cam.y)
            view.blit(pecas.shadow(30, 9, 70), (x - 15, y - 4))
            if img is not None:
                view.blit(img, img.get_rect(midbottom=(x, y + 2)))
            if kid.ball and kid.state in ("carry", "pick"):
                hx = x + kid.facing * (12 if kid.state == "carry" else 15)
                _ball(view, hx, y - (24 if kid.state == "carry" else 6), 5)

    def draw_ball(self, view, cam, ball):
        """A bola voando do gandula para quem saca (com a sombra no chão)."""
        pos = self.thrown_ball(ball)
        if pos is None:
            return
        x, y, z = pos
        gx, gy = round(x - cam.x), round(y - cam.y)
        view.blit(pecas.shadow(12, 5, 90), (gx - 6, gy - 2))
        _ball(view, gx, gy - round(z), 6)


_FLIPS = {}


def _flipped(name, flip):
    """A peça (assets/pecas), virada para a esquerda se `flip`."""
    img = pecas.image(name)
    if img is None or not flip:
        return img
    if name not in _FLIPS:
        _FLIPS[name] = pygame.transform.flip(img, True, False)
    return _FLIPS[name]


def _ball(view, x, y, r):
    pygame.draw.circle(view, (40, 44, 20), (x, y), r + 1)
    pygame.draw.circle(view, BALL, (x, y), r)
    pygame.draw.arc(view, BALL_SEAM, (x - r + 1, y - r + 1, r * 2 - 2, r * 2 - 2), 0.3, 2.8, 1)


_FLASH = {}


def _flash(view, x, y, k):
    """Clarão do flash (k de 1 a 0)."""
    step = max(1, round(k * 6))
    img = _FLASH.get(step)
    if img is None:
        r = 6 + step * 3
        img = pygame.Surface((r * 4, r * 4), pygame.SRCALPHA)
        c = r * 2
        pygame.draw.circle(img, (255, 255, 230, 40 + step * 12), (c, c), r * 2)
        pygame.draw.circle(img, (255, 255, 255, 120 + step * 20), (c, c), r)
        pygame.draw.line(img, (255, 255, 255, 200), (c - r * 2, c), (c + r * 2, c), 2)
        pygame.draw.line(img, (255, 255, 255, 200), (c, c - r * 2), (c, c + r * 2), 2)
        _FLASH[step] = img
    view.blit(img, img.get_rect(center=(x, y)))
