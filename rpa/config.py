"""Carrega a configuração de um robô (JSON) e resolve variáveis de ambiente.

Nada sensível fica no JSON: URL, usuário, senha, pastas e destinatários
entram como `${NOME_DA_VARIAVEL}` e são lidos do ambiente na hora de rodar.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

_VAR = re.compile(r"\$\{([A-Z0-9_]+)\}")

ACOES = {"clicar", "periodo", "multiselecao", "remover_selecao", "digitar", "baixar"}


class ErroConfiguracao(Exception):
    """Configuração ausente ou inválida: não adianta tentar de novo."""


def _resolver(valor: Any, ambiente: dict[str, str], faltando: set[str]) -> Any:
    if isinstance(valor, str):
        def troca(m: re.Match) -> str:
            nome = m.group(1)
            if nome not in ambiente or ambiente[nome] == "":
                faltando.add(nome)
                return ""
            return ambiente[nome]
        return _VAR.sub(troca, valor)
    if isinstance(valor, list):
        return [_resolver(v, ambiente, faltando) for v in valor]
    if isinstance(valor, dict):
        return {k: _resolver(v, ambiente, faltando) for k, v in valor.items()}
    return valor


def carregar(caminho: str | Path, ambiente: dict[str, str] | None = None) -> dict[str, Any]:
    caminho = Path(caminho)
    try:
        bruto = json.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ErroConfiguracao(f"arquivo de robô não encontrado: {caminho}") from None
    except json.JSONDecodeError as e:
        raise ErroConfiguracao(f"JSON inválido em {caminho}: {e}") from None

    faltando: set[str] = set()
    cfg = _resolver(bruto, dict(os.environ) if ambiente is None else ambiente, faltando)
    if faltando:
        raise ErroConfiguracao("variáveis de ambiente não definidas: " + ", ".join(sorted(faltando)))
    validar(cfg)
    return cfg


def validar(cfg: dict[str, Any]) -> None:
    for chave in ("nome", "url", "passos", "download", "entrega"):
        if chave not in cfg:
            raise ErroConfiguracao(f"chave obrigatória ausente: {chave!r}")
    if not re.fullmatch(r"[a-z0-9_]+", cfg["nome"]):
        raise ErroConfiguracao("'nome' deve ter só minúsculas, dígitos e _")
    for i, passo in enumerate(cfg["passos"], 1):
        if passo.get("acao") not in ACOES:
            raise ErroConfiguracao(f"passo {i}: ação desconhecida {passo.get('acao')!r}")
    if "padrao" not in cfg["download"]:
        raise ErroConfiguracao("download.padrao é obrigatório (ex.: 'relatorio_*.csv')")
    tipo = cfg["entrega"].get("tipo")
    if tipo not in ("pasta", "email", "consolidar_por_data"):
        raise ErroConfiguracao(f"entrega.tipo inválido: {tipo!r}")
    if "datas" in cfg and cfg["entrega"]["tipo"] != "consolidar_por_data":
        raise ErroConfiguracao("'datas' só faz sentido com entrega.tipo = consolidar_por_data")
