import unittest
from datetime import date

from rpa import datas


class TestPeriodos(unittest.TestCase):
    def test_mes_ate_hoje_no_meio_do_mes(self):
        self.assertEqual(datas.mes_ate_hoje(date(2026, 3, 17)), (date(2026, 3, 1), date(2026, 3, 17)))

    def test_mes_ate_hoje_no_dia_1(self):
        self.assertEqual(datas.mes_ate_hoje(date(2026, 3, 1)), (date(2026, 3, 1), date(2026, 3, 1)))

    def test_dia_anterior_atravessa_mes_e_ano(self):
        self.assertEqual(datas.dia_anterior(date(2026, 1, 1)), (date(2025, 12, 31), date(2025, 12, 31)))

    def test_periodo_desconhecido(self):
        with self.assertRaises(ValueError):
            datas.periodo("trimestre", date(2026, 1, 1))


class TestSegundas(unittest.TestCase):
    def test_limites_inclusivos(self):
        # 2026-01-05 e 2026-01-26 são segundas
        self.assertEqual(datas.segundas_entre(date(2026, 1, 5), date(2026, 1, 26)),
                         [date(2026, 1, 5), date(2026, 1, 12), date(2026, 1, 19), date(2026, 1, 26)])

    def test_comeca_no_meio_da_semana(self):
        self.assertEqual(datas.segundas_entre(date(2026, 1, 1), date(2026, 1, 12)),
                         [date(2026, 1, 5), date(2026, 1, 12)])

    def test_todas_sao_segunda(self):
        lista = datas.segundas_entre(date(2026, 1, 1), date(2026, 8, 31))
        self.assertEqual(len(lista), 35)
        self.assertTrue(all(d.weekday() == 0 for d in lista))

    def test_intervalo_sem_segunda_e_invertido(self):
        self.assertEqual(datas.segundas_entre(date(2026, 1, 6), date(2026, 1, 11)), [])
        self.assertEqual(datas.segundas_entre(date(2026, 2, 1), date(2026, 1, 1)), [])


if __name__ == "__main__":
    unittest.main()
