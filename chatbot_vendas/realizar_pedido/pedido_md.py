"""Pedido confirmado em Markdown, para a revisão dos vendedores. Tudo determinístico, sem LLM.

O texto sai do mesmo dicionário do JSON do pedido (``Carrinho.para_json``), para que os dois arquivos tragam os mesmos
itens e totais. Por exceção aprovada pelo usuário (2026-12-07), o MD traz o nome e o telefone do cliente; o JSON não.
Desenho: docs/superpowers/specs/2026-12-07-pedido-md-design.md.
"""

from datetime import datetime
from decimal import Decimal

from chatbot_vendas.realizar_pedido.preco import descrever_quantidade, reais

NAO_INFORMADO = "(não informado)"
FIM = "   "  # quebra de linha do Markdown, como no exemplo do usuário


def formatar_telefone(telefone: str | None) -> str:
    """DDD, espaço e número ("21 985093467"); fora do formato de 10 ou 11 dígitos, como está."""
    if not telefone:
        return NAO_INFORMADO
    return f"{telefone[:2]} {telefone[2:]}" if telefone.isdigit() and len(telefone) in (10, 11) else telefone


def _veiculo(veiculo: dict) -> str:
    nome = " ".join(parte for parte in (veiculo.get("fabricante"), veiculo.get("modelo")) if parte)
    return f"{nome}, {veiculo['ano']}" if veiculo.get("ano") else nome


def _motor(veiculo: dict) -> str | None:
    partes = [parte for parte in (veiculo.get("motorizacao"), veiculo.get("combustivel")) if parte]
    return ", ".join(partes) or None


def _revisao(item: dict) -> str | None:
    """Os motivos de revisão do veículo e da peça, sem repetir, na ordem em que aparecem."""
    motivos: list[str] = []
    for alerta in [*(item["veiculo"].get("alertas") or []), *(item.get("alertas") or [])]:
        if alerta.get("severidade") != "revisao":
            continue
        motivo = f"{alerta.get('mensagem')} ({alerta.get('codigo')})"
        if motivo not in motivos:
            motivos.append(motivo)
    return "; ".join(motivos) or None


def _linhas_do_item(item: dict) -> list[str]:
    preco = item["preco"]
    embalagem = preco["pecas_por_unidade_venda"]
    conjunto = preco["unidade_venda"] == "conjunto"
    linhas = [f"Veículo: **{_veiculo(item['veiculo'])}**"]
    motor = _motor(item["veiculo"])
    if motor:
        linhas.append(f"motor: {motor}")
    linhas += [
        f"Item: =={item['peca']['descricao']}== ({item['peca']['numero']})",
        f"Quantidade: {descrever_quantidade(item['quantidade'], embalagem, curta=not conjunto)}",
        f"{'Valor do conjunto' if conjunto else 'Valor unitário'}: {reais(Decimal(preco['valor_unidade_venda']))}",
        f"Total: {reais(Decimal(preco['total_item']))}",
    ]
    revisao = _revisao(item)
    if revisao:
        linhas.append(f"Revisão: {revisao}")
    prefixo = f"{item['item']}. "
    recuo = " " * len(prefixo)
    return [f"{prefixo if i == 0 else recuo}{linha}{FIM}" for i, linha in enumerate(linhas)]


def pedido_em_markdown(dados: dict, nome: str | None, telefone: str | None) -> str:
    """O pedido do JSON em Markdown, com o cliente (nome e telefone) e a hora da confirmação."""
    confirmado = datetime.fromisoformat(dados["confirmado_em"])
    linhas = [
        f"## Pedido feito em {confirmado:%d/%m/%Y}, às {confirmado:%H:%M:%S}",
        "",
        "### Cliente",
        f" Nome: {nome or NAO_INFORMADO}{FIM}",
        f" Telefone: {formatar_telefone(telefone)}{FIM}",
        "",
        "### Itens do Pedido",
    ]
    for item in dados["itens"]:
        linhas += _linhas_do_item(item)
    linhas += ["", f"### Total do pedido: {reais(Decimal(dados['total_pedido']))}"]
    return "\n".join(linhas) + "\n"
