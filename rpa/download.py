"""Detecção de download que não confunde arquivo velho com arquivo novo.

O jeito ingênuo ("existe algum .csv na pasta e nenhum .crdownload") retorna
verdadeiro na hora se sobrou um arquivo da execução anterior. Aqui a pasta é
fotografada antes do clique e só conta arquivo que apareceu depois, casa com
o padrão e parou de crescer.
"""
from __future__ import annotations

import fnmatch
import time
from pathlib import Path

TEMPORARIOS = (".crdownload", ".tmp", ".part")


class DownloadNaoConcluido(Exception):
    pass


def fotografar(pasta: Path) -> set[str]:
    return {p.name for p in pasta.iterdir()} if pasta.exists() else set()


def esperar_novo(pasta: Path, padrao: str, antes: set[str], timeout_s: float = 90,
                 intervalo_s: float = 0.5, relogio=time.monotonic, dormir=time.sleep) -> Path:
    """Devolve o arquivo novo que casa com `padrao` depois que o tamanho estabiliza."""
    limite = relogio() + timeout_s
    tamanho_anterior: dict[str, int] = {}
    while relogio() < limite:
        nomes = fotografar(pasta) - antes
        em_andamento = any(n.endswith(TEMPORARIOS) for n in nomes)
        candidatos = sorted(n for n in nomes if fnmatch.fnmatch(n.lower(), padrao.lower())
                            and not n.endswith(TEMPORARIOS))
        if candidatos and not em_andamento:
            nome = candidatos[-1]
            tamanho = (pasta / nome).stat().st_size
            if tamanho > 0 and tamanho_anterior.get(nome) == tamanho:
                return pasta / nome
            tamanho_anterior[nome] = tamanho
        dormir(intervalo_s)
    raise DownloadNaoConcluido(f"nenhum arquivo novo com padrão {padrao!r} em {timeout_s:.0f}s")
