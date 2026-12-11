"""Placar do TÊNIS: pontos, games, tie-break e de quem é o saque.

Dois jeitos (escolhidos nas regras):
- NORMAL: 15, 30, 40 e game, com ponto decisivo no 40 a 40 (sem vantagem). Um set até 4 games;
  em 3 a 3, tie-break até 7 (com 2 de diferença).
- RELÂMPAGO: um tie-break só, até 11 (com 2 de diferença).

No tie-break o primeiro saque é de 1 ponto e depois o saque troca a cada 2 pontos. Nos games
normais o saque troca a cada game. O lado do saque (direito ou esquerdo de quem saca) segue os
pontos já jogados no game: par = lado direito ("deuce"), ímpar = lado esquerdo ("vantagem").
"""

LENGTHS = ("normal", "relampago")
LENGTH_LABELS = {"normal": "NORMAL (SET ATÉ 4)", "relampago": "RELÂMPAGO (ATÉ 11)"}
CALLS = ("0", "15", "30", "40")
SET_GAMES = 4                   # set até 4 games
TIEBREAK_AT = 3                 # em 3 a 3, tie-break
TIEBREAK_TO = 7
FLASH_TO = 11                   # relâmpago: tie-break até 11


class Placar:
    def __init__(self, length="normal", first_server=0):
        self.length = length if length in LENGTHS else "normal"
        self.points = [0, 0]            # pontos do game (ou do tie-break)
        self.games = [0, 0]
        self.server = first_server      # quem saca agora (lado 0 ou 1)
        self.tb_first = first_server    # quem começou sacando o tie-break
        self.tiebreak = self.length == "relampago"
        self.winner = None
        self.history = []               # ("ponto" | "game" | "set", lado) de cada ponto, para o placar final

    # ── consultas ───────────────────────────
    @property
    def target(self):
        return FLASH_TO if self.length == "relampago" else TIEBREAK_TO

    @property
    def played(self):
        """Pontos jogados no game (ou no tie-break) até agora."""
        return self.points[0] + self.points[1]

    @property
    def deuce_side(self):
        """True: o saque sai do lado direito de quem saca."""
        return self.played % 2 == 0

    @property
    def decisive(self):
        """Ponto decisivo: 40 a 40 no game normal (quem ganhar, leva o game)."""
        return not self.tiebreak and self.points == [3, 3]

    def call(self, side):
        """O que o placar mostra para o lado `side` (15, 30, 40 ou o número do tie-break)."""
        if self.tiebreak:
            return str(self.points[side])
        return CALLS[min(3, self.points[side])]

    def text(self):
        """Linha curta para o locutor: "30 A 15", "40 IGUAIS", "TIE-BREAK 5 A 4"."""
        a, b = self.points
        if self.tiebreak:
            return f"{a} A {b}"
        if a == b:
            return "40 A 40: PONTO DECISIVO" if a == 3 else f"{CALLS[a]} IGUAIS"
        return f"{CALLS[min(3, a)]} A {CALLS[min(3, b)]}"

    def at_risk(self):
        """(game_point, set_point) de quem pode fechar no próximo ponto, ou None."""
        for side in (0, 1):
            if self._would_win_game(side):
                return side
        return None

    def _would_win_game(self, side):
        p = list(self.points)
        p[side] += 1
        if self.tiebreak:
            return p[side] >= self.target and p[side] - p[1 - side] >= 2
        return p[side] >= 4 and (p[side] - p[1 - side] >= 2 or self.points == [3, 3])

    # ── marcar ──────────────────────────────
    def point(self, side):
        """Ponto para o lado `side`. Devolve o que aconteceu: "ponto", "game" ou "fim"."""
        if self.winner is not None:
            return "fim"
        self.points[side] += 1
        if self.tiebreak:
            return self._tiebreak_point(side)
        p, q = self.points[side], self.points[1 - side]
        if p >= 4 and (p - q >= 2 or q == 3):        # 40 a 40 vale o ponto decisivo
            return self._game(side)
        self.history.append(("ponto", side))
        return "ponto"

    def _game(self, side):
        self.games[side] += 1
        self.points = [0, 0]
        if self.games[side] >= SET_GAMES and self.games[side] - self.games[1 - side] >= 2:
            self.winner = side
            self.history.append(("set", side))
            return "fim"
        self.server = 1 - self.server
        if self.games == [TIEBREAK_AT, TIEBREAK_AT]:
            self.tiebreak = True
            self.tb_first = self.server
        self.history.append(("game", side))
        return "game"

    def _tiebreak_point(self, side):
        p, q = self.points[side], self.points[1 - side]
        if p >= self.target and p - q >= 2:
            self.winner = side
            if self.length == "normal":
                self.games[side] += 1             # o tie-break vale o game (4 a 3)
            self.history.append(("set", side))
            return "fim"
        # saque no tie-break: 1 ponto de quem começou, depois troca a cada 2
        n = self.played
        self.server = self.tb_first if (n + 1) // 2 % 2 == 0 else 1 - self.tb_first
        self.history.append(("ponto", side))
        return "ponto"
