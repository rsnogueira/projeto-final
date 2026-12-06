"""Apoio aos testes de conversa: interpretações roteirizadas, interpretador falso, conferência JSON × TXT e os
textos esperados das mensagens do pedido com o preço da base real."""

import json
import re
from decimal import Decimal
from pathlib import Path

from chatbot_vendas.interpretacao import Interpretacao, PecaPedida, PerguntaAceitavel, VeiculoPedido

IDENTIFICACAO = "Ana Exemplo, (11) 90000-0000"

# PrecoProduto e QtdEmbalagem da base real (db_proj_final.db, SHA-256 1ef1cc15…) dos produtos usados nos cenários.
# Escritos à mão, de propósito: o teste não reaproveita o código que confere.
PRECOS_BASE: dict[str, tuple[str, int]] = {
    "54.484.0071": ("47.74", 8), "54.485.0071": ("49.27", 8), "54.540.0071": ("36.12", 4), "54.541.0071": ("44.49", 4),
    "11.2594.207": ("10.73", 24), "11.2594.007": ("10.73", 24), "11.2595.207": ("10.92", 24),
    "11.2595.007": ("10.92", 24), "11.2501.907": ("11.10", 24), "11.2501.007": ("11.10", 24),
    "61.151.080": ("104.66", 2), "61.151.280": ("109.89", 2), "61.151.480": ("109.89", 2), "61.151.680": ("109.89", 2),
    "11.785.980": ("9.12", 24), "11.785.180": ("9.12", 24), "11.785.280": ("9.12", 24), "11.785.380": ("9.57", 24),
    "11.785.580": ("9.57", 24), "11.785.080": ("9.12", 24),
}


def brl(valor: Decimal) -> str:
    inteiro, centavos = f"{valor:.2f}".split(".")
    return f"R$ {int(inteiro):,}".replace(",", ".") + f",{centavos}"


def preco_de(peca: str) -> tuple[Decimal, int]:
    """Preço e embalagem pela peça escolhida "{descrição} ({número})"."""
    numero = re.search(r"\(([^()]*)\)$", peca)
    assert numero, peca
    valor, embalagem = PRECOS_BASE[numero.group(1)]
    return Decimal(valor), embalagem


def opcao(peca: str, sem_estoque: bool = False) -> str:
    """Linha das listas M26 e M34."""
    valor, embalagem = preco_de(peca)
    preco = f"{brl(valor)} o conjunto de {embalagem} peças" if embalagem > 1 else f"{brl(valor)} a unidade"
    return f"{peca} — {preco}" + (" — sem estoque" if sem_estoque else "")


def m27(peca: str) -> str:
    valor, embalagem = preco_de(peca)
    if embalagem > 1:
        return f"Quantos conjuntos de {peca} você deseja? Cada conjunto tem {embalagem} peças e custa {brl(valor)}."
    return f"Qual a quantidade de {peca}? Preço unitário: {brl(valor)}."


def _quantidade(quantidade: int, embalagem: int) -> str:
    if embalagem == 1:
        return f"quantidade {quantidade}"
    return f"{quantidade} {'conjunto' if quantidade == 1 else 'conjuntos'} de {embalagem} peças"


def m39(peca: str, quantidade: int) -> str:
    valor, embalagem = preco_de(peca)
    preco = f"{brl(valor)} o conjunto" if embalagem > 1 else f"{brl(valor)} cada"
    return (f"Incluído no pedido: {peca}, {_quantidade(quantidade, embalagem)}, {preco}, "
            f"total {brl(valor * quantidade)}.")


def linha_item(n: int, veiculo: str, peca: str, quantidade: int) -> str:
    valor, embalagem = preco_de(peca)
    preco = f"valor do conjunto {brl(valor)}" if embalagem > 1 else f"valor unitário {brl(valor)}"
    return f"Item {n}, {veiculo}, {peca}, {_quantidade(quantidade, embalagem)}, {preco}, total {brl(valor * quantidade)}"


def m30(*itens: tuple[str, str, int]) -> str:
    """Itens (veículo, peça, quantidade), na ordem; o total do pedido é recalculado aqui."""
    linhas = [linha_item(n, v, p, q) for n, (v, p, q) in enumerate(itens, start=1)]
    total = sum((preco_de(p)[0] * q for _, p, q in itens), Decimal("0"))
    return "\n".join(["Confira o seu pedido:", *linhas, f"Total do pedido: {brl(total)}", "Confirma o pedido?"])


def em_conjuntos(quantidade: int, peca: str) -> str:
    """Quantidade da M40 e da M42: "87" ou "87 conjuntos"."""
    embalagem = preco_de(peca)[1]
    if embalagem == 1:
        return str(quantidade)
    return f"{quantidade} {'conjunto' if quantidade == 1 else 'conjuntos'}"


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
