"""Seleção das peças do veículo que correspondem ao pedido (determinística, sem LLM).

As peças vêm de POST /v1/veiculos/pecas. A regra (desenho de 2026-11-28, decisão 9 do usuário: "tipo certo, aviso
se aproximado"):
1. tipo: 3 se a cabeça do pedido (a primeira palavra) é a cabeça do grupo; 2 se é outra palavra do grupo; 0 fica
   fora. Ficam os de maior tipo;
2. detalhe: quantas palavras do pedido aparecem na descrição. Ficam os de maior detalhe;
3. exato: tipo 3 e todas as palavras do pedido no grupo ou na descrição. Só com exato há escolha direta.
Os pares "número" × "#NAC_número" com a mesma descrição viram uma opção só (P4 continua aberta).
"""

import re
from dataclasses import dataclass

from chatbot_vendas.conferencia import singularizar
from chatbot_vendas.texto import normalizar

_PALAVRA = re.compile(r"[A-Z0-9]+(?:[.,][0-9]+)*")
PALAVRAS_VAZIAS = frozenset({"DE", "DA", "DO", "DAS", "DOS", "PARA", "COM", "O", "A", "OS", "AS", "UM", "UMA", "E",
                             "C", "EM", "NO", "NA", "JOGO", "PECA"})
PREFIXO_NAC = "#NAC_"


def palavras(texto: str) -> list[str]:
    """Palavras normalizadas, no singular e sem as vazias; nos números, o ponto vira vírgula (0.25 = +0,25)."""
    achadas = (singularizar(p.replace(".", ",")) for p in _PALAVRA.findall(normalizar(texto or "")))
    return [p for p in achadas if p not in PALAVRAS_VAZIAS]


def _normalizado(produto: dict, campo: str) -> str:
    return (produto.get(campo) or {}).get("normalizado") or ""


@dataclass(frozen=True)
class Opcao:
    """Uma linha da lista: um produto ou um par "número" × "#NAC_número" com a mesma descrição."""

    descricao: str
    numero: str
    produtos: tuple[dict, ...]

    def texto(self) -> str:
        return f"{self.descricao} ({self.numero})"

    @property
    def codigos_produto(self) -> list[int]:
        return [p["codigo_produto"] for p in self.produtos]

    def _quantidades(self) -> list[int | None]:
        return [(p.get("quantidade_disponivel") or {}).get("normalizado") for p in self.produtos]

    def disponivel(self) -> int:
        """Quantidade disponível da linha: a MAIOR entre os códigos do par (QtdProduto). Não soma os códigos, para não
        contar duas vezes se forem o mesmo item (P4). Ausente ou negativo conta como 0 (sem estoque)."""
        return max((q for q in self._quantidades() if q is not None and q > 0), default=0)

    def codigo_estoque(self) -> int:
        """O código do par que tem o disponível da linha (o primeiro, no empate)."""
        quantidades = [q if q is not None else 0 for q in self._quantidades()]
        return self.produtos[quantidades.index(max(quantidades))]["codigo_produto"]

    def estoque_ausente(self) -> bool:
        """Nenhum código do par tem a quantidade (valor não inteiro na base, ou o campo não veio da API)."""
        return all(q is None for q in self._quantidades())


@dataclass(frozen=True)
class Selecao:
    opcoes: list[Opcao]
    exato: bool


def agrupar_pares(produtos: list[dict]) -> list[Opcao]:
    """Agrupa por (descrição normalizada, número sem #NAC_), na ordem em que a API devolveu."""
    grupos: dict[tuple[str, str], list[dict]] = {}
    for produto in produtos:
        numero = _normalizado(produto, "numero_produto")
        base = numero.removeprefix(PREFIXO_NAC)
        grupos.setdefault((_normalizado(produto, "descricao"), base), []).append(produto)
    opcoes = []
    for (descricao, _base), membros in grupos.items():
        numeros = [_normalizado(p, "numero_produto") for p in membros]
        numero = next((n for n in numeros if not n.startswith(PREFIXO_NAC)), numeros[0])
        opcoes.append(Opcao(descricao=descricao, numero=numero, produtos=tuple(membros)))
    return opcoes


def _tipo(pedido: list[str], grupo: list[str]) -> int:
    if not pedido or not grupo:
        return 0
    if pedido[0] == grupo[0]:
        return 3
    return 2 if pedido[0] in grupo[1:] else 0


def selecionar(peca: str, produtos: list[dict]) -> Selecao:
    pedido = palavras(peca)
    avaliados = []
    for produto in produtos:
        grupo = palavras(_normalizado(produto, "grupo"))
        descricao = set(palavras(_normalizado(produto, "descricao")))
        tipo = _tipo(pedido, grupo)
        if tipo:
            detalhe = sum(1 for p in pedido if p in descricao)
            exato = tipo == 3 and all(p in descricao or p in grupo for p in pedido)
            avaliados.append((tipo, detalhe, exato, produto))
    if not avaliados:
        return Selecao(opcoes=[], exato=False)
    maior_tipo = max(a[0] for a in avaliados)
    avaliados = [a for a in avaliados if a[0] == maior_tipo]
    maior_detalhe = max(a[1] for a in avaliados)
    avaliados = [a for a in avaliados if a[1] == maior_detalhe]
    return Selecao(opcoes=agrupar_pares([a[3] for a in avaliados]), exato=all(a[2] for a in avaliados))


def refinar(texto: str, opcoes: list[Opcao]) -> list[Opcao]:
    """Opções com o maior número de palavras da resposta na descrição. Só é refino quando TODAS as palavras da
    resposta aparecem nas opções mostradas: "e o anel 0,50?" na lista de bronzinas é pedido novo (vai para a LLM)."""
    resposta = palavras(texto)
    descricoes = [set(palavras(o.descricao)) for o in opcoes]
    conhecidas = set().union(*descricoes)
    if not resposta or any(p not in conhecidas for p in resposta):
        return []
    contagem = [(sum(1 for p in resposta if p in descricao), o) for descricao, o in zip(descricoes, opcoes)]
    maior = max(c for c, _ in contagem)
    return [o for c, o in contagem if c == maior]
