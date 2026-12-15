"""O Coliseu das Almas: os vídeos 3D do começo e do fim do duelo (contra a CPU, 1 x 1 e 2 x 2).

ENTRADA, antes do ROUND 1: o drone mergulha por cima da torcida até o meio da arena, a IARA apresenta
o lado azul e o lado vermelho (faixa de TV com o nome e a habilidade) e a câmera sobe até ficar de cima,
como a do jogo; o vídeo some por cima do mapa escolhido (nos outros mapas, com o clarão do portal das
almas) e começa o ROUND 1 de sempre.

FIM, depois do K.O. que decide o duelo: a câmera desce de cima até o campeão no meio da arena, a IARA
anuncia ("Fim de duelo! Vitória de... NOME!"), sai papel picado e a câmera dá a volta no campeão
comemorando, com quem perdeu de joelhos atrás. Depois vem a tela de resultado.

Como a entrada do tênis (tenis_entrada), o Coliseu vem pronto em vídeos (assets/coliseu/, feitos por
tools/gerar_coliseu.py com a arte do mapa Coliseu e a torcida do tênis), sem ninguém na arena. Junto de
cada vídeo vai a câmera de cada quadro (cams.json); o jogo desenha por cima, na hora, os lutadores
escolhidos (com aura, roupa da loja e arma), no lugar e no tamanho certos. Um palco só serve para
todos os mapas, todos os personagens e o 2 x 2.

Regras (opções do duelo na escolha de personagem): ENTRADA e FIM, cada um COMPLETO na primeira partida
dos mesmos lutadores e CURTO na revanche, CURTO sempre ou DESLIGADO; NARRAÇÃO liga a voz da IARA.
ATACAR ou OK avança um plano e START pula tudo. Sem os vídeos no jogo, nada disso acontece."""
import math

import pygame

from . import config, settings, theme
from . import tenis_entrada as TE
from . import tenis_narracao as narr

DIR = config.ASSETS_DIR / "coliseu"
STEP = TE.STEP                      # quadros do jogo por quadro do vídeo
SIZE = TE.SIZE
MAP_KEY = "coliseu"                 # o mapa que é o próprio Coliseu (lá a câmera termina sem clarão)

# ── os vídeos (o gerador usa estes tamanhos) ──
PLATES = {"drone": 105, "apres0": 75, "apres1": 75, "subida": 84, "descida": 80, "volta": 210}
ENTRY_FULL = ("drone", "apres0", "apres1", "subida")
ENTRY_SHORT = ("subida",)
END_FULL = ("descida", "volta")
END_SHORT = ("volta",)
FIRST = {}                          # o primeiro quadro do vídeo em cada plano (por enquanto todos do 0)
SHORT_VOLTA = 90                    # o FIM curto começa a volta daqui (sem a descida)
WORLD_FADE0 = 62                    # na subida, a partir daqui o jogo aparece por baixo
FADE_IN = 14                        # na descida, quadros do jogo em que o jogo vira o vídeo

# ── onde fica cada um (x, y do pé no chão do Coliseu; o gerador mira a câmera nestes pontos) ──
WORLD = (1800, 1200)
SPOTS = {0: (580, 600), 1: (1220, 600)}             # o lado azul (0) e o vermelho (1), de frente um para o outro
PAIR_DY = 70                                        # 2 x 2: um em cima e outro embaixo do lugar do lado
CENTER = (900, 600)                                 # o campeão, no meio da arena
CHAMP_DX = 55                                       # 2 x 2: os dois campeões lado a lado
LOSER_SPOTS = ((700, 380), (590, 470))              # quem perdeu, de joelhos atrás (do lado de onde a volta termina)
SCALE = 1.5                                         # os lutadores no Coliseu: 1,5 vez o tamanho do mapa
BODY = 68 * SCALE

# a regra (settings "duelo_entrada" e "duelo_fim")
MODES = ("completa", "curta", "desligada")
LABELS = {"completa": "COMPLETA", "curta": "CURTA", "desligada": "DESLIGADA"}
END_LABELS = {"completa": "COMPLETO", "curta": "CURTO", "desligada": "DESLIGADO"}
VOICE_LABELS = narr.LABELS

