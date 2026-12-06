"""Catálogo de mensagens fixas (M1 a M45) e montagem das partes variáveis.

Os textos são os de .claude/skills/analise-pedido-orcamento/references/fluxo-e-mensagens.md; o teste
tests/chatbot/test_mensagens.py garante que não divergem. Nenhuma resposta ao usuário sai fora daqui.
"""

from collections.abc import Sequence

MENSAGENS: dict[str, str] = {
    "M1": "Olá! Sou o assistente virtual de peças de motor automotivo.",
    "M2": "Para começar, por favor, informe seu nome e telefone.",
    "M3": "Como posso ajudar?",
    "M4": "Desculpe, não compreendi. Poderia reformular a pergunta?",
    "M5": "Desculpe. Sou um assistente especializado em informações sobre peças de motor automotivo.",
    "M6": "Poderia, por favor, me informar {dados faltantes}?",
    "M7": "Não encontramos este veículo na base {dados do veículo}; certifique-se de que os dados estão corretos.",
    "M8": "O motor do seu veículo é um destes da lista?",
    "M9": "O combustível do seu veículo é um destes da lista?",
    "M10": "Veículo encontrado com sucesso: {dados do veículo}.",
    "M11": "A consulta da peça {peça} ainda não está disponível nesta versão. Posso ajudar em algo mais?",
    "M12": "Atendo exclusivamente consultas sobre peças de motor automotivo.",
    "M13": "Hoje trabalhamos somente com peças do fornecedor Riosulense.",
    "M14": "Sim, atendemos veículos {FABRICANTE}.",
    "M15": "Não atendemos veículos {FABRICANTE} no momento.",
    "M16": "Sim, o modelo {MODELO} consta na nossa base.",
    "M17": "Não encontramos o modelo {MODELO} na nossa base.",
    "M18": "Recebi pedidos para mais de um veículo. Por qual deles começamos?",
    "M19": "Vamos agora ao próximo veículo: {dados do veículo}.",
    "M20": ("Sem essa informação não consigo identificar o veículo com segurança. Se souber outro dado do motor, "
            "como a cilindrada ou o código, me informe. Posso ajudar em algo mais?"),
    "M21": "O telefone precisa ter DDD e número, com 10 ou 11 dígitos. Poderia, por favor, me informar o seu telefone?",
    "M22": "Desculpe, não consegui concluir a consulta por uma falha técnica. Poderia tentar novamente em instantes?",
    "M23": ("O ano de fabricação deve ter 4 algarismos, por exemplo 2008. "
            "Poderia, por favor, me informar o ano de fabricação?"),
    "M24": "Sem essa informação não consigo identificar o veículo. Posso ajudar em algo mais?",
    "M25": "Sua mensagem é muito longa. Poderia resumi-la em até 500 caracteres?",
    # fase realizar_pedido (v3)
    "M26": "Encontrei estas opções de {peça} para o seu veículo. Qual delas você deseja?",
    "M27": "Qual a quantidade de {peça escolhida}? Preço unitário: {preço}.",
    "M28": "Deseja mais alguma peça para esse veículo?",
    "M29": "Não encontramos {peça} para {dados do veículo}.",
    "M30": "Confira o seu pedido:\n{itens}\nTotal do pedido: {total}\nConfirma o pedido?",
    "M31": "Pedido registrado com sucesso. Posso ajudar em algo mais?",
    "M32": 'Informe o item a remover ou a nova quantidade (ex.: "tirar o 2" ou "item 1: 4").',
    "M33": "A quantidade precisa ser um número inteiro de 1 a 999. Qual a quantidade de {peça escolhida}?",
    "M34": ("Não encontrei exatamente {peça} para o seu veículo. Estas são as opções mais próximas. "
            "Alguma delas serve?"),
    "M35": "Deseja mais alguma peça ou outro veículo? Se não, encerramos o pedido.",
    "M36": "Seu pedido está vazio. Posso ajudar em algo mais?",
    "M37": "A peça {peça} não entrou no pedido.",
    "M38": "O pedido não foi confirmado e continua em aberto. Posso ajudar em algo mais?",
    "M39": "Incluído no pedido: {peça escolhida}, {quantidade do item}, {preço}, total {total}.",
    # estoque pela QtdProduto (quantidade disponível)
    "M40": "Temos {disponível} de {peça escolhida} em estoque. Deseja essa quantidade?",
    "M41": "Não temos {peça escolhida} em estoque. A peça não entrou no pedido.",
    "M42": "Não temos estoque para {quantidade} de {peça escolhida}. O item {n} continua com {quantidade anterior}.",
    # interface web: a conversa encerrada (botão, "sair" ou aba fechada)
    "M43": "Conversa encerrada. Para começar outra, recarregue a página.",
    # preço no pedido (regra do usuário de 2026-12-06: unidade quando QtdEmbalagem = 1, conjunto quando maior)
    "M44": "Não temos o preço de {peça escolhida} confirmado. A peça não entrou no pedido.",
    "M45": "Quantos conjuntos de {peça escolhida} você deseja? Cada conjunto tem {peças por conjunto} peças e custa {preço}.",
}

