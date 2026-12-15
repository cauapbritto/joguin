"""A entrada em quadra do tênis: vestiário, túnel, a saída no estádio cheio, a apresentação de cada
tenista com a faixa de TV, a moeda da IARA na rede e a câmera subindo até virar a câmera do jogo.

O estádio em 3D vem pronto em vídeos (assets/entrada/, feitos por tools/gerar_entrada.py com a arte
do próprio jogo), um por quadra (saibro, grama e Soul), sem ninguém em quadra. Junto de cada vídeo vai
a câmera de cada quadro (posição, para onde olha, abertura), e o jogo desenha por cima, na hora, os
dois tenistas escolhidos no lugar e no tamanho certos, com sombra, a moeda girando e os letreiros.

Os quadros do vídeo são WebP de 960 x 540 a 30 por segundo, abertos um por um (não ficam todos na
memória). Sem a pasta do vídeo (jogo antigo ou arquivo apagado), a entrada simplesmente não acontece.

Regra ENTRADA (opções do tênis): COMPLETA na primeira partida da dupla e CURTA (só a moeda e a subida)
na revanche; CURTA sempre; ou DESLIGADA (o P1 saca primeiro, como antes). ATACAR ou OK avança um
plano e START pula tudo; o celular mostra ENTRANDO NA QUADRA com AVANÇAR e PULAR.

Com a NARRAÇÃO ligada (tenis_narracao), a IARA fala pelos alto-falantes: chama do vestiário, dá as
boas-vindas, apresenta cada lado pelo nome, joga a moeda e deseja bom jogo. As apresentações andam
mais devagar e cada plano espera a fala terminar; a legenda passa a ser a da fala."""
import json
import math

import pygame

from . import config
from . import tenis_narracao as narr

DIR = config.ASSETS_DIR / "entrada"
SIZE = (960, 540)                   # tamanho dos quadros do vídeo
PLATE_FPS = 30
STEP = config.FPS // PLATE_FPS      # quadros do jogo por quadro do vídeo
COURTS = {"quadra_saibro": "saibro", "quadra_grama": "grama", "quadra_tenis_soul": "soul"}

# ── o estádio (o gerador monta o 3D com estas medidas; o jogo usa para recortar e cobrir) ──
TUNNEL_X, TUNNEL_W, TUNNEL_H, TUNNEL_LEN = 560, 112, 132, 420     # boca na arquibancada de baixo
NET_X, NET_Y0, NET_Y1, NET_TOP = 900, 170, 830, 54                # a rede (a fita fica em 50-54)
FOOT = 24                           # do centro do tenista (x, y do jogo) até o pé do desenho
BODY = 68 * 1.4                     # altura do tenista no mundo (o sprite tem 68 e o tênis aumenta 1,4)

# ── os planos ──
# o drone: quadros 0..DRONE_SPLIT-1 = túnel e saída; SUBIDA_FROM..DRONE_END-1 = a subida até a câmera
# do jogo, que vai aparecendo por baixo a partir de FADE0
DRONE_SPLIT, DRONE_END, FADE0 = 134, 226, 206
SUBIDA_FROM = 168                   # a subida começa aqui (antes disso a câmera ainda olha para o túnel)
WALK = 3.0                          # unidades do mundo por quadro do vídeo
PATHS = {0: ((536, 1010), (536, 880), (858, 430)), 1: ((586, 1036), (586, 880), (946, 418))}
NET_SPOTS = {0: PATHS[0][-1], 1: PATHS[1][-1]}          # onde os dois ficam na moeda e na subida
PRESENT_SPOTS = {0: (330, 540), 1: (1470, 460)}        # onde cada um é apresentado
COIN = (902, 424)                   # a moeda sobe e desce em cima da rede, entre os dois
VEST_SPOTS = {0: (176, 168), 1: (352, 176)}            # na frente dos armários (o banco fica atrás)
VEST_DOOR = (500, 168)              # a porta da quadra, na parede da direita
VEST_ROOM = (520, 420, 190)         # largura, fundo e altura do vestiário
LOCKERS = 10                        # armários na parede do fundo (5 azuis e 5 vermelhos)
LOCKER_OF = {0: 3, 1: 7}            # o armário de cada tenista
PLATE_ROW = (76, 88)                # a plaquinha do nome no armário (altura, de cima para baixo)

PLATES = {"vestiario": 78, "drone": DRONE_END, "apres0": 54, "apres1": 54, "moeda": 78}

# a regra ENTRADA (settings "tenis_entrada")
MODES = ("completa", "curta", "desligada")
LABELS = {"completa": "COMPLETA", "curta": "CURTA", "desligada": "DESLIGADA"}


def walker(side, t):
    """(x, y) do pé do tenista `side` andando do túnel até a rede, no quadro `t` do vídeo; a direção
    (dx, dy) e quanto já andou (None = chegou)."""
    pts = PATHS[side]
    d = max(0.0, t) * WALK
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        seg = math.hypot(x1 - x0, y1 - y0)
        if d <= seg:
            k = d / seg
            return (x0 + (x1 - x0) * k, y0 + (y1 - y0) * k), ((x1 - x0) / seg, (y1 - y0) / seg), max(0.0, t) * WALK
        d -= seg
    return pts[-1], ((1.0, 0.0) if side == 0 else (-1.0, 0.0)), None


def look_at(pos, target):
    """(yaw, pitch) em graus para a câmera em `pos` olhar para `target`."""
    dx, dy, dz = (target[0] - pos[0], target[1] - pos[1], target[2] - pos[2])
    return math.degrees(math.atan2(dy, dx)), -math.degrees(math.atan2(dz, math.hypot(dx, dy)))


