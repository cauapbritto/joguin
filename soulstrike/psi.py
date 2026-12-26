"""Marião, a psicóloga da turma: as ondas do Capacete Psi e a habilidade Sessão.

Capacete Psi (arma de longe, de segurar para carregar como o arco):
- toque rápido: onda pequena que deixa o alvo lento;
- meia carga: o alvo anda com o controle invertido por 2,5 s;
- carga cheia: o alvo fica parado 1 s e depois mais 3 s sem conseguir atacar nem usar nada.
O mesmo alvo não pode ser travado de novo logo em seguida (IMMUNE).

Sessão (habilidade): uma aura em volta dela; ela e os amigos que estiverem perto ficam mais fortes
(fúria), mais rápidos (embalo) e curam um pouco. É suporte: no 1 x 1 fortalece só ela.
"""
import math

import pygame

from . import config
from .abilities import ABILITIES, Ability, _dmg
from .entities import Entity, Particle, hostile
from .projectiles import PROJECTILES, Projectile

PSI, PSI_L, PSI_D = (190, 120, 255), (236, 214, 255), (100, 56, 170)

HALF = 0.45                          # a partir daqui a onda inverte o controle
FULL = 0.99                          # carga cheia: trava e deixa sem atacar
SLOW = round(1.5 * config.FPS)
CONFUSE = round(2.5 * config.FPS)
LOCK = config.FPS                    # parado
MUTE = 3 * config.FPS                # sem atacar (conta junto com o tempo parado)
IMMUNE = 6 * config.FPS              # depois de travado, o mesmo alvo não trava de novo por um tempo


def apply_wave(target, power, match):
    """O que a onda faz em quem ela pega, conforme a carga. Devolve o texto que aparece."""
    if power >= FULL:
        frame = getattr(match, "frame", 0)
        if frame >= getattr(target, "psi_immune_until", -1):
            target.psi_immune_until = frame + IMMUNE
            target.stun(LOCK)
            target.mute(MUTE)
            return "TRAVADO!"
        target.confuse(CONFUSE)                 # acabou de ser travado: só inverte
        return "CONFUSO!"
    if power >= HALF:
        target.confuse(CONFUSE)
        return "CONFUSO!"
    target.slow(SLOW)
    return None


class PsiWave(Projectile):
    """Onda mental do Capacete Psi: um arco lilás que cresce enquanto voa."""
    muzzle = 18

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.radius = 6 + round(6 * self.power)

    @staticmethod
    def speed_for(weapon, power):
        return weapon.bullet_speed * (0.9 + 0.3 * power)

    def on_launch(self, match):
        match.burst(self.x, self.y, PSI, 3 + round(8 * self.power), speed=2.5)

    def on_hit(self, target, match):
        word = apply_wave(target, self.power, match)
        match.burst(target.x, target.y - 18, PSI_L, 6 + round(8 * self.power), speed=3)
        if word:
            match.popup(target.x, target.y - 64, word, PSI)

    def on_wall(self, wall, match):
        match.burst(self.x, self.y, PSI, 5, speed=2)
        return False

    def update(self, match):
        super().update(match)
        if self.age % 3 == 0:
            match.particles.append(Particle(self.x, self.y, -self.vx * 0.05, -self.vy * 0.05, PSI_D, 10, 2))

    def draw(self, surf, camera):
        sx, sy = self.x - camera.x, self.y - camera.y
        ang = math.atan2(self.vy, self.vx)
        grow = min(1.0, self.age / 12)
        for k, color in enumerate((PSI_D, PSI, PSI_L)):
            r = self.radius * (1.0 + 0.8 * grow) + 4 - k * 4
            if r <= 1:
                continue
            rect = pygame.Rect(0, 0, round(r * 2), round(r * 2))
            rect.center = (round(sx - math.cos(ang) * k * 3), round(sy - math.sin(ang) * k * 3))
            pygame.draw.arc(surf, color, rect, -ang - 1.1, -ang + 1.1, 2 if k else 3)
        if self.power >= FULL and self.age % 4 < 2:            # carga cheia: o Ψ no meio da onda
            x, y = round(sx), round(sy)
            surf.fill(PSI_L, (x - 3, y - 3, 1, 3))
            surf.fill(PSI_L, (x + 3, y - 3, 1, 3))
            surf.fill(PSI_L, (x - 3, y, 7, 1))
            surf.fill(PSI_L, (x, y - 4, 1, 8))


PROJECTILES["psi"] = PsiWave


# ── Sessão ────────────────────────────────────
class SessionAura(Entity):
    """O círculo lilás da Sessão que fica em volta dela enquanto a aura vale."""

    def __init__(self, owner, frames, radius):
        super().__init__(owner.x, owner.y)
        self.owner, self.life, self.total, self.radius = owner, frames, frames, radius

    def update(self, match):
        self.x, self.y = self.owner.x, self.owner.y
        self.life -= 1
        if self.life <= 0:
            self.alive = False

    def draw(self, surf, camera):
        t = 1 - self.life / self.total
        r = round(self.radius * min(1.0, t * 6))
        cx, cy = round(self.x - camera.x), round(self.y - camera.y + 18)
        rect = pygame.Rect(0, 0, r * 2, round(r * 0.8))
        rect.center = (cx, cy)
        if rect.w > 4:
            pygame.draw.ellipse(surf, PSI, rect, 2)
            if self.life % 20 < 10:
                pygame.draw.ellipse(surf, PSI_L, rect.inflate(-10, -6), 1)


class Sessao(Ability):
    """Marião: Sessão. Ela e os amigos perto ganham fúria e embalo por 4 s e curam um pouco."""
    sound = "magia"
    cooldown_mult = 1.6
    RADIUS = 300
    FRAMES = 4 * config.FPS
    HEAL = 12

    def activate(self, user, match, target):
        circle = [f for f in match.fighters
                  if f.alive_in_match and not hostile(user, f) and user.distance_to(f) <= self.RADIUS]
        if user not in circle:
            circle.append(user)
        for f in circle:
            f.fury_timer = max(f.fury_timer, self.FRAMES)
            f.haste_timer = max(f.haste_timer, self.FRAMES)
            heal = _dmg(user, self.HEAL)
            if f.hp < f.max_hp:
                f.hp = min(f.max_hp, f.hp + heal)
                match.popup(f.x, f.y - 70, f"+{heal}", (120, 240, 150))
            match.burst(f.x, f.y - 20, PSI_L, 8, speed=2.5)
        match.add_effect(SessionAura(user, self.FRAMES, self.RADIUS // 2))
        match.popup(user.x, user.y - 84, "SESSÃO!", PSI)

    def worth_using(self, user, target, dist):
        return dist < 360 or user.hp < user.max_hp * 0.6


ABILITIES["mariao"] = Sessao
