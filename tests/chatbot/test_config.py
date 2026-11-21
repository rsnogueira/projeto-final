"""Configuração do chatbot: variáveis de ambiente, padrões e chave fora do repr."""

from pathlib import Path

import pytest

from chatbot_pecas.config import RAIZ_PROJETO, carregar_configuracao
from chatbot_pecas.erros import ConfiguracaoInvalida


def test_chave_obrigatoria():
    with pytest.raises(ConfiguracaoInvalida, match="GEMINI_API_KEY") as erro:
        carregar_configuracao({})
    assert "Read-Host" in str(erro.value)  # nunca sugerir a chave escrita no comando (vai para o histórico)
    with pytest.raises(ConfiguracaoInvalida, match="GEMINI_API_KEY"):
        carregar_configuracao({"GEMINI_API_KEY": "   "})


def test_padroes():
    cfg = carregar_configuracao({"GEMINI_API_KEY": "segredo"})
    assert cfg.chave_llm == "segredo"
    assert cfg.modelo == "gemini-3.5-flash-lite"
    assert cfg.url_api == "http://127.0.0.1:8000"
    assert cfg.pasta_saida == RAIZ_PROJETO / "saidas" / "chat"


def test_valores_do_ambiente(tmp_path: Path):
    cfg = carregar_configuracao({
        "GEMINI_API_KEY": "segredo", "CHATBOT_MODELO": "outro-modelo",
        "ORCAMENTO_API_URL": "http://127.0.0.1:9000", "CHATBOT_SAIDA": str(tmp_path),
    })
    assert (cfg.modelo, cfg.url_api, cfg.pasta_saida) == ("outro-modelo", "http://127.0.0.1:9000", tmp_path)


def test_saida_relativa_resolvida_contra_a_raiz():
    cfg = carregar_configuracao({"GEMINI_API_KEY": "segredo", "CHATBOT_SAIDA": "saidas/outra"})
    assert cfg.pasta_saida == RAIZ_PROJETO / "saidas" / "outra"


@pytest.mark.parametrize("url", ["file:///C:/Windows/win.ini", "ftp://127.0.0.1/x", "http://", "127.0.0.1:8000"])
def test_url_da_api_invalida_recusada(url):
    with pytest.raises(ConfiguracaoInvalida, match="ORCAMENTO_API_URL"):
        carregar_configuracao({"GEMINI_API_KEY": "segredo", "ORCAMENTO_API_URL": url})


def test_esquema_sem_diferenciar_maiusculas():
    cfg = carregar_configuracao({"GEMINI_API_KEY": "segredo", "ORCAMENTO_API_URL": "HTTP://127.0.0.1:8000"})
    assert cfg.url_api == "HTTP://127.0.0.1:8000"
    assert carregar_configuracao({"GEMINI_API_KEY": "s", "ORCAMENTO_API_URL": "https://api.local"}).url_api == (
        "https://api.local")


def test_repr_sem_chave():
    assert "segredo" not in repr(carregar_configuracao({"GEMINI_API_KEY": "segredo"}))