class Cam:
    """A câmera de um quadro do vídeo: projeta pontos do mundo (x, y do chão, z para cima) na tela."""

    def __init__(self, x, y, z, yaw, pitch, roll=0.0, fov=60.0, size=SIZE):
        self.pos = (x, y, z)
        self.w, self.h = size
        th, ph, rl = math.radians(yaw), math.radians(pitch), math.radians(roll)
        F = (math.cos(ph) * math.cos(th), math.cos(ph) * math.sin(th), -math.sin(ph))
        R = (-math.sin(th), math.cos(th), 0.0)
        U = (math.sin(ph) * math.cos(th), math.sin(ph) * math.sin(th), math.cos(ph))
        if rl:
            c, s = math.cos(rl), math.sin(rl)
            R, U = (tuple(r * c + u * s for r, u in zip(R, U)), tuple(u * c - r * s for r, u in zip(R, U)))
        self.F, self.R, self.U = F, R, U
        self.f = (self.w / 2) / math.tan(math.radians(fov) / 2)

    @classmethod
    def of(cls, row, size=SIZE):
        x, y, z, yaw, pitch, roll, fov = row
        return cls(x, y, z, yaw, pitch, roll, fov, size)

    def depth(self, p):
        return sum((a - b) * c for a, b, c in zip(p, self.pos, self.F))

    def project(self, p):
        """(x, y, profundidade) na tela, ou None se o ponto está atrás da câmera."""
        v = (p[0] - self.pos[0], p[1] - self.pos[1], p[2] - self.pos[2])
        zc = v[0] * self.F[0] + v[1] * self.F[1] + v[2] * self.F[2]
        if zc <= 1.0:
            return None
        rx = v[0] * self.R[0] + v[1] * self.R[1] + v[2] * self.R[2]
        uy = v[0] * self.U[0] + v[1] * self.U[1] + v[2] * self.U[2]
        return (self.w / 2 + self.f * rx / zc, self.h / 2 - self.f * uy / zc, zc)

    def scale_at(self, zc):
        """Pixels da tela por unidade do mundo na profundidade `zc`."""
        return self.f / zc

    def inside_tunnel(self):
        x, y, z = self.pos
        return y > 900 and abs(x - TUNNEL_X) < TUNNEL_W / 2 and z < TUNNEL_H


def plate_dir(name, court_key=None):
    """A pasta de um vídeo: o vestiário é um só; os outros, um por quadra."""
    if name == "vestiario":
        return DIR / "vestiario"
    return DIR / COURTS.get(court_key, "saibro") / name


