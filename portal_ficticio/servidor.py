"""Portal de relatórios fictício para a demo e os testes de integração.

Imita o que importa de um portal real de painéis: login com sessão, abas,
calendário que mostra dias do mês vizinho na mesma grade, filtro de seleção
múltipla com "selecionar todos", botões que disparam download de CSV/PDF e
falhas programáveis (HTTP 500) para exercitar as retentativas.

Todos os dados são gerados na hora e são obviamente fictícios.
"""
from __future__ import annotations

import csv
import io
import json
import random
import secrets
import threading
from datetime import date, datetime, timedelta
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PASTA = Path(__file__).parent

SITES = ["SITE 01", "SITE 02", "SITE 03", "SITE 04", "NAO INFORMADO"]
GRUPOS_REVERSAO = [f"FILA_REVERSAO_{i:02d}" for i in range(1, 9)]
GRUPOS_NIVEL1 = [f"FILA_N1_{i:02d}" for i in range(1, 11)]
EQUIPES = [f"Equipe {i:02d}" for i in range(1, 7)]


def _pdf_minimo(titulo: str) -> bytes:
    """PDF de uma página, válido, gerado sem biblioteca."""
    texto = titulo.encode("latin-1", "replace")
    conteudo = b"BT /F1 18 Tf 72 720 Td (" + texto + b") Tj ET"
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(conteudo)).encode() + b" >>\nstream\n" + conteudo + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    saida = bytearray(b"%PDF-1.4\n")
    posicoes = []
    for i, obj in enumerate(objetos, 1):
        posicoes.append(len(saida))
        saida += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(saida)
    saida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    for p in posicoes:
        saida += f"{p:010d} 00000 n \n".encode()
    saida += f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(saida)


def _csv(cabecalho: list[str], linhas: list[list], encoding: str = "utf-8") -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(cabecalho)
    w.writerows(linhas)
    return buf.getvalue().encode(encoding)


def _dias(inicio: date, fim: date) -> list[date]:
    return [inicio + timedelta(days=i) for i in range((fim - inicio).days + 1)]


def gerar_relatorio(nome: str, p: dict[str, str]) -> tuple[bytes, str]:
    """Devolve (conteúdo, extensão). Levanta ValueError em parâmetro inválido."""
    rnd = random.Random(f"{nome}|{sorted(p.items())}")
    if nome == "absenteismo":
        return _pdf_minimo("Relatorio ficticio de absenteismo"), "pdf"
    if nome == "semanal":
        date.fromisoformat(p["data"])  # valida o parâmetro; a semente já varia com a data
        linhas = [[e, 40 + i * 5, 40 + i * 5 - rnd.randint(0, 6)] for i, e in enumerate(EQUIPES)]
        return _csv(["equipe", "headcount_previsto", "headcount_real"], linhas), "csv"

    inicio, fim = date.fromisoformat(p["inicio"]), date.fromisoformat(p["fim"])
    if fim < inicio:
        raise ValueError("fim antes do início")
    linhas = []
    seq = 0
    for d in _dias(inicio, fim):
        for _ in range(rnd.randint(3, 6)):
            seq += 1
            protocolo = f"PROTOCOLO {seq:06d}"
            if nome == "atendimento":
                linhas.append([protocolo, d.isoformat(), rnd.choice(["Voz", "Chat", "E-mail"]),
                               rnd.choice(SITES), rnd.choice(["Aberto", "Encerrado"])])
            elif nome == "reversao":
                sites, grupos = p["sites"].split("|"), p["grupos"].split("|")
                linhas.append([protocolo, d.isoformat(), rnd.choice(sites), rnd.choice(grupos),
                               rnd.choice(["Revertido", "Não revertido"])])
            elif nome == "nivel1":
                grupos = p["grupos"].split("|")
                linhas.append([protocolo, d.isoformat(), rnd.choice(grupos), rnd.randint(2, 45)])
            else:
                raise ValueError(f"relatório desconhecido: {nome}")
    if nome == "atendimento":
        return _csv(["protocolo", "data_abertura", "canal", "site", "status"], linhas), "csv"
    if nome == "reversao":
        # este relatório sai em cp1252, como muitos portais legados
        return _csv(["protocolo", "data", "site", "grupo", "resultado"], linhas, "cp1252"), "csv"
    return _csv(["protocolo", "data", "grupo", "tempo_tratativa_min"], linhas), "csv"


