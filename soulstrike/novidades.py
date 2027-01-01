"""Novidades de cada versão: aparecem uma vez quando o jogo abre numa versão nova.

Vale para qualquer instalação (pasta, .deb ou .exe), porque o texto vem junto com o código.
Ao subir a versão em __init__.py, acrescente aqui o que mudou, em frases curtas.

Uma versão pode ser só uma lista de frases (uma página) ou uma lista de páginas, cada uma
um dicionário com título, cena animada (ver NEWS_SCENES em scenes/menus.py) e frases.
Opcional: "tv" escolhe uma imagem feita para o plantão (FOOTAGE em scenes/plantao.py, ou
"estudio" para a bancada dos âncoras).
"""
from . import __version__, settings
from .updater import parse_version

NEWS = {
    "1.75.1": [
        {"title": "CONTROLE FIRME NO IPHONE", "scene": "modos", "lines": [
            "No Safari do iPhone e do iPad, os botões do controle não crescem nem encolhem mais quando a barra do navegador aparece.",
            "Dois polegares juntos ou o toque duplo no ATACAR não dão mais zoom na página.",
            "Os botões ficam longe do entalhe e da barrinha de baixo da tela.",
            "Dica: no Safari, toque em Compartilhar e em Adicionar à Tela de Início. Aberto por lá, o controle fica em tela cheia, sem barra.",
        ]},
    ],
    "1.75.0": [
        {"title": "CHEGOU A MARIÃO", "scene": "modos", "tv": "mariao", "lines": [
            "Personagem nova na turma: a Marião, a psicóloga. Joga em todos os modos, liberada desde o começo.",
            "TRIDENTE PSI de perto, comprido e forte. CAPACETE PSI de longe: segure para carregar a onda mental.",
            "A onda deixa lento; com meia carga inverte o controle; cheia trava 1 s e deixa 3 s sem atacar.",
        ]},
        {"title": "SESSÃO: A SUPORTE DA TURMA", "scene": "modos", "tv": "mariao", "lines": [
            "A habilidade dela é a SESSÃO: ela e os amigos perto ficam mais fortes, mais rápidos e curam um pouco.",
            "No futebol e no basquete vira SESSÃO EM GRUPO (o time todo arranca); no tênis, HIPNOSE; no 1 x 1 do basquete, ULTRA HIPNOSE.",
            "Empreendedora: na loja da fase, tudo sai 15% mais barato para ela.",
        ]},
        {"title": "CUPOM NOVO NA LOJA DE CACOS", "scene": "loja", "tv": "mariao", "lines": [
            "Tem cupom novo: ele dá 1000 cacos e a skin rara MARIÃO MENTE SUPREMA, de capa, tiara psi e macacão roxo.",
            "Qual é o cupom? Pergunte para quem sabe.",
        ]},
    ],
    "1.74.0": [
        {"title": "O ESTÁDIO SOUL STRIKE", "scene": "modos", "tv": "futebol_estadio", "lines": [
            "Antes do primeiro apito do futebol, o drone desce sobre um estádio em 3D, lotado, com telão e traves de verdade.",
            "Os dois times saem juntos do túnel do vestiário, com a IARA na frente levando a bola, e entram em campo.",
            "Cada time é apresentado no meio-campo pelo nome, com a faixa de TV. No 2 x 2, a dupla inteira.",
        ]},
        {"title": "CARA OU COROA: QUEM SAI COM A BOLA", "scene": "modos", "tv": "futebol_estadio", "lines": [
            "No círculo central, a IARA joga a moeda: CARA, o time azul sai com a bola; COROA, o vermelho.",
            "A câmera sobe até ficar de cima e o capitão sorteado começa com a bola no pé, no meio do campo.",
        ]},
        {"title": "A TAÇA NO MEIO DE CAMPO", "scene": "modos", "tv": "futebol_estadio", "lines": [
            "No apito final (e depois dos pênaltis), a IARA anuncia: FIM DE JOGO! VITÓRIA DE... e traz a taça do cristal.",
            "O campeão levanta a taça com papel picado, o outro time fica de joelhos, e vem a foto com a imprensa.",
            "A foto vai para a capa do JORNAL SOUL STRIKE. Nas regras do futebol: ENTRADA, FIM e NARRAÇÃO (CURTO no jogar de novo).",
        ]},
    ],
    "1.73.0": [
        {"title": "O COLISEU DAS ALMAS", "scene": "modos", "tv": "duelo_coliseu", "lines": [
            "Antes do ROUND 1 de todo duelo, o drone mergulha num coliseu em 3D, de noite, lotado e com tochas.",
            "A IARA apresenta o lado azul e o lado vermelho pelo nome, com a faixa de TV. No 2 x 2, a dupla inteira.",
            "A câmera sobe até ficar de cima e o duelo abre no mapa escolhido (fora do Coliseu, pelo portal das almas).",
        ]},
        {"title": "O CAMPEÃO NO MEIO DA ARENA", "scene": "modos", "tv": "duelo_coliseu", "lines": [
            "Depois do K.O. que decide o duelo, a câmera desce até o campeão: FIM DE DUELO! VITÓRIA DE...",
            "Papel picado, flashes e a volta em torno de quem ganhou, com quem perdeu de joelhos atrás.",
            "Nas regras do duelo, ENTRADA e FIM: COMPLETO (CURTO na revanche), CURTO ou DESLIGADO, e NARRAÇÃO. OK passa, START pula.",
        ]},
    ],
    "1.72.0": [
        {"title": "A CERIMÔNIA DO CAMPEÃO", "scene": "modos", "tv": "tenis_cerimonia", "lines": [
            "No fim da partida de tênis, a câmera desce até quem ganhou, de joelhos na quadra, e a IARA anuncia: VITÓRIA DE...",
            "Os dois se cumprimentam na rede, e a IARA desce da cadeira com a Taça do Soul Strike Open (com o cristal dela em cima).",
            "A taça sobe quando ela termina o nome, com os canhões de papel picado. O vice ganha o prato de prata.",
        ]},
        {"title": "FOTO COM A IMPRENSA", "scene": "modos", "tv": "tenis_cerimonia", "lines": [
            "SORRIAM PARA A FOTO! Os fotógrafos disparam os flashes, e quem ganhou beija a taça.",
            "A foto congela e vira capa do JORNAL SOUL STRIKE, com o placar. Depois vem o resultado.",
            "Nas regras do tênis, CERIMÔNIA: COMPLETA (CURTA no JOGAR DE NOVO), CURTA ou DESLIGADA. OK passa o plano, START pula.",
        ]},
    ],
    "1.71.0": [
        {"title": "A VOZ DA IARA NO TÊNIS", "scene": "modos", "tv": "tenis_entrada", "lines": [
            "Agora a IARA fala no alto-falante do estádio: chama do vestiário, dá as boas-vindas ao Soul Strike Open e apresenta cada lado pelo nome.",
            "A torcida abaixa enquanto ela fala e explode quando ela termina. A legenda continua, para quem joga sem som.",
            "Na moeda ela pergunta CARA OU COROA e anuncia quem saca. Na revanche da mesma dupla, ela avisa: TEMOS REVANCHE!",
        ]},
        {"title": "O VENCEDOR NO ALTO-FALANTE", "scene": "modos", "tv": "tenis_entrada", "lines": [
            "No fim da partida: FIM DE PARTIDA! VITÓRIA DE... e o nome de quem ganhou, com a torcida de pé.",
            "OK corta a fala e passa o plano; START pula a entrada e cala a IARA.",
            "Nas regras do tênis, NARRAÇÃO: LIGADA ou DESLIGADA (aí fica só a legenda, como antes).",
        ]},
    ],
    "1.70.0": [
        {"title": "ENTRADA EM QUADRA NO TÊNIS", "scene": "modos", "tv": "tenis_entrada", "lines": [
            "Antes do 1º saque, os dois saem do vestiário, passam pelo túnel do Hall da Fama e entram num estádio lotado, em 3D.",
            "A IARA chama cada um com a faixa de TV: o nome, o SUPER e o contra. Corrompido entra sob vaia.",
            "Cada quadra tem o seu estádio: o saibro de dia, a grama de branco e a quadra Soul à noite, de neon.",
        ]},
        {"title": "A MOEDA DA IARA", "scene": "modos", "tv": "tenis_entrada", "lines": [
            "Na rede, a IARA joga a moeda: CARA, saca o do lado azul; COROA, o do vermelho. Antes o P1 sempre sacava primeiro.",
            "Depois a câmera sobe até virar a câmera do jogo, e cada um vai para o seu lado. TEMPO!",
            "No celular aparece ENTRANDO NA QUADRA, e ele vibra quando a IARA chama o seu nome.",
        ]},
        {"title": "PULAR, ENCURTAR OU DESLIGAR", "scene": "modos", "tv": "tenis_entrada", "lines": [
            "ATACAR ou OK avança um plano e START pula tudo (no celular, AVANÇAR e PULAR).",
            "Na revanche da mesma dupla a entrada é CURTA: só a moeda e a subida da câmera.",
            "Nas regras do tênis, ENTRADA: COMPLETA, CURTA ou DESLIGADA (aí o P1 saca primeiro, como antes).",
        ]},
    ],
    "1.69.0": [
        {"title": "OS SUPERS DO TÊNIS", "scene": "modos", "tv": "tenis_super", "lines": [
            "Cada um dos 22 tem um SUPER só do tênis. A barra embaixo do nome, no placar, enche com golpe perfeito, winner e ace.",
            "Cheia, aperte o SUPER: RB no controle, Q (ou U) no teclado ou o botão pequeno em cima do losango do celular.",
            "Uns ficam armados para o próximo golpe (CORTE DE ESPADA, MIRA LASER, BOLA FANTASMA), outros valem uns segundos (GIGANTE, CHÃO CONGELADO, PAREDÃO NA REDE).",
            "SOMBRA, GANCHO e SMASH VOADOR disparam sozinhos na hora certa. A CPU usa também.",
        ]},
        {"title": "TODO SUPER TEM CONTRA", "scene": "modos", "tv": "tenis_super", "lines": [
            "Voleio antes do quique quebra o CORTE, o GRAU e a BOMBA. Deixar quicar descarrega a BOLA ELÉTRICA.",
            "Balão passa por cima do GIGANTE e do PAREDÃO. Mergulho anula o CANHÃO. Na CANETA, olhe a sombra e não o X.",
            "No VÍRUS a bola vira duas: a de verdade tem sombra. O contra de cada um aparece no cartão da escolha.",
        ]},
        {"title": "RAQUETE EM FOGO E RALI QUENTE", "scene": "modos", "tv": "tenis_super", "lines": [
            "Ganhou 3 pontos seguidos? A raquete pega fogo e a bola sai mais rápida até você perder um ponto.",
            "Do 10º golpe do ponto em diante é RALI QUENTE: a bola brilha e acelera a cada golpe.",
            "Quer só o golpe no tempo? Nas regras, SUPERS: TÊNIS LIMPO desliga os três.",
        ]},
    ],
    "1.68.0": [
        {"title": "TÊNIS NA GRAMA E NA QUADRA SOUL", "scene": "modos", "tv": "tenis_quadras", "lines": [
            "Duas quadras novas no tênis. Escolha na tela dos personagens: SAIBRO, GRAMA, SOUL ou ALEATÓRIA.",
            "Na grama a bola corre rápida e baixa, o mergulho escorrega mais longe e o fundo vai ficando gasto onde vocês pisam.",
            "A torcida da grama vem de roupa clara e chapéu de sol. Sem marca no chão, o olho da IARA mostra o rastro da bola e o ponto exato do quique.",
        ]},
        {"title": "A NOITE DA QUADRA SOUL", "scene": "modos", "tv": "tenis_quadras", "lines": [
            "A arena roxa do basquete virou quadra de tênis, à noite, com holofotes e um telão grande.",
            "A linha acende onde a bola quica, e a chapada e o smash pegam fogo.",
            "A torcida balança bastões luminosos, e no olho da IARA a linha neon pisca verde (DENTRO) ou vermelha (FORA).",
        ]},
    ],
    "1.67.0": [
        {"title": "CONTROLE DO TÊNIS EM LOSANGO", "scene": "controle", "tv": "tenis", "lines": [
            "No celular e no app, o tênis ganhou 4 botões grandes do mesmo tamanho, em losango, nas cores do controle.",
            "GOLPE embaixo (verde), BALÃO à esquerda (azul), MERGULHO à direita (vermelho) e CURTA em cima (amarelo).",
            "O GOLPE pulsa na hora de bater e vira SACAR na sua vez. Segurando, o anel enche: com a CHAPADA carregada ele diz SOLTE!",
            "O MERGULHO fica cinza enquanto recarrega.",
        ]},
        {"title": "LOSANGO NO CONTROLE E NA TV", "scene": "controle", "tv": "tenis", "lines": [
            "No controle, os botões da frente fazem o mesmo losango: A GOLPE, X BALÃO, B MERGULHO e Y CURTA. O SUPER foi para o RB.",
            "Nos primeiros pontos, a TV mostra o losango de cada jogador com os botões do aparelho dele.",
            "Vale para teclado, Xbox, PlayStation, Nintendo e celular.",
        ]},
    ],
    "1.66.0": [
        {"title": "ESTÁDIO VIVO NO TÊNIS", "scene": "modos", "tv": "tenis", "lines": [
            "Torcida nova, desenhada como os heróis, que vira a cabeça atrás da bola como no tênis de verdade.",
            "Aplauso no ponto, todo mundo de pé no game, mão na cabeça com a bola raspando a linha e OLA no rali longo.",
            "Cada lado torce para um: camisas e bandeirinhas na cor do time e a faixa VAI GEADA! na arquibancada.",
            "Os heróis que não estão jogando assistem da grade, com o gato, o cachorro e o papagaio.",
        ]},
        {"title": "GANDULAS, JUÍZES E FOTÓGRAFOS", "scene": "modos", "tv": "tenis", "lines": [
            "Depois do ponto, um gandula corre, pega a bola e volta para o lugar dele.",
            "A bola do saque vem do gandula do fundo, em arco, até a mão de quem saca. Com pressa? Aperte o GOLPE e ela chega na hora.",
            "Os juízes de linha levantam o braço no FORA, e os fotógrafos disparam o flash no ace e no game.",
        ]},
    ],
    "1.65.1": [
        {"title": "PLACAR NA CÂMERA LENTA", "scene": "modos", "tv": "tenis", "lines": [
            "Na câmera lenta do tênis, as faixas de cinema escondiam a linha do P1 no placar. Agora o placar aparece inteiro.",
            "A caixa da IARA com o FORA ou o DENTRO também fica por cima das faixas.",
        ]},
    ],
    "1.65.0": [
        {"title": "TÊNIS COM CARA DE TORNEIO", "scene": "modos", "tv": "tenis", "lines": [
            "Golpes de verdade para todo mundo: saque com troféu, direita, esquerda de duas mãos, voleio, smash e balão.",
            "Raquete nova em pixel art, com rastro no golpe e fogo na chapada e no smash.",
            "No fim do ponto, quem ganhou vibra com o punho e quem perdeu põe a mão na cabeça.",
            "A quadra virou estádio: torcida que pula no ponto, telão, gandulas e a IARA numa cadeira alta ao lado da rede.",
        ]},
        {"title": "OLHO DA IARA E CÂMERA LENTA", "scene": "modos", "tv": "tenis", "lines": [
            "A bola deixa marca e poeira no saibro. Marca que encosta na linha vale: é DENTRO, como no saibro de verdade.",
            "Bola quase na linha? A partida para um segundo e o OLHO DA IARA mostra a marca de perto.",
            "Smash que o outro não alcança e o ponto que fecha o game passam em CÂMERA LENTA, com faixas de cinema.",
        ]},
    ],
    "1.64.0": [
        {"title": "TÊNIS: PRIMEIRO TESTE", "scene": "modos", "tv": "tenis", "lines": [
            "Cartão novo no menu: TÊNIS · TESTE. Um contra um numa quadra de saibro, contra a CPU ou o P2.",
            "Aperte o GOLPE no tempo certo. O X no chão mostra onde a bola vai quicar e o boneco é puxado para lá.",
            "Saque com a barrinha: aperte para jogar a bola para cima e de novo no alto. A IARA é a juíza e grita FORA, REDE e FALTA.",
        ]},
        {"title": "OS GOLPES DO TÊNIS", "scene": "modos", "tv": "tenis", "lines": [
            "Segure o GOLPE e solte na hora: CHAPADA, rápida e baixa. Boa contra bola alta ou curta, arriscada lá do fundo.",
            "BALÃO no botão do PASSE passa por cima de quem subiu à rede. CURTINHA no COLADO morre logo depois da rede.",
            "MERGULHO no CORTE alcança bola longe, mas deixa no chão meio segundo. Bola alta perto da rede vira SMASH.",
        ]},
        {"title": "PLACAR E AJUDA", "scene": "modos", "tv": "tenis", "lines": [
            "Placar NORMAL (set até 4 games, ponto decisivo no 40 a 40, tie-break no 3 a 3) ou RELÂMPAGO (tie-break até 11).",
            "Assistência ALTA, MÉDIA ou DESLIGADA, no TAB da escolha e no pause. Perto da rede o ímã ajuda a pegar de voleio.",
            "A CPU também usa balão, curtinha, chapada e sobe à rede. Duplas e os SUPERs de cada um vêm depois.",
        ]},
    ],
    "1.63.3": [
        {"title": "CELULAR NO WINDOWS", "scene": "controle", "tv": "celular_novo", "lines": [
            "Celular não abre o controle no Windows? Aperte F8 no menu e clique em SIM no aviso do Windows.",
            "O jogo libera sozinho a porta 5000 no firewall (site e app Android), em rede privada ou pública.",
            "Também apaga o bloqueio que o Windows grava quando o aviso de rede é fechado ou fica escondido atrás do jogo.",
            "O INSTALAR.bat agora já faz essa liberação durante a instalação.",
        ]},
    ],
    "1.63.2": [
        {"title": "APP ACHA O JOGO", "scene": "controle", "tv": "celular_novo", "lines": [
            "O PROCURAR NA REDE do app confere primeiro os computadores que você já usou (do VOLTAR AO... e do DIGITAR).",
            "Se não achar, procura também na faixa de endereços desses computadores: serve para roteador com repetidor.",
        ]},
    ],
    "1.63.1": [
        {"title": "APP MAIS FIRME", "scene": "controle", "tv": "celular_novo", "lines": [
            "Se o app Android fechar sozinho, na próxima vez ele mostra o erro com um botão COPIAR, para mandar e consertar.",
            "Conserto da câmera do app: ler o QR da TV fechava o app em alguns celulares.",
            "O PROCURAR NA REDE do app não derruba mais o app quando a rede responde estranho.",
        ]},
    ],
    "1.63.0": [
        {"title": "O PORÃO E A ARENA SEM FIM", "scene": "casa", "tv": "porta", "lines": [
            "Zerou a campanha? O alçapão do quintal abre e a turma desce para o porão, no escuro, com velas.",
            "No meio, o caco do Cristal numa redoma: ATACAR conversa com a IARA, e o que ela fala muda com quantas vezes vocês zeraram.",
            "O portão roxo leva para a ARENA SEM FIM: ondas que não acabam, sem continue. A onda em que a turma chegou vira o recorde da placa.",
            "Na arena, o que vocês ganham fica lá: ao sair, as almas e as armas da campanha voltam como estavam.",
        ]},
    ],
    "1.62.0": [
        {"title": "ESTANDE DE TIRO", "scene": "casa", "tv": "porta", "lines": [
            "Zerou o capítulo 2? A porta da oficina do Borba Jr abre: bancada, exoesqueleto no cavalete e o estande de tiro.",
            "ATACAR numa baia começa o DESAFIO DE 30 S para quem estiver nas baias. Acertou rápido? NA MOSCA! Alvo deitado tira ponto.",
            "No suporte da parede, troque a arma do estande (as dos capítulos que faltam ficam no cadeado). O melhor vira RECORDE DA TURMA.",
        ]},
    ],
    "1.61.0": [
        {"title": "O SÓTÃO ABRIU", "scene": "casa", "tv": "porta", "lines": [
            "Zerou o capítulo 1? ATACAR na porta do sótão leva a turma toda lá para cima, pela escada.",
            "No varal, as fotos da turma. Na mesinha, o ÁLBUM: o jogo tira foto sozinho quando um chefe cai e quando alguém levanta o amigo.",
            "As fotos mais novas da campanha ficam presas no mural de cortiça. Lá em cima tem também uma caixa que diz NÃO MEXER...",
        ]},
    ],
    "1.60.0": [
        {"title": "SEU NOME NA TV", "scene": "controle", "tv": "celular_novo", "lines": [
            "No app Android, escolha um apelido de até 10 letras: a TV mostra ele no lugar de P1 no lobby, na escolha e em cima do boneco.",
            "Reações rápidas no app: GG, KKKK, VEM! e PALMAS aparecem num balão em cima do seu boneco, com somzinho.",
            "No fim da partida, o celular mostra o seu resumo: placar, seus números e o DESTAQUE da partida.",
        ]},
        {"title": "FALA COM O TIME", "scene": "controle", "tv": "celular_novo", "lines": [
            "Botão EQUIPE no app, no futebol, no basquete e na campanha: PASSA!, CHUTA!, AJUDA!, VOU NA FRENTE, CUIDADO! e VEM PRA CÁ.",
            "Só os colegas de time recebem: o celular deles vibra e mostra quem mandou.",
            "Na TV, a frase aparece num balão na cor do time em cima de quem mandou.",
        ]},
        {"title": "MAPA NO CELULAR", "scene": "hud", "lines": [
            "Na campanha e na Casa, o botão MAPA do app abre o mapa da fase no celular, sem pausar a TV.",
            "Na mesma tela, o CADERNO DE SEGREDOS: os achados com nome e os que faltam com a dica.",
            "Dá para andar inclinando o celular: AJUSTES DO CONTROLE > ANALÓGICO > INCLINAR.",
        ]},
        {"title": "APP QUE SE ATUALIZA", "scene": "controle", "tv": "celular_novo", "lines": [
            "Quando o jogo é mais novo que o app, aparece ATUALIZAR: o app baixa o APK do GitHub e o Android instala por cima.",
            "Segurar o ícone do app mostra VOLTAR AO JOGO, que entra direto no último computador, na mesma vaga.",
        ]},
    ],
    "1.59.0": [
        {"title": "CONTROLE NO APP ANDROID", "scene": "controle", "tv": "celular_novo", "lines": [
            "App novo: Soul Strike Controle. No Android, o celular vira controle de verdade, mais rápido que o site.",
            "Abre a câmera e lê o QR Code da TV, acha o jogo sozinho na rede ou deixa digitar o endereço.",
            "O APK vem junto de cada Release no GitHub (SoulStrikeControle.apk). O site continua valendo.",
        ]},
        {"title": "VIBRA DE VERDADE", "scene": "hud", "tv": "vibra", "lines": [
            "Vibração em 4 níveis (desligada, fraca, média e forte), diferente para dano, gol ou cesta, SUPER, compra e porta.",
            "Botão de PAUSA no app, botões arrumados para cada modo e aviso (com vibração) se o Wi-Fi cair.",
            "Lojas, ferreiro, doação, cupons e o computador da Casa também funcionam no app.",
        ]},
        {"title": "LUTA DE FOLGA", "scene": "modos", "lines": [
            "O modo LUTA saiu do menu por enquanto: ele volta quando chegarem mais lutadores.",
        ]},
    ],
    "1.58.1": [
        {"title": "LUTA DE SENTIR NA MÃO", "scene": "luta", "lines": [
            "O controle (Xbox, PS, Nintendo) agora vibra na LUTA, e não só o celular; a opção de vibração vale aqui também.",
            "Vibrada leve quando segura o golpe na defesa e forte quando cai no chão.",
            "Todo golpe faz o \"vush\" cortando o ar, mesmo quando erra.",
        ]},
    ],
    "1.58.0": [
        {"title": "LUTADORES DESENHADOS", "scene": "luta", "lines": [
            "Aryel e Cauanzera agora são desenhos de pixel art no estilo arcade, com mais de 150 quadros.",
            "Guarda respirando, andar passo a passo, socos, chutes, pulos, queda no chão e levantada.",
            "Capacete, cabo de rede, moto, bolas e ficha redesenhados no mesmo estilo; as regras continuam as mesmas.",
        ]},
        {"title": "LUTADORES DE ROUPA NOVA", "scene": "luta", "lines": [
            "Aryel de blusa de capuz rosa fofa e calça cargo com bolso; Cauanzera de agasalho preto com listras brancas.",
            "Óculos escuros no Cauanzera, roupa folgada cobrindo as juntas, dedos nos punhos e dobras no pano.",
            "Fumaça subindo das tochas e poeira no chão: a cada passo e no pé de quem apanha.",
        ]},
        {"title": "LUTA MAIS LISA", "scene": "luta", "lines": [
            "Quadros de meio no andar, na respiração e na entrada e saída dos golpes.",
            "Rastro na cor do jogador nos golpes, faísca com clarão e lascas, escudo azul na defesa.",
        ]},
    ],
    "1.57.0": [
        {"title": "MODO NOVO: LUTA", "scene": "luta", "lines": [
            "Modalidade nova no menu: LUTA, um contra um de lado no Coliseu, com lutadores altos e detalhados.",
            "Soco, chute, rasteira, voadora e o golpe FORTE com a arma de perto. Segurar para trás defende.",
            "Por enquanto lutam o Aryel e o Cauanzera. Melhor de 3 rounds de 60 segundos.",
        ]},
        {"title": "ESPECIAL E SUPER", "scene": "luta", "lines": [
            "Bater e apanhar enche a energia azul: 1 carga solta o ESPECIAL e 3 cargas, o SUPER.",
            "Aryel: APOSTA na roleta (GREEN chove moeda no outro, RED estoura nele) e GRAU DE MOTO.",
            "Cauanzera: basquete, vôlei e 100 metros, em ordem, e a ENTERRADA de SUPER.",
        ]},
    ],
    "1.56.2": [
        {"title": "CONSERTOS NO CONTROLE", "scene": "controle", "lines": [
            "Escolher o modo com o A do controle não pula mais a tela do QR Code: os celulares entram.",
            "Contra a CPU e nos treinos, o P1 não começa mais com o personagem já confirmado.",
            "O B do controle volta da escolha de personagem e da tela do QR Code, igual ao ESC.",
        ]},
        {"title": "MAIS CONSERTOS", "scene": "casa", "lines": [
            "Quem ainda apertava ATACAR no fim da partida não cai mais direto na REVANCHE.",
            "A Casa ficou mais leve: o progresso salvo não é mais lido do disco a cada quadro.",
        ]},
    ],
    "1.56.1": [
        {"title": "CONSERTOS", "scene": "loja", "lines": [
            "O 3º golpe do Martelo do Trovão Eterno não fecha mais o jogo quando tem tiro de inimigo no ar.",
            "O pet volta a comemorar quando o dono pega uma arma nova para a bolsa.",
        ]},
    ],
    "1.56.0": [
        {"title": "A MAIOR ATUALIZAÇÃO ATÉ AQUI", "scene": "novidades", "tv": "extra", "lines": [
            "46 armas novas, 41 forjadas, 12 equipamentos, 9 pets com vida, 17 segredos e trilha nova.",
            "E ainda: celular remasterizado, janelas pequenas na Casa e energia mais justa.",
            "ENTER passa as notícias. Cada uma tem a sua edição completa em OPÇÕES > NOVIDADES.",
        ]},
        {"title": "46 ARMAS NOVAS E A EXCALITORA", "scene": "loja", "tv": "arsenal", "lines": [
            "Tocha, Bisturi, Cadeira Gamer, Fax Lança-Papéis, Taser Elétrico Eletrizante e muitas mais.",
            "Cada fase tem um baú com 5 armas só dele. Nenhuma repete de uma fase para outra.",
            "No Gabinete da Mansão mora a EXCALITORA: enorme, alcança longe e não gasta energia.",
        ]},
        {"title": "BOLSA DE 3 ARMAS", "scene": "hud", "tv": "bolsa", "lines": [
            "Cada jogador leva até 3 armas, de qualquer tipo: comum, rara ou forjada.",
            "Bolsa cheia? A arma nova troca pela da mão, e a velha fica no chão, à vista de todo mundo.",
            "Arma largada não some mais. Um amigo pode pegar de volta.",
        ]},
        {"title": "ENERGIA QUE VOLTA LUTANDO", "scene": "hud", "tv": "energia", "lines": [
            "Golpe normal de arma rara de perto agora é de graça. Só o efeito especial gasta.",
            "Depois da habilidade, cada acerto devolve +3. Elites e chefões soltam orbe de +15.",
            "Segure LARGAR perto de um amigo para passar 20 de energia para ele.",
        ]},
        {"title": "41 FORJADAS NOVAS", "scene": "loja", "tv": "forja", "lines": [
            "O ferreiro agora conhece 49 forjadas: híbridas, de assinatura do herói e secretas.",
            "O LIVRO DE RECEITAS mostra quantas a turma já descobriu e dá dica das que faltam.",
            "E a arma mostra o ferreiro: brilha no +1, contorno de ouro no +2 e aura no +3.",
        ]},
        {"title": "12 EQUIPAMENTOS", "scene": "almas", "tv": "equipamento", "lines": [
            "Cada herói ganhou uma vaga de EQUIPAMENTO, ao lado da bolsa de armas.",
            "Mochila Grande dá uma 4ª vaga, Bota de Mola alonga a esquiva, Presa de Vampiro devolve vida...",
            "E a Capa da IARA segura o golpe que derrubaria você, uma vez por etapa.",
        ]},
        {"title": "PETS COM VIDA", "scene": "casa", "tv": "pets", "lines": [
            "Os 9 pets foram redesenhados com 6 jeitos: parado, andando, feliz, susto, dormindo e uma graça só deles.",
            "Eles falam num balãozinho, com som, e buscam vida, munição ou energia caída perto de você.",
            "Antes do golpe forte do chefe, o pet leva um susto e solta um \"!\": é a hora de desviar.",
        ]},
        {"title": "TRILHA NOVA, COM ORQUESTRA", "scene": "novidades", "tv": "trilha", "lines": [
            "Mais de 20 faixas novas com orquestra, coro, taikos e sintetizador, todas com o mesmo tema.",
            "Cada capítulo tem a sua música, que cresce quando a sala de luta fecha e de novo na fúria do chefão.",
            "Os efeitos foram refeitos em camadas e saem do lado da tela onde aconteceram.",
        ]},
        {"title": "TEM SEGREDO POR AÍ", "scene": "casa", "tv": "segredos", "lines": [
            "17 detalhezinhos escondidos na Casa, na campanha e nos modos. O jogo não avisa nada.",
            "Achou um? Aparece um textinho pequeno e entram 5 CACOS no pote, na primeira vez.",
            "O CADERNO DE SEGREDOS, no computador do Cauanzera, mostra o que falta com uma dica vaga.",
        ]},
        {"title": "CELULAR REMASTERIZADO", "scene": "controle", "tv": "celular_novo", "lines": [
            "Todas as telas do celular foram refeitas: letra nítida, molduras de pixel e tudo cabendo.",
            "Loja, ferreiro, altar e armário em grade de cartões, com quem atende a banca aparecendo.",
            "O ATACAR mostra a arma na mão, e o botão TESTAR VIBRAÇÃO diz por que o celular não vibra.",
        ]},
        {"title": "JANELAS PEQUENAS NA CASA", "scene": "casa", "tv": "janelas", "lines": [
            "Computador, loja de CACOS, armário e garagem abrem numa janela pequena ao lado de quem abriu.",
            "Quem está na janela sai da corda do grupo: o resto da turma anda livre.",
            "O computador virou lista: nada de digitar. E a dificuldade agora é IBRAHIN, com N.",
        ]},
    ],
    "1.55.0": [
        {"title": "VAGA DE EQUIPAMENTO", "scene": "hud", "lines": [
            "Cada herói ganhou uma vaga de EQUIPAMENTO, ao lado da bolsa de armas. Um por vez.",
            "Pegou outro? Troca, e o velho fica no chão para você ou um amigo pegar de volta.",
            "Vem do baú das recompensas, às vezes de elites e da loja: EQUIPAMENTO SURPRESA.",
            "O quadradinho dele aparece na TV, depois das armas. Ele vai junto para as próximas etapas.",
        ]},
        {"title": "12 EQUIPAMENTOS", "scene": "almas", "lines": [
            "Amuleto do Cristal, Pilha Recarregável, Presa de Vampiro, Luva de Ferreiro, Mochila Grande...",
            "...Coldre Duplo, Bota de Mola, Coração de Pedra, Crachá da Lag Lobby e Ampulheta do Templo.",
            "O Talismã da Sorte põe uma arma a mais no baú e dá mais almas.",
            "E a Capa da IARA segura o golpe que derrubaria você, uma vez por etapa.",
        ]},
    ],
    "1.54.0": [
        {"title": "41 FORJADAS NOVAS", "scene": "loja", "lines": [
            "O ferreiro agora conhece 49 forjadas. Dá para fundir sem repetir a mesma de sempre.",
            "HÍBRIDAS: 2 armas de uma família e 1 de outra. Corte com fogo vira a Katana Brasa.",
            "ASSINATURA: as 2 armas do seu herói e mais uma rara viram a forjada só dele.",
            "SECRETAS: receitas exatas, como Lança-chamas, Maçarico e Secador. Vira o Bafo do Dragão.",
        ]},
        {"title": "LIVRO DE RECEITAS", "scene": "loja", "lines": [
            "No ferreiro tem o LIVRO DE RECEITAS: mostra quantas a turma já descobriu, das 49.",
            "Cada vez que você abre, ele dá uma dica de uma forjada que ainda falta.",
            "A forjada descoberta fica salva para sempre, em todas as campanhas.",
        ]},
    ],
    "1.53.0": [
        {"title": "ARMA COM CARA DE EVOLUÍDA", "scene": "loja", "lines": [
            "Agora dá para ver o ferreiro na arma: no +1 o metal brilha mais, no +2 ganha contorno de ouro.",
            "No +3 o contorno fica dourado claro e a arma ganha uma aura de luz em volta.",
            "Encantou? FOGO deixa a lâmina em brasa, GELO deixa azul gelado e RAIO deixa amarelo elétrico.",
            "Vale na mão do herói e nas vagas da bolsa, em cima do seu quadro na TV.",
        ]},
    ],
    "1.52.0": [
        {"title": "46 ARMAS NOVAS", "scene": "loja", "lines": [
            "Chegaram 39 armas raras e roubadas novas nos baús: Tocha, Bisturi, Fax Lança-Papéis, Cadeira Gamer...",
            "E as redundantes: Taser Elétrico Eletrizante, Cajado do Gelo Gelado, Bomba Explosiva que Explode.",
            "Muitas não gastam energia nenhuma, como o Estilingue, o Grampeador e a Pistola Atiradora de Tiros.",
            "Inimigos agora também derrubam 7 armas de tiro de graça: escopeta, carabina, submetralhadora...",
        ]},
        {"title": "CADA BAÚ É ÚNICO", "scene": "mapa_fase", "lines": [
            "Cada fase tem um baú com 5 armas que só ele tem. Nenhuma arma repete de uma fase para outra.",
            "No Gabinete da Mansão, o baú guarda a EXCALITORA. Tirada da pedra de inscrição. A pedra veio junto.",
            "Ela é enorme, alcança longe e não gasta energia, mas deixa o herói mais lento.",
        ]},
    ],
    "1.51.0": [
        {"title": "ENERGIA MAIS JUSTA", "scene": "hud", "lines": [
            "Armas raras e forjadas de perto: o golpe normal agora é de graça. Só o efeito especial gasta.",
            "O giro do machado, a onda da Lâmina Solar, o raio do Martelo do Trovão, o 3º golpe do teclado.",
            "Sem energia, a arma ainda bate, só que sem o efeito. A Foice do Ceifador continua gastando.",
        ]},
        {"title": "ENERGIA QUE VOLTA LUTANDO", "scene": "almas", "lines": [
            "Usou a habilidade? Cada acerto nos 2 segundos seguintes dá +3 de energia, até +15.",
            "Derrubar inimigo com arma de perto dá +2, e esquiva perfeita dá +4.",
            "Elites e chefões soltam um orbe grande de +15. Melhoria nova: SIFÃO, dano que vira energia.",
            "Segure LARGAR perto de um amigo para passar 20 da sua energia para ele.",
        ]},
    ],
    "1.50.0": [
        {"title": "BOLSA DE 3 ARMAS", "scene": "hud", "lines": [
            "Cada jogador agora tem uma BOLSA com 3 vagas, e cabe qualquer arma: comum, rara ou forjada.",
            "Começa com as 2 do herói e uma vaga livre. Pegou outra arma? Ela entra na vaga.",
            "Bolsa cheia: a arma nova troca pela da mão, e a da mão fica no chão para quem quiser.",
            "As 3 vagas aparecem em cima do seu quadro na TV, com a da mão marcada na sua cor.",
        ]},
        {"title": "ARMA NÃO SOME MAIS", "scene": "loja", "lines": [
            "Acabou a mochila invisível: a arma do herói que você trocou fica no chão, onde dá para ver.",
            "Arma que um jogador largou nunca some sozinha, nem com o mapa cheio de armas de inimigo.",
            "Dá para largar até a arma do próprio herói, e um amigo pode pegar ela. Bolsa vazia: é no soco.",
            "A forjada usa as 3 armas da bolsa e ocupa uma vaga só: sobram 2 para pegar mais armas.",
        ]},
    ],
    "1.48.0": [
        {"title": "PETS COM VIDA", "scene": "casa", "lines": [
            "Os 9 pets foram redesenhados com 6 jeitos: parado, andando, feliz, susto, dormindo e uma graça só deles.",
            "A capivara ganha um passarinho na laranja, o caramelo dá a pata e o jabuti some no casco.",
            "Na Casa, ficou parado uns 30 segundos? O pet tira um cochilo do seu lado.",
        ]},
        {"title": "O PET FALA", "scene": "casa", "lines": [
            "Agora eles falam num balãozinho, com som: miado, latido, bip, tlin...",
            "Falam quando você cai, levanta, fica parado, acha o chefe, pega arma rara ou limpa a sala.",
            "No máximo uma fala a cada 20 segundos por pet. Em OPÇÕES > FALAS DOS PETS dá para deixar POUCAS ou DESLIGADAS.",
        ]},
        {"title": "O PET AJUDA UM POUCO", "scene": "casa", "lines": [
            "A cada 4 segundos o pet busca um item caído perto de você: vida, fúria, munição ou orbe de energia.",
            "Antes do golpe forte do chefe, ele leva um susto e solta um \"!\": é a hora de desviar.",
            "A ajuda é igual para todos os pets, da Casa ou da loja de CACOS.",
        ]},
    ],
    "1.47.0": [
        {"title": "IBRAHIN COM N", "scene": "loja", "lines": [
            "A dificuldade agora se escreve do jeito certo: IBRAHIN, com N no final.",
            "Nada muda no seu progresso: selos, cacos e recordes continuam lá.",
        ]},
    ],
    "1.46.0": [
        {"title": "FORJADA COM COMPANHIA", "scene": "loja", "lines": [
            "Fundiu as três armas? Agora dá para pegar arma comum de novo, ao lado da forjada.",
            "Cabe uma de tiro e uma de perto junto com ela: chão, vitrine ou armário.",
            "Largou a forjada? As comuns que estavam com ela ficam no lugar das do herói.",
        ]},
        {"title": "UM PET POR JOGADOR", "scene": "casa", "lines": [
            "Cada jogador leva um pet só: adotar outro bicho da Casa devolve o que você tinha.",
            "Pegar um pet da loja no armário manda o bicho da Casa de volta para o cantinho dele.",
        ]},
    ],
    "1.45.0": [
        {"title": "ENERGIA NA LOJA", "scene": "loja", "lines": [
            "A loja da fase agora vende ENERGIA: 20 almas enchem 100 da barra, metade dela.",
            "Tem na lojinha da sala inicial e na loja completa, logo abaixo da poção de vida.",
            "Barra cheia, a loja não deixa comprar. No Ibrahin e no Borba, fica mais cara como o resto.",
            "Pelo celular também: o item aparece com um frasco azul.",
        ]},
    ],
    "1.44.0": [
        {"title": "PETS NA LOJA DE CACOS", "scene": "casa", "lines": [
            "A seção PETS da loja abriu: capivara, mico-leão-dourado, tuiuiú filhote e jabuti.",
            "E dois que voam do seu lado: o mini-drone da Lag Lobby e o Caquinho, um caco que ganhou vida.",
            "Cada pet custa 250 cacos e é só enfeite: não bate, não apanha, não muda nada na luta.",
        ]},
        {"title": "O PET NO ARMÁRIO", "scene": "casa", "lines": [
            "Comprou? Vá ao seu armário: embaixo das roupas tem a linha PET. Escolha e ele já vem atrás.",
            "O pet fica com o jogador (P1 a P4) e vai junto para as fases, mesmo trocando de herói.",
            "Dois jogadores podem levar o mesmo bicho, e o gato, o cachorro e o papagaio continuam na Casa.",
        ]},
    ],
    "1.43.0": [
        {"title": "LOJA DE CACOS", "scene": "casa", "lines": [
            "Tem banca nova no quintal da Casa: a LOJA DE CACOS. Chegue perto e ATACAR abre.",
            "Ela abre com as seções SKINS e PETS (os pets chegam em breve). Dentro, as skins viram cartas.",
            "Cacos são os caquinhos do cristal da IARA. Ficam salvos no computador, num pote só da turma.",
            "Zerar a campanha inteira paga uns cacos, mais na dificuldade alta, e o dobro na primeira vez.",
            "Na loja só tem enfeite: skin não muda dano, vida, energia nem arma.",
        ]},
        {"title": "SKINS NOVAS", "scene": "loja", "lines": [
            "Por 300 cacos: Fantasma Lençol da Vó, Atirador Cangaceiro, Tanque de Obsidiana e Titã Rei Momo.",
            "Cada skin vem com um efeito em volta do herói: poeira, confete, brasa de obsidiana...",
            "A loja já abre na skin do herói que você está jogando. Comprou, ela é da turma.",
            "Para vestir, vá ao seu ARMÁRIO (P1 a P4, ao lado da loja) e escolha a roupa do seu herói.",
            "Armário piscando: tem skin nova esperando. Trocar de roupa lá é sempre de graça.",
            "A skin fica no herói e vale na Casa e na campanha. No futebol e no basquete, o uniforme.",
        ]},
        {"title": "CUPONS", "scene": "casa", "lines": [
            "O botão INSERIR CUPOM fica lá em cima: digite pelo teclado da TV ou direto no celular.",
            "Cada cupom vale uma vez por save e pode dar cacos e até uma skin rara que não se compra.",
            "As quatro raras são da turma original: Albeguinio, Cauanzera, Aryel e Borba Jr.",
        ]},
    ],
    "1.42.0": [
        {"title": "O BAÚ NÃO ESCOLHE POR VOCÊ", "scene": "corredores", "lines": [
            "Abrindo o baú, as armas raras saltam para o chão, na frente dele: uma por jogador e mais uma.",
            "Ninguém troca de arma sozinho: vá até a que quiser, veja o nome e ATACAR pega.",
            "A rara que você tinha fica no chão no lugar, e o amigo pode pegar.",
        ]},
        {"title": "CORREÇÕES", "scene": "mapa_fase", "lines": [
            "Trocar de arma não duplica mais: a arma do seu herói volta para a mochila, não para o chão.",
            "Os drones e os outros chamados do chefe nascem dentro da sala, e não mais no corredor.",
            "Inimigo que escapar da sala de luta volta para dentro: a sala sempre dá para limpar.",
        ]},
        {"title": "FUSÃO DE VERDADE", "scene": "loja", "lines": [
            "No ferreiro, FUNDIR AS 3 ARMAS agora junta as três numa só: sobra só a forjada na mão.",
            "Quer as armas do herói de volta? LARGAR ARMA solta a forjada no chão.",
            "Com a forjada na mão não dá para pegar arma comum: largue ela antes.",
        ]},
    ],
    "1.41.0": [
        {"title": "CRÉDITOS NOVOS", "scene": "mansao", "lines": [
            "Os créditos do fim da campanha e do cinema agora abrem com CRIADO POR: Cauã Pedrozo Brito.",
            "Os amigos ganharam a seção QUEM TESTOU PRIMEIRO, cada um com o personagem que inspirou.",
            "O jogo nasceu como projeto de faculdade e ganhou corpo. Valeu, turma, por estar junto desde o começo!",
        ]},
    ],
    "1.40.0": [
        {"title": "PARA ONDE?", "scene": "casa", "lines": [
            "No começo da campanha, ATACAR no carro do quintal abre o PARA ONDE?.",
            "Escolha o capítulo da viagem: só aparecem liberados os que vocês já alcançaram.",
            "Começar mais adiante dá almas e melhorias, como no menu da campanha.",
            "Mudou de ideia? Escolha de novo: o bônus não soma duas vezes.",
            "Enquanto alguém escolhe, o carro espera. No CONTINUAR e no passeio não tem.",
        ]},
    ],
    "1.39.0": [
        {"title": "A HISTÓRIA COSTURADA", "scene": "iara", "lines": [
            "Uma voz roxa sai do cristal e tenta cada amigo: o Aryel, o Borba Jr, o Albeguinio.",
            "No capítulo 4 ela entra no servidor e ganha nome: é a IARA.",
            "A Patrulha Cinza volta na Mansão do Carimbo, com contrato assinado pela IARA.",
            "Albeguinio e Cauanzera agora acordam no fim do capítulo 2, e dá para ver quem pega o caco.",
        ]},
        {"title": "COMEÇA E TERMINA NA CASA", "scene": "casa", "lines": [
            "A campanha abre numa noite de encontro na Casa, com o Aryel saindo de moto.",
            "Depois dos créditos vem o epílogo: pão da padaria da família, City consertado e café com a IARA.",
            "No final, a turma chega a pé depois da luta. O City quebrou de novo.",
        ]},
        {"title": "OS CHEFES FALAM", "scene": "mansao", "lines": [
            "Cada chefe solta três falas na luta: ao entrar, quando cansa e quando a vida está acabando.",
        ]},
        {"title": "A HISTÓRIA VIROU FILME", "scene": "casa", "lines": [
            "Cada cena da campanha agora é animada: câmera andando, gente entrando, clarão e chuva.",
            "As cenas passam sozinhas, com legenda. ATACAR adianta, ESC pula.",
        ]},
        {"title": "SALA DE CINEMA", "scene": "casa", "lines": [
            "No CINEMA, a turma entra, senta nas poltronas e a luz apaga.",
            "O telão vem chegando até ocupar a tela inteira, e o filme passa sozinho.",
            "FILME COMPLETO vai da abertura ao epílogo, com a plateia reagindo e aplaudindo no fim.",
            "Segure ESC para sair no meio.",
        ]},
    ],
    "1.38.0": [
        {"title": "SALAS MOBILIADAS", "scene": "mapa_fase", "lines": [
            "As salas de luta ganharam móveis do capítulo, desenhados no mesmo capricho dos heróis.",
            "Na floresta: árvores, tronco caído, pedras e moitas. No Lag Lobby: rack, mesa com PC e caixas.",
            "Na clínica: cadeiras de espera, biombo e carrinho de spa. Na Mansão: relógio, poltronas e busto.",
            "Poças de luz no chão de cada sala, e nenhum móvel fecha porta ou caminho.",
        ]},
    ],
    "1.37.0": [
        {"title": "MASCOTES DA CASA", "scene": "casa", "lines": [
            "O gato laranja dorme no sofá, o Caramelo mora na casinha do quintal e o papagaio no poleiro.",
            "Chegue perto do cantinho e aperte ATACAR para adotar. Ele passa a te seguir, nas fases também.",
            "Cada bicho tem um dono só, e fica guardado de uma vez para a outra.",
            "Para devolver, leve o bicho até o cantinho dele e aperte ATACAR.",
        ]},
        {"title": "CASA ACONCHEGANTE", "scene": "casa", "lines": [
            "A luz das janelas segue o relógio: dourada de manhã, alaranjada à tarde e luar de noite.",
            "De noite o vidro escurece e aparecem a lua e as estrelas.",
            "Padaria com pão francês, sonho, baguete, pão de queijo e croissant, e o forno soltando fumaça.",
            "O exoesqueleto do Borba Jr ganhou pistões, núcleo aceso e capacete com viseira.",
        ]},
    ],
    "1.36.0": [
        {"title": "GARAGEM CAPRICHADA", "scene": "casa", "lines": [
            "Lá embaixo, a garagem ganhou piso de epóxi com placas, marcas de pneu e manchas de óleo.",
            "Parede de bloco com a faixa de aviso, placa de neon GARAGEM DA TURMA e painel de ferramentas.",
            "Cada vaga tem faixa amarela, batente e o nome do carro pintado no chão.",
            "Estante com um troféu para cada selo da campanha, carrinho de ferramentas, pneus e tambor.",
        ]},
    ],
    "1.35.0": [
        {"title": "OS CARROS DA TURMA", "scene": "casa", "lines": [
            "O City do João agora é o sedã 2026, azul acinzentado, com farol de LED e roda de 5 raios.",
            "O Uno Mille branco ficou quadradinho de verdade, com a calota de 4 furos.",
            "A moto do Aryel ganhou carenagem laranja, garfo dourado e escapamento cromado.",
        ]},
        {"title": "A ESTRADA DA VIAGEM", "scene": "casa", "lines": [
            "Céu em degradê com nuvens, morros em duas camadas e o bairro com casinhas e árvores.",
            "Calçada com postes e asfalto granulado. Depois vem o cenário do capítulo.",
            "Dá para ver a turma pelo vidro do carro, e as rodas giram de verdade.",
        ]},
    ],
    "1.34.0": [
        {"title": "QUEM ATENDE A LOJA", "scene": "loja", "lines": [
            "A loja e o ferreiro agora têm gente atrás do balcão, desenhada como os heróis.",
            "Cap. 1: o mascate de chapéu e o ferreiro ruivo martelando a bigorna.",
            "Cap. 2: o técnico do lado da máquina de venda e o soldador de máscara.",
            "Cap. 3: a atendente de jaleco rosa e o técnico dos aparelhos de estética.",
            "Cap. 4: o mordomo com a bandeja e o ourives de lupa no olho.",
        ]},
        {"title": "SALA DE RECOMPENSAS", "scene": "loja", "lines": [
            "Cada capítulo tem o seu baú: baú de madeira, cofre, maleta de beleza e arca de mogno.",
            "O armário de armas também muda: madeira, rack de servidor, armário rosa e cristaleira.",
            "A fogueira vira tambor com fogo na Lag Lobby, difusor de vapor na clínica",
            "e lareira de mármore na mansão. Todas continuam curando do mesmo jeito.",
        ]},
    ],
    "1.33.0": [
        {"title": "CANTOS FECHADOS", "scene": "casa", "lines": [
            "As paredes que se encostam agora são uma peça só, na Casa e em todas as fases.",
            "Em cima aparece o topo da parede, embaixo a frente, com um contorno só em volta.",
            "Cada sala virou um quadrado fechado de verdade, sem emenda nos cantos.",
        ]},
        {"title": "CASA MAIS BONITA", "scene": "casa", "lines": [
            "Chão de carvalho claro e tapete persa vinho com franja na sala.",
            "Vasos diferentes, placa GREEN! com moldura, roleta vermelha e creme.",
            "Os craques do quintal ganharam pódio de pedra com plaquinha e holofote.",
            "Horta com espantalho e mangueira, alçapão do porão com corrente e cadeado.",
            "A garagem do quintal tem telhado de telha, portão de enrolar e placa.",
        ]},
    ],
    "1.31.0": [
        {"title": "UM MAPA POR CAPÍTULO", "scene": "casa", "lines": [
            "Cada capítulo tem o seu formato de mapa.",
            "Capítulo 1: a cruz de sempre, com a abertura no meio.",
            "Capítulo 2: a torre da Lag Lobby, subindo andar por andar até a cobertura.",
            "Capítulo 3: o corredor da clínica, da recepção até o fim, com a farmácia de lado.",
            "Capítulo 4: o pátio da mansão, com as salas em volta e o chefe no salão do fundo.",
        ]},
        {"title": "FASES ESPELHADAS", "scene": "casa", "lines": [
            "As três fases do capítulo usam o mesmo formato, mas espelhado.",
            "A segunda vira de lado, e a terceira vira também de cima para baixo (a torre sempre sobe).",
            "O mapinha do canto acompanha o formato novo.",
        ]},
    ],
    "1.30.0": [
        {"title": "GARAGEM LÁ EMBAIXO", "scene": "casa", "lines": [
            "A garagem virou um lugar de verdade: ATACAR no portão e a turma desce a rampa.",
            "Lá embaixo ficam três vagas: o City, o Uno e a moto.",
            "Ande até um carro e aperte ATACAR para ir com ele. O menu da lista continua na estante.",
            "Carro que ainda não foi liberado fica coberto com a lona.",
            "Para voltar, é só subir a rampa: vocês saem na porta da garagem.",
        ]},
        {"title": "SALÃO DOS CORROMPIDOS", "scene": "casa", "lines": [
            "Descendo a escada no fundo da garagem tem o salão dos corrompidos.",
            "Zerou o capítulo, o corrompido dele ganha um lugar lá, e dá para conversar com ele.",
            "Pedestal vazio mostra qual capítulo falta zerar.",
            "A estante de troféus fica do lado das vagas.",
        ]},
    ],
    "1.29.0": [
        {"title": "PASSEAR NA CASA", "scene": "casa", "lines": [
            "Modo novo na campanha, em EXTRAS: PASSEAR NA CASA.",
            "Entra direto na Casa da turma, sem fase, sem tempo e sem mexer no save.",
            "Dá para usar tudo: computador, roleta, padaria, horta, garagem e a armadura de Uno.",
            "O City fica parado. Para voltar ao menu, é pela pausa.",
        ]},
        {"title": "O MAPINHA DA CASA", "scene": "casa", "lines": [
            "A Casa agora tem um mapinha no canto, como o das fases.",
            "Ele mostra a casa, o quintal e o canto de cada um.",
            "Cada jogador é um ponto na cor dele. As portas trancadas ficam em cinza.",
        ]},
    ],
    "1.28.0": [
        {"title": "O COMPUTADOR NO CELULAR", "scene": "casa", "lines": [
            "Abriu o PC do Cauanzera ou o notebook do Albeguinio, o celular mostra a tela dele.",
            "Toque direto nela para clicar. Tocou no terminal, no endereço ou na senha, sobe o teclado.",
            "O celular mostra só a linha digitada. O que você escreve aparece na TV na hora.",
            "FECHAR TUDO fica sempre no alto do celular.",
        ]},
        {"title": "SETINHA E TECLADO NA TELA", "scene": "casa", "lines": [
            "No controle ou no teclado, o analógico move uma setinha e ATACAR clica.",
            "Para digitar, aparece um teclado na tela, com sugestões dos comandos.",
            "Cada janela tem um X. Segurar ESQUIVA por 1 segundo fecha tudo.",
        ]},
        {"title": "COMANDOS DE VERDADE", "scene": "casa", "lines": [
            "O terminal entende LS, CAT, LIMPAR, EXIT e DESLIGAR, além do AJUDA.",
            "No navegador dá para digitar o endereço: SOULWIKI, PADARIA, LAGLOBBY e mais.",
            "Endereço que não existe dá página 404, com o cristal quebrado.",
        ]},
    ],
    "1.27.0": [
        {"title": "A GARAGEM ABRIU", "scene": "casa", "lines": [
            "A garagem da Casa agora abre desde o começo. ATACAR na porta escolhe com o que a turma sai.",
            "City do João sempre. Uno branco depois do capítulo 1. Moto do Aryel depois do capítulo 2.",
            "O Uno perde a porta no caminho. De moto, o P1 vai na frente empinando.",
            "Lá dentro ficam os troféus de cada dificuldade e quantos corrompidos já foram liberados.",
        ]},
        {"title": "ARMADURA DE UNO", "scene": "casa", "lines": [
            "No capítulo 1, a armadura de Uno do canto do Cauanzera dá para vestir. Só um jogador veste.",
            "Ela segura 8 golpes inteiros. A cada 2, cai uma peça: retrovisor, porta, capô e para-choque.",
            "Quem veste anda um pouco mais devagar. No capítulo 2 ela fica para trás: PERDA TOTAL.",
        ]},
    ],
    "1.26.0": [
        {"title": "TODOS NO CITY", "scene": "casa", "lines": [
            "A saída da Casa agora é o City do João, estacionado no quintal.",
            "Com todo mundo em volta do carro, a contagem começa e o grupo pega a estrada.",
            "O caminho de terra do quintal leva direto até ele.",
        ]},
        {"title": "O CITY QUEBROU", "scene": "casa", "lines": [
            "A viagem passa pelo bairro e chega no cenário do capítulo, com os quatro nas janelas.",
            "No meio do caminho o carro falha, solta fumaça e faz PUFF. Daqui é a pé.",
            "ESQUIVA pula a cena.",
        ]},
    ],
    "1.25.0": [
        {"title": "CONVERSA NO BOTÃO", "scene": "casa", "lines": [
            "Na Casa da turma, ninguém fala mais sozinho quando você passa perto.",
            "Chegou perto de alguém da vitrine ou de um retrato, aparece um balão com ... em cima dele.",
            "ATACAR conversa: uma frase por toque. Apertou de novo, vem a próxima.",
        ]},
        {"title": "UM DE CADA VEZ", "scene": "casa", "lines": [
            "Perto da mesa, da moto, da roleta ou da padaria, o ATACAR continua usando essas coisas.",
            "Com dois por perto, conversa quem estiver mais perto. O balão do vizinho some.",
        ]},
    ],
    "1.24.0": [
        {"title": "A FASE É UM MAPA SÓ", "scene": "mapa_fase", "lines": [
            "Cada fase agora é um mapa inteiro, a pé, com as salas ligadas por corredores.",
            "Saindo da Casa pelo portal, o grupo chega na abertura, com a lojinha e o altar.",
            "No fim da fase, um portal leva para a próxima. Na 3ª de cada capítulo, depois do chefe.",
        ]},
        {"title": "SALAS QUE TRANCAM", "scene": "mapa_fase", "lines": [
            "Entrou numa sala de luta, as portas fecham até a última onda cair.",
            "Cada fase tem uma sala de luta nova no meio do caminho e uma sala de recompensa.",
            "A sala do chefe só abre depois que as outras duas salas de luta forem limpas.",
        ]},
        {"title": "O MINI MAPA", "scene": "mapa_fase", "lines": [
            "No canto da tela, um mapinha mostra onde o grupo está, em dourado.",
            "As salas já visitadas ficam cinza. As que faltam aparecem com um ?.",
        ]},
    ],
    "1.23.0": [
        {"title": "PLANTÃO SOUL STRIKE", "scene": "novidades", "tv": "estudio", "lines": [
            "As novidades viraram um telejornal: cada versão é uma edição e cada novidade é uma notícia.",
            "Cada notícia tem a sua imagem ao vivo, e a lista do lado marca o que você já viu.",
            "Atualizou depois de muito tempo? Aparecem todas as versões que você ainda não viu.",
        ]},
        {"title": "NO CELULAR E NO ARQUIVO", "scene": "hud", "lines": [
            "No celular, os botões < PULAR > viram as notícias de qualquer jogador.",
            "Em OPÇÕES > NOVIDADES fica o arquivo com todas as edições, desde a 1.1.0.",
        ]},
    ],
    "1.22.0": [
        {"title": "CORREDORES DECORADOS", "scene": "corredores", "lines": [
            "A sala inicial e o corredor de cada capítulo ganharam enfeites nos cantos, sem fechar o caminho.",
            "Trilha com tochas, barris e cogumelos. Lag Lobby com racks, cones e bebedouro.",
            "Clepalovers com cadeiras de espera. Mansão com retratos, bustos e pilhas de papel.",
        ]},
        {"title": "A PLACA DO CORREDOR", "scene": "corredores", "lines": [
            "Todo corredor tem uma placa perto de onde o grupo chega. Leia antes de seguir.",
            "Os acampamentos antigos saíram do jogo: a fase só vai em frente.",
        ]},
    ],
    "1.21.0": [
        {"title": "O PC DO CAUANZERA", "scene": "computador", "lines": [
            "Na Casa da turma, ATACAR na mesa do Cauanzera liga o CAUANZERA OS: arquivos, navegador e terminal.",
            "O notebook do Albeguinio abre no modo hacker. A senha todo mundo já sabe.",
            "A janela aparece na TV, em cima da mesa, e no celular de quem abriu.",
        ]},
        {"title": "LIBERAR TUDO", "scene": "computador", "lines": [
            "No terminal do PC, liberar --tudo libera os 4 capítulos, os 4 corrompidos no duelo e as portas da casa.",
            "No notebook é a invasão do cristal, com mais firula. Fica salvo para sempre, sem selo de recorde.",
            "A tela fica branca com LIBERANDO... e a casa volta com tudo aberto.",
        ]},
        {"title": "OS CANTOS DA TURMA", "scene": "cantos", "lines": [
            "A moto do Aryel dá grau. A roleta gira e para no GREEN ou no RED.",
            "Na padaria do João, pegue a senha e espere o pão quentinho sair do forno.",
        ]},
    ],
    "1.20.0": [
        {"title": "CASA DA TURMA", "scene": "casa", "lines": [
            "A campanha começa na casa da turma. O CONTINUAR também volta por ela.",
            "Cada amigo tem o seu canto. A saída do quintal leva o grupo para a fase.",
            "O livro do Cauanzera mostra um versículo diferente cada vez que é aberto.",
        ]},
        {"title": "A VITRINE FALA", "scene": "casa", "lines": [
            "Chegue perto de um herói da vitrine e ele fala, cada vez uma frase.",
            "Regue a horta com ATACAR. Com os quatro canteiros regados juntos, nasce uma flor grande.",
            "As portas trancadas abrem conforme a campanha avança.",
        ]},
    ],
    "1.19.0": [
        {"title": "O CELULAR VIBRA", "scene": "hud", "lines": [
            "O celular vibra quando o seu herói apanha, no gol, na cesta e no SUPER.",
            "Funciona no Android. O botão VIBRAR do celular e a opção VIBRAÇÃO desligam tudo.",
        ]},
        {"title": "CHAMADA NA PORTA", "scene": "lag", "lines": [
            "Na campanha, quando o grupo está na porta e falta você, o celular chama a cada 3 segundos.",
            "Ele também vibra em cada segundo da contagem e na hora em que o grupo vai.",
        ]},
    ],
    "1.18.0": [
        {"title": "A FASE VAI EM FRENTE", "scene": "lag", "lines": [
            "Ninguém volta mais para o acampamento: a fase começa numa sala inicial com a lojinha e o altar.",
            "Depois da masmorra 1 vem um corredor com o baú, a fogueira, a loja, o ferreiro e o armário.",
            "A masmorra 2 termina num portal que leva o grupo direto para a próxima fase.",
        ]},
        {"title": "TODOS JUNTOS NA PORTA", "scene": "hud", "lines": [
            "Portas e portal só levam o grupo com todo mundo dentro: aí corre uma contagem de 2 segundos.",
            "Quem sair zera a contagem. Celular desconectado não trava ninguém, e o herói vai junto.",
            "Se alguém travar por 20 segundos, o P1 pode ir assim mesmo com ATACAR.",
        ]},
        {"title": "INICIAR BATALHA", "scene": "perigos", "lines": [
            "Na entrada de cada masmorra tem um botão: os inimigos só saem quando alguém aperta.",
            "Dá tempo de o grupo se arrumar, trocar de arma e respirar antes da luta.",
        ]},
    ],
    "1.17.0": [
        {"title": "PÊNALTIS 1 x 1", "scene": "penalti", "lines": [
            "No menu do futebol, PÊNALTIS 1 x 1: um herói de cada lado, que bate e defende.",
            "5 cobranças para cada um e morte súbita. Sem o P2, a CPU vai para o gol (1 2 3 escolhe a dificuldade).",
            "A disputa de antes continua lá, agora com o nome PÊNALTIS 2 x 2.",
        ]},
        {"title": "CAPAS DOS MODOS", "scene": "modos", "lines": [
            "As capas da lista de modos mostram o cenário de verdade, com luz e partículas.",
            "Os nomes dos modos não saem mais cortados.",
        ]},
    ],
    "1.16.0": [
        {"title": "LOJA E FERREIRO NO CELULAR", "scene": "loja", "lines": [
            "Cada linha da loja e do ferreiro no celular mostra a imagem da arma.",
            "No ferreiro, o celular mostra no que a arma vira: o nível, o dano e o pente de antes e depois.",
            "Os três encantos viram botões, e a fusão mostra a forjada que sai (ou a silhueta, se for segredo).",
        ]},
        {"title": "VITRINE DA LOJA", "scene": "loja", "lines": [
            "A loja mostra duas armas de outros heróis, uma de tiro e uma de perto, por 40 almas cada.",
            "Ela vai direto para a mão; a que ela troca fica no chão, na frente da banca.",
            "A ARMA SURPRESA (25) entra no lugar da arma sorteada. A energia aparece ao lado das almas.",
        ]},
    ],
    "1.15.0": [
        {"title": "TUDO EM DOBRO DE DETALHE", "scene": "modos", "lines": [
            "Todos os personagens, criaturas e as 68 armas redesenhados com o dobro de detalhe.",
            "Mais volume: sombra fria, brilho quente e contorno fino. Nenhum desenho cortado na borda.",
            "Chão, paredes, explosões e itens também foram lapidados.",
        ]},
        {"title": "TELAS NOVAS", "scene": "novidades", "lines": [
            "Logo em degradê com brilho, brasas subindo nos menus e o elenco num palco no início.",
            "Na escolha de lutadores, cada um ganha um canhão de luz na cor do jogador.",
            "No basquete a escolha mostra a quadra e o SUPER certo, também no celular.",
        ]},
        {"title": "TV ANTIGA", "scene": "loja", "lines": [
            "Loja, pausa, menus de cada jogador e a escolha de armas abrem e fecham como TV de tubo.",
        ]},
    ],
    "1.14.0": [
        {"title": "CAPÍTULO 4: MANSÃO DO CARIMBO", "scene": "mansao", "lines": [
            "O último capítulo: Cuiabrasa, estado de Mato Grelhado, 47°C na sombra.",
            "O Cauanzera ligou a lasquinha do caco no servidor e nasceu a IARA. Deu ruim.",
            "Três fases novas: Sede, Pátio e CPD, Gabinete. Dez monstros da repartição.",
        ]},
        {"title": "PERIGOS DA MANSÃO", "scene": "perigos", "lines": [
            "A fila anda e arrasta quem está nela. Pilhas de processo caem do alto.",
            "No pátio, fique na sombra. No CPD, ATACAR perto dos no-breaks traz a luz de volta.",
            "Na sala de reunião, a apresentação puxa todo mundo para o meio.",
        ]},
        {"title": "O CHEFE FINAL", "scene": "iara", "lines": [
            "Cauanzera Corrompido em 3 etapas: ele, a IARA presa por 4 cabos e a fusão dos dois.",
            "Quando a vida dele baixar, a turma chega para ajudar. O golpe final é tirar da tomada.",
        ]},
        {"title": "ZEROU? TEM PRESENTE", "scene": "novidades", "lines": [
            "Cauanzera Corrompido jogável, mapas de Cuiabrasa no duelo, futebol e basquete.",
            "REUNIÃO DOS CORROMPIDOS: os 4 chefes em sequência. CINEMA: todas as histórias.",
            "Selos de zerado por dificuldade, o crachá da Mansão nas regras e a IARA mascote.",
        ]},
    ],
    "1.13.0": [
        {"title": "CINCO DIFICULDADES", "scene": "perigos", "lines": [
            "A campanha agora tem FÁCIL, NORMAL, DIFÍCIL, IBRAHIN e BORBA.",
            "IBRAHIN: toma cuidado jovi, esse é difícil. Inimigos com poderes extras e só 1 continue.",
            "BORBA: sensacional. Sem cura entre as fases e cada um só é levantado uma vez por masmorra.",
        ]},
        {"title": "ENERGIA", "scene": "almas", "lines": [
            "Armas raras, roubadas e forjadas gastam energia (barra azul de 200) em vez de pente.",
            "A energia não volta sozinha: pegue os orbes azuis que os inimigos soltam.",
            "Sem energia, a arma de tiro vira arma de bater. A arma do seu herói é sempre de graça.",
        ]},
        {"title": "LARGAR A ARMA", "scene": "loja", "lines": [
            "LARGAR ARMA agora é um botão: LB, touchpad do PlayStation, R no teclado ou LARGAR no celular.",
            "No acampamento, o ARMÁRIO guarda até 4 armas do grupo para quem quiser pegar depois.",
        ]},
    ],
    "1.12.0": [
        {"title": "CAPÍTULO 3: CLEPALOVERS", "scene": "clinica", "lines": [
            "A campanha ganhou o capítulo 3: a Clínica Clepalovers, tomada pelo caco do fragmento.",
            "Três fases novas: Recepção, Ala de Procedimentos e Suíte VIP, com dez monstros novos.",
            "Zerou o capítulo 2? CAMPANHA: CAPÍTULO 3 no menu começa direto nele, com almas e melhorias.",
        ]},
        {"title": "PERIGOS DA CLÍNICA", "scene": "clinica", "lines": [
            "Piso molhado faz escorregar, o laser acende ladrilhos rosa e o vapor do spa tapa a sala.",
            "No spa, ATACAR perto dos três registros fecha o vapor.",
            "Espelhos vivos soltam o reflexo de um herói: quebrem antes.",
        ]},
        {"title": "OI SUMIDO", "scene": "oi_sumido", "lines": [
            "A Daiwone aparece em algumas salas digitando. Se a mensagem chegar, o balão tapa a tela.",
            "Bater nela enquanto digita cancela. Com 3 acertos ela vai embora e deixa almas.",
        ]},
        {"title": "LARGAR A ARMA", "scene": "loja", "lines": [
            "Na campanha, segure TROCAR ARMA por meio segundo para largar a arma da mão no chão.",
            "A rara do baú sai da 3ª vaga; a de outro herói volta a ser a arma do seu herói.",
            "Toque rápido continua só trocando de arma.",
        ]},
        {"title": "ALBEGUINIO CORROMPIDO", "scene": "clepalovers", "lines": [
            "O chefe do administrativo: boletos em leque, carimbo gigante e a agenda cheia de argila.",
            "Com metade da vida ele se HARMONIZA: cortem os 3 cabos da máquina para ele voltar a sentir dano.",
            "Zerou o capítulo 3? Ele fica liberado em todos os modos, com Boleto e Carimbo.",
        ]},
    ],
    "1.11.0": [
        {"title": "PASSE TELEGUIADO", "scene": "futebol", "lines": [
            "No futebol, o passe agora é igual ao do basquete: aperte e a bola sai na hora, sem barra de força.",
            "A bola vai teleguiada até o pé do companheiro, mesmo se ele estiver correndo.",
            "Com a bola no pé, um anel mostra quem vai receber.",
        ]},
        {"title": "POR CIMA SOZINHO", "scene": "futebol", "lines": [
            "Companheiro longe ou adversário no meio: o passe vira lançamento sem você segurar nada.",
            "O lançamento cai no pé dele, e o cruzamento na ponta escolhe a altura do mesmo jeito.",
            "Quem entrar na frente do passe ainda corta.",
        ]},
    ],
    "1.10.2": [
        {"title": "VIBRAÇÃO", "scene": "controle", "lines": [
            "Controles de PlayStation pelo Bluetooth agora vibram.",
            "Se o controle não aceitar a vibração de um jeito, o jogo tenta de outro.",
            "Apanhar vibra um pouco mais forte.",
        ]},
        {"title": "TESTE A VIBRAÇÃO", "scene": "controle", "lines": [
            "OPÇÕES > CONTROLES: aperte o gatilho direito (R2/RT) ou VIBRAR FORTE para uma vibração no máximo.",
            "No modo teste (Y), cada botão apertado também dá uma vibrada.",
            "Embaixo aparece VIBRAÇÃO: OK ou se o controle não aceitou.",
        ]},
    ],
    "1.10.1": [
        {"title": "???", "scene": "clepalovers", "lines": [
            "Terminou o capítulo 2? Leia a história do final até a última página.",
            "Alguém guardou um caquinho do fragmento...",
        ]},
        {"title": "ULTRA NA QUADRA", "scene": "ultra", "lines": [
            "A página do ULTRA e dos orbes nas novidades ganhou um herói na quadra, sem textos encavalados.",
        ]},
    ],
    "1.10.0": [
        {"title": "BASQUETE 1 x 1", "scene": "enterrada", "lines": [
            "Modo novo no cartão do Basquete: um contra um com poder demais. Sem o P2, joga contra a CPU.",
            "O SUPER volta 4 s depois que o efeito acaba, e 2 cestas seguidas já pegam fogo.",
            "Um tempo de 3 minutos ou 21 pontos, o que vier primeiro.",
        ]},
        {"title": "ULTRA E ORBES", "scene": "ultra", "lines": [
            "Cada herói tem um ULTRA: a barra enche com cesta, toco e roubo. Barra cheia, aperte SUPER.",
            "ESQUIVA (CORTE) bem na hora anula o ULTRA de ataque; o de defesa também segura.",
            "A cada 12 s aparece um orbe: FOGO, ÍMÃ (o rebote vem para você), TURBO ou ESCUDO (aguenta um roubo).",
        ]},
    ],
    "1.9.0": [
        {"title": "MODOS ORGANIZADOS", "scene": "modos", "lines": [
            "JOGAR agora mostra quatro cartões: Campanha, Duelos, Futebol e Basquete.",
            "Cada um abre os seus modos, com os treinos dentro da modalidade. LB e RB trocam de cartão.",
            "O jogo lembra o último modo jogado, e o Y continua a campanha salva.",
        ]},
        {"title": "TELA DO CONTROLE", "scene": "controle", "lines": [
            "CONTROLES com um controle ligado mostra ele desenhado: Xbox, PlayStation, Nintendo ou Joy-Con.",
            "Troque o que cada botão faz na luta e nos esportes, ou escolha um perfil pronto.",
            "Modo teste mostra o botão apertado e ajusta a zona morta do analógico. O controle vibra (dá para desligar).",
        ]},
        {"title": "P1 MANDA NA PARTIDA", "scene": "coroa", "lines": [
            "O P1 tem a coroa: só ele pausa e navega os menus (no treino ou sozinho, qualquer um pausa).",
            "Na escolha de personagens, START do P1 abre as regras. Na pausa, troque regras com a bola rolando.",
            "START dos outros: pedir pausa ou sair (vira CPU). Um controle novo assume uma CPU no meio do jogo.",
        ]},
        {"title": "REVANCHE E RECORDES", "scene": "novidades", "lines": [
            "O título oferece a REVANCHE da última partida, direto, sem passar pelos menus.",
            "ESTATÍSTICAS: partidas por modalidade, vitórias contra a CPU, heróis mais usados e recordes.",
        ]},
    ],
    "1.8.1": [
        {"title": "PÊNALTIS COM CARA DE FIFA", "scene": "bate", "lines": [
            "A bola ficou bem maior, com gomos que giram no chute.",
            "Quem bate leva a perna para trás e o pé encosta na bola: o jogo congela um instante no contato.",
            "A câmera aproxima do gol enquanto a bola voa.",
        ]},
        {"title": "GOLEIRO SEM CORTES", "scene": "agarra", "lines": [
            "O goleiro quica na ponta dos pés, dá o impulso e se estica no ar.",
            "Na defesa, agarra a bola, cai abraçado com ela e levanta com a bola no alto.",
            "Tomou o gol? Cai na grama e levanta de cabeça baixa.",
        ]},
    ],
    "1.8.0": [
        {"title": "CAPÍTULO 2: LAG LOBBY", "scene": "lag", "lines": [
            "Depois do Templo Gelado, a campanha continua dentro da Lag Lobby, tomada pela Patrulha Cinza.",
            "Três fases novas: Recepção, Data Center e Cobertura, com acampamentos, cofres e lojas da empresa.",
            "Zerou o capítulo 1? CAMPANHA: CAPÍTULO 2 no menu começa direto nele, com almas e melhorias.",
        ]},
        {"title": "INIMIGOS E PERIGOS", "scene": "perigos", "lines": [
            "Drone que mergulha pela linha vermelha, miliciano que recarrega exposto e torreta que mira antes.",
            "O Miliciano Exo investe e fica PRESO na parede: é a hora de bater.",
            "Laser no corredor de servidores (a linha pontilhada avisa) e vento no heliponto: se escondam atrás das paredes.",
        ]},
        {"title": "CHEFÃO: BORBA JR CORROMPIDO", "scene": "chefao_lag", "lines": [
            "Canhão de Pulso com a linha azul de aviso, três socos com onda de choque e o salto do exo.",
            "A blindagem quase não deixa passar dano: esperem ele SUPERAQUECER e ataquem.",
            "Zerou o capítulo 2? O Borba Jr Corrompido fica liberado nos outros modos.",
        ]},
        {"title": "ARMAS DA LAG LOBBY", "scene": "armas_lag", "lines": [
            "Taser de Rede (prende), Rifle de Plasma (carregado atravessa) e Drone de Bolso (atira sozinho).",
            "Teclado Mecânico e Manopla do Exo: o 3º golpe seguido solta teclas ou abre uma onda.",
            "Escudo de Choque: segure para segurar os tiros e solte para o empurrão. Sons e música novos.",
        ]},
    ],
    "1.7.0": [
        {"title": "ANIMAÇÕES NOVAS", "scene": "enterrada", "lines": [
            "Todos os heróis ganharam poses de pulo, arremesso, enterrada, toco, chute, carrinho e comemoração.",
            "Basquete: câmera lenta ao cravar, SWISH, PREGADO NA TABELA e poeira na queda.",
            "Futebol: chute com rastro, carrinho deitado, bola no pé e rede que estufa no gol.",
        ]},
        {"title": "FUTEBOL MAIS JOGADO", "scene": "futebol", "lines": [
            "Chute com curva (analógico de lado ao soltar), domínio orientado e tabela (PASSE de novo).",
            "Goleiro com luvas e área tracejada; a ESQUIVA vira ponte. Anel e alvo na mira do passe.",
            "Replay do gol em câmera lenta, e a CPU abre espaço, faz tabela e vira goleiro.",
        ]},
        {"title": "PÊNALTIS DE FRENTE", "scene": "penalti", "lines": [
            "Novo desempate do futebol (tecla T: 3 MIN + PÊNALTIS), com a câmera atrás de quem bate.",
            "O canto não aparece na TV: é a direção do analógico ao soltar o CHUTE, ou a grade no celular.",
            "Cada herói bate e defende do seu jeito, e toda vantagem tem um preço.",
        ]},
        {"title": "DISPUTA DE PÊNALTIS", "scene": "disputa", "lines": [
            "Modos novos: DISPUTA DE PÊNALTIS, TREINO DE PÊNALTIS e DESAFIO DO GOLEIRO.",
            "Ordem dos batedores, colinha do goleiro, catimba com cartão, pressão na decisiva e narração.",
            "Comemoração e som próprios de cada herói, e estatísticas com recordes salvos.",
        ]},
    ],
    "1.6.0": [
        {"title": "ALMAS DE CADA UM", "scene": "almas", "lines": [
            "Cada jogador tem a sua carteira de almas, ao lado da vida no HUD.",
            "Quem dá o golpe final leva mais; os outros vivos ganham um pouco. No chefão, todos ganham igual.",
            "Na loja dá para DOAR almas para um companheiro.",
        ]},
        {"title": "LOJA NO CELULAR", "scene": "loja", "lines": [
            "O saldo aparece no celular e sobe um +N a cada inimigo.",
            "Perto da banca, ATACAR abre a loja também no celular: toque para marcar, COMPRAR para comprar.",
            "Vale para a loja, o ferreiro e o altar das maldições.",
        ]},
        {"title": "CONFIGURAR HUD", "scene": "hud", "lines": [
            "No celular, o botão HUD deixa arrastar e mudar o tamanho dos botões e do analógico.",
            "Transparência, analógico fixo ou solto, lado de canhoto e vibração.",
            "Fica salvo no celular, separado para duelo, futebol e basquete.",
        ]},
        {"title": "E MAIS", "scene": "novidades", "lines": [
            "Esta tela nova de novidades, com páginas. Em OPÇÕES > NOVIDADES dá para ver de novo.",
            "O celular mostra o resumo das novidades enquanto a tela está aberta.",
            "Sons novos de almas, de compra e da loja.",
        ]},
    ],
    "1.5.2": [
        "Martelo do Trovão Eterno: o arremesso vai mais longe e persegue até 3 inimigos, um depois do outro, antes de voltar.",
    ],
    "1.5.1": [
        "Treino: o arsenal tem todas as armas do jogo para testar, até as roubadas e as 8 forjadas.",
        "Chegue perto do suporte de armas e aperte ATACAR. HABILIDADE devolve as armas do herói.",
        "Arte nova para as 8 forjadas e para várias raras e roubadas.",
        "As armas raras brilham na mão, soltam faíscas e deixam rastro de luz nos tiros e nos golpes.",
        "Raios com galhos e clarão, feixes que brilham, onda solar e dragão de fogo mais bonitos.",
    ],
    "1.5.0": [
        "Duelo: antes de cada round, escolha a arma de tiro e a de perto. Quem perdeu ganha mais uma opção.",
        "Esquiva perfeita: esquive bem na hora do golpe e a esquiva volta na hora, com a habilidade mais carregada.",
        "Futebol e basquete: CPU com dificuldade, tamanho da partida de futebol (tecla T) e reação para quem toma lavada.",
        "Basquete: empurrão no arremesso e ponte aérea sem SUPER para quem corta para a cesta.",
        "Treino novo de futebol e de basquete, com lições passo a passo.",
        "Campanha: inimigos derrubam armas de outros heróis, com cor de raridade.",
        "Almas, mercado com loja e ferreiro, encantos de fogo, gelo e raio.",
        "Ferreiro: funda as três armas numa das 8 armas forjadas, novas e muito fortes.",
        "O Martelo do Trovão Eterno é arremessado no 3º golpe e volta para a mão, soltando raios.",
        "Altar das maldições: aceite um desafio e ganhe uma melhoria a mais.",
        "Em grupo, a câmera afasta mais e a coleira ficou maior e visível.",
    ],
    "1.4.1": [
        "Basquete: o passe agora é teleguiado e vai certinho na mão do companheiro, mesmo no contra-ataque.",
        "Apontou para o lado errado? O passe vai para o companheiro do mesmo jeito.",
        "Quem estiver na frente de quem recebe ainda pode cortar o passe.",
    ],
    "1.4.0": [
        "Basquete: 1 minuto de aquecimento antes da bola ao alto, cada time no seu lado e cada um com a sua bola.",
        "No aquecimento, a cesta não conta: é para treinar a barrinha, a enterrada e a finta.",
        "Aperte SUPER para dizer que está pronto: quando todos estiverem, a partida começa na hora.",
    ],
    "1.3.0": [
        "Basquete: o SUPER agora funciona! Cada personagem tem o seu, e ele volta a cada 8 segundos.",
        "Defesa: Marcação Colada, Toco Voador, Tampa no Aro, Gigante, Congelar, Gancho e Hack.",
        "Ataque: Mão Quente, Enterrada Voadora (da linha de 3), Bola Fantasma, Alley-oop Trovão e mais.",
        "Todo SUPER de ataque tem um contra. Ex.: a enterrada do Exo arranca a Tampa no Aro.",
        "Enterradas novas: Giro 360 e Pendurado no Aro. Pegando fogo ou com SUPER: Moinho e Cambalhota.",
        "Escolha a quadra antes da partida com TAB: Ginásio, Quadra de Rua ou Arena Soul Strike.",
        "Quem pega fogo deixa o aro em chamas. Sons novos de quique, aro, rede, toco e buzina.",
        "No fim, o placar mostra os pontos de cada um, o que mais ele fez (enterradas, tocos ou roubos) e o destaque.",
        "A caixa do SUPER aparece no canto da tela, e a escolha de personagem mostra o poder do basquete.",
    ],
    "1.2.0": [
        "Basquete: segure CHUTAR para pular e solte na faixa verde da barrinha. De 3, a faixa é estreita.",
        "Dentro do garrafão, CHUTAR enterra sozinho, voando até o aro.",
        "Sem a bola, CHUTAR pula para dar toco ou pegar o rebote mais alto.",
        "CORTE com a bola faz a finta; sem a bola, rouba (melhor de lado ou por trás).",
        "MARCAR com a bola protege; sem a bola, cola no adversário.",
        "Três cestas seguidas do mesmo jogador: PEGANDO FOGO, com a faixa verde quase inteira.",
        "Esta tela de novidades aparece sempre que o jogo for atualizado.",
    ],
    "1.1.0": [
        "Novo modo BASQUETE 2 x 2, com três quadras: Ginásio, Quadra de Rua e Arena Soul Strike.",
        "Cesta de 2 e de 3, enterrada no garrafão, posse de 10 segundos e dois tempos de 2 minutos.",
        "No empate, quem fizer a próxima cesta vence.",
    ],
}


