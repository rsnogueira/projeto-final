"""Carrinho do pedido: itens, quantidades, comandos de ajuste, linhas da M30 (com preço e total) e o JSON do pedido.

Tudo determinístico, sem LLM: a quantidade e os ajustes saem do texto do usuário por regras fixas, e os totais são
calculados em Decimal (preço da unidade de venda × quantidade; o pedido é a soma dos itens).
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal

from chatbot_vendas.mensagens import ITEM_PEDIDO
from chatbot_vendas.realizar_pedido.busca_pecas import Opcao
from chatbot_vendas.realizar_pedido.preco import MOEDA, PrecoVenda, descrever_quantidade, reais
from chatbot_vendas.texto import normalizar

QUANTIDADE_MAXIMA = 999
NUMEROS_POR_EXTENSO = {"UM": 1, "UMA": 1, "DOIS": 2, "DUAS": 2, "TRES": 3, "QUATRO": 4, "CINCO": 5, "SEIS": 6,
                       "SETE": 7, "OITO": 8, "NOVE": 9, "DEZ": 10}
_NUMERO = r"(\d{1,6}|" + "|".join(NUMEROS_POR_EXTENSO) + r")"
_QUANTIDADE = re.compile(r"(?:(?:QUERO|SAO|SERAO|PODE SER|COLOCA|COLOQUE|MANDA|MANDE)\s+)?" + _NUMERO
                         + r"(?:\s+(?:UNIDADES?|PECAS?|JOGOS?|UN|UND|PCS?))?")
# "tirar 2 unidades do item 1" não é "remover o item 2", e "item 1 com 2 a mais" não é "item 1: 2": sem comando
_REMOVER = re.compile(r"\b(?:TIRAR|TIRA|TIRE|REMOVER|REMOVE|REMOVA|EXCLUIR|EXCLUI|EXCLUA|RETIRAR|RETIRA|RETIRE|"
                      r"APAGAR|APAGA|APAGUE)\s+(?:O\s+|A\s+)?(?:ITEM\s+)?(\d{1,3})\b"
                      r"(?!\s+(?:UNIDADES?|PECAS?|JOGOS?|UN|UND|PCS?|DO|DA|DE)\b)")
_ALTERAR = re.compile(r"\bITEM\s+(\d{1,3})\s+(?:(?:QUANTIDADE|PARA|COM)\s+)?(\d{1,4})\b"
                      r"(?!\s+(?:A\s+)?(?:MAIS|MENOS)\b)")
_SINAL_NEGATIVO = re.compile(r"-\s*(?=\d)")


def _simplificar(texto: str) -> str:
    """Maiúsculas, sem acentos e sem pontuação (":" de "item 1: 4" vira espaço). O "-" antes de um número vira
    MENOS, para que "-5" não vire 5."""
    texto = _SINAL_NEGATIVO.sub(" MENOS ", texto or "")
    return " ".join(re.sub(r"[^\w\s]", " ", normalizar(texto)).split())


def _numero(valor: str) -> int:
    return NUMEROS_POR_EXTENSO[valor] if valor in NUMEROS_POR_EXTENSO else int(valor)


def interpretar_quantidade(texto: str) -> int | None:
    """A quantidade da resposta ("2", "2 unidades", "duas", "quero 3 peças"), mesmo fora de 1 a 999 (quem chama
    decide se vale); None quando o texto não é uma quantidade."""
    simples = _simplificar(texto)
    negativo = re.fullmatch(r"MENOS (\d{1,6})", simples)
    if negativo:
        return -int(negativo.group(1))
    achado = _QUANTIDADE.fullmatch(simples)
    return _numero(achado.group(1)) if achado else None


def interpretar_ajustes(texto: str) -> list[tuple[str, int, int | None]] | None:
    """Comandos de ajuste na ordem em que aparecem: ("remover", item, None) ou ("alterar", item, quantidade)."""
    simples = _simplificar(texto)
    achados = [(m.start(), ("remover", int(m.group(1)), None)) for m in _REMOVER.finditer(simples)]
    achados += [(m.start(), ("alterar", int(m.group(1)), int(m.group(2)))) for m in _ALTERAR.finditer(simples)]
    return [comando for _, comando in sorted(achados)] or None


def alertas_dos_produtos(resposta: dict, codigos: list[int]) -> list[dict]:
    """Os alertas da resposta de peças ligados a algum dos produtos (pelo contexto do alerta), com as evidências
    desses produtos."""
    procurados = set(codigos)
    ligados_ao_item = []
    for alerta in resposta.get("alertas") or []:
        contexto = alerta.get("contexto") or {}
        ligados = procurados & set(contexto.get("codigos_produto") or [])
        for grupo in contexto.get("grupos_duplicidade") or []:
            if procurados & set(grupo):
                ligados |= set(grupo)
        if not ligados:
            continue
        evidencias = [e for e in alerta.get("evidencias") or []
                      if (e.get("chave") or {}).get("CodigoProduto") in ligados]
        ligados_ao_item.append({"codigo": alerta.get("codigo"), "severidade": alerta.get("severidade"),
                                "mensagem": alerta.get("mensagem"), "codigos_produto": sorted(ligados),
                                "evidencias": evidencias})
    return ligados_ao_item


@dataclass
class ItemPedido:
    veiculo: dict
    peca_solicitada: str
    opcao: Opcao
    quantidade: int  # em unidades de venda: conjuntos quando QtdEmbalagem > 1
    preco: PrecoVenda
    alertas: list[dict] = field(default_factory=list)
    estoque: dict | None = None  # código do par que tem o disponível e a sua QtdProduto rastreada

    @property
    def total(self) -> Decimal:
        return self.preco.total(self.quantidade)


@dataclass
class Carrinho:
    itens: list[ItemPedido] = field(default_factory=list)

    @property
    def vazio(self) -> bool:
        return not self.itens

    def adicionar(self, item: ItemPedido) -> None:
        self.itens.append(item)

    def aplicar(self, ajustes: list[tuple[str, int, int | None]]) -> bool:
        """Aplica os ajustes pela numeração mostrada na M30. Se algum for inválido, nada muda."""
        total = len(self.itens)
        for acao, numero, quantidade in ajustes:
            if not 1 <= numero <= total:
                return False
            if acao == "alterar" and not (quantidade is not None and 1 <= quantidade <= QUANTIDADE_MAXIMA):
                return False
        for acao, numero, quantidade in ajustes:
            if acao == "alterar" and quantidade is not None:
                self.itens[numero - 1].quantidade = quantidade
        removidos = {numero for acao, numero, _ in ajustes if acao == "remover"}
        self.itens = [item for i, item in enumerate(self.itens, start=1) if i not in removidos]
        return True

    def total(self) -> Decimal:
        return sum((item.total for item in self.itens), Decimal("0"))

    def linhas(self) -> list[str]:
        return [ITEM_PEDIDO.format(n=i, veiculo=item.veiculo["descricao"], peca=item.opcao.texto(),
                                   quantidade=descrever_quantidade(item.quantidade, item.preco.embalagem),
                                   preco=item.preco.texto_item(), total=reais(item.total))
                for i, item in enumerate(self.itens, start=1)]

    def para_json(self, sessao: str, numero: int, confirmado_em: str) -> dict:
        """O pedido confirmado, com os produtos da API inteiros (cada valor com evidência). Sem nome nem telefone.
        Valores em texto decimal exato (sem arredondar), para que os totais possam ser recalculados."""
        return {
            "sessao": sessao,
            "pedido": numero,
            "status": "confirmado",
            "confirmado_em": confirmado_em,
            "moeda": MOEDA,
            "total_pedido": str(self.total()),
            "observacoes": ["Preços em reais da PRODUTO.PrecoProduto: por unidade quando QtdEmbalagem = 1 e por "
                            "conjunto indivisível de QtdEmbalagem peças quando maior; a quantidade conta unidades de "
                            "venda (decisão do usuário, 2026-12-06).",
                            "Estoque conferido pela PRODUTO.QtdProduto (quantidade disponível; valores fictícios, pendência P22)."],
            "itens": [{
                "item": i,
                "veiculo": dict(item.veiculo),
                "peca": {"solicitada": item.peca_solicitada, "descricao": item.opcao.descricao,
                         "numero": item.opcao.numero, "codigos_produto": item.opcao.codigos_produto,
                         "produtos": list(item.opcao.produtos)},
                "quantidade": item.quantidade,
                "origem_quantidade": "usuário",
                "preco": {"moeda": MOEDA, "unidade_venda": "conjunto" if item.preco.conjunto else "unidade",
                          "pecas_por_unidade_venda": item.preco.embalagem,
                          "valor_unidade_venda": str(item.preco.valor), "total_item": str(item.total),
                          "codigo_produto": item.preco.codigo_produto, "evidencias": list(item.preco.evidencias)},
                "estoque": item.estoque,
                "alertas": item.alertas,
                # alertas da peça e do veículo (ex.: COMBUSTIVEL_CONFLITANTE continua exigindo revisão)
                "revisao_humana": any(a.get("severidade") == "revisao"
                                      for a in [*item.alertas, *(item.veiculo.get("alertas") or [])]),
            } for i, item in enumerate(self.itens, start=1)],
        }
