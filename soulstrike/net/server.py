"""Servidor do controle pelo celular. Roda numa thread separada do jogo.

As páginas e arquivos saem do Flask. Os dois pedidos que o celular faz o tempo todo
(/api/input, várias vezes por segundo, e /api/status) são atendidos direto por um servidor
HTTP enxuto, sem passar pelo Flask: gastam bem menos processador, que o jogo divide com ele.
"""
import io
import json
import logging
import os
import socket
import socketserver
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote_to_bytes

from flask import Flask, Response, abort, jsonify, render_template, request, send_from_directory

from .. import config
from ..data import CHARACTERS, roster_for_web
from ..basket_powers import BASKET_POWERS
from ..soccer_powers import SOCCER_POWERS
from ..tenis_super import of as tennis_super
from .remote import CALLS, REACTIONS, hub

app = Flask(
    __name__,
    template_folder=str(config.WEB_DIR / "templates"),
    static_folder=str(config.WEB_DIR / "static"),
)
logging.getLogger("werkzeug").setLevel(logging.WARNING)

_previews = {}   # índice do personagem → PNG (gerado pelo jogo ao carregar)


def set_previews(previews):
    _previews.clear()
    _previews.update(previews)


def _slot_arg(source):
    try:
        return int(source.get("slot", 0))
    except (TypeError, ValueError):
        return 0


def _static_version():
    """Muda quando os arquivos do controle mudam: o celular não usa uma versão velha do cache."""
    try:
        folder = config.WEB_DIR / "static"
        return str(int(max(p.stat().st_mtime for p in folder.iterdir())))
    except (OSError, ValueError):
        return "1"


@app.route("/")
def index():
    return render_template("controller.html", v=_static_version())


@app.route("/font.ttf")
def font():
    return send_from_directory(config.FONT_PATH.parent, config.FONT_PATH.name, max_age=86400)


@app.route("/arma/<name>")
def weapon_icon(name):
    """Imagem de uma arma (assets/weapons) para a loja e o ferreiro do celular."""
    if not name.endswith(".png") or "/" in name or "\\" in name:
        abort(404)
    return send_from_directory(config.ASSETS_DIR / "weapons", name, max_age=86400)


@app.route("/skin/<name>")
def skin_picture(name):
    """Retrato de uma skin da loja de CACOS (assets/characters/skins/<skin>_retrato.png)."""
    if not name.endswith(".png") or "/" in name or "\\" in name or ".." in name:
        abort(404)
    return send_from_directory(config.CHAR_DIR / "skins", name[:-4] + "_retrato.png", max_age=86400)


@app.route("/pet/<name>")
def pet_picture(name):
    """Figura de um pet da loja de CACOS (assets/pecas/mascote_<pet>_sentado.png)."""
    if not name.endswith(".png") or "/" in name or "\\" in name or ".." in name:
        abort(404)
    return send_from_directory(config.ROOT / "assets" / "pecas", "mascote_" + name[:-4] + "_sentado.png",
                               max_age=86400)


@app.route("/npc/<name>")
def npc_picture(name):
    """Quem atende na banca (assets/pecas/npc_<nome>_parado<0|1>.png), parado e mexendo, para o celular."""
    from ..pecas import NPCS
    base, _, frame = name.removesuffix(".png").rpartition("_")
    if not name.endswith(".png") or base not in set(NPCS.values()) or frame not in ("0", "1"):
        abort(404)
    return send_from_directory(config.ROOT / "assets" / "pecas", f"npc_{base}_parado{frame}.png", max_age=86400)


@app.route("/sprite/<int:index>.png")
def sprite(index):
    data = _previews.get(index)
    if data is None:
        abort(404)
    return Response(data, mimetype="image/png", headers={"Cache-Control": "max-age=3600"})


def handle_input(data):
    """Aplica o estado completo do controle. Devolve o código HTTP (204, 400 ou 403)."""
    if not isinstance(data, dict):
        data = {}
    slot = _slot_arg(data)
    if not hub.touch(slot, data.get("token")):
        return 403
    try:
        seq = int(data.get("seq", 0))
        held = [str(a) for a in data.get("held", [])][:32]
        counts = {str(a): int(n) for a, n in dict(data.get("counts", {})).items()}
        x = float(data.get("x", 0))
        y = float(data.get("y", 0))
    except (TypeError, ValueError):
        return 400
    hub.apply_input(slot, str(data.get("sid", "")) or None, seq, held, counts, x, y)
    return 204


