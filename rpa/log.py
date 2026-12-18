"""Log em arquivo (UTF-8) e console, com marcadores fixos por execução.

Os marcadores INICIO / RETENTATIVA / SUCESSO / FALHA são a fonte da análise
de confiabilidade (`analise/ler_logs.py`): toda execução que começa termina
com SUCESSO ou FALHA, então "interrompido" passa a significar só processo
morto de fora (queda de energia, tarefa encerrada à mão).
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

FORMATO = "%(asctime)s [%(levelname)s] %(message)s"


def configurar(nome_robo: str, pasta_logs: Path) -> logging.Logger:
    pasta_logs.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(f"rpa.{nome_robo}")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for h in list(logger.handlers):
        logger.removeHandler(h)
        h.close()
    arquivo = logging.FileHandler(pasta_logs / f"{nome_robo}.log", encoding="utf-8")
    console = logging.StreamHandler(sys.stdout)
    for h in (arquivo, console):
        h.setFormatter(logging.Formatter(FORMATO, datefmt="%Y-%m-%d %H:%M:%S"))
        logger.addHandler(h)
    return logger


def fechar(logger: logging.Logger) -> None:
    for h in list(logger.handlers):
        logger.removeHandler(h)
        h.close()
