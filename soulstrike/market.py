"""Mercado da campanha: almas, a loja e o ferreiro.

Cada inimigo derrotado solta almas. Cada jogador tem a sua carteira: quem deu o golpe final leva
a maior parte e os outros vivos ganham um pouco, para ninguém ficar sem nada. Na volta
da Masmorra 1, o acampamento tem duas bancas perto da fogueira: a LOJA (poção, energia, a vitrine com duas
armas de outros heróis, arma surpresa, trocar as melhorias do fim da fase e continue) e o FERREIRO, que sobe a arma de +1 até +3
(+15% de dano e pente maior a cada nível) e, no +3, põe um encanto: fogo, gelo ou raio.
Perto da banca, ATACAR abre o menu; para cima e para baixo escolhe, ATACAR compra, ESQUIVA fecha.
Com a banca aberta, o celular do jogador mostra a mesma lista (snapshot) e pede a compra pelo id
fixo de cada linha (Entry.key), em CoopMatch.phone_shop. Cada linha leva também o que o celular
desenha (Entry.info): a imagem da arma e, no ferreiro, a arma de agora e no que ela vira.
"""
import math
import random

import pygame

from . import config, pecas, theme
from .data import BAG_SIZE, CHARACTERS, duel_arsenal, rarity, rarity_color
from .entities import Entity, Particle, Wall

SOULS = {"comum": 3, "elite": 12, "chefe": 60}      # almas por inimigo derrotado (quem deu o golpe final)
SHARE = {"comum": 1, "elite": 4, "chefe": 60}       # ... e para cada um dos outros vivos
VITRINE = 2                                         # armas de outros heróis à mostra na loja
VITRINE_COST = 40
SURPRISE_COST = 25                                  # ARMA SURPRESA: uma arma qualquer cai no chão
ENERGY_COST = 20                                    # ENERGIA: mesmo preço da poção...
ENERGY_REFILL = 100                                 # ... e enche metade da barra (200), como a poção na vida
MARIAO_DISCOUNT = 0.85                              # a Marião é empreendedora: 15% de desconto na loja
GIFT = 20                                           # DOAR: almas passadas a um companheiro
FORGE_COST = (40, 80, 140)                          # +1, +2, +3
FORGE_DAMAGE = 0.15                                 # dano a mais por nível
FORGE_MAG = 0.2                                     # pente a mais por nível
MAX_LEVEL = len(FORGE_COST)
MAX_REROLLS = 3
ENCHANTS = {
    "fogo": ("FOGO", "queima aos poucos", (250, 140, 60)),
    "gelo": ("GELO", "deixa lento", (150, 212, 240)),
    "raio": ("RAIO", "pula para outro inimigo", (246, 214, 70)),
}
BURN_FRAMES = 2 * config.FPS
BURN_TICK = 20
CHAIN_RANGE = 220
SOUL_COLOR = (200, 170, 255)
# desafios da campanha: uma maldição opcional por fase, escolhida no altar do acampamento
CURSES = {
    "rapidos": ("INIMIGOS RÁPIDOS", "inimigos 25% mais rápidos"),
    "fortes": ("INIMIGOS FORTES", "inimigos com 30% mais vida"),
    "sem_vida": ("SEM ITENS DE VIDA", "inimigos não deixam cair vida"),
}
CURSE_SPEED = 1.25
CURSE_HP = 1.3
CURSE_COLOR = (190, 90, 230)
STICK = 0.55


def forge_of(fighter, weapon):
    """(nível, encanto) da arma no ferreiro deste lutador."""
    level, enchant = getattr(fighter, "forge", {}).get(weapon.name, (0, None))
    return level, enchant


def weapon_label(fighter, weapon):
    level, enchant = forge_of(fighter, weapon)
    name = weapon.name.upper()
    if level:
        name += f" +{level}"
    if enchant:
        name += f" {ENCHANTS[enchant][0]}"
    return name


def hexcolor(color):
    return "#%02x%02x%02x" % tuple(color[:3])


def owner_of(weapon):
    """Nome do herói dono desta arma comum ("" se não é de ninguém)."""
    hero = next((c for c in CHARACTERS if weapon in c.weapons), None)
    return hero.name.upper() if hero is not None else ""


def mag_at(fighter, weapon, level):
    """Pente cheio desta arma no nível ``level`` do ferreiro (0 = sem pente)."""
    from . import energia
    if weapon.is_melee or weapon.mag <= 0 or energia.uses_energy(fighter, weapon):
        return 0
    return max(1, round(weapon.mag * getattr(fighter, "ammo_mult", 1.0) * (1 + FORGE_MAG * level)))


