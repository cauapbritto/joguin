"""Poderes do futebol (botão SUPER). Cada personagem tem uma subclasse de SoccerPower."""
import math
import random
from abc import ABC, abstractmethod

import pygame

from . import config, theme
from . import rumble
from .entities import Entity, Particle


class SoccerPower(ABC):
    name = ""
    description = ""
    cooldown = 12 * config.FPS
    needs_ball = False
    sound = "ability"
    release_frames = 20       # depois de um poder com a bola, demora isso para dominar de novo
    keeps_receiver = False    # o poder já escolheu quem recebe a bola (não apaga ao soltar)
    # habilidade que vale o jogo todo (só os craques do futebol têm; nome e texto em data.py)
    steal_mult = 1.0          # tomar a bola dele demora tanto mais
    head_reach = 0            # cabeceia bola até essa altura a mais
    head_power = 1.0          # força da cabeçada
    glued_carry = False       # bola sempre colada no pé, até correndo, sem perder velocidade
    finisher = False          # dentro da área adversária o chute vai no gol e sai mais forte
    steal_power = 1.0         # rouba a bola tanto mais rápido (Guerreiro: pegada firme)
    firm_mark = False         # MARCAR sem perder velocidade
    body_reach = 0            # o corpo bloqueia a bola de tão mais longe (Paredão)
    ghost_proof = False       # a bola fantasma não atravessa ele

    def use(self, user, match):
        if user.super_cd > 0 or user.stunned:
            return False
        if self.needs_ball and not match.touching(user, 20):
            return False
        if not self.activate(user, match):
            return False
        user.super_cd = self.cooldown
        rumble.fighter(user, rumble.SUPER)
        match.popup(user.x, user.y - 74, self.name, theme.BRASS)
        match.assets.play(self.sound, 0.5)
        return True

    @abstractmethod
    def activate(self, user, match):
        """Aplica o efeito. Devolve False se não deu para usar agora."""

    def worth_using(self, user, match):
        """Dica para a CPU."""
        return False


def _goal_dir(user, match, spread=0):
    gx, gy = match.goal_x(1 - user.team), match.arena.height / 2 + spread
    dx, dy = gx - user.x, gy - user.y
    d = math.hypot(dx, dy) or 1
    return dx / d, dy / d


class Zagueirao(SoccerPower):
    """Guerreiro: o zagueiro do jogo. Por 5s, no próprio campo, não cai nem trava, rouba a bola só de
    encostar (até do drible mágico e do exoesqueleto), a bola que bate nele morre no pé (fantasma,
    trovão e curva perdem o efeito), dá toco na enterrada e o corte dele vira carrinho. Passou do
    meio de campo, acaba. Passiva (pegada firme): rouba a bola na metade do tempo e marca sem frear."""
    name = "ZAGUEIRÃO"
    description = "5s no seu campo: não cai, rouba encostando e mata qualquer chute."
    cooldown = 14 * config.FPS
    sound = "barrier"
    steal_power = 2.0
    firm_mark = True
    FRAMES = 5 * config.FPS

    def activate(self, user, match):
        if not match.in_own_half(user):
            return False                             # é poder de defesa: só no próprio campo
        user.zaga_timer = self.FRAMES
        user.slow_timer = 0
        match.burst(user.x, user.y - 10, ZAGA_COLOR, 18, speed=4)
        match.camera.shake(3)
        return True

    def worth_using(self, user, match):
        if not match.in_own_half(user):
            return False
        ball = match.ball
        home = match.goal_x(user.team)
        owner = match.possessor
        if owner is not None and owner.team != user.team:
            return user.distance_to(owner) < 260 and abs(owner.x - home) < 900
        tricky = ball.ghost_timer > 0 or ball.thunder_timer > 0 or ball.homing_timer > 0
        coming = (ball.vx < -4) if user.team == 0 else (ball.vx > 4)
        return tricky and coming and abs(ball.x - home) < 800


ZAGA_COLOR = (150, 196, 255)


