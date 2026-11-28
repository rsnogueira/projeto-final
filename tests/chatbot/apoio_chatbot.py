"""Apoio aos testes de conversa: interpretações roteirizadas, interpretador falso e conferência JSON × TXT."""

import json
from pathlib import Path

from chatbot_vendas.interpretacao import Interpretacao, PerguntaAceitavel, VeiculoPedido

IDENTIFICACAO = "Ana Exemplo, (11) 90000-0000"


def veic(modelo=None, ano=None, motorizacao=None, combustivel=None, pecas=None) -> VeiculoPedido:
    return VeiculoPedido(modelo=modelo, ano=ano, motorizacao=motorizacao, combustivel=combustivel, pecas=pecas or [])


def perg(tipo, nome=None) -> PerguntaAceitavel:
    return PerguntaAceitavel(tipo=tipo, nome=nome)


def interp(intencao="pedido", veiculos=None, perguntas=None, pecas_gerais=None, compreensivel=True) -> Interpretacao:
    return Interpretacao(compreensivel=compreensivel, intencao=intencao, perguntas=perguntas or [],
                         veiculos=veiculos or [], pecas_gerais=pecas_gerais or [])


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
    texto = caminho_txt.read_text(encoding="utf-8")
    secao = texto.split("=== Pendências da sessão ===", 1)[1].splitlines()
    for resposta in transporte.respostas:
        for alerta in resposta.get("alertas") or []:
            if alerta.get("severidade") != "revisao":
                continue
            for ev in alerta.get("evidencias") or []:
                chave = json.dumps(ev["chave"], ensure_ascii=False)
                assert any(alerta["codigo"] in linha and chave in linha for linha in secao), (
                    f"alerta de revisão ausente do TXT: {alerta['codigo']} {chave}")
