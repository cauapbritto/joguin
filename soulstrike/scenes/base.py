"""Classe base das telas do jogo."""
import pygame

from .. import config, theme
from ..net.remote import hub


class Scene:
    """Uma tela: recebe eventos, atualiza e desenha. Subclasses sobrescrevem o que precisam."""

    music = "menu"
    phase = "menu"          # o que o celular deve mostrar
    show_cursor = True

    def __init__(self, game):
        self.game = game
        self.ticks = 0

    @property
    def ui(self):
        return self.game.ui

    @property
    def assets(self):
        return self.game.assets

    def sfx(self, name, volume=0.5):
        self.assets.play(name, volume)

    def enter(self):
        pygame.mouse.set_visible(self.show_cursor)
        if self.music:
            self.assets.music(self.music)
        hub.set_phase(self.phase, mode=self.phone_mode(), active=self.active_slots())
        hub.hud = self.hud_layout()

    def hud_layout(self):
        """Qual disposição de botões salva o celular usa (CONFIGURAR HUD): battle, soccer ou basket."""
        session = self.game.session
        if session is None or not session.soccer:
            return "battle"
        if session.tennis:
            return "tennis"
        return "basket" if session.basket else "soccer"

    def phone_mode(self):
        """Que conjunto de botões e textos o celular usa: battle, soccer ou campaign."""
        session = self.game.session
        if session is None:
            return "battle"
        return "soccer" if session.soccer else "campaign" if session.campaign else "battle"

    def active_slots(self):
        session = self.game.session
        if session is None:
            return (1, 2, 3, 4)
        return tuple(s.slot for s in session.slots if not s.cpu)

    def handle(self, event):
        pass

    def update(self):
        self.ticks += 1

    def draw(self, screen):
        pass

    # ── utilidades comuns ────────────────────
    def pad_back(self):
        """(vaga, True) se o controle que manda nos menus (o do P1) apertou B ou BACK neste quadro.

        Para as telas que leem o controle como jogador (escolha de personagem, tela do QR): lá o
        controle não vira teclas de menu, então o B precisa ser olhado à parte para poder voltar."""
        pads = self.game.gamepads
        if not pads.pads:
            return None
        i = min(pads.host_index(), len(pads.pads) - 1)
        if pads.pads[i].pressed & {"b", "back"}:
            return pads.slot_of(i)
        return None

    @staticmethod
    def is_back(event):
        return event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE)

    def title(self, screen, text, y=48):
        self.ui.text(screen, text, theme.M, theme.BONE, (64, y), anchor="midleft")
        w = self.assets.text_width(text, theme.M)
        screen.fill(theme.BRASS, (64, y + 18, min(w, 120), 3))

    def footer(self, screen, items):
        self.ui.hints(screen, items, (config.SCREEN_W // 2, config.SCREEN_H - 22))


def crown(screen, x, y, color=theme.BRASS):
    """Coroa do dono da partida (P1)."""
    pts = [(x - 9, y + 5), (x - 9, y - 3), (x - 4, y + 1), (x, y - 6), (x + 4, y + 1), (x + 9, y - 3), (x + 9, y + 5)]
    pygame.draw.polygon(screen, theme.SHADOW, [(px + 1, py + 1) for px, py in pts])
    pygame.draw.polygon(screen, color, pts)
