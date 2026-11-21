"""Máquina de estados da conversa (skill do projeto): decide tudo e responde só com o catálogo M1 a M24.

Sem entrada nem saída: recebe o texto do usuário e devolve as mensagens. A LLM (Interpretador) só interpreta, e
cada valor que ela extrai é conferido contra o texto do usuário antes de ser usado. Nome e telefone são tratados
pelo código e mascarados antes de qualquer chamada à LLM.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from chatbot_pecas.api import ClienteApi
from chatbot_pecas.compatibilidade import candidatos_compativeis, extrair_atributos
from chatbot_pecas.conferencia import aparece_no_texto, classificar_ano, mascarar
from chatbot_pecas.erros import FalhaTecnica
from chatbot_pecas.identificacao import extrair_identificacao
from chatbot_pecas.interpretacao import Interpretacao, Interpretador, PerguntaAceitavel, VeiculoPedido
from chatbot_pecas.mensagens import MENSAGENS, dados_do_veiculo, descrever_faltantes, formatar, juntar, lista_numerada
from chatbot_pecas.pendencias import Pendencias
from chatbot_pecas.registro import Registro
from chatbot_pecas.selecao import aplicar_p17, descricao_aplicacao
from chatbot_pecas.texto import normalizar

FORNECEDOR = "RIOSULENSE"
ALERTAS_NAO_ENCONTRADO = ("MODELO_NAO_ENCONTRADO", "ANO_FORA_DO_INTERVALO", "COMBUSTIVEL_NAO_ENCONTRADO",
                          "FABRICANTE_NAO_ENCONTRADO", "FABRICANTE_SEM_VEICULOS")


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
    pecas: list[str] = field(default_factory=list)

    def faltantes(self) -> list[str]:
        return [campo for campo, valor in (("modelo", self.modelo), ("ano", self.ano), ("peca", self.pecas))
                if not valor]

    def contexto(self) -> dict:
        return {"modelo": self.modelo, "ano": self.ano, "motorizacao": self.motorizacao,
                "combustivel": self.combustivel, "pecas": self.pecas}


def _tem_dado(veiculo: VeiculoPedido) -> bool:
    return any((veiculo.modelo, veiculo.ano, veiculo.motorizacao, veiculo.combustivel, veiculo.pecas))


class Conversa:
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
        self._busca: dict | None = None
        self._lista: list = []
        self._candidato: dict | None = None

    # --- interface ----------------------------------------------------------------------------------------------

    def iniciar(self) -> list[str]:
        self.registro.abrir()
        return self._enviar([MENSAGENS["M1"], MENSAGENS["M2"]])

    def responder(self, texto: str) -> list[str]:
        self.registro.escrever("Usuário", texto)
        try:
            respostas = self._processar(texto)
        except FalhaTecnica as erro:
            self.pendencias.adicionar("FALHA", str(erro))
            respostas = [MENSAGENS["M22"]]
        return self._enviar(respostas)

    def encerrar(self) -> Path:
        if self.estado == "COLETA" and self._pedido:
            for campo in self._pedido.faltantes():
                self.pendencias.adicionar("DADO AUSENTE", f"{descrever_faltantes([campo])}: nunca informado")
        return self.registro.fechar(self.pendencias.linhas())

    # --- apoio --------------------------------------------------------------------------------------------------

    def _enviar(self, mensagens: list[str]) -> list[str]:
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
        """Descarta o que a LLM extraiu e não está no texto do usuário (o ano é conferido em classificar_ano)."""

        def manter(valor: str | None) -> str | None:
            return valor if valor and aparece_no_texto(valor, texto) else None

        veiculos = [v.model_copy(update={"modelo": manter(v.modelo), "motorizacao": manter(v.motorizacao),
                                         "combustivel": manter(v.combustivel),
                                         "pecas": [p for p in v.pecas if manter(p)]})
                    for v in interpretacao.veiculos]
        perguntas = [p.model_copy(update={"nome": manter(p.nome)}) for p in interpretacao.perguntas]
        perguntas = [p for p in perguntas if p.nome or p.tipo in ("tipo_de_pergunta", "fornecedor")]
        return interpretacao.model_copy(update={
            "veiculos": veiculos, "perguntas": perguntas,
            "pecas_gerais": [p for p in interpretacao.pecas_gerais if manter(p)],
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

    # --- estados ------------------------------------------------------------------------------------------------

    def _processar(self, texto: str) -> list[str]:
        if self.estado == "IDENTIFICACAO":
            return self._identificar(texto)
        if not texto.strip():
            return [MENSAGENS["M4"]]
        interpretacao, mascarado = self._interpretar(texto)
        if self.estado == "COLETA":
            return self._coletar(interpretacao, mascarado)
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
        self._pedido = Pedido()
        self._preencher(self._pedido, veiculos[0] if veiculos else None, interpretacao.pecas_gerais, texto)
        return self._continuar()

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
        self.estado = "COLETA"
        if faltam == ["ano"] and pedido.ano_invalido:
            return [MENSAGENS["M23"]]
        return [formatar("M6", dados_faltantes=descrever_faltantes(faltam))]

    def _coletar(self, interpretacao: Interpretacao, texto: str) -> list[str]:
        veiculo = interpretacao.veiculos[0] if interpretacao.veiculos else None
        assert self._pedido is not None
        self._preencher(self._pedido, veiculo, interpretacao.pecas_gerais, texto,
                        sobrescrever=interpretacao.intencao == "correcao")
        return self._continuar()

    def _informado(self, consulta: dict, pedido: Pedido) -> str:
        """{dados do veículo} da M7 e da M19: o que o usuário informou, como a API ecoa em `consulta`."""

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
        if not candidatos:
            for alerta in resposta.get("alertas") or []:
                if alerta.get("codigo") in ALERTAS_NAO_ENCONTRADO:
                    self.pendencias.adicionar("INFORMATIVA", f"{alerta['codigo']}: {alerta.get('mensagem', '')}")
            return self._concluir([formatar("M7", dados_do_veiculo=self._informado(consulta, pedido))])
        selecao = aplicar_p17(dados)
        candidatos = selecao.candidatos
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
        self._busca = {"dados": dados, "consulta": consulta, "somente_baixa": selecao.somente_baixa}
        if len(candidatos) > 1:
            self.estado = "ESCOLHA_MOTOR"
            self._lista = candidatos
            return [lista_numerada(MENSAGENS["M8"], [self._texto_motor(c) for c in candidatos])]
        return self._definir_motor(candidatos[0])

    @staticmethod
    def _texto_motor(candidato: dict) -> str:
        return candidato["motorizacoes_originais"][0]["original"]

    def _definir_motor(self, candidato: dict) -> list[str]:
        self._candidato = candidato
        combustiveis = candidato.get("combustiveis") or []
        if len(combustiveis) > 1:
            self.estado = "ESCOLHA_COMBUSTIVEL"
            self._lista = combustiveis
            return [lista_numerada(MENSAGENS["M9"], combustiveis)]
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
        veiculo = dados_do_veiculo(modelo, (consulta.get("ano") or {}).get("normalizado") or "", fabricante,
                                   self._texto_motor(candidato), combustivel)
        pecas = [p.lower() for p in self._pedido.pecas]
        for peca in pecas:
            self.pendencias.adicionar("PEÇA NÃO CONSULTADA", f"{peca}: consulta de peças fora da v2")
        if self._confirmador:
            confirmacao = {"fabricante": fabricante, "modelo": modelo, "ano": (consulta.get("ano") or {}).get("normalizado"),
                           "chave_motor": candidato["chave_motor"], "combustivel": combustivel,
                           "codigos_aplicacao": codigos}
            for _categoria, texto in self._confirmador.confirmar(confirmacao):
                self.pendencias.adicionar("FIPE", texto)
        return self._concluir([formatar("M10", dados_do_veiculo=veiculo), formatar("M11", peca=juntar(pecas))])

    def _concluir(self, mensagens: list[str]) -> list[str]:
        self.estado = "LIVRE"
        self._lista = []
        return mensagens
