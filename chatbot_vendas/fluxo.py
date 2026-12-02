"""Máquina de estados da conversa (skill do projeto): decide tudo e responde só com o catálogo M1 a M39.

Sem entrada nem saída: recebe o texto do usuário e devolve as mensagens. A LLM (Interpretador) só interpreta, e
cada valor que ela extrai é conferido contra o texto do usuário antes de ser usado. Nome e telefone são tratados
pelo código e mascarados antes de qualquer chamada à LLM. Respostas às listas (número, código, cilindrada...) são
resolvidas pelo código antes de recorrer à LLM. Depois da M10, os estados do pedido (fase realizar_pedido) ficam
em chatbot_vendas.realizar_pedido.etapas.
"""

import copy
import json
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Protocol

from chatbot_vendas.api import ClienteApi
from chatbot_vendas.compatibilidade import candidatos_compativeis, extrair_atributos
from chatbot_vendas.conferencia import aparece_no_texto, classificar_ano, mascarar, trecho_no_texto
from chatbot_vendas.entrada import limpar_entrada, limpar_saida
from chatbot_vendas.erros import FalhaTecnica
from chatbot_vendas.identificacao import extrair_identificacao
from chatbot_vendas.interpretacao import Interpretacao, Interpretador, PecaPedida, PerguntaAceitavel, VeiculoPedido
from chatbot_vendas.mensagens import MENSAGENS, dados_do_veiculo, descrever_faltantes, formatar, juntar, lista_numerada
from chatbot_vendas.pendencias import Pendencias
from chatbot_vendas.realizar_pedido.etapas import ESTADOS_DO_PEDIDO, EtapasPedido
from chatbot_vendas.registro import Registro
from chatbot_vendas.selecao import aplicar_p17, descricao_aplicacao
from chatbot_vendas.texto import normalizar

FORNECEDOR = "RIOSULENSE"
ALERTAS_NAO_ENCONTRADO = ("MODELO_NAO_ENCONTRADO", "ANO_FORA_DO_INTERVALO", "COMBUSTIVEL_NAO_ENCONTRADO",
                          "FABRICANTE_NAO_ENCONTRADO", "FABRICANTE_SEM_VEICULOS")
LIMITE_TENTATIVAS = 3
LIMITE_MENSAGEM = 500  # caracteres, depois da limpeza; acima disso, M25 sem chamar a LLM
ESTADOS_DE_LISTA = ("ESCOLHA_VEICULO", "ESCOLHA_MOTOR", "ESCOLHA_COMBUSTIVEL")
# Respostas negativas às listas de motor e de combustível, reconhecidas pelo código (M20 sem chamar a LLM)
RESPOSTAS_NEGATIVAS = {"NAO", "NAO SEI", "SEI LA", "NENHUM", "NENHUMA", "NENHUM DESSES", "NENHUMA DESSAS",
                       "NENHUM DELES", "NENHUMA DELAS", "NAO E NENHUM DESSES", "NAO E NENHUMA DESSAS"}


class ConfirmadorVeiculo(Protocol):
    """Ponto de encaixe da FIPE: só pode gerar pendências [FIPE], nunca mudar a resposta."""

    def confirmar(self, veiculo: dict) -> list[tuple[str, str]]: ...


@dataclass
class Pedido:
    modelo: str | None = None
    ano: int | None = None
    ano_invalido: bool = False
    motorizacao: str | None = None
    combustivel: str | None = None
    pecas: list[PecaPedida] = field(default_factory=list)

    def faltantes(self) -> list[str]:
        return [campo for campo, valor in (("modelo", self.modelo), ("ano", self.ano), ("peca", self.pecas))
                if not valor]

    def contexto(self) -> dict:
        return {"modelo": self.modelo, "ano": self.ano, "motorizacao": self.motorizacao,
                "combustivel": self.combustivel, "pecas": [p.nome for p in self.pecas]}

    def descrever(self) -> str:
        """{dados do veículo} com o que o usuário informou (itens da M18 e M19)."""
        motor = normalizar(self.motorizacao) if self.motorizacao else None
        combustivel = normalizar(self.combustivel) if self.combustivel else None
        if self.ano:
            return dados_do_veiculo(normalizar(self.modelo or ""), self.ano, motorizacao=motor, combustivel=combustivel)
        return ", ".join(p for p in (normalizar(self.modelo or ""), f"motor {motor}" if motor else None, combustivel) if p)


def _tem_dado(veiculo: VeiculoPedido) -> bool:
    return any((veiculo.modelo, veiculo.ano, veiculo.motorizacao, veiculo.combustivel, veiculo.pecas))


