"""A cerimônia do campeão no fim da partida de tênis: a câmera desce até quem ganhou (de joelhos na
quadra), o aperto de mão na rede, a IARA desce da cadeira com a Taça do Soul Strike Open, a foto com a
imprensa e a capa do JORNAL SOUL STRIKE. Depois vem a tela de resultado.

Como a entrada em quadra (tenis_entrada), o estádio vem pronto em vídeos (assets/cerimonia/, feitos
por tools/gerar_entrada.py), um por quadra, sem ninguém em quadra; o jogo desenha por cima, na hora,
os dois tenistas, a IARA, a taça, o prato do vice, o tapete, o papel picado e a fila de fotógrafos.
A descida tem dois vídeos (o campeão do lado esquerdo ou do direito); os outros planos são parados,
num laço curto da torcida de pé, com um zoom lento de TV.

Regra CERIMÔNIA (opções do tênis): COMPLETA na primeira vitória da dupla e CURTA (só a taça e a capa)
no JOGAR DE NOVO; CURTA sempre; ou DESLIGADA (o fim de antes: a IARA anuncia e vem o resultado).
OK avança um plano e START pula tudo. Sem os vídeos no jogo, a cerimônia não acontece.

Com a NARRAÇÃO ligada a IARA fala ("Fim de partida! Vitória de...", "Uma salva de palmas para...",
"Campeão do Soul Strike Open...", "Sorriam para a foto!") e cada plano espera a fala; a taça sobe
quando ela termina o nome. Campeão corrompido: a torcida vaia, sai fumaça roxa no lugar do papel
picado e a capa do jornal sai com chiado."""
import datetime
import math
import random

import pygame

from . import config
from . import tenis_entrada as TE
from . import tenis_narracao as narr

DIR = config.ASSETS_DIR / "cerimonia"
STEP = TE.STEP                      # quadros do jogo por quadro do vídeo
LOOP = 24                           # os planos parados: um laço de 24 quadros da torcida (sem emenda)
DESCIDA_N = 135
PLATES = {"descida0": DESCIDA_N, "descida1": DESCIDA_N, "rede": LOOP, "taca": LOOP, "imprensa": LOOP}

SHOTS_FULL = ("descida", "rede", "taca", "imprensa", "capa")
SHOTS_SHORT = ("taca", "capa")

# a regra CERIMÔNIA (settings "tenis_cerimonia")
MODES = ("completa", "curta", "desligada")
LABELS = {"completa": "COMPLETA", "curta": "CURTA", "desligada": "DESLIGADA"}

# ── onde fica cada um (x, y do pé no chão do mundo; o gerador mira a câmera nestes pontos) ──
NET_X, MID_Y = TE.NET_X, 500
CHAMP_SPOTS = {0: (420, 560), 1: (1380, 560)}      # de joelhos, onde ganhou o último ponto (lado do campeão)
LOSER_SPOTS = {0: (1360, 470), 1: (440, 470)}      # o vice, do outro lado (pelo lado do campeão)
REDE = {0: (868, 478), 1: (932, 478)}              # o aperto de mão (pelo lado de cada um)
TACA_SPOT, VICE_SPOT = (872, 522), (1000, 508)     # no tapete, na frente da cadeira da IARA
FOTO_SPOT = (862, 530)
CHAIR = (NET_X + 56, MID_Y - 300 - 34)             # a cadeira da IARA (de onde ela desce com a taça)
CARPET = (760, 1060, 488, 556)                     # x0, x1, y0, y1 do tapete roxo
KNEEL_UNTIL, CHEER_UNTIL = 70, 110                 # descida: de joelhos, braços para cima, depois vibra


def plate_dir(name, court_key=None):
    """A pasta de um vídeo da cerimônia (um por quadra)."""
    return DIR / TE.COURTS.get(court_key, "saibro") / name


def plate_of(shot, side):
    """O vídeo de um plano (a descida tem um para cada lado do campeão; a capa não tem vídeo)."""
    if shot == "descida":
        return f"descida{side}"
    return shot if shot in PLATES else None


def needed(short, side):
    return {plate_of(s, side) for s in (SHOTS_SHORT if short else SHOTS_FULL)} - {None}


_DECODES = {}


def available(court_key, side=0, short=False):
    """Os vídeos desta cerimônia estão no jogo (e este computador abre WebP)?"""
    plates = [TE.Plate(plate_dir(name, court_key)) for name in sorted(needed(short, side))]
    if not plates or not all(p.ok for p in plates):
        return False
    first = TE.frame_path(plates[0].folder, 0)
    if first not in _DECODES:
        _DECODES[first] = TE.load_frame(first) is not None
    return _DECODES[first]


smooth = TE.smooth

# ── o tempo de cada plano (quadros do jogo, 60 por segundo) ──
FADE_IN = 24                        # descida: o jogo vira o vídeo (a câmera do jogo é o 1º quadro da descida)
TAIL = 30                           # depois da última fala, quanto o plano ainda fica
HOLD_MAX = 360                      # no máximo, quanto um plano espera a IARA terminar
NEXT_GAP = TE.NEXT_GAP
CAPA_LEN = 204                      # a capa do jornal
ZOOM = 0.05                         # o zoom lento de TV nos planos parados
NO_VOICE = {"descida": 150, "rede": 120, "taca": 156, "imprensa": 39}   # sem a voz: quando a "fala" termina


def speech(parts):
    """Quantos quadros a fala leva (as durações do narracao.json, sem o eco)."""
    lib = narr.clips()
    sec = 0.0
    for part in parts:
        if isinstance(part, (int, float)):
            sec += part
        elif part in lib:
            sec += lib[part]["dur"]
    return round(sec * config.FPS)


