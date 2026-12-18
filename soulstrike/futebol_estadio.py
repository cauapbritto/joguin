"""O Estádio Soul Strike: os vídeos 3D do começo e do fim do futebol (1 x 1 e 2 x 2, com ou sem CPU).

ENTRADA, antes do primeiro apito: o drone desce sobre o estádio lotado, os dois times saem juntos do
túnel (a IARA na frente, com a bola), entram em campo, cada time é apresentado no meio-campo (faixa de
TV com os nomes) e, no círculo central, a IARA joga a moeda: CARA, o time azul sai com a bola; COROA, o
vermelho. A câmera sobe até ficar de cima, o vídeo some por cima do jogo e o time sorteado começa com a
bola no pé.

FIM, depois do apito final (e também depois dos pênaltis): a câmera desce de cima até o meio-campo, a
IARA anuncia o campeão, traz a taça (a do cristal, a mesma do tênis) e o campeão levanta com papel
picado, enquanto o outro time fica de joelhos; depois a foto com a imprensa e a capa do JORNAL SOUL
STRIKE. Depois vem a tela de resultado.

Como no tênis e no duelo, o estádio vem pronto em vídeos (assets/estadio/, feitos por
tools/gerar_estadio_futebol.py com a arte do campo do jogo e a torcida do tênis), sem ninguém em campo.
Junto de cada vídeo vai a câmera de cada quadro (cams.json); o jogo desenha por cima os jogadores com o
uniforme do time, a IARA, a bola, a moeda, a taça e a imprensa. Um estádio só serve para os dois campos.

Regras (opções do futebol na escolha de personagem): ENTRADA e FIM, cada um COMPLETO na primeira partida
dos mesmos jogadores e CURTO no jogar de novo, CURTO sempre ou DESLIGADO; NARRAÇÃO liga a voz da IARA.
ATACAR ou OK avança um plano e START pula tudo. Sem os vídeos no jogo, nada disso acontece."""
import math
import random

import pygame

from . import config, settings, theme
from . import duelo_coliseu as DC
from . import tenis_cerimonia as TC
from . import tenis_entrada as TE
from . import tenis_narracao as narr
from .arena import Pitch

DIR = config.ASSETS_DIR / "estadio"
STEP = TE.STEP                      # quadros do jogo por quadro do vídeo
SIZE = TE.SIZE

# ── os vídeos (o gerador usa estes tamanhos) ──
PLATES = {"drone": 105, "tunel": 90, "saida": 75, "apres0": 75, "apres1": 75, "moeda": 90, "subida": 84,
          "descida": 80, "taca": 150, "imprensa": 72}
ENTRY_FULL = ("drone", "tunel", "saida", "apres0", "apres1", "moeda", "subida")
ENTRY_SHORT = ("moeda", "subida")
END_FULL = ("descida", "taca", "imprensa", "capa")
END_SHORT = ("taca", "capa")
CAPA_LEN = 200                      # quadros do jogo na capa do jornal (o vídeo acabou: é uma foto)
WORLD_FADE0 = 62                    # na subida, a partir daqui o jogo aparece por baixo
FADE_IN = 14                        # na descida, quadros do jogo em que o jogo vira o vídeo

# ── o campo (x, y do mundo = as do jogo) ──
W, H = Pitch.W, Pitch.H
CX, CY = W / 2, H / 2
TUNNEL_X, TUNNEL_W, TUNNEL_H, TUNNEL_LEN = CX, 200, 120, 596      # o túnel no meio da arquibancada de baixo
MOUTH_Y = H + 20                    # a boca do túnel (a frente da arquibancada)
WALK = 3.0                          # quanto cada um anda por quadro do vídeo
TUNNEL_COLS = {0: TUNNEL_X - 48, 1: TUNNEL_X + 48}                 # azul à esquerda, vermelho à direita
TUNNEL_START = {"iara": 160, 0: 250, 1: 230}                       # onde cada fila começa, dentro do túnel
TUNNEL_GAP = 100
LINEUP_X = {0: CX - 330, 1: CX + 330}                              # a apresentação, no meio-campo
LINEUP_Y = CY + 40
LINEUP_GAP = 110
CAPTAINS = {0: (CX - 80, CY), 1: (CX + 80, CY)}                    # a moeda: os capitães no círculo central
MATES = {0: (CX - 200, CY - 40), 1: (CX + 200, CY - 40)}
COIN = (CX, CY - 10)
IARA_COIN = (CX, CY - 50, 96)       # a IARA flutua atrás da moeda
CHAMP = (CX - 30, CY)               # o campeão (e o parceiro do lado)
CHAMP_DX = 70
LOSER_SPOTS = ((CX + 210, CY - 90), (CX + 290, CY - 50))
FOTO = (CX, CY)                     # a foto com a imprensa
PRESS_OFFSET = (FOTO[0] - TC.FOTO_SPOT[0], FOTO[1] - TC.FOTO_SPOT[1])   # a fila da imprensa do tênis, aqui
KICKOFF_DX = 34                     # quem sai com a bola fica atrás dela, no meio

# a moeda (quadros do vídeo da moeda)
TOSS = (14, 50)                     # sobe e cai
RESULT = 56                         # a partir daqui, o resultado

# a taça (quadros do vídeo da taça)
IARA_ARRIVE = 46                    # a IARA chega com a taça
HAND = 58                           # a taça passa para as mãos
LIFT = 72                           # e sobe
TAXI_FROM = (CX - 420, CY - 260, 170)

# a regra (settings "futebol_entrada" e "futebol_fim")
MODES = ("completa", "curta", "desligada")
LABELS = {"completa": "COMPLETA", "curta": "CURTA", "desligada": "DESLIGADA"}
END_LABELS = {"completa": "COMPLETO", "curta": "CURTO", "desligada": "DESLIGADO"}
VOICE_LABELS = narr.LABELS

