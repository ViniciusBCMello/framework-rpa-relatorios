"""Demo ponta a ponta, 100% local e com dados fictícios.

  portal fictício --Selenium--> 5 robôs (só JSON) --> pasta de destino / e-mail (SMTP local)

Cenários verificados com assert:
  1. os 5 robôs terminam com código 0 e entregam o que deviam
  2. filtros chegam certos ao portal (sites, grupos, grupos removidos, datas)
  3. erro 500 passageiro do portal: retentativa e sucesso, registrado no log
  4. senha errada: código de saída 1, FALHA no log e captura de tela
  5. reexportar o painel semanal não duplica linhas
  6. a análise de logs lê os marcadores e fecha a conta

Uso:  python demo_rpa.py          (precisa de Chrome; CHROME_HEADLESS=0 para ver a janela)
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

from analise import ler_logs
from portal_ficticio import servidor, smtp_ficticio
from rpa import entrega, executor

RAIZ = Path(__file__).parent
SAIDA = RAIZ / "saida_demo"


def robo_temporario(nome: str, **mudancas) -> Path:
    """Cópia do JSON do robô com ajustes da demo (ex.: timeout curto)."""
    cfg = json.loads((RAIZ / "robos" / f"{nome}.json").read_text(encoding="utf-8"))
    for chave, valor in mudancas.items():
        alvo = cfg
        *caminho, ultima = chave.split("__")
        for parte in caminho:
            alvo = alvo[parte]
        alvo[ultima] = valor
    destino = Path(tempfile.mkdtemp()) / f"{nome}.json"
    destino.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    return destino


def rodar(caminho: Path) -> int:
    return executor.rodar(caminho, pasta_logs=SAIDA / "logs", espera_retentativa_s=1)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    shutil.rmtree(SAIDA, ignore_errors=True)
    destino = SAIDA / "destino"
    hoje = date.today()
    segunda_inicial = hoje - timedelta(days=hoje.weekday() + 28)  # 5 segundas, até a desta semana

    portal = servidor.iniciar("usuario_demo", "senha_demo", hoje)
    smtp = smtp_ficticio.iniciar()
    # Credenciais de demonstração do portal fictício; em produção vêm do ambiente do agendador.
    os.environ.update({
        "PORTAL_URL": portal.url, "PORTAL_USUARIO": "usuario_demo", "PORTAL_SENHA": "senha_demo",
        "DESTINO_RELATORIOS": str(destino),
        "PAINEL_DATA_INICIO": segunda_inicial.isoformat(), "PAINEL_DATA_FIM": "hoje",
        "SMTP_HOST": "127.0.0.1", "SMTP_PORTA": str(smtp.porta), "SMTP_STARTTLS": "0",
        "SMTP_USUARIO": "conta_demo", "SMTP_SENHA": "senha_demo",
        "EMAIL_REMETENTE": "Relatorios <relatorios@exemplo.invalid>",
        "EMAIL_DESTINATARIOS_ABSENTEISMO": "gestao@exemplo.invalid, planejamento@exemplo.invalid",
    })
    try:
        print("\n== 1. Cinco robôs, um núcleo")
        codigos = {}
        for nome in ("relatorio_atendimento", "relatorio_reversao", "relatorio_nivel1",
                     "painel_semanal", "email_absenteismo"):
            codigos[nome] = rodar(RAIZ / "robos" / f"{nome}.json")
        print("códigos de saída:", codigos)
        assert all(c == executor.SUCESSO for c in codigos.values()), codigos
        for arq in ("base_atendimento.csv", "base_reversao.csv", "base_primeiro_nivel.csv", "painel_headcount_semanal.csv"):
            assert (destino / arq).exists(), arq
        assert not list(destino.glob(".*.tmp")), "sobrou arquivo temporário no destino"
        texto_reversao = (destino / "base_reversao.csv").read_bytes().decode("utf-8")  # convertido de cp1252
        assert "Não revertido" in texto_reversao

        print("\n== 2. Filtros recebidos pelo portal")
        exportacoes = {p.rsplit("/", 1)[1]: q for p, q in portal.requisicoes if p.startswith("/exportar/")}
        inicio_mes = hoje.replace(day=1).isoformat()
        for nome in ("atendimento", "reversao", "nivel1"):
            assert (exportacoes[nome]["inicio"], exportacoes[nome]["fim"]) == (inicio_mes, hoje.isoformat()), nome
        assert exportacoes["reversao"]["sites"].split("|") == ["SITE 02", "NAO INFORMADO"]
        grupos_n1 = exportacoes["nivel1"]["grupos"].split("|")
        assert grupos_n1 == [f"FILA_N1_{i:02d}" for i in range(1, 7)], grupos_n1
        print(f"período {inicio_mes} a {hoje.isoformat()}; nível 1 com {len(grupos_n1)} de 10 grupos (4 removidos)")

        print("\n== 3. Erro 500 passageiro do portal")
        portal.falhas["atendimento"] = 1
        codigo = rodar(robo_temporario("relatorio_atendimento", download__timeout_s=4))
        assert codigo == executor.SUCESSO, codigo

        print("\n== 4. Senha errada")
        os.environ["PORTAL_SENHA"] = "senha_errada"
        codigo = rodar(robo_temporario("relatorio_nivel1", timeout_s=4))
        os.environ["PORTAL_SENHA"] = "senha_demo"
        assert codigo == executor.FALHA, codigo
        assert list((SAIDA / "logs").glob("falha_relatorio_nivel1_*.png")), "sem captura de tela da falha"
        print("código de saída 1: o agendador enxerga a falha")

        print("\n== 5. Reexportar o painel semanal")
        consolidado = destino / "painel_headcount_semanal.csv"
        _, antes = entrega.ler_csv(consolidado, ";", "utf-8")
        assert rodar(RAIZ / "robos" / "painel_semanal.json") == executor.SUCESSO
        _, depois = entrega.ler_csv(consolidado, ";", "utf-8")
        datas = sorted({l[0] for l in depois})
        assert len(depois) == len(antes) == 6 * len(datas), (len(antes), len(depois))
        print(f"{len(datas)} segundas, {len(depois)} linhas antes e depois: sem duplicar")

        print("\n== E-mail recebido pelo SMTP local")
        assert len(smtp.recebidas) == 1
        msg = smtp.recebidas[0]
        anexo = next(msg.mensagem.iter_attachments())
        assert anexo.get_content().startswith(b"%PDF-")
        assert msg.destinatarios == ["gestao@exemplo.invalid", "planejamento@exemplo.invalid"]
        print(f"assunto: {msg.mensagem['Subject']} | anexo: {anexo.get_filename()} | autenticado: {msg.autenticado}")

        print("\n== 6. Análise dos logs desta demo")
        resumos = ler_logs.ler_pasta(SAIDA / "logs")
        for robo, r in sorted(resumos.items()):
            i = r.indicadores()
            print(f"  {robo:<22} inícios {i['inicios']}  sucesso {i['sucesso']}  falha {i['falha']}  "
                  f"interrompido {i['interrompido']}  sucesso na retentativa {i['sucesso_na_retentativa']}")
        ind = {robo: r.indicadores() for robo, r in resumos.items()}
        assert ind["relatorio_atendimento"]["sucesso_na_retentativa"] == 1
        assert ind["relatorio_nivel1"]["causas_de_falha"] == {"login": 1}
        assert sum(i["interrompido"] for i in ind.values()) == 0

        print(f"\nOK: todos os cenários conferidos. Arquivos em {SAIDA}")
    finally:
        portal.shutdown()
        smtp.shutdown()


if __name__ == "__main__":
    main()
