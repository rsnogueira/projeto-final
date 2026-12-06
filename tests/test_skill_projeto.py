"""Estrutura da skill do projeto (análise dos pedidos de orçamento).

Faz o papel do validador do skill-creator (que depende de `yaml`, ausente do .venv): sem frontmatter
válido a skill não é carregada; com referência quebrada o agente não acha o procedimento; com
evals.json inválido a avaliação não roda. O catálogo de mensagens garante que os textos do requisito
preliminar (e os propostos aprovados no plano) estão na referência que o chatbot da v2 segue.
O comportamento da skill é avaliado pelos cenários de evals/evals.json, não por este teste.
"""

import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RAIZ_SKILL = RAIZ / ".claude" / "skills" / "analise-pedido-orcamento"
CHAVES_PERMITIDAS = {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}

MENSAGENS_FIXAS: dict[str, str] = {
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
    "M20": "Sem essa informação não consigo identificar o veículo com segurança. Se souber outro dado do motor, como a cilindrada ou o código, me informe. Posso ajudar em algo mais?",
    "M21": "O telefone precisa ter DDD e número, com 10 ou 11 dígitos. Poderia, por favor, me informar o seu telefone?",
    "M22": "Desculpe, não consegui concluir a consulta por uma falha técnica. Poderia tentar novamente em instantes?",
    "M23": "O ano de fabricação deve ter 4 algarismos, por exemplo 2008. Poderia, por favor, me informar o ano de fabricação?",
    "M24": "Sem essa informação não consigo identificar o veículo. Posso ajudar em algo mais?",
    "M25": "Sua mensagem é muito longa. Poderia resumi-la em até 500 caracteres?",
    # fase realizar_pedido (v3), textos propostos no desenho de 2026-11-28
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
    # estoque pela QtdProduto (desenho de 2026-12-01)
    "M40": "Temos {disponível} de {peça escolhida} em estoque. Deseja essa quantidade?",
    "M41": "Não temos {peça escolhida} em estoque. A peça não entrou no pedido.",
    "M42": "Não temos estoque para {quantidade} de {peça escolhida}. O item {n} continua com {quantidade anterior}.",
    # interface web (desenho de 2026-12-06)
    "M43": "Conversa encerrada. Para começar outra, recarregue a página.",
    # preço no pedido (desenho de 2026-12-06)
    "M44": "Não temos o preço de {peça escolhida} confirmado. A peça não entrou no pedido.",
    "M45": "Quantos conjuntos de {peça escolhida} você deseja? Cada conjunto tem {peças por conjunto} peças e custa {preço}.",
}


def test_skill_sem_a_regra_antiga_de_sem_preco():
    """Desde 2026-12-06 o pedido mostra o preço: a skill não pode mais mandar omiti-lo."""
    textos = [(RAIZ_SKILL / "SKILL.md").read_text(encoding="utf-8"),
              *(p.read_text(encoding="utf-8") for p in (RAIZ_SKILL / "references").glob("*.md"))]
    for proibido in ("**Sem preço**", "Nada de preço aqui", "nenhum preço foi apresentado", "(não exibido)"):
        assert not any(proibido in t for t in textos), f"regra antiga ainda na skill: {proibido!r}"


def _frontmatter() -> dict[str, str]:
    conteudo = (RAIZ_SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert conteudo.startswith("---\n"), "SKILL.md precisa começar com o frontmatter (---)"
    bloco = re.match(r"^---\n(.*?)\n---\n", conteudo, re.DOTALL)
    assert bloco, "frontmatter sem o --- de fechamento"
    campos: dict[str, str] = {}
    for linha in bloco.group(1).splitlines():
        chave, sep, valor = linha.partition(":")
        assert sep and chave == chave.strip() and chave, f"linha de frontmatter fora do formato 'chave: valor': {linha!r}"
        campos[chave] = valor.strip()
    return campos


def test_frontmatter_valido():
    campos = _frontmatter()
    assert set(campos) <= CHAVES_PERMITIDAS, f"chaves não permitidas: {sorted(set(campos) - CHAVES_PERMITIDAS)}"
    assert campos.get("name") == "analise-pedido-orcamento"
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", campos["name"]) and len(campos["name"]) <= 64
    descricao = campos.get("description", "")
    assert descricao, "description vazia"
    assert len(descricao) <= 1024, f"description com {len(descricao)} caracteres (máximo 1024)"
    assert "<" not in descricao and ">" not in descricao, "description não pode ter < nem >"
    # valor YAML sem aspas: ': ' e ' #' mudariam o sentido da linha e a skill não carregaria
    assert ": " not in descricao and " #" not in descricao, "description com ': ' ou ' #' quebra o YAML"


def test_skill_md_ate_500_linhas():
    linhas = (RAIZ_SKILL / "SKILL.md").read_text(encoding="utf-8").splitlines()
    assert len(linhas) <= 500, f"SKILL.md com {len(linhas)} linhas (máximo 500)"


def test_referencias_citadas_existem_e_todas_sao_citadas():
    texto = (RAIZ_SKILL / "SKILL.md").read_text(encoding="utf-8")
    citadas = set(re.findall(r"references/[\w.-]+\.md", texto))
    existentes = {f"references/{p.name}" for p in (RAIZ_SKILL / "references").glob("*.md")}
    assert citadas, "SKILL.md não cita nenhuma referência"
    assert not citadas - existentes, f"citadas mas inexistentes: {sorted(citadas - existentes)}"
    assert not existentes - citadas, f"existentes mas não citadas no SKILL.md: {sorted(existentes - citadas)}"


def test_mensagens_fixas_presentes():
    referencia = (RAIZ_SKILL / "references" / "fluxo-e-mensagens.md").read_text(encoding="utf-8")
    # mensagem de várias linhas (M30): cada linha está na referência (a tabela não comporta quebra de linha)
    ausentes = {codigo: texto for codigo, texto in MENSAGENS_FIXAS.items()
                if not all(parte in referencia for parte in texto.split("\n"))}
    assert not ausentes, f"mensagens fixas ausentes de references/fluxo-e-mensagens.md: {ausentes}"


def test_evals_json_valido():
    dados = json.loads((RAIZ_SKILL / "evals" / "evals.json").read_text(encoding="utf-8"))
    assert dados["skill_name"] == "analise-pedido-orcamento"
    evals = dados["evals"]
    assert len(evals) >= 6
    assert len({e["id"] for e in evals}) == len(evals), "ids repetidos em evals.json"
    for e in evals:
        assert e["prompt"].strip() and e["expected_output"].strip(), f"eval {e['id']} sem prompt ou expected_output"
