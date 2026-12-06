"""Pendências da sessão (skill: references/registro-sessao.md).

Todo alerta de severidade "revisao" das respostas da API usadas vira [REVISÃO], uma linha por evidência e sem
repetição; os eventos da conversa entram nas outras categorias.
"""

import json
from typing import Any

CATEGORIAS = ("REVISÃO", "AMBIGUIDADE", "DADO AUSENTE", "PEÇA NÃO ENCONTRADA", "INFORMATIVA", "FIPE", "FALHA")


def _valor(valor: Any) -> str:
    return f'"{valor}"' if isinstance(valor, str) else json.dumps(valor, ensure_ascii=False)


class Pendencias:
    def __init__(self) -> None:
        self._linhas: list[str] = []
        self._vistas: set[tuple] = set()

    def _incluir(self, chave: tuple, linha: str) -> None:
        if chave not in self._vistas:
            self._vistas.add(chave)
            self._linhas.append(linha)

    def registrar_resposta(self, resposta: dict) -> None:
        for alerta in resposta.get("alertas") or []:
            if alerta.get("severidade") != "revisao":
                continue
            base = f"[REVISÃO] {alerta['codigo']}: {alerta.get('mensagem', '')}"
            evidencias = alerta.get("evidencias") or []
            if not evidencias:  # sem evidência, o contexto diz a que se refere (ex.: as aplicações sem peças)
                aplicacoes = list((alerta.get("contexto") or {}).get("codigos_aplicacao") or [])
                sufixo = f" | aplicações {', '.join(str(c) for c in aplicacoes)}" if aplicacoes else ""
                self._incluir(("REVISÃO", alerta["codigo"], tuple(aplicacoes)), base + sufixo)
            for ev in evidencias:
                chave = json.dumps(ev.get("chave"), ensure_ascii=False)
                self._incluir(
                    ("REVISÃO", alerta["codigo"], ev.get("tabela"), chave, ev.get("coluna")),
                    f"{base} | {ev.get('tabela')} {chave} {ev.get('coluna')} = {_valor(ev.get('valor_original'))}",
                )

    def adicionar(self, categoria: str, texto: str) -> None:
        if categoria not in CATEGORIAS:
            raise ValueError(f"categoria de pendência desconhecida: {categoria}")
        self._incluir((categoria, texto), f"[{categoria}] {texto}")

    def linhas(self) -> list[str]:
        return list(self._linhas)