# Linha de uma opção nas listas M26 e M34: "{peça} — {preço}", e os sufixos de sem preço e de sem estoque
SEPARADOR_LISTA = " — "
SEM_PRECO = " — preço indisponível"
SEM_ESTOQUE = " — sem estoque"  # a quantidade exata não é mostrada na lista

# Uma linha de {itens} na M30: {quantidade} e {preco} vêm de chatbot_vendas.realizar_pedido.preco
ITEM_PEDIDO = "Item {n}, {veiculo}, {peca}, {quantidade}, {preco}, total {total}"

_ROTULOS_FALTANTES = {
    "modelo": "o modelo do veículo",
    "ano": "o ano de fabricação",
    "peca": "a peça desejada",
    "nome": "o seu nome",
    "telefone": "o seu telefone",
}


def formatar(codigo: str, *, dados_faltantes: str = "", dados_do_veiculo: str = "", peca: str = "",
             fabricante: str = "", modelo: str = "", peca_escolhida: str = "", quantidade: str = "",
             itens: str = "", disponivel: str = "", n: str = "", quantidade_anterior: str = "",
             quantidade_do_item: str = "", preco: str = "", total: str = "", pecas_por_conjunto: str = "") -> str:
    """Texto da mensagem com os placeholders da skill substituídos."""
    texto = MENSAGENS[codigo]
    for marcador, valor in (("{dados faltantes}", dados_faltantes), ("{dados do veículo}", dados_do_veiculo),
                            ("{peça escolhida}", peca_escolhida), ("{peça}", peca), ("{FABRICANTE}", fabricante),
                            ("{MODELO}", modelo), ("{quantidade anterior}", quantidade_anterior),
                            ("{quantidade do item}", quantidade_do_item), ("{quantidade}", quantidade),
                            ("{itens}", itens), ("{disponível}", disponivel), ("{n}", n), ("{preço}", preco),
                            ("{total}", total), ("{peças por conjunto}", pecas_por_conjunto)):
        texto = texto.replace(marcador, valor)
    return texto


def juntar(itens: Sequence[str]) -> str:
    """'a', 'a e b', 'a, b e c'."""
    itens = list(itens)
    if len(itens) <= 1:
        return "".join(itens)
    return f"{', '.join(itens[:-1])} e {itens[-1]}"


def descrever_faltantes(campos: Sequence[str]) -> str:
    """Campos (modelo, ano, peca, nome, telefone) com artigo, na ordem do catálogo."""
    return juntar([rotulo for chave, rotulo in _ROTULOS_FALTANTES.items() if chave in campos])


def dados_do_veiculo(modelo: str, ano: int | str, fabricante: str | None = None, motorizacao: str | None = None,
                     combustivel: str | None = None) -> str:
    """{FABRICANTE} {MODELO}, {ano}[, motor {motorização}][, {combustível}] (mesma ordem em M7, M10 e M19)."""
    partes = [f"{fabricante} {modelo}" if fabricante else modelo, str(ano)]
    if motorizacao:
        partes.append(f"motor {motorizacao}")
    if combustivel:
        partes.append(combustivel)
    return ", ".join(partes)


def lista_numerada(pergunta: str, itens: Sequence[str]) -> str:
    """Pergunta numa linha e os itens numerados a partir de 1."""
    return "\n".join([pergunta, *(f"{i}. {item}" for i, item in enumerate(itens, start=1))])