VOICE_SPEED = {"apres0": 2 / 3, "apres1": 2 / 3}
HOLD_SHOTS = ("drone", "saida", "apres0", "apres1", "moeda", "descida", "taca", "imprensa")
HOLD_MAX = 360
NEXT_GAP = 10
BAR = 44
BALL_R = 7


def plate_dir(name):
    return DIR / name


def needed(kind, short):
    if kind == "entrada":
        return ENTRY_SHORT if short else ENTRY_FULL
    return END_SHORT if short else END_FULL


def plates_of(kind, short):
    return tuple(s for s in needed(kind, short) if s in PLATES)


def available(kind, short=False):
    """Os vídeos deste trecho estão no jogo (e este computador abre WebP)?"""
    plates = [TE.Plate(plate_dir(name)) for name in plates_of(kind, short)]
    if not plates or not all(p.ok for p in plates):
        return False
    first = TE.frame_path(plates[0].folder, 0)
    if first not in TE._DECODES:
        TE._DECODES[first] = TE.load_frame(first) is not None
    return TE._DECODES[first]


def is_match(session):
    """As partidas que ganham o estádio: futebol 1 x 1 e 2 x 2 (fora treino, pênaltis e basquete)."""
    return session is not None and getattr(session, "mode", None) in ("soccer1", "soccer2")


def smooth(t):
    return TE.smooth(t)


def lineup(side, n):
    """Onde ficam os `n` jogadores do time `side` na apresentação."""
    x = LINEUP_X[side]
    return [(x + (k - (n - 1) / 2) * LINEUP_GAP, LINEUP_Y) for k in range(n)]


def tunnel_spot(who, k, i):
    """(x, y) de quem anda no túnel no quadro `i` contado do começo do túnel (o túnel e a saída seguidos).
    `who` = "iara" ou o time; `k` = a posição na fila."""
    if who == "iara":
        return TUNNEL_X, MOUTH_Y + TUNNEL_START["iara"] - WALK * i
    return TUNNEL_COLS[who], MOUTH_Y + TUNNEL_START[who] + TUNNEL_GAP * k - WALK * i


def champ_spots(n):
    if n <= 1:
        return [CHAMP]
    return [(CHAMP[0] + (k - (n - 1) / 2) * CHAMP_DX, CHAMP[1] + k * 8) for k in range(n)]


def kickoff_spot(team):
    """Onde fica quem sai com a bola: atrás dela, do lado do próprio campo."""
    return (CX - KICKOFF_DX if team == 0 else CX + KICKOFF_DX, CY)


# ── artes pequenas ────────────────────────────────────────────────────
_ART = {}


def ball_img():
    img = _ART.get("ball")
    if img is None:
        img = pygame.Surface((BALL_R * 2 + 2, BALL_R * 2 + 2), pygame.SRCALPHA)
        c = (BALL_R + 1, BALL_R + 1)
        pygame.draw.circle(img, (246, 246, 240), c, BALL_R)
        pygame.draw.circle(img, (34, 32, 40), c, 3)
        for a in range(5):
            ang = a * math.tau / 5 - math.pi / 2
            p = (c[0] + math.cos(ang) * 5.5, c[1] + math.sin(ang) * 5.5)
            pygame.draw.circle(img, (60, 58, 66), (round(p[0]), round(p[1])), 1)
        pygame.draw.circle(img, (120, 118, 126), c, BALL_R, 1)
        _ART["ball"] = img
    return img


def iara_img(assets, height, index=0):
    """A IARA (núcleo) do tamanho pedido (None sem a arte)."""
    sprites = assets.sprites.get("iara_nucleo") if hasattr(assets, "sprites") else None
    if sprites is None:
        return None
    n = len(sprites.frames.get("frente") or ())
    key = ("iara", height, index % max(1, n))
    img = _ART.get(key)
    if img is None:
        src = sprites.frame("frente", key[2])
        img = pygame.transform.scale(src, (max(1, round(src.get_width() * height / src.get_height())), height))
        if len(_ART) > 60:
            _ART.clear()
        _ART[key] = img
    return img


def team_name(team):
    return f"TIME {theme.TEAM_NAMES[team]}"


