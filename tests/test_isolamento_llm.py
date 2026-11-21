"""Regras do CLAUDE.md: a API não usa LLM e o chatbot não acessa a base por fora da API."""

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _modulos_importados(pasta: str) -> dict[str, set[str]]:
    resultado: dict[str, set[str]] = {}
    for arquivo in (RAIZ / pasta).rglob("*.py"):
        modulos: set[str] = set()
        for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
            if isinstance(no, ast.Import):
                modulos.update(alias.name for alias in no.names)
            elif isinstance(no, ast.ImportFrom) and no.module and no.level == 0:
                modulos.add(no.module)
        resultado[str(arquivo.relative_to(RAIZ))] = modulos
    return resultado


def test_api_nao_importa_sdk_de_llm():
    proibidos = {
        arquivo: sorted(m for m in mods if m.split(".")[0] in {"google", "openai", "anthropic"})
        for arquivo, mods in _modulos_importados("orcamento_pecas").items()
    }
    assert not {a: m for a, m in proibidos.items() if m}


def test_chatbot_nao_importa_a_api_nem_sqlite():
    proibidos = {
        arquivo: sorted(m for m in mods if m.split(".")[0] in {"orcamento_pecas", "sqlite3"})
        for arquivo, mods in _modulos_importados("chatbot_pecas").items()
    }
    assert not {a: m for a, m in proibidos.items() if m}