# a voz (falas em assets/sounds/narracao, geradas por tools/gerar_narracao.py)
VOICE_SPEED = {"apres0": 2 / 3, "apres1": 2 / 3}
HOLD_SHOTS = ("drone", "apres0", "apres1", "descida", "volta")
HOLD_MAX = 360
NEXT_GAP = 10
BAR = 44


def plate_dir(name):
    return DIR / name


def needed(kind, short):
    if kind == "entrada":
        return ENTRY_SHORT if short else ENTRY_FULL
    return END_SHORT if short else END_FULL


def available(kind, short=False):
    """Os vídeos deste trecho estão no jogo (e este computador abre WebP)?"""
    plates = [TE.Plate(plate_dir(name)) for name in needed(kind, short)]
    if not all(p.ok for p in plates):
        return False
    first = TE.frame_path(plates[0].folder, 0)
    if first not in TE._DECODES:
        TE._DECODES[first] = TE.load_frame(first) is not None
    return TE._DECODES[first]


def is_duel(session):
    """Os duelos que ganham o Coliseu: contra a CPU, 1 x 1 local e 2 x 2 (fora treino e campanha)."""
    return session is not None and getattr(session, "mode", None) in ("cpu", "duel", "duel2")


def voice_on():
    return bool(settings.get("duelo_narracao")) and bool(narr.clips())


def smooth(t):
    return TE.smooth(t)


def side_spots(side, n):
    """Onde ficam os `n` lutadores do lado `side` na entrada."""
    x, y = SPOTS[side]
    if n <= 1:
        return [(x, y)]
    return [(x, y + (2 * k - 1) * PAIR_DY) for k in range(n)]


def champ_spots(n):
    x, y = CENTER
    if n <= 1:
        return [CENTER]
    return [(x + (2 * k - 1) * CHAMP_DX, y + (k * 10)) for k in range(n)]