# ═══════════════════════════════════════════════════════════════════════
#  o show (a entrada ou o fim)
# ═══════════════════════════════════════════════════════════════════════
class Show:
    """Os planos de um trecho, um atrás do outro. A partida (matches.SoccerMatch) chama update() a cada
    quadro e draw() no lugar do jogo; no fim ela chama match.end_show()."""

    def __init__(self, match, kind, short=False, winner=None, rematch=False, voz=None, coin=None, rng=None,
                 fade=True, score=None):
        self.m = match
        self.kind = kind                # "entrada" ou "fim"
        self.short = short
        self.rematch = rematch
        self.winner = winner            # o time que ganhou (fim)
        self.fade = fade                # o fim começa saindo da câmera do jogo (depois dos pênaltis, não)
        self.voz = voz if voz is not None and voz.on else None
        self.speed = dict(VOICE_SPEED) if self.voz else {}
        self.shots = list(needed(kind, short))
        self.plates = {name: TE.Plate(plate_dir(name)) for name in self.shots if name in PLATES}
        self.first = {"taca": 24} if (kind == "fim" and short) else {}
        self.rng = rng or random.Random()
        self.coin = self.rng.randrange(2) if coin is None else coin    # CARA (0): o azul sai com a bola
        self.i = 0
        self.t = 0
        self.held = 0
        self.total = 0
        self.last_next = -NEXT_GAP
        self.started = False
        self.done = False
        self.buzzed = set()
        self.team = [[f for f in match.fighters if f.team == t] for t in (0, 1)]
        self.score = tuple(score) if score is not None else tuple(match.score)
        self.parts = TC.Particles()
        self.trophy = TC.trophy_img()
        self.photo = None
        self._paper_img = None
        self.bad = winner is not None and any(TE._corrupted(f) for f in self.team[winner])

    # ── estado ───────────────────────────────
    @property
    def shot(self):
        return self.shots[self.i] if self.i < len(self.shots) else None

    @property
    def pf(self):
        shot = self.shot
        return self.first.get(shot, 0) + self.t / STEP * self.speed.get(shot, 1)

    def length(self, shot):
        if shot == "capa":
            return CAPA_LEN
        plate = self.plates[shot]
        return math.ceil((plate.n - self.first.get(shot, 0)) * STEP / self.speed.get(shot, 1))

    def shows_world(self):
        """O jogo de verdade aparece por baixo (o fim da subida)."""
        return self.shot == "subida" and self.pf >= WORLD_FADE0

    def world_alpha(self):
        n = self.plates["subida"].n
        return smooth((self.pf - WORLD_FADE0) / max(1, n - 1 - WORLD_FADE0))

    def humans(self):
        return [f for f in self.m.fighters if not f.is_cpu and f.slot]

    def names(self, team):
        return " E ".join(f.stats.name.upper() for f in self.team[team])

    def call(self, team):
        """Como a IARA chama o time: o nome do jogador no 1 x 1, TIME AZUL/VERMELHO no 2 x 2."""
        if len(self.team[team]) == 1:
            f = self.team[team][0]
            return [narr.name_id(f.stats.key)], f.stats.name.upper()
        return ["time_azul" if team == 0 else "time_vermelho"], team_name(team)

    # ── controle ─────────────────────────────
    def next_shot(self):
        if self.total - self.last_next < NEXT_GAP:
            return
        self.last_next = self.total
        if self.voz:
            self.voz.stop()
        if self.shot == "moeda" and self.pf < RESULT:        # a moeda: pula o giro, mostra o resultado
            self.t = math.ceil((RESULT - self.first.get("moeda", 0)) * STEP / self.speed.get("moeda", 1))
            self._coin_result()
            return
        self._go(self.i + 1)

    def skip(self):
        if self.voz:
            self.voz.stop()
        self.finish(skipped=True)

    def _go(self, i):
        prev = self.shot
        if i < len(self.shots) and self.shots[i] == "capa" and prev in PLATES:
            self.photo = self._snapshot(prev)
        self.i, self.t, self.held = i, 0, 0
        if self.shot is None:
            self.finish(skipped=False)
            return
        self._enter()

    def finish(self, skipped):
        if self.done:
            return
        self.done = True
        self.i = len(self.shots)
        self.m.end_show(self.kind, skipped)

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
            if shot in HOLD_SHOTS and self.voz and self.voz.busy() and self.held < HOLD_MAX:
                self.held += 1          # a IARA ainda fala: o último quadro fica na tela
                self.t = self.length(shot)
                return
            self._go(self.i + 1)

    def _phone(self):
        from .net.remote import hub
        hub.set_phase("story", active=[f.slot for f in self.humans()],
                      banner="ENTRANDO EM CAMPO" if self.kind == "entrada" else "FIM DE JOGO")

    def _enter(self):
        a = self.m.assets
        shot = self.shot
        if shot == "tunel":
            TE.set_ambience(a, "ambiente_estadio_abafado")
        elif shot in PLATES:
            TE.set_ambience(a, "ambiente_estadio")
        if shot == "subida":
            a.music(type(self.m).music)
            TE.set_ambience(a, "ambiente_estadio")     # a música zera o som de fundo: a torcida segue
        if self.kind == "fim" and self.i == 0:
            a.stop_music(600)
            a.play("victory", 0.5)
        if shot == "capa":
            a.play("obturador_capa", 0.8)
            TE.set_ambience(a, None)

    def _at(self, frame):
        shot = self.shot
        pf = self.pf
        prev = self.first.get(shot, 0) + (self.t - 1) / STEP * self.speed.get(shot, 1)
        return prev < frame <= pf

    def _events(self, shot):
        a = self.m.assets
        voz = self.voz
        at = self._at
        if shot == "drone":
            if voz and at(10):
                voz.say(["estadio"], narr.LINES["estadio"][1], after=lambda: a.play("torcida", 0.7))
            elif not voz and at(60):
                a.play("torcida", 0.55)
        elif shot == "tunel":
            if at(70):
                a.play("torcida", 0.35)
        elif shot == "saida":
            if at(2):
                a.play("torcida", 0.7)
                if voz:
                    voz.say(["entram"], narr.LINES["entram"][1])
                for f in self.humans():
                    if f.slot not in self.buzzed:
                        self.buzzed.add(f.slot)
                        from .net.remote import hub
                        hub.buzz(f.slot, "call", force=True)
        elif shot in ("apres0", "apres1"):
            side = int(shot[-1])
            team = self.team[side]
            bad = any(TE._corrupted(f) for f in team)

            def cheer():
                a.play("vaia" if bad else "torcida", 0.5)
                for f in team:
                    a.play(f"comemora_{f.stats.key}", 0.6 / max(1, len(team)))
            if voz and at(2):
                parts = ["lado_azul" if side == 0 else "lado_vermelho", narr.NAME_GAP]
                for k, f in enumerate(team):
                    if k:
                        parts.append(0.15)
                    parts.append(narr.name_id(f.stats.key))
                line = f"{narr.LINES['lado_azul' if side == 0 else 'lado_vermelho'][1]} {self.names(side)}!"
                voz.say(parts, line + (" (a torcida vaia)" if bad else ""), after=cheer)
            if at(4) and not voz:
                cheer()
        elif shot == "moeda":
            if voz and self.rematch and self.short and at(1):
                voz.say(["revanche"], narr.LINES["revanche"][1])
            if at(TOSS[0]):
                a.play("click", 0.5)
                if voz:
                    voz.say(["cara_coroa"], narr.LINES["cara_coroa"][1])
            if at(TOSS[1]):
                a.play("quique", 0.45)
            if at(RESULT):
                self._coin_result()
        elif shot == "subida":
            if voz and at(4):
                voz.say(["bom_jogo"], narr.LINES["bom_jogo"][1])
            if at(WORLD_FADE0 + 10):
                a.play("apito", 0.4)
        elif shot == "descida":
            if at(3):
                a.play("torcida", 0.6)
            if at(30) and voz:
                self._announce()
        elif shot == "taca":
            if self.short and at(self.first["taca"] + 3) and voz:
                self._announce()
            if at(LIFT):
                self._lift()
        elif shot == "imprensa":
            if voz and at(6):
                voz.say(["sorriam"], narr.LINES["sorriam"][1])
            n = int(self.pf) - 26
            if n >= 0 and at(int(self.pf)) and (n % 7 == 0 or n % 11 == 3):
                a.play("obturador", 0.35 + 0.15 * self.rng.random())
        elif shot == "capa" and self.t == 18:
            a.stinger("vinheta_derrota" if self.bad else "vinheta_vitoria", 0.6)

    def _coin_result(self):
        a = self.m.assets
        if getattr(self, "_said_coin", False):
            return
        self._said_coin = True
        if not self.voz:
            a.play("torcida", 0.45)
            return
        face = "deu_cara" if self.coin == 0 else "deu_coroa"
        parts, name = self.call(self.coin)
        self.voz.say([face, narr.SHORT_GAP, "sai_bola", narr.NAME_GAP] + parts,
                     f"{narr.LINES[face][1]} {narr.LINES['sai_bola'][1]} {name}!",
                     after=lambda: a.play("torcida", 0.45))

    def _announce(self):
        parts, name = self.call(self.winner)
        self.voz.say(["fim_jogo", narr.SHORT_GAP, "vitoria_de", narr.NAME_GAP] + parts,
                     f"{narr.LINES['fim_jogo'][1]} {narr.LINES['vitoria_de'][1]} {name}!",
                     after=lambda: self.m.assets.play("vaia" if self.bad else "torcida", 0.6))

    def _lift(self):
        a = self.m.assets
        a.play("canhao_confete", 0.6)
        a.play("vaia" if self.bad else "torcida", 0.8)
        for f in self.team[self.winner]:
            a.play(f"comemora_{f.stats.key}", 0.5)
            if not f.is_cpu and f.slot:
                from .net.remote import hub
                hub.buzz(f.slot, "score", force=True)
        rng = random.Random(7)
        colors = TC.SMOKE if self.bad else TC.CONFETTI
        n = 40 if self.bad else 150
        for dx in (-170, 170):
            self.parts.burst((CHAMP[0] + dx, CHAMP[1] - 30, 8), n, rng, colors, smoke=self.bad)
        if self.voz:
            parts, name = self.call(self.winner)
            self.voz.say(["palmas", narr.NAME_GAP] + parts, f"{narr.LINES['palmas'][1]} {name}!")

    # ── quem aparece ─────────────────────────
    def actors(self, shot, pf, cam):
        """[(lutador, (x, y) do pé, direção, pose, índice, no túnel?)] neste quadro do vídeo."""
        out = []
        m = self.m
        if shot in ("tunel", "saida"):
            i = pf + (PLATES["tunel"] if shot == "saida" else 0)
            for side, team in enumerate(self.team):
                for k, f in enumerate(team):
                    foot = tunnel_spot(side, k, i)
                    out.append((f, foot, TE.sprite_dir(cam, (0, -1)), "andar", int(i * WALK / 9 + k * 3), True))
        elif shot in ("drone",):
            return out
        elif shot in ("apres0", "apres1"):
            presenting = int(shot[-1])
            for side, team in enumerate(self.team):
                for k, (f, foot) in enumerate(zip(team, lineup(side, len(team)))):
                    if side == presenting:
                        out.append((f, foot, "frente", "vibra", int(pf // 8 + k) % 2, False))
                    else:
                        out.append((f, foot, "frente", "parado", int(pf // 20 + k) % 2, False))
        elif shot == "moeda":
            for side, team in enumerate(self.team):
                for k, f in enumerate(team):
                    foot = CAPTAINS[side] if k == 0 else MATES[side]
                    move = (1, 0) if side == 0 else (-1, 0)
                    out.append((f, foot, TE.sprite_dir(cam, move), "parado", int(pf // 20 + k) % 2, False))
        elif shot == "subida":
            for side, team in enumerate(self.team):
                for k, f in enumerate(team):
                    foot = m.start_spot(f, self.coin)
                    move = (1, 0) if side == 0 else (-1, 0)
                    out.append((f, foot, TE.sprite_dir(cam, move), "parado", int(pf // 20 + k) % 2, False))
        elif shot in ("descida", "taca"):
            champs = self.team[self.winner]
            lifted = shot == "taca" and pf >= LIFT
            holding = shot == "taca" and HAND <= pf < LIFT
            for k, (f, foot) in enumerate(zip(champs, champ_spots(len(champs)))):
                if k == 0 and holding:
                    pose = ("abraca", 0)
                elif lifted or (int(pf) // 45) % 2 == 0:
                    pose = ("vibra", int(pf // 8 + k) % 2) if k or not lifted else ("comemora", int(pf // 10) % 2)
                else:
                    pose = ("comemora", int(pf // 10 + k) % 2)
                out.append((f, foot, "frente", pose[0], pose[1], False))
            losers = self.team[1 - self.winner]
            for k, f in enumerate(losers[:len(LOSER_SPOTS)]):
                spot = LOSER_SPOTS[k]
                to_champ = (CHAMP[0] - spot[0], CHAMP[1] - spot[1])
                out.append((f, spot, TE.sprite_dir(cam, to_champ), "joelhos", int(pf // 30) % 2, False))
        elif shot == "imprensa":
            champs = self.team[self.winner]
            for k, f in enumerate(champs):
                foot = (FOTO[0] + (k - (len(champs) - 1) / 2) * 64, FOTO[1] - k * 4)
                pose = ("abraca", 0) if k == 0 else ("aplaude", int(pf // 8) % 2)
                out.append((f, foot, "frente", pose[0], pose[1], False))
        return out

    # ── desenho ──────────────────────────────
    def draw(self, screen, ui):
        shot = self.shot
        if shot is None:
            return
        if shot == "capa":
            self._draw_capa(screen, ui)
            return
        if (shot == self.shots[0] and self.kind == "fim" and not self.short and self.fade
                and self.t < FADE_IN and hasattr(self.m, "draw_match")):
            self.m.draw_match(screen, ui)                   # a câmera do jogo vira o vídeo
            top = pygame.Surface(screen.get_size())
            self.draw_plate(top)
            top.set_alpha(round(255 * smooth(self.t / FADE_IN)))
            screen.blit(top, (0, 0))
        else:
            self.draw_plate(screen)
        self.draw_overlay(screen, ui)

    def draw_plate(self, screen, shot=None, pf=None):
        shot = shot or self.shot
        plate = self.plates[shot]
        pf = self.pf if pf is None else pf
        i = min(int(pf), plate.n - 1)
        img = plate.frame(i)
        if img is None:
            screen.fill((0, 0, 0))
            return
        if img.get_size() == screen.get_size():
            screen.blit(img, (0, 0))
        else:
            pygame.transform.scale(img, screen.get_size(), screen)
        frac = pf - i
        if self.speed.get(shot, 1) < 1 and frac > 0.05 and i + 1 < plate.n:
            nxt = plate.frame(i + 1)
            if nxt is not None and nxt.get_size() == screen.get_size():
                nxt.set_alpha(round(frac * 255))
                screen.blit(nxt, (0, 0))
                nxt.set_alpha(None)
        cam = plate.cam(i)
        k = screen.get_width() / cam.w
        items = []                      # (profundidade, desenhar)
        for f, foot, direction, kind, index, tunnel in self.actors(shot, pf, cam):
            items.append((cam.depth((foot[0], foot[1], 0)),
                          lambda f=f, foot=foot, d=direction, kd=kind, ix=index, tn=tunnel:
                          self._fighter(screen, cam, k, f, foot, d, kd, ix, tn)))
        for depth, fn in self._props(shot, pf, cam, k, screen):
            items.append((depth, fn))
        items.sort(key=lambda it: -it[0])
        for _, fn in items:
            fn()
        if shot == "imprensa":
            n = int(pf) - 26
            fire = [j for j in range(len(TC.PRESS)) if n >= 0 and (n + j * 5) % 11 < 2]
            TC.draw_press(screen, cam, k, fire, offset=PRESS_OFFSET)
            if fire:
                veil = pygame.Surface(screen.get_size())
                veil.fill((26, 26, 26))
                screen.blit(veil, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        if shot in ("taca", "imprensa"):
            self.parts.draw(screen, cam, k)

    def _fighter(self, screen, cam, k, f, foot, direction, kind, index, tunnel):
        if not tunnel or foot[1] <= MOUTH_Y:
            DC.draw_fighter(screen, cam, k, f, foot, direction, kind, index, self.total)
            return
        # dentro do túnel: mais escuro, com a luz de lá de fora no contorno
        dark = min(1.0, max(0.0, (foot[1] - MOUTH_Y) / 40))
        layer = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        DC.draw_fighter(layer, cam, k, f, foot, direction, kind, index, self.total)
        rim = pygame.mask.from_surface(layer).to_surface(setcolor=(255, 236, 190, round(150 * dark)),
                                                         unsetcolor=(0, 0, 0, 0))
        c = tuple(round(255 * (1 - (1 - t) * dark)) for t in (0.45, 0.45, 0.52))
        layer.fill(c + (255,), special_flags=pygame.BLEND_RGBA_MULT)
        for dx, dy in ((-2, 0), (2, 0), (0, -2)):
            screen.blit(rim, (dx, dy))
        screen.blit(layer, (0, 0))

    def _props(self, shot, pf, cam, k, screen):
        """A IARA, a bola, a moeda e a taça: [(profundidade, desenhar)]."""
        a = self.m.assets
        out = []

        def put(img, pt, glow=None, anchor=None):
            out.append((cam.depth(pt), lambda: TC.put(screen, cam, k, img, pt, glow_color=glow, anchor=anchor)))

        tick = self.total
        if shot in ("tunel", "saida"):
            i = pf + (PLATES["tunel"] if shot == "saida" else 0)
            x, y = tunnel_spot("iara", 0, i)
            img = iara_img(a, 64, tick // 10)
            if img is not None:
                put(img, (x, y, 60 + 3 * math.sin(tick / 12)), glow=(40, 120, 150),
                    anchor=(img.get_width() / 2, img.get_height() / 2))
            put(ball_img(), (x + 4, y + 2, 26 + 2 * math.sin(tick / 9)), anchor=(BALL_R + 1, BALL_R + 1))
        elif shot == "moeda":
            img = iara_img(a, 64, tick // 10)
            if img is not None:
                put(img, (IARA_COIN[0], IARA_COIN[1], IARA_COIN[2] + 3 * math.sin(tick / 12)), glow=(40, 120, 150),
                    anchor=(img.get_width() / 2, img.get_height() / 2))
            put(ball_img(), (CX, CY + 2, 0), anchor=(BALL_R + 1, BALL_R * 2 + 2))
            if pf < RESULT:
                pos, phase = self._coin_pos(pf)
                out.append((cam.depth(pos), lambda: self._draw_coin(screen, cam, k, pos, phase, pf)))
        elif shot == "subida":
            put(ball_img(), (CX, CY + 2, 0), anchor=(BALL_R + 1, BALL_R * 2 + 2))
        elif shot == "taca":
            img = iara_img(a, 64, tick // 10)
            champ = champ_spots(len(self.team[self.winner]))[0]
            stop = (champ[0] + 40, champ[1] - 10, 92)
            if pf < IARA_ARRIVE:
                where = TC.lerp3(TAXI_FROM, stop, smooth(pf / IARA_ARRIVE))
            else:
                where = (stop[0] + 30 * smooth((pf - HAND) / 30) if pf > HAND else stop[0], stop[1],
                         stop[2] + 3 * math.sin(tick / 12))
            if img is not None:
                put(img, where, glow=(40, 120, 150), anchor=(img.get_width() / 2, img.get_height() / 2))
            carry = (where[0], where[1] + 2, where[2] - 46)
            chest = (champ[0], champ[1] + 6, 18)
            high = (champ[0], champ[1] + 2, DC.BODY * 0.92 + 2 * math.sin(tick / 4))
            if pf < HAND:
                spot = carry
            elif pf < LIFT:
                spot = TC.lerp3(carry, chest, smooth((pf - HAND) / 8))
            else:
                spot = TC.lerp3(chest, high, smooth((pf - LIFT) / 8))
            put(self.trophy, spot, glow=(120, 90, 20) if pf >= LIFT else None)
        elif shot == "descida":
            pass
        elif shot == "imprensa":
            champs = self.team[self.winner]
            x0 = FOTO[0] - (len(champs) - 1) / 2 * 64
            put(self.trophy, (x0 + 2, FOTO[1] + 8, 18 + 14 * smooth((pf - 40) / 12)), glow=(90, 70, 20))
            img = iara_img(a, 52, tick // 10)
            if img is not None:
                put(img, (FOTO[0] + 110, FOTO[1] - 6, 104 + math.sin(tick / 12) * 3), glow=(40, 120, 150),
                    anchor=(img.get_width() / 2, img.get_height() / 2))
        return out

    def _coin_pos(self, pf):
        t0, t1 = TOSS
        if pf < t0:
            return (COIN[0] - 12, COIN[1] + 16, 62.0), 0.0
        if pf < t1:
            kk = (pf - t0) / (t1 - t0)
            z = 62 + 240 * kk - 302 * kk * kk
            return (COIN[0] - 12 - 6 * kk, COIN[1] + 16 + 8 * kk, max(1.5, z)), (pf - t0) * 0.55
        return (COIN[0] - 18, COIN[1] + 24, 1.5), 0.0

    def _draw_coin(self, screen, cam, k, pos, phase, pf):
        p = cam.project(pos)
        if p is None:
            return
        size = max(3, round(7 * cam.scale_at(p[2]) * k))
        x, y = round(p[0] * k), round(p[1] * k)
        g = TE.glow((140, 100, 40), size * 6)
        screen.blit(g, g.get_rect(center=(x, y)), special_flags=pygame.BLEND_RGB_ADD)
        img = TE.coin_image(phase, size) if pf < TOSS[1] else TE.coin_image(0.0, size, face=self.coin)
        if pf >= TOSS[1]:
            img = pygame.transform.scale(img, (img.get_width(), max(2, img.get_height() // 3)))
        screen.blit(img, img.get_rect(center=(x, y)))

    def _snapshot(self, shot):
        """A foto da capa: o fim do plano de antes, sem letreiros."""
        surf = pygame.Surface(SIZE)
        plate = self.plates[shot]
        self.draw_plate(surf, shot, plate.n - 1)
        return surf

    # ── letreiros ────────────────────────────
    def draw_overlay(self, screen, ui):
        shot = self.shot
        pf = self.pf
        W, H = screen.get_size()
        bar = BAR
        if shot == "subida":
            bar = round(BAR * (1 - smooth((pf - 20) / 24)))
        if bar > 0:
            screen.fill((0, 0, 0), (0, 0, W, bar))
            screen.fill((0, 0, 0), (0, H - bar, W, bar))
        corner, speaker, line = None, None, None
        if shot == "drone":
            corner = "ESTÁDIO SOUL STRIKE · AO VIVO"
            speaker, line = "IARA", narr.LINES["estadio"][1]
            self._draw_title(screen, ui, pf)
        elif shot == "tunel":
            corner = "TÚNEL DO VESTIÁRIO"
        elif shot == "saida":
            corner = "ESTÁDIO SOUL STRIKE · AO VIVO"
            speaker, line = "IARA", narr.LINES["entram"][1]
        elif shot in ("apres0", "apres1"):
            side = int(shot[-1])
            speaker = "IARA"
            line = f"DO LADO {'AZUL' if side == 0 else 'VERMELHO'}... {self.names(side)}!"
            self._draw_lower_third(screen, ui, side, smooth(pf / 12))
        elif shot == "moeda":
            corner = "CÍRCULO CENTRAL · SAÍDA DE BOLA"
            if pf >= RESULT:
                self._draw_coin_result(screen, ui, pf)
        elif shot == "subida" and pf < 30:
            speaker, line = "IARA", narr.LINES["bom_jogo"][1]
        elif shot in ("descida", "taca"):
            corner = "ESTÁDIO SOUL STRIKE · FIM DE JOGO"
            if shot == "taca" and pf >= LIFT + 8:
                self._draw_winner_third(screen, ui, smooth((pf - LIFT - 8) / 12))
            self._live_bug(screen, ui)
        elif shot == "imprensa":
            corner = "IMPRENSA · FOTO OFICIAL"
            self._live_bug(screen, ui)
        if self.voz:
            said = self.voz.current_caption()
            if said:
                speaker, line = said
            elif speaker == "IARA":
                speaker, line = None, None
        if bar >= BAR - 4:
            if corner:
                ui.text(screen, corner, theme.XS, theme.MUTED, (16, bar // 2), anchor="midleft", shadow=False)
            if line:
                TE.Entrada._subtitle(screen, ui, speaker, line, H - bar // 2)
            if self.humans() and (self.total // 30) % 4 != 3:
                ui.text(screen, "OK: AVANÇAR  START: PULAR", theme.XS, theme.FAINT, (W - 16, H - 9),
                        anchor="midright", shadow=False)

    def draw_over_world(self, screen, ui):
        """O fim da subida: o vídeo some por cima do jogo."""
        if self.shot != "subida":
            return
        alpha = 1.0 - self.world_alpha()
        if alpha > 0.01:
            top = pygame.Surface(screen.get_size())
            self.draw_plate(top)
            top.set_alpha(round(255 * alpha))
            screen.blit(top, (0, 0))
        self.draw_overlay(screen, ui)

    def _draw_title(self, screen, ui, pf):
        a = min(1.0, pf / 15, max(0.0, (90 - pf) / 15))
        if a <= 0.02 or not hasattr(ui, "assets"):
            return
        Wd = screen.get_width()
        img = ui.assets.text("ESTÁDIO SOUL STRIKE", theme.L, (250, 246, 236))
        img.set_alpha(round(255 * a))
        screen.blit(img, img.get_rect(midtop=(Wd // 2, BAR + 24)))
        sub = ui.assets.text("FUTEBOL · " + " x ".join(theme.TEAM_NAMES[t] for t in (0, 1)), theme.XS, theme.BRASS)
        sub.set_alpha(round(255 * a))
        screen.blit(sub, sub.get_rect(midtop=(Wd // 2, BAR + 10)))

    def _live_bug(self, screen, ui):
        x, y = 16, BAR + 10
        screen.fill((16, 14, 24), (x, y, 176, 20))
        screen.fill((226, 80, 70), (x, y, 4, 20))
        if (self.total // 20) % 2 == 0:
            pygame.draw.circle(screen, (236, 70, 60), (x + 14, y + 10), 4)
        ui.text(screen, "AO VIVO", theme.XS, theme.BONE, (x + 24, y + 10), anchor="midleft", shadow=False)
        a, b = self.score
        ui.text(screen, f"{a} x {b}", theme.XS, theme.BRASS, (x + 170, y + 10), anchor="midright", shadow=False)

    def _draw_lower_third(self, screen, ui, side, slide):
        """A faixa de TV da apresentação: P1/CPU e o nome de cada um (entra pelo lado do time)."""
        Wd, Hd = screen.get_size()
        team = theme.TEAM_COLORS[side]
        bw = 500
        x = round(-bw + (40 + bw) * slide) if side == 0 else round(Wd - (40 + bw) * slide)
        rows = self.team[side]
        bh = 34 + 40 * len(rows)
        y = Hd - BAR - bh - 20
        band = pygame.Surface((bw, bh), pygame.SRCALPHA)
        band.fill((14, 12, 22, 236))
        band.fill(team, (0, 0, bw, 3))
        band.fill(team, (0, 0, 8, bh) if side == 0 else (bw - 8, 0, 8, bh))
        screen.blit(band, (x, y))
        ui.text(screen, f"DO LADO {'AZUL' if side == 0 else 'VERMELHO'}", theme.XS, theme.MUTED, (x + 22, y + 14),
                anchor="midleft", shadow=False)
        for k, f in enumerate(rows):
            ry = y + 36 + k * 40
            tag = pygame.Rect(x + 22, ry, 40, 18)
            screen.fill(team, tag)
            ui.text(screen, "CPU" if f.is_cpu else f"P{f.slot}", theme.XS, theme.BONE, tag.center, shadow=False)
            ui.text(screen, f.stats.name.upper(), theme.M, theme.BONE, (x + 74, ry + 9), anchor="midleft")
            power = getattr(getattr(f, "power", None), "name", None) or f.stats.ability_name
            ui.text(screen, "SUPER: " + str(power).upper()[:30], theme.XS, f.stats.color,
                    (x + 74, ry + 30), anchor="midleft", shadow=False)

    def _draw_coin_result(self, screen, ui, pf):
        """O resultado da moeda: a tela escurece e a moeda aparece grande, parada."""
        Wd, Hd = screen.get_size()
        kk = smooth((pf - RESULT) / 6)
        veil = pygame.Surface((Wd, Hd), pygame.SRCALPHA)
        veil.fill((0, 0, 0, round(150 * kk)))
        screen.blit(veil, (0, 0))
        size = round(30 + 40 * kk)
        img = TE.coin_image(0.0, size, face=self.coin)
        cx, cy = Wd // 2, Hd // 2 - 30
        g = TE.glow((150, 110, 40), size * 5)
        screen.blit(g, g.get_rect(center=(cx, cy)), special_flags=pygame.BLEND_RGB_ADD)
        screen.blit(img, img.get_rect(center=(cx, cy)))
        if kk > 0.6:
            word = "CARA!" if self.coin == 0 else "COROA!"
            ui.text(screen, word, theme.L, (250, 206, 84), (cx, cy + size + 30))
            ui.text(screen, f"{team_name(self.coin)} SAI COM A BOLA", theme.S, theme.TEAM_COLORS[self.coin],
                    (cx, cy + size + 66))

    def _draw_winner_third(self, screen, ui, slide):
        Wd, Hd = screen.get_size()
        bw = 520
        x = round(-bw + (40 + bw) * slide)
        y = Hd - BAR - 106
        band = pygame.Surface((bw, 86), pygame.SRCALPHA)
        band.fill((14, 12, 22, 236))
        band.fill(theme.BRASS, (0, 0, bw, 3))
        band.fill(theme.BRASS, (0, 0, 8, 86))
        screen.blit(band, (x, y))
        a, b = self.score
        ui.text(screen, f"CAMPEÃO DO ESTÁDIO SOUL STRIKE  ·  {a} x {b}", theme.XS, theme.MUTED, (x + 22, y + 16),
                anchor="midleft", shadow=False)
        ui.text(screen, team_name(self.winner), theme.M, theme.TEAM_COLORS[self.winner], (x + 22, y + 46),
                anchor="midleft")
        who = ", ".join(f"{'CPU' if f.is_cpu else 'P' + str(f.slot)} {f.stats.name.upper()}"
                        for f in self.team[self.winner])
        ui.text(screen, who[:44], theme.XS, theme.BONE, (x + 22, y + 70), anchor="midleft", shadow=False)

    # ── a capa do jornal ─────────────────────
    def _draw_capa(self, screen, ui):
        t = self.t
        Wd, Hd = screen.get_size()
        flash = max(0.0, 1 - t / 21)
        slide = smooth((t - 27) / 36)
        if self.photo is not None:
            if self.photo.get_size() == (Wd, Hd):
                screen.blit(self.photo, (0, 0))
            else:
                pygame.transform.scale(self.photo, (Wd, Hd), screen)
        else:
            screen.fill((20, 16, 28))
        dim = pygame.Surface((Wd, Hd))
        dim.set_alpha(round(200 * slide))
        screen.blit(dim, (0, 0))
        if slide > 0:
            paper = self.paper(ui)
            rot = pygame.transform.rotozoom(paper, -3 + 2 * slide, 0.5 + 0.42 * slide)
            shadow = pygame.Surface(rot.get_size(), pygame.SRCALPHA)
            shadow.fill((0, 0, 0, 120))
            cx, cy = Wd // 2, Hd // 2 + 4 + round((1 - slide) * 300)
            screen.blit(shadow, shadow.get_rect(center=(cx + 10, cy + 12)))
            screen.blit(rot, rot.get_rect(center=(cx, cy)))
        if flash > 0:
            veil = pygame.Surface((Wd, Hd))
            veil.fill((255, 255, 255))
            veil.set_alpha(round(255 * flash))
            screen.blit(veil, (0, 0))
        screen.fill((0, 0, 0), (0, 0, Wd, BAR))
        screen.fill((0, 0, 0), (0, Hd - BAR, Wd, BAR))
        ui.text(screen, "CAPA DO JORNAL · DEPOIS VEM O RESULTADO", theme.XS, theme.MUTED, (16, BAR // 2),
                anchor="midleft", shadow=False)
        if self.humans() and (self.total // 30) % 4 != 3:
            ui.text(screen, "OK: RESULTADO", theme.XS, theme.FAINT, (Wd - 16, Hd - 9), anchor="midright",
                    shadow=False)

    def paper(self, ui):
        """A primeira página do JORNAL SOUL STRIKE (desenhada uma vez)."""
        if self._paper_img is not None:
            return self._paper_img
        champ, vice = team_name(self.winner), team_name(1 - self.winner)
        paper = pygame.Surface((640, 452))
        paper.fill((238, 232, 214))
        ink, red, gray = (30, 26, 30), (178, 44, 40), (70, 64, 70)
        paper.fill(red, (0, 0, 640, 6))
        ui.text(paper, "JORNAL SOUL STRIKE", theme.L, ink, (320, 34), shadow=False)
        paper.fill(ink, (24, 58, 592, 2))
        ui.text(paper, f"{TC.dateline()} · EDIÇÃO EXTRA · 1 CACO", theme.XS, (90, 84, 90), (320, 70), shadow=False)
        paper.fill(ink, (24, 80, 592, 1))
        ui.text(paper, f"{champ} É CAMPEÃO", theme.M, ink, (320, 104), shadow=False)
        ui.text(paper, "DO ESTÁDIO SOUL STRIKE?!" if self.bad else "DO ESTÁDIO SOUL STRIKE!", theme.M, red,
                (320, 134), shadow=False)
        paper.fill(ink, (22, 158, 404, 229))
        if self.photo is not None:
            paper.blit(pygame.transform.smoothscale(self.photo, (400, 225)), (24, 160))
        else:
            paper.fill((60, 56, 70), (24, 160, 400, 225))
        a, b = self.score[self.winner], self.score[1 - self.winner]
        names = self.names(self.winner).title()
        ui.text(paper, f"{names[:40]} levanta a taça da IARA", theme.XS, gray, (24, 398), anchor="midleft",
                shadow=False)
        ui.text(paper, f"depois de vencer o {vice.title()} por {a} a {b}.", theme.XS, gray, (24, 412),
                anchor="midleft", shadow=False)
        rng = random.Random(5)
        for n in range(17):
            w = rng.randint(120, 180) if n % 6 != 5 else rng.randint(60, 100)
            paper.fill((150, 144, 140), (446, 162 + n * 13, w, 4))
        ui.text(paper, "A IARA:", theme.XS, red, (446, 404), anchor="midleft", shadow=False)
        ui.text(paper, "\"QUE JOGO!\"" if not self.bad else "\"...ERRO 404\"", theme.XS, ink, (446, 420),
                anchor="midleft", shadow=False)
        if self.bad:
            rng = random.Random(13)
            for _ in range(60):
                y = rng.randrange(452)
                paper.fill((120, 60, 160), (rng.randrange(-40, 600), y, rng.randint(30, 200), rng.choice((1, 2))))
        self._paper_img = paper
        return paper


# ── a TV do plantão de Novidades ──────────────────────────────────────
_TV = {}


def draw_tv(screen, assets, rect, t, champs=("aryel", "ninja")):
    """A taça no meio de campo (o vídeo do fim, com os campeões de uniforme) numa TV pequena, como no
    plantão de Novidades. False se os vídeos não estão no jogo."""
    plate = _TV.get("taca")
    if plate is None:
        plate = _TV["taca"] = TE.Plate(plate_dir("taca"))
    if not plate.ok:
        return False
    pf = LIFT + 4 + (t / STEP) % max(1, plate.n - LIFT - 4)
    canvas = _TV.get("canvas")
    if canvas is None:
        canvas = _TV["canvas"] = pygame.Surface(SIZE)
    img = plate.frame(int(pf))
    if img is None:
        return False
    canvas.blit(img, (0, 0))
    cam = plate.cam(int(pf))
    people = []
    for key in champs:
        f = _TV.get(key)
        if f is None:
            f = DC._tv_fighter(assets, key, 0)
            try:
                f.sprites = assets.kit_sprites(key, 0)
            except Exception:
                pass
            _TV[key] = f
        people.append(f)
    spots = champ_spots(len(people))
    for k, (f, foot) in enumerate(zip(people, spots)):
        DC.draw_fighter(canvas, cam, 1.0, f, foot, "frente", "vibra" if k else "comemora", int(pf // 8) % 2, t)
    trophy = _TV.get("trophy")
    if trophy is None:
        trophy = _TV["trophy"] = TC.trophy_img()
    TC.put(canvas, cam, 1.0, trophy, (spots[0][0], spots[0][1] + 2, DC.BODY * 0.92), glow_color=(120, 90, 20))
    pygame.transform.smoothscale(canvas, rect.size, screen.subsurface(rect))
    return True
