"""Conferência do que a LLM extrai e mascaramento de dados pessoais antes de chamar a LLM.

Um valor extraído só é usado se aparecer no texto do usuário (sem diferenciar maiúsculas, acentos, singular e
plural); assim a LLM não completa nem corrige nada. O ano precisa estar escrito com 4 algarismos (senão, M23).
"""

import re
import unicodedata
from typing import Literal

from chatbot_pecas.texto import normalizar

__all__ = ["aparece_no_texto", "classificar_ano", "mascarar", "normalizar", "singularizar"]

_TOKEN = re.compile(r"[A-Z0-9]+(?:[.,][0-9]+)*")
_REGRAS_PLURAL = (("OES", "AO"), ("AES", "AO"), ("EIS", "EL"), ("AIS", "AL"), ("OIS", "OL"),
                  ("RES", "R"), ("ZES", "Z"), ("SES", "S"))


def singularizar(palavra: str) -> str:
    """Singular aproximado de uma palavra já normalizada (aplicado aos dois lados da comparação)."""
    for sufixo, troca in _REGRAS_PLURAL:
        if palavra.endswith(sufixo) and len(palavra) > len(sufixo) + 1:
            return palavra[: -len(sufixo)] + troca
    if palavra.endswith("S") and len(palavra) > 2 and not palavra[-2].isdigit():
        return palavra[:-1]
    return palavra


def _tokens(texto: str) -> list[str]:
    return _TOKEN.findall(normalizar(texto))


def aparece_no_texto(valor: str, texto: str) -> bool:
    """As palavras do valor aparecem em sequência no texto (normalizadas e no singular)."""
    procurado = [singularizar(t) for t in _tokens(valor)]
    palavras = [singularizar(t) for t in _tokens(texto)]
    if not procurado:
        return False
    tamanho = len(procurado)
    return any(palavras[i:i + tamanho] == procurado for i in range(len(palavras) - tamanho + 1))


def classificar_ano(ano: str | None, texto: str) -> tuple[Literal["ok", "algarismos", "ausente"], int | None]:
    """ok: 4 algarismos escritos no texto; algarismos: escrito com outra quantidade (M23); ausente: o resto (M6)."""
    if not ano or not ano.strip().isdigit():
        return "ausente", None
    ano = ano.strip()
    if ano not in _tokens(texto):
        return "ausente", None
    if len(ano) == 4:
        return "ok", int(ano)
    return "algarismos", None


def _base(caractere: str) -> str:
    decomposto = unicodedata.normalize("NFKD", caractere)
    return (decomposto[0] if decomposto else caractere).upper()


def _substituir_nome(texto: str, nome: str) -> str:
    alvo = normalizar(nome)
    if not alvo:
        return texto
    bases = "".join(_base(c) for c in texto)  # mesmo comprimento do texto original
    padrao = re.compile(rf"(?<![A-Z0-9]){re.escape(alvo).replace(r'\ ', r'\s+')}(?![A-Z0-9])")
    partes, inicio = [], 0
    for achado in padrao.finditer(bases):
        partes += [texto[inicio:achado.start()], "[NOME]"]
        inicio = achado.end()
    return "".join(partes) + texto[inicio:]


_SEQUENCIA_DIGITOS = re.compile(r"\+?\(?\d[\d\s().\-]{6,}\d")


def mascarar(texto: str, nome: str | None, telefone: str | None) -> str:
    """Troca o nome e o telefone já coletados por [NOME] e [TELEFONE]; outras sequências de dígitos ficam."""
    if telefone:
        def troca(achado: re.Match[str]) -> str:
            digitos = re.sub(r"\D", "", achado.group(0))
            return "[TELEFONE]" if digitos.endswith(telefone) else achado.group(0)

        texto = _SEQUENCIA_DIGITOS.sub(troca, texto)
    if nome:
        texto = _substituir_nome(texto, nome)
    return texto