# ═══════════════════════════════════════════════════════════════════════
#  o show (a entrada ou o fim)
# ═══════════════════════════════════════════════════════════════════════
class Show:
    """Os planos de um trecho, um atrás do outro. A partida (matches.BattleMatch) chama update() a cada
    quadro e draw() no lugar do jogo; no fim ela chama match.end_show()."""

    def __init__(self, match, kind, short=False, winner=None, rematch=False, voz=None):
        self.m = match
        self.kind = kind                # "entrada" ou "fim"
        self.short = short
        self.rematch = rematch
        self.winner = winner            # o lado que ganhou (fim)
        self.voz = voz if voz is not None and voz.on else None
        self.speed = dict(VOICE_SPEED) if self.voz else {}
        self.shots = list(needed(kind, short))
        self.plates = {name: TE.Plate(plate_dir(name)) for name in self.shots}
        self.first = {"volta": SHORT_VOLTA} if (kind == "fim" and short) else {}
        self.i = 0
        self.t = 0
        self.held = 0
        self.total = 0
        self.last_next = -NEXT_GAP
        self.started = False
        self.done = False
        self.buzzed = set()
        self.portal = match.arena.cfg.key != MAP_KEY        # fora do Coliseu: o clarão do portal das almas
        sides = match.sides()
        self.sides = sides
        self.team = [list(match.members(s)) for s in sides]

    # ── estado ───────────────────────────────
    @property
    def shot(self):
        return self.shots[self.i] if self.i < len(self.shots) else None

    @property
    def pf(self):
        shot = self.shot
        return self.first.get(shot, 0) + self.t / STEP * self.speed.get(shot, 1)

    def length(self, shot):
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

    def side_name(self, side):
        return " E ".join(f.stats.name.upper() for f in self.team[side])

    # ── controle ─────────────────────────────
    def next_shot(self):
        if self.total - self.last_next < NEXT_GAP:
            return
        self.last_next = self.total
        if self.voz:
            self.voz.stop()
        self._go(self.i + 1)

    def skip(self):
        if self.voz:
            self.voz.stop()
        self.finish(skipped=True)

    def _go(self, i):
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
        if self.t >= self.length(shot):
            if shot in HOLD_SHOTS and self.voz and self.voz.busy() and self.held < HOLD_MAX:
                self.held += 1          # a IARA ainda fala: o último quadro fica na tela
                self.t = self.length(shot)
                return
            self._go(self.i + 1)

    def _phone(self):
        from .net.remote import hub
        hub.set_phase("story", active=[f.slot for f in self.humans()],
                      banner="ENTRANDO NA ARENA" if self.kind == "entrada" else "FIM DE DUELO")

    def _enter(self):
        a = self.m.assets
        shot = self.shot
        if shot in ("drone", "apres0", "apres1", "subida", "descida", "volta"):
            TE.set_ambience(a, "ambiente_estadio")
        if shot == "subida":
            a.music(type(self.m).music)
            TE.set_ambience(a, "ambiente_estadio")     # a música zera o som de fundo: a torcida segue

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
                voz.say(["coliseu"], narr.LINES["coliseu"][1], after=lambda: a.play("torcida", 0.7))
            elif not voz and at(60):
                a.play("torcida", 0.55)
        elif shot in ("apres0", "apres1"):
            side = int(shot[-1])
            team = self.team[side]
            bad = any(_corrupted(f) for f in team)

            def cheer():
                a.play("vaia" if bad else "torcida", 0.5)
                for f in team:
                    a.play(f"comemora_{f.stats.key}", 0.6 / len(team))
            if voz and at(2):
                parts = ["lado_azul" if side == 0 else "lado_vermelho", narr.NAME_GAP]
                for k, f in enumerate(team):
                    if k:
                        parts.append(0.15)
                    parts.append(narr.name_id(f.stats.key))
                line = f"{narr.LINES['lado_azul' if side == 0 else 'lado_vermelho'][1]} {self.side_name(side)}!"
                voz.say(parts, line + (" (a torcida vaia)" if bad else ""), after=cheer)
            if at(4):
                if not voz:
                    cheer()
                for f in team:
                    if not f.is_cpu and f.slot and f.slot not in self.buzzed:
                        self.buzzed.add(f.slot)
                        from .net.remote import hub
                        hub.buzz(f.slot, "call", force=True)
        elif shot == "subida":
            if voz and at(4):
                if self.rematch and self.short:
                    voz.say(["revanche", 0.3, "que_venca"], f"{narr.LINES['revanche'][1]} "
                                                            f"{narr.LINES['que_venca'][1]}")
                else:
                    voz.say(["que_venca"], narr.LINES["que_venca"][1])
            if self.portal and at(WORLD_FADE0 + 6):
                a.play("magia", 0.5)
        elif shot in ("descida", "volta"):
            first = shot == self.shots[0]
            if first and at(self.first.get(shot, 0) + 3):
                a.play("canhao_confete", 0.6)
                a.play("torcida", 0.6)
                if voz:
                    self._announce()
            if shot == "volta" and not first and at(30) and voz:
                self._applause()
            elif shot == "volta" and first and self.short and at(SHORT_VOLTA + 60) and voz:
                self._applause()

    def _announce(self):
        team = self.team[self.winner]
        parts = ["fim_duelo", narr.SHORT_GAP, "vitoria_de", narr.NAME_GAP]
        if len(team) > 1:
            parts.append("time_azul" if self.winner == 0 else "time_vermelho")
            name = f"TIME {theme.TEAM_NAMES[self.winner]}"
        else:
            parts.append(narr.name_id(team[0].stats.key))
            name = team[0].stats.name.upper()
        self.voz.say(parts, f"{narr.LINES['fim_duelo'][1]} {narr.LINES['vitoria_de'][1]} {name}!",
                     after=lambda: self.m.assets.play("torcida", 0.6))

    def _applause(self):
        team = self.team[self.winner]
        parts = ["palmas", narr.NAME_GAP]
        for k, f in enumerate(team):
            if k:
                parts.append(0.15)
            parts.append(narr.name_id(f.stats.key))
        self.voz.say(parts, f"{narr.LINES['palmas'][1]} {self.side_name(self.winner)}!",
                     after=lambda: self.m.assets.play("torcida", 0.5))

    # ── quem aparece ─────────────────────────
    def actors(self, shot, pf, cam):
        """[(lutador, (x, y) do pé, direção, pose, índice, mostrar arma)] neste quadro do vídeo."""
        out = []
        if self.kind == "entrada":
            presenting = int(shot[-1]) if shot in ("apres0", "apres1") else None
            for side, team in enumerate(self.team):
                spots = side_spots(side, len(team))
                for k, (f, foot) in enumerate(zip(team, spots)):
                    if presenting == side:
                        out.append((f, foot, "frente", "vibra", int(pf // 8 + k) % 2, False))
                    else:
                        move = (1, 0) if side == 0 else (-1, 0)
                        out.append((f, foot, TE.sprite_dir(cam, move), "parado", int(pf // 20 + k) % 2, True))
            return out
        champs = self.team[self.winner]
        for k, (f, foot) in enumerate(zip(champs, champ_spots(len(champs)))):
            cheer = ("vibra", int(pf // 8 + k) % 2) if (int(pf) // 45) % 2 == 0 else ("comemora", int(pf // 10 + k) % 2)
            out.append((f, foot, "frente", cheer[0], cheer[1], False))
        losers = [f for s, team in enumerate(self.team) if s != self.winner for f in team]
        for k, f in enumerate(losers[:len(LOSER_SPOTS)]):
            to_champ = (CENTER[0] - LOSER_SPOTS[k][0], CENTER[1] - LOSER_SPOTS[k][1])
            out.append((f, LOSER_SPOTS[k], TE.sprite_dir(cam, to_champ), "joelhos", int(pf // 30) % 2, False))
        return out

    # ── desenho ──────────────────────────────
    def draw(self, screen, ui):
        shot = self.shot
        if shot is None:
            return
        if shot == self.shots[0] and self.kind == "fim" and not self.short and self.t < FADE_IN:
            self.m.draw_match(screen, ui)                   # a câmera do jogo vira o vídeo
            top = pygame.Surface(screen.get_size())
            self.draw_plate(top)
            top.set_alpha(round(255 * smooth(self.t / FADE_IN)))
            screen.blit(top, (0, 0))
        else:
            self.draw_plate(screen)
        self.draw_overlay(screen, ui)

    def draw_plate(self, screen):
        shot = self.shot
        plate = self.plates[shot]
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
        if self.speed.get(shot, 1) < 1 and frac > 0.05 and i + 1 < plate.n:
            nxt = plate.frame(i + 1)
            if nxt is not None and nxt.get_size() == screen.get_size():
                nxt.set_alpha(round(frac * 255))
                screen.blit(nxt, (0, 0))
                nxt.set_alpha(None)
        cam = plate.cam(i)
        k = screen.get_width() / cam.w
        actors = self.actors(shot, pf, cam)
        actors.sort(key=lambda a: -cam.depth((a[1][0], a[1][1], 0)))
        for f, foot, direction, kind, index, armed in actors:
            draw_fighter(screen, cam, k, f, foot, direction, kind, index, self.total, armed=armed,
                         aura=shot in ("apres0", "apres1") and kind == "vibra")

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
            corner = "COLISEU DAS ALMAS · AO VIVO"
            speaker, line = "IARA", "SENHORAS E SENHORES... BEM-VINDOS AO COLISEU DAS ALMAS!"
            self._draw_title(screen, ui, pf)
        elif shot in ("apres0", "apres1"):
            side = int(shot[-1])
            speaker = "IARA"
            line = f"DO LADO {'AZUL' if side == 0 else 'VERMELHO'}... {self.side_name(side)}!"
            self._draw_lower_third(screen, ui, side, smooth(pf / 12))
        elif shot == "subida" and pf < 30:
            speaker, line = "IARA", "QUE VENÇA O MELHOR!"
        elif shot in ("descida", "volta"):
            corner = "COLISEU DAS ALMAS · FIM DE DUELO"
            start = 30 if (shot == "descida" or self.short) else 0
            if shot == "volta" or pf >= start:
                k = smooth(((pf - start) if shot == "descida" else (pf - self.first.get(shot, 0) + 30)) / 12)
                self._draw_winner_third(screen, ui, k)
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
        """O fim da subida: o vídeo some por cima do jogo (fora do Coliseu, num clarão)."""
        if self.shot != "subida":
            return
        k = self.world_alpha()
        alpha = 1.0 - k
        if alpha > 0.01:
            top = pygame.Surface(screen.get_size())
            self.draw_plate(top)
            top.set_alpha(round(255 * alpha))
            screen.blit(top, (0, 0))
        if self.portal:
            flash = max(0.0, 1.0 - abs(k - 0.45) / 0.35)
            if flash > 0.01:
                W, H = screen.get_size()
                g = TE.glow((round(200 * flash), round(150 * flash), round(255 * flash)), max(W, H) * 2)
                screen.blit(g, g.get_rect(center=(W // 2, H // 2)), special_flags=pygame.BLEND_RGB_ADD)
                veil = pygame.Surface((W, H))
                veil.fill((236, 226, 255))
                veil.set_alpha(round(200 * flash))
                screen.blit(veil, (0, 0))
        self.draw_overlay(screen, ui)

    def _draw_title(self, screen, ui, pf):
        a = min(1.0, pf / 15, max(0.0, (90 - pf) / 15))
        if a <= 0.02:
            return
        W = screen.get_width()
        img = ui.assets.text("COLISEU DAS ALMAS", theme.L, (250, 246, 236)) if hasattr(ui, "assets") else None
        if img is None:
            return
        img.set_alpha(round(255 * a))
        screen.blit(img, img.get_rect(midtop=(W // 2, BAR + 24)))
        sub = ui.assets.text("DUELO", theme.XS, theme.BRASS)
        sub.set_alpha(round(255 * a))
        screen.blit(sub, sub.get_rect(midtop=(W // 2, BAR + 10)))

    def _draw_lower_third(self, screen, ui, side, slide):
        """A faixa de TV da apresentação: P1/CPU, o nome e a habilidade (entra pelo lado do time)."""
        W, H = screen.get_size()
        team = theme.TEAM_COLORS[side]
        bw = 500
        x = round(-bw + (40 + bw) * slide) if side == 0 else round(W - (40 + bw) * slide)
        rows = self.team[side]
        bh = 34 + 40 * len(rows)
        y = H - BAR - bh - 20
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
            ui.text(screen, "HABILIDADE: " + f.stats.ability_name.upper()[:30], theme.XS, f.stats.color,
                    (x + 74, ry + 30), anchor="midleft", shadow=False)

    def _draw_winner_third(self, screen, ui, slide):
        W, H = screen.get_size()
        m = self.m
        champ = self.sides[self.winner]
        bw = 500
        x = round(-bw + (40 + bw) * slide)
        y = H - BAR - 106
        band = pygame.Surface((bw, 86), pygame.SRCALPHA)
        band.fill((14, 12, 22, 236))
        band.fill(theme.BRASS, (0, 0, bw, 3))
        band.fill(theme.BRASS, (0, 0, 8, 86))
        screen.blit(band, (x, y))
        a, b = self.sides
        score = f"{m.wins[a]} x {m.wins[b]}"
        ui.text(screen, f"VENCEU O DUELO  ·  {score}", theme.XS, theme.MUTED, (x + 22, y + 16), anchor="midleft",
                shadow=False)
        name = self.side_name(self.winner) if len(self.team[self.winner]) == 1 else m.side_name(champ)
        ui.text(screen, name, theme.M, theme.BRASS, (x + 22, y + 46), anchor="midleft")
        who = ", ".join(("CPU" if f.is_cpu else f"P{f.slot}") for f in self.team[self.winner])
        ui.text(screen, who, theme.XS, theme.BONE, (x + 22, y + 70), anchor="midleft", shadow=False)


def _corrupted(f):
    return f.aura is not None or f.stats.key.endswith("corrompido")


# ── os lutadores por cima do vídeo ────────────────────────────────────
def fighter_image(f, direction, kind, index, tick, armed=False):
    """O lutador do jeito do jogo (aura, roupa da loja e, parado, a arma na mão), no tamanho do mapa:
    (imagem, ponto do pé dentro dela)."""
    canvas, base = TE.actor_image(f, direction, kind, index, tick, racket=False)
    if not armed or direction == "costas":
        return canvas, base
    from . import weapon_art
    art = f.weapon_art_name() if hasattr(f, "weapon_art_name") else None
    if art is None:
        return canvas, base
    s = f.draw_scale
    spot = f.sprites.hand(direction, kind, index) if hasattr(f.sprites, "hand") else None
    if spot is None:
        side = {"direita": 1, "esquerda": -1}.get(direction, 1)
        hand = (base[0] + 10 * side * s, base[1] - 24 * s)
    else:
        hand = (base[0] + spot[0] * s, base[1] + spot[1] * s)
    facing = weapon_art.DIRECTION_VECTORS.get(direction, (1.0, 0.0))
    try:
        weapon_art.draw_weapon(canvas, art, hand, direction, facing)
    except Exception:               # arma sem arte de mão: o lutador sem a arma
        pass
    return canvas, base


def draw_fighter(screen, cam, k, f, foot, direction, kind, index, tick, armed=False, aura=False):
    """Um lutador no vídeo: projeta o pé, escala pela distância e desenha com sombra."""
    x, y = foot
    p = cam.project((x, y, 0.0))
    if p is None:
        return
    px = cam.scale_at(p[2]) * k * SCALE
    if px * 68 > screen.get_height() * 3:
        return
    sx, sy = p[0] * k, p[1] * k
    pts = []
    for i in range(12):
        a = i * math.pi / 6
        q = cam.project((x + math.cos(a) * 26, y + math.sin(a) * 14, 0.0))
        if q is None:
            pts = []
            break
        pts.append((q[0] * k, q[1] * k))
    if len(pts) >= 3:
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        box = pygame.Rect(int(min(xs)) - 1, int(min(ys)) - 1, int(max(xs) - min(xs)) + 3, int(max(ys) - min(ys)) + 3)
        if 0 < box.w < 2000 and 0 < box.h < 2000:
            sh = pygame.Surface(box.size, pygame.SRCALPHA)
            pygame.draw.polygon(sh, (8, 6, 12, 110), [(q[0] - box.x, q[1] - box.y) for q in pts])
            if getattr(f, "ring_color", None):
                pygame.draw.polygon(sh, (*f.ring_color, 200), [(q[0] - box.x, q[1] - box.y) for q in pts], 2)
            screen.blit(sh, box)
    if aura:
        color = tuple(round(c * 0.5) for c in f.stats.color)
        size = max(8, round(68 * 2.2 * px))
        g = TE.glow(color, min(size, 900))
        screen.blit(g, g.get_rect(center=(round(sx), round(sy - 68 * 0.55 * px))), special_flags=pygame.BLEND_RGB_ADD)
    img, base = fighter_image(f, direction, kind, index, tick, armed)
    w, h = max(1, round(img.get_width() * px)), max(1, round(img.get_height() * px))
    img = pygame.transform.scale(img, (w, h))
    rect = img.get_rect(topleft=(round(sx - base[0] * px), round(sy - base[1] * px)))
    screen.blit(img, rect)


# ── a TV do plantão de Novidades ──────────────────────────────────────
_TV = {}


def _tv_fighter(assets, key, side):
    """Um lutador só para desenhar (sem partida): os sprites de sempre, sem arma."""
    from types import SimpleNamespace
    from .data import CHARACTERS
    stats = next((c for c in CHARACTERS if c.key == key), None)
    return SimpleNamespace(sprites=assets.sprites[key], draw_scale=1.0, aura=None, skin=None, uniform=False,
                           ring_color=theme.TEAM_COLORS[side], stats=stats, side=side)


def draw_tv(screen, assets, rect, t, champ="aryel", loser="ninja"):
    """A volta no campeão (o vídeo do fim, com o campeão e quem perdeu de joelhos) numa TV pequena, como no
    plantão de Novidades. False se os vídeos não estão no jogo."""
    plate = _TV.get("volta")
    if plate is None:
        plate = _TV["volta"] = TE.Plate(plate_dir("volta"))
    if not plate.ok:
        return False
    pf = (t / STEP) % plate.n
    canvas = _TV.get("canvas")
    if canvas is None:
        canvas = _TV["canvas"] = pygame.Surface(SIZE)
    img = plate.frame(int(pf))
    if img is None:
        return False
    canvas.blit(img, (0, 0))
    cam = plate.cam(int(pf))
    people = []
    for key, side in ((champ, 0), (loser, 1)):
        f = _TV.get((key, side))
        if f is None:
            f = _TV[(key, side)] = _tv_fighter(assets, key, side)
        people.append(f)
    a, b = people
    to_champ = (CENTER[0] - LOSER_SPOTS[0][0], CENTER[1] - LOSER_SPOTS[0][1])
    actors = [(a, CENTER, "frente", "vibra", int(pf // 8) % 2), (b, LOSER_SPOTS[0], TE.sprite_dir(cam, to_champ),
                                                                 "joelhos", 0)]
    actors.sort(key=lambda x: -cam.depth((x[1][0], x[1][1], 0)))
    for f, foot, direction, kind, index in actors:
        draw_fighter(canvas, cam, 1.0, f, foot, direction, kind, index, t)
    pygame.transform.smoothscale(canvas, rect.size, screen.subsurface(rect))
    return True
