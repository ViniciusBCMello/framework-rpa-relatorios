"""Login e ações de tela declaradas no JSON do robô.

Seletores são CSS estáveis (id, data-*), nunca XPath absoluto: um XPath como
/html/body/div[3]/div[5]/... quebra na primeira mudança de layout do portal.
Toda ação confere o próprio resultado (data no campo, itens no filtro) em vez
de supor que o clique funcionou.
"""
from __future__ import annotations

import logging
from datetime import date

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from . import datas


class FalhaDeEtapa(Exception):
    def __init__(self, etapa: str, detalhe: str):
        super().__init__(f"{etapa}: {detalhe}")
        self.etapa = etapa


def _espera(nav, timeout: float) -> WebDriverWait:
    return WebDriverWait(nav, timeout)


def _clicavel(nav, seletor: str, timeout: float):
    return _espera(nav, timeout).until(EC.element_to_be_clickable((By.CSS_SELECTOR, seletor)))


def entrar(nav, cfg_login: dict, timeout: float, log: logging.Logger) -> None:
    """Faz login só se o formulário aparecer; com sessão válida, segue direto.

    Espera o que vier primeiro: o campo de usuário ou o sinal de página logada.
    Assim uma sessão já aberta não custa o timeout inteiro esperando um campo
    que nunca vai aparecer.
    """
    campo_usuario = cfg_login["campo_usuario"]
    sinal = cfg_login["sinal_logado"]
    try:
        _espera(nav, timeout).until(
            lambda d: d.find_elements(By.CSS_SELECTOR, campo_usuario) or d.find_elements(By.CSS_SELECTOR, sinal))
    except TimeoutException:
        raise FalhaDeEtapa("login", "nem formulário de login nem página logada apareceram") from None
    if not nav.find_elements(By.CSS_SELECTOR, campo_usuario):
        log.info("sessão já autenticada")
        return
    log.info("fazendo login")
    _clicavel(nav, campo_usuario, timeout).send_keys(cfg_login["usuario"])
    nav.find_element(By.CSS_SELECTOR, cfg_login["campo_senha"]).send_keys(cfg_login["senha"])
    nav.find_element(By.CSS_SELECTOR, cfg_login["botao"]).click()
    try:
        _espera(nav, timeout).until(EC.presence_of_element_located((By.CSS_SELECTOR, sinal)))
    except TimeoutException:
        raise FalhaDeEtapa("login", "credencial recusada ou portal não respondeu") from None


def _escolher_data(nav, seletor_campo: str, alvo: date, timeout: float) -> None:
    _clicavel(nav, seletor_campo, timeout).click()
    iso = alvo.isoformat()
    # o calendário marca cada dia com data-date completo: nada de confundir
    # o "1" deste mês com o "1" do mês seguinte exibido na mesma grade
    _clicavel(nav, f"td[data-date='{iso}']", timeout).click()
    valor = nav.find_element(By.CSS_SELECTOR, seletor_campo).get_attribute("value")
    if valor != iso:
        raise FalhaDeEtapa("periodo", f"campo {seletor_campo} ficou com {valor!r}, esperado {iso!r}")


def _itens_selecionados(nav, seletor: str) -> list[str]:
    return [c.get_attribute("data-valor") for c in nav.find_elements(By.CSS_SELECTOR, f"{seletor} .ms-chip")]


def executar(nav, passo: dict, contexto: dict, timeout: float, log: logging.Logger) -> None:
    acao = passo["acao"]
    if acao in ("clicar", "baixar"):
        _clicavel(nav, passo["seletor"], timeout).click()
    elif acao == "digitar":
        campo = _clicavel(nav, passo["seletor"], timeout)
        campo.clear()
        campo.send_keys(passo["texto"].format(**contexto))
    elif acao == "periodo":
        inicio, fim = datas.periodo(passo["periodo"], contexto["hoje"])
        _escolher_data(nav, passo["inicio"], inicio, timeout)
        _escolher_data(nav, passo["fim"], fim, timeout)
        log.info("período %s a %s", inicio.isoformat(), fim.isoformat())
    elif acao == "multiselecao":
        busca = _clicavel(nav, f"{passo['seletor']} input.ms-busca", timeout)
        for valor in passo["valores"]:
            if valor not in _itens_selecionados(nav, passo["seletor"]):
                busca.send_keys(valor, Keys.ENTER)
        faltando = set(passo["valores"]) - set(_itens_selecionados(nav, passo["seletor"]))
        if faltando:
            raise FalhaDeEtapa("multiselecao", f"não entraram no filtro: {sorted(faltando)}")
        log.info("filtro %s: %d itens", passo["seletor"], len(passo["valores"]))
    elif acao == "remover_selecao":
        if passo.get("selecionar_todos"):
            _clicavel(nav, f"{passo['seletor']} .ms-todos", timeout).click()
        for valor in passo["valores"]:
            for botao in nav.find_elements(By.CSS_SELECTOR,
                                           f"{passo['seletor']} .ms-chip[data-valor='{valor}'] .ms-remover"):
                botao.click()
        sobrou = set(passo["valores"]) & set(_itens_selecionados(nav, passo["seletor"]))
        if sobrou:
            raise FalhaDeEtapa("remover_selecao", f"continuam no filtro: {sorted(sobrou)}")
        log.info("filtro %s: %d itens após remoção", passo["seletor"],
                 len(_itens_selecionados(nav, passo["seletor"])))
    else:  # validado no carregamento; só chega aqui se o JSON mudou em memória
        raise FalhaDeEtapa(acao, "ação desconhecida")
