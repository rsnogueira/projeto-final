"""Identificação do usuário (etapa 1 da skill), tratada só pelo código: nome e telefone nunca vão para a LLM."""

import re
from dataclasses import dataclass

_TELEFONE = re.compile(r"\+?\(?\d[\d\s().\-]*\d|\d")
_EXPRESSOES = re.compile(
    r"\b(meu\s+nome\s+[eé]|me\s+chamo|meu\s+telefone\s+[eé]|meu\s+celular\s+[eé]|sou\s+[oa]|sou|"
    r"telefone|celular|whatsapp|fone|tel)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Identificacao:
    nome: str | None
    telefone: str | None
    telefone_invalido: bool


def extrair_identificacao(texto: str) -> Identificacao:
    """Telefone: 10 ou 11 dígitos (DDD e número). Nome: o que sobra, sem as expressões de apresentação."""
    candidatos = [(achado, re.sub(r"\D", "", achado.group(0))) for achado in _TELEFONE.finditer(texto)]
    candidatos = [(achado, digitos) for achado, digitos in candidatos if len(digitos) >= 4]
    telefone, invalido, resto = None, False, texto
    if candidatos:
        achado, digitos = max(candidatos, key=lambda par: len(par[1]))
        if 10 <= len(digitos) <= 11:
            telefone = digitos
        else:
            invalido = True
        resto = texto[:achado.start()] + " " + texto[achado.end():]
    resto = _EXPRESSOES.sub(" ", resto)
    resto = re.sub(r"\s+", " ", resto).strip(" ,.;:-")
    resto = re.sub(r"(?:\s+e)+$", "", resto, flags=re.IGNORECASE).strip(" ,.;:-")
    nome = resto if resto and not resto.replace(" ", "").isdigit() else None
    return Identificacao(nome=nome, telefone=telefone, telefone_invalido=invalido)
