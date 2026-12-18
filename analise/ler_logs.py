"""Agrega os logs dos robôs em indicadores de confiabilidade.

Lê os marcadores gravados por `rpa/executor.py`:
  INICIO robo=X execucao=ID
  RETENTATIVA robo=X execucao=ID tentativa=N etapa=E erro=...
  SUCESSO robo=X execucao=ID tentativas=N duracao_s=S ...
  FALHA robo=X execucao=ID tentativas=N duracao_s=S etapa=E erro=...

"Interrompido" = INICIO sem SUCESSO nem FALHA. Com este executor, isso só
acontece se o processo foi morto de fora (o executor sempre grava um dos dois).

Uso:  python -m analise.ler_logs pasta_de_logs
"""
from __future__ import annotations

import math
import re
import statistics
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

_LINHA = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) \[\w+\] (INICIO|RETENTATIVA|SUCESSO|FALHA) (.*)$")
_CAMPO = re.compile(r"(\w+)=(\S+)")


@dataclass
class Execucao:
    robo: str
    inicio: datetime
    status: str = "interrompido"
    duracao_s: float | None = None
    tentativas: int = 1
    etapa_falha: str | None = None


@dataclass
class Resumo:
    robo: str
    execucoes: list[Execucao] = field(default_factory=list)

    def contagem(self) -> Counter:
        return Counter(e.status for e in self.execucoes)

    def duracoes_min(self) -> list[float]:
        return sorted(e.duracao_s / 60 for e in self.execucoes if e.status == "sucesso" and e.duracao_s is not None)

    def indicadores(self) -> dict:
        c = self.contagem()
        dur = self.duracoes_min()
        datas = sorted(e.inicio.date() for e in self.execucoes)
        return {
            "robo": self.robo,
            "periodo": (datas[0].isoformat(), datas[-1].isoformat()) if datas else None,
            "inicios": len(self.execucoes),
            "sucesso": c["sucesso"], "falha": c["falha"], "interrompido": c["interrompido"],
            "sucesso_na_retentativa": sum(1 for e in self.execucoes if e.status == "sucesso" and e.tentativas > 1),
            "duracao_mediana_min": round(statistics.median(dur), 2) if dur else None,
            "duracao_p90_min": round(_percentil(dur, 0.9), 2) if dur else None,
            "dias_com_sucesso": len({e.inicio.date() for e in self.execucoes if e.status == "sucesso"}),
            "causas_de_falha": dict(Counter(e.etapa_falha for e in self.execucoes if e.status == "falha")),
        }


def _percentil(valores: list[float], q: float) -> float:
    """Percentil pelo método do posto mais próximo (sem interpolação)."""
    if not valores:
        raise ValueError("lista vazia")
    ordenados = sorted(valores)
    posto = max(1, math.ceil(q * len(ordenados)))
    return ordenados[posto - 1]


def ler(linhas, robo_padrao: str = "?") -> dict[str, Resumo]:
    abertas: dict[str, Execucao] = {}
    resumos: dict[str, Resumo] = {}
    for linha in linhas:
        m = _LINHA.match(linha.rstrip("\r\n"))
        if not m:
            continue
        quando = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")
        marcador, campos = m.group(2), dict(_CAMPO.findall(m.group(3)))
        robo, exec_id = campos.get("robo", robo_padrao), campos.get("execucao")
        if not exec_id:
            continue
        if marcador == "INICIO":
            e = Execucao(robo, quando)
            abertas[exec_id] = e
            resumos.setdefault(robo, Resumo(robo)).execucoes.append(e)
            continue
        e = abertas.get(exec_id)
        if e is None:  # fim sem início (log rotacionado no meio): ignora
            continue
        if marcador in ("SUCESSO", "FALHA"):
            e.status = "sucesso" if marcador == "SUCESSO" else "falha"
            e.duracao_s = float(campos["duracao_s"]) if "duracao_s" in campos else None
            e.tentativas = int(campos.get("tentativas", 1))
            if marcador == "FALHA":
                e.etapa_falha = campos.get("etapa", "desconhecida")
            del abertas[exec_id]
    return resumos


def ler_pasta(pasta: Path) -> dict[str, Resumo]:
    total: dict[str, Resumo] = {}
    for arq in sorted(pasta.glob("*.log")):
        with open(arq, encoding="utf-8", errors="replace") as f:
            for robo, r in ler(f, arq.stem).items():
                total.setdefault(robo, Resumo(robo)).execucoes.extend(r.execucoes)
    return total


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    for r in ler_pasta(Path(sys.argv[1])).values():
        print(r.indicadores())
