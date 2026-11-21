"""Catálogo de mensagens fixas (M1 a M25) e montagem das partes variáveis.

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
}

_ROTULOS_FALTANTES = {
    "modelo": "o modelo do veículo",
    "ano": "o ano de fabricação",
    "peca": "a peça desejada",
    "nome": "o seu nome",
    "telefone": "o seu telefone",
}


def formatar(codigo: str, *, dados_faltantes: str = "", dados_do_veiculo: str = "", peca: str = "",
             fabricante: str = "", modelo: str = "") -> str:
    """Texto da mensagem com os placeholders da skill substituídos."""
    texto = MENSAGENS[codigo]
    for marcador, valor in (("{dados faltantes}", dados_faltantes), ("{dados do veículo}", dados_do_veiculo),
                            ("{peça}", peca), ("{FABRICANTE}", fabricante), ("{MODELO}", modelo)):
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