def handle_shop(data):
    """Pedido da loja do celular: {slot, token, item, buy}. Devolve o código HTTP."""
    if not isinstance(data, dict):
        data = {}
    slot = _slot_arg(data)
    if not hub.touch(slot, data.get("token")):
        return 403
    item = data.get("item")
    if not isinstance(item, str) or not item:
        return 400
    return 204 if hub.order(slot, item, bool(data.get("buy"))) else 409


def handle_news(data):
    """Botão do celular na tela de novidades: {slot, token, go}. Devolve o código HTTP."""
    if not isinstance(data, dict):
        data = {}
    slot = _slot_arg(data)
    if not hub.touch(slot, data.get("token")):
        return 403
    return 204 if hub.news_tap(slot, data.get("go")) else 409


def status_payload(slot, token):
    hub.touch(slot, token)
    return hub.status(slot, token)


@app.post("/api/input")
def input_state():
    """Estado completo do controle (o celular manda a cada mudança e de tempos em tempos)."""
    return "", handle_input(request.get_json(silent=True) or {})


@app.post("/api/shop")
def shop():
    """Loja no celular: marcar ou comprar um item da banca aberta."""
    return "", handle_shop(request.get_json(silent=True) or {})


@app.post("/api/news")
def news():
    """Tela de novidades: o celular volta, avança ou pula as notícias."""
    return "", handle_news(request.get_json(silent=True) or {})


# Rotas antigas (páginas abertas antes da atualização ainda funcionam)
@app.post("/press/<key>")
def press(key):
    hub.press(key)
    return "", 204


@app.post("/axis/<int:slot>")
def axis(slot):
    try:
        x = float(request.args.get("x", 0))
        y = float(request.args.get("y", 0))
    except ValueError:
        return "", 400
    hub.set_axis(slot, x, y)
    return "", 204


@app.post("/release/<key>")
def release(key):
    hub.release(key)
    return "", 204


@app.post("/release_all")
def release_all():
    slot = _slot_arg(request.args)
    if slot:
        hub.release_slot(slot)
    return "", 204


@app.get("/api/roster")
def roster():
    from ..weapon_art import icon_file
    data = roster_for_web()
    for entry, stats in zip(data, CHARACTERS):
        for w in entry.get("weapons", []):        # desenho da arma no botão ARMA da seleção
            w["icon"] = icon_file(w.get("name", ""))
        power = SOCCER_POWERS[stats.key]
        entry["soccer_power"] = power.name
        entry["soccer_desc"] = power.description
        basket = BASKET_POWERS[stats.key]        # no basquete cada um tem outro SUPER
        entry["basket_power"] = basket.name
        entry["basket_desc"] = basket.description
        entry["basket_passive"] = basket.passive
        tennis = tennis_super(stats.key)         # e no tênis, mais um (tenis_super)
        entry["tennis_power"] = tennis.name
        entry["tennis_desc"] = tennis.desc
        entry["tennis_counter"] = tennis.counter
        if stats.soccer_only:                    # craque do futebol: passiva além do SUPER
            entry["soccer_passive"] = stats.ability_name
            entry["soccer_passive_desc"] = stats.ability_desc
    return jsonify(data)


@app.post("/api/join")
def join():
    data = request.get_json(silent=True) or {}
    slot = _slot_arg(data)
    if hub.join(slot, data.get("token")):
        return jsonify({"ok": True, "slot": slot})
    return jsonify({"ok": False}), 409


@app.post("/api/leave")
def leave():
    data = request.get_json(silent=True) or {}
    hub.leave(_slot_arg(data), data.get("token"))
    return "", 204


@app.get("/api/tela.png")
def computer_screen():
    """A tela do computador da Casa que este celular abriu (o celular mostra e toca nela)."""
    data = hub.screen(_slot_arg(request.args), request.args.get("token"))
    if data is None:
        abort(404)
    return Response(data, mimetype="image/png", headers={"Cache-Control": "no-store"})


@app.post("/api/nick")
def nick():
    """Apelido do jogador mandado pelo app: a TV mostra no lugar de P1 (vazio volta ao P1)."""
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        data = {}
    ok = hub.set_nick(_slot_arg(data), data.get("token"), data.get("nick"))
    return ("", 204) if ok else ("", 403)


@app.post("/api/reacao")
def reaction():
    """Reação rápida do app (GG, KKKK, VEM!, palmas): um balão em cima do boneco na TV, com som."""
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        data = {}
    kind = data.get("kind")
    if isinstance(kind, str) and kind in REACTIONS:
        kind = REACTIONS.index(kind)
    ok = hub.react(_slot_arg(data), data.get("token"), kind)
    if ok is None:
        return "", 429                  # cedo demais (ou reação que não existe): o app só avisa
    return ("", 204) if ok else ("", 403)