class Portal(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, usuario: str, senha: str, hoje: date | None = None):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.usuario, self.senha = usuario, senha
        self.hoje = hoje or date.today()
        self.sessoes: set[str] = set()
        self.requisicoes: list[tuple[str, dict]] = []
        self.falhas: dict[str, int] = {}   # relatório -> quantas próximas exportações devolvem 500
        self.trava = threading.Lock()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}"


class _Handler(BaseHTTPRequestHandler):
    server: Portal

    def log_message(self, *args):  # silencioso
        pass

    def handle(self):
        try:
            super().handle()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass  # navegador fechou a conexão (comum no Windows ao encerrar o Chrome)

    def _logado(self) -> bool:
        c = SimpleCookie(self.headers.get("Cookie", ""))
        return "sessao" in c and c["sessao"].value in self.server.sessoes

    def _responder(self, codigo: int, corpo: bytes, tipo: str = "text/html; charset=utf-8", extra=None):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)

    def _redirecionar(self, destino: str, extra=None):
        self._responder(303, b"", extra={"Location": destino, **(extra or {})})

    def do_GET(self):
        url = urlparse(self.path)
        params = {k: v[0] for k, v in parse_qs(url.query).items()}
        # registra antes de responder: o teste pode olhar logo após o download terminar
        with self.server.trava:
            self.server.requisicoes.append((url.path, params))
        if url.path == "/login":
            return self._responder(200, (PASTA / "login.html").read_bytes())
        if not self._logado():
            return self._redirecionar("/login")
        if url.path in ("/", "/painel"):
            html = (PASTA / "painel.html").read_text(encoding="utf-8")
            dados = json.dumps({"hoje": self.server.hoje.isoformat(), "sites": SITES,
                                "gruposReversao": GRUPOS_REVERSAO, "gruposNivel1": GRUPOS_NIVEL1})
            return self._responder(200, html.replace("/*DADOS*/null", dados).encode("utf-8"))
        if url.path.startswith("/exportar/"):
            nome = url.path.rsplit("/", 1)[1]
            with self.server.trava:
                if self.server.falhas.get(nome, 0) > 0:
                    self.server.falhas[nome] -= 1
                    return self._responder(500, b"<h1>Erro interno do portal (simulado)</h1>")
            try:
                corpo, ext = gerar_relatorio(nome, params)
            except (KeyError, ValueError) as e:
                return self._responder(400, f"<h1>Parâmetro inválido: {e}</h1>".encode("utf-8"))
            carimbo = datetime.now().strftime("%Y%m%d%H%M%S%f")
            tipo = "application/pdf" if ext == "pdf" else "text/csv"
            return self._responder(200, corpo, tipo, {
                "Content-Disposition": f'attachment; filename="relatorio_{nome}_{carimbo}.{ext}"'})
        self._responder(404, b"<h1>404</h1>")

    def do_POST(self):
        tamanho = int(self.headers.get("Content-Length", 0))
        form = {k: v[0] for k, v in parse_qs(self.rfile.read(tamanho).decode()).items()}
        if urlparse(self.path).path != "/login":
            return self._responder(404, b"")
        if form.get("usuario") == self.server.usuario and form.get("senha") == self.server.senha:
            token = secrets.token_hex(16)
            self.server.sessoes.add(token)
            return self._redirecionar("/painel", {"Set-Cookie": f"sessao={token}; Path=/; HttpOnly"})
        html = (PASTA / "login.html").read_text(encoding="utf-8").replace(
            "<!--ERRO-->", '<p id="erro-login">Usuário ou senha inválidos.</p>')
        self._responder(401, html.encode("utf-8"))


def iniciar(usuario: str, senha: str, hoje: date | None = None) -> Portal:
    portal = Portal(usuario, senha, hoje)
    threading.Thread(target=portal.serve_forever, daemon=True).start()
    return portal


if __name__ == "__main__":
    p = iniciar("usuario_demo", "senha_demo")
    print(f"Portal fictício em {p.url}  (usuario_demo / senha_demo). Ctrl+C para sair.")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        p.shutdown()
