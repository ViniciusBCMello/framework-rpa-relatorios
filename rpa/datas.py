"""Regras de calendário, separadas do navegador para poderem ser testadas."""
from __future__ import annotations

from datetime import date, timedelta


def mes_ate_hoje(hoje: date) -> tuple[date, date]:
    """Do dia 1 do mês corrente até hoje (no dia 1, início e fim coincidem)."""
    return hoje.replace(day=1), hoje


def dia_anterior(hoje: date) -> tuple[date, date]:
    ontem = hoje - timedelta(days=1)
    return ontem, ontem


PERIODOS = {"mes_ate_hoje": mes_ate_hoje, "dia_anterior": dia_anterior}


def periodo(nome: str, hoje: date) -> tuple[date, date]:
    try:
        return PERIODOS[nome](hoje)
    except KeyError:
        raise ValueError(f"período desconhecido: {nome!r} (opções: {sorted(PERIODOS)})") from None


def segundas_entre(inicio: date, fim: date) -> list[date]:
    """Todas as segundas-feiras no intervalo fechado [inicio, fim]."""
    if fim < inicio:
        return []
    primeira = inicio + timedelta(days=(7 - inicio.weekday()) % 7)
    datas = []
    d = primeira
    while d <= fim:
        datas.append(d)
        d += timedelta(days=7)
    return datas