@app.post("/api/equipe")
def team_call():
    """Frase do botão EQUIPE do app (PASSA!, AJUDA!...): os colegas de time vibram e leem no celular."""
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        data = {}
    kind = data.get("kind")
    if isinstance(kind, str) and kind in CALLS:
        kind = CALLS.index(kind)
    ok = hub.team_call(_slot_arg(data), data.get("token"), kind)
    if ok is None:
        return "", 429                  # cedo demais, sem equipe agora ou frase que não existe
    return ("", 204) if ok else ("", 403)


@app.get("/api/mapa")
def phone_map():
    """O mapa da fase (ou da Casa) com onde cada um está, para o MAPA do app."""
    slot = _slot_arg(request.args)
    token = request.args.get("token")
    if not hub.owns(slot, token):
        abort(403)
    return jsonify({"map": hub.map_for(slot, token)})


@app.get("/api/caderno")
def notebook():
    """O CADERNO DE SEGREDOS (os achados com nome, os que faltam com a dica), para o app."""
    if not hub.owns(_slot_arg(request.args), request.args.get("token")):
        abort(403)
    from .. import segredos
    found, total = segredos.count()
    pages = [{"place": place, "items": [{"found": ok, "text": text} for ok, text in rows]}
             for place, rows in segredos.notebook().items()]
    return jsonify({"found": found, "total": total, "pages": pages})


@app.get("/api/app")
def app_info():
    """O app Android pergunta antes de conectar: é um Soul Strike? que versão? tem canal rápido (UDP)?"""
    from .. import __version__
    from . import rapido
    return jsonify({"jogo": "soulstrike", "versao": __version__, "protocolo": rapido.PROTOCOL,
                    "udp": rapido.running(), "porta": config.WEB_PORT, "nome": rapido.pc_name()})


@app.get("/api/status")
def status():
    return jsonify(status_payload(_slot_arg(request.args), request.args.get("token")))


def local_ip():
    """IP do computador na rede local (o celular acessa o jogo por ele).

    "Conectar" um socket UDP não manda nada: só pergunta ao sistema por qual endereço sairia.
    Sem internet (roteador sem rede, celular como ponto de acesso) a rota para 8.8.8.8 pode não
    existir, então tenta também um endereço da rede local e, por último, os IPs do próprio nome.
    """
    for probe in ("8.8.8.8", "192.168.0.1", "10.0.0.1"):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect((probe, 80))
            ip = sock.getsockname()[0]
            if not ip.startswith("127.") and ip != "0.0.0.0":
                return ip
        except OSError:
            pass
        finally:
            sock.close()
    try:
        names = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        names = []
    return next((ip for ip in names if not ip.startswith("127.")), "127.0.0.1")


def controller_url(slot):
    return f"http://{local_ip()}:{config.WEB_PORT}/?player={slot}"


