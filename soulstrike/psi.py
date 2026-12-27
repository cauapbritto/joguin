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


HELMET = "Capacete Psi"
HELMET_TOP = 10                      # o quadro do capacete começa 10 px (4 de arte + margem) acima da cabeça
_helmet_art = {}


def helmet_image(direction, color=None):
    """O capacete vestido, visto da direção (a esquerda é a direita espelhada), ou None.
    Com ``color``, as partes lilases (faixa e joia) saem na cor do personagem."""
    if color is not None:
        key = (direction, tuple(color))
        if key not in _helmet_art:
            base = helmet_image(direction)
            _helmet_art[key] = None if base is None else _tint(base, color)
        return _helmet_art[key]
    if direction not in _helmet_art:
        side = "direita" if direction == "esquerda" else direction
        path = config.ASSETS_DIR / "weapons" / f"capacete_psi_cabeca_{side}.png"
        try:
            img = pygame.image.load(str(path))
            if pygame.display.get_surface() is not None:
                img = img.convert_alpha()
        except (OSError, pygame.error):
            img = None
        if img is not None and direction == "esquerda":
            img = pygame.transform.flip(img, True, False)
        _helmet_art[direction] = img
    return _helmet_art[direction]


def _tint(img, color):
    """O capacete todo na cor dada: a faixa e a joia na cor cheia, o metal num tom claro dela,
    mantendo a luz e a sombra de cada pixel (contorno escuro e brilho branco ficam)."""
    out = img.copy()
    w, h = out.get_size()
    light = tuple(round(c + (255 - c) * 0.45) for c in color[:3])
    for y in range(h):
        for x in range(w):
            r, g, b, a = out.get_at((x, y))
            avg = (r + g + b) / 3
            if a == 0 or avg < 70 or min(r, g, b) >= 250:
                continue
            if b > g + 30 and b >= r:                       # lilás: faixa e joia
                k, base = avg / 188, color
            else:                                           # metal
                k, base = avg / 222, light
            out.set_at((x, y), (*(max(0, min(255, round(c * k))) for c in base[:3]), a))
    return out


def helmet_color(fighter):
    """Na Marião o capacete é lilás; em quem pegar o dela, fica na cor do personagem."""
    stats = getattr(fighter, "stats", None)
    if stats is None or getattr(stats, "key", "") == "mariao":
        return None
    return stats.color


def wears_helmet(fighter):
    """Quem tem a folha com a cabeça marcada (todos os heróis) veste o capacete na cabeça,
    não na mão: as ondas saem dele. Arte antiga, sem a cabeça marcada, segura na mão."""
    w = fighter.weapon
    sprites = getattr(fighter, "sprites", None)
    return (w is not None and w.name == HELMET and getattr(fighter, "armed", True)
            and getattr(sprites, "heads", None) is not None)


def draw_helmet(surf, fighter, base, direction, kind, index, scale, ticks):
    """Desenha o capacete na cabeça e, carregando, os anéis da mente saindo dele."""
    spot = fighter.sprites.head(direction, kind, index)
    img = helmet_image(direction, helmet_color(fighter))
    if spot is None or img is None:
        return
    cx, top = base[0] + spot[0] * scale, base[1] + spot[1] * scale
    if scale != 1.0:
        img = pygame.transform.scale(img, (round(img.get_width() * scale), round(img.get_height() * scale)))
    surf.blit(img, img.get_rect(midtop=(round(cx), round(top - HELMET_TOP * scale))))
    charge = getattr(fighter, "bow_draw", 0)
    if charge > 0:                              # concentrando: anéis lilases saindo da joia
        from .fighter import BOW_FULL
        t = min(1.0, charge / BOW_FULL)
        gem = (round(cx), round(top - 2 * scale))
        tint = helmet_color(fighter)
        main, dark, bright = (PSI, PSI_D, PSI_L) if tint is None else (
            tint, tuple(c // 2 for c in tint[:3]), tuple(round(c + (255 - c) * 0.6) for c in tint[:3]))
        for k in range(1 + round(2 * t)):
            r = 4 + ((ticks * (1 + t) + k * 7) % 18)
            color = bright if t >= FULL and (ticks // 3) % 2 else (main if k % 2 == 0 else dark)
            pygame.draw.circle(surf, color, gem, round(r * scale), 1)
        pygame.draw.circle(surf, bright, gem, 2 + round(2 * t))


def head_lift(fighter):
    """Quanto a joia do capacete fica acima do ponto de onde os tiros saem (None sem capacete)."""
    if not wears_helmet(fighter):
        return None
    direction = fighter._direction()
    spot = fighter.sprites.head(direction, "psi", 0)
    if spot is None:
        return None
    from .fighter import FEET
    return max(0.0, -(FEET + 2 + spot[1] - 2) - 4)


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
        self.lift = 0.0                         # saiu do capacete: começa na altura da cabeça e desce

    @classmethod
    def launch(cls, match, owner, weapon, direction, damage, target=None, power=1.0, explosive=False):
        lift = head_lift(owner)
        if lift is None:
            return super().launch(match, owner, weapon, direction, damage, target, power, explosive)
        dx, dy = direction
        proj = cls(owner, weapon, owner.x + dx * 6, owner.y + dy * 6 - 4, dx, dy, cls.speed_for(weapon, power),
                   damage, target, power, explosive)
        proj.lift = lift
        proj.on_launch(match)
        return proj

    def _draw_y(self):
        return self.y - self.lift * max(0.0, 1 - self.age / 14)

    @staticmethod
    def speed_for(weapon, power):
        return weapon.bullet_speed * (0.9 + 0.3 * power)

    def on_launch(self, match):
        match.burst(self.x, self._draw_y(), PSI, 3 + round(8 * self.power), speed=2.5)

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
            match.particles.append(Particle(self.x, self._draw_y(), -self.vx * 0.05, -self.vy * 0.05, PSI_D, 10, 2))

    def draw(self, surf, camera):
        sx, sy = self.x - camera.x, self._draw_y() - camera.y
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
