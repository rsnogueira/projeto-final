"""Preço de venda de uma opção da lista e os textos em reais. Tudo determinístico, sem LLM.

Regra do usuário (2026-12-06, pendência P3 resolvida): o PrecoProduto está em reais. Com QtdEmbalagem = 1 o produto é
vendido por unidade e o preço é unitário; com QtdEmbalagem > 1 é vendido em conjunto indivisível de QtdEmbalagem
peças e o preço é o do conjunto. A quantidade do pedido e a QtdProduto contam unidades de venda (conjuntos).
Desenho: docs/superpowers/specs/2026-12-06-preco-no-pedido-design.md.
"""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from chatbot_vendas.realizar_pedido.busca_pecas import Opcao

MOEDA = "BRL"
CENTAVO = Decimal("0.01")


def reais(valor: Decimal) -> str:
    """R$ 1.234,56 (o arredondamento aos centavos é só da exibição; os preços da base têm até 2 casas)."""
    inteiro, centavos = f"{valor.quantize(CENTAVO, rounding=ROUND_HALF_UP):,.2f}".split(".")
    return f"R$ {inteiro.replace(',', '.')},{centavos}"


def descrever_quantidade(quantidade: int, embalagem: int, *, curta: bool = False) -> str:
    """"quantidade 2" ou "2 conjuntos de 4 peças"; na forma curta (M40, M42), "2" ou "2 conjuntos"."""
    if embalagem <= 1:
        return str(quantidade) if curta else f"quantidade {quantidade}"
    conjuntos = f"{quantidade} {'conjunto' if quantidade == 1 else 'conjuntos'}"
    return conjuntos if curta else f"{conjuntos} de {embalagem} peças"


@dataclass(frozen=True)
class PrecoVenda:
    """Preço confiável de uma opção: o valor da unidade de venda e a embalagem, com as evidências da API."""

    valor: Decimal
    embalagem: int
    codigo_produto: int
    evidencias: list[dict] = field(default_factory=list, compare=True)

    @property
    def conjunto(self) -> bool:
        return self.embalagem > 1

    def total(self, quantidade: int) -> Decimal:
        return self.valor * quantidade

    def texto_lista(self) -> str:
        """Sufixo das listas M26 e M34."""
        if self.conjunto:
            return f"{reais(self.valor)} o conjunto de {self.embalagem} peças"
        return f"{reais(self.valor)} a unidade"

    def texto_inclusao(self) -> str:
        """Parte {preço} da M39."""
        return f"{reais(self.valor)} o conjunto" if self.conjunto else f"{reais(self.valor)} cada"

    def texto_item(self) -> str:
        """Parte {preco} da linha do item na M30."""
        return f"valor do conjunto {reais(self.valor)}" if self.conjunto else f"valor unitário {reais(self.valor)}"


def _decimal(valor: object) -> Decimal | None:
    if valor is None or isinstance(valor, bool):
        return None
    try:
        numero = Decimal(str(valor))
    except (InvalidOperation, ValueError):
        return None
    return numero if numero.is_finite() else None


def preco_da_opcao(opcao: Opcao) -> PrecoVenda | None:
    """O preço da opção, ou None quando não é confiável (a peça então não entra no pedido: M44).

    Contam os códigos com PrecoProduto na base (o par #NAC_ com preço nulo fica de fora). Todos eles precisam ter
    preço numérico positivo e QtdEmbalagem inteira maior ou igual a 1, iguais entre si.
    """
    com_preco = [p for p in opcao.produtos if (p.get("preco") or {}).get("original") is not None]
    if not com_preco:
        return None
    valores = {_decimal((p.get("preco") or {}).get("normalizado")) for p in com_preco}
    embalagens = {(p.get("qtd_embalagem") or {}).get("normalizado") for p in com_preco}
    if len(valores) != 1 or len(embalagens) != 1:
        return None
    (valor,), (embalagem,) = valores, embalagens
    if valor is None or valor <= 0 or not isinstance(embalagem, int) or isinstance(embalagem, bool) or embalagem < 1:
        return None
    produto = com_preco[0]
    return PrecoVenda(valor=valor, embalagem=embalagem, codigo_produto=produto["codigo_produto"],
                      evidencias=[produto["preco"]["evidencia"], produto["qtd_embalagem"]["evidencia"]])
