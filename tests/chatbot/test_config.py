"""Configuração do chatbot: variáveis de ambiente, padrões e chave fora do repr."""

import os
from pathlib import Path

import pytest

from chatbot_vendas import config
from chatbot_vendas.config import RAIZ_PROJETO, carregar_configuracao, ler_ambiente
from chatbot_vendas.erros import ConfiguracaoInvalida


def test_chave_obrigatoria():
    with pytest.raises(ConfiguracaoInvalida, match="GEMINI_API_KEY") as erro:
        carregar_configuracao({})
    assert "Read-Host" in str(erro.value)  # nunca sugerir a chave escrita no comando (vai para o histórico)
    assert ".env" in str(erro.value)  # a outra forma de informar a chave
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
        "CATALOGO_API_URL": "http://127.0.0.1:9000", "CHATBOT_SAIDA": str(tmp_path),
    })
    assert (cfg.modelo, cfg.url_api, cfg.pasta_saida) == ("outro-modelo", "http://127.0.0.1:9000", tmp_path)


def test_saida_relativa_resolvida_contra_a_raiz():
    cfg = carregar_configuracao({"GEMINI_API_KEY": "segredo", "CHATBOT_SAIDA": "saidas/outra"})
    assert cfg.pasta_saida == RAIZ_PROJETO / "saidas" / "outra"


@pytest.mark.parametrize("url", ["file:///C:/Windows/win.ini", "ftp://127.0.0.1/x", "http://", "127.0.0.1:8000"])
def test_url_da_api_invalida_recusada(url):
    with pytest.raises(ConfiguracaoInvalida, match="CATALOGO_API_URL"):
        carregar_configuracao({"GEMINI_API_KEY": "segredo", "CATALOGO_API_URL": url})


def test_esquema_sem_diferenciar_maiusculas():
    cfg = carregar_configuracao({"GEMINI_API_KEY": "segredo", "CATALOGO_API_URL": "HTTP://127.0.0.1:8000"})
    assert cfg.url_api == "HTTP://127.0.0.1:8000"
    assert carregar_configuracao({"GEMINI_API_KEY": "s", "CATALOGO_API_URL": "https://api.local"}).url_api == (
        "https://api.local")


def test_repr_sem_chave():
    assert "segredo" not in repr(carregar_configuracao({"GEMINI_API_KEY": "segredo"}))


# --- arquivo .env ---------------------------------------------------------------------------------------------------

def _env(tmp_path: Path, conteudo: str) -> Path:
    arquivo = tmp_path / ".env"
    arquivo.write_text(conteudo, encoding="utf-8")
    return arquivo


def test_env_padrao_na_raiz_do_projeto():
    assert config.ARQUIVO_ENV == RAIZ_PROJETO / ".env"


def test_chave_lida_do_env(tmp_path: Path):
    ambiente = ler_ambiente({}, _env(tmp_path, "GEMINI_API_KEY=do-arquivo\n"))
    assert carregar_configuracao(ambiente).chave_llm == "do-arquivo"


def test_sem_env_vale_a_variavel_de_ambiente(tmp_path: Path):
    ambiente = ler_ambiente({"GEMINI_API_KEY": "da-sessao"}, tmp_path / "nao_existe.env")
    assert carregar_configuracao(ambiente).chave_llm == "da-sessao"


def test_sem_env_e_sem_variavel_a_chave_continua_obrigatoria(tmp_path: Path):
    with pytest.raises(ConfiguracaoInvalida, match="GEMINI_API_KEY"):
        carregar_configuracao(ler_ambiente({}, tmp_path / "nao_existe.env"))


def test_variavel_de_ambiente_prevalece_sobre_o_env(tmp_path: Path):
    ambiente = ler_ambiente({"GEMINI_API_KEY": "da-sessao"}, _env(tmp_path, "GEMINI_API_KEY=do-arquivo\n"))
    assert carregar_configuracao(ambiente).chave_llm == "da-sessao"


def test_variavel_de_ambiente_em_branco_nao_esconde_o_env(tmp_path: Path):
    ambiente = ler_ambiente({"GEMINI_API_KEY": "  "}, _env(tmp_path, "GEMINI_API_KEY=do-arquivo\n"))
    assert carregar_configuracao(ambiente).chave_llm == "do-arquivo"


def test_chave_em_branco_no_env_continua_obrigatoria(tmp_path: Path):
    with pytest.raises(ConfiguracaoInvalida, match="GEMINI_API_KEY"):
        carregar_configuracao(ler_ambiente({}, _env(tmp_path, "GEMINI_API_KEY=\n")))


def test_env_define_as_demais_variaveis_do_chatbot(tmp_path: Path):
    arquivo = _env(tmp_path, (
        "# comentário\n"
        'GEMINI_API_KEY="com aspas"\n'
        "CHATBOT_MODELO=modelo-do-arquivo\n"
        "CATALOGO_API_URL=http://127.0.0.1:9000\n"
        f"CHATBOT_SAIDA={tmp_path.as_posix()}\n"
    ))
    cfg = carregar_configuracao(ler_ambiente({}, arquivo))
    assert (cfg.chave_llm, cfg.modelo, cfg.url_api, cfg.pasta_saida) == (
        "com aspas", "modelo-do-arquivo", "http://127.0.0.1:9000", tmp_path)


def test_env_nao_traz_variaveis_alheias_ao_chatbot(tmp_path: Path):
    ambiente = ler_ambiente({}, _env(tmp_path, "GEMINI_API_KEY=x\nOUTRA_VARIAVEL=y\n"))
    assert "OUTRA_VARIAVEL" not in ambiente


def test_ler_ambiente_nao_altera_a_sessao(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    ler_ambiente(os.environ, _env(tmp_path, "GEMINI_API_KEY=do-arquivo\n"))
    assert "GEMINI_API_KEY" not in os.environ


def test_ler_ambiente_usa_o_env_padrao(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(config, "ARQUIVO_ENV", _env(tmp_path, "GEMINI_API_KEY=do-padrao\n"))
    assert ler_ambiente({})["GEMINI_API_KEY"] == "do-padrao"
