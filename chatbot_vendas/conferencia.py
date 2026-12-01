"""Conferência do que a LLM extrai e mascaramento de dados pessoais antes de chamar a LLM.

Um valor extraído só é usado se aparecer no texto do usuário (sem diferenciar maiúsculas, acentos, singular e
plural); assim a LLM não completa nem corrige nada. O ano precisa estar escrito com 4 algarismos (senão, M23).
"""

import re
import unicodedata
from typing import Literal

from chatbot_vendas.texto import normalizar

__all__ = ["aparece_no_texto", "classificar_ano", "mascarar", "normalizar", "singularizar", "trecho_no_texto"]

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


LIMITE_TRECHO = 60  # caracteres de um valor extraído que pode entrar numa resposta


def trecho_no_texto(valor: str, texto: str, limite: int = LIMITE_TRECHO) -> str | None:
    """O trecho do TEXTO DO USUÁRIO cujas palavras (normalizadas e no singular) são as do valor da LLM.

    Devolver o trecho do usuário, e não a string da LLM, impede que símbolos, homóglifos, emoji ou caracteres de
    controle gerados pela LLM cheguem à resposta. Trecho mais longo que `limite` é descartado.
    """
    procurado = [singularizar(t) for t in _tokens(valor)]
    if not procurado:
        return None
    bases = "".join(_base(c) for c in texto)  # mesmo comprimento do texto original
    palavras = [(singularizar(m.group(0)), m.start(), m.end()) for m in _TOKEN.finditer(bases)]
    tamanho = len(procurado)
    for i in range(len(palavras) - tamanho + 1):
        if [p[0] for p in palavras[i:i + tamanho]] == procurado:
            trecho = texto[palavras[i][1]:palavras[i + tamanho - 1][2]]
            return trecho if len(trecho) <= limite else None
    return None


def aparece_no_texto(valor: str, texto: str) -> bool:
    """As palavras do valor aparecem em sequência no texto (normalizadas e no singular)."""
    return trecho_no_texto(valor, texto) is not None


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
    """Letra-base em maiúscula, SEMPRE com 1 caractere (ex.: 'ß'.upper() é 'SS'): preserva as posições do texto."""
    decomposto = unicodedata.normalize("NFKD", caractere)
    maiuscula = (decomposto[0] if decomposto else caractere).upper()
    return maiuscula[0] if maiuscula else caractere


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
    (re.compile(r"(?<![\d.])\d{3}[.\s]?\d{3}[.\s]?\d{3}[-\s]?\d{2}(?![\d.])"), "[CPF]"),
    (re.compile(r"(?<![\d.])(?:\+?55[\s.\-]?)?(?:\(\d{2}\)|\d{2})[\s.\-]?(?:9[\s.\-]?)?\d{4}[\s.\-]?\d{4}(?![\d.])"),
     "[TELEFONE]"),
)


def mascarar(texto: str, nome: str | None, telefone: str | None) -> str:
    """Texto que vai à LLM: telefone e nome cadastrados (completo e o primeiro nome, com 3 letras ou mais), CNPJ, e-mail,
    CPF e telefones no formato brasileiro viram marcadores. O TXT da sessão guarda o texto sem máscara."""
    if telefone:
        def troca(achado: re.Match[str]) -> str:
            digitos = re.sub(r"\D", "", achado.group(0))
            cadastrado = digitos.endswith(telefone) or (len(digitos) >= 8 and telefone.endswith(digitos))  # sem DDD
            return "[TELEFONE]" if cadastrado else achado.group(0)

        texto = _SEQUENCIA_DIGITOS.sub(troca, texto)
    for padrao, marcador in _DADOS_PESSOAIS:
        texto = padrao.sub(marcador, texto)
    if nome:
        texto = _substituir_termo(texto, nome, "[NOME]")
        # só o primeiro nome (decisão do usuário): o sobrenome sozinho pode ser nome de peça (ex.: Correia)
        partes = re.findall(r"[A-Z]+", normalizar(nome))  # só letras (sem vírgula, ponto...)
        if partes and len(partes[0]) >= 3:
            texto = _substituir_termo(texto, partes[0], "[NOME]")
    return texto
