import tempfile
import unittest
from pathlib import Path

from rpa import entrega


class TestValidacao(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp())

    def csv(self, texto, nome="a.csv", encoding="utf-8"):
        p = self.pasta / nome
        p.write_bytes(texto.encode(encoding))
        return p

    def test_ok_com_bom_e_linha_em_branco(self):
        cab, linhas = entrega.validar_csv(self.csv("﻿a;b\r\n1;2\r\n;\r\n"), ["a", "b"])
        self.assertEqual(cab, ["a", "b"])
        self.assertEqual(linhas, [["1", "2"]])

    def test_coluna_ausente(self):
        with self.assertRaisesRegex(entrega.ArquivoInvalido, "colunas ausentes"):
            entrega.validar_csv(self.csv("a;c\n1;2\n"), ["a", "b"])

    def test_so_cabecalho(self):
        with self.assertRaisesRegex(entrega.ArquivoInvalido, "0 linhas"):
            entrega.validar_csv(self.csv("a;b\n"), ["a"])

    def test_vazio(self):
        with self.assertRaisesRegex(entrega.ArquivoInvalido, "vazio"):
            entrega.validar_csv(self.csv(""), [])

    def test_converte_cp1252_para_utf8(self):
        cab, linhas = entrega.validar_csv(self.csv("nome;res\nJoão;Não\n", encoding="cp1252"), ["nome"],
                                          encoding="cp1252")
        destino = entrega.entregar_em_pasta(cab, linhas, self.pasta / "saida" / "b.csv")
        self.assertEqual(destino.read_bytes().decode("utf-8"), "nome;res\r\nJoão;Não\r\n")
        self.assertEqual([p.name for p in destino.parent.iterdir()], ["b.csv"])  # sem .tmp sobrando


class TestConsolidarPorData(unittest.TestCase):
    def setUp(self):
        self.destino = Path(tempfile.mkdtemp()) / "consolidado.csv"
        self.cab = ["equipe", "valor"]

    def consolidar(self, data, linhas):
        return entrega.consolidar_por_data(self.cab, linhas, self.destino, data)

    def linhas(self):
        return entrega.ler_csv(self.destino, ";", "utf-8")[1]

    def test_acumula_datas(self):
        self.consolidar("2026-01-05", [["E1", "1"], ["E2", "2"]])
        self.assertEqual(self.consolidar("2026-01-12", [["E1", "3"]]), 3)

    def test_reexportar_mesma_data_substitui(self):
        self.consolidar("2026-01-05", [["E1", "1"], ["E2", "2"]])
        self.consolidar("2026-01-12", [["E1", "3"]])
        total = self.consolidar("2026-01-05", [["E1", "9"], ["E2", "8"]])
        self.assertEqual(total, 3)
        self.assertEqual(self.linhas(), [["2026-01-12", "E1", "3"],
                                         ["2026-01-05", "E1", "9"], ["2026-01-05", "E2", "8"]])

    def test_colunas_mudaram(self):
        self.consolidar("2026-01-05", [["E1", "1"]])
        self.cab = ["equipe", "valor", "nova"]
        with self.assertRaisesRegex(entrega.ArquivoInvalido, "diferem"):
            self.consolidar("2026-01-12", [["E1", "1", "x"]])


if __name__ == "__main__":
    unittest.main()
