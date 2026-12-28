"""Dados dos personagens e armas. Sem dependência de pygame (usado também pelo servidor web)."""
from dataclasses import dataclass


@dataclass(frozen=True)
class WeaponStats:
    name: str
    kind: str               # "ranged" ou "melee"
    damage: int
    bullet_speed: float = 0
    cooldown: int = 16      # frames entre ataques
    reach: int = 0          # alcance (só corpo a corpo)
    style: str = ""         # tipo do projétil (ver projectiles.PROJECTILES); "" = tiro comum
    mag: int = 0            # tiros por pente (0 = sem limite)
    reload: int = 0         # quadros para recarregar o pente
    regen: int = 0          # armas mágicas: um tiro volta a cada tantos quadros (em vez de recarregar)
    charge: bool = False    # segurar para tensionar (arco)
    note: str = ""          # o que a arma tem de especial (mostrado na seleção e no celular)
    close_bonus: bool = True  # tiro de perto causa mais dano (o lança-chamas não: ele já é de perto)
    rare: bool = False      # arma rara do baú da campanha
    spin: bool = False      # golpe em giro de 360° (acerta em volta toda)
    roubada: bool = False   # arma rara da última fase (bem mais forte)
    forjada: bool = False   # arma forjada na fusão do ferreiro (forged.py)
    special: str = ""       # armas de perto da Lag Lobby (gadgets.py): "teclas", "onda" (3º golpe) ou "escudo"

    @property
    def is_melee(self):
        return self.kind == "melee"


@dataclass(frozen=True)
class CharacterStats:
    key: str                # identificador da habilidade e do sprite
    name: str
    max_hp: int
    speed: float
    color: tuple
    ability_name: str
    ability_desc: str
    weapons: tuple
    sprite: str             # prefixo dos arquivos em assets/characters
    soccer_only: bool = False   # craque do futebol: só aparece na escolha do futebol



# som do disparo por estilo de projétil (efeitos gerados por tools/gerar_sons.py); o resto usa o tiro comum
SHOT_SOUNDS = {
    "flecha": "arco", "virote": "arco", "espinho": "arco",
    "pistola": "tiro_forte", "canhao": "tiro_forte",
    "lanca": "arremesso", "shuriken": "arremesso", "estrela": "arremesso", "granada": "arremesso",
    "disquete": "arremesso", "pendrive": "arremesso", "bumerangue": "arremesso", "corrente": "arremesso",
    "foice": "arremesso", "neve": "arremesso",
    "orbe": "magia", "cranio": "magia", "lanterna": "magia", "colmeia": "magia",
    "cristal": "gelo", "estalactite": "gelo", "espelho": "gelo",
    "raio": "eletrico", "raio_supremo": "eletrico", "pulso": "eletrico", "psi": "magia",
    "chama": "fogo",
    # forjadas (forged.py)
    "onda_solar": "fogo", "dragao": "fogo", "mil_almas": "arco", "vazio": "tiro_forte", "inverno": "gelo",
    "tempestade": "eletrico", "martelo_trovao": "eletrico",
    # Lag Lobby
    "rede": "eletrico", "plasma": "plasma", "drone_bolso": "bip", "tecla": "arremesso",
    "botox": "arco", "boleto": "arremesso", "grampo": "arremesso",
}


def shot_sound(weapon, frame=0):
    """Nome do efeito do disparo desta arma (tiro comum alterna dois sons)."""
    return SHOT_SOUNDS.get(weapon.style) or ("shoot" if frame % 3 else "shoot2")

def _ranged(name, damage, speed, cooldown, style="", mag=0, reload=0, regen=0, charge=False, note="", **extra):
    return WeaponStats(name, "ranged", damage, bullet_speed=speed, cooldown=cooldown, style=style, mag=mag,
                       reload=reload, regen=regen, charge=charge, note=note, **extra)


def _melee(name, damage, reach, cooldown=16, **extra):
    return WeaponStats(name, "melee", damage, reach=reach, cooldown=cooldown, **extra)


