"""Orquestra uma execução de robô e traduz o resultado em código de saída.

O agendador de tarefas só enxerga o código de saída. Por isso:
  0 = sucesso, 1 = falha depois das retentativas, 2 = configuração inválida.
Qualquer exceção vira FALHA no log e código 1; nada termina "em silêncio".
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import time
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Callable

from . import config, datas, download, email_relatorio, entrega, log as rpalog, navegador, passos

SUCESSO, FALHA, ERRO_CONFIGURACAO = 0, 1, 2


def _datas_da_execucao(cfg: dict, hoje: date) -> list[date | None]:
    if "datas" not in cfg:
        return [None]
    d = cfg["datas"]
    inicio = date.fromisoformat(d["inicio"])
    fim = hoje if d.get("fim", "hoje") == "hoje" else date.fromisoformat(d["fim"])
    if d.get("tipo") != "segundas":
        raise config.ErroConfiguracao(f"datas.tipo desconhecido: {d.get('tipo')!r}")
    lista = datas.segundas_entre(inicio, fim)
    if not lista:
        raise config.ErroConfiguracao(f"nenhuma segunda-feira entre {inicio} e {fim}")
    return lista


def _validar_baixado(arquivo: Path, cfg_download: dict):
    if arquivo.suffix.lower() == ".pdf":
        cabeca = arquivo.read_bytes()[:5]
        if cabeca != b"%PDF-":
            raise entrega.ArquivoInvalido(f"{arquivo.name}: não é um PDF")
        return None
    return entrega.validar_csv(arquivo, cfg_download.get("colunas", []),
                               cfg_download.get("separador", ";"), cfg_download.get("encoding", "utf-8"),
                               cfg_download.get("minimo_linhas", 1))


def _entregar(cfg: dict, arquivo: Path, csv_lido, data_ref: date | None, agora: datetime, log) -> str:
    e = cfg["entrega"]
    tipo = e["tipo"]
    if tipo == "pasta":
        destino = Path(e["pasta"]) / e["arquivo"]
        cab, linhas = csv_lido
        entrega.entregar_em_pasta(cab, linhas, destino, e.get("separador", ";"), e.get("encoding", "utf-8"))
        return f"linhas={len(linhas)} destino={destino.name}"
    if tipo == "consolidar_por_data":
        cab, linhas = csv_lido
        destino = Path(e["pasta"]) / e["arquivo"]
        total = entrega.consolidar_por_data(cab, linhas, destino, data_ref.isoformat(),
                                            e.get("coluna_data", "data_referencia"),
                                            e.get("separador", ";"), e.get("encoding", "utf-8"))
        log.info("data %s: %d linhas; consolidado com %d", data_ref.isoformat(), len(linhas), total)
        return f"linhas={total} destino={destino.name}"
    msg, destinatarios = email_relatorio.montar(e, [arquivo], agora)
    email_relatorio.enviar(msg, destinatarios)
    return f"email_destinatarios={len(destinatarios)} anexo={arquivo.name}"


def _uma_tentativa(cfg: dict, pendentes: list, hoje: date, agora: datetime, criar_nav: Callable,
                   pasta_logs: Path, execucao: str, log) -> str:
    timeout = float(cfg.get("timeout_s", 20))
    pasta_download = Path(tempfile.mkdtemp(prefix=f"rpa_{cfg['nome']}_"))
    nav = criar_nav(pasta_download)
    resumo = ""
    try:
        nav.set_page_load_timeout(timeout * 3)
        nav.get(cfg["url"])
        passos.entrar(nav, cfg["login"], timeout, log)
        falhas_datas = []
        for data_ref in list(pendentes):
            contexto = {"hoje": hoje, "data": data_ref.isoformat() if data_ref else ""}
            try:
                antes = download.fotografar(pasta_download)
                for passo in cfg["passos"]:
                    passos.executar(nav, passo, contexto, timeout, log)
                arquivo = download.esperar_novo(pasta_download, cfg["download"]["padrao"], antes,
                                                float(cfg["download"].get("timeout_s", 90)))
                log.info("baixado %s (%d bytes)", arquivo.name, arquivo.stat().st_size)
                resumo = _entregar(cfg, arquivo, _validar_baixado(arquivo, cfg["download"]), data_ref, agora, log)
                pendentes.remove(data_ref)
            except Exception as e:
                if data_ref is None:
                    raise
                # exportação por data: uma data ruim não derruba as outras
                log.warning("data %s falhou: %s", data_ref.isoformat(), e)
                falhas_datas.append(data_ref)
                nav.get(cfg["url"])
        if falhas_datas:
            raise passos.FalhaDeEtapa("datas", "falharam " + ", ".join(d.isoformat() for d in falhas_datas))
        return resumo
    except Exception:
        try:
            nav.save_screenshot(str(pasta_logs / f"falha_{cfg['nome']}_{execucao}.png"))
        except Exception:
            pass
        raise
    finally:
        try:
            nav.quit()
        finally:
            shutil.rmtree(pasta_download, ignore_errors=True)


def rodar(caminho_cfg: str | Path, ambiente: dict[str, str] | None = None, hoje: date | None = None,
          agora: datetime | None = None, criar_nav: Callable = navegador.criar,
          pasta_logs: Path | None = None, espera_retentativa_s: float = 5) -> int:
    agora = agora or datetime.now()
    hoje = hoje or agora.date()
    try:
        cfg = config.carregar(caminho_cfg, ambiente)
        pendentes = _datas_da_execucao(cfg, hoje)
    except config.ErroConfiguracao as e:
        print(f"ERRO DE CONFIGURACAO: {e}", file=sys.stderr)
        return ERRO_CONFIGURACAO

    pasta_logs = pasta_logs or Path("logs")
    log = rpalog.configurar(cfg["nome"], pasta_logs)
    execucao = uuid.uuid4().hex[:8]
    inicio = time.monotonic()
    tentativas = int(cfg.get("tentativas", 2))
    log.info("INICIO robo=%s execucao=%s", cfg["nome"], execucao)
    try:
        for n in range(1, tentativas + 1):
            try:
                resumo = _uma_tentativa(cfg, pendentes, hoje, agora, criar_nav, pasta_logs, execucao, log)
                log.info("SUCESSO robo=%s execucao=%s tentativas=%d duracao_s=%.1f %s",
                         cfg["nome"], execucao, n, time.monotonic() - inicio, resumo)
                return SUCESSO
            except Exception as e:
                etapa = getattr(e, "etapa", type(e).__name__)
                if n < tentativas:
                    log.warning("RETENTATIVA robo=%s execucao=%s tentativa=%d etapa=%s erro=%s",
                                cfg["nome"], execucao, n, etapa, str(e).splitlines()[0] if str(e) else "")
                    time.sleep(espera_retentativa_s * n)
                else:
                    log.error("FALHA robo=%s execucao=%s tentativas=%d duracao_s=%.1f etapa=%s erro=%s",
                              cfg["nome"], execucao, n, time.monotonic() - inicio, etapa,
                              str(e).splitlines()[0] if str(e) else "")
        return FALHA
    finally:
        rpalog.fechar(log)
