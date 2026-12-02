"""Apoio aos testes de conversa: interpretações roteirizadas, interpretador falso e conferência JSON × TXT."""

import json
from pathlib import Path

from chatbot_vendas.interpretacao import Interpretacao, PecaPedida, PerguntaAceitavel, VeiculoPedido

IDENTIFICACAO = "Ana Exemplo, (11) 90000-0000"


def pecas_pedidas(pecas) -> list[PecaPedida]:
    """Nos roteiros, uma peça pode ser só o nome ("bronzina") ou uma PecaPedida com a quantidade."""
    return [p if isinstance(p, PecaPedida) else PecaPedida(nome=p, quantidade=None) for p in pecas or []]


def veic(modelo=None, ano=None, motorizacao=None, combustivel=None, pecas=None) -> VeiculoPedido:
    return VeiculoPedido(modelo=modelo, ano=ano, motorizacao=motorizacao, combustivel=combustivel,
                         pecas=pecas_pedidas(pecas))


def perg(tipo, nome=None) -> PerguntaAceitavel:
    return PerguntaAceitavel(tipo=tipo, nome=nome)


def interp(intencao="pedido", veiculos=None, perguntas=None, pecas_gerais=None, compreensivel=True) -> Interpretacao:
    return Interpretacao(compreensivel=compreensivel, intencao=intencao, perguntas=perguntas or [],
                         veiculos=veiculos or [], pecas_gerais=pecas_pedidas(pecas_gerais))


class InterpretadorFalso:
    """Devolve a interpretação roteirizada para o texto (já mascarado) e guarda as chamadas recebidas."""

    def __init__(self, roteiro: dict) -> None:
        self.roteiro = roteiro
        self.chamadas: list[tuple[str, str]] = []

    def interpretar(self, texto: str, contexto: str) -> Interpretacao:
        self.chamadas.append((texto, contexto))
        assert texto in self.roteiro, f"texto fora do roteiro do teste: {texto!r}"
        resultado = self.roteiro[texto]
        if isinstance(resultado, Exception):
            raise resultado
        return resultado


def conferir_revisao_no_txt(transporte, caminho_txt: Path) -> None:
    """JSON × TXT: todo alerta de revisão das respostas da API usadas aparece (código e chave) nas pendências."""
    texto = caminho_txt.read_text(encoding="utf-8-sig")
    secao = texto.split("=== Pendências da sessão ===", 1)[1].splitlines()
    for resposta in transporte.respostas:
        for alerta in resposta.get("alertas") or []:
            if alerta.get("severidade") != "revisao":
                continue
            for ev in alerta.get("evidencias") or []:
                chave = json.dumps(ev["chave"], ensure_ascii=False)
                assert any(alerta["codigo"] in linha and chave in linha for linha in secao), (
                    f"alerta de revisão ausente do TXT: {alerta['codigo']} {chave}")


class EstoqueSimulado:
    """Transporte que simula estoque (quantidade disponível 999) nas respostas de peças.

    Para as conversas que testam o fluxo do pedido, e não o estoque: na base real, as bronzinas usadas nesses
    cenários estão todas com QtdProduto 0. O estoque real é testado em test_fluxo_estoque.py."""

    QUANTIDADE = 999

    def __init__(self, base) -> None:
        self.base = base

    @property
    def chamadas(self):
        return self.base.chamadas

    @property
    def respostas(self):
        return self.base.respostas

    def __call__(self, caminho, parametros, corpo=None):
        status, resposta = self.base(caminho, parametros, corpo)
        if caminho == "/v1/veiculos/pecas" and isinstance(resposta, dict):
            for produto in resposta.get("dados") or []:
                campo = produto.get("quantidade_disponivel") or {}
                produto["quantidade_disponivel"] = {**campo, "original": self.QUANTIDADE, "normalizado": self.QUANTIDADE}
        return status, resposta