CHARACTERS = (
    CharacterStats("guerreiro", "Guerreiro", 150, 3, (72, 112, 206),
                   "Investida", "Avança, causa 30 de dano e deixa o inimigo tonto.",
                   (_ranged("Arco", 10, 9, 22, "flecha", mag=6, reload=80, charge=True,
                            note="Segure para tensionar: a flecha tensa atravessa."), _melee("Espada", 22, 70)), "guerreiro"),
    CharacterStats("atirador", "Atirador", 105, 4, (70, 182, 190),
                   "Rajada", "Dispara 5 balas em leque.",
                   (_ranged("Rifle", 8, 14, 12, "bala", mag=18, reload=65,
                            note="Pente grande e tiro rápido."), _melee("Faca", 16, 50)), "atirador"),
    CharacterStats("tanque", "Tanque", 230, 2, (128, 136, 150),
                   "Muralha", "Barreira por 4s que segura os tiros e os devolve.",
                   (_ranged("Lança", 14, 9, 34, "lanca", mag=4, reload=70,
                            note="Arremesso que atravessa e empurra."), _melee("Maça", 26, 60)), "tanque"),
    CharacterStats("ninja", "Ninja", 95, 4.2, (64, 168, 124),
                   "Shuriken", "Leque fechado de 3 shurikens de dano alto.",
                   (_ranged("Shuriken", 9, 11, 18, "shuriken", mag=10, reload=50,
                            note="Gira e ricocheteia na parede."), _melee("Katana", 19, 65)), "ninja"),
    CharacterStats("velocista", "Velocista", 115, 4.5, (236, 198, 64),
                   "Turbo", "Fica 2x mais rápido por 4s.",
                   (_ranged("Estrela", 9, 11, 14, "estrela", mag=12, reload=55,
                            note="Acertar dá embalo (mais velocidade)."), _melee("Garras", 17, 50)), "velocista"),
    CharacterStats("aryel", "Aryel", 120, 3, (234, 132, 64),
                   "Aposta", "Roleta: GREEN chove moeda, RED estoura nele. Baixinho e de moto.",
                   (_ranged("Granada", 12, 9, 24, "granada", mag=5, reload=90,
                            note="Vai por cima das paredes e explode."), _melee("Capacete", 26, 56)), "aryel"),
    CharacterStats("fantasma", "Fantasma", 110, 4, (156, 104, 214),
                   "Teletransporte", "Some e reaparece em outro ponto da arena.",
                   (_ranged("Orbe", 10, 7, 20, "orbe", mag=6, regen=45,
                            note="Persegue o alvo e atravessa paredes."), _melee("Foice", 20, 60)), "fantasma"),
    CharacterStats("tita", "Titã", 180, 2, (216, 170, 66),
                   "Invulnerável", "Não recebe dano por 3s.",
                   (_ranged("Corrente", 12, 10, 36, "corrente", mag=3, reload=75,
                            note="Bola de ferro: empurra e atordoa."), _melee("Espadão", 24, 70)), "tita"),
    CharacterStats("pirata", "Pirata", 140, 3.3, (186, 58, 70),
                   "Gancho", "Lança um gancho que puxa o inimigo para perto e o atordoa.",
                   (_ranged("Pistola", 16, 13, 30, "pistola", mag=2, reload=85,
                            note="Dois tiros fortes; recarga lenta."), _melee("Sabre", 21, 65)), "pirata"),
    CharacterStats("geada", "Geada", 100, 3.8, (150, 212, 240),
                   "Nevasca", "Onda de gelo: dano em volta e o inimigo fica lento por 2,5s.",
                   (_ranged("Cristal", 9, 12, 16, "cristal", mag=8, regen=32,
                            note="Deixa o alvo lento."), _melee("Cajado", 17, 72)), "geada"),
    # liberado ao zerar a campanha (os índices de quem veio antes nunca mudam: novos entram no fim)
    CharacterStats("aryel_corrompido", "Aryel Corrompido", 135, 3.2, (150, 70, 210),
                   "Chuva Sombria", "Faz chover 5 bombas sombrias em cima e em volta do inimigo.",
                   (_ranged("Granada", 12, 9, 24, "granada", mag=5, reload=90,
                            note="Vai por cima das paredes e explode."), _melee("Martelo", 24, 55)), "aryel"),
    # craques do futebol: só jogam futebol (a habilidade daqui é a passiva; o SUPER fica em soccer_powers)
    CharacterStats("faisca", "Faísca", 100, 4.2, (126, 204, 84),
                   "Bola protegida", "Tomar a bola dele demora bem mais.",
                   (_melee("Chute", 10, 50),), "faisca", soccer_only=True),
    CharacterStats("trovao", "Trovão", 150, 3.6, (148, 92, 214),
                   "Cabeça de aço", "Cabeceia mais alto e com mais força.",
                   (_melee("Chute", 10, 50),), "trovao", soccer_only=True),
    CharacterStats("ginga", "Ginga", 110, 4.1, (240, 140, 52),
                   "Condução veloz", "Bola colada no pé até correndo, sem frear.",
                   (_melee("Chute", 10, 50),), "ginga", soccer_only=True),
    CharacterStats("matador", "Matador", 125, 3.9, (204, 64, 60),
                   "Faro na área", "Chute na área vai no gol e mais forte.",
                   (_melee("Chute", 10, 50),), "matador", soccer_only=True),
    # a turma do Aryel (a ideia do jogo também é deles): lutam em todos os modos
    CharacterStats("cauanzera", "Cauanzera", 100, 3.6, (84, 162, 222),
                   "Multiesportista", "Basquete, vôlei e 100 metros, em ordem. Alto: alcança mais.",
                   (_ranged("Disquete", 10, 11, 18, "disquete", mag=6, reload=80,
                            note="Gira e quica uma vez na parede."), _melee("Cabo de Rede", 12, 73, cooldown=24)), "cauanzera"),
    CharacterStats("albeguinio", "Albeguinio", 140, 3.2, (222, 204, 160),
                   "Hacker", "Digita 1s e trava os adversários (3s no 1x1, 5s em time).",
                   (_ranged("Pendrive", 7, 12, 26, "pendrive", mag=4, reload=80,
                            note="Passa vírus: o alvo perde vida aos poucos."), _melee("Notebook", 26, 60)), "albeguinio"),
    CharacterStats("borba", "Borba Jr", 125, 3.9, (236, 118, 84),
                   "Exoesqueleto", "4,5s de armadura: metade do dano e golpe que arremessa.",
                   (_ranged("Canhão de Pulso", 12, 11, 26, "pulso", mag=4, reload=70, charge=True,
                            note="Segure para carregar: tiro maior que empurra."),
                    _melee("Punho Mecânico", 25, 58)), "borba"),
    # craque do futebol que defende (entrou depois: fica no fim para não mudar os índices)
    CharacterStats("paredao", "Paredão", 165, 3.7, (52, 150, 132),
                   "Corpo fechado", "Bloqueia de mais longe e a bola fantasma não passa.",
                   (_melee("Chute", 10, 50),), "paredao", soccer_only=True),
    # liberado ao zerar o capítulo 2 da campanha (Lag Lobby): o exo do Borba Jr, corrompido pelo fragmento
    CharacterStats("borba_corrompido", "Borba Jr Corrompido", 145, 3.4, (120, 80, 200),
                   "Sobrecarga", "Canhão de pulso gigante em linha reta: atravessa e empurra todo mundo.",
                   (_ranged("Canhão de Pulso", 12, 11, 26, "pulso", mag=4, reload=70, charge=True,
                            note="Segure para carregar: tiro maior que empurra."),
                    _melee("Punho Corrompido", 24, 58)), "borba_exo"),
    # liberado ao zerar o capítulo 3 (Clínica Clepalovers): o Albeguinio do administrativo, com o caco no bolso
    CharacterStats("albeguinio_corrompido", "Albeguinio Corrompido", 140, 3.6, (255, 110, 190),
                   "Fechamento do Mês", "Carimbo gigante em cima do inimigo e em volta: machuca e deixa tonto.",
                   (_ranged("Boleto", 10, 10, 17, "boleto", mag=8, reload=64,
                            note="Papel girando: rápido e sem fim de pente longo."),
                    _melee("Carimbo", 23, 56)), "albeguinio_adm"),
    # liberado ao zerar o capítulo 4 (Mansão do Carimbo): o Cauanzera da TI, com a IARA no comando
    CharacterStats("cauanzera_corrompido", "Cauanzera Corrompido", 140, 3.7, (60, 230, 255),
                   "Otimização Total", "Oito tentáculos de cabo saem dele em volta: a linha avisa e o choque corre.",
                   (_ranged("Pacote de Dados", 10, 11, 16, "plasma", mag=8, reload=60,
                            note="Pacote rápido, pente curto, recarga rápida."),
                    _melee("Teclado Mecânico", 22, 56)), "cauanzera_ti"),
    # a psicóloga da turma (entrou depois: fica no fim para não mudar os índices). Suporte: fortalece os
    # amigos com a Sessão e controla os inimigos com as ondas do Capacete Psi
    CharacterStats("mariao", "Marião", 115, 3.8, (176, 124, 236),
                   "Sessão", "Aura de 4s: ela e os amigos perto ficam mais fortes e rápidos. Loja 15% mais barata.",
                   (_ranged("Capacete Psi", 7, 9, 26, "psi", mag=4, reload=80, charge=True,
                            note="Segure: lento, controle invertido e, cheio, trava e deixa sem atacar."),
                    _melee("Tridente Psi", 20, 72, cooldown=20)), "mariao"),
)
SOCCER_STARS = tuple(c.key for c in CHARACTERS if c.soccer_only)
FIGHTERS = tuple(c for c in CHARACTERS if not c.soccer_only)     # quem luta (duelo e campanha)
# Armas raras: o baú escondido no acampamento da campanha dá uma para cada jogador (vira a 3ª arma)
RARE_WEAPONS = {
    "besta": _ranged("Besta", 22, 15, 40, "virote", mag=4, reload=90, rare=True,
                     note="Virote pesado que atravessa dois inimigos."),
    "lanca_chamas": _ranged("Lança-chamas", 4, 6.5, 4, "chama", mag=45, reload=110, rare=True,
                            close_bonus=False, note="Jato de fogo curto que atravessa todo mundo."),
    "bumerangue": _ranged("Bumerangue", 15, 11, 28, "bumerangue", mag=2, reload=60, rare=True,
                          note="Vai e volta, acertando na ida e na volta."),
    "cajado_raio": _ranged("Cajado do Raio", 14, 0, 34, "raio", mag=5, regen=55, rare=True,
                           note="Raio na hora, que pula para mais dois inimigos."),
    "canhao": _ranged("Canhão de Mão", 26, 9, 50, "canhao", mag=2, reload=110, rare=True,
                      note="Bala de canhão que explode e empurra."),
    # Floresta Sombria
    "colmeia": _ranged("Colmeia", 6, 9, 40, "colmeia", mag=3, reload=90, rare=True,
                       note="Estoura num enxame que persegue o inimigo por 3s."),
    "arco_espinhos": _ranged("Arco de Espinhos", 7, 12, 30, "espinho", mag=5, reload=80, rare=True,
                             note="3 espinhos em leque: quem leva fica enraizado 1s."),
    "machado": _melee("Machado do Lenhador", 22, 66, cooldown=24, rare=True, spin=True,
                      note="Golpe em giro: acerta todo mundo em volta."),
    # Calabouço das Almas
    "lanterna": _ranged("Lanterna das Almas", 3, 0, 6, "lanterna", mag=40, reload=100, rare=True,
                        close_bonus=False, note="Feixe que suga a vida de quem está na frente."),
    "cranio": _ranged("Crânio Uivante", 14, 8, 36, "cranio", mag=3, regen=80, rare=True,
                      note="Persegue o alvo; quem leva foge com medo."),
    "foice_espectral": _ranged("Foice Espectral", 16, 11, 30, "foice", mag=2, reload=70, rare=True,
                               note="Atravessa paredes, vai e volta para a mão."),
    # Templo Gelado: as armas roubadas
    "estalactites": _ranged("Estalactites", 30, 0, 50, "estalactite", mag=3, reload=90, rare=True,
                            roubada=True, note="6 estalactites caem em linha e congelam."),
    "espelho": _ranged("Espelho de Cristal", 26, 0, 34, "espelho", mag=4, regen=60, rare=True,
                       roubada=True, note="Raio que reflete 3 vezes e atravessa todos."),
    "bola_neve": _ranged("Bola de Neve", 12, 7, 50, "neve", mag=2, reload=90, rare=True, roubada=True,
                         note="Cresce rolando, arrasta todos e explode."),
    "raio_supremo": _ranged("Cajado do Raio Supremo", 22, 0, 30, "raio_supremo", mag=6, regen=40, rare=True,
                            roubada=True, note="Raio que pula em 5 inimigos e atordoa."),
    # Lag Lobby (capítulo 2): o cofre de cada fase
    "taser_rede": _ranged("Taser de Rede", 8, 10, 34, "rede", mag=3, reload=80, rare=True,
                          note="Rede elétrica: quem leva fica preso por 1 s."),
    "rifle_plasma": _ranged("Rifle de Plasma", 11, 12, 20, "plasma", mag=6, reload=90, charge=True, rare=True,
                            note="Segure para carregar: o tiro carregado atravessa a fila inteira."),
    "drone_bolso": _ranged("Drone de Bolso", 6, 0, 60, "drone_bolso", mag=1, reload=420, rare=True,
                           close_bonus=False, note="Solta um drone aliado que atira sozinho por 6 s."),
    "teclado_mecanico": _melee("Teclado Mecânico", 13, 62, cooldown=10, rare=True, special="teclas",
                               note="Combo rápido: o 3º golpe espalha teclas que machucam."),
    "escudo_choque": _melee("Escudo de Choque", 18, 56, cooldown=30, rare=True, special="escudo",
                            note="Segure: bloqueia os tiros de frente. Solte: empurrão elétrico."),
    "manopla_exo": _melee("Manopla do Exo", 30, 64, cooldown=22, rare=True, roubada=True, special="onda",
                          note="O 3º soco seguido abre uma onda de choque no chão."),
}
# armas novas (armas_novas.py): as do baú de cada fase, as redundantes de piada e as de tiro de graça
from .armas_novas import build as _armas_novas  # noqa: E402

