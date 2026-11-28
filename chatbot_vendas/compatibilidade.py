"""Compatibilidade de motor: a mesma regra para a motorização do pedido e para a resposta em texto à lista.

Regra da skill (fluxo-e-mensagens.md, "Compatibilidade de motor"): todos os atributos informados precisam casar;
atributo nulo no candidato não casa; código por igualdade com um item de motor.codigos e, se nenhum candidato
tiver código igual, por prefixo.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, fields

from chatbot_vendas.texto import normalizar


@dataclass(frozen=True)
class AtributosMotor:
    cilindrada: str | None = None
    valvulas: int | None = None
    codigo: str | None = None
    cilindros: str | None = None
    comando: str | None = None

    @property
    def vazio(self) -> bool:
        return all(getattr(self, campo.name) is None for campo in fields(self))


_CILINDRADA = re.compile(r"(?<![\d.,])(\d)[.,](\d)(?![\d.,]*\d)")
_VALVULAS = re.compile(r"\b(\d{1,2})\s*(?:V\b|VALVULAS?\b)")
_CILINDROS_L = re.compile(r"\bL(\d)\b")
_CILINDROS_N = re.compile(r"\b(\d)\s*CILINDROS?\b")
_COMANDO = re.compile(r"\b(DOHC|SOHC|OHV)\b")
_PALAVRA = re.compile(r"[A-Z0-9][A-Z0-9.\-]*")


def _codigo(texto: str, codigos_conhecidos: Iterable[str]) -> str | None:
    conhecidos = sorted({normalizar(c) for c in codigos_conhecidos if c}, key=len, reverse=True)
    for codigo in conhecidos:  # código inteiro escrito no texto (inclui os de várias palavras)
        if re.search(rf"(?<![A-Z0-9]){re.escape(codigo)}(?![A-Z0-9])", texto):
            return codigo
    for palavra in _PALAVRA.findall(texto):
        if len(palavra) >= 2 and any(c == palavra or c.startswith(palavra) for c in conhecidos):
            return palavra
    return None


def extrair_atributos(texto: str, codigos_conhecidos: Iterable[str]) -> AtributosMotor:
    """Atributos de motor citados num texto livre (cilindrada, válvulas, código, cilindros, comando)."""
    t = normalizar(texto)
    cilindrada = _CILINDRADA.search(t)
    valvulas = _VALVULAS.search(t)
    cilindros = _CILINDROS_L.search(t) or _CILINDROS_N.search(t)
    comando = _COMANDO.search(t)
    return AtributosMotor(
        cilindrada=f"{cilindrada.group(1)}.{cilindrada.group(2)}" if cilindrada else None,
        valvulas=int(valvulas.group(1)) if valvulas else None,
        codigo=_codigo(t, codigos_conhecidos),
        cilindros=f"L{cilindros.group(1)}" if cilindros else None,
        comando=comando.group(1) if comando else None,
    )


def _casa_sem_codigo(motor: dict, atributos: AtributosMotor) -> bool:
    comparacoes = (
        (atributos.cilindrada, motor.get("cilindrada_l")),
        (atributos.valvulas, motor.get("valvulas")),
        (atributos.cilindros, motor.get("cilindros")),
        (atributos.comando, motor.get("comando")),
    )
    return all(informado is None or (valor is not None and informado == valor) for informado, valor in comparacoes)


def candidatos_compativeis(candidatos: Sequence[dict], atributos: AtributosMotor) -> list[dict]:
    """Candidatos (formato de /v1/veiculos/motorizacoes) compatíveis com todos os atributos informados."""
    restantes = [c for c in candidatos if _casa_sem_codigo(c["motor"], atributos)]
    if atributos.codigo is None:
        return restantes
    codigo = normalizar(atributos.codigo)

    def codigos(c: dict) -> list[str]:
        return [normalizar(x) for x in c["motor"].get("codigos") or []]

    iguais = [c for c in restantes if codigo in codigos(c)]
    if iguais:
        return iguais
    return [c for c in restantes if any(x.startswith(codigo) for x in codigos(c))]
