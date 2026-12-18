"""Servidor SMTP mínimo, local, que guarda as mensagens em memória.

Só para a demo e os testes: aceita EHLO/HELO, AUTH (qualquer credencial,
registrando que houve login), MAIL, RCPT, DATA, RSET, NOOP e QUIT. Sem TLS.
"""
from __future__ import annotations

import email
import email.policy
import socketserver
import threading
from dataclasses import dataclass, field


@dataclass
class Recebida:
    remetente: str
    destinatarios: list[str]
    mensagem: email.message.EmailMessage
    autenticado: bool


class _Handler(socketserver.StreamRequestHandler):
    server: "SmtpFicticio"

    def _env(self, linha: str) -> None:
        self.wfile.write((linha + "\r\n").encode())

    def handle(self):
        self._env("220 smtp-ficticio pronto")
        remetente, destinatarios, autenticado = "", [], False
        while True:
            bruto = self.rfile.readline()
            if not bruto:
                return
            comando = bruto.decode("utf-8", "replace").rstrip("\r\n")
            verbo = comando.split(" ", 1)[0].upper()
            if verbo in ("EHLO", "HELO"):
                self._env("250-smtp-ficticio")
                self._env("250 AUTH PLAIN LOGIN")
            elif verbo == "AUTH":
                autenticado = True
                self._env("235 autenticado")
            elif verbo == "MAIL":
                remetente, destinatarios = comando.split(":", 1)[1].strip().strip("<>"), []
                self._env("250 ok")
            elif verbo == "RCPT":
                destinatarios.append(comando.split(":", 1)[1].strip().strip("<>"))
                self._env("250 ok")
            elif verbo == "DATA":
                self._env("354 envie; termine com <CRLF>.<CRLF>")
                linhas = []
                while (l := self.rfile.readline()) not in (b".\r\n", b".\n", b""):
                    linhas.append(l[1:] if l.startswith(b"..") else l)
                msg = email.message_from_bytes(b"".join(linhas), policy=email.policy.default)
                with self.server.trava:
                    self.server.recebidas.append(Recebida(remetente, list(destinatarios), msg, autenticado))
                self._env("250 mensagem aceita")
            elif verbo in ("RSET", "NOOP"):
                self._env("250 ok")
            elif verbo == "QUIT":
                self._env("221 tchau")
                return
            else:
                self._env("502 comando não suportado")


class SmtpFicticio(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.recebidas: list[Recebida] = []
        self.trava = threading.Lock()

    @property
    def porta(self) -> int:
        return self.server_address[1]


def iniciar() -> SmtpFicticio:
    s = SmtpFicticio()
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s