_NOVAS, FREE_GUNS = _armas_novas(WeaponStats)
RARE_WEAPONS.update(_NOVAS)
from .armas_novas import SOUNDS as _SONS_NOVOS  # noqa: E402

SHOT_SOUNDS.update(_SONS_NOVOS)

# o baú de cada fase é único: 5 armas que só ele tem (nenhuma repete em outra fase). No Templo
# Gelado, na Cobertura, na Suíte VIP e no Gabinete aparecem as roubadas.
PHASE_RELICS = {
    "floresta": ("colmeia", "arco_espinhos", "machado", "estilingue", "zarabatana"),
    "calabouco": ("lanterna", "cranio", "foice_espectral", "tocha", "mangual_ossos"),
    "templo": ("estalactites", "espelho", "bola_neve", "raio_supremo", "sino_funebre"),
    # capítulo 2: Lag Lobby
    "recepcao": ("taser_rede", "teclado_mecanico", "grampeador", "mouse_fio", "taser_eletrizante"),
    "datacenter": ("rifle_plasma", "drone_bolso", "escudo_choque", "impressora", "pistola_tiros"),
    "cobertura": ("manopla_exo", "cadeira_gamer", "rifle_spawner", "bomba_explosiva", "canhao"),
    # capítulo 3: Clínica Clepalovers
    "clinica_recepcao": ("secador", "pinca", "pistola_agua", "bisturi", "bumerangue"),
    "procedimentos": ("pistola_botox", "espelho_selfie", "lanca_chamas", "macarico", "cajado_gelo"),
    "suite_vip": ("laser_depilador", "fantasma_assustador", "patins_gelo", "espada_afiada", "besta"),
    # capítulo 4: Mansão do Carimbo
    "mansao_sede": ("carimbo_bolso", "boleto_bumerangue", "caneta", "cajado_raio", "rifle_caca"),
    "mansao_patio": ("fax", "lanca_pastas", "martelo_martelador", "besta_repeticao", "martelo_pedra"),
    "mansao_gabinete": ("guarda_chuva", "excalitora", "escudo_protetor", "sugador_almas", "bateria_portatil"),
}

