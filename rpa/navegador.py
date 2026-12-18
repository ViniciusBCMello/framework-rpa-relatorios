"""Criação do Chrome com pasta de download própria por execução."""
from __future__ import annotations

import os
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service


def criar(pasta_download: Path, headless: bool | None = None):
    """Chrome configurado só por variáveis de ambiente.

    CHROME_PERFIL       perfil persistente (mantém sessão de SSO entre execuções)
    CHROME_HEADLESS     1 = sem janela (padrão 1)
    CHROME_BINARY       executável do Chrome/Chromium, se não for o padrão
    CHROMEDRIVER_PATH   chromedriver fixo; sem ele, o Selenium Manager resolve
    CHROME_NO_SANDBOX   1 em contêiner/sandbox
    """
    opcoes = Options()
    if headless is None:
        headless = os.environ.get("CHROME_HEADLESS", "1") == "1"
    if headless:
        opcoes.add_argument("--headless=new")
    opcoes.add_argument("--window-size=1600,1000")
    if perfil := os.environ.get("CHROME_PERFIL"):
        opcoes.add_argument(f"--user-data-dir={perfil}")
    if binario := os.environ.get("CHROME_BINARY"):
        opcoes.binary_location = binario
    if os.environ.get("CHROME_NO_SANDBOX") == "1":
        opcoes.add_argument("--no-sandbox")
        opcoes.add_argument("--disable-dev-shm-usage")
    opcoes.add_experimental_option("prefs", {
        "download.default_directory": str(pasta_download.resolve()),
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "plugins.always_open_pdf_externally": True,  # PDF baixa em vez de abrir no visualizador
    })
    servico = Service(os.environ["CHROMEDRIVER_PATH"]) if os.environ.get("CHROMEDRIVER_PATH") else None
    return webdriver.Chrome(options=opcoes, service=servico)
