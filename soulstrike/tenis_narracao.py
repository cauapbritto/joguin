"""A voz da IARA no tênis, no duelo e no futebol: ela anuncia a entrada em quadra, o vencedor e a cerimônia do
campeão (no duelo, o Coliseu das Almas: duelo_coliseu; no futebol, o Estádio Soul Strike: futebol_estadio).

As falas são arquivos prontos (assets/sounds/narracao/*.ogg), gerados uma vez por
tools/gerar_narracao.py com uma voz sintética livre (Chatterbox pt-BR, licença MIT) e o tratamento
de alto-falante de estádio já aplicado. O jogo só toca os arquivos: nada de síntese de voz aqui.

Uma fala é uma fila de pedaços: arquivos (`"lado_azul"`), pausas em segundos (`0.35`) e o nome de
quem joga entra num arquivo à parte (`"nome_velocista"`), então o mesmo nome serve para a
apresentação, para a moeda e para o vencedor. O tempo de cada pedaço vem do narracao.json (a duração
da fala, sem o eco), e não do som tocando: sem placa de som (testes), a fila anda igual.

Enquanto ela fala, a torcida (o som de fundo) abaixa e a música também; quando ela termina, volta.
A opção NARRAÇÃO (tenis_narracao) desliga tudo: a entrada e o fim voltam a ser só legenda.
"""
import json

from . import config, settings

DIR = config.SOUNDS_DIR / "narracao"
MANIFEST = DIR / "narracao.json"
SPEAKER = "IARA"
LABELS = {True: "LIGADA", False: "DESLIGADA"}

# id: (o que a voz lê, a legenda, jeito, intensidade da emoção na hora de gerar)
#   jeito "pa" = alto-falante do estádio; "abafado" = o alto-falante do corredor, ouvido do vestiário
LINES = {
    "vestiario": ("Atenção, jogadores... à quadra!", "ATENÇÃO, JOGADORES... À QUADRA!", "abafado", 0.7),
    "bemvindos": ("Senhoras e senhores... bem-vindos ao Soul Strike Open!",
                  "SENHORAS E SENHORES... BEM-VINDOS AO SOUL STRIKE OPEN!", "pa", 0.7),
    "lado_azul": ("Do lado azul...", "DO LADO AZUL...", "pa", 0.6),
    "lado_vermelho": ("Do lado vermelho...", "DO LADO VERMELHO...", "pa", 0.6),
    "revanche": ("Temos revanche!", "TEMOS REVANCHE!", "pa", 0.9),
    "cara_coroa": ("Cara ou coroa?", "CARA OU COROA?", "pa", 0.6),
    "deu_cara": ("Deu cara!", "DEU CARA!", "pa", 0.8),
    "deu_coroa": ("Deu coroa!", "DEU COROA!", "pa", 0.8),
    "saque_de": ("Saque de...", "SAQUE DE...", "pa", 0.6),
    "bom_jogo": ("Bom jogo!", "BOM JOGO!", "pa", 0.8),
    "fim_partida": ("Fim de partida!", "FIM DE PARTIDA!", "pa", 0.8),
    "vitoria_de": ("Vitória de...", "VITÓRIA DE...", "pa", 0.7),
    # a cerimônia do campeão (tenis_cerimonia)
    "palmas": ("Uma salva de palmas para...", "UMA SALVA DE PALMAS PARA...", "pa", 0.6),
    "campeao": ("Campeão do Soul Strike Open...", "CAMPEÃO DO SOUL STRIKE OPEN...", "pa", 0.8),
    "sorriam": ("Sorriam para a foto!", "SORRIAM PARA A FOTO!", "pa", 0.7),
    # o Coliseu das Almas no duelo (duelo_coliseu)
    "coliseu": ("Senhoras e senhores... bem-vindos ao Coliseu das Almas!",
                "SENHORAS E SENHORES... BEM-VINDOS AO COLISEU DAS ALMAS!", "pa", 0.8),
    "que_venca": ("Que vença... o melhor!", "QUE VENÇA O MELHOR!", "pa", 0.8),
    "fim_duelo": ("Fim de duelo!", "FIM DE DUELO!", "pa", 0.85),
    "time_azul": ("Time azul!", "TIME AZUL!", "pa", 0.9),
    "time_vermelho": ("Time vermelho!", "TIME VERMELHO!", "pa", 0.9),
    # o Estádio Soul Strike no futebol (futebol_estadio)
    "estadio": ("Senhoras e senhores... bem-vindos ao Estádio Soul Strike!",
                "SENHORAS E SENHORES... BEM-VINDOS AO ESTÁDIO SOUL STRIKE!", "pa", 0.8),
    "entram": ("Entram em campo... os times!", "ENTRAM EM CAMPO... OS TIMES!", "pa", 0.85),
    "sai_bola": ("Sai com a bola...", "SAI COM A BOLA...", "pa", 0.6),
    "fim_jogo": ("Fim de jogo!", "FIM DE JOGO!", "pa", 0.85),
}
NAME_EMOTION = 0.9                      # o nome sai mais alto e esticado, de locutora
# como a voz deve ler os nomes inventados (a legenda continua com o nome de verdade)
SAY_AS = {"Aryel": "Ariél", "Cauanzera": "Cauanzéra", "Albeguinio": "Albeguínio", "Jr": "Júnior"}