UNLOCKABLE = "aryel_corrompido"
UNLOCKABLES = {"aryel_corrompido": 1, "borba_corrompido": 2, "albeguinio_corrompido": 3, "cauanzera_corrompido": 4}   # segredo → capítulo da campanha que libera
SHADOW_CHARACTERS = {"aryel_corrompido", "borba_corrompido", "albeguinio_corrompido", "cauanzera_corrompido"}  # usam a versão sombria do sprite (campo "sprite")


def roster(soccer=False):
    """Personagens que dá para escolher agora: os craques só no futebol, o Aryel Corrompido só
    depois de zerar o capítulo 1 da campanha e o Borba Jr Corrompido depois do capítulo 2.
    A posição de cada um em CHARACTERS é o índice usado em todo lugar."""
    from . import progress
    open_ = {key for key, chapter in UNLOCKABLES.items() if progress.chapter_cleared(chapter)}
    chosen = [c for c in CHARACTERS if (soccer or not c.soccer_only) and (c.key not in UNLOCKABLES or c.key in open_)]
    # na tela: os lutadores, os segredos (na ordem em que liberam) e por último os craques do futebol
    return tuple(sorted(chosen, key=lambda c: (c.soccer_only, UNLOCKABLES.get(c.key, 0))))


def roster_indices(soccer=False):
    """Índices (em CHARACTERS) de quem dá para escolher agora, na ordem da tela."""
    return [CHARACTERS.index(c) for c in roster(soccer)]

