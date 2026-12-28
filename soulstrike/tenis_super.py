"""Os SUPERs do tênis (etapa 4 do plano, v1.69): um por personagem, a raquete em fogo e o rali quente.

A barra de SUPER (embaixo do nome, no placar da TV) enche com golpe perfeito, winner e ace: uns 2
games para encher. Cheia, o botão SUPER liga o poder (RB no controle, Q ou U no teclado, o botão
pequeno em cima do losango do celular). Cada SUPER tem um jeito de funcionar:

- "golpe": fica armado (a raquete brilha) e sai no próximo golpe de quem usou;
- "tempo": vale alguns segundos, contados só com a bola em jogo;
- "auto": fica armado e dispara sozinho na hora certa (SOMBRA, GANCHO e SMASH VOADOR);
- "saque": fica armado até o próximo saque de quem usou (SAQUE DO FIM).

Todo SUPER tem um contra (a tabela do plano): o outro lado sempre tem o que fazer. A CPU usa também.

Além dos SUPERs, o caos do tênis tem a RAQUETE EM FOGO (3 pontos seguidos: a bola sai mais rápida até
perder um ponto) e o RALI QUENTE (do 10º golpe do ponto em diante a bola vai acelerando). A opção
TÊNIS LIMPO, nas regras, desliga os três.

Aqui ficam a tabela (nome, texto, contra, cor e tempo de cada um) e o Caos, que a partida
(tenis.TennisMatch) chama nos momentos certos: no golpe, na bola saindo, no quique, no ponto e a cada
quadro. O desenho do que é do caos (muro, gelo, laser, fumaça, bola falsa, corrente, recorte do SUPER
e a barra do placar) também fica aqui.
"""
import math
import random
from dataclasses import dataclass

import pygame

from . import config, rumble, theme
from .entities import Particle


def _T():
    """O módulo do tênis (importado na hora: ele importa este aqui)."""
    from . import tenis
    return tenis


@dataclass(frozen=True)
class TennisSuper:
    effect: str          # o que a partida faz (corte, laser, canhao...)
    name: str
    desc: str
    counter: str         # o contra (aparece no cartão da escolha e nas Novidades)
    mode: str            # golpe | tempo | auto | saque
    color: tuple
    seconds: float = 0.0
    sound: str = "ability"

    @property
    def frames(self):
        return round(self.seconds * config.FPS)


SUPERS = {
    "guerreiro": TennisSuper("corte", "CORTE DE ESPADA", "A bola sai cortada, rente ao chão, e foge para o lado "
                             "aberto no quique.", "Pegue de voleio, antes do quique.", "golpe", (150, 200, 255),
                             sound="golpe"),
    "atirador": TennisSuper("laser", "MIRA LASER", "Um laser marca o canto mais longe e o próximo golpe vai nele, "
                            "na força máxima.", "O laser aparece para os dois: corra para o canto.", "golpe",
                            (255, 70, 70), sound="laser"),
    "tanque": TennisSuper("canhao", "CANHÃO", "Bola pesada: empurra para trás quem rebate e a volta sai fraca.",
                          "Mergulhe nela: o mergulho anula o peso.", "golpe", (170, 170, 186), sound="tiro_forte"),
    "ninja": TennisSuper("sombra", "SOMBRA", "Some e reaparece onde a bola vai quicar do lado dele, já no tempo.",
                         "Chapada no corpo: não dá tempo de sumir.", "auto", (150, 130, 210), sound="teletransporte"),
    "velocista": TennisSuper("arrancada", "ARRANCADA", "4 segundos de turbo: chega em qualquer bola.",
                             "Balão alto e fundo.", "tempo", (255, 220, 90), 4, sound="dash"),
    "aryel": TennisSuper("grau", "GRAU NA LINHA", "No quique a bola dá um grau e muda de lado.",
                         "Voleio: pegue antes do quique.", "golpe", (255, 150, 60), sound="vento"),
    "fantasma": TennisSuper("fantasma", "BOLA FANTASMA", "A bola some no meio do caminho.",
                            "A sombra e o X continuam aparecendo.", "golpe", (210, 236, 255), sound="magia"),
    "tita": TennisSuper("gigante", "GIGANTE", "6 segundos gigante: alcance dobrado e a rede fechada.",
                        "Balão por cima ou bola no corpo.", "tempo", (120, 220, 140), 6, sound="passo_pesado"),
    "pirata": TennisSuper("gancho", "GANCHO", "Uma vez: o gancho puxa a bola que passou longe.",
                          "Balão: o gancho não pega bola alta.", "auto", (210, 176, 120), sound="grampo"),
    "geada": TennisSuper("gelo", "CHÃO CONGELADO", "5 segundos: o lado do adversário vira gelo e ele escorrega.",
                         "Ande devagar e fique no meio.", "tempo", (150, 222, 255), 5, sound="gelo"),
    "aryel_corrompido": TennisSuper("bomba", "BOMBA SOMBRIA", "A bola explode no quique e a fumaça esconde a "
                                    "marca.", "Voleio, antes de explodir.", "golpe", (170, 70, 220),
                                    sound="magia"),
    "faisca": TennisSuper("zigue", "ZIGUE-ZAGUE", "A bola faz zigue-zague no ar até quicar.",
                          "Espere o quique: no chão ela volta ao normal.", "golpe", (255, 240, 120),
                          sound="eletrico"),
    "trovao": TennisSuper("eletrica", "BOLA ELÉTRICA", "Quem pega de voleio toma choque e trava meio segundo.",
                          "Deixe quicar: o quique descarrega.", "golpe", (120, 200, 255), sound="eletrico"),
    "ginga": TennisSuper("caneta", "CANETA", "O X da marca aparece do lado errado por meio segundo.",
                         "Olhe a sombra da bola, não o X.", "golpe", (120, 255, 160), sound="assobio"),
    "matador": TennisSuper("faro", "FARO DE PONTO", "O próximo golpe vai sozinho para o lugar mais longe do "
                           "adversário.", "Fique no meio da quadra.", "golpe", (255, 96, 96), sound="ability"),
    "cauanzera": TennisSuper("voador", "SMASH VOADOR", "Pula e crava a próxima bola alta, em câmera lenta.",
                             "Bola baixa e rápida.", "auto", (255, 204, 70), sound="cravada"),
    "albeguinio": TennisSuper("hack", "HACK", "5 segundos: o adversário fica sem o X e sem o ímã.",
                              "Jogue no meio e siga a sombra.", "tempo", (90, 255, 120), 5, sound="teclado"),
    "borba": TennisSuper("exo", "EXO", "6 segundos de exoesqueleto: golpe mais forte e levanta na hora do "
                         "mergulho.", "Curtinha: a armadura é lenta para a frente.", "tempo", (196, 206, 218), 6,
                         sound="vapor"),
    "paredao": TennisSuper("parede", "PAREDÃO NA REDE", "5 segundos: um muro no meio da rede devolve toda bola "
                           "que passa perto.", "Balão por cima ou cruzada no canto.", "tempo", (230, 140, 90), 5,
                           sound="barrier"),
    "borba_corrompido": TennisSuper("overclock", "OVERCLOCK", "6 segundos: o golpe sai com o dobro da força, mas "
                                    "1 em 3 vai fora.", "Aguente o rali: ele erra sozinho.", "tempo",
                                    (255, 80, 40), 6, sound="plasma"),
    "albeguinio_corrompido": TennisSuper("virus", "VÍRUS", "A bola vira duas e só uma é de verdade.",
                                         "A de verdade tem sombra; a falsa some no quique.", "golpe",
                                         (196, 96, 255), sound="magia"),
    "cauanzera_corrompido": TennisSuper("fim", "SAQUE DO FIM", "No saque a bola some e reaparece já quicando "
                                        "na caixa.", "Só vale no saque: no rali é tênis normal.", "saque",
                                        (200, 50, 70), sound="teletransporte"),
    "mariao": TennisSuper("hipnose", "HIPNOSE", "4 segundos: o adversário corre com o controle invertido.",
                          "Pense ao contrário: mexa para o outro lado.", "tempo", (190, 120, 255), 4, sound="magia"),
}
DEFAULT = SUPERS["guerreiro"]


