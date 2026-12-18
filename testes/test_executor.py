"""Códigos de saída e marcadores de log, sem navegador (navegador falso)."""
import tempfile
import unittest
from pathlib import Path

from selenium.common.exceptions import WebDriverException

from analise import ler_logs
from rpa import executor

RAIZ = Path(__file__).resolve().parents[1]


class NavegadorQueQuebra:
    instancias = 0

    def __init__(self, pasta):
        NavegadorQueQuebra.instancias += 1
        self.fechado = False

    def set_page_load_timeout(self, s):
        pass

    def get(self, url):
        raise WebDriverException("net::ERR_CONNECTION_REFUSED")

    def save_screenshot(self, caminho):
        Path(caminho).write_bytes(b"png")

    def quit(self):
        self.fechado = True


class TestExecutor(unittest.TestCase):
    def setUp(self):
        self.logs = Path(tempfile.mkdtemp())
        self.amb = {"PORTAL_URL": "http://127.0.0.1:9", "PORTAL_USUARIO": "u", "PORTAL_SENHA": "s",
                    "DESTINO_RELATORIOS": str(self.logs / "destino")}
        NavegadorQueQuebra.instancias = 0

    def rodar(self, robo="relatorio_atendimento", amb=None):
        return executor.rodar(RAIZ / "robos" / f"{robo}.json", self.amb if amb is None else amb, criar_nav=NavegadorQueQuebra,
                              pasta_logs=self.logs, espera_retentativa_s=0)

    def test_configuracao_invalida_sai_com_2_sem_abrir_navegador(self):
        self.assertEqual(self.rodar(amb={}), executor.ERRO_CONFIGURACAO)
        self.assertEqual(NavegadorQueQuebra.instancias, 0)

    def test_falha_sai_com_1_depois_das_tentativas_e_deixa_rastro(self):
        self.assertEqual(self.rodar(), executor.FALHA)
        self.assertEqual(NavegadorQueQuebra.instancias, 2)  # tentativas = 2 no JSON
        texto = (self.logs / "relatorio_atendimento.log").read_text(encoding="utf-8")
        self.assertEqual(texto.count("RETENTATIVA"), 1)
        self.assertIn("FALHA robo=relatorio_atendimento", texto)
        self.assertIn("etapa=WebDriverException", texto)
        self.assertTrue(list(self.logs.glob("falha_relatorio_atendimento_*.png")))

    def test_log_da_falha_vira_indicador(self):
        self.rodar()
        self.rodar()
        ind = ler_logs.ler_pasta(self.logs)["relatorio_atendimento"].indicadores()
        self.assertEqual((ind["inicios"], ind["falha"], ind["interrompido"]), (2, 2, 0))
        self.assertEqual(ind["causas_de_falha"], {"WebDriverException": 2})


if __name__ == "__main__":
    unittest.main()