MAX_HP = max(c.max_hp for c in FIGHTERS)
MAX_SPEED = max(c.speed for c in CHARACTERS)
MAX_DAMAGE = max(w.damage for c in FIGHTERS for w in c.weapons)


def roster_for_web():
    """Resumo de todos os personagens, na ordem de CHARACTERS (o celular acha o escolhido pelo índice)."""
    return [
        {
            "name": c.name,
            "color": list(c.color),
            "hp": c.max_hp,
            "speed": c.speed,
            "ability": c.ability_name,
            "ability_desc": c.ability_desc,
            "weapons": [{"name": w.name, "melee": w.is_melee, "damage": w.damage, "mag": w.mag,
                         "note": w.note} for w in c.weapons],
            "soccer_only": c.soccer_only,
        }
        for c in CHARACTERS
    ]


# bolsa vazia na campanha: o herói luta no soco (fraco e de graça)
PUNCH = WeaponStats("Soco", "melee", 8, reach=48, cooldown=18, note="Sem arma nenhuma na bolsa.")
BAG_SIZE = 3                    # campanha: cada jogador carrega até 3 armas de qualquer tipo


def duel_arsenal():
    """Armas que dá para escolher antes de cada round do duelo: as de tiro e as de perto dos heróis
    (sem repetir nome e sem as raras do baú). Devolve (de tiro, de perto)."""
    ranged, melee, seen = [], [], set()
    for c in CHARACTERS:
        if c.soccer_only:
            continue
        for w in c.weapons:
            if w.name in seen:
                continue
            seen.add(w.name)
            (melee if w.is_melee else ranged).append(w)
    return tuple(ranged), tuple(melee)


# raridade das armas da campanha: a cor do nome mostra de longe o que é cada uma
RARITY_COLORS = {
    "comum": (236, 230, 220),       # armas dos heróis (caem dos inimigos)
    "rara": (110, 170, 255),        # baú das fases
    "roubada": (255, 210, 90),      # baú do Templo Gelado
    "forjada": (255, 110, 170),     # fusão do ferreiro
}


def rarity(weapon):
    if weapon.forjada:
        return "forjada"
    if weapon.roubada:
        return "roubada"
    if weapon.rare:
        return "rara"
    return "comum"


def rarity_color(weapon):
    return RARITY_COLORS[rarity(weapon)]


def common_weapon(name):
    """Arma comum (de herói ou de tiro de graça) pelo nome, ou None."""
    ranged, melee = duel_arsenal()
    return next((w for w in ranged + melee + FREE_GUNS if w.name == name), None)