class _Handler(BaseHTTPRequestHandler):
    """HTTP/1.1 com conexão mantida (o celular reaproveita a mesma conexão)."""

    protocol_version = "HTTP/1.1"
    server_version = "SoulStrike"
    sys_version = ""
    timeout = 30                      # conexão parada há tanto tempo é fechada (libera a thread)

    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        global remote_seen
        if not str(self.client_address[0]).startswith(("127.", "::1", "::ffff:127.")):
            remote_seen = True        # algum aparelho da rede chegou ao jogo: a rede está liberada

    def _read_body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        return self.rfile.read(min(n, 1 << 20)) if n > 0 else b""

    def _reply(self, code, body=b"", ctype=None):
        self.send_response(code)
        if ctype:
            self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_POST(self):
        if self.path.split("?", 1)[0] == "/api/input":
            try:
                data = json.loads(self._read_body() or b"{}")
            except ValueError:
                data = {}
            self._reply(handle_input(data))
            return
        self._flask()

    def do_GET(self):
        path, _, query = self.path.partition("?")
        if path == "/api/status":
            q = parse_qs(query)
            try:
                slot = int(q.get("slot", ["0"])[0])
            except ValueError:
                slot = 0
            payload = status_payload(slot, q.get("token", [None])[0])
            self._reply(200, json.dumps(payload, separators=(",", ":")).encode(), "application/json")
            return
        self._flask()

    def do_HEAD(self):
        self._flask()

    def _flask(self):
        """Todo o resto (página, scripts, fonte, sprites, elenco, entrar e sair) vai para o Flask."""
        path, _, query = self.path.partition("?")
        body = self._read_body()
        env = {
            "REQUEST_METHOD": self.command,
            "SCRIPT_NAME": "",
            "PATH_INFO": unquote_to_bytes(path).decode("latin-1"),
            "QUERY_STRING": query,
            "SERVER_NAME": self.server.server_name,
            "SERVER_PORT": str(self.server.server_port),
            "SERVER_PROTOCOL": self.request_version,
            "REMOTE_ADDR": self.client_address[0],
            "CONTENT_TYPE": self.headers.get("Content-Type", ""),
            "CONTENT_LENGTH": str(len(body)),
            "wsgi.version": (1, 0),
            "wsgi.url_scheme": "http",
            "wsgi.input": io.BytesIO(body),
            "wsgi.errors": sys.stderr,
            "wsgi.multithread": True,
            "wsgi.multiprocess": False,
            "wsgi.run_once": False,
        }
        for key, value in self.headers.items():
            name = "HTTP_" + key.upper().replace("-", "_")
            if name not in ("HTTP_CONTENT_TYPE", "HTTP_CONTENT_LENGTH"):
                env[name] = f"{env[name]},{value}" if name in env else value
        answer = []

        def start_response(status, headers, exc_info=None):
            answer[:] = [status, headers]
            return chunks.append

        chunks = []
        result = app(env, start_response)
        try:
            for chunk in result:
                chunks.append(chunk)
        finally:
            if hasattr(result, "close"):
                result.close()
        status, headers = answer
        code, _, reason = status.partition(" ")
        self.send_response(int(code), reason)
        for key, value in headers:
            if key.lower() not in ("content-length", "connection", "transfer-encoding"):
                self.send_header(key, value)
        data = b"".join(chunks)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if data and self.command != "HEAD":
            self.wfile.write(data)


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    # No Windows, "reusar o endereço" deixa dois jogos abertos escutarem a mesma porta e os
    # celulares caírem no errado. Lá a porta fica exclusiva: o segundo jogo avisa que está ocupada.
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        # sem o socket.getfqdn() do HTTPServer, que pode demorar segundos em algumas redes
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def make_server(host="0.0.0.0", port=config.WEB_PORT):
    return _Server((host, port), _Handler)


start_error = None     # motivo de o controle pelo celular não ter iniciado (aparece no menu)
remote_seen = False    # já chegou algum pedido de outro aparelho (celular) desde que o jogo abriu

UFW_CONF = "/etc/ufw/ufw.conf"
_ufw_cache = None


def ufw_enabled(path=None):
    """O firewall do Linux Mint/Ubuntu (ufw) está ligado?

    Ligado, ele descarta em silêncio as conexões de fora: o celular fica carregando e não abre.
    O ufw.conf pode ser lido sem senha (o "ufw status" precisaria de sudo).
    """
    try:
        with open(path or UFW_CONF, encoding="utf-8", errors="replace") as f:
            for line in f:
                key, _, value = line.strip().partition("=")
                if key.strip() == "ENABLED":
                    return value.strip().strip("'\"").lower() == "yes"
    except OSError:
        pass
    return False


def firewall_hint():
    """Dica para o menu quando o celular provavelmente está barrado pelo firewall (ou None)."""
    global _ufw_cache
    if remote_seen or not sys.platform.startswith("linux"):
        return None
    if _ufw_cache is None:
        _ufw_cache = ufw_enabled()
    # sem /tcp: libera também o UDP do canal rápido do app Android
    return f"sudo ufw allow {config.WEB_PORT}" if _ufw_cache else None


def firewall_line():
    """Frase do menu quando o celular provavelmente está barrado pelo firewall (ou None).

    Linux com o ufw ligado: o comando para o terminal. Windows: o F8, que libera de uma vez.
    """
    cmd = firewall_hint()
    if cmd:
        return "CELULAR NÃO CONECTA? FIREWALL LIGADO, NO TERMINAL: " + cmd
    from . import firewall_win
    return firewall_win.hint(remote_seen)


def start_in_background():
    def run():
        global start_error
        try:
            srv = make_server()
        except OSError as exc:   # porta ocupada: o jogo segue sem controle remoto
            start_error = f"PORTA {config.WEB_PORT} JÁ ESTÁ EM USO"
            print(f"[controle remoto] servidor não iniciou: {exc}")
            return
        from . import rapido
        rapido.start()                    # canal rápido do app Android (UDP na mesma porta)
        srv.serve_forever(poll_interval=0.5)

    thread = threading.Thread(target=run, name="controle-remoto", daemon=True)
    thread.start()
    print(f"[controle remoto] abra no celular: {controller_url(1)} (troque o número do jogador)")
    return thread