def read_cams(folder):
    try:
        data = json.loads((folder / "cams.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data.get("cams") or None


def frame_path(folder, i):
    return folder / f"{i:04d}.webp"


def load_frame(path):
    """Um quadro do vídeo como Surface (pelo pygame; se o pygame não abrir WebP, pelo Pillow)."""
    try:
        return pygame.image.load(str(path))
    except (pygame.error, FileNotFoundError):
        pass
    try:
        from PIL import Image
        with Image.open(path) as im:
            im = im.convert("RGB")
            return pygame.image.frombuffer(im.tobytes(), im.size, "RGB")
    except (OSError, ImportError, ValueError):
        return None


# ═══════════════════════════════════════════════════════════════════════
#  os vídeos
# ═══════════════════════════════════════════════════════════════════════
class Plate:
    """Um vídeo da entrada: os quadros (abertos na hora, guardando só os últimos) e as câmeras."""

    def __init__(self, folder):
        self.folder = folder
        self.cams = read_cams(folder) or []
        self.n = len(self.cams)
        self._cache = {}

    @property
    def ok(self):
        return self.n > 0 and frame_path(self.folder, 0).is_file() and frame_path(self.folder, self.n - 1).is_file()

    def _index(self, i):
        return max(0, min(self.n - 1, int(i)))

    def frame(self, i):
        i = self._index(i)
        img = self._cache.get(i)
        if img is None:
            img = load_frame(frame_path(self.folder, i))
            if img is not None and pygame.display.get_surface() is not None:
                img = img.convert()
            if len(self._cache) > 3:
                self._cache.clear()
            self._cache[i] = img
        return img

    def cam(self, i):
        return Cam.of(self.cams[self._index(i)])


SHOTS_FULL = ("vestiario", "drone", "apres0", "apres1", "moeda", "subida", "posicoes")
SHOTS_SHORT = ("moeda", "subida", "posicoes")
PLATE_OF = {"vestiario": "vestiario", "drone": "drone", "apres0": "apres0", "apres1": "apres1", "moeda": "moeda",
            "subida": "drone"}
FIRST = {"subida": SUBIDA_FROM}                      # o primeiro quadro do vídeo em cada plano
LAST = {"drone": DRONE_SPLIT, "subida": DRONE_END}   # e o fim (sem isso, o vídeo inteiro)
TOSS = (6, 44)                      # quadros do vídeo da moeda: sobe e cai
RESULT = 48                         # a partir daqui, o resultado da moeda
POSITIONS_MAX = 150                 # quadros do jogo para irem até o lugar do saque
BAR = 44                            # as faixas pretas de cinema
NEXT_GAP = 10                       # quadros entre dois AVANÇAR (o mesmo aperto não pula dois planos)
# com a voz da IARA (tenis_narracao): as apresentações andam a 2/3 (dá tempo do "Do lado azul... NOME!")
# e estes planos esperam a fala acabar no último quadro (no máximo HOLD_MAX quadros do jogo)
VOICE_SPEED = {"apres0": 2 / 3, "apres1": 2 / 3}
HOLD_SHOTS = ("vestiario", "apres0", "apres1", "moeda")
HOLD_MAX = 360
VOICE_AT = {"vestiario": 4, "drone": 20, "apres": 2, "revanche": 1, "subida": SUBIDA_FROM + 4}


def needed(short):
    return {PLATE_OF[s] for s in (SHOTS_SHORT if short else SHOTS_FULL) if s in PLATE_OF}


_DECODES = {}


def available(court_key, short=False):
    """Os vídeos desta entrada estão no jogo (e este computador abre WebP, pelo pygame ou pelo Pillow)?"""
    plates = [Plate(plate_dir(name, court_key)) for name in needed(short)]
    if not all(p.ok for p in plates):
        return False
    first = frame_path(plates[0].folder, 0)
    if first not in _DECODES:
        _DECODES[first] = load_frame(first) is not None
    return _DECODES[first]


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def sprite_dir(cam, move):
    """A direção do desenho de quem anda em `move` (no chão), vista desta câmera."""
    fx, fy = cam.F[0] + cam.U[0], cam.F[1] + cam.U[1]
    n = math.hypot(fx, fy) or 1.0
    fx, fy = fx / n, fy / n
    a = move[0] * fx + move[1] * fy
    b = move[0] * cam.R[0] + move[1] * cam.R[1]
    if abs(a) >= abs(b):
        return "costas" if a > 0 else "frente"
    return "direita" if b > 0 else "esquerda"


def coin_image(phase, size, face=None):
    """A moeda girando (elipse dourada que afina e engorda) ou, com `face` (0 = CARA, 1 = COROA), parada
    de frente mostrando o desenho."""
    s = pygame.Surface((size * 2 + 8, size * 2 + 8), pygame.SRCALPHA)
    k = 1.0 if face is not None else abs(math.cos(phase))
    w = max(3, round(size * 2 * k))
    r = pygame.Rect(0, 0, w, size * 2)
    r.center = s.get_rect().center
    edge = r.inflate(6, 0).move(3, 0) if face is None else r.inflate(4, 4)
    pygame.draw.ellipse(s, (150, 96, 24), edge)
    up = math.cos(phase) > 0 if face is None else True
    pygame.draw.ellipse(s, (250, 206, 84) if up else (226, 176, 64), r)
    pygame.draw.ellipse(s, (255, 236, 160), r.inflate(-max(2, w // 7), -max(2, size // 4)), max(1, size // 14))
    cx, cy = r.center
    ink = (176, 112, 28)
    if face == 0:                       # CARA: o rosto da IARA (dois olhos e o sorriso)
        e = max(2, size // 6)
        pygame.draw.circle(s, ink, (cx - size // 3, cy - size // 6), e)
        pygame.draw.circle(s, ink, (cx + size // 3, cy - size // 6), e)
        pygame.draw.arc(s, ink, (cx - size // 2, cy - size // 4, size, size // 1.4), math.pi * 1.1, math.pi * 1.9,
                        max(2, size // 9))
    elif face == 1:                     # COROA
        h = size * 0.5
        pts = [(cx - size * 0.55, cy + h * 0.6), (cx - size * 0.55, cy - h * 0.4), (cx - size * 0.28, cy),
               (cx, cy - h * 0.8), (cx + size * 0.28, cy), (cx + size * 0.55, cy - h * 0.4),
               (cx + size * 0.55, cy + h * 0.6)]
        pygame.draw.polygon(s, ink, pts)
    elif w > size // 2:                 # girando: a estrela
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = size * (0.5 if i % 2 == 0 else 0.22)
            pts.append((cx + math.cos(a) * rr * k, cy + math.sin(a) * rr))
        pygame.draw.polygon(s, ink, pts)
    return s


_GLOWS = {}


def glow(color, size):
    """Brilho redondo para somar (BLEND_RGB_ADD) na cor pedida."""
    key = (tuple(color), size)
    img = _GLOWS.get(key)
    if img is None:
        img = pygame.Surface((size, size))
        r = size / 2
        for k in range(16, 0, -1):
            f = k / 16
            c = tuple(round(v * (1 - f) ** 1.6) for v in color)
            pygame.draw.circle(img, c, (round(r), round(r)), max(1, round(r * f)))
        if len(_GLOWS) > 40:
            _GLOWS.clear()
        _GLOWS[key] = img
    return img


# ═══════════════════════════════════════════════════════════════════════
#  a entrada
# ═══════════════════════════════════════════════════════════════════════
class Entrada:
    """Os planos da entrada, um atrás do outro. A partida (tenis.TennisMatch) chama update() a cada
    quadro e draw() no lugar do jogo; no fim ela chama match.end_intro()."""

    def __init__(self, match, short=False, server=None, rng=None, rematch=False):
        import random
        self.m = match
        self.short = short
        self.rematch = rematch          # a mesma dupla de novo: a IARA diz "Revanche!"
        voz = getattr(match, "voz", None)
        self.voz = voz if voz is not None and voz.on else None
        self.speed = dict(VOICE_SPEED) if self.voz else {}
        self.held = 0                   # quadros parados no fim do plano esperando a IARA
        self.shots = list(SHOTS_SHORT if short else SHOTS_FULL)
        court = match.court.key
        self.plates = {name: Plate(plate_dir(name, court)) for name in needed(short)}
        self.rng = rng or random.Random()
        self.server = self.rng.randrange(2) if server is None else server      # a moeda: quem saca primeiro
        self.i = 0                      # plano atual
        self.t = 0                      # quadros do jogo no plano atual
        self.total = 0
        self.last_next = -NEXT_GAP
        self.started = False
        self.buzzed = set()
        self._labels = {}
        players = sorted(match.fighters, key=lambda f: f.side)
        self.names = [f.stats.name.upper() for f in players]
        self.lockers = self._locker_names()

    # ── estado ───────────────────────────────
    @property
    def shot(self):
        return self.shots[self.i] if self.i < len(self.shots) else None

    @property
    def pf(self):
        """O quadro do vídeo agora (com fração)."""
        return FIRST.get(self.shot, 0) + self.t / STEP * self.speed.get(self.shot, 1)

    def length(self, shot):
        if shot == "posicoes":
            return POSITIONS_MAX
        plate = self.plates[PLATE_OF[shot]]
        end = LAST.get(shot, plate.n)
        return math.ceil((end - FIRST.get(shot, 0)) * STEP / self.speed.get(shot, 1))

    def shows_world(self):
        """O jogo de verdade aparece (o fim da subida e as posições)."""
        return self.shot == "posicoes" or (self.shot == "subida" and self.pf >= FADE0)

    def world_alpha(self):
        if self.shot != "subida":
            return 1.0
        return smooth((self.pf - FADE0) / (DRONE_END - 1 - FADE0))

    def humans(self):
        return [f for f in self.m.fighters if not f.is_cpu and f.slot]

    # ── controle ─────────────────────────────
    def next_shot(self):
        if self.total - self.last_next < NEXT_GAP:
            return
        self.last_next = self.total
        if self.voz:                    # corta a fala do plano que ficou para trás
            self.voz.stop()
        if self.shot == "posicoes":
            self.finish(skipped=False)
            return
        if self.shot == "moeda" and self.pf < RESULT:     # a moeda: pula o giro, mostra o resultado
            self.t = RESULT * STEP
            self._result()
            return
        self._go(self.i + 1)

    def skip(self):
        """START: pula tudo (a moeda já foi jogada: a IARA só avisa quem saca)."""
        self.finish(skipped=True)

    def _go(self, i):
        self.i, self.t, self.held = i, 0, 0
        self._enter()

    def finish(self, skipped):
        if self.i < len(self.shots):
            self.i = len(self.shots)
            if skipped and self.voz:    # START: a IARA para de falar na hora
                self.voz.stop()
            self.m.end_intro(skipped)

    # ── a cada quadro ────────────────────────
    def update(self):
        m = self.m
        if not self.started:
            self.started = True
            self._phone()
            self._enter()
        self.total += 1
        self.t += 1
        shot = self.shot
        if shot is None:
            self.finish(skipped=False)
            return
        self._events(shot)
        if shot == "posicoes":
            if m.walk_to_serve() or self.t >= POSITIONS_MAX:
                self.finish(skipped=False)
            return
        if shot == "subida" and self.pf >= FADE0:            # o jogo aparecendo por baixo: a torcida já mexe
            m.hold_top_camera()
            m.intro_world_step()
        if self.t >= self.length(shot):
            if shot in HOLD_SHOTS and self.voz and self.voz.busy() and self.held < HOLD_MAX:
                self.held += 1          # a IARA ainda fala: o último quadro fica na tela
                self.t = self.length(shot)
                return
            self._go(self.i + 1)

    def _phone(self):
        """O celular de quem joga: ENTRANDO NA QUADRA, com AVANÇAR e PULAR (a tela de história)."""
        from .net.remote import hub
        hub.set_phase("story", active=[f.slot for f in self.humans()], banner="ENTRANDO NA QUADRA")

    def _enter(self):
        """Começo de um plano: som, música e o celular."""
        m = self.m
        shot = self.shot
        a = m.assets
        if shot == "vestiario":
            set_ambience(a, "ambiente_estadio_abafado")
            a.play("notificacao", 0.35)
        elif shot == "drone":
            set_ambience(a, "ambiente_estadio_abafado")
        elif shot in ("apres0", "apres1", "moeda"):
            set_ambience(a, "ambiente_estadio")
        elif shot == "subida":
            m.place_at_net()
            a.music("futebol")
            set_ambience(a, "ambiente_estadio")         # a música zera o som de fundo: a torcida segue
        elif shot == "posicoes":
            m.place_at_net()
            m.hold_top_camera()

    def _events(self, shot):
        m = self.m
        a = m.assets
        pf, prev = self.pf, (self.t - 1) / STEP * self.speed.get(shot, 1) + FIRST.get(shot, 0)

        def at(frame):
            return prev < frame <= pf
        voz = self.voz
        if shot == "vestiario":
            if voz and at(VOICE_AT["vestiario"]):
                voz.say(["vestiario"], narr.LINES["vestiario"][1], speaker="IARA (ALTO-FALANTE)")
        elif shot == "drone":
            if voz and at(VOICE_AT["drone"]):          # a torcida explode quando ela termina
                voz.say(["bemvindos"], narr.LINES["bemvindos"][1],
                        after=lambda: a.play("torcida", 0.7))
            if at(58):
                set_ambience(a, "ambiente_estadio")
            if not voz and at(72):
                a.play("torcida", 0.55)
            if not voz and at(104):
                a.play("torcida", 0.4)
        elif shot in ("apres0", "apres1"):
            side = int(shot[-1])
            f = m.side_player(side)
            bad = _corrupted(f)

            def cheer():
                a.play("vaia" if bad else "torcida", 0.5)
                a.play(f"comemora_{f.stats.key}", 0.6)
            if voz and at(VOICE_AT["apres"]):
                line = f"{narr.LINES['lado_azul' if side == 0 else 'lado_vermelho'][1]} {self.names[side]}!"
                voz.say(["lado_azul" if side == 0 else "lado_vermelho", narr.NAME_GAP, narr.name_id(f.stats.key)],
                        line + (" (a torcida vaia)" if bad else ""), after=cheer)
            if at(4):
                if not voz:
                    cheer()
                if not f.is_cpu and f.slot and side not in self.buzzed:
                    self.buzzed.add(side)
                    from .net.remote import hub
                    hub.buzz(f.slot, "call", force=True)
        elif shot == "moeda":
            if voz and self.rematch and at(VOICE_AT["revanche"]):
                voz.say(["revanche"], narr.LINES["revanche"][1])
            if at(TOSS[0]):
                a.play("click", 0.5)
                if voz:
                    voz.say(["cara_coroa"], narr.LINES["cara_coroa"][1])
            if at(TOSS[1]):
                a.play("quique", 0.45)
            if at(RESULT):
                self._result()
        elif shot == "subida":
            if voz and at(VOICE_AT["subida"]):
                voz.say(["bom_jogo"], narr.LINES["bom_jogo"][1])

    def _result(self):
        a = self.m.assets
        if not self.voz:
            a.play("torcida", 0.4)
            return
        face = "deu_cara" if self.server == 0 else "deu_coroa"
        f = self.m.side_player(self.server)
        line = f"{narr.LINES[face][1]} {narr.LINES['saque_de'][1]} {self.names[self.server]}!"
        self.voz.say([face, narr.SHORT_GAP, "saque_de", narr.NAME_GAP, narr.name_id(f.stats.key)], line,
                     after=lambda: a.play("torcida", 0.45))

    # ── posições na tela ─────────────────────
    def actors(self, shot, pf, cam):
        """[(lutador, (x, y) do pé, direção, pose, índice, extra)] do plano neste quadro do vídeo."""
        m = self.m
        out = []
        if shot == "vestiario":
            for side, (x, y) in VEST_SPOTS.items():
                f = m.side_player(side)
                if pf < 34 + side * 6:
                    out.append((f, (x, y), "frente", "parado", int(pf // 12 + side) % 2, None))
                else:
                    d = (pf - 34 - side * 6) * WALK
                    out.append((f, (min(VEST_DOOR[0], x + d), y), sprite_dir(cam, (1, 0)), "andar", int(d / 9), None))
        elif shot == "drone":
            for side in (0, 1):
                f = m.side_player(side)
                (x, y), move, dist = walker(side, pf)
                if dist is None:
                    out.append((f, (x, y), sprite_dir(cam, move), "parado", int(pf // 20) % 2, None))
                else:
                    out.append((f, (x, y), sprite_dir(cam, move), "andar", int(dist / 9), None))
        elif shot in ("apres0", "apres1"):
            side = int(shot[-1])
            f = m.side_player(side)
            out.append((f, PRESENT_SPOTS[side], "frente", "vibra", int(pf // 8) % 2, "aura"))
        elif shot in ("moeda", "subida"):
            for side in (0, 1):
                f = m.side_player(side)
                move = (1, 0) if side == 0 else (-1, 0)
                out.append((f, NET_SPOTS[side], sprite_dir(cam, move), "parado", int(pf // 20 + side) % 2, None))
        return out

    def _locker_names(self):
        from .data import CHARACTERS
        playing = {f.stats.key for f in self.m.fighters}
        others = [c.name.upper() for c in CHARACTERS if c.key not in playing and not c.key.endswith("corrompido")]
        names = []
        k = 0
        for i in range(LOCKERS):
            if i == LOCKER_OF[0]:
                names.append(self.names[0])
            elif i == LOCKER_OF[1]:
                names.append(self.names[1])
            else:
                names.append(others[k % len(others)] if others else "")
                k += 1
        return names

    # ── desenho ──────────────────────────────
    def draw(self, screen, ui):
        """O plano inteiro (vídeo, gente por cima e os letreiros), no lugar do jogo."""
        shot = self.shot
        if shot is None or shot == "posicoes":
            return
        self.draw_plate(screen, ui)
        self.draw_overlay(screen, ui)

    def draw_plate(self, screen, ui):
        shot = self.shot
        plate = self.plates[PLATE_OF[shot]]
        pf = self.pf
        i = int(pf)
        img = plate.frame(i)
        if img is None:
            screen.fill((0, 0, 0))
            return
        if img.get_size() == screen.get_size():
            screen.blit(img, (0, 0))
        else:
            pygame.transform.scale(img, screen.get_size(), screen)
        frac = pf - i
        if self.speed.get(shot, 1) < 1 and frac > 0.05 and i + 1 < plate.n:   # 20 quadros por segundo: mistura
            nxt = plate.frame(i + 1)
            if nxt is not None and nxt.get_size() == screen.get_size():
                nxt.set_alpha(round(frac * 255))
                screen.blit(nxt, (0, 0))
                nxt.set_alpha(None)
        cam = plate.cam(i)
        k = screen.get_width() / cam.w
        if shot == "vestiario":
            self._draw_lockers(screen, ui, cam, k)
        actors = self.actors(shot, pf, cam)
        actors.sort(key=lambda a: -(cam.depth((a[1][0], a[1][1], 0))))
        for f, foot, direction, kind, index, extra in actors:
            draw_actor(screen, cam, k, f, foot, direction, kind, index, self.total, extra=extra,
                       tunnel=shot == "drone")
        if shot == "moeda":
            self._draw_coin(screen, cam, k, pf)

    def _draw_lockers(self, screen, ui, cam, k):
        """Os nomes nas plaquinhas dos armários, todos do mesmo tamanho (o dos dois tenistas na cor do
        time)."""
        from . import theme
        Wr, D, Hh = VEST_ROOM
        lw = Wr / LOCKERS
        z = Hh - (PLATE_ROW[0] + PLATE_ROW[1]) / 2
        spots = []
        for i, name in enumerate(self.lockers):
            if not name:
                continue
            p = cam.project((i * lw + lw / 2, 0.5, z))
            if p is None:
                continue
            color = theme.TEAM_COLORS[0] if i == LOCKER_OF[0] else theme.TEAM_COLORS[1] if i == LOCKER_OF[1] \
                else (30, 24, 40)
            spots.append((p, cam.scale_at(p[2]) * k, self._label(ui, name.split()[0], color)))
        if not spots:
            return
        # unidades do mundo por pixel do letreiro: o nome mais comprido cabe e a altura cabe na plaquinha
        u = min(min((lw - 14) / max(1, label.get_width()) for _, _, label in spots),
                (PLATE_ROW[1] - PLATE_ROW[0]) * 0.85 / max(1, spots[0][2].get_height()))
        for p, near, label in spots:
            s = u * near
            size = (max(1, round(label.get_width() * s)), max(1, round(label.get_height() * s)))
            img = pygame.transform.scale(label, size)
            screen.blit(img, img.get_rect(center=(round(p[0] * k), round(p[1] * k))))

    def _label(self, ui, text, color=(30, 24, 40)):
        key = (text, color)
        img = self._labels.get(key)
        if img is None:
            img = self.m.assets.text(text, 8, color)
            self._labels[key] = img
        return img

    def _coin_pos(self, pf):
        t0, t1 = TOSS
        if pf < t0:
            return (COIN[0] - 14, COIN[1] + 18, 70.0), 0.0
        if pf < t1:
            k = (pf - t0) / (t1 - t0)
            z = 70 + 240 * k - 310 * k * k          # sobe até ~150 e cai no chão
            return (COIN[0] - 14 - 8 * k, COIN[1] + 18 + 10 * k, max(1.5, z)), (pf - t0) * 0.55
        return (COIN[0] - 22, COIN[1] + 28, 1.5), 0.0

    def _draw_coin(self, screen, cam, k, pf):
        if pf >= RESULT:
            return
        pos, phase = self._coin_pos(pf)
        p = cam.project(pos)
        if p is None:
            return
        size = max(3, round(7 * cam.scale_at(p[2]) * k))
        x, y = round(p[0] * k), round(p[1] * k)
        g = glow((140, 100, 40), size * 6)
        screen.blit(g, g.get_rect(center=(x, y)), special_flags=pygame.BLEND_RGB_ADD)
        img = coin_image(phase, size) if pf < TOSS[1] else coin_image(0.0, size, face=self.server)
        if pf >= TOSS[1]:                           # no chão: deitada (achatada)
            img = pygame.transform.scale(img, (img.get_width(), max(2, img.get_height() // 3)))
        screen.blit(img, img.get_rect(center=(x, y)))

    def draw_overlay(self, screen, ui):
        """Faixas de cinema, legenda, plaquinha do lugar, faixa de TV e a dica de pular."""
        from . import tenis_super as supers
        from . import theme
        shot = self.shot
        pf = self.pf
        W, H = screen.get_size()
        bar = BAR
        if shot == "subida":
            bar = round(BAR * (1 - smooth((pf - SUBIDA_FROM - 18) / 18)))
        if shot == "moeda" and pf >= RESULT:
            self._draw_result(screen, ui, pf)
        if bar > 0:
            screen.fill((0, 0, 0), (0, 0, W, bar))
            screen.fill((0, 0, 0), (0, H - bar, W, bar))
        a, b = self.names
        corner, right, speaker, line = None, None, None, None
        if shot == "vestiario":
            corner, right = "VESTIÁRIO · SOUL STRIKE OPEN", "19:58"
            speaker, line = "IARA (ALTO-FALANTE)", "JOGADORES, À QUADRA."
        elif shot == "drone":
            corner = "TÚNEL · HALL DA FAMA" if pf < 70 else f"QUADRA CENTRAL · {self.m.court.name.upper()}"
            if pf < 58:
                line = "(a torcida abafada do outro lado do túnel)"
            else:
                speaker, line = "IARA", f"SENHORAS E SENHORES... {a} E {b}!"
        elif shot in ("apres0", "apres1"):
            side = int(shot[-1])
            f = self.m.side_player(side)
            name = self.names[side]
            speaker = "IARA"
            line = f"DO LADO {'AZUL' if side == 0 else 'VERMELHO'}... {name}!"
            if _corrupted(f):
                line += " (a torcida vaia)"
            self._draw_live_bug(screen, ui)
            p = supers.of(f.stats.key)
            slot = "CPU" if f.is_cpu else f"P{f.slot}"
            self._draw_lower_third(screen, ui, side, slot, name, p.name, p.counter.upper().rstrip("."), p.color,
                                   smooth(pf / 12))
        elif shot == "moeda":
            corner = "REDE · CADEIRA DA IARA"
            speaker = "IARA"
            if pf < RESULT:
                line = f"CARA, {a} SACA. COROA, {b}."
            else:
                line = f"{self.names[self.server]} COMEÇA SACANDO."
        elif shot == "subida" and pf < SUBIDA_FROM + 18:
            speaker, line = "IARA", "BOM JOGO!"
        if self.voz:                    # a voz ligada: a legenda é a da fala que está tocando
            said = self.voz.current_caption()
            if said:
                speaker, line = said
            elif speaker and speaker.startswith("IARA"):
                speaker, line = None, None
        if bar >= BAR - 4:
            if corner:
                ui.text(screen, corner, theme.XS, theme.MUTED, (16, bar // 2), anchor="midleft", shadow=False)
            if right:
                ui.text(screen, right, theme.XS, theme.MUTED, (W - 16, bar // 2), anchor="midright", shadow=False)
            if line:
                self._subtitle(screen, ui, speaker, line, H - bar // 2)
            if self.humans() and (self.total // 30) % 4 != 3:
                ui.text(screen, "OK: AVANÇAR  START: PULAR", theme.XS, theme.FAINT, (W - 16, H - 9),
                        anchor="midright", shadow=False)

    @staticmethod
    def _subtitle(screen, ui, speaker, line, y):
        from . import theme
        W = screen.get_width()
        if speaker:
            wa = ui.assets.text_width(speaker + ": ", theme.XS) if hasattr(ui, "assets") else len(speaker + ": ") * 8
            wb = len(line) * 8
            x = W // 2 - (wa + wb) // 2
            ui.text(screen, speaker + ":", theme.XS, theme.BRASS, (x, y), anchor="midleft", shadow=False)
            ui.text(screen, line, theme.XS, theme.BONE, (x + wa, y), anchor="midleft", shadow=False)
        else:
            ui.text(screen, line, theme.XS, theme.BONE, (W // 2, y), shadow=False)

    def _draw_live_bug(self, screen, ui):
        from . import theme
        x, y = 16, BAR + 10
        screen.fill((16, 14, 24), (x, y, 176, 20))
        screen.fill((226, 80, 70), (x, y, 4, 20))
        if (self.total // 20) % 2 == 0:
            pygame.draw.circle(screen, (236, 70, 60), (x + 14, y + 10), 4)
        ui.text(screen, "AO VIVO", theme.XS, theme.BONE, (x + 24, y + 10), anchor="midleft", shadow=False)
        ui.text(screen, "SS OPEN", theme.XS, theme.BRASS, (x + 170, y + 10), anchor="midright", shadow=False)

    def _draw_lower_third(self, screen, ui, side, slot, name, power, counter, color, slide):
        """A faixa de TV da apresentação: nome grande, o SUPER e o contra (entra pelo lado do time)."""
        from . import theme
        W, H = screen.get_size()
        team = theme.TEAM_COLORS[side]
        bw = 470
        x = round(-bw + (40 + bw) * slide) if side == 0 else round(W - (40 + bw) * slide)
        y = H - BAR - 108
        band = pygame.Surface((bw, 86), pygame.SRCALPHA)
        band.fill((14, 12, 22, 236))
        band.fill(team, (0, 0, bw, 3))
        band.fill(team, (0, 0, 8, 86) if side == 0 else (bw - 8, 0, 8, 86))
        band.fill((40, 36, 54), (8, 83, bw - 16, 3))
        screen.blit(band, (x, y))
        tag = pygame.Rect(x + 22, y + 12, 40, 18)
        screen.fill(team, tag)
        ui.text(screen, slot, theme.XS, theme.BONE, tag.center, shadow=False)
        ui.text(screen, name, theme.M, theme.BONE, (x + 74, y + 22), anchor="midleft")
        ui.text(screen, "SUPER: " + power, theme.XS, color, (x + 22, y + 50), anchor="midleft")
        ui.text(screen, "CONTRA: " + counter[:48], theme.XS, theme.MUTED, (x + 22, y + 68), anchor="midleft")

    def _draw_result(self, screen, ui, pf):
        """O resultado da moeda: a tela escurece e a moeda aparece grande, parada."""
        from . import theme
        W, H = screen.get_size()
        k = smooth((pf - RESULT) / 6)
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((0, 0, 0, round(150 * k)))
        screen.blit(veil, (0, 0))
        size = round(30 + 40 * k)
        img = coin_image(0.0, size, face=self.server)
        cx, cy = W // 2, H // 2 - 20
        g = glow((150, 110, 40), size * 5)
        screen.blit(g, g.get_rect(center=(cx, cy)), special_flags=pygame.BLEND_RGB_ADD)
        screen.blit(img, img.get_rect(center=(cx, cy)))
        if k > 0.6:
            word = "CARA!" if self.server == 0 else "COROA!"
            ui.text(screen, word, theme.L, (250, 206, 84), (cx, cy + size + 30))
            f = self.m.side_player(self.server)
            ui.text(screen, f"{'CPU' if f.is_cpu else 'P' + str(f.slot)} {self.names[self.server]} SACA", theme.S,
                    theme.TEAM_COLORS[self.server], (cx, cy + size + 66))

    def draw_over_world(self, screen, ui):
        """No fim da subida o vídeo some devagar por cima do jogo de verdade; nas posições, as faixas
        de cinema terminam de sair."""
        if self.shot == "subida":
            alpha = 1.0 - self.world_alpha()
            if alpha > 0.01:
                top = pygame.Surface(screen.get_size())
                self.draw_plate(top, ui)
                top.set_alpha(round(255 * alpha))
                screen.blit(top, (0, 0))
            self.draw_overlay(screen, ui)


def set_ambience(assets, name):
    """O som de fundo da torcida (None = silêncio); sem mixer (testes), nada."""
    mixer = getattr(assets, "mixer", None)
    if mixer is not None and hasattr(mixer, "ambience"):
        mixer.ambience(name)


def _corrupted(f):
    return f.aura is not None or f.stats.key.endswith("corrompido")


# ── os tenistas por cima do vídeo ─────────────────────────────────────
def actor_image(f, direction, kind, index, tick, racket=True):
    """O tenista desenhado do jeito do jogo (aura, roupa da loja, raquete), em pé, no tamanho do mundo:
    (imagem, ponto do pé dentro dela). Sem `racket`, de mãos livres (a taça da cerimônia)."""
    from . import skins, tenis_arte as arte
    from .fighter import draw_uniform
    img = f.sprites.pose(direction, kind, index)
    s = f.draw_scale
    if s != 1.0:
        img = pygame.transform.scale(img, (round(img.get_width() * s), round(img.get_height() * s)))
    pad = 34
    canvas = pygame.Surface((img.get_width() + pad * 2, img.get_height() + pad * 2), pygame.SRCALPHA)
    base = (canvas.get_width() // 2, canvas.get_height() - pad)
    rect = img.get_rect(midbottom=base)
    if f.aura is not None:
        f._draw_aura(canvas, img, rect, tick)
    dressed = getattr(f, "skin", None) is not None
    if dressed:
        skins.draw_back(canvas, f.skin, rect, tick)
    canvas.blit(img, rect)
    if dressed:
        skins.draw_front(canvas, f.skin, rect, tick)
    if getattr(f, "uniform", False):
        draw_uniform(canvas, rect, direction)
    if not racket:
        return canvas, base
    spot = f.sprites.hand(direction, kind, index) if hasattr(f.sprites, "hand") else None
    if spot is None:
        side = {"direita": 1, "esquerda": -1}.get(direction, 1)
        hand = (base[0] + 10 * side * s / 1.4, base[1] - 24 * s / 1.4)
    else:
        hand = (base[0] + spot[0] * s, base[1] + spot[1] * s)
    facing = -1 if direction == "esquerda" else 1
    angles = arte.RACKET_ANGLES.get(kind)
    ang = (angles[min(index, len(angles) - 1)] if angles else (arte.IDLE_ANGLE if direction in ("direita", "esquerda")
                                                                  else 40)) * facing
    arte.draw_racket(canvas, f.ring_color, hand, ang, s / 1.4)
    return canvas, base


def draw_actor(screen, cam, k, f, foot, direction, kind, index, tick, extra=None, tunnel=False, racket=True):
    """Um tenista no vídeo: projeta o pé, escala pela distância e desenha com sombra (no túnel, escuro
    e com a luz de lá de fora no contorno; atrás da rede, a rede passa na frente)."""
    x, y = foot
    p = cam.project((x, y, 0.0))
    if p is None:
        return
    px = cam.scale_at(p[2]) * k                     # pixels da tela por unidade do mundo
    if px * BODY > screen.get_height() * 3:
        return
    sx, sy = p[0] * k, p[1] * k
    # sombra: um círculo no chão, projetado
    pts = []
    for i in range(12):
        a = i * math.pi / 6
        q = cam.project((x + math.cos(a) * 22, y + math.sin(a) * 12, 0.0))
        if q is None:
            pts = []
            break
        pts.append((q[0] * k, q[1] * k))
    if len(pts) >= 3:
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        box = pygame.Rect(int(min(xs)) - 1, int(min(ys)) - 1, int(max(xs) - min(xs)) + 3, int(max(ys) - min(ys)) + 3)
        if 0 < box.w < 2000 and 0 < box.h < 2000:
            sh = pygame.Surface(box.size, pygame.SRCALPHA)
            pygame.draw.polygon(sh, (8, 6, 12, 96), [(q[0] - box.x, q[1] - box.y) for q in pts])
            screen.blit(sh, box)
    if extra == "aura":
        from . import tenis_super as supers
        color = tuple(round(c * 0.5) for c in supers.of(f.stats.key).color)
        size = max(8, round(BODY * 2.4 * px))
        g = glow(color, min(size, 900))
        screen.blit(g, g.get_rect(center=(round(sx), round(sy - BODY * 0.55 * px))),
                    special_flags=pygame.BLEND_RGB_ADD)
    img, base = actor_image(f, direction, kind, index, tick, racket)
    w, h = max(1, round(img.get_width() * px)), max(1, round(img.get_height() * px))
    img = pygame.transform.scale(img, (w, h))
    bx, by = base[0] * px, base[1] * px
    rect = img.get_rect(topleft=(round(sx - bx), round(sy - by)))
    if tunnel:
        dark = min(1.0, max(0.0, (y - 880) / 26))
        if dark > 0:
            c = tuple(round(255 * (1 - (1 - t) * dark)) for t in (0.4, 0.4, 0.48))
            rim = pygame.mask.from_surface(img).to_surface(setcolor=(255, 236, 190, round(200 * dark)),
                                                           unsetcolor=(0, 0, 0, 0))
            img = img.copy()
            img.fill(c + (255,), special_flags=pygame.BLEND_RGBA_MULT)
            for dx, dy in ((-2, 0), (2, 0), (0, -2)):
                screen.blit(rim, rect.move(dx, dy))
    clip = None
    if tunnel and cam.inside_tunnel() and y < 898:       # lá fora, visto de dentro: só pela boca do túnel
        corners = [cam.project((TUNNEL_X + dx * TUNNEL_W / 2, 900, z)) for dx in (-1, 1) for z in (0, TUNNEL_H)]
        if all(c is not None for c in corners):
            xs = [c[0] * k for c in corners]
            ys = [c[1] * k for c in corners]
            clip = pygame.Rect(int(min(xs)), int(min(ys)), int(max(xs) - min(xs)) + 1, int(max(ys) - min(ys)) + 1)
    old = screen.get_clip()
    if clip is not None:
        screen.set_clip(clip.clip(old))
    screen.blit(img, rect)
    if extra == "aura":
        _sparkles(screen, cam, k, f, foot, tick)
    if (x - NET_X) * (cam.pos[0] - NET_X) < 0:      # do outro lado da rede: a rede passa na frente
        _net_over(screen, cam, k, img, rect)
    screen.set_clip(old)


def _sparkles(screen, cam, k, f, foot, tick):
    from . import tenis_super as supers
    import random
    color = supers.of(f.stats.key).color
    rng = random.Random(f.stats.key)
    x, y = foot
    for i in range(18):
        speed = rng.uniform(0.6, 1.4)
        z = (rng.uniform(0, 130) + tick * speed) % 140
        p = cam.project((x + rng.uniform(-46, 46), y + rng.uniform(-16, 16), z))
        if p is None:
            continue
        r = max(2, round(rng.uniform(2, 4) * cam.scale_at(p[2]) * k))
        g = glow(tuple(round(c * 0.8) for c in color), r * 6)
        screen.blit(g, g.get_rect(center=(round(p[0] * k), round(p[1] * k))), special_flags=pygame.BLEND_RGB_ADD)


def _net_over(screen, cam, k, img, rect):
    """A rede na frente de quem está do outro lado: escurece a parte do corpo atrás dela e passa a fita."""
    corners = [(NET_X, NET_Y0, 0.0), (NET_X, NET_Y1, 0.0), (NET_X, NET_Y1, NET_TOP), (NET_X, NET_Y0, NET_TOP)]
    pts = [cam.project(c) for c in corners]
    if any(p is None for p in pts):
        return
    poly = [(p[0] * k - rect.x, p[1] * k - rect.y) for p in pts]
    over = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.polygon(over, (10, 10, 14, 90), poly)
    a, b = cam.project((NET_X, NET_Y0, NET_TOP - 2)), cam.project((NET_X, NET_Y1, NET_TOP - 2))
    width = max(1, round(4 * cam.scale_at(a[2]) * k))
    pygame.draw.line(over, (246, 246, 246, 255), (a[0] * k - rect.x, a[1] * k - rect.y),
                     (b[0] * k - rect.x, b[1] * k - rect.y), width)
    mask = img.copy()
    mask.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    over.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    screen.blit(over, rect)


# ── a TV do plantão de Novidades ──────────────────────────────────────
_TV = {}


def _tv_fighter(assets, key, side):
    """Um tenista só para desenhar (sem partida): os sprites do uniforme do time e a raquete."""
    from types import SimpleNamespace
    from . import theme
    from .data import CHARACTERS
    stats = next((c for c in CHARACTERS if c.key == key), None)
    return SimpleNamespace(sprites=assets.kit_sprites(key, side), draw_scale=1.4, aura=None, skin=None,
                           uniform=False, ring_color=theme.TEAM_COLORS[side], stats=stats, side=side)


def draw_tv(screen, assets, rect, t, court_key="quadra_saibro", players=("velocista", "geada")):
    """O túnel e a saída no estádio (o vídeo da entrada, com dois tenistas) numa TV pequena, como no
    plantão de Novidades. False se os vídeos não estão no jogo."""
    plate = _TV.get(court_key)
    if plate is None:
        plate = _TV[court_key] = Plate(plate_dir("drone", court_key))
    if not plate.ok:
        return False
    pf = (t / STEP) % DRONE_SPLIT
    canvas = _TV.get("canvas")
    if canvas is None:
        canvas = _TV["canvas"] = pygame.Surface(SIZE)
    img = plate.frame(int(pf))
    if img is None:
        return False
    canvas.blit(img, (0, 0))
    cam = plate.cam(int(pf))
    walkers = []
    for side, key in enumerate(players):
        f = _TV.get((key, side))
        if f is None:
            f = _TV[(key, side)] = _tv_fighter(assets, key, side)
        (x, y), move, dist = walker(side, pf)
        walkers.append((cam.depth((x, y, 0.0)), f, (x, y), move, dist))
    for _, f, foot, move, dist in sorted(walkers, key=lambda w: -w[0]):
        kind, index = ("parado", int(pf // 20) % 2) if dist is None else ("andar", int(dist / 9))
        draw_actor(canvas, cam, 1.0, f, foot, sprite_dir(cam, move), kind, index, t, tunnel=True)
    pygame.transform.smoothscale(canvas, rect.size, screen.subsurface(rect))
    return True
