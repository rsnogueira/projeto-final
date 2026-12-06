import pytest


def _alerta(corpo: dict, codigo: str) -> dict:
    return next(a for a in corpo["alertas"] if a["codigo"] == codigo)


def test_pecas_da_aplicacao_sem_preco_ficam_fora(cliente):
    """Regra do usuário (2026-12-06): as bronzinas da 35368 não têm preço e não aparecem; o alerta as lista."""
    corpo = cliente.get("/v1/veiculos/35368/pecas", params={"grupo": 39}).json()
    assert corpo["dados"] == [] and corpo["total"] == 0
    oculto = _alerta(corpo, "PRODUTOS_SEM_PRECO_OCULTOS")
    assert oculto["severidade"] == "info"
    assert sorted(oculto["contexto"]["codigos_produto"]) == [6809, 6810, 6811, 11837, 11838, 11839]
    assert "PECAS_NAO_ENCONTRADAS" in corpo["revisao_humana"]["motivos"]


def test_preco_serializado_como_texto_exato(cliente):
    corpo = cliente.get("/v1/veiculos/15365/pecas").json()
    assert {p["preco"]["normalizado"] for p in corpo["dados"]} == {"11.1"}
    assert {p["preco"]["original"] for p in corpo["dados"]} == {11.1}


def test_pecas_por_veiculo(cliente):
    corpo = cliente.get("/v1/pecas", params={"modelo": "frontier", "ano": 2008, "grupo": 39}).json()
    assert corpo["total"] == 0  # as 8 bronzinas não têm preço
    assert len(_alerta(corpo, "PRODUTOS_SEM_PRECO_OCULTOS")["contexto"]["codigos_produto"]) == 8
    assert (corpo["pagina"], corpo["limite"]) == (1, 50)
    motor = next(a for a in corpo["alertas"] if a["codigo"] == "MOTOR_NAO_IDENTIFICADO")
    assert motor["severidade"] == "revisao"


def test_pecas_por_chave_de_motor(cliente):
    corpo = cliente.get(
        "/v1/pecas", params={"modelo": "frontier", "ano": 2008, "grupo": 39, "chave_motor": "YD25ETI|2.5|16V|L4|DOHC"}
    ).json()
    assert corpo["total"] == 0  # as 6 bronzinas do YD25ETI não têm preço
    assert len(_alerta(corpo, "PRODUTOS_SEM_PRECO_OCULTOS")["contexto"]["codigos_produto"]) == 6


def test_detalhe_do_produto(cliente):
    corpo = cliente.get("/v1/pecas/1946").json()
    assert corpo["dados"]["vinculos_orfaos"] == [15098]
    assert "PCs" in corpo["dados"]["campos_nao_interpretados"]


@pytest.mark.parametrize("parametro", ["texto", "fabricante", "combustivel", "chave_motor"])
@pytest.mark.parametrize("valor", ["' OR 1=1 --", "%", "_", "x'; DROP TABLE PRODUTO; --"])
def test_texto_malicioso_nos_filtros_de_pecas_e_literal(cliente, parametro, valor):
    """M6 / foco de revisão 4: todo texto de busca é literal."""
    resposta = cliente.get("/v1/pecas", params={"modelo": "frontier", "ano": 2008, parametro: valor})
    assert resposta.status_code == 200
    assert resposta.json()["dados"] == []
    assert cliente.get("/v1/saude").json()["contagens"] == {
        "APLICACAO": 27, "FABRICANTE": 3, "GRUPOPRODUTO": 4, "PRODUTO": 13, "PRODUTO_APLICACAO": 26, "TIPOAPLICACAO": 9,
    }


def test_pecas_de_varias_aplicacoes(cliente):
    corpo = cliente.post("/v1/veiculos/pecas", json={"codigos_aplicacao": [35368, 15365]}).json()
    unitario = {
        c: {p["codigo_produto"] for p in cliente.get(f"/v1/veiculos/{c}/pecas").json()["dados"]} for c in (35368, 15365)
    }
    assert {p["codigo_produto"] for p in corpo["dados"]} == unitario[35368] | unitario[15365]
    assert corpo["total"] == len(corpo["dados"])


def test_pecas_de_varias_aplicacoes_com_filtro_e_codigo_inexistente(cliente):
    resposta = cliente.post("/v1/veiculos/pecas", json={"codigos_aplicacao": [35368, 999999], "grupo": 39})
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["dados"] == []  # as bronzinas não têm preço
    assert "APLICACAO_NAO_ENCONTRADA" in corpo["revisao_humana"]["motivos"]
    assert _alerta(corpo, "PRODUTOS_SEM_PRECO_OCULTOS")


def test_pecas_de_varias_aplicacoes_todas_inexistentes_retorna_404(cliente):
    assert cliente.post("/v1/veiculos/pecas", json={"codigos_aplicacao": [999999, 888888]}).status_code == 404


def test_pecas_de_aplicacao_sem_pecas_retorna_200_e_lista_vazia(cliente):
    corpo = cliente.post("/v1/veiculos/pecas", json={"codigos_aplicacao": [35368], "texto": "xyzinexistente"}).json()
    assert corpo["dados"] == [] and corpo["revisao_humana"]["necessaria"] is True


@pytest.mark.parametrize(
    "corpo",
    [
        {},
        {"codigos_aplicacao": []},
        {"codigos_aplicacao": list(range(1, 202))},
        {"codigos_aplicacao": [0]},
        {"codigos_aplicacao": ["abc"]},
        {"codigos_aplicacao": [2**63]},
        {"codigos_aplicacao": [35368], "grupo": 0},
    ],
)
def test_pecas_de_varias_aplicacoes_corpo_invalido_retorna_422(cliente, corpo):
    assert cliente.post("/v1/veiculos/pecas", json=corpo).status_code == 422


def test_get_em_veiculos_pecas_continua_tratado_como_codigo(cliente):
    assert cliente.get("/v1/veiculos/pecas").status_code == 422
