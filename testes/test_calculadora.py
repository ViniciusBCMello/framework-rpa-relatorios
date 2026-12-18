import copy
import json
import unittest
from pathlib import Path

from analise import calculadora_ganhos as calc

EVIDENCIA = {"robos": {
    "r1": {"periodo": ["2026-01-01", "2026-03-31"], "inicios": 100, "sucesso": 80, "falha": 5, "interrompido": 15},
}}
PREMISSAS = {
    "robos": {"r1": {"manual_min": {"conservador": 10, "medio": 20, "otimista": 30}, "supervisao_min": 1}},
    "construcao_horas": {"conservador": 40, "medio": 30, "otimista": 20},
}


class TestCalculadora(unittest.TestCase):
    def test_conta_conhecida(self):
        res = calc.calcular(EVIDENCIA, PREMISSAS)
        r = res["robos"]["r1"]
        self.assertEqual(r["meses"], round(90 / 30.44, 1))
        self.assertEqual(r["taxa_sucesso"], 0.8)
        # 80 sucessos × (20 − 1) min = 1520 min = 25,3 h no período
        self.assertEqual(r["cenarios"]["medio"]["horas_periodo"], 25.3)
        meses = 90 / 30.44
        self.assertEqual(res["total"]["medio"]["horas_mes"], round(80 * 19 / 60 / meses, 1))
        self.assertEqual(res["total"]["conservador"]["payback_meses"], round(40 / (80 * 9 / 60 / meses), 1))

    def test_supervisao_maior_que_manual_nao_gera_ganho_negativo(self):
        p = copy.deepcopy(PREMISSAS)
        p["robos"]["r1"]["supervisao_min"] = 50
        res = calc.calcular(EVIDENCIA, p)
        self.assertEqual(res["total"]["otimista"]["horas_mes"], 0)
        self.assertIsNone(res["total"]["otimista"]["payback_meses"])

    def test_conta_dias_com_sucesso_e_nao_execucoes(self):
        ev = copy.deepcopy(EVIDENCIA)
        ev["robos"]["r1"]["dias_com_sucesso"] = 60  # 80 sucessos em 60 dias
        res = calc.calcular(ev, PREMISSAS)
        self.assertEqual(res["robos"]["r1"]["entregas"], 60)
        self.assertEqual(res["robos"]["r1"]["cenarios"]["medio"]["horas_periodo"], 19.0)  # 60 × 19 min

    def test_premissa_nula_bloqueia(self):
        p = copy.deepcopy(PREMISSAS)
        p["robos"]["r1"]["manual_min"]["medio"] = None
        with self.assertRaisesRegex(calc.PremissaAusente, "robos.r1.manual_min.medio"):
            calc.calcular(EVIDENCIA, p)

    def test_arquivos_do_repositorio_sao_coerentes(self):
        pasta = Path(calc.__file__).parent
        ev = json.loads((pasta / "evidencia.json").read_text(encoding="utf-8"))
        pr = json.loads((pasta / "premissas.json").read_text(encoding="utf-8"))
        self.assertEqual(set(ev["robos"]), set(pr["robos"]))
        for nome, r in ev["robos"].items():
            with self.subTest(nome):
                self.assertEqual(r["sucesso"] + r["falha"] + r["interrompido"], r["inicios"])
                self.assertLessEqual(r["dias_com_sucesso"], r["sucesso"])


if __name__ == "__main__":
    unittest.main()