_WEEKDAYS = ("SEGUNDA", "TERÇA", "QUARTA", "QUINTA", "SEXTA", "SÁBADO", "DOMINGO")
_MONTHS = ("JANEIRO", "FEVEREIRO", "MARÇO", "ABRIL", "MAIO", "JUNHO", "JULHO", "AGOSTO", "SETEMBRO",
           "OUTUBRO", "NOVEMBRO", "DEZEMBRO")


def dateline(day=None):
    """A data do jornal: TERÇA, 15 DE DEZEMBRO."""
    day = day or datetime.date.today()
    return f"{_WEEKDAYS[day.weekday()]}, {day.day} DE {_MONTHS[day.month - 1]}"


# ═══════════════════════════════════════════════════════════════════════
#  a cerimônia
# ═══════════════════════════════════════════════════════════════════════
class Cerimonia:
    """Os planos da cerimônia, um atrás do outro. A partida (tenis.TennisMatch) chama update() a cada
    quadro e draw() no lugar do jogo; no fim ela chama match.end_ceremony(), que mostra o resultado."""

    def __init__(self, match, side, short=False, rng=None):
        self.m = match
        self.side = side                            # o lado de quem ganhou
        self.champ, self.vice = match.side_player(side), match.side_player(1 - side)
        self.short = short
        voz = getattr(match, "voz", None)
        self.voz = voz if voz is not None and voz.on else None
        self.shots = list(SHOTS_SHORT if short else SHOTS_FULL)
        court = match.court.key
        self.plates = {name: TE.Plate(plate_dir(name, court)) for name in needed(short, side)}
        self.rng = rng or random.Random()
        self.i = 0                      # plano atual
        self.t = 0                      # quadros do jogo no plano atual
        self.total = 0
        self.held = 0
        self.last_next = -NEXT_GAP
        self.started = False
        self.names = (self.champ.stats.name.upper(), self.vice.stats.name.upper())
        self.bad = TE._corrupted(self.champ)        # campeão corrompido: vaia, fumaça e chiado
        self.score = self._score()
        self.tl = {shot: self._timeline(shot) for shot in self.shots}
        self.parts = Particles()
        self.photo = None               # a foto da capa (o último quadro do plano de antes)
        self.trophy = trophy_img()
        self.silver = plate_img()

    # ── estado ───────────────────────────────
    @property
    def shot(self):
        return self.shots[self.i] if self.i < len(self.shots) else None

    def length(self, shot):
        return self.tl[shot]["length"]

    def humans(self):
        return [f for f in self.m.fighters if not f.is_cpu and f.slot]

    def _score(self):
        p = self.m.placar
        pts = p.games if p.length == "normal" else p.points
        return pts[self.side], pts[1 - self.side]

    def _timeline(self, shot):
        """O tempo do plano: quando a IARA fala, quando a fala termina e quanto o plano dura."""
        c, v = self.champ.stats.key, self.vice.stats.key
        C, V = self.names
        voice = self.voz is not None
        tl = {"parts": [], "caption": None, "at": 0}

        def talk(at, parts, caption):
            tl.update(at=at, parts=parts, caption=caption)
            tl["end"] = at + speech(parts) if voice else NO_VOICE[shot]
        if shot == "descida":
            talk(33, ["fim_partida", narr.SHORT_GAP, "vitoria_de", narr.NAME_GAP, narr.name_id(c)],
                 f"FIM DE PARTIDA! VITÓRIA DE... {C}!")
            tl["length"] = max(DESCIDA_N * STEP, tl["end"] + TAIL)
        elif shot == "rede":
            talk(30, ["palmas", narr.NAME_GAP, narr.name_id(v)], f"UMA SALVA DE PALMAS PARA... {V}!")
            tl["shake_until"] = tl["end"] - 36
            tl["length"] = max(180, tl["end"] + 42)
        elif shot == "taca":
            at = 40 if self.short else 60
            talk(at, ["campeao", 0.45, narr.name_id(c)],
                 f"CAMPEÃO DO SOUL STRIKE OPEN... {C}!" + (" (a torcida vaia)" if self.bad else ""))
            tl["arrive"] = 72                       # a IARA chega da cadeira com a taça
            tl["lift"] = max(tl["arrive"] + 24, tl["end"] + 3)      # levanta quando ela termina o nome
            tl["hand"] = tl["lift"] - 15            # a taça passa da IARA para as mãos
            tl["length"] = max(270, tl["lift"] + 108)
        elif shot == "imprensa":
            talk(21, ["sorriam"], "SORRIAM PARA A FOTO!")
            tl["flash"] = tl["end"] + 9
            tl["kiss"] = tl["flash"] + 54
            tl["length"] = max(192, tl["flash"] + 108)
        else:
            tl["length"] = CAPA_LEN
        return tl

    # ── controle ─────────────────────────────
    def next_shot(self):
        """OK: o próximo plano (na capa, o resultado)."""
        if self.total - self.last_next < NEXT_GAP:
            return
        self.last_next = self.total
        if self.voz:
            self.voz.stop()
        if self.i + 1 >= len(self.shots):
            self.finish(skipped=False)
            return
        self._go(self.i + 1)

    def skip(self):
        """START: direto para o resultado."""
        self.finish(skipped=True)

    def _go(self, i):
        prev = self.shot
        if i < len(self.shots) and self.shots[i] == "capa" and prev is not None:
            self.photo = self._snapshot(prev)
        self.i, self.t, self.held = i, 0, 0
        self._enter()

    def finish(self, skipped):
        if self.i < len(self.shots):
            self.i = len(self.shots)
            if self.voz:
                self.voz.stop()
            self.m.end_ceremony(skipped)

    # ── a cada quadro ────────────────────────
    def update(self):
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
        if self.t % STEP == 0:
            self.parts.step()
        if self.t >= self.length(shot):
            if self.voz and self.voz.busy() and self.held < HOLD_MAX:
                self.held += 1          # a IARA ainda fala: o plano espera
                return
            if self.i + 1 >= len(self.shots):
                self.finish(skipped=False)
            else:
                self._go(self.i + 1)

    def _phone(self):
        """O celular de quem joga: a tela de história, com AVANÇAR e PULAR."""
        from .net.remote import hub
        hub.set_phase("story", active=[f.slot for f in self.humans()], banner="CERIMÔNIA DO CAMPEÃO")

    def _enter(self):
        shot = self.shot
        a = self.m.assets
        if self.i == 0:                 # o primeiro plano: a vinheta de vitória e a torcida de pé
            a.stop_music(600)
            TE.set_ambience(a, "ambiente_estadio")
            a.play("victory", 0.55)
            if shot == "taca":          # a curta: o vencedor ainda não foi anunciado
                self._cheer(0.6)
        if shot == "capa":
            a.play("obturador_capa", 0.8)
            TE.set_ambience(a, None)

    def _events(self, shot):
        t, tl = self.t, self.tl[shot]
        a = self.m.assets
        if t == tl["at"] and tl["parts"] and self.voz:
            after = {"descida": lambda: self._cheer(0.8, buzz=True), "rede": lambda: a.play("torcida", 0.55)}
            self.voz.say(tl["parts"], tl["caption"], after=after.get(shot))
        if not self.voz and t == tl.get("end"):
            if shot == "descida":
                self._cheer(0.8, buzz=True)
            elif shot == "rede":
                a.play("torcida", 0.55)
        if shot == "taca" and t == tl["lift"]:
            self._lift()
        elif shot == "imprensa" and t >= tl["flash"] and self._shutter(t - tl["flash"]):
            a.play("obturador", 0.35 + 0.15 * self.rng.random())
        elif shot == "capa" and t == 18:
            a.stinger("vinheta_derrota" if self.bad else "vinheta_vitoria", 0.6)

    def _cheer(self, volume, buzz=False):
        """A torcida explode (ou vaia o corrompido) e o celular do campeão vibra."""
        a = self.m.assets
        a.play("vaia" if self.bad else "torcida", volume)
        a.play(f"comemora_{self.champ.stats.key}", 0.5)
        if buzz and not self.champ.is_cpu and self.champ.slot:
            from .net.remote import hub
            hub.buzz(self.champ.slot, "score", force=True)

    def _lift(self):
        """A taça sobe: canhões de papel picado nas pontas do tapete (fumaça roxa no corrompido)."""
        a = self.m.assets
        a.play("canhao_confete", 0.6)
        self._cheer(0.9, buzz=True)
        x0, x1 = CARPET[0], CARPET[1]
        rng = random.Random(7)
        colors = SMOKE if self.bad else CONFETTI
        n = 40 if self.bad else 160
        self.parts.burst((x0 + 10, 520, 8), n, rng, colors, smoke=self.bad)
        self.parts.burst((x1 - 10, 520, 8), n, rng, colors, smoke=self.bad)

    @staticmethod
    def _shutter(n):
        """Os cliques das câmeras da imprensa (uns 7 por segundo, sem ritmo de metrônomo)."""
        return n % 14 == 0 or n % 23 == 7

    # ── desenho ──────────────────────────────
    def draw(self, screen, ui):
        shot = self.shot
        if shot is None:
            return
        if shot == "capa":
            self._draw_capa(screen, ui)
            return
        if shot == "descida" and self.t < FADE_IN:          # a câmera do jogo vira o vídeo
            self.m._draw_match(screen, ui)
            top = pygame.Surface(screen.get_size())
            self._draw_scene(top, shot, self.t)
            top.set_alpha(round(255 * smooth(self.t / FADE_IN)))
            screen.blit(top, (0, 0))
        else:
            self._draw_scene(screen, shot, self.t)
        self._draw_overlay(screen, ui)

    def _plate_index(self, shot, t):
        plate = self.plates[plate_of(shot, self.side)]
        f = t // STEP
        return plate, (min(f, plate.n - 1) if shot == "descida" else f % max(1, plate.n))

    def _draw_scene(self, screen, shot, t):
        """O vídeo do plano com todo mundo por cima (sem as faixas de cinema nem letreiros)."""
        plate, i = self._plate_index(shot, t)
        img = plate.frame(i)
        if img is None:
            screen.fill((0, 0, 0))
            return
        if img.get_size() == screen.get_size():
            screen.blit(img, (0, 0))
        else:
            pygame.transform.scale(img, screen.get_size(), screen)
        cam = plate.cam(i)
        k = screen.get_width() / cam.w
        getattr(self, "_draw_" + shot)(screen, cam, k, t)
        if shot != "descida":                       # zoom lento de TV nos planos parados
            self._zoom_in(screen, 1.0 + ZOOM * smooth(t / self.length(shot)))

    def _zoom_in(self, screen, z):
        W, H = screen.get_size()
        w, h = round(W / z), round(H / z)
        if w >= W:
            return
        src = screen.subsurface(((W - w) // 2, (H - h) // 2, w, h)).copy()
        pygame.transform.smoothscale(src, (W, H), screen)

    def _actor(self, screen, cam, k, f, foot, direction, kind, index, racket=True):
        TE.draw_actor(screen, cam, k, f, foot, direction, kind, index, self.total, racket=racket)

    def _draw_descida(self, screen, cam, k, t):
        lf = t / STEP
        side = self.side
        champ_spot, vice_spot = CHAMP_SPOTS[side], LOSER_SPOTS[side]
        if lf < KNEEL_UNTIL:
            kind, idx = "joelhos", int(lf // 9) % 2
        elif lf < CHEER_UNTIL:
            kind, idx = "comemora", int(lf // 9) % 2
        else:
            kind, idx = "vibra", int(lf // 12) % 2
        people = [(self.champ, champ_spot, kind, idx), (self.vice, vice_spot, "lamenta", 0)]
        people.sort(key=lambda p: -cam.depth((p[1][0], p[1][1], 0.0)))
        for f, foot, kind, idx in people:
            self._actor(screen, cam, k, f, foot, "frente", kind, idx)
        if 2 < lf < 26 and self.m.court.key == "quadra_saibro":     # poeira do saibro nos joelhos
            for n in range(10):
                a = n * 0.63
                r = 10 + (lf - 2) * 1.2
                q = cam.project((champ_spot[0] + math.cos(a) * r, champ_spot[1] + math.sin(a) * r * 0.5,
                                 4 + (lf - 2) * 0.4))
                if q:
                    s = max(2, round(cam.scale_at(q[2]) * k * (7 - lf * 0.2)))
                    pygame.draw.circle(screen, (196, 120, 80), (round(q[0] * k), round(q[1] * k)), s)

    def _draw_rede(self, screen, cam, k, t):
        tl = self.tl["rede"]
        people = []
        for f in (self.champ, self.vice):
            foot = REDE[f.side]
            if t < tl["shake_until"]:               # o aperto de mão por cima da rede
                d = "direita" if foot[0] < NET_X else "esquerda"
                people.append((f, foot, d, "aperto", 0))
            elif f is self.champ:                   # o campeão aplaude o vice, que acena para a torcida
                people.append((f, foot, "frente", "aplaude", (t // 8) % 2))
            else:
                people.append((f, foot, "frente", "vibra", (t // 16) % 2))
        for f, foot, d, kind, idx in people:
            self._actor(screen, cam, k, f, foot, d, kind, idx, racket=False)

    def _iara_at(self, t, tl):
        """Onde a IARA está no plano da taça: desce da cadeira, entrega e sobe para o lado."""
        start = (CHAIR[0], CHAIR[1] + 20, 150)
        stop = (TACA_SPOT[0] + 34, TACA_SPOT[1] - 6, 86)
        u = smooth(t / tl["arrive"])
        bob = math.sin(t / 12) * 3
        pos = tuple(a + (b - a) * u for a, b in zip(start, stop))
        pos = (pos[0], pos[1], pos[2] + bob + 40 * math.sin(u * math.pi))
        if t > tl["lift"] + 18:
            v = smooth((t - tl["lift"] - 18) / 48)
            pos = (stop[0] + 70 * v, stop[1] - 10 * v, stop[2] + 46 * v + bob)
        return pos

    def _draw_taca(self, screen, cam, k, t):
        tl = self.tl["taca"]
        x0, x1, y0, y1 = CARPET
        pts = [cam.project((x, y, 0.3)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        if all(pts):
            poly = [(q[0] * k, q[1] * k) for q in pts]
            pygame.draw.polygon(screen, (92, 40, 120), poly)
            pygame.draw.polygon(screen, GOLD, poly, max(2, round(3 * cam.scale_at(pts[2][2]) * k)))
        lift, hand = tl["lift"], tl["hand"]
        lifted = t >= lift
        holding = hand <= t < lift
        champ_kind = "comemora" if lifted else "abraca" if holding else "parado"
        self._actor(screen, cam, k, self.champ, TACA_SPOT, "frente", champ_kind, (t // 20) % 2, racket=False)
        self._actor(screen, cam, k, self.vice, VICE_SPOT, "frente", "abraca", 0, racket=False)
        put(screen, cam, k, self.silver, (VICE_SPOT[0], VICE_SPOT[1] + 6, 46), anchor=(13, 13))   # o prato do vice
        iara_pos = self._iara_at(t, tl)
        carry = (iara_pos[0], iara_pos[1] + 2, iara_pos[2] - 46)
        chest = (TACA_SPOT[0], TACA_SPOT[1] + 6, 18)
        high = (TACA_SPOT[0], TACA_SPOT[1] + 2, TE.BODY * 0.86 + 2 * math.sin(t / 4))
        if t < hand:
            where = carry
        elif not lifted:
            where = lerp3(carry, chest, smooth((t - hand) / 15))
        else:
            where = lerp3(chest, high, smooth((t - lift) / 12))
        iara = self.m._iara_img(64, t // 10)
        if iara is not None:
            put(screen, cam, k, iara, iara_pos, glow_color=(40, 120, 150),
                anchor=(iara.get_width() / 2, iara.get_height() / 2))
        put(screen, cam, k, self.trophy, where, glow_color=(120, 90, 20) if lifted else None)
        self.parts.draw(screen, cam, k)

    def _draw_imprensa(self, screen, cam, k, t):
        tl = self.tl["imprensa"]
        kiss = t >= tl["kiss"]
        self._actor(screen, cam, k, self.champ, FOTO_SPOT, "frente", "abraca", 0, racket=False)
        z = 16 if not kiss else 16 + 16 * smooth((t - tl["kiss"]) / 18)
        put(screen, cam, k, self.trophy, (FOTO_SPOT[0] + (4 if kiss else 0), FOTO_SPOT[1] + 8, z),
            glow_color=(90, 70, 20))
        iara = self.m._iara_img(52, t // 10)
        if iara is not None:
            put(screen, cam, k, iara, (FOTO_SPOT[0] + 80, FOTO_SPOT[1] - 4, 104 + math.sin(t / 12) * 3),
                glow_color=(40, 120, 150), anchor=(iara.get_width() / 2, iara.get_height() / 2))
        fire = []
        if t >= tl["flash"]:
            n = (t - tl["flash"]) // STEP
            fire = [j for j in range(len(PRESS)) if (n + j * 5) % 11 < 2]
        draw_press(screen, cam, k, fire)
        if fire:
            veil = pygame.Surface(screen.get_size())
            veil.fill((26, 26, 26))
            screen.blit(veil, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    def _snapshot(self, shot):
        """A foto da capa: o fim do plano de antes (o beijo na taça; na curta, a taça lá no alto), sem
        letreiros."""
        surf = pygame.Surface(TE.SIZE)
        self._draw_scene(surf, shot, self.length(shot) - 1)
        return surf

    # ── letreiros ────────────────────────────
    def _draw_overlay(self, screen, ui):
        from . import theme
        shot, t = self.shot, self.t
        tl = self.tl[shot]
        W, H = screen.get_size()
        bar = TE.BAR
        if shot == "descida":
            bar = round(TE.BAR * smooth(t / 18))
        screen.fill((0, 0, 0), (0, 0, W, bar))
        screen.fill((0, 0, 0), (0, H - bar, W, bar))
        if shot in ("taca", "imprensa"):
            self._live_bug(screen, ui)
        if shot == "taca" and t > tl["lift"] + 24:
            self._lower_third(screen, ui, smooth((t - tl["lift"] - 24) / 24))
        if bar < TE.BAR - 4:
            return
        court = self.m.court.name.upper()
        corner = {"descida": f"QUADRA CENTRAL · {court}", "rede": "REDE · FIM DE PARTIDA",
                  "taca": "CERIMÔNIA · SOUL STRIKE OPEN", "imprensa": "IMPRENSA · FOTO OFICIAL"}[shot]
        ui.text(screen, corner, theme.XS, theme.MUTED, (16, bar // 2), anchor="midleft", shadow=False)
        speaker, line = None, None
        if self.voz:
            said = self.voz.current_caption()
            if said:
                speaker, line = said
        elif tl["caption"] and tl["at"] <= t < tl["end"] + 40:
            speaker, line = narr.SPEAKER, tl["caption"]
        if line:
            TE.Entrada._subtitle(screen, ui, speaker, line, H - bar // 2)
        if self.humans() and (self.total // 30) % 4 != 3:
            ui.text(screen, "OK: AVANÇAR  START: PULAR", theme.XS, theme.FAINT, (W - 16, H - 9), anchor="midright",
                    shadow=False)

    def _live_bug(self, screen, ui):
        from . import theme
        x, y = 16, TE.BAR + 10
        screen.fill((16, 14, 24), (x, y, 176, 20))
        screen.fill((226, 80, 70), (x, y, 4, 20))
        if (self.total // 20) % 2 == 0:
            pygame.draw.circle(screen, (236, 70, 60), (x + 14, y + 10), 4)
        ui.text(screen, "AO VIVO", theme.XS, theme.BONE, (x + 24, y + 10), anchor="midleft", shadow=False)
        ui.text(screen, "SS OPEN", theme.XS, theme.BRASS, (x + 170, y + 10), anchor="midright", shadow=False)

    def _lower_third(self, screen, ui, slide):
        """A faixa de TV do campeão: nome grande, o título e o placar."""
        from . import theme
        W, H = screen.get_size()
        team = theme.TEAM_COLORS[self.side]
        bw = 470
        x = round(-bw + (40 + bw) * slide)
        y = H - TE.BAR - 108
        band = pygame.Surface((bw, 86), pygame.SRCALPHA)
        band.fill((14, 12, 22, 236))
        band.fill(GOLD, (0, 0, bw, 3))
        band.fill(GOLD, (0, 0, 8, 86))
        screen.blit(band, (x, y))
        tag = pygame.Rect(x + 22, y + 12, 40, 18)
        screen.fill(team, tag)
        slot = "CPU" if self.champ.is_cpu else f"P{self.champ.slot}"
        ui.text(screen, slot, theme.XS, theme.BONE, tag.center, shadow=False)
        ui.text(screen, self.names[0], theme.M, theme.BONE, (x + 74, y + 22), anchor="midleft")
        ui.text(screen, "CAMPEÃO DO SOUL STRIKE OPEN", theme.XS, GOLD, (x + 22, y + 50), anchor="midleft")
        ui.text(screen, f"VENCEU {self.names[1]} · {self.score[0]} x {self.score[1]}", theme.XS, theme.MUTED,
                (x + 22, y + 68), anchor="midleft")

    # ── a capa do jornal ─────────────────────
    def _draw_capa(self, screen, ui):
        from . import theme
        t = self.t
        W, H = screen.get_size()
        flash = max(0.0, 1 - t / 21)
        slide = smooth((t - 27) / 36)
        if self.photo is not None:
            if self.photo.get_size() == (W, H):
                screen.blit(self.photo, (0, 0))
            else:
                pygame.transform.scale(self.photo, (W, H), screen)
        else:
            screen.fill((20, 16, 28))
        dim = pygame.Surface((W, H))
        dim.set_alpha(round(200 * slide))
        screen.blit(dim, (0, 0))
        if slide > 0:
            paper = self._paper(ui)
            rot = pygame.transform.rotozoom(paper, -3 + 2 * slide, 0.5 + 0.42 * slide)
            shadow = pygame.Surface(rot.get_size(), pygame.SRCALPHA)
            shadow.fill((0, 0, 0, 120))
            cx, cy = W // 2, H // 2 + 4 + round((1 - slide) * 300)
            screen.blit(shadow, shadow.get_rect(center=(cx + 10, cy + 12)))
            screen.blit(rot, rot.get_rect(center=(cx, cy)))
        if flash > 0:
            veil = pygame.Surface((W, H))
            veil.fill((255, 255, 255))
            veil.set_alpha(round(255 * flash))
            screen.blit(veil, (0, 0))
        bar = TE.BAR
        screen.fill((0, 0, 0), (0, 0, W, bar))
        screen.fill((0, 0, 0), (0, H - bar, W, bar))
        ui.text(screen, "CAPA DO JORNAL · DEPOIS VEM O RESULTADO", theme.XS, theme.MUTED, (16, bar // 2),
                anchor="midleft", shadow=False)
        if self.humans() and (self.total // 30) % 4 != 3:
            ui.text(screen, "OK: RESULTADO", theme.XS, theme.FAINT, (W - 16, H - 9), anchor="midright", shadow=False)

    def _paper(self, ui):
        """A primeira página do JORNAL SOUL STRIKE (desenhada uma vez)."""
        if getattr(self, "_paper_img", None) is not None:
            return self._paper_img
        from . import theme
        C, V = self.names
        paper = pygame.Surface((640, 452))
        paper.fill((238, 232, 214))
        ink, red, gray = (30, 26, 30), (178, 44, 40), (70, 64, 70)
        paper.fill(red, (0, 0, 640, 6))
        ui.text(paper, "JORNAL SOUL STRIKE", theme.L, ink, (320, 34), shadow=False)
        paper.fill(ink, (24, 58, 592, 2))
        ui.text(paper, f"{dateline()} · EDIÇÃO EXTRA · 1 CACO", theme.XS, (90, 84, 90), (320, 70), shadow=False)
        paper.fill(ink, (24, 80, 592, 1))
        head = f"{C} É CAMPEÃO"
        measure = getattr(getattr(ui, "assets", None), "text_width", None)
        size = theme.M if measure is None or measure(head, theme.M) <= 592 else theme.S   # nome comprido
        ui.text(paper, head, size, ink, (320, 104), shadow=False)
        ui.text(paper, "DO SOUL STRIKE OPEN?!" if self.bad else "DO SOUL STRIKE OPEN!", theme.M, red, (320, 134),
                shadow=False)
        paper.fill(ink, (22, 158, 404, 229))
        if self.photo is not None:
            paper.blit(pygame.transform.smoothscale(self.photo, (400, 225)), (24, 160))
        else:
            paper.fill((60, 56, 70), (24, 160, 400, 225))
        a, b = self.score
        ui.text(paper, f"{C.title()} levanta a taça da IARA", theme.XS, gray, (24, 398), anchor="midleft",
                shadow=False)
        ui.text(paper, f"depois de vencer {V.title()} por {a} a {b}.", theme.XS, gray, (24, 412), anchor="midleft",
                shadow=False)
        rng = random.Random(5)
        for n in range(17):
            w = rng.randint(120, 180) if n % 6 != 5 else rng.randint(60, 100)
            paper.fill((150, 144, 140), (446, 162 + n * 13, w, 4))
        ui.text(paper, "A IARA:", theme.XS, red, (446, 404), anchor="midleft", shadow=False)
        ui.text(paper, "\"QUE PARTIDA!\"" if not self.bad else "\"...ERRO 404\"", theme.XS, ink, (446, 420),
                anchor="midleft", shadow=False)
        if self.bad:                                # corrompido: a página sai com chiado roxo
            rng = random.Random(13)
            for _ in range(60):
                y = rng.randrange(452)
                paper.fill((120, 60, 160), (rng.randrange(-40, 600), y, rng.randint(30, 200), rng.choice((1, 2))))
        self._paper_img = paper
        return paper


def lerp3(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


# ═══════════════════════════════════════════════════════════════════════
#  a arte da cerimônia (no tamanho do mundo: 1 pixel = 1 unidade)
# ═══════════════════════════════════════════════════════════════════════
GOLD = (236, 188, 62)
CONFETTI = [(146, 136, 232), (226, 80, 70), GOLD, (240, 240, 240), (110, 230, 255)]
SMOKE = [(86, 40, 120), (60, 30, 80), (120, 60, 160), (40, 26, 52)]
# a fila da imprensa (x, y do pé, altura, jeito: 0/1 câmera no rosto, 2 câmera lá no alto); o meio fica livre
PRESS = [(694, 602, 58, 0), (748, 590, 52, 1), (796, 604, 60, 0), (930, 600, 56, 1), (982, 592, 62, 2),
         (1036, 604, 54, 0)]
MICS = ((-1, (828, 584, 70)), (1, (902, 580, 74)))


def trophy_img():
    """A Taça do Soul Strike Open: ouro numa base de madeira, com o cristal da IARA em cima (26 x 46)."""
    W, H = 26, 46
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    dark, mid, light, shine = (150, 104, 30), (214, 160, 52), GOLD, (255, 236, 150)
    s.fill((58, 36, 26), (5, 39, 16, 7))                        # base de madeira com a plaquinha dourada
    s.fill((84, 54, 36), (5, 39, 16, 2))
    s.fill(mid, (9, 42, 8, 2))
    s.fill(mid, (11, 31, 4, 8))                                 # haste
    s.fill(light, (11, 31, 1, 8))
    s.fill(dark, (14, 31, 1, 8))
    s.fill(light, (8, 30, 10, 2))
    for y in range(14, 30):                                     # a copa, com brilho de um lado e sombra do outro
        u = (y - 14) / 15
        half = round(10 - 6 * u * u)
        x0, x1 = 13 - half, 13 + half
        s.fill(mid, (x0, y, x1 - x0, 1))
        s.fill(light, (x0 + 1, y, max(1, (x1 - x0) // 3), 1))
        s.fill(shine, (x0 + 2, y, 1, 1))
        s.fill(dark, (x1 - 2, y, 2, 1))
    s.fill(shine, (3, 13, 20, 1))
    s.fill(dark, (3, 14, 20, 1))
    for side in (-1, 1):                                        # alças
        cx = 13 + side * 11
        for y in range(16, 24):
            s.fill(mid, (cx + (0 if y in (16, 23) else side), y, 1, 1))
    cyan, deep, white = (110, 230, 255), (40, 150, 210), (230, 252, 255)
    for y in range(0, 13):                                      # o cristal da IARA
        half = 5 - abs(y - 6) * 5 // 6
        s.fill(cyan, (13 - half, y, half * 2 + 1, 1))
        if half:
            s.fill(deep, (13 + half - 1, y, 1, 1))
    s.fill(white, (11, 3, 2, 3))
    return s


def plate_img():
    """O prato de prata do vice (26 x 26, de frente)."""
    s = pygame.Surface((26, 26), pygame.SRCALPHA)
    pygame.draw.circle(s, (150, 156, 170), (13, 13), 13)
    pygame.draw.circle(s, (206, 212, 224), (13, 13), 11)
    pygame.draw.circle(s, (176, 182, 196), (13, 13), 7)
    pygame.draw.circle(s, (226, 232, 242), (13, 13), 5)
    s.fill((250, 252, 255), (7, 6, 3, 2))
    return s


def put(screen, cam, k, img, world_pt, glow_color=None, anchor=None):
    """Desenha uma arte do tamanho do mundo com o ponto `anchor` (padrão: o meio de baixo) em `world_pt`."""
    p = cam.project(world_pt)
    if p is None:
        return
    px = cam.scale_at(p[2]) * k
    w, h = max(1, round(img.get_width() * px)), max(1, round(img.get_height() * px))
    if w > 2000 or h > 2000:
        return
    ax, ay = anchor if anchor is not None else (img.get_width() / 2, img.get_height())
    x, y = p[0] * k - ax * px, p[1] * k - ay * px
    if glow_color:
        g = TE.glow(glow_color, max(8, min(700, round(h * 1.6))))
        screen.blit(g, g.get_rect(center=(round(x + w / 2), round(y + h * 0.2))), special_flags=pygame.BLEND_RGB_ADD)
    screen.blit(pygame.transform.scale(img, (w, h)), (round(x), round(y)))


def draw_press(screen, cam, k, fire=(), offset=(0, 0)):
    """A fila da imprensa de costas, entre a câmera e o campeão: silhuetas com a câmera no rosto e o
    visor aceso, os flashes de quem dispara (`fire`) e dois microfones entrando por baixo. `offset` leva a
    fila para outro lugar do mundo (o futebol usa a mesma fila no meio do campo)."""
    ox, oy = offset
    body, rim, cam_c, lcd = (20, 18, 28), (88, 78, 108), (14, 14, 18), (150, 204, 255)
    order = sorted(range(len(PRESS)), key=lambda j: -cam.depth((PRESS[j][0] + ox, PRESS[j][1] + oy, 0)))
    spots = {}
    for j in order:
        x, y, h, style = PRESS[j]
        x, y = x + ox, y + oy
        p = cam.project((x, y, 0))
        if p is None:
            continue
        px = cam.scale_at(p[2]) * k
        sx, sy = p[0] * k, p[1] * k

        def R(dx, z, w, hh):
            return pygame.Rect(round(sx + dx * px - w * px / 2), round(sy - z * px), round(w * px), round(hh * px))
        lw = max(1, round(px * 0.8))
        torso = R(0, h - 10, 34, h + 10)
        pygame.draw.rect(screen, body, torso, border_radius=round(10 * px))
        pygame.draw.rect(screen, rim, torso, lw, border_radius=round(10 * px))
        head = R(0, h + 6, 16, 17)
        pygame.draw.ellipse(screen, body, head)
        pygame.draw.arc(screen, rim, head, 0.4, 2.7, lw)
        cam_r = R(2, h + 34, 20, 13) if style == 2 else R(4 if style == 0 else -4, h + 4, 20, 13)
        for dx in (-13, 13):                        # os braços até a câmera
            end = cam_r.midbottom if style == 2 else (cam_r.centerx + dx * px * 0.4, cam_r.bottom)
            pygame.draw.line(screen, body, R(dx, h - 8, 0, 0).topleft, end, max(2, round(5 * px)))
        pygame.draw.rect(screen, cam_c, cam_r, border_radius=max(1, round(2 * px)))
        screen.fill(lcd, cam_r.inflate(-round(7 * px), -round(5 * px)))
        spots[j] = (cam_r.centerx, cam_r.top - round(2 * px))
    for j in fire:
        if j in spots:
            g = TE.glow((255, 255, 236), 300)
            screen.blit(g, g.get_rect(center=spots[j]), special_flags=pygame.BLEND_RGB_ADD)
    for side, pos in MICS:
        p = cam.project((pos[0] + ox, pos[1] + oy, pos[2]))
        if p is None:
            continue
        px = cam.scale_at(p[2]) * k
        tip = (round(p[0] * k), round(p[1] * k))
        root = (tip[0] + side * 70, screen.get_height() + 10)
        pygame.draw.line(screen, (34, 34, 40), root, tip, max(2, round(3 * px)))
        r = pygame.Rect(0, 0, round(14 * px), round(18 * px))
        r.center = tip
        pygame.draw.ellipse(screen, (64, 64, 72), r)
        cube = pygame.Rect(0, 0, round(13 * px), round(8 * px))
        cube.midtop = (tip[0], tip[1] + round(7 * px))
        screen.fill((226, 80, 70) if side < 0 else (110, 230, 255), cube)


class Particles:
    """Papel picado dos canhões (ou fumaça roxa): [x, y, z, vx, vy, vz, cor, giro, fumaça] no mundo,
    andando a 30 passos por segundo."""

    def __init__(self):
        self.ps = []

    def burst(self, origin, n, rng, colors=CONFETTI, smoke=False):
        for _ in range(n):
            if smoke:
                self.ps.append([origin[0], origin[1], origin[2], rng.uniform(-1.4, 1.4), rng.uniform(-1.0, 0.6),
                                rng.uniform(2, 5), rng.choice(colors), rng.uniform(4, 9), True])
            else:
                self.ps.append([origin[0], origin[1], origin[2], rng.uniform(-2.2, 2.2), rng.uniform(-1.6, 1.0),
                                rng.uniform(8, 14), rng.choice(colors), rng.uniform(0, 6), False])

    def step(self):
        for p in self.ps:
            if p[8]:                                # fumaça: sobe devagar e cresce
                p[0] += p[3]
                p[1] += p[4]
                p[2] += p[5] * 0.5
                p[5] *= 0.96
                p[7] += 0.18
                continue
            p[3] *= 0.97
            p[4] *= 0.97
            p[5] = max(p[5] - 0.42, -1.4)
            p[0] += p[3] + math.sin(p[7]) * 0.5
            p[1] += p[4]
            p[2] += p[5]
            p[7] += 0.25
        self.ps = [p for p in self.ps if (p[2] > 0 if not p[8] else p[7] < 26)]

    def draw(self, screen, cam, k):
        for x, y, z, _vx, _vy, _vz, col, spin, smoke in self.ps:
            q = cam.project((x, y, z))
            if q is None or q[2] < 40:
                continue
            if smoke:
                r = max(2, round(spin * cam.scale_at(q[2]) * k))
                puff = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
                pygame.draw.circle(puff, col + (max(0, 150 - round(spin * 5)),), (r, r), r)
                screen.blit(puff, (round(q[0] * k) - r, round(q[1] * k) - r))
                continue
            s = max(2, round(2.6 * cam.scale_at(q[2]) * k))
            w = max(1, round(s * abs(math.sin(spin))))
            screen.fill(col, (round(q[0] * k), round(q[1] * k), w, s))


# ── a TV do plantão de Novidades ──────────────────────────────────────
_TV = {}


def draw_tv(screen, assets, rect, t, court_key="quadra_saibro", players=("velocista", "geada")):
    """A taça lá no alto (o plano da taça, com o campeão, o vice e a IARA) numa TV pequena, como no
    plantão de Novidades. False se os vídeos não estão no jogo."""
    plate = _TV.get(court_key)
    if plate is None:
        plate = _TV[court_key] = TE.Plate(plate_dir("taca", court_key))
    if not plate.ok:
        return False
    i = (t // STEP) % plate.n
    canvas = _TV.get("canvas")
    if canvas is None:
        canvas = _TV["canvas"] = pygame.Surface(TE.SIZE)
        _TV["trophy"], _TV["silver"] = trophy_img(), plate_img()
    img = plate.frame(i)
    if img is None:
        return False
    canvas.blit(img, (0, 0))
    cam = plate.cam(i)
    champ, vice = (_TV.get((key, side)) or _TV.setdefault((key, side), TE._tv_fighter(assets, key, side))
                   for side, key in enumerate(players))
    x0, x1, y0, y1 = CARPET
    pts = [cam.project((x, y, 0.3)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    if all(pts):
        pygame.draw.polygon(canvas, (92, 40, 120), [(q[0], q[1]) for q in pts])
        pygame.draw.polygon(canvas, GOLD, [(q[0], q[1]) for q in pts], 3)
    TE.draw_actor(canvas, cam, 1.0, champ, TACA_SPOT, "frente", "comemora", (t // 20) % 2, t, racket=False)
    TE.draw_actor(canvas, cam, 1.0, vice, VICE_SPOT, "frente", "abraca", 0, t, racket=False)
    put(canvas, cam, 1.0, _TV["silver"], (VICE_SPOT[0], VICE_SPOT[1] + 6, 46), anchor=(13, 13))
    put(canvas, cam, 1.0, _TV["trophy"], (TACA_SPOT[0], TACA_SPOT[1] + 2, TE.BODY * 0.86 + 2 * math.sin(t / 4)),
        glow_color=(120, 90, 20))
    pygame.transform.smoothscale(canvas, rect.size, screen.subsurface(rect))
    return True