class ChuteCerteiro(SoccerPower):
    name = "CHUTE CERTEIRO"
    description = "Chute fortíssimo que faz curva em direção ao gol."
    cooldown = 15 * config.FPS
    needs_ball = True

    def activate(self, user, match):
        gx, gy = match.goal_x(1 - user.team), match.arena.height / 2
        user.facing = _goal_dir(user, match)
        ball = match.ball
        ball.vx, ball.vy = user.facing[0] * config.SUPER_SHOT_POWER, user.facing[1] * config.SUPER_SHOT_POWER
        ball.homing_timer = config.SUPER_HOMING_FRAMES
        ball.homing_player = None
        ball.homing_target = (gx, gy)
        ball.homing_force = config.SUPER_HOMING_FORCE
        ball.homing_guide = 0.0
        match.last_touch = user
        match.camera.shake(6)
        match.burst(ball.x, ball.y, theme.BRASS, 14, speed=5)
        return True

    def worth_using(self, user, match):
        return abs(match.goal_x(1 - user.team) - user.x) < 800


class BallWall(Entity):
    """Muralha do Tanque no futebol: a bola bate e volta."""

    def __init__(self, x, y, team, frames):
        super().__init__(x, y)
        self.rect = pygame.Rect(0, 0, 18, 150)
        self.rect.center = (round(x), round(y))
        self.team = team
        self.timer = frames

    def update(self, match):
        self.timer -= 1
        if self.timer <= 0:
            self.alive = False

    def draw(self, surf, camera):
        r = self.rect.move(-camera.x, -camera.y)
        fading = self.timer < 40 and (self.timer // 4) % 2 == 0
        edge = (150, 226, 240) if not fading else (80, 120, 140)
        surf.fill((20, 40, 56), r)
        pygame.draw.rect(surf, edge, r, 2)
        for y in range(r.y + 4, r.bottom - 2, 6):
            surf.fill((70, 140, 170), (r.x + 4, y, r.w - 8, 2))


class MuralhaDoGol(SoccerPower):
    name = "MURALHA"
    description = "Barreira na frente do próprio gol por 6s (para até a enterrada)."
    cooldown = 15 * config.FPS
    sound = "barrier"

    def activate(self, user, match):
        home = match.goal_x(user.team)
        x = home + (70 if user.team == 0 else -70)
        match.add_ball_wall(BallWall(x, match.arena.height / 2, user.team, 6 * config.FPS))
        return True

    def worth_using(self, user, match):
        ball = match.ball
        home = match.goal_x(user.team)
        coming = (ball.vx < -3) if user.team == 0 else (ball.vx > 3)
        return coming and abs(ball.x - home) < 650


class Sombra(SoccerPower):
    name = "SOMBRA"
    description = "Teleporta para trás da bola, já virado para o gol."
    cooldown = 10 * config.FPS

    def activate(self, user, match):
        ball = match.ball
        gx, gy = _goal_dir(user, match)
        x, y = ball.x - gx * 30, ball.y - gy * 30
        x, y = match.arena.free_spot(x, y, user.radius)
        match.burst(user.x, user.y - 16, user.stats.color, 14)
        user.x, user.y = x, y
        user.vx = user.vy = 0
        user.facing = (gx, gy)
        user.teleport_flash = 20
        match.burst(x, y - 16, user.stats.color, 14)
        return True

    def worth_using(self, user, match):
        ball = match.ball
        mates_near = any(math.hypot(m.x - ball.x, m.y - ball.y) < 60 for m in match.mates_of(user))
        return not mates_near and user.distance_to(ball) > 260


class Arrancada(SoccerPower):
    name = "ARRANCADA"
    description = "Corre muito mais rápido por 3s com a bola colada no pé."
    cooldown = 10 * config.FPS
    sound = "dash"

    def activate(self, user, match):
        user.sprint_timer = 3 * config.FPS
        return True

    def worth_using(self, user, match):
        return match.touching(user, 10)


class Bomba(SoccerPower):
    name = "BOMBA"
    description = "Explosão que empurra e atordoa quem estiver perto."
    cooldown = 12 * config.FPS
    sound = "explosion"
    RADIUS = 130

    def activate(self, user, match):
        for foe in match.foes_of(user):
            dx, dy = foe.x - user.x, foe.y - user.y
            d = math.hypot(dx, dy)
            if d < self.RADIUS and foe.stun(45) and d:      # zagueirão nem se mexe
                foe.knock = [dx / d * 9, dy / d * 9]
        ball = match.ball
        dx, dy = ball.x - user.x, ball.y - user.y
        d = math.hypot(dx, dy)
        if 0 < d < self.RADIUS:
            ball.vx, ball.vy = dx / d * 11, dy / d * 11
            match.last_touch = user
        match.burst(user.x, user.y - 6, (232, 108, 52), 30, speed=7)
        match.burst(user.x, user.y - 6, (255, 220, 140), 14, speed=4)
        match.camera.shake(8)
        return True

    def worth_using(self, user, match):
        return sum(user.distance_to(f) < 100 for f in match.foes_of(user)) >= 1


class BombaSombria(Bomba):
    """Aryel Corrompido: a bomba é maior e quem é pego ainda fica lento."""
    name = "BOMBA SOMBRIA"
    description = "Explosão sombria maior: empurra, atordoa e deixa lento quem estiver perto."
    RADIUS = 150

    def activate(self, user, match):
        for foe in match.foes_of(user):
            if user.distance_to(foe) < self.RADIUS:
                foe.slow(int(1.5 * config.FPS))
        super().activate(user, match)
        match.burst(user.x, user.y - 6, (150, 70, 210), 30, speed=8)
        return True


class GrauDeMoto(SoccerPower):
    """Aryel: sobe na moto por 3s. Anda bem mais rápido, a bola vai colada no pé e quem ele atropela
    cai (e perde a bola). Serve para puxar o contra-ataque e para chegar no atacante."""
    name = "GRAU DE MOTO"
    description = "3s de moto: corre muito, bola colada, e quem ele atropela cai."
    cooldown = 13 * config.FPS
    sound = "dash"
    FRAMES = 3 * config.FPS

    def activate(self, user, match):
        user.moto_timer = self.FRAMES
        match.burst(user.x, user.y + 16, (150, 146, 150), 14, speed=3)
        match.camera.shake(3)
        return True

    def worth_using(self, user, match):
        owner = match.possessor
        if owner is user:
            return abs(match.goal_x(1 - user.team) - user.x) > 500       # puxa o contra-ataque
        if owner is not None and owner.team != user.team:
            return 120 < user.distance_to(owner) < 360                   # vai atropelar quem está com a bola
        return False


class BolaFantasma(SoccerPower):
    name = "BOLA FANTASMA"
    description = "Chute que atravessa os adversários a caminho do gol."
    cooldown = 15 * config.FPS
    needs_ball = True

    def activate(self, user, match):
        user.facing = _goal_dir(user, match, spread=random.choice((-40, 0, 40)))
        ball = match.ball
        ball.vx, ball.vy = user.facing[0] * 13, user.facing[1] * 13
        ball.homing_timer = 0
        ball.ghost_timer = 75
        ball.ghost_team = user.team
        match.last_touch = user
        return True

    def worth_using(self, user, match):
        return abs(match.goal_x(1 - user.team) - user.x) < 900


class Gigante(SoccerPower):
    name = "GIGANTE"
    description = "Fica enorme por 5s e empurra todo mundo."
    cooldown = 15 * config.FPS

    def activate(self, user, match):
        user.giant_timer = 5 * config.FPS
        user.radius = 24
        match.camera.shake(5)
        return True

    def worth_using(self, user, match):
        ball = match.ball
        return any(math.hypot(f.x - ball.x, f.y - ball.y) < 80 for f in match.foes_of(user)) \
            and user.distance_to(ball) < 140


class GanchoNaBola(SoccerPower):
    """Pirata: lança o gancho na bola e a traz para o pé (tira até do pé do adversário)."""
    name = "GANCHO"
    description = "Puxa a bola para o pé, até do pé do adversário, de longe."
    cooldown = 12 * config.FPS
    sound = "dash"
    RANGE = 380

    def activate(self, user, match):
        ball = match.ball
        d = math.hypot(ball.x - user.x, ball.y - user.y)
        owner = match.possessor
        if d > self.RANGE or ball.z > config.HEAD_RANGE[1] or (owner is not None and owner.team == user.team):
            return False
        if owner is not None and owner.exo_timer > 0:
            return False                            # exoesqueleto: nem o gancho tira (o drible mágico, sim)
        if owner is not None:
            match._release(owner, 30)               # arranca a bola do adversário
        if d < 40:
            match._take(user)                       # bola colada: domina na hora
            return True
        dx, dy = (user.x - ball.x) / d, (user.y - ball.y) / d
        speed = min(10.0, 5 + d / 40)
        ball.vx, ball.vy = dx * speed, dy * speed
        ball.z = ball.vz = 0.0
        ball.homing_timer = 40
        ball.homing_player = user
        ball.homing_target = (user.x, user.y)
        ball.homing_force = 0.6
        ball.homing_guide = 0.0
        ball.hook_timer = 60
        ball.hook_owner = user
        user.face(ball)
        match.last_touch = user
        steps = int(d // 14)
        for i in range(steps):                      # a corrente até a bola
            t = i / max(1, steps)
            match.burst(user.x + (ball.x - user.x) * t, user.y - 8 + (ball.y - user.y) * t,
                        (176, 180, 192), 1, speed=0.5)
        return True

    def worth_using(self, user, match):
        ball = match.ball
        owner = match.possessor
        d = math.hypot(ball.x - user.x, ball.y - user.y)
        if owner is not None and owner.team != user.team:
            return 90 < d < self.RANGE
        return owner is None and 140 < d < self.RANGE and not ball.airborne


class Congelar(SoccerPower):
    """Geada: os adversários em volta ficam lentos."""
    name = "CONGELAR"
    description = "Os adversários perto dela ficam lentos por 3s."
    cooldown = 13 * config.FPS
    sound = "barrier"
    RADIUS = 230

    def activate(self, user, match):
        hit = False
        for foe in match.foes_of(user):
            if user.distance_to(foe) < self.RADIUS and foe.slow(3 * config.FPS):
                hit = True
                match.burst(foe.x, foe.y - 10, (200, 236, 250), 10, speed=3)
        match.burst(user.x, user.y - 6, (200, 236, 250), 30, speed=7)
        match.burst(user.x, user.y - 6, (150, 212, 240), 16, speed=4)
        match.camera.shake(4)
        return hit or True

    def worth_using(self, user, match):
        ball = match.ball
        return any(user.distance_to(f) < self.RADIUS * 0.8
                   and math.hypot(f.x - ball.x, f.y - ball.y) < 120 for f in match.foes_of(user))


# ── craques do futebol ─────────────────────────

def _foe_ahead(user, match, reach):
    """Adversário mais perto, na frente de quem está com a bola (ou None)."""
    fx, fy = user.facing
    best, best_d = None, reach
    for foe in match.foes_of(user):
        dx, dy = foe.x - user.x, foe.y - user.y
        d = math.hypot(dx, dy)
        if 1 < d < best_d and (dx * fx + dy * fy) / d > 0.35 and not foe.stunned:
            best, best_d = foe, d
    return best


class DribleMagico(SoccerPower):
    """Faísca: por 3s ninguém tira a bola dele, e ele atravessa os marcadores."""
    name = "DRIBLE MÁGICO"
    description = "Por 3s ninguém toma e ele atravessa todos."
    cooldown = 12 * config.FPS
    needs_ball = True
    sound = "dash"
    release_frames = 0
    steal_mult = 1.6
    FRAMES = 3 * config.FPS

    def use(self, user, match):
        if match.possessor is not user:
            return False                             # é drible: precisa estar com a bola no pé
        return super().use(user, match)

    def activate(self, user, match):
        user.magic_timer = self.FRAMES
        match.burst(user.x, user.y - 10, (255, 226, 120), 18, speed=4)
        return True

    def worth_using(self, user, match):
        return match.possessor is user and _foe_ahead(user, match, 130) is not None


class ChuteTrovao(SoccerPower):
    """Trovão: bomba reta e fortíssima; quem entrar na frente é derrubado e ela segue."""
    name = "CHUTE TROVÃO"
    description = "Bomba que derruba quem entra na frente."
    cooldown = 14 * config.FPS
    needs_ball = True
    sound = "explosion"
    head_reach = 30
    head_power = 1.45
    SPEED = config.THUNDER_SPEED
    FRAMES = 55

    def activate(self, user, match):
        fx, fy = user.facing
        gx, gy = _goal_dir(user, match)
        # virado mais ou menos para o gol: vai no gol; senão, para onde ele olha
        dx, dy = (gx, gy) if fx * gx + fy * gy > 0.3 else (fx, fy)
        ball = match.ball
        ball.z = ball.vz = 0.0
        ball.vx, ball.vy = dx * self.SPEED, dy * self.SPEED
        ball.thunder_timer = self.FRAMES
        ball.thunder_owner = user
        ball.thunder_hit = set()
        ball.homing_timer = 0
        user.facing = (dx, dy)
        match.last_touch = user
        match.camera.shake(8)
        match.burst(ball.x, ball.y, (255, 236, 120), 16, speed=6)
        match.burst(ball.x, ball.y, (255, 255, 255), 8, speed=4)
        return True

    def worth_using(self, user, match):
        gx, gy = _goal_dir(user, match)
        fx, fy = user.facing
        return abs(match.goal_x(1 - user.team) - user.x) < 900 and fx * gx + fy * gy > 0.5


class Caneta(SoccerPower):
    """Ginga: a bola passa entre as pernas do marcador, que fica tonto, e ele sai com ela."""
    name = "CANETA"
    description = "Caneta no marcador, que fica tonto."
    cooldown = 10 * config.FPS
    needs_ball = True
    sound = "dash"
    release_frames = 0
    keeps_receiver = True
    glued_carry = True
    REACH = 150
    DIZZY = 70

    def activate(self, user, match):
        foe = _foe_ahead(user, match, self.REACH)
        if foe is None:
            return False                             # sem marcador na frente não tem caneta
        if foe.zaga_timer > 0:
            # zagueirão não cai na caneta: fica com a bola
            match._release(user, 30)
            match._take(foe)
            match.popup(foe.x, foe.y - 74, "DESARMOU", ZAGA_COLOR)
            match.burst(match.ball.x, match.ball.y, ZAGA_COLOR, 10, speed=3)
            return True
        dx, dy = foe.x - user.x, foe.y - user.y
        d = math.hypot(dx, dy) or 1
        dx, dy = dx / d, dy / d
        ball = match.ball
        bx, by = match.arena.free_spot(foe.x + dx * 42, foe.y + dy * 42, ball.radius)
        ball.x, ball.y = bx, by
        ball.z = ball.vz = 0.0
        ball.vx, ball.vy = dx * 2.5, dy * 2.5
        ball.homing_timer = 0
        ball.receiver, ball.receiver_timer = user, 45
        foe.stun(self.DIZZY)
        match.no_trap[foe] = self.DIZZY
        user.magic_timer = max(user.magic_timer, 22)      # passa por dentro do marcador
        user.dash((dx, dy), frames=10, cooldown=24)
        user.facing = (dx, dy)
        match.last_touch = user
        match.popup(foe.x, foe.y - 74, "TONTO", theme.BONE)
        match.burst(foe.x, foe.y - 40, (255, 236, 140), 10, speed=2)
        return True

    def worth_using(self, user, match):
        return match.possessor is user and _foe_ahead(user, match, 110) is not None


class FaroDeGol(SoccerPower):
    """Matador: corre mais e a bola solta perto dele vem para o pé."""
    name = "FARO DE GOL"
    description = "Por 5s corre mais e puxa a bola solta."
    cooldown = 14 * config.FPS
    finisher = True
    FRAMES = 5 * config.FPS
    RANGE = 280

    def activate(self, user, match):
        user.nose_timer = self.FRAMES
        match.burst(user.x, user.y - 10, (150, 236, 150), 16, speed=4)
        return True

    def worth_using(self, user, match):
        ball = match.ball
        return match.possessor is None and user.distance_to(ball) < 420 and ball.z < 30


class Antecipacao(SoccerPower):
    """Paredão: lê a jogada e aparece na bola, no próprio campo, e sai com ela (tira até do drible
    mágico; do exoesqueleto, não). A bola perde qualquer efeito. Passiva: corpo grande, que
    bloqueia de mais longe, e a bola fantasma não passa por ele."""
    name = "ANTECIPAÇÃO"
    description = "Teleporta até a bola no seu campo e sai com ela."
    cooldown = 13 * config.FPS
    sound = "ability"
    body_reach = 10
    ghost_proof = True
    RANGE = 750

    def _can_reach(self, user, match):
        ball = match.ball
        owner = match.possessor
        if getattr(match, "dunk", None) is not None or ball.z > config.HEAD_RANGE[1]:
            return False
        if owner is not None and (owner.team == user.team or owner.exo_timer > 0):
            return False
        if abs(ball.x - match.goal_x(user.team)) > match.arena.width / 2:
            return False                             # só no próprio campo
        return user.distance_to(ball) < self.RANGE

    def activate(self, user, match):
        if not self._can_reach(user, match):
            return False
        ball = match.ball
        owner = match.possessor
        if owner is not None:
            match._release(owner, 30)
        # aparece colado na bola, do lado do próprio gol, já virado para o campo
        gx, gy = match.goal_center(user.team)
        ux, uy = gx - ball.x, gy - ball.y
        d = math.hypot(ux, uy) or 1
        ux, uy = ux / d, uy / d
        x, y = match.arena.free_spot(ball.x + ux * 24, ball.y + uy * 24, user.radius)
        match.burst(user.x, user.y - 16, user.stats.color, 14)
        user.x, user.y = x, y
        user.prev_pos = (x, y)
        user.vx = user.vy = 0
        user.facing = (-ux, -uy)
        user.teleport_flash = 20
        match.kill_ball_effects()
        ball.z = ball.vz = 0.0
        ball.vx = ball.vy = 0.0
        match._take(user)
        match.popup(user.x, user.y - 74, "ANTECIPOU", theme.BONE)
        match.burst(x, y - 16, user.stats.color, 14)
        return True

    def worth_using(self, user, match):
        if not self._can_reach(user, match):
            return False
        owner = match.possessor
        ball = match.ball
        home = match.goal_x(user.team)
        if owner is not None:
            return abs(owner.x - home) < 700 and user.distance_to(owner) > 140
        coming = (ball.vx < -4) if user.team == 0 else (ball.vx > 4)
        return coming and abs(ball.x - home) < 700 and user.distance_to(ball) > 160


# ── Cauanzera, Albeguinio e Borba Jr ───────────

class Dunk(Entity):
    """Enterrada do Cauanzera: pula por cima de todo mundo com a bola nas mãos (ninguém toca nele
    nem na bola no ar), cai na frente do gol e crava a bola lá dentro."""

    FRAMES = 44
    PEAK = 150
    BLOCK_RANGE = 80               # zagueirão / exoesqueleto até essa distância do ponto de queda dá toco

    def __init__(self, user, match):
        super().__init__(user.x, user.y)
        self.user = user
        self.age = 0
        self.start = (user.x, user.y)
        team = 1 - user.team
        gx = match.goal_x(team)
        self.inward = 1 if team == 0 else -1          # do gol para dentro do campo
        h = match.arena.height
        y = min(max(user.y, h / 2 - 50), h / 2 + 50)
        self.land = (gx + self.inward * 64, y)
        self.goal = (gx, y)
        match.dunk = self
        user.vx = user.vy = 0.0
        user.facing = (-float(self.inward), 0.0)

    def _hold(self, match):
        user, ball = self.user, match.ball
        user.magic_timer = max(user.magic_timer, 3)                   # passa por dentro de todos
        user.kick_cd = max(user.kick_cd, 3)
        user.knock = [0.0, 0.0]
        ball.x, ball.y = user.x - self.inward * 10, user.y - 1
        ball.vx = ball.vy = ball.vz = 0.0
        ball.z = user.lift + 44                                       # a bola lá em cima, nas mãos
        ball.held = True

    def update(self, match):
        user = self.user
        self.age += 1
        t = min(1.0, self.age / self.FRAMES)
        (x0, y0), (x1, y1) = self.start, self.land
        user.x, user.y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        user.lift = max(1.0, 4 * self.PEAK * t * (1 - t)) if t < 1 else 0   # no ar: ninguém derruba nem hackeia
        self._hold(match)
        if self.age % 3 == 0:
            match.particles.append(Particle(user.x, user.y + 18, 0, 0, (84, 162, 222), 14, 3))
        if t < 1:
            return
        user.lift = 0
        self.alive = False
        match.dunk = None
        ball = match.ball
        if self._blocked(match):
            return
        # crava: a bola desce direto para dentro do gol (nem o goleiro alcança)
        gx, gy = self.goal
        ball.x, ball.y = gx + self.inward * 24, gy
        ball.z, ball.vz = 0.0, 0.0
        ball.held = False
        ball.vx, ball.vy = -self.inward * 9.0, 0.0
        ball.homing_timer = 0
        ball.ghost_timer = 40
        ball.ghost_team = user.team
        match.last_touch = user
        match.possessor = None
        match.no_trap[user] = 30
        match.popup(user.x, user.y - 90, "ENTERRADA!", theme.BRASS)
        match.burst(ball.x, ball.y, (255, 236, 120), 22, speed=6)
        match.dust(user.x, user.y + 20, 10)
        match.camera.shake(9)
        match.assets.play("explosion", 0.5)

    def _blocked(self, match):
        """Toco: zagueirão ou exoesqueleto no ponto de queda, ou a muralha erguida, seguram a enterrada."""
        user, ball = self.user, match.ball
        wall = any(w.team != user.team for w in match.ball_walls)
        blocker = next((f for f in match.foes_of(user) if (f.zaga_timer > 0 or f.exo_timer > 0)
                        and math.hypot(f.x - self.land[0], f.y - self.land[1]) < self.BLOCK_RANGE), None)
        if not wall and blocker is None:
            return False
        ball.held = False
        ball.z, ball.vz = 20.0, 3.0
        ball.x, ball.y = user.x + self.inward * 20, user.y
        ball.vx, ball.vy = self.inward * 7.0, random.uniform(-3, 3)      # espirra de volta para o campo
        match.possessor = None
        match.no_trap[user] = 30
        match.last_touch = blocker
        who = blocker or user
        match.popup(who.x, who.y - 90, "TOCO!", ZAGA_COLOR)
        match.burst(ball.x, ball.y - ball.z, ZAGA_COLOR, 18, speed=5)
        match.dust(user.x, user.y + 20, 8)
        match.camera.shake(6)
        match.assets.play("hit", 0.5)
        return True

    def draw(self, surf, camera):
        pass


class Enterrada(SoccerPower):
    """Cauanzera: perto da área adversária, pula todo mundo e crava a bola no gol — não dá para
    defender, por isso a recarga é bem longa. Passiva de alto: cabeceia bolas mais altas."""
    name = "ENTERRADA"
    description = "Perto da área, pula todos e crava a bola no gol."
    cooldown = 25 * config.FPS
    needs_ball = True
    sound = "dash"
    release_frames = 0
    head_reach = 36
    RANGE = 450                                     # distância máxima da linha do gol adversário

    def use(self, user, match):
        if match.possessor is not user or getattr(match, "dunk", None) is not None:
            return False
        return super().use(user, match)

    def activate(self, user, match):
        if abs(match.goal_x(1 - user.team) - user.x) > self.RANGE:
            return False
        match.add_effect(Dunk(user, match))
        match.burst(user.x, user.y + 10, (84, 162, 222), 16, speed=5)
        return True

    def worth_using(self, user, match):
        return match.possessor is user and abs(match.goal_x(1 - user.team) - user.x) < self.RANGE - 40


class Hackear(SoccerPower):
    """Albeguinio: digita no notebook e os adversários ficam travados (e perdem a bola)."""
    name = "HACK"
    description = "Digita e trava os adversários por 2,5s."
    cooldown = 26 * config.FPS                      # trava o time todo: recarga longa
    sound = "barrier"
    TYPING = round(0.6 * config.FPS)
    FREEZE = round(2.5 * config.FPS)

    def activate(self, user, match):
        from .entities import Hack
        match.add_effect(Hack(user, self.TYPING, self.FREEZE))
        return True

    def worth_using(self, user, match):
        owner = match.possessor
        ball = match.ball
        if owner is not None and owner.team != user.team:
            return abs(ball.x - match.goal_x(user.team)) < 600       # só quando o ataque já chegou perto
        return owner is None and any(f.distance_to(ball) < 120 for f in match.foes_of(user)) \
            and user.distance_to(ball) > 200


class ExoBola(SoccerPower):
    """Borba Jr: com o exoesqueleto ninguém toma a bola dele, quem trombar nele cai e o corpo
    blindado segura qualquer chute."""
    name = "EXOESQUELETO"
    description = "4s: ninguém toma a bola, quem tromba cai e o chute para nele."
    cooldown = 15 * config.FPS
    sound = "barrier"
    FRAMES = 4 * config.FPS

    def activate(self, user, match):
        from .abilities import start_exo
        start_exo(user, match, self.FRAMES)
        return True

    def worth_using(self, user, match):
        ball = match.ball
        if match.possessor is user:
            return any(user.distance_to(f) < 140 for f in match.foes_of(user))
        coming = (ball.vx < -5) if user.team == 0 else (ball.vx > 5)
        return coming and abs(ball.x - match.goal_x(user.team)) < 700 and user.distance_to(ball) < 300


class SessaoEmGrupo(SoccerPower):
    """Marião: a Sessão no futebol. Ela e o time inteiro recuperam o fôlego e arrancam por 3s."""
    name = "SESSÃO EM GRUPO"
    description = "Ela e o time recuperam o fôlego e correm mais rápido por 3s."
    cooldown = 14 * config.FPS
    sound = "magia"

    def activate(self, user, match):
        for f in [user] + match.mates_of(user):
            f.stamina = 1.0
            f.exhausted = False
            f.sprint_timer = max(f.sprint_timer, 3 * config.FPS)
            match.burst(f.x, f.y - 20, (236, 214, 255), 8, speed=2.5)
        match.popup(user.x, user.y - 84, "SESSÃO!", (190, 120, 255))
        return True

    def worth_using(self, user, match):
        return user.stamina < 0.4 or match.touching(user, 10)


SOCCER_POWERS = {
    "guerreiro": Zagueirao,
    "atirador": ChuteCerteiro,
    "tanque": MuralhaDoGol,
    "ninja": Sombra,
    "velocista": Arrancada,
    "aryel": GrauDeMoto,
    "fantasma": BolaFantasma,
    "tita": Gigante,
    "pirata": GanchoNaBola,
    "geada": Congelar,
    "aryel_corrompido": BombaSombria,
    "faisca": DribleMagico,
    "trovao": ChuteTrovao,
    "ginga": Caneta,
    "matador": FaroDeGol,
    "paredao": Antecipacao,
    "cauanzera": Enterrada,
    "albeguinio": Hackear,
    "borba": ExoBola,
    "borba_corrompido": ExoBola,
    "albeguinio_corrompido": Hackear,    "cauanzera_corrompido": Enterrada,
    "mariao": SessaoEmGrupo,
}


def create_power(stats):
    return SOCCER_POWERS[stats.key]()
