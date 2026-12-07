"""Estados da fase realizar_pedido, usados pela Conversa (chatbot_vendas.fluxo), que herda este mixin.

Desenhos: docs/superpowers/specs/2026-11-28-realizar-pedido-design.md e 2026-12-06-preco-no-pedido-design.md.
Depois da M10, as peças pedidas formam uma fila; cada uma passa por lista com o preço (M26 ou M34), escolha,
quantidade (M27, ou M45 para conjunto) e inclusão (M39). Com a fila vazia vem a M28; ao fechar, a validação com os
valores e o total (M30), o ajuste (M32) e a confirmação (M31), que grava o JSON do pedido. Opção sem preço confiável
não entra (M44). As respostas curtas (número, quantidade, sim/não, comandos de ajuste) são resolvidas aqui, sem LLM.
"""

import json
import re
from typing import TYPE_CHECKING, Any

from chatbot_vendas.interpretacao import Interpretacao, PecaPedida
from chatbot_vendas.mensagens import (
    MENSAGENS,
    SEM_ESTOQUE,
    SEM_PRECO,
    SEPARADOR_LISTA,
    descrever_faltantes,
    formatar,
    lista_numerada,
)
from chatbot_vendas.conferencia import singularizar
from chatbot_vendas.realizar_pedido.busca_pecas import Opcao, palavras, refinar, selecionar
from chatbot_vendas.realizar_pedido.carrinho import (
    QUANTIDADE_MAXIMA,
    Carrinho,
    ItemPedido,
    alertas_dos_produtos,
    interpretar_ajustes,
    interpretar_quantidade,
)
from chatbot_vendas.realizar_pedido.pedido_md import pedido_em_markdown
from chatbot_vendas.realizar_pedido.preco import PrecoVenda, descrever_quantidade, preco_da_opcao, reais
from chatbot_vendas.texto import normalizar

if TYPE_CHECKING:
    from chatbot_vendas.api import ClienteApi
    from chatbot_vendas.pendencias import Pendencias
    from chatbot_vendas.registro import Registro

ESTADOS_DO_PEDIDO = ("ESCOLHA_PECA", "QUANTIDADE", "ACEITA_DISPONIVEL", "MAIS_PECAS", "VALIDACAO", "AJUSTE")
# estados em que há uma peça escolhida (ou a escolher) que ainda não entrou no pedido
ESTADOS_DA_PECA = ("ESCOLHA_PECA", "QUANTIDADE", "ACEITA_DISPONIVEL")
AFIRMATIVAS = frozenset({"SIM", "S", "CLARO", "CONFIRMO", "CONFIRMADO", "CONFIRMA", "PODE", "PODE SER",
                         "PODE CONFIRMAR", "OK", "ISSO", "CORRETO", "CERTO", "QUERO", "SIM QUERO", "SIM CONFIRMO",
                         "SIM POR FAVOR", "POR FAVOR", "TA CERTO", "ESTA CERTO", "TUDO CERTO", "PERFEITO",
                         "DESEJO", "SIM DESEJO"})
NEGATIVAS = frozenset({"NAO", "N", "NAO OBRIGADO", "NAO OBRIGADA", "NENHUM", "NENHUMA", "NENHUM DESSES",
                       "NENHUMA DESSAS", "NENHUM DELES", "NENHUMA DELAS", "NAO QUERO", "NAO SERVE", "NENHUMA SERVE",
                       "NAO SEI", "DESISTO", "NAO PRECISA", "DEIXA", "DEIXA PRA LA"})
ENCERRAR_PECAS = NEGATIVAS | {"SO ISSO", "E SO", "E SO ISSO", "SO", "PRONTO", "NADA", "NADA MAIS", "MAIS NADA",
                              "TERMINEI", "ACABOU", "FINALIZAR", "ENCERRAR", "FECHAR", "FECHAR PEDIDO",
                              "FINALIZAR PEDIDO", "ENCERRAR PEDIDO"}
