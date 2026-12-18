"""Validação e entrega do arquivo baixado.

Regras: nada vai para o destino sem passar pela validação (cabeçalho e linhas),
e o arquivo final é trocado de forma atômica (grava `.tmp` e renomeia), então
quem lê a pasta de destino nunca pega um arquivo pela metade.
"""
from __future__ import annotations

import csv
import io
import os
from pathlib import Path


class ArquivoInvalido(Exception):
    pass


def ler_csv(caminho: Path, separador: str, encoding: str) -> tuple[list[str], list[list[str]]]:
    with open(caminho, encoding=encoding, newline="") as f:
        linhas = list(csv.reader(f, delimiter=separador))
    if not linhas:
        raise ArquivoInvalido(f"{caminho.name}: arquivo vazio")
    cabecalho = [c.strip().lstrip("﻿") for c in linhas[0]]
    return cabecalho, [l for l in linhas[1:] if any(c.strip() for c in l)]


def validar_csv(caminho: Path, colunas: list[str], separador: str = ";", encoding: str = "utf-8",
                minimo_linhas: int = 1) -> tuple[list[str], list[list[str]]]:
    cabecalho, linhas = ler_csv(caminho, separador, encoding)
    faltando = [c for c in colunas if c not in cabecalho]
    if faltando:
        raise ArquivoInvalido(f"{caminho.name}: colunas ausentes {faltando}")
    if len(linhas) < minimo_linhas:
        raise ArquivoInvalido(f"{caminho.name}: {len(linhas)} linhas, mínimo {minimo_linhas}")
    return cabecalho, linhas


def _gravar_atomico(destino: Path, conteudo: bytes) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(f".{destino.name}.tmp")
    tmp.write_bytes(conteudo)
    os.replace(tmp, destino)


def _csv_bytes(cabecalho: list[str], linhas: list[list[str]], separador: str, encoding: str) -> bytes:
    buf = io.StringIO()
    escritor = csv.writer(buf, delimiter=separador, lineterminator="\r\n")
    escritor.writerow(cabecalho)
    escritor.writerows(linhas)
    return buf.getvalue().encode(encoding)


def entregar_em_pasta(cabecalho: list[str], linhas: list[list[str]], destino: Path,
                      separador: str = ";", encoding: str = "utf-8") -> Path:
    _gravar_atomico(destino, _csv_bytes(cabecalho, linhas, separador, encoding))
    return destino


def consolidar_por_data(cabecalho: list[str], linhas: list[list[str]], destino: Path, data_iso: str,
                        coluna_data: str = "data_referencia", separador: str = ";",
                        encoding: str = "utf-8") -> int:
    """Acrescenta as linhas de `data_iso` ao consolidado, trocando as que já existiam.

    Reexportar a mesma data não duplica; a ordem das demais datas é preservada.
    Devolve o total de linhas do consolidado.
    """
    novo_cab = [coluna_data] + cabecalho
    novas = [[data_iso] + l for l in linhas]
    if destino.exists():
        cab_existente, existentes = ler_csv(destino, separador, encoding)
        if cab_existente != novo_cab:
            raise ArquivoInvalido(
                f"{destino.name}: colunas do consolidado {cab_existente} diferem das exportadas {novo_cab}")
        existentes = [l for l in existentes if l[0] != data_iso]
    else:
        existentes = []
    total = existentes + novas
    _gravar_atomico(destino, _csv_bytes(novo_cab, total, separador, encoding))
    return len(total)