def pages_of(version, entry):
    """[(versão, título, cena, frases)]: uma versão só com frases vira uma página sem cena."""
    if all(isinstance(item, str) for item in entry):
        return [(version, f"VERSÃO {version}", None, list(entry))]
    return [(version, page["title"], page.get("scene"), list(page["lines"])) for page in entry]


def summary(entry):
    """Uma frase por página (para o celular): o título, ou as frases de uma versão antiga."""
    if all(isinstance(item, str) for item in entry):
        return list(entry)
    return [page["title"] + ": " + page["lines"][0] for page in entry]


def history():
    """Todas as versões, da mais nova para a mais velha (OPÇÕES > NOVIDADES)."""
    return sorted(NEWS.items(), key=lambda item: parse_version(item[0]), reverse=True)


def pending(seen, current=__version__):
    """Versões com novidade que o jogador ainda não viu, da mais nova para a mais velha.

    Sem registro (jogo instalado antes desta tela existir, ou instalado agora), mostra só a
    da versão atual."""
    now = parse_version(current)
    if not seen:
        return [(current, NEWS[current])] if current in NEWS else []
    last = parse_version(seen)
    found = [(v, lines) for v, lines in NEWS.items() if last < parse_version(v) <= now]
    return sorted(_covered(found), key=lambda item: parse_version(item[0]), reverse=True)


# edições extraordinárias: uma versão que conta sozinha tudo o que mudou desde outra
# (quem atualiza de antes dela vê só a extraordinária; as edições do meio ficam no ARQUIVO)
SPECIAL = {"1.56.0": "1.46.0"}


def special(version):
    return version in SPECIAL


def _covered(found):
    """Tira as versões que uma edição extraordinária da lista já conta."""
    out = []
    for version, entry in found:
        covered = any(parse_version(SPECIAL[v]) < parse_version(version) < parse_version(v)
                      for v, _ in found if v in SPECIAL)
        if not covered:
            out.append((version, entry))
    return out


def to_show():
    return pending(settings.get("versao_vista"))


def mark_seen(current=__version__):
    settings.change("versao_vista", current)
