"""Pendências da sessão: alertas de revisão (uma linha por evidência, sem repetir) e eventos da conversa."""

from chatbot_vendas.pendencias import Pendencias


def _alerta(codigo: str, severidade: str, evidencias: list[dict], mensagem: str = "Mensagem do alerta.") -> dict:
    return {"codigo": codigo, "severidade": severidade, "mensagem": mensagem, "evidencias": evidencias, "contexto": {}}


def _ev(codigo_aplicacao: int, coluna: str, valor) -> dict:
    return {"tabela": "APLICACAO", "chave": {"CodigoAplicacao": codigo_aplicacao}, "coluna": coluna,
            "valor_original": valor}


def test_revisao_por_evidencia_e_deduplicada():
    resposta = {"alertas": [_alerta("COMBUSTIVEL_CONFLITANTE", "revisao",
                                    [_ev(31383, "Combustivel", "FLEX"), _ev(15365, "Combustivel", "GASOLINA")])]}
    pendencias = Pendencias()
    pendencias.registrar_resposta(resposta)
    pendencias.registrar_resposta(resposta)
    assert pendencias.linhas() == [
        '[REVISÃO] COMBUSTIVEL_CONFLITANTE: Mensagem do alerta. | APLICACAO {"CodigoAplicacao": 31383} Combustivel = "FLEX"',
        '[REVISÃO] COMBUSTIVEL_CONFLITANTE: Mensagem do alerta. | APLICACAO {"CodigoAplicacao": 15365} Combustivel = "GASOLINA"',
    ]


def test_valor_vazio_e_nulo():
    pendencias = Pendencias()
    pendencias.registrar_resposta({"alertas": [
        _alerta("ANO_FIM_AUSENTE", "revisao", [_ev(31483, "AnoFimFabricacao", "")]),
        _alerta("DADO_AUSENTE", "revisao", [_ev(1, "QtdEmbalagem", None)]),
    ]})
    assert pendencias.linhas() == [
        '[REVISÃO] ANO_FIM_AUSENTE: Mensagem do alerta. | APLICACAO {"CodigoAplicacao": 31483} AnoFimFabricacao = ""',
        '[REVISÃO] DADO_AUSENTE: Mensagem do alerta. | APLICACAO {"CodigoAplicacao": 1} QtdEmbalagem = null',
    ]


def test_atencao_nao_entra():
    pendencias = Pendencias()
    pendencias.registrar_resposta({"alertas": [_alerta("MOTOR_NAO_IDENTIFICADO", "atencao", [_ev(1, "Motorizacao", "X")])]})
    assert pendencias.linhas() == []


def test_adicionar_deduplica_e_mantem_ordem():
    pendencias = Pendencias()
    pendencias.adicionar("PEÇA NÃO ENCONTRADA", "válvulas: NISSAN SENTRA, 2016")
    pendencias.adicionar("AMBIGUIDADE", "5 motores candidatos; escolha do usuário: 3")
    pendencias.adicionar("PEÇA NÃO ENCONTRADA", "válvulas: NISSAN SENTRA, 2016")
    assert pendencias.linhas() == ["[PEÇA NÃO ENCONTRADA] válvulas: NISSAN SENTRA, 2016",
                                   "[AMBIGUIDADE] 5 motores candidatos; escolha do usuário: 3"]


def test_alerta_sem_evidencia_traz_as_aplicacoes_e_nao_se_funde_entre_veiculos():
    """Revisão final: PECAS_NAO_ENCONTRADAS de dois veículos (sem evidência) eram uma linha só, sem o veículo."""
    pendencias = Pendencias()
    for codigos in ([34568, 34569], [13823]):
        pendencias.registrar_resposta({"alertas": [{
            "codigo": "PECAS_NAO_ENCONTRADAS", "severidade": "revisao", "mensagem": "Sem peças.", "evidencias": [],
            "contexto": {"codigos_aplicacao": codigos}}]})
    assert pendencias.linhas() == ["[REVISÃO] PECAS_NAO_ENCONTRADAS: Sem peças. | aplicações 34568, 34569",
                                   "[REVISÃO] PECAS_NAO_ENCONTRADAS: Sem peças. | aplicações 13823"]
