"""Remetente único de relatório por e-mail.

Substitui vários scripts quase iguais (um por relatório) por um só, guiado
pela seção `entrega` do JSON. Servidor, usuário, senha e destinatários vêm do
ambiente; nenhum deles fica no código ou no JSON.
"""
from __future__ import annotations

import mimetypes
import os
import smtplib
from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path


def _destinatarios(texto: str) -> list[str]:
    lista = [e.strip() for e in texto.replace(";", ",").split(",") if e.strip()]
    if not lista:
        raise ValueError("lista de destinatários vazia")
    return lista


def montar(cfg: dict, anexos: list[Path], agora: datetime) -> tuple[EmailMessage, list[str]]:
    campos = {
        "data": agora.strftime("%d/%m/%Y"),
        "hora": agora.strftime("%H"),
        "hora_anterior": (agora - timedelta(hours=1)).strftime("%H"),
    }
    destinatarios = _destinatarios(cfg["destinatarios"])
    msg = EmailMessage()
    msg["From"] = cfg["remetente"]
    msg["To"] = ", ".join(destinatarios)
    msg["Subject"] = cfg["assunto"].format(**campos)
    msg.set_content(cfg["corpo"].format(**campos))
    for anexo in anexos:
        tipo, _ = mimetypes.guess_type(anexo.name)
        principal, sub = (tipo or "application/octet-stream").split("/", 1)
        msg.add_attachment(anexo.read_bytes(), maintype=principal, subtype=sub, filename=anexo.name)
    return msg, destinatarios


def enviar(msg: EmailMessage, destinatarios: list[str], ambiente: dict[str, str] | None = None) -> None:
    """SMTP_HOST, SMTP_PORTA, SMTP_USUARIO, SMTP_SENHA, SMTP_STARTTLS (1/0)."""
    amb = dict(os.environ) if ambiente is None else ambiente
    with smtplib.SMTP(amb["SMTP_HOST"], int(amb.get("SMTP_PORTA", "587")), timeout=30) as smtp:
        if amb.get("SMTP_STARTTLS", "1") == "1":
            smtp.starttls()
        if amb.get("SMTP_USUARIO"):
            smtp.login(amb["SMTP_USUARIO"], amb["SMTP_SENHA"])
        smtp.send_message(msg, to_addrs=destinatarios)