def weapon_card(fighter, weapon, level=None, enchant=None):
    """Uma arma como o celular desenha: imagem, raridade, tipo, dano, pente e energia por tiro."""
    from . import energia
    from .weapon_art import icon_file
    if level is None:
        level, enchant = forge_of(fighter, weapon)
    return {
        "name": weapon.name.upper(), "icon": icon_file(weapon.name), "rarity": rarity(weapon).upper(),
        "color": hexcolor(rarity_color(weapon)), "melee": weapon.is_melee, "level": level,
        "enchant": ENCHANTS[enchant][0] if enchant else None,
        "damage": round(weapon.damage * (1 + FORGE_DAMAGE * level)),
        "mag": mag_at(fighter, weapon, level),
        "energy": energia.shown_cost(fighter, weapon) if energia.enabled(fighter) else None,
    }


def soul_tier(kind):
    """comum, elite ou chefe."""
    if kind == "chefe":
        return "chefe"
    if kind.startswith("sombra:"):
        return "elite"
    from .enemies import CREATURES
    creature = CREATURES.get(kind)
    return "elite" if creature is not None and creature.elite else "comum"


def souls_for(kind):
    return SOULS[soul_tier(kind)]


def soul_split(kind, killer, alive):
    """Quanto cada jogador ganha: {slot: almas}. ``killer`` é o slot de quem deu o golpe final
    (None se o inimigo morreu sem dono: aí todo mundo ganha a parte dos outros)."""
    tier = soul_tier(kind)
    out = {slot: SHARE[tier] for slot in alive}
    if killer is not None:
        out[killer] = SOULS[tier]
    return out


# ─────────────────────────────────────────────
#  Encantos (chamado quando a arma acerta)
# ─────────────────────────────────────────────
def enchant_hit(owner, weapon, target, match, damage):
    if weapon is None or not getattr(owner, "forge", None):
        return
    _, enchant = forge_of(owner, weapon)
    if enchant == "fogo":
        target.burn(owner, max(1, round(damage * 0.15)), BURN_FRAMES)
    elif enchant == "gelo":
        target.slow(round(1.2 * config.FPS))
    elif enchant == "raio":
        others = [e for e in match.opponents_of(owner) if e is not target and e.alive_in_match
                  and e.distance_to(target) < CHAIN_RANGE]
        if others:
            other = min(others, key=target.distance_to)
            if other.take_damage(max(1, round(damage * 0.5)), target.x, target.y, attacker=owner, match=match):
                from .projectiles import LightningArc
                match.add_effect(LightningArc([(target.x, target.y - 20), (other.x, other.y - 20)]))


