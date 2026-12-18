import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from portal_ficticio import smtp_ficticio
from rpa import email_relatorio

CFG = {
    "remetente": "Relatorios <relatorios@exemplo.invalid>",
    "destinatarios": "a@exemplo.invalid; b@exemplo.invalid, ",
    "assunto": "Relatório X - {data} - {hora}h",
    "corpo": "Parcial até {hora_anterior}h.",
}


class TestEmail(unittest.TestCase):
    def setUp(self):
        self.pdf = Path(tempfile.mkdtemp()) / "relatorio.pdf"
        self.pdf.write_bytes(b"%PDF-1.4 teste")

    def test_montar(self):
        msg, dest = email_relatorio.montar(CFG, [self.pdf], datetime(2026, 3, 2, 9, 5))
        self.assertEqual(dest, ["a@exemplo.invalid", "b@exemplo.invalid"])
        self.assertEqual(msg["Subject"], "Relatório X - 02/03/2026 - 09h")
        self.assertIn("até 08h", msg.get_body().get_content())
        anexos = list(msg.iter_attachments())
        self.assertEqual(anexos[0].get_filename(), "relatorio.pdf")
        self.assertEqual(anexos[0].get_content_type(), "application/pdf")

    def test_sem_destinatario(self):
        with self.assertRaises(ValueError):
            email_relatorio.montar(dict(CFG, destinatarios=" , "), [], datetime(2026, 1, 1))

    def test_enviar_para_smtp_local(self):
        servidor = smtp_ficticio.iniciar()
        try:
            msg, dest = email_relatorio.montar(CFG, [self.pdf], datetime(2026, 3, 2, 9, 5))
            email_relatorio.enviar(msg, dest, {"SMTP_HOST": "127.0.0.1", "SMTP_PORTA": str(servidor.porta),
                                               "SMTP_STARTTLS": "0", "SMTP_USUARIO": "conta_demo",
                                               "SMTP_SENHA": "senha_demo"})
        finally:
            servidor.shutdown()
            servidor.server_close()
        self.assertEqual(len(servidor.recebidas), 1)
        recebida = servidor.recebidas[0]
        self.assertTrue(recebida.autenticado)
        self.assertEqual(recebida.destinatarios, dest)
        anexo = next(recebida.mensagem.iter_attachments())
        self.assertEqual(anexo.get_content(), b"%PDF-1.4 teste")


if __name__ == "__main__":
    unittest.main()
