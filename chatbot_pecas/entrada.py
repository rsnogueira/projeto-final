"""Limpeza da entrada do usuário (skill: "Entrada do usuário"), antes de gravar no TXT e de processar.

Remove caracteres de controle (categoria Unicode Cc, ex.: escape ANSI) e invisíveis de formatação (Cf, ex.: BOM,
espaço de largura zero, inversão de direção do texto), que poderiam alterar o terminal ou esconder conteúdo.
"""

import unicodedata


def limpar_entrada(texto: str) -> str:
    """Texto sem caracteres Cc e Cf; tabulação vira espaço; sem espaços nas pontas."""
    texto = texto.replace("\t", " ")
    return "".join(c for c in texto if unicodedata.category(c) not in ("Cc", "Cf")).strip()


def limpar_saida(texto: str) -> str:
    """Defesa em profundidade para tudo o que o chatbot envia: mantém só a quebra de linha das listas e remove
    controle (Cc), formatação invisível (Cf) e separadores de linha e parágrafo (Zl, Zp)."""
    return "".join(c for c in texto if c == "\n" or unicodedata.category(c) not in ("Cc", "Cf", "Zl", "Zp"))
