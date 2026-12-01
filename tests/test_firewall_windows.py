"""Celular no Windows: o firewall barra o controle quando o aviso de rede foi cancelado
(fica escondido atrás do jogo em tela cheia) ou quando a Wi-Fi é "rede pública".

O F8 no menu (e o INSTALAR.bat) pede o aviso de administrador e libera a porta 5000.
"""
import base64
import unittest
from unittest import mock

from soulstrike import config
from soulstrike.net import firewall_win, server


class ScriptTest(unittest.TestCase):
    def test_script_apaga_bloqueios_e_libera_tcp_udp_e_programas(self):
        s = firewall_win.script(5000, [r"C:\Users\Cauã\Python311\pythonw.exe", r"C:\Jogo d'ele\SoulStrike.exe"])
        self.assertIn("Action -eq 'Block'", s)
        self.assertIn("Remove-NetFirewallRule", s)
        self.assertIn("-Protocol TCP -LocalPort 5000 -Profile Any", s)
        self.assertIn("-Protocol UDP -LocalPort 5000 -Profile Any", s)
        self.assertIn("-Program $p", s)
        self.assertIn(r"'C:\Users\Cauã\Python311\pythonw.exe'", s)
        self.assertIn(r"'C:\Jogo d''ele\SoulStrike.exe'", s)        # aspas escapadas no PowerShell

    def test_comando_pede_administrador_com_o_script_codificado(self):
        cmd = firewall_win.command(5000, [r"C:\x\python.exe"])
        self.assertEqual(cmd[0], "powershell")
        outer = cmd[-1]
        self.assertIn("-Verb RunAs", outer)
        encoded = outer.split("'-EncodedCommand','")[1].split("'")[0]
        self.assertEqual(base64.b64decode(encoded).decode("utf-16-le"), firewall_win.script(5000, [r"C:\x\python.exe"]))

    def test_programas_do_venv_incluem_o_python_de_verdade(self):
        with mock.patch.object(firewall_win.sys, "executable", "/v/Scripts/pythonw.exe"), \
                mock.patch.object(firewall_win.sys, "_base_executable", "/py/pythonw.exe", create=True), \
                mock.patch.object(firewall_win.os.path, "exists", return_value=True):
            progs = [p.replace("\\", "/") for p in firewall_win.programs()]
        for p in ("/v/Scripts/python.exe", "/v/Scripts/pythonw.exe", "/py/python.exe", "/py/pythonw.exe"):
            self.assertIn(p, progs)
        self.assertEqual(len(progs), 4)


class DicaTest(unittest.TestCase):
    def _line(self, plataforma, estado=None, visto=False):
        with mock.patch.object(server.sys, "platform", plataforma), \
                mock.patch.object(firewall_win.sys, "platform", plataforma), \
                mock.patch.object(server, "_ufw_cache", False), \
                mock.patch.object(server, "remote_seen", visto), \
                mock.patch.object(firewall_win, "state", estado):
            return server.firewall_line()

    def test_windows_sem_celular_mostra_o_f8(self):
        self.assertIn("F8", self._line("win32"))
        self.assertIsNone(self._line("win32", visto=True))
        self.assertIsNone(self._line("linux"))

    def test_estados_da_liberacao(self):
        self.assertIn("ACEITE", self._line("win32", "pedindo"))
        self.assertIn("LIBERADO", self._line("win32", "ok"))
        self.assertIsNone(self._line("win32", "ok", visto=True))
        self.assertIn("SIM", self._line("win32", "recusado"))

    def test_linux_continua_com_o_comando_do_ufw(self):
        with mock.patch.object(server.sys, "platform", "linux"), \
                mock.patch.object(server, "_ufw_cache", True), \
                mock.patch.object(server, "remote_seen", False):
            self.assertIn(f"sudo ufw allow {config.WEB_PORT}", server.firewall_line())

    def test_f8_fora_do_windows_nao_faz_nada(self):
        with mock.patch.object(firewall_win.sys, "platform", "linux"):
            self.assertFalse(firewall_win.unlock())
            self.assertEqual(firewall_win.unlock_now(), 0)


if __name__ == "__main__":
    unittest.main()
