import unittest

from analise import ler_logs

LOG = """\
2026-03-02 08:00:00 [INFO] INICIO robo=r1 execucao=a1
2026-03-02 08:00:01 [INFO] fazendo login
2026-03-02 08:01:00 [INFO] SUCESSO robo=r1 execucao=a1 tentativas=1 duracao_s=60.0 linhas=10
2026-03-03 08:00:00 [INFO] INICIO robo=r1 execucao=b2
2026-03-03 08:00:30 [WARNING] RETENTATIVA robo=r1 execucao=b2 tentativa=1 etapa=login erro=x
2026-03-03 08:02:00 [INFO] SUCESSO robo=r1 execucao=b2 tentativas=2 duracao_s=120.0
2026-03-04 08:00:00 [INFO] INICIO robo=r1 execucao=c3
2026-03-04 08:03:00 [ERROR] FALHA robo=r1 execucao=c3 tentativas=2 duracao_s=180.0 etapa=DownloadNaoConcluido erro=y
2026-03-05 08:00:00 [INFO] INICIO robo=r1 execucao=d4
linha qualquer que não é marcador
2026-03-05 09:00:00 [INFO] SUCESSO robo=r1 execucao=zz tentativas=1 duracao_s=1.0
"""


class TestLerLogs(unittest.TestCase):
    def test_indicadores(self):
        ind = ler_logs.ler(LOG.splitlines())["r1"].indicadores()
        self.assertEqual(ind["periodo"], ("2026-03-02", "2026-03-05"))
        self.assertEqual((ind["inicios"], ind["sucesso"], ind["falha"], ind["interrompido"]), (4, 2, 1, 1))
        self.assertEqual(ind["sucesso_na_retentativa"], 1)
        self.assertEqual(ind["duracao_mediana_min"], 1.5)
        self.assertEqual(ind["duracao_p90_min"], 2.0)
        self.assertEqual(ind["dias_com_sucesso"], 2)
        self.assertEqual(ind["causas_de_falha"], {"DownloadNaoConcluido": 1})

    def test_percentil_posto_mais_proximo(self):
        self.assertEqual(ler_logs._percentil([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.9), 9)
        self.assertEqual(ler_logs._percentil([5], 0.9), 5)
        with self.assertRaises(ValueError):
            ler_logs._percentil([], 0.5)


if __name__ == "__main__":
    unittest.main()