def of(key):
    return SUPERS.get(key, DEFAULT)


# a barra: golpe perfeito, winner e ace enchem (mais ou menos 2 games para encher)
GAIN_PERFECT = 0.05
GAIN_WINNER = 0.12
GAIN_ACE = 0.14
GAIN_WON = 0.04
GAIN_LOST = 0.03                # quem perde o ponto ganha um pouquinho (para virar o jogo)
# raquete em fogo e rali quente
FIRE_STREAK = 3                 # pontos seguidos para a raquete pegar fogo
FIRE_SPEED = 1.12
HOT_STEP = 0.03                 # do 10º golpe em diante, cada golpe sai 3% mais rápido...
HOT_MAX = 1.3                   # ...até 30%
# a CPU: chance por quadro de usar com a barra cheia (quando o SUPER serve para a jogada)
CPU_USE = {"facil": 0.006, "normal": 0.012, "dificil": 0.025}
CUTIN = 76                      # quadros do recorte do SUPER na tela
SHADOW_FRAMES = 20              # SOMBRA: some esse tanto e reaparece no ponto de bater
HOOK = 150                      # GANCHO: alcança tanto além da raquete
FLY_FRAMES = 28                 # SMASH VOADOR: o pulo
FLY_H = 70
FLY_Z = 80                      # bola a partir dessa altura é "bola alta" para o smash voador
ICE_GRIP = 0.12                 # no gelo a velocidade muda devagar (escorrega)
EXO_FORWARD = 0.55              # o EXO anda devagar para a frente
GIANT_REACH = 70
GIANT_TOP = 60
SPRINT_REACH = 10
WALL_HALF = 130                 # PAREDÃO: o muro cobre a rede tanto para cada lado do meio
WALL_H = 200                    # e tem essa altura: pega o golpe normal (cruza a rede a uns 160); balão passa
WALL_X = 16                     # o muro fica tanto para dentro do lado dele
CANETA_FRAMES = 30
ZIG_AMP = 46
ZIG_PERIOD = 26
SHOCK = 30                      # BOLA ELÉTRICA: quadros travado
BOMB_BLIND = 22                 # BOMBA SOMBRIA: quadros sem enxergar a bola depois da explosão
SMOKE_LIFE = 80
NEVER = 10 ** 9


def mirror_y(y):
    """O outro lado da quadra (a CANETA e o VÍRUS): perto do meio, empurra para longe."""
    T = _T().TCourt
    if abs(y - T.MID_Y) < 90:
        return T.MID_Y + (140 if y < T.MID_Y else -140)
    return 2 * T.MID_Y - y