# ─────────────────────────────────────────────
#  Bancas
# ─────────────────────────────────────────────
class Stall(Entity):
    """Banca do mercado (loja ou ferreiro)."""

    REACH = 74
    NAMES = {"loja": "LOJA", "ferreiro": "FERREIRO", "altar": "ALTAR DAS MALDIÇÕES"}

    @property
    def title(self):
        return "LOJINHA" if self.mini else self.NAMES[self.kind]

    def __init__(self, kind, x, y, style=None, mini=False, chapter=1):
        super().__init__(x, y)
        self.kind = kind
        self.chapter = pecas.chapter_of(chapter)    # a banca e quem atende mudam por capítulo
        self.mini = mini                # lojinha da sala inicial: só poção, energia, continue e doar
        self.style = style              # "lag": máquina de venda, bancada de solda e servidor com o fragmento
        self.age = 0
        self.stock = None               # loja: as armas da vitrine (sorteadas na primeira vez que abre)
        self.sold = set()               # ... e as que alguém já levou
        wide = 96 if self._art() else 68
        self.wall = Wall(round(x) - wide // 2, round(y) - 10, wide, 22, visible=False)

    @property
    def sort_y(self):
        return self.y

    def _art(self):
        """As duas camadas da banca desenhada (None no altar ou sem a arte)."""
        if self.kind == "altar":
            return None
        back = pecas.image(f"banca_{self.kind}_{self.chapter}_tras")
        front = pecas.image(f"banca_{self.kind}_{self.chapter}_frente")
        return (back, front) if back and front else None

    def _spark_at(self):
        """Onde sai a faísca do trabalho do ferreiro (na bigorna, na solda, no cristal...)."""
        if not self._art():
            return (10, -30) if self.style == "lag" else (14, -26)
        return {1: (24, -50), 2: (20, -44), 3: (-22, -42), 4: (0, -44)}[self.chapter]

    def can_use(self, fighter):
        return fighter.alive_in_match and fighter.distance_to(self) < self.REACH

    def update(self, match):
        self.age += 1
        if self.style == "lag":
            if self.kind == "ferreiro" and self.age % 30 == 0:  # faísca azul da solda
                dx, dy = self._spark_at()
                for _ in range(5):
                    match.particles.append(Particle(self.x + dx, self.y + dy, random.uniform(-1.8, 1.8),
                                                    random.uniform(-2.2, -0.6), (150, 210, 255), 14, 2, gravity=0.12))
            elif self.kind == "altar" and self.age % 6 == 0:
                match.particles.append(Particle(self.x + random.uniform(-5, 5), self.y - 60, random.uniform(-0.3, 0.3),
                                                random.uniform(-1.2, -0.6), CURSE_COLOR, 20, 3))
            return
        if self.kind == "ferreiro" and self.age % 40 == 0:      # faísca da bigorna
            dx, dy = self._spark_at()
            color = {3: (255, 150, 220), 4: (255, 236, 150)}.get(self.chapter, (255, 200, 90))
            for _ in range(4):
                match.particles.append(Particle(self.x + dx, self.y + dy, random.uniform(-1.6, 1.6),
                                                random.uniform(-2.4, -0.8), color, 16, 2, gravity=0.12))
        elif self.kind == "altar" and self.age % 6 == 0:
            match.particles.append(Particle(self.x + random.uniform(-6, 6), self.y - 36, random.uniform(-0.3, 0.3),
                                            random.uniform(-1.2, -0.6), CURSE_COLOR, 20, 3))
        elif self.kind == "loja" and self.age % 60 == 0:
            match.particles.append(Particle(self.x + random.uniform(-20, 20), self.y - 30, 0, -0.5,
                                            SOUL_COLOR, 30, 3))

    def draw(self, surf, camera):
        sx, sy = round(self.x - camera.x), round(self.y - camera.y)
        art = self._art()
        if art:
            self._draw_art(surf, sx, sy, *art)
            return
        pygame.draw.ellipse(surf, (10, 8, 12), (sx - 40, sy + 2, 80, 14))
        if self.style == "lag":
            self._draw_lag(surf, sx, sy)
            return
        if self.kind == "altar":
            surf.fill((40, 36, 48), (sx - 26, sy - 26, 52, 28))         # pedra
            surf.fill((80, 74, 92), (sx - 26, sy - 28, 52, 6))
            surf.fill((60, 54, 70), (sx - 18, sy - 22, 36, 2))
            flick = round(2 * math.sin(self.age * 0.3))
            pygame.draw.polygon(surf, (120, 50, 170), [(sx - 8, sy - 28), (sx, sy - 48 - flick), (sx + 8, sy - 28)])
            pygame.draw.polygon(surf, (220, 170, 255), [(sx - 3, sy - 28), (sx, sy - 38 - flick), (sx + 3, sy - 28)])
            return
        # postes e toldo listrado
        stripes = ((70, 140, 90), (220, 214, 196)) if self.kind == "loja" else ((150, 50, 46), (60, 52, 60))
        for px in (sx - 32, sx + 28):
            surf.fill((60, 38, 24), (px, sy - 58, 4, 58))
        for k in range(8):
            surf.fill(stripes[k % 2], (sx - 36 + k * 9, sy - 66, 9, 12))
        surf.fill((40, 24, 18), (sx - 36, sy - 54, 72, 2))
        # balcão
        surf.fill((78, 46, 26), (sx - 34, sy - 22, 68, 24))
        surf.fill((128, 78, 42), (sx - 34, sy - 24, 68, 6))
        surf.fill((160, 104, 58), (sx - 34, sy - 24, 68, 2))
        if self.kind == "loja":
            for k, color in enumerate(((210, 60, 60), (110, 170, 255), (210, 60, 60))):    # poções
                x = sx - 20 + k * 14
                surf.fill((230, 230, 240), (x + 2, sy - 34, 4, 3))
                surf.fill(color, (x, sy - 31, 8, 8))
            pulse = 0.5 + 0.5 * math.sin(self.age * 0.1)
            surf.fill(tuple(round(c * (0.6 + 0.4 * pulse)) for c in SOUL_COLOR), (sx + 20, sy - 33, 6, 8))
        else:
            surf.fill((70, 70, 80), (sx + 2, sy - 34, 24, 6))           # bigorna
            surf.fill((110, 110, 124), (sx + 2, sy - 34, 24, 2))
            surf.fill((70, 70, 80), (sx + 10, sy - 28, 8, 4))
            surf.fill((120, 76, 40), (sx - 22, sy - 32, 14, 3))         # martelo
            surf.fill((90, 90, 100), (sx - 12, sy - 36, 6, 8))

    def _draw_art(self, surf, sx, sy, back, front):
        """A banca desenhada como os heróis: a parte de trás, quem atende (respirando; o ferreiro
        bate o martelo de vez em quando) e o balcão na frente."""
        shadow = pecas.shadow(116, 22)
        surf.blit(shadow, (sx - 58, sy - 6))
        ox, oy = sx - back.get_width() // 2, sy + 6 - back.get_height()
        surf.blit(back, (ox, oy))
        beat = self.age % 120
        if self.kind == "ferreiro" and beat < 24:
            npc = pecas.npc_frame(self.kind, self.chapter, "ataque", beat // 12)
        else:
            npc = pecas.npc_frame(self.kind, self.chapter, "parado", (self.age // 30) % 2)
        if npc:
            dx = pecas.NPC_DX.get((self.kind, self.chapter), 0)
            surf.blit(npc, (sx + dx - npc.get_width() // 2, oy + 82 - npc.get_height()))
        surf.blit(front, (ox, oy))
        if self.kind == "loja" and self.chapter == 2:     # a máquina de venda pisca a faixa de cima
            pulse = 0.5 + 0.5 * math.sin(self.age * 0.1)
            surf.fill(tuple(round(c * (0.6 + 0.4 * pulse)) for c in (64, 200, 230)), (ox + 10, oy + 10, 46, 2))

    def _draw_lag(self, surf, sx, sy):
        """As bancas na Lag Lobby: a loja é uma máquina de venda, o ferreiro uma bancada de solda
        e o altar um servidor com um pedaço do fragmento em cima."""
        if self.kind == "loja":
            surf.fill((30, 34, 44), (sx - 24, sy - 70, 48, 72))
            surf.fill((210, 216, 226), (sx - 22, sy - 68, 44, 68))
            surf.fill((40, 60, 80), (sx - 18, sy - 62, 28, 44))               # vitrine
            for row in range(4):
                for col in range(3):
                    color = ((210, 60, 60), (110, 170, 255), SOUL_COLOR)[(row + col) % 3]
                    surf.fill(color, (sx - 16 + col * 9, sy - 60 + row * 11, 6, 7))
            surf.fill((64, 200, 230), (sx + 12, sy - 62, 6, 10))              # botões
            surf.fill((30, 34, 44), (sx + 12, sy - 48, 6, 18))
            surf.fill((20, 22, 28), (sx - 18, sy - 14, 28, 8))                # onde cai o produto
            pulse = 0.5 + 0.5 * math.sin(self.age * 0.1)
            surf.fill(tuple(round(c * (0.6 + 0.4 * pulse)) for c in (64, 200, 230)), (sx - 22, sy - 70, 44, 2))
        elif self.kind == "ferreiro":
            surf.fill((70, 74, 84), (sx - 34, sy - 26, 68, 6))                # tampo de aço
            surf.fill((120, 126, 140), (sx - 34, sy - 26, 68, 2))
            for px in (sx - 30, sx + 26):
                surf.fill((50, 52, 60), (px, sy - 20, 4, 22))
            surf.fill((180, 60, 50), (sx - 28, sy - 12, 14, 12))              # cilindro de gás
            surf.fill((210, 90, 70), (sx - 28, sy - 12, 14, 2))
            surf.fill((40, 40, 46), (sx + 2, sy - 36, 20, 10))                # máscara de solda
            surf.fill((80, 160, 120), (sx + 6, sy - 33, 12, 3))
            if (self.age // 4) % 3:
                surf.fill((220, 240, 255), (sx + 10, sy - 30, 4, 4))         # brilho do arco
        else:
            surf.fill((24, 26, 32), (sx - 20, sy - 50, 40, 52))               # servidor
            surf.fill((50, 54, 64), (sx - 20, sy - 50, 40, 3))
            for y in range(sy - 44, sy - 2, 7):
                surf.fill((36, 40, 50), (sx - 17, y, 34, 5))
                for x in range(sx - 14, sx + 14, 6):
                    lit = (x + y + self.age // 6) % 3 == 0
                    surf.fill((170, 90, 230) if lit else (60, 40, 80), (x, y + 2, 2, 2))
            flick = round(2 * math.sin(self.age * 0.3))
            pygame.draw.polygon(surf, (120, 50, 170), [(sx - 7, sy - 50), (sx, sy - 70 - flick), (sx + 7, sy - 50)])
            pygame.draw.polygon(surf, (220, 170, 255), [(sx - 3, sy - 50), (sx, sy - 60 - flick), (sx + 3, sy - 50)])

    def draw_prompt(self, screen, camera, ui, frame, near):
        sx, sy = camera.to_screen(self.x, self.y - (128 if self._art() else 82))
        ui.text(screen, self.title, theme.XS, theme.BRASS, (round(sx), round(sy)))
        if near:
            color = theme.BRASS if (frame // 15) % 2 else theme.BONE
            ui.text(screen, "ATACAR: ABRIR", theme.XS, color, (round(sx), round(sy) + 12))


# ─────────────────────────────────────────────
#  Menu da banca (um por jogador)
# ─────────────────────────────────────────────
# o que quem atende fala no celular (uma frase por vez, sorteada quando a banca abre)
FALAS = {
    "mascate": ("Vitrine nova, chefe! Tudo de herói.", "Olha o preço, olha o preço!", "Leva duas, paga duas."),
    "ferreiro": ("Martelo quente! Qual eu afino?", "Traz que eu deixo nova.", "Fogo, gelo ou raio?"),
    "tecnico": ("Já tentou desligar e ligar?", "Garantia de 3 dias.", "Tá tudo no sistema."),
    "soldador": ("Três viram uma. Topa o risco?", "Solda forte, preço justo.", "Cuidado com a faísca!"),
    "atendente": ("Senha 47? Pode vir!", "Aceitamos almas no débito.", "Sorria, você está sendo atendido."),
    "esteticista": ("Um retoque nessa arma?", "Brilho garantido.", "Sua arma merece um spa."),
    "mordomo": ("O senhor deseja algo?", "Tudo com carimbo oficial.", "A casa agradece."),
    "ourives": ("Ouro de verdade, nada de lata.", "Cada pedra conta uma história.", "Lapido até alma."),
}


def npc_card(stall):
    """Quem atende na banca, para o celular desenhar com a falinha (None no altar)."""
    name = pecas.NPCS.get((stall.kind, pecas.chapter_of(stall.chapter)))
    if not name:
        return None
    lines = FALAS.get(name, ("",))
    return {"name": name, "label": name.upper().replace("TECNICO", "TÉCNICO"),
            "fala": lines[(int(stall.x) // 7 + int(stall.y) // 11) % len(lines)]}


class Entry:
    """Uma linha do menu. ``key`` é o id fixo que o celular usa para pedir a compra."""

    def __init__(self, label, cost, desc, ok, action, color=theme.BONE, key=None, info=None):
        self.label, self.cost, self.desc, self.ok, self.action, self.color = label, cost, desc, ok, action, color
        self.key = key or label
        self.info = info                # o que o celular mostra a mais (imagem, antes e depois)


class MarketMenu:
    def __init__(self, match, fighter, stall):
        self.match = match
        self.fighter = fighter
        self.stall = stall
        self.index = 0
        self.age = 0
        self._last = 0

    @property
    def run(self):
        return self.match.run

    def entries(self):
        if self.stall.kind == "altar":
            return self._altar()
        out = self._shop() if self.stall.kind == "loja" else self._forge()
        mult = getattr(self.run, "price_mult", 1.0)          # Ibrahin e Borba: tudo mais caro
        if self.stall.kind == "loja" and getattr(self.fighter.stats, "key", "") == "mariao":
            mult *= MARIAO_DISCOUNT                            # Marião, a empreendedora: desconto na loja
        if mult != 1.0:
            for e in out:
                if e.cost > 0:
                    e.cost = round(e.cost * mult)
        return out

    def _altar(self):
        run = self.run
        out = []
        for key, (name, desc) in CURSES.items():
            label = ("> " if run.curse == key else "") + name
            out.append(Entry(label, 0, desc + " · +1 melhoria no fim", True,
                             lambda key=key: self._curse(key), CURSE_COLOR, f"maldicao:{key}"))
        out.append(Entry(("> " if run.curse is None else "") + "SEM MALDIÇÃO", 0, "a fase normal", True,
                         lambda: self._curse(None), key="maldicao:nenhuma"))
        return out

    def _curse(self, key):
        self.run.curse = key
        self.match.camera.shake(3 if key else 0)
        return CURSES[key][0] if key else "SEM MALDIÇÃO"

    def _shop(self):
        f, run = self.fighter, self.run
        full = f.hp >= f.max_hp
        used = run.rerolls[f.slot]
        potion = [Entry("POÇÃO DE VIDA", 20, "cura metade da vida", not full, self._potion, key="pocao",
                        info={"sub": "VIDA CHEIA" if full else "CURA METADE"})]
        potion += self._energy_entry()
        gifts = [Entry(f"DOAR {GIFT} > {m.label}", GIFT, f"passa {GIFT} almas para {m.label}", True,
                       lambda m=m: self._gift(m), m.color, f"doar:{m.slot}")
                 for m in self.match.players if m is not f]
        if self.stall.mini:            # lojinha da sala inicial: a loja completa fica no corredor
            return potion + [self._continue_entry()] + gifts
        return potion + self._vitrine() + [
            Entry("ARMA SURPRESA", SURPRISE_COST, "uma arma de outro herói cai no chão", True, self._weapon,
                  key="arma", info={"sub": "CAI NO CHÃO"}),
            Entry("TROCAR MELHORIAS", 25, "no fim da fase, TROCAR ARMA sorteia de novo",
                  used < MAX_REROLLS, self._reroll, key="trocar",
                  info={"sub": f"{used} DE {MAX_REROLLS} USADAS"}),
            self._continue_entry(),
            self._gear_entry(),
        ] + gifts

    def _gear_entry(self):
        from . import equipamento
        return Entry("EQUIPAMENTO SURPRESA", equipamento.SHOP_COST, "um equipamento cai no chão", True,
                     self._gear, (120, 230, 140), "equipamento", {"sub": "CAI NO CHÃO"})

    def _gear(self):
        from . import equipamento
        held = {p.gear for p in self.match.players} | {g.key for g in self.match.gear_items}
        s = self.stall
        self.match.drop_gear(s, equipamento.pick_random(held), at=(s.x, s.y + 56), start=(s.x, s.y - 30))

    def _energy_entry(self):
        """ENERGIA: enche metade da barra das armas fortes (só na campanha, onde a barra existe)."""
        from . import energia
        f = self.fighter
        if not energia.enabled(f):
            return []
        full = f.energy >= f.energy_max
        return [Entry("ENERGIA", ENERGY_COST, f"+{ENERGY_REFILL} de energia para as armas fortes", not full,
                      self._energy, energia.ENERGY_COLOR, "energia",
                      {"sub": "ENERGIA CHEIA" if full else f"+{ENERGY_REFILL} ENERGIA"})]

    def _continue_entry(self):
        run = self.run
        return Entry("CONTINUE", 120, "uma vida a mais para o grupo", run.continues < 3, self._continue,
                     key="continue", info={"sub": "O GRUPO JÁ TEM 3" if run.continues >= 3 else "VIDA PRO GRUPO"})

    def stock(self):
        """As armas da vitrine: uma de tiro e uma de perto de outros heróis, que ninguém do grupo
        tem. Sorteadas na primeira vez que alguém abre a loja e iguais para todo mundo."""
        stall = self.stall
        if stall.stock is None:
            held = {w.name for p in self.match.players for w in p.weapons}
            out = []
            for pool in duel_arsenal():
                free = [w for w in pool if w.name not in held] or list(pool)
                out.append(random.choice(free))
            stall.stock = out[:VITRINE]
        return stall.stock

    def _vitrine(self):
        f = self.fighter
        out = []
        for w in self.stock():
            owner = owner_of(w)
            sold = w.name in self.stall.sold
            mine = any(x.name == w.name for x in f.weapons)
            bag = f.bag if f.bag is not None else list(f.weapons)
            swap = f.weapon if len(bag) >= f.bag_size and bag else None
            sub = "VENDIDA" if sold else "VOCÊ JÁ TEM" if mine else f"DONO: {owner}"
            desc = (f"troca por: {swap.name.lower()} (a da mão fica no chão)" if swap is not None
                    else "entra na vaga livre da bolsa")
            usable = True
            info = {"type": "arma", "sub": sub, "owner": owner, "weapon": weapon_card(f, w),
                    "out": weapon_card(f, swap) if swap is not None else None}
            out.append(Entry(w.name.upper(), VITRINE_COST, desc, not sold and not mine and usable,
                             lambda w=w: self._buy_weapon(w), rarity_color(w), f"vitrine:{w.name}", info))
        return out

    def _buy_weapon(self, weapon):
        """Arma da vitrine: vai para a bolsa e para a mão; com a bolsa cheia, a da mão fica no chão,
        na frente da banca."""
        s = self.stall
        s.sold.add(weapon.name)
        self.match.give_common(self.fighter, weapon, drop_at=(s.x, s.y + 56))
        return weapon.name.upper()

    def _forge(self):
        f = self.fighter
        out = []
        for w in f.weapons:
            level, enchant = forge_of(f, w)
            color = rarity_color(w)
            now = weapon_card(f, w, level, enchant)
            if level >= MAX_LEVEL:
                out.append(Entry(weapon_label(f, w), 0, "no máximo", False, None, color, f"max:{w.name}",
                                 {"type": "forja", "group": w.name, "weapon": now, "next": None}))
            elif level == MAX_LEVEL - 1:
                for key, (name, desc, ecolor) in ENCHANTS.items():
                    info = {"type": "encanto", "group": w.name, "weapon": now,
                            "next": weapon_card(f, w, level + 1, key),
                            "enchant": {"key": key, "name": name, "desc": desc.upper(), "color": hexcolor(ecolor)}}
                    out.append(Entry(f"{w.name.upper()} +3 {name}", FORGE_COST[level], desc, True,
                                     lambda w=w, key=key: self._upgrade(w, key), ecolor, f"encanto:{w.name}:{key}",
                                     info))
            else:
                out.append(Entry(f"{weapon_label(f, w)} > +{level + 1}", FORGE_COST[level],
                                 "+15% de dano e pente maior", True, lambda w=w: self._upgrade(w), color,
                                 f"forja:{w.name}:{level + 1}",
                                 {"type": "forja", "group": w.name, "weapon": now,
                                  "next": weapon_card(f, w, level + 1, enchant)}))
        fusion = self._fusion_entry()
        if fusion is not None:
            out.append(fusion)
        out.append(self._book_entry())
        return out

    def _book_entry(self):
        """Livro de receitas: quantas forjadas a turma já descobriu e a dica da próxima."""
        from .forged import FORGED, discovered, recipe_book
        known = discovered()
        rows = recipe_book(known)
        missing = [r for r in rows if r[0] == "???"]
        page = self.__dict__.setdefault("book_page", 0)
        if missing:
            name, kind, tip = missing[page % len(missing)]
            desc = f"dica ({kind.lower()}): {tip}"
        else:
            desc = "todas descobertas!"
        return Entry(f"LIVRO DE RECEITAS {len(known & set(FORGED))}/{len(FORGED)}", 0, desc, bool(missing),
                     self._next_hint, theme.BRASS, "livro")

    def _next_hint(self):
        self.book_page = self.__dict__.get("book_page", 0) + 1
        return "OUTRA DICA"

    def _fusion_entry(self):
        """Fusão: as três armas da bolsa viram uma forjada (uma vez por mercado; forjada não entra
        em outra fusão). Precisa da bolsa cheia."""
        from .forged import FORGED, FUSION_COST, discovered, preview_text, recipe
        f, run = self.fighter, self.run
        bag = f.bag or []
        if len(bag) < BAG_SIZE or any(w.forjada for w in bag[:BAG_SIZE]):
            return None
        bag = bag[:BAG_SIZE]                        # com a Mochila Grande, a 4ª fica de fora
        from .forged import kind_label
        key, level, enchant = recipe(bag, f)
        known = key in discovered()
        name, note = preview_text(key, discovered())
        done = run.fused_phase == run.phase_index
        desc = "só uma fusão por mercado" if done else f"sai: {name}" + (f" +{level}" if level else "")
        weapon = FORGED[key]
        card = weapon_card(f, weapon, level, enchant)
        if not known:
            card["name"] = "???"
        info = {"type": "fusao", "sub": "JÁ FUNDIU AQUI" if done else "VIRA 1 FORJADA",
                "inputs": [weapon_card(f, w) for w in bag], "next": card, "known": known,
                "note": note.upper(), "family": kind_label(key)}
        return Entry("FUNDIR AS 3 ARMAS", FUSION_COST, desc, not done, self._fuse, rarity_color(FORGED[key]),
                     "fundir", info)

    def _fuse(self):
        from .forged import FORGED, discover, recipe
        f, run = self.fighter, self.run
        three, rest = f.bag[:BAG_SIZE], f.bag[BAG_SIZE:]
        key, level, enchant = recipe(three, f)
        weapon = FORGED[key]
        for w in three:
            f.forge.pop(w.name, None)               # as três voltam ao +0 (se alguém pegar outra igual)
            f.clips.pop(w, None)
        # as três somem dentro da forjada: ela fica sozinha na bolsa, com 2 vagas livres
        f.bag = [weapon] + rest
        f.weapon_index = 0
        f.bow_draw = 0
        run.keep_bag(f)
        if level:
            f.forge[weapon.name] = [level, enchant]
        run.fused_phase = run.phase_index
        discover(key)
        m = self.match
        for k in range(3):
            m.burst(self.stall.x + 14, self.stall.y - 30, rarity_color(weapon), 24, speed=6 + k)
        m.camera.shake(8)
        m.assets.play("bau", 0.6)
        return weapon_label(f, weapon)

    # compras
    def _potion(self):
        f = self.fighter
        f.hp = min(f.max_hp, f.hp + f.max_hp // 2)
        self.match.burst(f.x, f.y - 20, theme.MOSS, 14, speed=3)

    def _energy(self):
        from . import energia
        f = self.fighter
        got = energia.gain(f, ENERGY_REFILL)
        self.match.burst(f.x, f.y - 20, energia.ENERGY_COLOR, 14, speed=3)
        return f"+{got} ENERGIA"

    def _weapon(self):
        ranged, melee = duel_arsenal()
        held = {w.name for p in self.match.players for w in p.weapons} | {g.weapon.name for g in self.match.ground}
        pool = [w for w in ranged + melee if w.name not in held] or list(ranged + melee)
        s = self.stall
        self.match.drop_weapon(s, random.choice(pool), at=(s.x, s.y + 56), start=(s.x, s.y - 30))

    def _reroll(self):
        self.run.rerolls[self.fighter.slot] += 1

    def _continue(self):
        self.run.continues += 1

    def _gift(self, mate):
        self.run.earn(mate.slot, GIFT)
        self.match.popup(mate.x, mate.y - 80, f"+{GIFT} ALMAS", SOUL_COLOR)
        self.match.assets.play("alma", 0.4)
        return f"DOOU {GIFT} PARA {mate.label}"

    def _upgrade(self, weapon, enchant=None):
        f = self.fighter
        level, _ = forge_of(f, weapon)
        f.forge[weapon.name] = [level + 1, enchant]
        f.clips.pop(weapon, None)                       # pente cheio, já do tamanho novo
        self.match.burst(self.stall.x + 14, self.stall.y - 30, (255, 200, 90), 20, speed=5)
        self.match.camera.shake(3)
        return weapon_label(f, weapon)

    def buy(self):
        entries = self.entries()
        if not entries:
            return False
        e = entries[self.index % len(entries)]
        if not e.ok or e.action is None:
            self.match.assets.play("cancel", 0.3)
            return False
        if not self.run.spend(self.fighter.slot, e.cost):
            self.match.popup(self.fighter.x, self.fighter.y - 80, "FALTAM ALMAS", theme.BLOOD)
            self.match.assets.play("cancel", 0.3)
            return False
        text = e.action() or e.label
        self.match.popup(self.fighter.x, self.fighter.y - 80, text, e.color)
        self.match.assets.play("compra" if e.cost else "select", 0.5)
        return True

    def pick(self, key):
        """Marca a linha de id ``key`` (pedido do celular). False se ela não está mais no menu."""
        for k, e in enumerate(self.entries()):
            if e.key == key:
                if self.index % max(1, len(self.entries())) != k:
                    self.match.assets.play("click", 0.3)
                self.index = k
                return True
        return False

    def snapshot(self):
        """O menu como o celular mostra: título, saldo, itens e qual está marcado."""
        entries = self.entries()
        wallet = self.run.wallet(self.fighter.slot)
        picked = entries[self.index % len(entries)].key if entries else None
        return {
            "kind": self.stall.kind,
            "title": self.stall.title,
            "souls": wallet,
            "npc": npc_card(self.stall),
            "picked": picked,
            "mates": [{"slot": m.slot, "label": m.label, "name": m.stats.name.upper(),
                       "souls": self.run.wallet(m.slot)}
                      for m in self.match.players if m is not self.fighter],
            "items": [{"id": e.key, "label": e.label, "cost": e.cost, "desc": e.desc,
                       "ok": bool(e.ok and e.action is not None), "afford": wallet >= e.cost,
                       "color": hexcolor(e.color), "info": e.info} for e in entries],
        }

    def handle(self, inp):
        """Controle do jogador com o menu aberto. Devolve False quando ele fecha."""
        self.age += 1
        if self.age <= 1:
            return True                     # o ATACAR que abriu não compra
        if inp.pressed("dodge") or inp.pressed("special") or inp.pressed("cancel"):
            self.match.assets.play("cancel", 0.3)
            return False
        _, y = inp.axis()
        sy = 1 if y > STICK else -1 if y < -STICK else 0
        n = len(self.entries())
        if sy and sy != self._last and n:
            self.index = (self.index + sy) % n
            self.match.assets.play("click", 0.3)
        self._last = sy
        if inp.pressed("attack") or inp.pressed("confirm"):
            self.buy()
        return True

    def draw(self, screen, ui, anchor):
        from . import market_ui
        market_ui.draw(self, screen, ui, anchor)
