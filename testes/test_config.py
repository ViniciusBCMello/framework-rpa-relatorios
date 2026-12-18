import json
import tempfile
import unittest
from pathlib import Path

from rpa import config

RAIZ = Path(__file__).resolve().parents[1]
AMBIENTE_COMPLETO = {
    "PORTAL_URL": "http://127.0.0.1:1", "PORTAL_USUARIO": "u", "PORTAL_SENHA": "s",
    "DESTINO_RELATORIOS": "destino", "PAINEL_DATA_INICIO": "2026-01-01", "PAINEL_DATA_FIM": "hoje",
    "EMAIL_REMETENTE": "r@exemplo.invalid", "EMAIL_DESTINATARIOS_ABSENTEISMO": "a@exemplo.invalid",
}


def _gravar(conteudo: dict) -> Path:
    f = Path(tempfile.mkdtemp()) / "robo.json"
    f.write_text(json.dumps(conteudo), encoding="utf-8")
    return f


BASE = {"nome": "teste", "url": "${PORTAL_URL}/x", "passos": [{"acao": "clicar", "seletor": "#a"}],
        "download": {"padrao": "*.csv"}, "entrega": {"tipo": "pasta", "pasta": "p", "arquivo": "a.csv"}}


class TestConfig(unittest.TestCase):
    def test_todos_os_robos_do_repositorio_carregam(self):
        arquivos = sorted((RAIZ / "robos").glob("*.json"))
        self.assertEqual(len(arquivos), 5)
        for arq in arquivos:
            with self.subTest(arq.name):
                cfg = config.carregar(arq, AMBIENTE_COMPLETO)
                self.assertEqual(cfg["nome"], arq.stem)
                self.assertNotIn("${", json.dumps(cfg))

    def test_resolve_variaveis(self):
        cfg = config.carregar(_gravar(BASE), {"PORTAL_URL": "http://h"})
        self.assertEqual(cfg["url"], "http://h/x")

    def test_variavel_ausente_ou_vazia_lista_todas(self):
        dados = dict(BASE, login={"usuario": "${PORTAL_USUARIO}", "senha": "${PORTAL_SENHA}"})
        with self.assertRaises(config.ErroConfiguracao) as ctx:
            config.carregar(_gravar(dados), {"PORTAL_URL": "x", "PORTAL_SENHA": ""})
        self.assertIn("PORTAL_SENHA", str(ctx.exception))
        self.assertIn("PORTAL_USUARIO", str(ctx.exception))

    def test_acao_desconhecida(self):
        with self.assertRaises(config.ErroConfiguracao):
            config.carregar(_gravar(dict(BASE, passos=[{"acao": "voar"}])), {"PORTAL_URL": "x"})

    def test_entrega_invalida(self):
        with self.assertRaises(config.ErroConfiguracao):
            config.carregar(_gravar(dict(BASE, entrega={"tipo": "ftp"})), {"PORTAL_URL": "x"})

    def test_nome_com_caracter_invalido(self):
        with self.assertRaises(config.ErroConfiguracao):
            config.carregar(_gravar(dict(BASE, nome="Robô 1")), {"PORTAL_URL": "x"})

    def test_arquivo_inexistente(self):
        with self.assertRaises(config.ErroConfiguracao):
            config.carregar("nao_existe.json", {})


if __name__ == "__main__":
    unittest.main()