NAME_GAP = 0.35                         # a pausa antes do nome ("Do lado azul... VELOCISTA!")
SHORT_GAP = 0.25
AFTER_FANFARE = 0.55                    # no fim, a vinheta de vitória toca primeiro, depois ela fala
DUCK = 0.3                              # a torcida fica em 30% enquanto ela fala
DUCK_IN, DUCK_OUT = 1 / 6, 1 / 30       # quanto a torcida anda por quadro, descendo e voltando
CAPTION_HOLD = 24                       # quadros que a legenda fica depois da fala
VOLUME = 0.95


def name_id(key):
    return f"nome_{key}"


def spoken_name(name):
    return " ".join(SAY_AS.get(w, w) for w in name.split()) + "!"


def all_lines():
    """Todas as falas que a ferramenta gera: as frases e o nome de cada personagem."""
    from .data import CHARACTERS
    lines = dict(LINES)
    for c in CHARACTERS:
        lines[name_id(c.key)] = (spoken_name(c.name), c.name.upper() + "!", "pa", NAME_EMOTION)
    return lines


_CLIPS = None


def clips():
    """{id: {"file", "dur"}} do narracao.json (vazio sem as falas no jogo)."""
    global _CLIPS
    if _CLIPS is None:
        try:
            data = json.loads(MANIFEST.read_text(encoding="utf-8"))
            _CLIPS = {k: v for k, v in data.get("clips", {}).items() if (DIR / v["file"]).is_file()}
        except (OSError, ValueError, KeyError, TypeError):
            _CLIPS = {}
    return _CLIPS


def enabled():
    return bool(settings.get("tenis_narracao")) and bool(clips())


class Voz:
    """A fila de falas da IARA. A partida chama update() a cada quadro (60 por segundo)."""

    def __init__(self, assets, on=None):
        self.assets = assets
        self.on = enabled() if on is None else (on and bool(clips()))
        self.queue = []                 # [(tipo, valor)]: "clip" id, "pausa" segundos, "legenda" texto, "fazer" função
        self.frame = 0
        self.until = 0                  # o quadro em que o pedaço atual termina
        self.talk_until = 0             # o quadro em que a voz (o arquivo) termina
        self.caption = None             # (quem fala, texto)
        self.caption_until = 0
        self.level = 1.0                # o volume da torcida agora (1 = normal)
        self._sounds = {}

    # ── pedir ────────────────────────────────
    def say(self, parts, caption=None, after=None, speaker=SPEAKER):
        """Põe uma fala na fila: `parts` = ids e pausas, `caption` = a legenda (sem 'IARA:'), `after` = o
        que acontece quando ela termina (a torcida explode). Sem a voz ligada, não faz nada (False)."""
        if not self.on:
            return False
        lib = clips()
        items = [("legenda", (speaker, caption))] if caption else []
        for part in parts:
            if isinstance(part, (int, float)):
                items.append(("pausa", float(part)))
            elif part in lib:
                items.append(("clip", part))
        if after is not None:
            items.append(("fazer", after))
        self.queue.extend(items)
        self._advance()
        return True

    def busy(self):
        return bool(self.queue) or self.frame < self.until

    def talking(self):
        return self.frame < self.talk_until

    def stop(self):
        """Cala a IARA na hora (OK pula o plano, START pula a entrada): o que ia acontecer depois é esquecido."""
        self.queue.clear()
        self.until = self.talk_until = self.frame
        self.caption = None
        mixer = getattr(self.assets, "mixer", None)
        if mixer is not None and hasattr(mixer, "stop_voice"):
            mixer.stop_voice()

    def current_caption(self):
        if self.caption and (self.busy() or self.frame < self.caption_until):
            return self.caption
        return None

    # ── a cada quadro ────────────────────────
    def update(self):
        self.frame += 1
        self._advance()
        target = DUCK if self.talking() else 1.0
        if target == 1.0 and self.level == 1.0:
            return
        if target < self.level:
            self.level = max(target, self.level - DUCK_IN)
        else:
            self.level = min(target, self.level + DUCK_OUT)
        mixer = getattr(self.assets, "mixer", None)     # todo quadro: o som de fundo pode ter trocado no meio
        if mixer is not None and hasattr(mixer, "duck_ambience"):
            mixer.duck_ambience(self.level)

    def _advance(self):
        while self.queue and self.frame >= self.until:
            kind, value = self.queue.pop(0)
            if kind == "clip":
                frames = max(1, round(clips()[value]["dur"] * config.FPS))
                self.until = self.talk_until = self.frame + frames
                self.caption_until = self.until + CAPTION_HOLD
                self._play(value, frames)
            elif kind == "pausa":
                self.until = self.frame + round(value * config.FPS)
            elif kind == "legenda":
                self.caption = value
                self.caption_until = self.frame + CAPTION_HOLD
            elif kind == "fazer":
                value()

    def _play(self, clip_id, frames):
        mixer = getattr(self.assets, "mixer", None)
        if mixer is None or not hasattr(mixer, "voice"):
            return
        sound = self._sounds.get(clip_id)
        if sound is None:
            try:
                import pygame
                if pygame.mixer.get_init() is None:
                    return
                sound = pygame.mixer.Sound(str(DIR / clips()[clip_id]["file"]))
            except Exception:
                return
            self._sounds[clip_id] = sound
        mixer.voice(sound, VOLUME, frames)