def _tem_veiculo(veiculo: VeiculoPedido | None) -> bool:
    return bool(veiculo and any((veiculo.modelo, veiculo.ano, veiculo.motorizacao, veiculo.combustivel)))


class Conversa(EtapasPedido):
    def __init__(self, interpretador: Interpretador, api: ClienteApi, registro: Registro,
                 confirmador: ConfirmadorVeiculo | None = None) -> None:
        self._interpretador = interpretador
        self._api = api
        self.registro = registro
        self._confirmador = confirmador
        self.pendencias = Pendencias()
        self.estado = "IDENTIFICACAO"
        self._nome: str | None = None
        self._telefone: str | None = None
        self._fabricantes: dict[str, int] | None = None
        self._pedido: Pedido | None = None
        self._fila: list[Pedido] = []
        self._busca: dict | None = None
        self._lista: list = []
        self._lista_aberta: list[dict] | None = None
        self._candidato: dict | None = None
        self._ultimo: dict | None = None
        self._pendente: str | None = None
        self._tentativas = 0
        self._iniciar_estado_do_pedido()

    # --- interface ----------------------------------------------------------------------------------------------

    def iniciar(self) -> list[str]:
        self.registro.abrir()
        return self._enviar([MENSAGENS["M1"], MENSAGENS["M2"]])

    _ESTADO_DA_CONVERSA = ("pendencias", "estado", "_nome", "_telefone", "_fabricantes", "_pedido", "_fila", "_busca",
                           "_lista", "_lista_aberta", "_candidato", "_ultimo", "_pendente", "_tentativas",
                           "_veiculo", "_fila_pecas", "_peca", "_opcoes", "_aproximado", "_escolhida", "_carrinho",
                           "_pedidos_gravados", "_pecas_por_aplicacoes", "_oferta")

    def responder(self, texto: str) -> list[str]:
        """Uma rodada é uma transação: se falhar no meio, o estado volta ao de antes da mensagem (M22)."""
        texto = limpar_entrada(texto)  # antes de gravar e de processar: sem caracteres de controle
        self.registro.escrever("Usuário", texto)
        salvo = copy.deepcopy({nome: getattr(self, nome) for nome in self._ESTADO_DA_CONVERSA})
        try:
            respostas = self._processar(texto)
        except Exception as erro:  # FalhaTecnica ou defeito: sem traceback para o usuário, sem perder a conversa
            for nome, valor in salvo.items():
                setattr(self, nome, valor)
            self.pendencias.adicionar("FALHA", str(erro) if isinstance(erro, FalhaTecnica) else type(erro).__name__)
            respostas = [MENSAGENS["M22"]]
        return self._enviar(respostas)

    def encerrar(self) -> Path:
        if self.estado == "COLETA" and self._pedido:
            for campo in self._pedido.faltantes():
                self.pendencias.adicionar("DADO AUSENTE", f"{descrever_faltantes([campo])}: nunca informado")
        elif self.estado in ("ESCOLHA_MOTOR", "ESCOLHA_COMBUSTIVEL"):
            tipo = "motores" if self.estado == "ESCOLHA_MOTOR" else "combustíveis"
            self.pendencias.adicionar("AMBIGUIDADE", f"{len(self._lista)} {tipo} candidatos para "
                                                     f"{self._rotulo_busca()}; não resolvida (sessão encerrada)")
        self._registrar_pedido_aberto()
        return self.registro.fechar(self.pendencias.linhas())

    # --- apoio --------------------------------------------------------------------------------------------------

    def _enviar(self, mensagens: list[str]) -> list[str]:
        mensagens = [limpar_saida(m) for m in mensagens]  # defesa em profundidade: nada de controle no terminal/TXT
        for mensagem in mensagens:
            self.registro.escrever("Chatbot", mensagem)
        return mensagens

    def _registrar(self, resposta: dict) -> dict:
        self.pendencias.registrar_resposta(resposta)
        return resposta

    def _interpretar(self, texto: str) -> tuple[Interpretacao, str]:
        mascarado = mascarar(texto, self._nome, self._telefone)
        dados = self._pedido.contexto() if self._pedido else {}
        contexto = f"estado={self.estado}; dados={json.dumps(dados, ensure_ascii=False)}"
        return self._conferir(self._interpretador.interpretar(mascarado, contexto), mascarado), mascarado

    @staticmethod
    def _conferir(interpretacao: Interpretacao, texto: str) -> Interpretacao:
        """Troca cada valor extraído pelo trecho do texto do usuário que ele corresponde, ou descarta. O ano fica só se
        estiver escrito no texto (a validação dos 4 algarismos é de classificar_ano): a LLM recebe o pedido atual no
        contexto e pode repeti-lo, e um ano repetido não pode parecer um veículo novo. Assim, nada escrito pela LLM
        chega a uma resposta nem decide o fluxo."""

        def manter(valor: str | None) -> str | None:
            return trecho_no_texto(valor, texto) if valor else None

        def ano(valor: str | None) -> str | None:
            return valor if valor and classificar_ano(valor, texto)[0] != "ausente" else None

        def pecas(lista: list[PecaPedida]) -> list[PecaPedida]:
            return [PecaPedida(nome=nome, quantidade=manter(p.quantidade)) for p in lista if (nome := manter(p.nome))]

        veiculos = [v.model_copy(update={"modelo": manter(v.modelo), "ano": ano(v.ano),
                                         "motorizacao": manter(v.motorizacao), "combustivel": manter(v.combustivel),
                                         "pecas": pecas(v.pecas)})
                    for v in interpretacao.veiculos]
        perguntas = [p.model_copy(update={"nome": manter(p.nome)}) for p in interpretacao.perguntas]
        perguntas = [p for p in perguntas if p.nome or p.tipo in ("tipo_de_pergunta", "fornecedor")]
        return interpretacao.model_copy(update={
            "veiculos": veiculos, "perguntas": perguntas,
            "pecas_gerais": pecas(interpretacao.pecas_gerais),
        })

    def _carregar_fabricantes(self) -> dict[str, int]:
        if self._fabricantes is None:
            dados = self._registrar(self._api.fabricantes()).get("dados") or []
            self._fabricantes = {(f["descricao"] or {}).get("normalizado"): f.get("quantidade_aplicacoes", 0)
                                 for f in dados if (f.get("descricao") or {}).get("normalizado")}
        return self._fabricantes

    def _separar_fabricante(self, modelo: str) -> tuple[str | None, str | None]:
        """Um nome só é fabricante se estiver em /v1/fabricantes; o resto é o modelo, na ordem do usuário."""
        palavras = normalizar(modelo).split()
        for nome in sorted(self._carregar_fabricantes(), key=len, reverse=True):
            partes = nome.split()
            for i in range(len(palavras) - len(partes) + 1):
                if palavras[i:i + len(partes)] == partes:
                    return " ".join(palavras[:i] + palavras[i + len(partes):]) or None, nome
        return " ".join(palavras) or None, None

    def _perguntar(self, mensagem: str, estado: str) -> list[str]:
        """Faz uma pergunta que fica pendente (M6, M23, M8, M9, M18) e zera as tentativas inválidas."""
        self.estado, self._pendente, self._tentativas = estado, mensagem, 0
        return [mensagem]

    def _invalida(self, resposta: str | None = None) -> list[str]:
        """Mensagem que não responde à pergunta pendente: repete a pergunta (ou `resposta`); na 3ª seguida, encerra."""
        self._tentativas += 1
        if self._tentativas >= LIMITE_TENTATIVAS:
            return self._desistir()
        repeticao = resposta or self._repeticao()
        assert repeticao is not None
        return [repeticao]

    def _rotulo_busca(self) -> str:
        consulta = (self._busca or {}).get("consulta") or {}
        modelo = (consulta.get("modelo") or {}).get("normalizado") or ""
        ano = (consulta.get("ano") or {}).get("normalizado") or ""
        return f"{modelo} {ano}".strip()

    def _desistir(self) -> list[str]:
        if self.estado in ESTADOS_DO_PEDIDO:
            return self._desistir_pedido()
        if self.estado in ("ESCOLHA_MOTOR", "ESCOLHA_COMBUSTIVEL"):
            tipo = "motores" if self.estado == "ESCOLHA_MOTOR" else "combustíveis"
            self.pendencias.adicionar("AMBIGUIDADE",
                                      f"{len(self._lista)} {tipo} candidatos para {self._rotulo_busca()}; não resolvida")
            aberta = list(self._lista) if self.estado == "ESCOLHA_MOTOR" and not self._fila else None
            mensagens = self._concluir([MENSAGENS["M20"]])
            # sem veículo pendente, a lista fica aberta por uma mensagem (também depois da M35)
            self._lista_aberta = aberta if self.estado in ("LIVRE", "MAIS_PECAS") else None
            return mensagens
        if self.estado == "ESCOLHA_VEICULO":  # M18 sem escolha: encerra todos, sem seguir para o próximo (M19)
            veiculos = juntar([p.descrever() for p in self._fila])
            self.pendencias.adicionar("AMBIGUIDADE", f"veículos informados: {veiculos}; nenhum escolhido")
            self._fila = []
            return self._concluir([MENSAGENS["M24"]])
        if self._pedido:
            for campo in self._pedido.faltantes():
                self.pendencias.adicionar("DADO AUSENTE", f"{descrever_faltantes([campo])}: não informado")
        return self._concluir([MENSAGENS["M24"]])

    # --- estados ------------------------------------------------------------------------------------------------

    def _processar(self, texto: str) -> list[str]:
        lista_aberta, self._lista_aberta = self._lista_aberta, None  # aberta por uma mensagem, qualquer que seja
        if len(texto) > LIMITE_MENSAGEM:
            if self.estado == "COLETA" or self.estado in ESTADOS_DE_LISTA or self.estado in ESTADOS_DO_PEDIDO:
                return self._invalida(MENSAGENS["M25"])
            return [MENSAGENS["M25"]]
        if self.estado == "IDENTIFICACAO":
            return self._identificar(texto)
        if self.estado in ESTADOS_DE_LISTA:
            resolvido = self._resolver_lista(texto)
            if resolvido is not None:
                return resolvido
        if self.estado in ESTADOS_DO_PEDIDO:
            resolvido = self._resolver_pedido(texto)
            if resolvido is not None:
                return resolvido
        if not texto.strip():
            return self._invalida() if self.estado != "LIVRE" else [MENSAGENS["M4"]]
        if self.estado in ("LIVRE", "MAIS_PECAS") and lista_aberta:
            interpretacao, mascarado = self._interpretar(texto)
            if not any(v.modelo or v.ano for v in interpretacao.veiculos):  # sem outro veículo: responde à lista
                resolvido = self._resolver_lista_aberta(texto, lista_aberta)
                if resolvido is not None:
                    return resolvido
            if self.estado == "MAIS_PECAS":
                return self._responder_pedido(interpretacao, mascarado)
            return self._livre(interpretacao, mascarado)
        interpretacao, mascarado = self._interpretar(texto)
        if self.estado == "COLETA":
            return self._coletar(interpretacao, mascarado)
        if self.estado in ESTADOS_DE_LISTA:
            return self._responder_lista(interpretacao, mascarado)
        if self.estado in ESTADOS_DO_PEDIDO:
            return self._responder_pedido(interpretacao, mascarado)
        return self._livre(interpretacao, mascarado)

    def _identificar(self, texto: str) -> list[str]:
        identificacao = extrair_identificacao(texto)
        self._nome = self._nome or identificacao.nome
        if identificacao.telefone:
            self._telefone = identificacao.telefone
        if not self._telefone and identificacao.telefone_invalido:
            return [MENSAGENS["M21"]]
        faltam = [campo for campo, valor in (("nome", self._nome), ("telefone", self._telefone)) if not valor]
        if faltam:
            return [formatar("M6", dados_faltantes=descrever_faltantes(faltam))]
        self.estado = "LIVRE"
        return [MENSAGENS["M3"]]

    def _livre(self, interpretacao: Interpretacao, texto: str) -> list[str]:
        if not interpretacao.compreensivel:
            return [MENSAGENS["M4"]]
        respostas = [r for pergunta in interpretacao.perguntas for r in self._responder_pergunta(pergunta)]
        if interpretacao.intencao == "fora_do_tema":  # ex.: peça que não é de motor, mesmo com veículo: M5
            return [*respostas, MENSAGENS["M5"]]
        tem_pedido = (interpretacao.intencao in ("pedido", "correcao") or interpretacao.pecas_gerais
                      or any(_tem_dado(v) for v in interpretacao.veiculos))
        if tem_pedido:
            respostas += self._novo_pedido(interpretacao, texto)
        if respostas:
            return respostas
        if interpretacao.intencao == "fora_do_tema":
            return [MENSAGENS["M5"]]
        if interpretacao.intencao == "saudacao":
            return [MENSAGENS["M3"]]
        return [MENSAGENS["M4"]]

    def _responder_pergunta(self, pergunta: PerguntaAceitavel) -> list[str]:
        nome = normalizar(pergunta.nome) if pergunta.nome else None
        if pergunta.tipo == "tipo_de_pergunta":
            return [MENSAGENS["M12"]]
        if pergunta.tipo == "modelo":
            return self._responder_modelo(pergunta.nome) if pergunta.nome else []
        if pergunta.tipo in ("fabricante", "fabricante_ou_fornecedor") and nome:
            fabricantes = self._carregar_fabricantes()
            if pergunta.tipo == "fabricante" or nome in fabricantes:
                return [formatar("M14" if fabricantes.get(nome, 0) > 0 else "M15", fabricante=nome)]
        prefixo = "" if not nome else ("Sim. " if nome == FORNECEDOR else "Não. ")
        return [prefixo + MENSAGENS["M13"]]

    def _responder_modelo(self, modelo: str) -> list[str]:
        aplicacoes = self._registrar(self._api.veiculos(modelo)).get("dados") or []
        if not aplicacoes:
            return [formatar("M17", modelo=normalizar(modelo))]
        if any((a.get("correspondencia") or {}).get("confianca") == "alta" for a in aplicacoes):
            return [formatar("M16", modelo=normalizar(modelo))]
        descricao = (aplicacoes[0].get("descricao") or {}).get("normalizado") or normalizar(modelo)
        return [formatar("M16", modelo=descricao)]

    # --- pedido -------------------------------------------------------------------------------------------------

    def _novo_pedido(self, interpretacao: Interpretacao, texto: str) -> list[str]:
        veiculos = [v for v in interpretacao.veiculos if _tem_dado(v)]
        if len(veiculos) > 1:
            self._pedido = None  # nada (correção, desistência) pode recair sobre o veículo anterior
            self._fila = []
            for v in veiculos:
                pedido = Pedido()
                self._preencher(pedido, v, interpretacao.pecas_gerais, texto)
                self._fila.append(pedido)
            itens = [p.descrever() for p in self._fila]
            return self._perguntar(lista_numerada(MENSAGENS["M18"], itens), "ESCOLHA_VEICULO")
        veiculo = veiculos[0] if veiculos else None
        pecas_novas = [*(veiculo.pecas if veiculo else []), *interpretacao.pecas_gerais]
        if self._ultimo and pecas_novas and not _tem_veiculo(veiculo):  # "e o pistão?": mesmo veículo
            if self._ultimo.get("encontrado"):
                return self._reaproveitar_veiculo(pecas_novas)
            self._pedido = replace(self._ultimo["pedido"], pecas=pecas_novas)
            return self._continuar()
        self._pedido = Pedido()
        self._preencher(self._pedido, veiculo, interpretacao.pecas_gerais, texto)
        if self._ultimo and not self._pedido.pecas and veiculo and veiculo.modelo:  # "e para o Kicks?"
            self._pedido.pecas = list(self._ultimo["pedido"].pecas)
        return self._continuar()

    def _reaproveitar_veiculo(self, pecas: list[PecaPedida]) -> list[str]:
        """Peça nova sem veículo ("e o pistão?"): busca no veículo já identificado, sem identificá-lo de novo."""
        assert self._ultimo is not None
        self._pedido = replace(self._ultimo["pedido"], pecas=list(pecas))
        self._ultimo["pedido"] = self._pedido
        self._veiculo = self._ultimo["veiculo"]
        return self._iniciar_pecas(pecas)

    @staticmethod
    def _preencher(pedido: Pedido, veiculo: VeiculoPedido | None, pecas_gerais: list[str], texto: str,
                   sobrescrever: bool = False) -> bool:
        """Preenche o pedido com os valores conferidos; devolve se algum dado válido entrou."""
        mudou = False

        def usar(atual, novo):
            nonlocal mudou
            if novo and (sobrescrever or not atual):
                mudou = True
                return novo
            return atual

        if veiculo:
            pedido.modelo = usar(pedido.modelo, veiculo.modelo)
            situacao, ano = classificar_ano(veiculo.ano, texto)
            if situacao == "ok":
                pedido.ano = usar(pedido.ano, ano)
                pedido.ano_invalido = False if pedido.ano else pedido.ano_invalido
            elif situacao == "algarismos" and not pedido.ano:
                pedido.ano_invalido = True
            pedido.motorizacao = usar(pedido.motorizacao, veiculo.motorizacao)
            pedido.combustivel = usar(pedido.combustivel, veiculo.combustivel)
            pedido.pecas = usar(pedido.pecas, list(veiculo.pecas))
        pedido.pecas = usar(pedido.pecas, list(pecas_gerais))
        return mudou

    def _continuar(self) -> list[str]:
        pedido = self._pedido
        assert pedido is not None
        faltam = pedido.faltantes()
        if not faltam:
            return self._buscar()
        if faltam == ["ano"] and pedido.ano_invalido:
            return self._perguntar(MENSAGENS["M23"], "COLETA")
        return self._perguntar(formatar("M6", dados_faltantes=descrever_faltantes(faltam)), "COLETA")

    def _coletar(self, interpretacao: Interpretacao, texto: str) -> list[str]:
        assert self._pedido is not None
        if interpretacao.intencao == "nao_sei":
            return self._desistir()
        veiculo = interpretacao.veiculos[0] if interpretacao.veiculos else None
        mudou = self._preencher(self._pedido, veiculo, interpretacao.pecas_gerais, texto,
                                sobrescrever=interpretacao.intencao == "correcao")
        if mudou or (self._pedido.ano_invalido and self._pendente != MENSAGENS["M23"]):
            return self._continuar()
        return self._invalida()

    def _informado(self, consulta: dict, pedido: Pedido) -> str:
        """{dados do veículo} da M7: o que o usuário informou, como a API ecoa em `consulta`."""

        def eco(campo: str):
            return (consulta.get(campo) or {}).get("normalizado")

        return dados_do_veiculo(eco("modelo") or normalizar(pedido.modelo or ""), eco("ano") or pedido.ano or "",
                                eco("fabricante"), normalizar(pedido.motorizacao) if pedido.motorizacao else None,
                                eco("combustivel"))

    def _buscar(self) -> list[str]:
        pedido = self._pedido
        assert pedido is not None and pedido.modelo and pedido.ano
        modelo, fabricante = self._separar_fabricante(pedido.modelo)
        if not modelo:
            pedido.modelo = None
            return self._continuar()
        resposta = self._registrar(self._api.motorizacoes(modelo, pedido.ano, fabricante, pedido.combustivel))
        dados = resposta.get("dados") or {}
        consulta = resposta.get("consulta") or {}
        candidatos = dados.get("candidatos") or []
        self._busca = {"dados": dados, "consulta": consulta, "somente_baixa": False, "modelo": modelo,
                       "fabricante": fabricante, "alertas": resposta.get("alertas") or []}
        if not candidatos:
            for alerta in resposta.get("alertas") or []:
                if alerta.get("codigo") in ALERTAS_NAO_ENCONTRADO:
                    self.pendencias.adicionar("INFORMATIVA", f"{alerta['codigo']}: {alerta.get('mensagem', '')}")
            return self._concluir([formatar("M7", dados_do_veiculo=self._informado(consulta, pedido))])
        selecao = aplicar_p17(dados)
        candidatos = selecao.candidatos
        self._busca["somente_baixa"] = selecao.somente_baixa
        if pedido.motorizacao:
            codigos = [c for cand in candidatos for c in cand["motor"].get("codigos") or []]
            atributos = extrair_atributos(pedido.motorizacao, codigos)
            compativeis = [] if atributos.vazio else candidatos_compativeis(candidatos, atributos)
            if not compativeis:
                chaves = ", ".join(c["chave_motor"] for c in candidatos)
                self.pendencias.adicionar("INFORMATIVA", f"motorização informada sem candidato compatível: "
                                                         f"{pedido.motorizacao} (candidatos: {chaves})")
                return self._concluir([formatar("M7", dados_do_veiculo=self._informado(consulta, pedido))])
            candidatos = compativeis
        if len(candidatos) > 1:
            self._lista = candidatos
            return self._perguntar(lista_numerada(MENSAGENS["M8"], [self._texto_motor(c) for c in candidatos]),
                                   "ESCOLHA_MOTOR")
        return self._definir_motor(candidatos[0])

    @staticmethod
    def _texto_motor(candidato: dict) -> str:
        return candidato["motorizacoes_originais"][0]["original"]

    def _definir_motor(self, candidato: dict) -> list[str]:
        self._candidato = candidato
        combustiveis = candidato.get("combustiveis") or []
        if len(combustiveis) > 1:
            self._lista = combustiveis
            return self._perguntar(lista_numerada(MENSAGENS["M9"], combustiveis), "ESCOLHA_COMBUSTIVEL")
        return self._encontrado(candidato, combustiveis[0] if combustiveis else None)

    def _encontrado(self, candidato: dict, combustivel: str | None) -> list[str]:
        assert self._busca is not None and self._pedido is not None
        dados, consulta = self._busca["dados"], self._busca["consulta"]
        codigos = candidato.get("codigos_aplicacao") or []
        fabricante = next((a["fabricante"]["normalizado"] for a in dados.get("aplicacoes") or []
                           if a["codigo_aplicacao"] in codigos and (a.get("fabricante") or {}).get("normalizado")),
                          None)
        if self._busca["somente_baixa"] and codigos:
            modelo = descricao_aplicacao(dados, codigos[0])
        else:
            modelo = (consulta.get("modelo") or {}).get("normalizado") or ""
        ano = (consulta.get("ano") or {}).get("normalizado") or ""
        veiculo = dados_do_veiculo(modelo, ano, fabricante, self._texto_motor(candidato), combustivel)
        codigos_pecas, aplicacoes, alertas_veiculo = self._aplicacoes_das_pecas(candidato)
        self._veiculo = {
            "descricao": veiculo, "fabricante": fabricante, "modelo": modelo, "ano": ano,
            "chave_motor": candidato["chave_motor"], "motorizacao": self._texto_motor(candidato),
            "combustivel": combustivel, "codigos_aplicacao": codigos_pecas,
            "motorizacoes_originais": candidato.get("motorizacoes_originais") or [],
            "aplicacoes": aplicacoes,  # as linhas de APLICACAO da API, cada valor com a evidência
            "alertas": alertas_veiculo,  # ex.: COMBUSTIVEL_CONFLITANTE, que continua exigindo revisão
            "origem": {
                "descricao": "montada pelo chatbot com os valores abaixo (M10)",
                "fabricante": "aplicacoes[].fabricante (API)",
                "modelo": ("aplicacoes[].descricao (API; correspondência só de confiança baixa)"
                           if self._busca["somente_baixa"] else
                           "consulta.modelo: informado pelo usuário, normalizado pela API"),
                "ano": "consulta.ano: informado pelo usuário, normalizado pela API",
                "motorizacao": "motorizacoes_originais[0] (API)",
                "combustivel": "aplicacoes[].combustivel (API); escolhido pelo usuário quando havia mais de um",
            },
        }
        if self._confirmador:
            confirmacao = {"fabricante": fabricante, "modelo": modelo, "ano": ano, "combustivel": combustivel,
                           "chave_motor": candidato["chave_motor"], "codigos_aplicacao": codigos}
            for _categoria, texto in self._confirmador.confirmar(confirmacao):
                self.pendencias.adicionar("FIPE", texto)
        self._ultimo = {"pedido": self._pedido, "encontrado": True, "veiculo": self._veiculo}
        self.estado, self._lista, self._pendente, self._tentativas = "LIVRE", [], None, 0
        return [formatar("M10", dados_do_veiculo=veiculo), *self._iniciar_pecas(self._pedido.pecas)]

    def _aplicacoes_das_pecas(self, candidato: dict) -> tuple[list[int], list[dict], list[dict]]:
        """As aplicações da busca de peças. Decisão do usuário: com combustível conflitante na base (o mesmo motor
        em combustíveis diferentes), todas as do motor. Um candidato só tem mais de um combustível nesse caso; com
        o combustível informado no pedido, a busca veio filtrada, e uma consulta sem o filtro revela o conflito.
        Devolve os códigos, as aplicações (com evidência) e os alertas de conflito desse motor."""
        assert self._busca is not None and self._pedido is not None
        codigos = list(candidato.get("codigos_aplicacao") or [])
        combustiveis = candidato.get("combustiveis") or []
        dados, alertas = self._busca["dados"], self._busca["alertas"]
        if len(combustiveis) <= 1 and self._pedido.combustivel:
            resposta = self._registrar(self._api.motorizacoes(self._busca["modelo"], self._pedido.ano,
                                                              self._busca["fabricante"]))
            mesmo = next((c for c in aplicar_p17(resposta.get("dados") or {}).candidatos
                          if c["chave_motor"] == candidato["chave_motor"]), None)
            if mesmo and len(mesmo.get("combustiveis") or []) > 1:
                codigos, combustiveis = list(mesmo["codigos_aplicacao"]), mesmo["combustiveis"]
                dados, alertas = resposta.get("dados") or {}, resposta.get("alertas") or []
        if len(combustiveis) > 1:
            self.pendencias.adicionar("INFORMATIVA", f"combustível conflitante na base para {candidato['chave_motor']} "
                                                     f"({', '.join(combustiveis)}): peças buscadas em todos os "
                                                     f"registros do motor")
        aplicacoes = [a for a in dados.get("aplicacoes") or [] if a.get("codigo_aplicacao") in codigos]
        conflito = [a for a in alertas if a.get("codigo") == "COMBUSTIVEL_CONFLITANTE"
                    and candidato["chave_motor"] in ((a.get("contexto") or {}).get("chaves_motor") or [])]
        return codigos, aplicacoes, conflito

    def _concluir(self, mensagens: list[str]) -> list[str]:
        """Fecha o veículo atual sem M10 (M7, M20 ou M24) e segue com o próximo da fila (M19), se houver. Sem fila
        e com itens no pedido, pergunta se o cliente quer mais alguma coisa ou encerrar (M35)."""
        if self._pedido:
            self._ultimo = {"pedido": self._pedido, "encontrado": False, "veiculo": None}
        self.estado, self._lista, self._pendente, self._tentativas = "LIVRE", [], None, 0
        if self._fila:
            self._pedido = self._fila.pop(0)
            return [*mensagens, formatar("M19", dados_do_veiculo=self._pedido.descrever()), *self._continuar()]
        if not self._carrinho.vazio:
            return [*mensagens, *self._perguntar(MENSAGENS["M35"], "MAIS_PECAS")]
        return mensagens

    # --- listas ---------------------------------------------------------------------------------------------------

    def _resolver_lista(self, texto: str) -> list[str] | None:
        """Resposta à lista resolvida pelo código (número, código, cilindrada, nome); None se precisar da LLM."""
        bruto = texto.strip()
        if re.fullmatch(r"[0-9]{1,3}", bruto):  # só algarismos ASCII ('²'.isdigit() é True, mas int('²') falha)
            indice = int(bruto) - 1
            itens = self._fila if self.estado == "ESCOLHA_VEICULO" else self._lista
            if not 0 <= indice < len(itens):
                return self._invalida()
            return self._escolher(indice)
        if self.estado in ("ESCOLHA_MOTOR", "ESCOLHA_COMBUSTIVEL"):
            resposta = " ".join(re.sub(r"[^\w\s]", " ", normalizar(texto)).split())
            if resposta in RESPOSTAS_NEGATIVAS:  # "não", "nenhum desses", "não sei": M20 sem depender da LLM
                return self._desistir()
        if self.estado == "ESCOLHA_MOTOR":
            if re.search(r"(?<!\d)\d{4}(?!\d)", texto):  # um ano na mensagem indica correção: a LLM decide
                return None
            codigos = [c for cand in self._lista for c in cand["motor"].get("codigos") or []]
            atributos = extrair_atributos(texto, codigos)
            if atributos.vazio:
                return None
            compativeis = candidatos_compativeis(self._lista, atributos)
            if len(compativeis) == 1:
                return self._escolher(self._lista.index(compativeis[0]))
            if compativeis:
                self._lista = compativeis
                return self._perguntar(lista_numerada(MENSAGENS["M8"], [self._texto_motor(c) for c in compativeis]),
                                       "ESCOLHA_MOTOR")
            return self._invalida()
        if self.estado == "ESCOLHA_COMBUSTIVEL":
            achados = [i for i, c in enumerate(self._lista) if aparece_no_texto(c, texto)]
        else:
            achados = [i for i, p in enumerate(self._fila) if p.modelo and aparece_no_texto(p.modelo, texto)]
        return self._escolher(achados[0]) if len(achados) == 1 else None

    def _escolher(self, indice: int) -> list[str]:
        if self.estado == "ESCOLHA_VEICULO":
            self._pedido = self._fila.pop(indice)
            return self._continuar()
        total = len(self._lista)
        if self.estado == "ESCOLHA_MOTOR":
            candidato = self._lista[indice]
            self.pendencias.adicionar("AMBIGUIDADE", f"{total} motores candidatos para {self._rotulo_busca()}; "
                                                     f"escolha do usuário: {indice + 1} ({candidato['chave_motor']})")
            return self._definir_motor(candidato)
        combustivel = self._lista[indice]
        assert self._candidato is not None
        self.pendencias.adicionar("AMBIGUIDADE", f"{total} combustíveis para {self._rotulo_busca()} "
                                                 f"({self._candidato['chave_motor']}); escolha do usuário: "
                                                 f"{indice + 1} ({combustivel})")
        return self._encontrado(self._candidato, combustivel)

    def _resolver_lista_aberta(self, texto: str, lista: list[dict]) -> list[str] | None:
        """Depois da M20 sem veículo pendente: um atributo de motor na mensagem seguinte reabre a mesma lista."""
        codigos = [c for cand in lista for c in cand["motor"].get("codigos") or []]
        atributos = extrair_atributos(texto, codigos)
        compativeis = [] if atributos.vazio else candidatos_compativeis(lista, atributos)
        if not compativeis or self._ultimo is None:
            return None
        self._pedido = self._ultimo["pedido"]
        if len(compativeis) == 1:
            return self._definir_motor(compativeis[0])
        self._lista = compativeis
        return self._perguntar(lista_numerada(MENSAGENS["M8"], [self._texto_motor(c) for c in compativeis]),
                               "ESCOLHA_MOTOR")

    def _responder_lista(self, interpretacao: Interpretacao, texto: str) -> list[str]:
        """Resposta à lista que o código não resolveu: "não sei", correção ou tentativa inválida."""
        if interpretacao.intencao == "nao_sei" and self.estado != "ESCOLHA_VEICULO":
            return self._desistir()
        veiculo = interpretacao.veiculos[0] if interpretacao.veiculos else None
        if interpretacao.intencao == "correcao" and self._pedido and _tem_veiculo(veiculo):
            if self._preencher(self._pedido, veiculo, interpretacao.pecas_gerais, texto, sobrescrever=True):
                self.estado, self._lista = "LIVRE", []
                return self._continuar()
        return self._invalida()