class Caos:
    """Os SUPERs, a raquete em fogo e o rali quente de uma partida de tênis."""

    def __init__(self, match, on=True):
        self.m = match
        self.on = on
        self.ball = {}              # efeitos da bola em jogo: corte, canhao, grau, fantasma, zigue, bomba...
        self.blind = [0, 0]         # até que quadro cada lado não enxerga a bola (sem X e sem ímã)
        self.fake = None            # CANETA: {"side", "until"}
        self.decoy = None           # VÍRUS: a bola falsa
        self.laser = None           # MIRA LASER: (lado de quem mira, x, y)
        self.smoke = []             # BOMBA SOMBRIA: nuvens [x, y, idade]
        self.chain = None           # GANCHO: [quem, x, y, quadros]
        self.cutin = None           # [quem, idade]: o recorte do SUPER na tela
        self.streak = [None, 0]     # quem ganhou os últimos pontos seguidos
        self.hot_shown = False
        self.last_kind = None       # golpe da bola em jogo (o gancho não pega balão)
        self.uses = 0
        self._ice = {}
        for f in match.fighters:
            f.t_super = 0.0             # a barra (0 a 1)
            f.t_power = of(f.stats.key)
            f.t_sup = 0                 # tempo: quadros que faltam; golpe, auto e saque: 1 = armado
            f.t_fire = False            # raquete em fogo
            f.t_shadow = 0              # SOMBRA: quadros sumido
            f.t_shadow_at = (f.x, f.y)
            f.t_fly = 0                 # SMASH VOADOR: quadros no ar
            f.t_v0 = (0.0, 0.0)         # velocidade do quadro anterior (o gelo)
            f.t_supers = 0

    # ── consultas ────────────────────────────
    def on_for(self, f, effect=None):
        """`f` está com o SUPER ligado (ou armado)? Com `effect`, só se for esse."""
        return self.on and f.t_sup > 0 and (effect is None or f.t_power.effect == effect)

    def foe(self, f):
        return self.m.side_player(1 - f.side)

    def hacked(self, f):
        return self.on_for(self.foe(f), "hack")

    def iced(self, f):
        return self.on_for(self.foe(f), "gelo")

    def ready(self, f):
        return self.on and f.t_super >= 1.0 and f.t_sup <= 0

    def heat(self):
        """Rali quente: quanto mais rápido sai o próximo golpe (1 = normal)."""
        hot = _T().estadio.HOT_RALLY
        if not self.on or self.m.rally < hot:
            return 1.0
        return min(HOT_MAX, 1 + HOT_STEP * (self.m.rally - hot + 1))

    def is_blind(self, side):
        return self.on and self.m.frame < self.blind[side]

    def reach_bonus(self, f):
        if not self.on or f.t_sup <= 0:
            return 0
        e = f.t_power.effect
        return GIANT_REACH if e == "gigante" else SPRINT_REACH if e == "arrancada" else 0

    def top_bonus(self, f):
        return GIANT_TOP if self.on_for(f, "gigante") else 0

    def assist(self, f, a):
        """HACK: o adversário fica sem o ímã."""
        if self.on and a.magnet > 0 and self.hacked(f):
            from dataclasses import replace
            return replace(a, magnet=0.0)
        return a

    def spot(self, f, spot):
        """Para onde o ímã (e a CPU) acham que é para ir: nada sem enxergar a bola, o lado errado na
        CANETA e, no VÍRUS, a bola falsa para a CPU enganada (a pessoa fica sem o ímã)."""
        if not self.on or spot is None:
            return spot
        m = self.m
        if m.frame < self.blind[f.side]:
            return None
        d = self.decoy
        if d is not None and d["side"] == f.side:
            if not f.is_cpu:
                return None
            if f.side in d["fooled"] and d["spot"] is not None:
                return d["spot"]
        fake = self.fake
        if fake is not None and fake["side"] == f.side and m.frame < fake["until"]:
            return spot[0], mirror_y(spot[1])
        return spot

    def mark_at(self):
        """Onde desenhar o X (ou None): some sem enxergar a bola, no HACK e no SAQUE DO FIM; na CANETA
        aparece do lado errado."""
        m = self.m
        if m.mark is None:
            return None
        if not self.on:
            return m.mark
        side = m.target
        if side is not None:
            if m.frame < self.blind[side] or self.hacked(m.side_player(side)):
                return None
            fake = self.fake
            if fake is not None and fake["side"] == side and m.frame < fake["until"]:
                return m.mark[0], mirror_y(m.mark[1])
        return m.mark

    def cpu_timing(self, me):
        """A CPU erra mais o tempo hackeada ou contra a bola fantasma."""
        k = 1.0
        if self.on and self.hacked(me):
            k *= 2.0
        if self.on and "fantasma" in self.ball:
            k *= 1.6
        return k

    def cpu(self, me, ai):
        """A CPU usa o SUPER com a barra cheia, quando a jogada pede (e não na hora exata, para não
        parecer robô)."""
        m = self.m
        if not self.ready(me) or ai.rng.random() > CPU_USE.get(ai.difficulty, CPU_USE["normal"]):
            return False
        mode = me.t_power.mode
        if mode == "saque":
            ok = m.state == "saque" and m.server is me
        elif mode == "golpe":
            ok = m.state == "rali" and m.target == me.side and m.ideal is not None and not m.dead
        else:
            ok = m.state == "rali" and not m.dead
        return self.use(me) if ok else False

    def pad(self, f):
        """O que o botão SUPER do celular mostra."""
        if not self.on:
            return {"super": None}
        p = f.t_power
        on = f.t_sup > 0
        left = f.t_sup / max(1, p.frames) if on and p.mode == "tempo" else (1.0 if on else 0.0)
        return {"super": round(left if on else min(1.0, f.t_super), 2), "ready": self.ready(f), "on": on,
                "name": p.name}

    # ── a barra ──────────────────────────────
    def gain(self, f, amount):
        if not self.on or f.t_sup > 0 or f.t_super >= 1.0:
            return
        f.t_super = min(1.0, f.t_super + amount)
        if f.t_super >= 1.0:
            self.m.popup(f.x, f.y - 104, "SUPER PRONTO!", theme.BRASS, life=50)
            if not f.is_cpu and f.slot:
                try:
                    rumble.buzz(f.slot, rumble.TICK)
                except Exception:
                    pass

    # ── usar ─────────────────────────────────
    def use(self, f):
        m = self.m
        if not self.ready(f) or m.ending or m.finished or m.state not in ("saque", "lance", "rali"):
            return False
        p = f.t_power
        f.t_sup = p.frames if p.mode == "tempo" else 1
        f.t_super = 0.0
        f.t_supers += 1
        self.uses += 1
        if p.effect == "laser":
            self.laser = (f.side,) + self._corner(f)
        self.cutin = [f, 0]
        m.popup(f.x, f.y - 92, p.name + "!", p.color, life=60)
        m.burst(f.x, f.y - 30, p.color, 16, speed=4)
        m.assets.play(p.sound, 0.5, at=f.x)
        m.crowd.uuh()
        try:
            rumble.fighter(f, rumble.SUPER)
        except Exception:
            pass
        if p.effect == "arrancada":
            f.sprint_timer = f.t_sup
        elif p.effect == "hipnose":
            foe = self.foe(f)
            if foe is not None:
                foe.mind_timer = max(foe.mind_timer, f.t_sup)
                m.popup(foe.x, foe.y - 92, "HIPNOTIZADO!", p.color, life=50)
        elif p.effect == "gigante":
            f.giant_timer = f.t_sup
            m.camera.shake(4)
        elif p.effect == "gelo":
            self._ice_burst(1 - f.side)
        elif p.effect == "parede":
            m.camera.shake(3)
        return True

    def _end(self, f):
        """Acabou o tempo de um SUPER de tempo."""
        f.sprint_timer = 0
        f.giant_timer = 0
        e = f.t_power.effect
        if e == "parede":
            T = _T().TCourt
            x = T.NET_X - T.toward(f.side) * WALL_X
            for y in range(T.MID_Y - WALL_HALF, T.MID_Y + WALL_HALF, 24):
                self.m.burst(x, y - 30, f.t_power.color, 2, speed=3, gravity=0.2)

    def _corner(self, f):
        """MIRA LASER: o canto do fundo mais longe de quem recebe."""
        T = _T().TCourt
        r = 1 - f.side
        foe = self.foe(f)
        x = T.baseline(r) + T.toward(r) * 70
        top, bottom = T.MID_Y - T.HALF + 40, T.MID_Y + T.HALF - 40
        y = top if abs(foe.y - top) > abs(foe.y - bottom) else bottom
        return x, y

    def _farthest(self, f):
        """FARO DE PONTO: o lugar da quadra do outro mais longe dele."""
        T = _T().TCourt
        r = 1 - f.side
        foe = self.foe(f)
        base = T.baseline(r)
        best = None
        for depth in (0.3, 0.55, 0.8, 0.92):
            x = T.NET_X + (base - T.NET_X) * depth
            for k in (-1, -0.5, 0, 0.5, 1):
                y = T.MID_Y + k * (T.HALF - 40)
                d = math.hypot(x - foe.x, y - foe.y)
                if best is None or d > best[0]:
                    best = (d, x, y)
        return best[1], best[2]

    # ── a cada quadro ────────────────────────
    def step(self):
        m = self.m
        T = _T()
        if self.cutin is not None:
            self.cutin[1] += 1
            if self.cutin[1] > CUTIN:
                self.cutin = None
        if self.chain is not None:
            self.chain[3] -= 1
            if self.chain[3] <= 0:
                self.chain = None
        for s in self.smoke:
            s[2] += 1
        if self.smoke and self.smoke[0][2] >= SMOKE_LIFE:
            self.smoke = [s for s in self.smoke if s[2] < SMOKE_LIFE]
        if not self.on:
            return
        live = m.state in ("lance", "rali")
        for f in m.fighters:
            p = f.t_power
            if f.t_sup > 0 and p.mode == "tempo":
                if live:
                    f.t_sup -= 1
                    if f.t_sup == 0:
                        self._end(f)
                if f.t_sup > 0:
                    if p.effect == "arrancada":
                        f.sprint_timer = f.t_sup + 1      # o lutador desconta 1 por quadro
                    elif p.effect == "gigante":
                        f.giant_timer = f.t_sup + 1
                    if m.frame % 4 == 0:
                        m.particles.append(Particle(f.x + random.uniform(-16, 16), f.y + random.uniform(-40, 10),
                                                    random.uniform(-0.6, 0.6), random.uniform(-1.6, -0.6), p.color,
                                                    random.randint(14, 22), 3, -0.02))
            elif f.t_sup > 0 and m.frame % 5 == 0 and not f.t_shadow:      # armado: faíscas na raquete
                ang = random.uniform(0, math.tau)
                tw = T.TCourt.toward(f.side)
                m.particles.append(Particle(f.x + tw * 16 + math.cos(ang) * 12, f.y - 40 + math.sin(ang) * 12,
                                            math.cos(ang) * 0.8, math.sin(ang) * 0.8, p.color, 12, 3))
            if f.t_shadow:
                self._shadow_step(f)
            if f.t_fly:
                f.t_fly -= 1
                t = 1 - f.t_fly / FLY_FRAMES
                f.lift = FLY_H * math.sin(math.pi * t) if f.t_fly else 0
            if self.hacked(f) and m.frame % 3 == 0:          # HACK: quadradinhos verdes piscando nele
                m.particles.append(Particle(f.x + random.uniform(-20, 20), f.y - random.uniform(0, 60), 0,
                                            random.uniform(-0.3, 0.3), random.choice(((90, 255, 120), (30, 140, 60),
                                                                                      (200, 255, 210))),
                                            random.randint(6, 12), random.choice((3, 4, 5))))
            if f.t_fire and m.frame % 3 == 0:
                tw = T.TCourt.toward(f.side)
                m.particles.append(Particle(f.x + tw * 18 + random.uniform(-6, 6), f.y - 38 - f.lift,
                                            random.uniform(-0.5, 0.5), random.uniform(-1.8, -0.8),
                                            random.choice(T.quadras.FIRE), random.randint(10, 16), 3, -0.03))
        if self.fake is not None and m.frame >= self.fake["until"]:
            if m.mark is not None and not m.dead:
                m.popup(m.mark[0], m.mark[1] - 30, "CANETA!", SUPERS["ginga"].color, life=36)
            self.fake = None
        if self.decoy is not None:
            self._decoy_step()
        if m.state == "rali" and not m.dead:
            for f in m.fighters:
                if self.on_for(f, "gancho"):
                    self._hook(f)
                elif self.on_for(f, "voador"):
                    self._fly(f)
            if m.rally >= T.estadio.HOT_RALLY and not self.hot_shown:
                self.hot_shown = True
                m.popup(T.TCourt.NET_X, 300, "RALI QUENTE!", (255, 150, 60), life=70)
                m.assets.play("fogo", 0.35)

    def after_move(self, f):
        """Depois de o tenista andar: a SOMBRA parada, o gelo (escorrega) e o EXO (lento para a frente)."""
        if not self.on:
            return
        if f.t_shadow:
            f.x, f.y = f.t_shadow_at
            f.vx = f.vy = 0.0
            f.t_v0 = (0.0, 0.0)
            return
        if self.iced(f):
            vx0, vy0 = f.t_v0
            nvx = vx0 + (f.vx - vx0) * ICE_GRIP
            nvy = vy0 + (f.vy - vy0) * ICE_GRIP
            f.x += nvx - f.vx
            f.y += nvy - f.vy
            f.vx, f.vy = nvx, nvy
            if math.hypot(nvx, nvy) > 2.5 and self.m.frame % 3 == 0:
                self.m.particles.append(Particle(f.x + random.uniform(-8, 8), f.y + 22, -nvx * 0.2,
                                                 random.uniform(-0.8, -0.2), random.choice(((220, 244, 255),
                                                                                            (170, 220, 250))),
                                                 random.randint(10, 18), 3, 0.05))
        if self.on_for(f, "exo") and f.vx * _T().TCourt.toward(f.side) > 0:
            f.x -= f.vx * (1 - EXO_FORWARD)
        f.t_v0 = (f.vx, f.vy)

    def dive_down(self, f, frames):
        """EXO: levanta na hora do mergulho."""
        return 4 if self.on_for(f, "exo") else frames

    # ── o golpe ──────────────────────────────
    def shot(self, f, s):
        """Mexe no golpe de `f` antes de a bola sair: a bola que chega (pesada, elétrica), o SUPER armado de
        quem bate, o tempo dele (OVERCLOCK, EXO), a raquete em fogo e o rali quente. `s` é o dicionário do
        golpe (kind, q, volley, tx, ty, miss, speed, flight, clearance, spin)."""
        if not self.on:
            return
        m = self.m
        T = _T()
        toward = T.TCourt.toward(f.side)
        inc = self.ball
        if inc.get("canhao"):
            if s["kind"] == "mergulho":
                m.popup(f.x, f.y - 100, "ANULOU!", theme.BONE, life=40)
            else:
                f.knock = [-toward * 9.0, 0.0]
                s["speed"] *= 0.75
                if random.random() < 0.22:
                    s["miss"] = True
                m.camera.shake(4)
                m.popup(f.x, f.y - 100, "PESADA!", SUPERS["tanque"].color, life=40)
                m.assets.play("soco_metal", 0.4, at=f.x)
        if inc.get("eletrica") and s["volley"]:
            f.stun_timer = max(f.stun_timer, SHOCK)
            s["speed"] *= 0.8
            if random.random() < 0.15:
                s["miss"] = True
            m.popup(f.x, f.y - 100, "CHOQUE!", SUPERS["trovao"].color, life=40)
            m.burst(f.x, f.y - 30, (190, 230, 255), 14, speed=5)
            m.assets.play("choque", 0.45, at=f.x)
        p = f.t_power
        if f.t_sup > 0 and p.mode == "golpe":
            e = p.effect
            s["super"] = e
            if e == "corte":
                s.update(flight=None, clearance=3, speed=T.BASE_SPEED * 1.25, spin=(0.3, 0.97))
            elif e == "laser" and self.laser is not None:
                _, x, y = self.laser
                s.update(tx=x, ty=y, miss=False, flight=None, speed=T.BASE_SPEED * 1.5, clearance=6)
            elif e == "canhao":
                s.update(flight=None, speed=max(s["speed"], T.BASE_SPEED) * 1.2)
            elif e == "faro":
                x, y = self._farthest(f)
                s.update(tx=x, ty=y, miss=False)
                if s["flight"] is None:
                    s["speed"] *= 1.15
            elif e == "fantasma" and s["flight"] is None:
                s["speed"] *= 1.1
        if self.on_for(f, "overclock"):
            if s["flight"] is None:
                s["speed"] *= 1.8
            if random.random() < 1 / 3:
                s["miss"] = True
        elif self.on_for(f, "exo") and s["flight"] is None:
            s["speed"] *= 1.3
        if f.t_fire and s["flight"] is None:
            s["speed"] *= FIRE_SPEED
        heat = self.heat()
        if heat > 1 and s["flight"] is None:
            s["speed"] *= heat

    def serve_shot(self, f, s):
        """SAQUE DO FIM: o saque não erra e sai mais rápido."""
        if self.on_for(f, "fim"):
            s.update(miss=False, super="fim")
            s["speed"] *= 1.15

    def launched(self, f, s):
        """A bola acabou de sair da raquete de `f` (golpe, saque ou o muro): troca os efeitos da bola."""
        m = self.m
        self.ball = {}
        self.fake = None
        self.blind = [0, 0]
        if self.decoy is not None:
            self._decoy_gone(quiet=True)
        self.last_kind = s.get("kind")
        if not self.on:
            return
        e = s.get("super")
        r = 1 - f.side
        if e:
            f.t_sup = 0
            frames = next((i + 1 for i, p in enumerate(m.path) if p[3] >= 1), 60)
            if e in ("corte", "canhao", "grau", "bomba", "eletrica"):
                self.ball[e] = True
            elif e == "fantasma":
                self.ball[e] = (m.frame + round(frames * 0.2), m.frame + round(frames * 0.85))
            elif e == "zigue":
                self.ball[e] = {"t": 0, "T": frames, "prev": 0.0}
            elif e == "caneta":
                self.fake = {"side": r, "until": m.frame + CANETA_FRAMES}
            elif e == "virus":
                self._spawn_decoy(f, s)
            elif e == "laser":
                self.laser = None
            elif e == "fim":
                self.ball[e] = True
                self.blind[r] = NEVER
            m.popup(f.x, f.y - 104, f.t_power.name, f.t_power.color, life=34)
        foe = self.foe(f)
        if self.on_for(foe, "sombra"):
            self._trigger_shadow(foe)

    # ── a bola ───────────────────────────────
    def ball_step(self, b):
        """A cada quadro da bola no ar: o zigue-zague, o que aparece e o que some, as faíscas."""
        m = self.m
        b.cloak = 0.0
        b.vanish = False
        b.tint = None
        b.big = False
        hot = _T().estadio.HOT_RALLY
        b.heat = min(1.0, (m.rally - hot + 1) / 8) if self.on and m.rally >= hot and not m.dead else 0.0
        inc = self.ball
        if not inc and not self.smoke:
            return
        z = inc.get("zigue")
        if z is not None:
            z["t"] += 1
            t, total = z["t"], max(1, z["T"])
            off = ZIG_AMP * math.sin(2 * math.pi * t / ZIG_PERIOD) * math.sin(math.pi * t / total) if t < total else 0.0
            b.y += off - z["prev"]
            z["prev"] = off
            b.tint = SUPERS["faisca"].color
            if m.frame % 2 == 0:
                m.particles.append(Particle(b.x, b.y - b.z, 0, 0, (255, 250, 190), 8, 3))
        ghost = inc.get("fantasma")
        if ghost is not None:
            a, c = ghost
            if a <= m.frame < c:
                edge = min(m.frame - a, c - m.frame)
                b.cloak = 1.0 if edge > 4 or m.frame % 2 else 0.6
        if inc.get("fim"):
            b.vanish = True
        if inc.get("canhao"):
            b.big = True
            b.tint = (90, 90, 104)
        if inc.get("eletrica"):
            b.tint = (170, 220, 255)
            if m.frame % 2 == 0:
                ang = random.uniform(0, math.tau)
                m.particles.append(Particle(b.x + math.cos(ang) * 9, b.y - b.z + math.sin(ang) * 9,
                                            math.cos(ang) * 1.5, math.sin(ang) * 1.5, (200, 236, 255), 6, 3))
        if inc.get("bomba"):
            b.tint = (60, 20, 80)
            if m.frame % 2 == 0:
                m.particles.append(Particle(b.x, b.y - b.z, random.uniform(-0.4, 0.4), -0.5, (40, 16, 56), 18, 5,
                                            -0.01))
        for x, y, age in self.smoke:
            r = 40 + 50 * min(1.0, age / 20)
            if b.z < 90 and math.hypot(b.x - x, b.y - y) < r * 0.8 and age < SMOKE_LIFE - 12:
                b.cloak = 1.0

    def wall_check(self, b, before):
        """PAREDÃO NA REDE: a bola que cruza o muro, baixa e perto do meio, volta sozinha."""
        if not self.on:
            return False
        m = self.m
        T = _T()
        C = T.TCourt
        for f in m.fighters:
            if not self.on_for(f, "parede") or m.target != f.side or m.dead or m.serving:
                continue
            xw = C.NET_X - C.toward(f.side) * WALL_X
            if (before - xw) * (b.x - xw) <= 0 and before != b.x and abs(b.y - C.MID_Y) < WALL_HALF and b.z < WALL_H:
                self._wall_return(f, xw)
                return True
        return False

    def _wall_return(self, f, xw):
        m = self.m
        T = _T()
        C = T.TCourt
        b = m.ball
        r = 1 - f.side
        foe = self.foe(f)
        away = -1 if foe.y > C.MID_Y else 1
        tx = C.baseline(r) + C.toward(r) * 110
        ty = C.MID_Y + away * (C.HALF - 60)
        z0 = min(max(b.z, 30.0), 90.0)
        b.x = xw
        b.vx, b.vy, b.vz, _ = T.plan_shot(b.x, b.y, z0, tx, ty, T.BASE_SPEED * 1.05)
        b.z = z0
        b.set_spin(*m.court.spin)
        b.hot = None
        if m.hitter is not None and m.hitter != f.side and m.bounces == 0:
            h = m.side_player(m.hitter)         # a bola do outro estava valendo (como no voleio)
            h.t_in += 1
            h.t_shots_in += 1
            m.stats["dentro"] += 1
        m.stats["golpes"] += 1
        f.t_shots += 1
        f.t_kinds["paredão"] = f.t_kinds.get("paredão", 0) + 1
        m._launched(f)
        self.launched(f, {"kind": "parede"})
        color = f.t_power.color
        m.popup(xw, b.y - 70, "PAREDÃO!", color, life=40)
        m.burst(xw, b.y - b.z, color, 12, speed=4)
        m.camera.shake(3)
        m.assets.play("soco_metal", 0.45, at=xw)

    def first_bounce(self, b):
        """O 1º quique dentro, do lado de quem recebe: CORTE e GRAU mudam a bola, a BOMBA explode, a
        BOLA ELÉTRICA descarrega e o SAQUE DO FIM reaparece."""
        if not self.on:
            return
        m = self.m
        C = _T().TCourt
        inc = self.ball
        rcv = m.side_player(m.target) if m.target is not None else None
        away = 1 if rcv is None or rcv.y < b.y else -1           # o lado aberto: longe de quem recebe
        changed = False
        inc.pop("zigue", None)
        if inc.pop("fim", None):
            self.blind = [0, 0]
            m.burst(b.x, b.y, SUPERS["cauanzera_corrompido"].color, 18, speed=5)
            m.popup(b.x, b.y - 50, "REAPARECEU!", SUPERS["cauanzera_corrompido"].color, life=40)
            m.camera.shake(3)
            m.assets.play("teletransporte", 0.4, at=b.x)
        if inc.pop("eletrica", None):
            m.burst(b.x, b.y, (190, 230, 255), 10, speed=4)
            m.assets.play("eletrico", 0.25, at=b.x)
        if inc.pop("corte", None):
            b.vy += away * 3.2
            changed = True
            m.burst(b.x, b.y, SUPERS["guerreiro"].color, 8, speed=3)
        if inc.pop("grau", None):
            b.vy = -b.vy * 1.3 if abs(b.vy) > 1.2 else away * 4.0
            b.vx *= 0.92
            changed = True
            m.popup(b.x, b.y - 40, "GRAU!", SUPERS["aryel"].color, life=36)
            m.dust(b.x, b.y, 6)
            m.assets.play("vento", 0.35, at=b.x)
        if inc.pop("bomba", None):
            b.vy += random.uniform(-2.4, 2.4)
            b.vz *= 1.25
            changed = True
            self.smoke.append([b.x, b.y, 0])
            if rcv is not None:
                self.blind[rcv.side] = m.frame + BOMB_BLIND
            m.burst(b.x, b.y - 10, SUPERS["aryel_corrompido"].color, 20, speed=6)
            m.burst(b.x, b.y - 10, (30, 12, 40), 14, speed=3)
            m.camera.shake(5)
            m.assets.play("explosion", 0.45, at=b.x)
        if changed:
            b.y = min(max(b.y, 60.0), C.H - 60.0)
            m.repath()

    def point(self, side, why):
        """Ponto para `side`: a barra, a sequência (raquete em fogo) e a bola volta a ser bola."""
        m = self.m
        self.ball = {}
        self.fake = None
        self.blind = [0, 0]
        self.hot_shown = False
        if self.decoy is not None:
            self._decoy_gone(quiet=True)
        if not self.on:
            return
        winner = m.side_player(side)
        loser = m.side_player(1 - side)
        bonus = GAIN_ACE if why == "ACE!" else GAIN_WINNER if why == "PONTO!" else 0.0
        self.gain(winner, GAIN_WON + bonus)
        self.gain(loser, GAIN_LOST)
        if self.streak[0] == side:
            self.streak[1] += 1
        else:
            self.streak = [side, 1]
        if loser.t_fire:
            loser.t_fire = False
            m.popup(loser.x, loser.y - 96, "APAGOU!", theme.MUTED, life=40)
        if self.streak[1] >= FIRE_STREAK and not winner.t_fire:
            winner.t_fire = True
            m.popup(winner.x, winner.y - 96, "RAQUETE EM FOGO!", (255, 140, 50), life=70)
            m.burst(winner.x, winner.y - 40, (255, 150, 60), 20, speed=5)
            m.assets.play("fogo", 0.5, at=winner.x)

    # ── SOMBRA, GANCHO e SMASH VOADOR ────────
    def _trigger_shadow(self, f):
        """SOMBRA: a bola vem e está longe; dá tempo de sumir e aparecer no ponto de bater."""
        m = self.m
        if m.ideal is None or m.target != f.side:
            return
        x, y, sweet, _ = m.ideal
        if m.ball.hot or sweet - m.frame < SHADOW_FRAMES + 8:
            return                              # chapada, smash ou bola rápida demais: não dá tempo
        if math.hypot(x - f.x, y - (f.y + 4)) < m.reach_of(f) * 0.8:
            return                              # vem no corpo: nem precisa sumir
        f.t_sup = 0
        f.t_shadow = SHADOW_FRAMES
        f.t_shadow_at = (f.x, f.y)
        f.cloak = 1.0
        m.burst(f.x, f.y - 20, (40, 34, 56), 16, speed=3)
        m.popup(f.x, f.y - 90, "SOMBRA!", f.t_power.color, life=34)
        m.assets.play("teletransporte", 0.45, at=f.x)

    def _shadow_step(self, f):
        m = self.m
        f.t_shadow -= 1
        f.cloak = 1.0
        if f.t_shadow:
            return
        f.cloak = 0.0
        spot = m.spot_for(f, raw=True)
        if spot is None or m.ideal is None:
            return
        f.x, f.y = float(spot[0]), float(spot[1])
        f.vx = f.vy = 0.0
        f.t_v0 = (0.0, 0.0)
        m.burst(f.x, f.y - 20, (60, 50, 80), 14, speed=3)
        m.assets.play("dash", 0.35, at=f.x)
        foe = self.foe(f)
        C = _T().TCourt
        away = -1 if foe.y > C.MID_Y else 1
        if f.t_armed <= 0 and not f.t_charging:
            m._arm(f, (0.0, away * 0.8), "golpe")
        sweet = m.ideal[2]
        f.t_sweet = sweet
        f.t_press = sweet - _T().SWING_LEAD                    # reaparece já no tempo
        f.t_armed = max(f.t_armed, sweet - m.frame + 6)

    def _hook(self, f):
        """GANCHO: a bola baixa passou longe da raquete: puxa e devolve."""
        m = self.m
        T = _T()
        C = T.TCourt
        b = m.ball
        if m.target != f.side or C.side_of_x(b.x) != f.side or (m.serving and m.bounces == 0):
            return
        if b.z > T.REACH_Z or self.last_kind == "balao" or b.hidden:
            return
        if m.hittable(f) or f.t_dive or f.t_down:
            return
        d = math.hypot(b.x - f.x, b.y - (f.y + 4))
        if d > m.reach_of(f) + HOOK:
            return
        s = m._next_ball()
        going = math.hypot(s[0] - f.x, s[1] - (f.y + 4)) >= d
        dying = m.bounces >= 1 and s[2] <= 0 and b.vz < 0           # vai quicar a 2ª vez
        if not (going or dying):
            return
        f.t_sup = 0
        self.chain = [f, b.x, b.y - b.z, 14]
        toward = C.toward(f.side)
        b.x, b.y, b.z = f.x + toward * 22, f.y + 2, max(b.z, 34.0)
        foe = self.foe(f)
        f.t_aim = (toward * 0.5, -0.8 if foe.y > C.MID_Y else 0.8)
        f.t_kind = "golpe"
        m.popup(f.x, f.y - 92, "GANCHO!", f.t_power.color, life=40)
        m.assets.play("grampo", 0.45, at=f.x)
        m._strike(f, force_q=0.8)

    def _fly(self, f):
        """SMASH VOADOR: bola alta perto: pula e crava, em câmera lenta."""
        m = self.m
        C = _T().TCourt
        b = m.ball
        if m.target != f.side or C.side_of_x(b.x) != f.side or (m.serving and m.bounces == 0):
            return
        if b.z < FLY_Z or b.hidden or f.t_dive or f.t_down:
            return
        if math.hypot(b.x - f.x, b.y - (f.y + 4)) > m.reach_of(f) + 40:
            return
        f.t_sup = 0
        f.t_fly = FLY_FRAMES
        foe = self.foe(f)
        f.t_aim = (C.toward(f.side) * 0.6, -0.9 if foe.y > C.MID_Y else 0.9)
        m.popup(f.x, f.y - 120, "SMASH VOADOR!", f.t_power.color, life=60)
        m._strike(f, force_kind="smash", force_q=1.0)
        m._start_slow(_T().SLOW_SMASH, ("smash", f))

    # ── VÍRUS ────────────────────────────────
    def _spawn_decoy(self, f, s):
        m = self.m
        T = _T()
        C = T.TCourt
        b = m.ball
        r = 1 - f.side
        base = C.baseline(r)
        tx = min(max(s["tx"] + random.uniform(-160, 160), min(base, C.NET_X) + 60), max(base, C.NET_X) - 60)
        ty = mirror_y(s["ty"])
        vx, vy, vz, _ = T.plan_shot(b.x, b.y, b.z, tx, ty, max(math.hypot(b.vx, b.vy), 8.0))
        state = [b.x, b.y, b.z, vx, vy, vz, b.keep, b.roll]
        path = T.predict(*state[:6], spin=(b.keep, b.roll))
        first = next((p for p in path if p[3] >= 1), None)
        i = T.ideal_contact(path)
        spot = None
        if i is not None:
            x, y = path[i][0], path[i][1]
            spot = (x - C.toward(r) * 6, y + 22)
        rcv = m.side_player(r)
        fooled = {r} if rcv.is_cpu and random.random() < 0.5 else set()
        self.decoy = {"s": state, "side": r, "mark": (first[0], first[1]) if first else None, "spot": spot,
                      "fooled": fooled, "trail": []}
        m.burst(b.x, b.y - b.z, SUPERS["albeguinio_corrompido"].color, 12, speed=4)

    def _decoy_step(self):
        d = self.decoy
        s = d["s"]
        T = _T()
        bounced = T.step_ball(s)
        if self.m.frame % 2 == 0:
            d["trail"].append((s[0], s[1] - s[2]))
            d["trail"] = d["trail"][-4:]
        C = T.TCourt
        if bounced or not (30 < s[0] < C.W - 30 and 30 < s[1] < C.H - 30):
            self._decoy_gone()

    def _decoy_gone(self, quiet=False):
        d, self.decoy = self.decoy, None
        if d is None or quiet:
            return
        x, y = d["s"][0], d["s"][1]
        m = self.m
        m.burst(x, y - d["s"][2], SUPERS["albeguinio_corrompido"].color, 12, speed=4)
        m.popup(x, y - 40, "FALSA!", SUPERS["albeguinio_corrompido"].color, life=34)
        m.assets.play("click", 0.3, at=x)

    # ── desenho ──────────────────────────────
    def _ice_burst(self, side):
        C = _T().TCourt
        m = self.m
        for _ in range(24):
            x = random.uniform(C.LEFT, C.NET_X) if side == 0 else random.uniform(C.NET_X, C.RIGHT)
            y = random.uniform(C.MID_Y - C.HALF, C.MID_Y + C.HALF)
            m.particles.append(Particle(x, y, 0, -0.6, (220, 244, 255), random.randint(16, 30), 4, -0.01))

    def _ice_layer(self, w, h):
        key = (w, h)
        img = self._ice.get(key)
        if img is None:
            img = pygame.Surface((w, h), pygame.SRCALPHA)
            img.fill((120, 196, 255, 118))
            pygame.draw.rect(img, (220, 244, 255, 190), img.get_rect(), 4)
            rng = random.Random(7)
            for _ in range(26):                     # rachaduras
                x, y = rng.uniform(0, w), rng.uniform(0, h)
                for _ in range(3):
                    nx, ny = x + rng.uniform(-60, 60), y + rng.uniform(-40, 40)
                    pygame.draw.line(img, (240, 252, 255, 170), (x, y), (nx, ny), 2)
                    x, y = nx, ny
            for _ in range(70):                     # brilhos
                img.fill((255, 255, 255, 200), (rng.uniform(0, w), rng.uniform(0, h), 3, 3))
            self._ice[key] = img
        return img

    def draw_floor(self, view, cam):
        """No chão, por baixo de todo mundo: o gelo do CHÃO CONGELADO."""
        if not self.on:
            return
        C = _T().TCourt
        for f in self.m.fighters:
            if not self.on_for(f, "gelo"):
                continue
            side = 1 - f.side
            x0 = C.LEFT - 70 if side == 0 else C.NET_X + 4
            x1 = C.NET_X - 4 if side == 0 else C.RIGHT + 70
            y0, y1 = C.MID_Y - C.DOUBLES_HALF - 40, C.MID_Y + C.DOUBLES_HALF + 40
            img = self._ice_layer(round(x1 - x0), round(y1 - y0))
            left = f.t_sup
            if left < 30:
                img = img.copy()
                img.set_alpha(round(255 * left / 30))
            view.blit(img, (round(x0 - cam.x), round(y0 - cam.y)))

    def draw_world(self, view, cam):
        """Antes dos tenistas: o muro do PAREDÃO."""
        if not self.on:
            return
        C = _T().TCourt
        for f in self.m.fighters:
            if not self.on_for(f, "parede"):
                continue
            x = C.NET_X - C.toward(f.side) * WALL_X - cam.x
            top = C.MID_Y - WALL_HALF - WALL_H - cam.y
            bottom = C.MID_Y + WALL_HALF - cam.y
            rect = pygame.Rect(round(x) - 15, round(top), 30, round(bottom - top))
            k = min(1.0, (f.t_power.frames - f.t_sup) / 12, f.t_sup / 20)       # sobe do chão e afunda no fim
            rect.h = max(4, round(rect.h * k))
            rect.bottom = round(bottom)
            wall = pygame.Surface(rect.size, pygame.SRCALPHA)
            wall.fill((206, 112, 70, 235))
            for i, y in enumerate(range(0, rect.h, 10)):         # tijolos: argamassa clara
                wall.fill((236, 200, 170, 240), (0, y, rect.w, 2))
                off = 4 if i % 2 else 18
                wall.fill((236, 200, 170, 240), (off, y, 2, 10))
            wall.fill((150, 70, 44, 255), (rect.w - 6, 0, 6, rect.h))          # a lateral na sombra
            glow = round(120 + 80 * math.sin(self.m.frame * 0.2))
            pygame.draw.rect(wall, (*f.t_power.color, glow), wall.get_rect(), 3)
            shade = pygame.Surface((rect.w + 30, 26), pygame.SRCALPHA)
            pygame.draw.ellipse(shade, (0, 0, 0, 90), shade.get_rect())
            view.blit(shade, (rect.x - 15, round(bottom) - 13))
            view.blit(wall, rect)

    def draw_over(self, view, cam):
        """Por cima de todo mundo: laser, bola falsa, corrente do gancho e a fumaça da bomba."""
        m = self.m
        t = m.frame
        if self.laser is not None:
            side, x, y = self.laser
            f = m.side_player(side)
            sx, sy = round(x - cam.x), round(y - cam.y)
            hx, hy = round(f.x - cam.x), round(f.y - 34 - cam.y)
            beam = pygame.Surface(view.get_size(), pygame.SRCALPHA)
            pygame.draw.line(beam, (255, 40, 40, 90 + 40 * (t // 4 % 2)), (hx, hy), (sx, sy), 2)
            view.blit(beam, (0, 0))
            r = 9 + (t // 3) % 4
            pygame.draw.circle(view, (255, 60, 60), (sx, sy), r, 2)
            pygame.draw.circle(view, (255, 220, 220), (sx, sy), 3)
        d = self.decoy
        if d is not None:
            x, y, z = d["s"][0], d["s"][1], d["s"][2]
            for i, (tx, ty) in enumerate(d["trail"]):
                pygame.draw.circle(view, (160, 80, 220), (round(tx - cam.x), round(ty - cam.y)), 2 + i)
            jitter = 2 if t % 6 < 2 else 0
            sx, sy = round(x - cam.x) + jitter, round(y - z - cam.y)
            pygame.draw.circle(view, (40, 20, 50), (sx, sy), 8)
            pygame.draw.circle(view, (214, 236, 70) if t % 8 else (220, 120, 255), (sx, sy), 7)
            view.fill((200, 90, 255), (sx - 7, sy - 1 + (t // 2) % 3, 14, 2))
        if self.chain is not None:
            f, x, y, left = self.chain
            hx, hy = f.x + _T().TCourt.toward(f.side) * 14 - cam.x, f.y - 30 - f.lift - cam.y
            ex, ey = x - cam.x, y - cam.y
            n = 9
            for i in range(n + 1):
                k = i / n
                px, py = hx + (ex - hx) * k, hy + (ey - hy) * k
                pygame.draw.circle(view, (90, 90, 100), (round(px), round(py)), 4)
                pygame.draw.circle(view, (200, 200, 210), (round(px), round(py)), 3, 1)
            pygame.draw.arc(view, (220, 220, 230), (round(ex) - 9, round(ey) - 9, 18, 18), 0.5, 4.2, 3)
        for x, y, age in self.smoke:
            k = min(1.0, age / 20)
            fade = 1 - max(0.0, (age - (SMOKE_LIFE - 20)) / 20)
            r = round(40 + 50 * k)
            cloud = pygame.Surface((r * 2 + 40, r * 2), pygame.SRCALPHA)
            for i in range(5):
                cx = r + 20 + round(math.cos(i * 1.3 + age * 0.03) * r * 0.45)
                cy = r + round(math.sin(i * 1.7 + age * 0.02) * r * 0.3)
                pygame.draw.circle(cloud, (28, 12, 40, round(150 * fade)), (cx, cy), round(r * 0.7))
            view.blit(cloud, (round(x - cam.x) - r - 20, round(y - cam.y) - r - 30))

    def draw_racket_glow(self, surf, f, hand):
        """A raquete brilha com o SUPER armado (golpe, auto e saque)."""
        if not self.on_for(f) or f.t_power.mode == "tempo":
            return
        r = 12 + (self.m.frame // 4) % 3
        glow = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*f.t_power.color, 36), (r + 2, r + 2), r)
        pygame.draw.circle(glow, (*f.t_power.color, 230), (r + 2, r + 2), r, 2)
        surf.blit(glow, (round(hand[0]) - r - 2, round(hand[1]) - r - 2))

    def draw_meter(self, screen, ui, f, rect):
        """A barra de SUPER no placar da TV (embaixo do nome)."""
        if not self.on:
            return
        p = f.t_power
        t = self.m.frame
        screen.fill((40, 42, 56), rect)
        if f.t_sup > 0:
            k = f.t_sup / max(1, p.frames) if p.mode == "tempo" else 1.0
            color = p.color if p.mode == "tempo" or (t // 6) % 2 else theme.BONE
            screen.fill(color, (rect.x, rect.y, max(1, round(rect.w * k)), rect.h))
        elif f.t_super >= 1.0:
            color = theme.BRASS if (t // 8) % 2 else (255, 250, 200)
            screen.fill(color, rect)
        else:
            screen.fill((150, 126, 56), (rect.x, rect.y, round(rect.w * f.t_super), rect.h))

    def draw_cutin(self, screen, ui):
        """O recorte do SUPER: faixa na cor do time com o tenista, o nome do SUPER e o contra."""
        if self.cutin is None:
            return
        f, age = self.cutin
        p = f.t_power
        W = config.SCREEN_W
        k = min(1.0, age / 8) if age < CUTIN - 10 else max(0.0, (CUTIN - age) / 10)
        counter = "CONTRA: " + p.counter.upper().rstrip(".")
        tw = self.m.assets.text_width
        band = pygame.Rect(0, 0, max(470, 100 + max(tw(counter, theme.XS), tw(p.name, theme.M))), 66)
        from_left = f.side == 0
        home = W // 2 - band.w // 2
        band.x = round(home - (1 - k) * (W // 2 + band.w)) if from_left else round(home + (1 - k) * (W // 2 + band.w))
        band.y = 100
        veil = pygame.Surface(band.size, pygame.SRCALPHA)
        veil.fill((12, 10, 18, 220))
        screen.blit(veil, band)
        team = theme.TEAM_COLORS[f.side]
        screen.fill(team, (band.x, band.y, band.w, 3))
        screen.fill(p.color, (band.x, band.bottom - 3, band.w, 3))
        try:
            img = f.sprites.pose("direita" if from_left else "esquerda", "parado", 0)
            s = 58 / img.get_height()
            img = pygame.transform.scale(img, (round(img.get_width() * s), 58))
            screen.blit(img, img.get_rect(midbottom=(band.x + 40, band.bottom - 4)))
        except Exception:
            pass
        _who = _T().who(f)
        ui.text(screen, f"{_who} {f.stats.name.upper()}", theme.XS, team, (band.x + 80, band.y + 14),
                anchor="midleft", shadow=False)
        ui.text(screen, p.name, theme.M, p.color, (band.x + 80, band.y + 36), anchor="midleft")
        ui.text(screen, counter, theme.XS, theme.MUTED,
                (band.x + 80, band.y + 56), anchor="midleft", shadow=False)


class CaosLayer:
    """O caos no mundo da partida (entra na lista de efeitos: desenha antes e depois dos tenistas)."""

    alive = True

    def __init__(self, caos):
        self.caos = caos

    def update(self, match):
        pass

    def draw(self, view, cam):
        self.caos.draw_world(view, cam)

    def draw_over(self, view, cam):
        self.caos.draw_over(view, cam)