QUERO_AJUSTAR = NEGATIVAS | {"QUERO MUDAR", "QUERO ALTERAR", "ALTERAR", "AJUSTAR", "MUDAR", "CORRIGIR"}
TERMINEI_AJUSTE = AFIRMATIVAS | NEGATIVAS | {"PRONTO", "TERMINEI", "SO ISSO", "NADA", "NADA MAIS", "ACABOU"}
# palavras que acompanham a quantidade sem mudar o sentido ("quantidade 2", "2 por favor")
ACOMPANHAM_QUANTIDADE = frozenset({"QUANTIDADE", "POR", "FAVOR", "DE", "DA", "DO", "E", "O", "A", "OS", "AS"})


def resposta_curta(texto: str) -> str:
    """Maiúsculas, sem acentos e sem pontuação: "Não." e "nao" são a mesma resposta."""
    return " ".join(re.sub(r"[^\w\s]", " ", normalizar(texto)).split())


class EtapasPedido:
    """Mixin dos estados do pedido. Os atributos abaixo são da Conversa e entram na transação por rodada."""

    estado: str
    pendencias: "Pendencias"
    registro: "Registro"
    _api: "ClienteApi"
    _nome: str | None  # só para o MD do pedido (exceção do usuário, 2026-12-07)
    _telefone: str | None
    _pendente: str | None
    _tentativas: int
    _fila: list
    _ultimo: dict | None
    _pedido: Any
    _veiculo: dict | None
    _fila_pecas: list[PecaPedida]
    _peca: PecaPedida | None
    _opcoes: list[Opcao]
    _aproximado: bool
    _escolhida: Opcao | None
    _carrinho: Carrinho
    _pedidos_gravados: int
    _pecas_por_aplicacoes: dict[tuple[int, ...], dict]
    _oferta: tuple[int, int] | None  # (quantidade pedida, disponível oferecido na M40)

    # Métodos da Conversa usados aqui (sem cópia vazia neste mixin, para que a falta de um deles seja erro, e não
    # um None silencioso): _perguntar, _invalida, _registrar, _continuar, _livre e _responder_pergunta.

    def _iniciar_estado_do_pedido(self) -> None:
        self._veiculo = None
        self._fila_pecas = []
        self._peca = None
        self._opcoes = []
        self._aproximado = False
        self._escolhida = None
        self._carrinho = Carrinho()
        self._pedidos_gravados = 0
        self._pecas_por_aplicacoes = {}
        self._oferta = None

    def _liberar(self) -> None:
        self.estado, self._pendente, self._tentativas = "LIVRE", None, 0

    # --- fila de peças ---------------------------------------------------------------------------------------

    def _iniciar_pecas(self, pecas: list[PecaPedida]) -> list[str]:
        self._fila_pecas = list(pecas)
        return self._proxima_peca()

    def _resposta_das_pecas(self) -> dict:
        """POST /v1/veiculos/pecas uma vez por conjunto de aplicações; toda resposta usada vai para as pendências."""
        assert self._veiculo is not None
        codigos = tuple(self._veiculo["codigos_aplicacao"])
        if codigos not in self._pecas_por_aplicacoes:
            resposta = self._registrar(self._api.pecas(list(codigos)))
            for alerta in resposta.get("alertas") or []:  # a API não mostra peças sem preço (regra de 2026-12-06)
                if alerta.get("codigo") == "PRODUTOS_SEM_PRECO_OCULTOS":
                    ocultadas = sorted((alerta.get("contexto") or {}).get("codigos_produto") or [])
                    self.pendencias.adicionar("INFORMATIVA", f"{len(ocultadas)} peças sem preço ocultadas para "
                                                             f"{self._veiculo['descricao']}: "
                                                             f"{', '.join(str(c) for c in ocultadas)}")
            self._pecas_por_aplicacoes[codigos] = resposta
        return self._pecas_por_aplicacoes[codigos]

    def _proxima_peca(self) -> list[str]:
        assert self._veiculo is not None
        mensagens: list[str] = []
        while self._fila_pecas:
            peca = self._fila_pecas.pop(0)
            nome = peca.nome.lower()
            selecao = selecionar(peca.nome, self._resposta_das_pecas().get("dados") or [])
            if not selecao.opcoes:  # M29 e segue a fila, sem parar
                self.pendencias.adicionar("PEÇA NÃO ENCONTRADA", f"{nome}: {self._veiculo['descricao']}")
                mensagens.append(formatar("M29", peca=nome, dados_do_veiculo=self._veiculo["descricao"]))
                continue
            self._peca = peca
            if selecao.exato and len(selecao.opcoes) == 1:
                return [*mensagens, *self._escolher_opcao(selecao.opcoes[0])]
            self._opcoes, self._aproximado = selecao.opcoes, not selecao.exato
            if self._aproximado:
                self.pendencias.adicionar("INFORMATIVA", f"{nome}: sem correspondência exata para "
                                                         f"{self._veiculo['descricao']}; {len(self._opcoes)} "
                                                         f"opções mais próximas apresentadas")
            return [*mensagens, *self._perguntar(self._texto_opcoes(), "ESCOLHA_PECA")]
        self._peca = None
        return [*mensagens, *self._perguntar(MENSAGENS["M28"], "MAIS_PECAS")]

    def _texto_opcoes(self) -> str:
        assert self._peca is not None
        cabecalho = formatar("M34" if self._aproximado else "M26", peca=self._peca.nome.lower())
        return lista_numerada(cabecalho, [self._linha_da_opcao(o) for o in self._opcoes])

    @staticmethod
    def _linha_da_opcao(opcao: Opcao) -> str:
        """"{peça} — {preço}" (ou " — preço indisponível"), e " — sem estoque" quando o disponível é 0."""
        preco = preco_da_opcao(opcao)
        linha = opcao.texto() + (SEPARADOR_LISTA + preco.texto_lista() if preco else SEM_PRECO)
        return linha + (SEM_ESTOQUE if opcao.disponivel() == 0 else "")

    def _texto_m33(self) -> str:
        assert self._escolhida is not None
        return formatar("M33", peca_escolhida=self._escolhida.texto())

    def _preco_escolhido(self) -> PrecoVenda:
        """O preço da opção escolhida, já conferido na escolha (só chega aqui opção com preço confiável)."""
        assert self._escolhida is not None
        preco = preco_da_opcao(self._escolhida)
        assert preco is not None
        return preco

    def _quantas(self, quantidade: int) -> str:
        """Quantidade curta da M40 e da M42: "87" ou "87 conjuntos"."""
        return descrever_quantidade(quantidade, self._preco_escolhido().embalagem, curta=True)

    def _escolher_opcao(self, opcao: Opcao, numero: int | None = None) -> list[str]:
        assert self._peca is not None and self._veiculo is not None
        if numero is not None:
            self.pendencias.adicionar("AMBIGUIDADE", f"{len(self._opcoes)} opções de {self._peca.nome.lower()} para "
                                                     f"{self._veiculo['descricao']}; escolha do usuário: {numero} "
                                                     f"({opcao.numero})")
        self._escolhida = opcao
        preco = preco_da_opcao(opcao)
        if preco is None:  # regra do usuário (2026-12-06): sem preço confiável, informa e não entra
            return self._sem_preco()
        if self._disponivel_efetivo(opcao) == 0:  # regra P21: sem estoque, informa e não entra (sem pedir quantidade)
            return self._sem_estoque()
        quantidade = interpretar_quantidade(self._peca.quantidade) if self._peca.quantidade else None
        if quantidade is not None and 1 <= quantidade <= QUANTIDADE_MAXIMA:
            return self._conferir_estoque(quantidade)
        if preco.conjunto:
            pergunta = formatar("M45", peca_escolhida=opcao.texto(), pecas_por_conjunto=str(preco.embalagem),
                                preco=reais(preco.valor))
        else:
            pergunta = formatar("M27", peca_escolhida=opcao.texto(), preco=reais(preco.valor))
        return self._perguntar(pergunta, "QUANTIDADE")

    def _sem_preco(self) -> list[str]:
        """M44: a opção escolhida não tem preço confiável e não entra no pedido; segue a fila."""
        opcao, peca = self._escolhida, self._peca
        assert opcao is not None and peca is not None
        valores = "; ".join(f"código {p.get('codigo_produto')}: PrecoProduto "
                            f"{(p.get('preco') or {}).get('original')!r}, QtdEmbalagem "
                            f"{(p.get('qtd_embalagem') or {}).get('original')!r}" for p in opcao.produtos)
        self.pendencias.adicionar("REVISÃO", f"preço não confirmado para {opcao.texto()} ({valores}): "
                                             f"a peça não entrou no pedido")
        self.pendencias.adicionar("INFORMATIVA", f"{peca.nome.lower()}: sem preço confirmado ({opcao.numero}); "
                                                 f"não entrou no pedido")
        self._peca, self._escolhida, self._opcoes, self._oferta = None, None, [], None
        return [formatar("M44", peca_escolhida=opcao.texto()), *self._proxima_peca()]

    # --- estoque (PRODUTO.QtdProduto, a quantidade disponível) ------------------------------------------------------

    @staticmethod
    def _mesma_opcao(a: Opcao, b: Opcao) -> bool:
        """Mesma peça (algum código do par em comum): as duas linhas disputam o mesmo estoque."""
        return bool(set(a.codigos_produto) & set(b.codigos_produto))

    def _disponivel_efetivo(self, opcao: Opcao, exceto: int | None = None) -> int:
        """O disponível da opção menos o que já está no pedido dela (a mesma peça pode ser pedida duas vezes).
        `exceto` é o índice de um item que não conta (o próprio item, num ajuste)."""
        no_pedido = sum(item.quantidade for i, item in enumerate(self._carrinho.itens)
                        if i != exceto and self._mesma_opcao(item.opcao, opcao))
        return max(opcao.disponivel() - no_pedido, 0)

    def _conferir_estoque(self, quantidade: int) -> list[str]:
        """Q ≤ disponível: inclui (M39). Disponível menor, mas positivo: oferece o disponível (M40)."""
        assert self._escolhida is not None
        disponivel = self._disponivel_efetivo(self._escolhida)
        if quantidade <= disponivel:
            return self._incluir(quantidade)
        if disponivel == 0:
            return self._sem_estoque()
        self._oferta = (quantidade, disponivel)
        return self._perguntar(formatar("M40", disponivel=self._quantas(disponivel),
                                        peca_escolhida=self._escolhida.texto()), "ACEITA_DISPONIVEL")

    def _responder_oferta(self, aceitou: bool, quantidade: int | None = None) -> list[str]:
        assert self._peca is not None and self._escolhida is not None and self._oferta is not None
        pedida, disponivel = self._oferta
        aceita = quantidade or disponivel
        self.pendencias.adicionar("INFORMATIVA", f"{self._peca.nome.lower()}: {self._escolhida.texto()} pedida {pedida}, "
                                                 f"disponível {disponivel}; o cliente "
                                                 f"{f'aceitou {aceita}' if aceitou else 'recusou'}")
        if aceitou:
            return self._incluir(aceita)
        return self._descartar_peca("quantidade disponível recusada")

    def _sem_estoque(self) -> list[str]:
        """M41: a peça escolhida não tem estoque e não entra no pedido; segue a fila."""
        opcao, peca = self._escolhida, self._peca
        assert opcao is not None and peca is not None
        nome = peca.nome.lower()
        if opcao.estoque_ausente():
            self.pendencias.adicionar("REVISÃO", f"quantidade disponível ausente para {opcao.texto()}: "
                                                 f"contada como sem estoque")
        self.pendencias.adicionar("INFORMATIVA", f"{nome}: sem estoque ({opcao.numero}); não entrou no pedido")
        self._peca, self._escolhida, self._opcoes, self._oferta = None, None, [], None
        return [formatar("M41", peca_escolhida=opcao.texto()), *self._proxima_peca()]

    def _incluir(self, quantidade: int) -> list[str]:
        opcao, peca, veiculo = self._escolhida, self._peca, self._veiculo
        assert opcao is not None and peca is not None and veiculo is not None
        alertas = alertas_dos_produtos(self._resposta_das_pecas(), opcao.codigos_produto)
        codigo = opcao.codigo_estoque()
        produto = next(p for p in opcao.produtos if p["codigo_produto"] == codigo)
        estoque = {"codigo_produto": codigo, "quantidade_disponivel": produto.get("quantidade_disponivel")}
        preco = self._preco_escolhido()
        item = ItemPedido(veiculo=dict(veiculo), peca_solicitada=peca.nome, opcao=opcao, quantidade=quantidade,
                          preco=preco, alertas=alertas, estoque=estoque)
        self._carrinho.adicionar(item)
        self._peca, self._escolhida, self._opcoes, self._oferta = None, None, [], None
        return [formatar("M39", peca_escolhida=opcao.texto(),
                         quantidade_do_item=descrever_quantidade(quantidade, preco.embalagem),
                         preco=preco.texto_inclusao(), total=reais(item.total)), *self._proxima_peca()]

    def _descartar_peca(self, motivo: str) -> list[str]:
        assert self._peca is not None
        nome = self._peca.nome.lower()
        self.pendencias.adicionar("INFORMATIVA", f"{nome}: não entrou no pedido ({motivo})")
        self._peca, self._escolhida, self._opcoes, self._oferta = None, None, [], None
        return [formatar("M37", peca=nome), *self._proxima_peca()]

    # --- respostas resolvidas pelo código ------------------------------------------------------------------------

    def _resolver_pedido(self, texto: str) -> list[str] | None:
        """Resposta curta ao estado do pedido; None quando a mensagem precisa da LLM."""
        curta = resposta_curta(texto)
        if self.estado == "ESCOLHA_PECA":
            bruto = texto.strip()
            if re.fullmatch(r"[0-9]{1,3}", bruto):  # só algarismos ASCII, como nas listas de motor
                indice = int(bruto) - 1
                if not 0 <= indice < len(self._opcoes):
                    return self._invalida()
                return self._escolher_opcao(self._opcoes[indice], indice + 1)
            if curta in NEGATIVAS:
                return self._descartar_peca("recusada pelo cliente")
            if curta in AFIRMATIVAS:  # "Alguma delas serve?" → "sim": com uma opção só, é ela
                if len(self._opcoes) == 1:
                    return self._escolher_opcao(self._opcoes[0], 1)
                return [self._pendente] if self._pendente else None  # várias: repete a lista, sem contar tentativa
            refinadas = refinar(texto, self._opcoes)
            if len(refinadas) == 1:
                return self._escolher_opcao(refinadas[0], self._opcoes.index(refinadas[0]) + 1)
            if refinadas and len(refinadas) < len(self._opcoes):
                self._opcoes = refinadas
                return self._perguntar(self._texto_opcoes(), "ESCOLHA_PECA")
            return None
        if self.estado == "QUANTIDADE":
            if curta in NEGATIVAS:
                return self._descartar_peca("recusada pelo cliente")
            quantidade = self._quantidade_da_resposta(texto)
            if quantidade is None:
                return None
            if 1 <= quantidade <= QUANTIDADE_MAXIMA:
                return self._conferir_estoque(quantidade)
            return self._invalida(self._texto_m33())
        if self.estado == "ACEITA_DISPONIVEL":
            if curta in AFIRMATIVAS:
                return self._responder_oferta(aceitou=True)
            if curta in NEGATIVAS:
                return self._responder_oferta(aceitou=False)
            palavras_resposta = curta.split()
            if palavras_resposta and palavras_resposta[0] in ("SIM", "S"):  # "sim, 87"
                palavras_resposta = palavras_resposta[1:]
            quantidade = self._quantidade_da_resposta(" ".join(palavras_resposta)) if palavras_resposta else None
            if quantidade is None:
                return None
            assert self._oferta is not None
            if 1 <= quantidade <= self._oferta[1]:
                return self._responder_oferta(aceitou=True, quantidade=quantidade)
            return self._invalida()  # acima do disponível (ou zero): repete a M40
        if self.estado == "MAIS_PECAS":
            if curta in ENCERRAR_PECAS:
                return self._fechar_veiculo()
            if curta in AFIRMATIVAS:  # depois da M35 (veículo não encontrado), pede o veículo junto com a peça
                encontrado = bool(self._ultimo and self._ultimo.get("encontrado"))
                faltantes = ["peca"] if encontrado else ["modelo", "ano", "peca"]
                return self._perguntar(formatar("M6", dados_faltantes=descrever_faltantes(faltantes)), "MAIS_PECAS")
            return None
        if self.estado in ("VALIDACAO", "AJUSTE"):
            ajustes = interpretar_ajustes(texto)
            if ajustes is not None:
                return self._ajustar(ajustes)
            if self.estado == "VALIDACAO":
                if curta in AFIRMATIVAS:
                    return self._confirmar()
                if curta in QUERO_AJUSTAR:
                    return self._perguntar(MENSAGENS["M32"], "AJUSTE")
            elif curta in TERMINEI_AJUSTE:
                return self._validar()
        return None

    def _quantidade_da_resposta(self, texto: str) -> int | None:
        """A quantidade, também com o nome da peça ou palavras de cortesia em volta: "2 bronzinas", "quantidade 2",
        "2 por favor". Os números nunca são descartados."""
        quantidade = interpretar_quantidade(texto)
        if quantidade is not None or self._peca is None or self._escolhida is None:
            return quantidade
        da_peca = set(palavras(self._peca.nome)) | set(palavras(self._escolhida.descricao))
        restantes = [p for p in resposta_curta(texto).split()
                     if p.isdigit() or not (p in ACOMPANHAM_QUANTIDADE or singularizar(p) in da_peca)]
        return interpretar_quantidade(" ".join(restantes)) if restantes else None

    def _responder_pedido(self, interpretacao: Interpretacao, texto: str) -> list[str]:
        """Mensagem que o código não resolveu: pedido novo (segue como no estado LIVRE, o carrinho fica), pergunta
        aceitável (respondida, e a pergunta pendente se repete) ou tentativa inválida."""
        novo = interpretacao.compreensivel and interpretacao.intencao != "fora_do_tema" and bool(
            interpretacao.pecas_gerais or any(v.modelo or v.ano or v.motorizacao or v.combustivel or v.pecas
                                              for v in interpretacao.veiculos))
        if novo:
            pendentes = ([self._peca] if self.estado in ESTADOS_DA_PECA and self._peca else [])
            for peca in [*pendentes, *self._fila_pecas]:
                self.pendencias.adicionar("INFORMATIVA",
                                          f"{peca.nome.lower()}: não entrou no pedido (pedido novo antes da escolha)")
            self._peca, self._escolhida, self._opcoes, self._fila_pecas, self._oferta = None, None, [], [], None
            self._liberar()
            return self._livre(interpretacao, texto)
        if interpretacao.compreensivel and interpretacao.perguntas:
            respostas = [r for pergunta in interpretacao.perguntas for r in self._responder_pergunta(pergunta)]
            if respostas and self._pendente:
                return [*respostas, self._pendente]
        return self._invalida()

    def _repeticao(self) -> str | None:
        """O que se repete numa tentativa inválida: na quantidade, a M33; nos outros estados, a pergunta pendente."""
        return self._texto_m33() if self.estado == "QUANTIDADE" else self._pendente

    def _desistir_pedido(self) -> list[str]:
        """3ª tentativa inválida seguida num estado do pedido."""
        if self.estado in ESTADOS_DA_PECA:
            return self._descartar_peca("3 tentativas inválidas")
        if self.estado == "MAIS_PECAS":
            return self._fechar_veiculo()
        if self.estado == "VALIDACAO":
            self.pendencias.adicionar("INFORMATIVA", "pedido não confirmado (3 tentativas inválidas); continua em aberto")
            self._liberar()
            return [MENSAGENS["M38"]]
        return self._validar()  # AJUSTE

    # --- fechamento ----------------------------------------------------------------------------------------------

    def _fechar_veiculo(self) -> list[str]:
        """Fim das peças do veículo: o próximo da fila da M18 (M19), a validação ou o pedido vazio."""
        self._liberar()
        if self._fila:
            self._pedido = self._fila.pop(0)
            return [formatar("M19", dados_do_veiculo=self._pedido.descrever()), *self._continuar()]
        if not self._carrinho.vazio:
            return self._validar()
        return [MENSAGENS["M36"]]

    def _validar(self) -> list[str]:
        return self._perguntar(formatar("M30", itens="\n".join(self._carrinho.linhas()),
                                        total=reais(self._carrinho.total())), "VALIDACAO")

    def _ajustar(self, ajustes: list[tuple[str, int, int | None]]) -> list[str]:
        itens = self._carrinho.itens
        for acao, numero, quantidade in ajustes:  # comando inválido (item ou quantidade fora da faixa): repete
            if not 1 <= numero <= len(itens) or (
                    acao == "alterar" and not (quantidade is not None and 1 <= quantidade <= QUANTIDADE_MAXIMA)):
                return self._invalida()
        # o pedido como vai ficar depois de TODOS os comandos da mensagem
        removidos = {numero for acao, numero, _ in ajustes if acao == "remover"}
        novas = {numero: quantidade for acao, numero, quantidade in ajustes if acao == "alterar" and quantidade}
        resultado = {i: novas.get(i, item.quantidade) for i, item in enumerate(itens, start=1) if i not in removidos}
        for numero, quantidade in novas.items():  # aumento que estoura o disponível da peça: M42, e nada muda
            item = itens[numero - 1]
            if numero in removidos or quantidade <= item.quantidade:
                continue
            total = sum(q for i, q in resultado.items() if self._mesma_opcao(itens[i - 1].opcao, item.opcao))
            if total > item.opcao.disponivel():
                embalagem = item.preco.embalagem
                return [formatar("M42", quantidade=descrever_quantidade(quantidade, embalagem, curta=True),
                                 peca_escolhida=item.opcao.texto(), n=str(numero),
                                 quantidade_anterior=descrever_quantidade(item.quantidade, embalagem, curta=True)),
                        *self._validar()]
        if not self._carrinho.aplicar(ajustes):
            return self._invalida()
        if self._carrinho.vazio:
            self.pendencias.adicionar("INFORMATIVA", "pedido esvaziado pelo cliente nos ajustes")
            self._liberar()
            return [MENSAGENS["M36"]]
        return self._validar()

    def _confirmar(self) -> list[str]:
        """Grava o JSON do pedido e, ao lado, o MD para os vendedores (nunca sobrescreve: se um dos dois já existir,
        nenhum é gravado) e zera o carrinho. Só o MD traz nome e telefone (exceção do usuário, 2026-12-07)."""
        caminho = self.registro.caminho
        assert caminho is not None
        self._pedidos_gravados += 1
        numero = self._pedidos_gravados
        arquivo = caminho.with_name(f"{caminho.stem}_pedido_{numero}.json")
        arquivo_md = arquivo.with_suffix(".md")
        dados = self._carrinho.para_json(caminho.name, numero, self.registro.agora().isoformat(timespec="seconds"))
        texto_json = json.dumps(dados, ensure_ascii=False, indent=2)
        texto_md = pedido_em_markdown(dados, self._nome, self._telefone)
        with arquivo.open("x", encoding="utf-8") as saida:
            try:
                saida_md = arquivo_md.open("x", encoding="utf-8")
            except BaseException:
                saida.close()
                arquivo.unlink()
                raise
            with saida_md:
                saida.write(texto_json)
                saida_md.write(texto_md)
        total = len(self._carrinho.itens)
        self.pendencias.adicionar("INFORMATIVA", f"pedido {numero} confirmado: {arquivo.name} e {arquivo_md.name} "
                                                 f"({total} {'item' if total == 1 else 'itens'})")
        self._carrinho = Carrinho()
        self._liberar()
        return [MENSAGENS["M31"]]

    def _registrar_pedido_aberto(self) -> None:
        """Ao encerrar a sessão: a escolha em andamento e o pedido não confirmado vão para as pendências."""
        if self.estado in ESTADOS_DA_PECA and self._peca:
            self.pendencias.adicionar("INFORMATIVA",
                                      f"{self._peca.nome.lower()}: escolha não concluída (sessão encerrada)")
        if not self._carrinho.vazio:
            self.pendencias.adicionar("INFORMATIVA", "pedido não confirmado (sessão encerrada): "
                                      + "; ".join(self._carrinho.linhas()))
