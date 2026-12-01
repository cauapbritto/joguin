"""Firewall do Windows: o motivo mais comum de o celular não abrir o controle.

Na primeira vez que o jogo abre a porta, o Windows pergunta se libera o acesso à rede. Com o
jogo em tela cheia o aviso fica escondido atrás dele; se alguém fecha ou cancela, o Windows
grava uma regra de BLOQUEIO para o Python (ou o SoulStrike.exe). E se a Wi-Fi está marcada como
"rede pública", o "permitir" do aviso vale só para redes privadas. Nos dois casos o jogo funciona
no próprio PC (localhost), mas o celular fica carregando até dar erro.

Aqui o jogo pede uma vez a permissão de administrador (o aviso azul do Windows) e:
  - apaga as regras de bloqueio de entrada dos programas do jogo (bloqueio vale mais que liberação);
  - libera a porta 5000 em TCP (site) e UDP (app Android) em qualquer tipo de rede;
  - libera os programas do jogo, para o Windows não perguntar de novo.
"""
import base64
import os
import subprocess
import sys
import threading

from .. import config

GROUP = "Soul Strike"

state = None          # None, "pedindo", "ok", "recusado" ou "erro"
_lock = threading.Lock()


def is_windows():
    return sys.platform == "win32"


def programs():
    """Executáveis que podem estar escutando a porta (o .exe do jogo ou o Python, com e sem janela).

    No ambiente virtual (.venv) o pythonw.exe só repassa para o Python instalado, que é quem
    abre a porta de verdade: os dois entram.
    """
    found = []
    for exe in (sys.executable, getattr(sys, "_base_executable", None)):
        if not exe:
            continue
        folder = os.path.dirname(os.path.abspath(exe))
        names = [os.path.basename(exe)]
        if names[0].lower() in ("python.exe", "pythonw.exe"):
            names = ["python.exe", "pythonw.exe"]
        for name in names:
            path = os.path.join(folder, name)
            if path.lower() not in (p.lower() for p in found) and (os.path.exists(path) or path == exe):
                found.append(path)
    return found


def _ps_quote(text):
    return "'" + str(text).replace("'", "''") + "'"


def script(port=config.WEB_PORT, progs=None):
    """Comandos do PowerShell (rodam como administrador) que liberam o celular."""
    progs = programs() if progs is None else progs
    lista = ",".join(_ps_quote(p) for p in progs) or "''"
    group = _ps_quote(GROUP)
    return "\n".join([
        "$ErrorActionPreference = 'Stop'",
        f"$progs = @({lista})",
        # bloqueios gravados pelo aviso do Windows (cancelado ou fechado): bloqueio vence liberação
        "Get-NetFirewallApplicationFilter | Where-Object { $_.Program -and "
        "($progs -contains [Environment]::ExpandEnvironmentVariables($_.Program)) } | "
        "Get-NetFirewallRule | Where-Object { $_.Direction -eq 'Inbound' -and $_.Action -eq 'Block' } | "
        "Remove-NetFirewallRule -ErrorAction SilentlyContinue",      # regra da empresa (GPO) não sai: segue
        f"Get-NetFirewallRule -Group {group} -ErrorAction SilentlyContinue | Remove-NetFirewallRule",
        f"New-NetFirewallRule -DisplayName 'Soul Strike (celular) TCP {port}' -Group {group} "
        f"-Direction Inbound -Action Allow -Protocol TCP -LocalPort {port} -Profile Any | Out-Null",
        f"New-NetFirewallRule -DisplayName 'Soul Strike (app Android) UDP {port}' -Group {group} "
        f"-Direction Inbound -Action Allow -Protocol UDP -LocalPort {port} -Profile Any | Out-Null",
        "foreach ($p in $progs) { if ($p) { "
        f"New-NetFirewallRule -DisplayName ('Soul Strike (celular) ' + [IO.Path]::GetFileName($p)) -Group {group} "
        "-Direction Inbound -Action Allow -Program $p -Profile Any | Out-Null } }",
        "exit 0",
    ])


def command(port=config.WEB_PORT, progs=None):
    """Linha de comando que abre o aviso de administrador, espera e devolve o código de saída."""
    encoded = base64.b64encode(script(port, progs).encode("utf-16-le")).decode("ascii")
    outer = ("try { $p = Start-Process powershell -Verb RunAs -Wait -PassThru -WindowStyle Hidden "
             "-ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-EncodedCommand','" + encoded + "'; "
             "exit $p.ExitCode } catch { exit 1223 }")      # 1223: a pessoa disse NÃO no aviso
    return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", outer]


def unlock_now():
    """Libera o firewall e espera (usado pelo instalador). Devolve 0 quando deu certo."""
    if not is_windows():
        return 0
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        return subprocess.run(command(), creationflags=flags, timeout=300).returncode
    except (OSError, subprocess.SubprocessError):
        return 1


def unlock():
    """F8 no jogo: pede a liberação numa thread (o jogo continua rodando enquanto o aviso aparece)."""
    global state
    if not is_windows():
        return False
    with _lock:
        if state == "pedindo":
            return False
        state = "pedindo"

    def run():
        global state
        code = unlock_now()
        state = "ok" if code == 0 else ("recusado" if code == 1223 else "erro")

    threading.Thread(target=run, name="firewall-windows", daemon=True).start()
    return True


def hint(remote_seen):
    """Frase do menu sobre o firewall do Windows (ou None quando não precisa)."""
    if not is_windows():
        return None
    if state == "pedindo":
        return "ACEITE O AVISO DO WINDOWS PARA LIBERAR O CELULAR"
    if state == "ok":
        return None if remote_seen else "FIREWALL LIBERADO: ABRA O ENDEREÇO DE NOVO NO CELULAR"
    if remote_seen:
        return None
    if state == "recusado":
        return "SEM PERMISSÃO DO WINDOWS. CELULAR NÃO CONECTA? APERTE F8 E CLIQUE EM SIM"
    if state == "erro":
        return "NÃO DEU PARA LIBERAR O FIREWALL. TENTE F8 DE NOVO OU RODE O INSTALAR.BAT"
    return "CELULAR NÃO CONECTA? APERTE F8 PARA LIBERAR NO FIREWALL DO WINDOWS"
