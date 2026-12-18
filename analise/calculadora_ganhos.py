"""Calculadora de ganhos: evidência dos logs + premissas declaradas.

  analise/evidencia.json   números medidos nos logs (agregados, sem nomes)  [evidência]
  analise/premissas.json   minutos manuais, supervisão, custo de construção  [estimativa]

Cada premissa tem três cenários (conservador / medio / otimista). No
cenário conservador o tempo manual é o menor e o custo de construção o maior. Premissa sem valor
(null) bloqueia o cálculo: número inventado não entra na conta.

Uso:  python -m analise.calculadora_ganhos [evidencia.json] [premissas.json]
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

PASTA = Path(__file__).parent
CENARIOS = ("conservador", "medio", "otimista")
DIAS_POR_MES = 30.44


class PremissaAusente(Exception):
    pass


def _meses(periodo: list[str]) -> float:
    inicio, fim = (date.fromisoformat(d) for d in periodo)
    return ((fim - inicio).days + 1) / DIAS_POR_MES


def _exigir(premissas: dict, caminho: str):
    valor = premissas
    for parte in caminho.split("."):
        valor = valor.get(parte) if isinstance(valor, dict) else None
    if valor is None:
        raise PremissaAusente(caminho)
    return valor


def calcular(evidencia: dict, premissas: dict) -> dict:
    faltando = []
    for robo in evidencia["robos"]:
        for c in CENARIOS:
            for chave in (f"robos.{robo}.manual_min.{c}", f"robos.{robo}.supervisao_min"):
                try:
                    _exigir(premissas, chave)
                except PremissaAusente:
                    faltando.append(chave)
    for c in CENARIOS:
        try:
            _exigir(premissas, f"construcao_horas.{c}")
        except PremissaAusente:
            faltando.append(f"construcao_horas.{c}")
    if faltando:
        raise PremissaAusente(", ".join(sorted(set(faltando))))

    resultado = {"robos": {}, "total": {c: {"horas_periodo": 0.0, "horas_mes": 0.0} for c in CENARIOS}}
    for robo, ev in evidencia["robos"].items():
        p = premissas["robos"][robo]
        meses = _meses(ev["periodo"])
        linha = {
            "meses": round(meses, 1),
            "taxa_sucesso": round(ev["sucesso"] / ev["inicios"], 3),
            "taxa_falha": round(ev["falha"] / ev["inicios"], 3),
            "taxa_interrompido": round(ev["interrompido"] / ev["inicios"], 3) if ev.get("interrompido") is not None else None,
            "cenarios": {},
        }
        # o trabalho manual acontecia uma vez por dia: um segundo sucesso no mesmo dia não economiza nada
        entregas = ev.get("dias_com_sucesso", ev["sucesso"])
        linha["entregas"] = entregas
        for c in CENARIOS:
            ganho_min = max(0.0, p["manual_min"][c] - p["supervisao_min"])
            horas = entregas * ganho_min / 60
            linha["cenarios"][c] = {"horas_periodo": round(horas, 1), "horas_mes": round(horas / meses, 1)}
            resultado["total"][c]["horas_periodo"] += horas
            resultado["total"][c]["horas_mes"] += horas / meses
        resultado["robos"][robo] = linha
    for c in CENARIOS:
        t = resultado["total"][c]
        # payback do cenário c: custo de construção do mesmo cenário / ganho mensal do mesmo cenário
        custo = premissas["construcao_horas"][c]
        t["construcao_horas"] = custo
        t["payback_meses"] = round(custo / t["horas_mes"], 1) if t["horas_mes"] > 0 else None
        t["horas_periodo"] = round(t["horas_periodo"], 1)
        t["horas_mes"] = round(t["horas_mes"], 1)
    return resultado


def imprimir(res: dict) -> None:
    print("Ganho por robô (horas) — dias com sucesso [evidência] × (manual − supervisão) [estimativa]")
    for robo, r in res["robos"].items():
        cen = " | ".join(f"{c}: {r['cenarios'][c]['horas_mes']} h/mês" for c in CENARIOS)
        print(f"  {robo:<8} {r['entregas']} dias com entrega em {r['meses']} meses "
              f"(sucesso {r['taxa_sucesso']:.1%} das execuções)  ->  {cen}")
    print("Total")
    for c in CENARIOS:
        t = res["total"][c]
        print(f"  {c:<6} {t['horas_mes']} h/mês, {t['horas_periodo']} h no período; "
              f"construção {t['construcao_horas']} h -> payback {t['payback_meses']} meses")


def main(argv: list[str]) -> int:
    ev_path = Path(argv[1]) if len(argv) > 1 else PASTA / "evidencia.json"
    pr_path = Path(argv[2]) if len(argv) > 2 else PASTA / "premissas.json"
    evidencia = json.loads(ev_path.read_text(encoding="utf-8"))
    premissas = json.loads(pr_path.read_text(encoding="utf-8"))
    try:
        imprimir(calcular(evidencia, premissas))
    except PremissaAusente as e:
        print(f"Premissas sem valor (confirme antes de calcular): {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
