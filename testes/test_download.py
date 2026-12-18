import tempfile
import unittest
from pathlib import Path

from rpa import download


class RelogioFalso:
    """Relógio que avança a cada `dormir`, e um gancho para mexer na pasta."""

    def __init__(self, ao_dormir=None):
        self.t = 0.0
        self.chamadas = 0
        self.ao_dormir = ao_dormir

    def agora(self):
        return self.t

    def dormir(self, s):
        self.t += s
        self.chamadas += 1
        if self.ao_dormir:
            self.ao_dormir(self.chamadas)


class TestEsperarNovo(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp())

    def esperar(self, relogio, padrao="relatorio_*.csv", antes=None, timeout=10):
        antes = download.fotografar(self.pasta) if antes is None else antes
        return download.esperar_novo(self.pasta, padrao, antes, timeout, 0.5, relogio.agora, relogio.dormir)

    def test_arquivo_velho_nao_conta(self):
        (self.pasta / "relatorio_velho.csv").write_text("a;b\n1;2\n")
        with self.assertRaises(download.DownloadNaoConcluido):
            self.esperar(RelogioFalso(), timeout=3)

    def test_detecta_novo_depois_que_o_tamanho_estabiliza(self):
        antes = download.fotografar(self.pasta)

        def chega(n):
            if n == 1:
                (self.pasta / "relatorio_x.csv.crdownload").write_text("parcial")
            elif n == 3:
                (self.pasta / "relatorio_x.csv.crdownload").rename(self.pasta / "relatorio_x.csv")

        relogio = RelogioFalso(chega)
        arquivo = self.esperar(relogio, antes=antes)
        self.assertEqual(arquivo.name, "relatorio_x.csv")
        # precisou ver o mesmo tamanho duas vezes depois que o .crdownload sumiu
        self.assertGreaterEqual(relogio.chamadas, 4)

    def test_ignora_padrao_diferente_e_arquivo_vazio(self):
        (self.pasta / "outro.csv").write_text("x")
        (self.pasta / "relatorio_vazio.csv").write_text("")
        with self.assertRaises(download.DownloadNaoConcluido):
            self.esperar(RelogioFalso(), antes=set(), timeout=3)

    def test_nao_aceita_enquanto_ha_download_em_andamento(self):
        (self.pasta / "relatorio_a.csv").write_text("pronto")
        (self.pasta / "relatorio_b.csv.crdownload").write_text("parcial")
        with self.assertRaises(download.DownloadNaoConcluido):
            self.esperar(RelogioFalso(), antes=set(), timeout=3)


if __name__ == "__main__":
    unittest.main()
