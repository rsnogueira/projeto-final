"""Identificação do usuário (etapa 1 da skill), tratada só pelo código: nome e telefone nunca vão para a LLM."""

import re
from dataclasses import dataclass

_TELEFONE = re.compile(r"\+?\(?\d[\d\s().\-]*\d|\d")
_APRESENTACAO = re.compile(r"\b(?:meu\s+nome\s+[eé]|me\s+chamo|sou\s+[oa]|sou)\s+", re.IGNORECASE)
_FIM_DO_NOME = re.compile(r"[^\w\s'’\-]|\d|_")  # pontuação ou algarismo encerram o nome
_CONECTIVOS = {"e", "E"}
MAXIMO_PALAVRAS_NOME = 5


@dataclass(frozen=True)
class Identificacao:
    nome: str | None
    telefone: str | None
    telefone_invalido: bool


def _extrair_nome(texto: str) -> str | None:
    """Só letras (com apóstrofo e hífen), logo depois de uma apresentação ("sou a", "meu nome é"...) ou no início,
    até a primeira pontuação, algarismo ou conectivo "e"; no máximo 5 palavras. O resto da mensagem não vira nome."""
    apresentacao = _APRESENTACAO.search(texto)
    resto = texto[apresentacao.end():] if apresentacao else texto
    trecho = _FIM_DO_NOME.split(resto, maxsplit=1)[0]
    palavras: list[str] = []
    for palavra in trecho.split():
        if palavra in _CONECTIVOS:
            break
        palavras.append(palavra)
    return " ".join(palavras[:MAXIMO_PALAVRAS_NOME]) or None


def extrair_identificacao(texto: str) -> Identificacao:
    """Telefone: 10 ou 11 dígitos (DDD e número). Nome: ver _extrair_nome."""
    candidatos = [(achado, re.sub(r"\D", "", achado.group(0))) for achado in _TELEFONE.finditer(texto)]
    candidatos = [(achado, digitos) for achado, digitos in candidatos if len(digitos) >= 4]
    telefone, invalido, resto = None, False, texto
    if candidatos:
        achado, digitos = max(candidatos, key=lambda par: len(par[1]))
        if 10 <= len(digitos) <= 11:
            telefone = digitos
        else:
            invalido = True
        resto = texto[:achado.start()] + "," + texto[achado.end():]  # o telefone também encerra o nome
    return Identificacao(nome=_extrair_nome(resto), telefone=telefone, telefone_invalido=invalido)
