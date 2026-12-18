"""Opções do jogador (volume, tela cheia, vsync, tremor, duplo toque, falas dos pets), salvas no computador.

Ficam em opcoes.json, na mesma pasta do progresso (veja progress.py). Valor faltando ou
estragado no arquivo volta ao padrão, então um arquivo antigo ou editado à mão não quebra o jogo.
"""
import json

from . import progress

DEFAULTS = {
    "volume_geral": 1.0,
    "volume_musica": 1.0,
    "volume_efeitos": 1.0,
    "tela_cheia": True,
    "vsync": True,
    "tremor": True,         # tremor de tela nos impactos
    "duplo_toque": True,    # duplo toque numa seta = esquiva/corte
    "controle_comeca_no_p2": False,     # 1º controle USB é o P2 (o P1 fica no teclado)
    "teclas": {},           # teclas trocadas: {"1": {"attack": código}, ...} (controls.py)
    "armas_por_round": True,    # duelo: escolher as armas antes de cada round (V na escolha de personagem)
    "futebol_partida": "3",     # futebol: 3, 5 ou 7 gols, ou "tempo" (T na escolha de personagem)
    "tenis_placar": "normal",   # tênis: normal (set até 4 games) ou relampago (tie-break até 11)
    "tenis_assistencia": "alta",    # tênis: alta, media ou desligada (tenis.TENNIS_ASSIST)
    "tenis_limpo": False,       # tênis: True = TÊNIS LIMPO (sem SUPERs, raquete em fogo e rali quente)
    "tenis_quadra": "quadra_saibro",    # tênis: quadra_saibro, quadra_grama, quadra_tenis_soul ou aleatoria
    "tenis_entrada": "completa",    # tênis: entrada em quadra completa (curta na revanche), curta ou desligada
    "tenis_narracao": True,         # tênis: a IARA fala no alto-falante (entrada e vencedor)
    "tenis_cerimonia": "completa",  # tênis: cerimônia do campeão completa (curta no jogar de novo), curta ou desligada
    "duelo_entrada": "completa",    # duelo: o Coliseu das Almas antes do ROUND 1 (curta na revanche), curta ou desligada
    "duelo_fim": "completa",        # duelo: o fim no Coliseu (curto no jogar de novo), curto ou desligado
    "duelo_narracao": True,         # duelo: a IARA fala no Coliseu
    "futebol_entrada": "completa",  # futebol: o Estádio Soul Strike antes do 1º apito (curta no jogar de novo)
    "futebol_fim": "completa",      # futebol: a taça no fim (curto no jogar de novo), curto ou desligado
    "futebol_narracao": True,       # futebol: a IARA fala no estádio
    "versao_vista": "",     # última versão cujas novidades o jogador já viu (novidades.py)
    "ultimo_modo": "",      # último modo jogado: a tela de modos já abre nele
    "controles": {},        # botões trocados por controle: {nome: {perfil, luta, bola, zona}} (pad_profiles.py)
    "vibracao": True,       # controle e celular vibram ao apanhar, no gol/cesta, no SUPER e nas portas (rumble.py)
    "uniforme": False,
    "falas_pets": "normal",     # balão de fala dos pets: normal, poucas (no máximo 1 a cada 40 s) ou desligadas      # crachá da Mansão do Carimbo nos jogadores (recompensa do capítulo 4)
}
VOLUME_KEYS = ("volume_geral", "volume_musica", "volume_efeitos")
VOLUME_STEP = 0.1

_values = None


def path():
    return progress.path().parent / "opcoes.json"


def _clean(data):
    values = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}
    if not isinstance(data, dict):
        return values
    for key, default in DEFAULTS.items():
        value = data.get(key)
        if isinstance(default, str):
            if isinstance(value, str):
                values[key] = value[:20]
        elif isinstance(default, bool):
            if isinstance(value, bool):
                values[key] = value
        elif isinstance(default, dict):
            if isinstance(value, dict):
                values[key] = {str(k): dict(v) for k, v in value.items() if isinstance(v, dict)}
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            values[key] = round(max(0.0, min(1.0, float(value))), 2)
    return values


def load():
    global _values
    try:
        _values = _clean(json.loads(path().read_text(encoding="utf-8")))
    except (OSError, ValueError):
        _values = _clean({})
    return _values


def get(key):
    if _values is None:
        load()
    return _values[key]


def change(key, value):
    if _values is None:
        load()
    _values[key] = _clean({key: value})[key]
    save()
    return _values[key]


def save():
    p = path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(_values, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(p)
        return True
    except OSError:
        return False


def sfx_volume():
    return get("volume_geral") * get("volume_efeitos")


def music_volume():
    return get("volume_geral") * get("volume_musica")
