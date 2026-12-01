"""Regra P17 (docs/pendencias.md; skill, caso-limite 4) sobre a resposta de /v1/veiculos/motorizacoes.

Com aplicações de confiança alta e baixa, as de baixa saem dos candidatos (e são devolvidas para a pendência);
só com confiança baixa, nada muda e a M10 usa a descrição da aplicação como modelo.
"""

import copy
from dataclasses import dataclass, field


@dataclass
class ResultadoSelecao:
    candidatos: list[dict]
    descartadas: list[int] = field(default_factory=list)
    somente_baixa: bool = False


def _confianca(aplicacao: dict) -> str | None:
    correspondencia = aplicacao.get("correspondencia") or {}
    return correspondencia.get("confianca")


def aplicar_p17(dados: dict) -> ResultadoSelecao:
    aplicacoes = dados.get("aplicacoes") or []
    candidatos = dados.get("candidatos") or []
    baixas = {a["codigo_aplicacao"] for a in aplicacoes if _confianca(a) == "baixa"}
    altas = {a["codigo_aplicacao"] for a in aplicacoes if _confianca(a) == "alta"}
    if not baixas:
        return ResultadoSelecao(candidatos=candidatos)
    if not altas:
        return ResultadoSelecao(candidatos=candidatos, somente_baixa=True)

    combustivel_por_aplicacao = {a["codigo_aplicacao"]: (a.get("combustivel") or {}).get("normalizado")
                                 for a in aplicacoes}
    mantidos: list[dict] = []
    for candidato in candidatos:
        codigos = [c for c in candidato.get("codigos_aplicacao") or [] if c not in baixas]
        if not codigos:
            continue
        novo = copy.deepcopy(candidato)
        novo["codigos_aplicacao"] = codigos
        novo["motorizacoes_originais"] = [
            o for o in candidato.get("motorizacoes_originais") or []
            if o.get("evidencia", {}).get("chave", {}).get("CodigoAplicacao") in codigos
        ]
        novo["combustiveis"] = sorted({c for codigo in codigos if (c := combustivel_por_aplicacao.get(codigo))})
        mantidos.append(novo)
    descartadas = sorted(c for cand in candidatos for c in cand.get("codigos_aplicacao") or [] if c in baixas)
    return ResultadoSelecao(candidatos=mantidos, descartadas=descartadas)


def descricao_aplicacao(dados: dict, codigo_aplicacao: int) -> str:
    """Descrição normalizada da aplicação (o MODELO da M10 quando só há correspondência de confiança baixa)."""
    for aplicacao in dados.get("aplicacoes") or []:
        if aplicacao["codigo_aplicacao"] == codigo_aplicacao:
            return (aplicacao.get("descricao") or {}).get("normalizado") or ""
    return ""
