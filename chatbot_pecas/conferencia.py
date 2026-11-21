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


def _substituir_termo(texto: str, termo: str, marcador: str) -> str:
    """Troca o termo (palavra inteira, sem diferenciar maiúsculas e acentos) pelo marcador."""
    alvo = normalizar(termo)
    if not alvo:
        return texto
    bases = "".join(_base(c) for c in texto)  # mesmo comprimento do texto original
    padrao = re.compile(rf"(?<![A-Z0-9]){re.escape(alvo).replace(r'\ ', r'\s+')}(?![A-Z0-9])")
    partes, inicio = [], 0
    for achado in padrao.finditer(bases):
        partes += [texto[inicio:achado.start()], marcador]
        inicio = achado.end()
    return "".join(partes) + texto[inicio:]


_SEQUENCIA_DIGITOS = re.compile(r"\+?\(?\d[\d\s().\-]{6,}\d")
# Padrões de dados pessoais, aplicados nesta ordem (o mais específico primeiro). Ano (4 dígitos), cilindrada (2.5),
# válvulas (16V) e códigos de motor não casam com nenhum deles.
_DADOS_PESSOAIS = (
    (re.compile(r"(?<![\d./])\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}(?![\d./])"), "[CNPJ]"),
    (re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+"), "[EMAIL]"),
    (re.compile(r"(?<![\d.])\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?![\d.])"), "[CPF]"),
    (re.compile(r"(?<![\d.])(?:\+?55[\s.\-]?)?(?:\(\d{2}\)|\d{2})[\s.\-]?9?\d{4}[\s.\-]?\d{4}(?![\d.])"), "[TELEFONE]"),
)


def mascarar(texto: str, nome: str | None, telefone: str | None) -> str:
    """Texto que vai à LLM: telefone e nome cadastrados (completo e em partes de 3 letras ou mais), CNPJ, e-mail,
    CPF e qualquer telefone viram marcadores. O TXT da sessão guarda o texto sem máscara."""
    if telefone:
        def troca(achado: re.Match[str]) -> str:
            digitos = re.sub(r"\D", "", achado.group(0))
            return "[TELEFONE]" if digitos.endswith(telefone) else achado.group(0)

        texto = _SEQUENCIA_DIGITOS.sub(troca, texto)
    for padrao, marcador in _DADOS_PESSOAIS:
        texto = padrao.sub(marcador, texto)
    if nome:
        texto = _substituir_termo(texto, nome, "[NOME]")
        for parte in normalizar(nome).split():
            if sum(c.isalpha() for c in parte) >= 3:
                texto = _substituir_termo(texto, parte, "[NOME]")
    return texto
