"""Terminal do chatbot: partida (chave e API), laço até 'sair', EOF ou Ctrl+C, e o TXT da sessão."""

import sys

import pytest
from apoio_chatbot import IDENTIFICACAO, InterpretadorFalso, interp, veic

from chatbot_vendas.__main__ import main

CHAVE = "chave-secreta-teste"
SENTRA = "Quero o preço das válvulas do motor do Sentra 2016."
FRONTIER = "bronzina do Frontier 2008"
ROTEIRO = {
    SENTRA: interp(veiculos=[veic("Sentra", "2016", pecas=["válvulas"])]),
    FRONTIER: interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])]),
}


def _entrada(*linhas, interromper: bool = False):
    restantes = list(linhas)

    def entrada(prompt: str) -> str:
        if restantes:
            return restantes.pop(0)
        raise KeyboardInterrupt if interromper else EOFError

    return entrada


def _ambiente(tmp_path) -> dict[str, str]:
    return {"GEMINI_API_KEY": CHAVE, "CHATBOT_SAIDA": str(tmp_path / "chat")}


def _txt(tmp_path) -> str:
    (arquivo,) = (tmp_path / "chat").glob("*_chat_*.txt")
    return arquivo.read_text(encoding="utf-8-sig")


def test_sem_chave_retorna_1():
    saidas: list[str] = []
    assert main(ambiente={}, saida=saidas.append, entrada=_entrada()) == 1
    assert "GEMINI_API_KEY" in saidas[0]


def test_sem_ambiente_explicito_le_o_env(tmp_path, monkeypatch, transporte_falho):
    """Chamado como `python -m chatbot_vendas`: a chave vem do .env quando a sessão não a define."""
    from chatbot_vendas import config

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    arquivo = tmp_path / ".env"
    arquivo.write_text(f"GEMINI_API_KEY={CHAVE}\n", encoding="utf-8")
    monkeypatch.setattr(config, "ARQUIVO_ENV", arquivo)
    saidas: list[str] = []
    assert main(saida=saidas.append, entrada=_entrada(), transporte=transporte_falho,
                interpretador=InterpretadorFalso({})) == 1
    assert "A API não respondeu" in saidas[0]  # passou da chave: ela veio do .env


def test_api_fora_retorna_1(tmp_path, transporte_falho):
    saidas: list[str] = []
    assert main(ambiente=_ambiente(tmp_path), saida=saidas.append, entrada=_entrada(),
                transporte=transporte_falho, interpretador=InterpretadorFalso({})) == 1
    assert "A API não respondeu em http://127.0.0.1:8000" in saidas[0]
    assert "catalogo_pecas servidor" in saidas[0]
    assert not (tmp_path / "chat").exists()


@pytest.mark.base_real
def test_sessao_curta_grava_txt(tmp_path, transporte_api):
    saidas: list[str] = []
    codigo = main(ambiente=_ambiente(tmp_path), saida=saidas.append,
                  entrada=_entrada(IDENTIFICACAO, SENTRA, "sair"), transporte=transporte_api,
                  interpretador=InterpretadorFalso(ROTEIRO))
    assert codigo == 0
    assert saidas[:2] == ["Chatbot: Olá! Sou o assistente virtual de peças de motor automotivo.",
                          "Chatbot: Para começar, por favor, informe seu nome e telefone."]
    assert "Chatbot: Veículo encontrado com sucesso: NISSAN SENTRA, 2016, motor CVVTCS 2.0 L 16V DOHC L4, FLEX." in saidas
    assert saidas[-1].startswith("Sessão gravada em ") and saidas[-1].endswith("_chat_1.txt")
    txt = _txt(tmp_path)
    assert f"Usuário: {SENTRA}" in txt and "Usuário: sair" not in txt
    assert "[PEÇA NÃO ENCONTRADA] válvulas: NISSAN SENTRA, 2016, motor CVVTCS 2.0 L 16V DOHC L4, FLEX" in txt


@pytest.mark.base_real
def test_ctrl_c_grava_pendencias(tmp_path, transporte_api):
    codigo = main(ambiente=_ambiente(tmp_path), saida=lambda texto: None,
                  entrada=_entrada(IDENTIFICACAO, SENTRA, interromper=True), transporte=transporte_api,
                  interpretador=InterpretadorFalso(ROTEIRO))
    assert codigo == 0
    txt = _txt(tmp_path)
    assert "[PEÇA NÃO ENCONTRADA] válvulas" in txt.split("=== Pendências da sessão ===\n", 1)[1]


@pytest.mark.base_real
def test_encerrar_com_lista_pendente(tmp_path, transporte_api):
    main(ambiente=_ambiente(tmp_path), saida=lambda texto: None, entrada=_entrada(IDENTIFICACAO, FRONTIER, "SAIR"),
         transporte=transporte_api, interpretador=InterpretadorFalso(ROTEIRO))
    pendencias = _txt(tmp_path).split("=== Pendências da sessão ===", 1)[1]
    assert any(l.startswith("[AMBIGUIDADE]") and "não resolvida" in l for l in pendencias.splitlines())


@pytest.mark.base_real
def test_chave_nunca_no_txt(tmp_path, transporte_api):
    saidas: list[str] = []
    main(ambiente=_ambiente(tmp_path), saida=saidas.append, entrada=_entrada(IDENTIFICACAO, SENTRA, "sair"),
         transporte=transporte_api, interpretador=InterpretadorFalso(ROTEIRO))
    assert CHAVE not in _txt(tmp_path)
    assert not any(CHAVE in s for s in saidas)


@pytest.mark.base_real
def test_bom_da_entrada_removido(tmp_path, transporte_api):
    """PowerShell, ao enviar texto por pipe a um programa, prefixa a 1ª linha com BOM (U+FEFF)."""
    main(ambiente=_ambiente(tmp_path), saida=lambda texto: None, entrada=_entrada(f"﻿{IDENTIFICACAO}", "sair"),
         transporte=transporte_api, interpretador=InterpretadorFalso({}))
    txt = _txt(tmp_path)
    assert "﻿" not in txt
    assert f"Usuário: {IDENTIFICACAO}" in txt


@pytest.mark.base_real
def test_sair_com_bom_encerra(tmp_path, transporte_api):
    interpretador = InterpretadorFalso({})
    assert main(ambiente=_ambiente(tmp_path), saida=lambda texto: None, entrada=_entrada(IDENTIFICACAO, "﻿sair"),
                transporte=transporte_api, interpretador=interpretador) == 0
    assert interpretador.chamadas == []
    assert "Usuário: sair" not in _txt(tmp_path)


def test_main_reconfigura_utf8(monkeypatch):
    class Fluxo:
        def __init__(self):
            self.chamadas = []

        def reconfigure(self, **kwargs):
            self.chamadas.append(kwargs)

    saida_padrao, entrada_padrao = Fluxo(), Fluxo()
    monkeypatch.setattr(sys, "stdout", saida_padrao)
    monkeypatch.setattr(sys, "stdin", entrada_padrao)
    main(ambiente={}, saida=lambda texto: None, entrada=_entrada())
    assert {"encoding": "utf-8"} in saida_padrao.chamadas
    assert {"encoding": "utf-8"} in entrada_padrao.chamadas
