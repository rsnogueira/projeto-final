from decimal import Decimal

import pytest

from catalogo_pecas.dominio.alertas import CodigoAlerta
from catalogo_pecas.dominio.modelos import Fonte, ParametroEcoado
from catalogo_pecas.servicos.pecas import ServicoPecas
from catalogo_pecas.servicos.veiculos import ServicoVeiculos

FONTE = Fonte(banco="base_teste.db", sha256="0" * 64)
# Ordem: grupo, descrição normalizada ("+0,25" < "+0,50" < "STD"), código.
BRONZINAS_35368_ORDENADAS = [6810, 11838, 6811, 11839, 6809, 11837]


@pytest.fixture
def servico(repo) -> ServicoPecas:
    return ServicoPecas(repo, ServicoVeiculos(repo, FONTE), FONTE)


def alerta(resposta, codigo):
    return next(a for a in resposta.alertas if a.codigo == codigo)


# Na base de teste, como na real, as bronzinas não têm preço e ficam fora da busca por veículo. Para testar os
# mecanismos da listagem (duplicidade, filtro, paginação, motor), elas recebem preço numa cópia da base.
PRECOS_BRONZINAS = "UPDATE PRODUTO SET PrecoProduto = 1.0 WHERE CodigoGrupoProduto = 39;"


def _servico_da_base(caminho_banco):
    from catalogo_pecas.dados.conexao import abrir_somente_leitura
    from catalogo_pecas.dados.repositorio import Repositorio

    conexao = abrir_somente_leitura(caminho_banco)
    repo = Repositorio(conexao)
    return conexao, ServicoPecas(repo, ServicoVeiculos(repo, FONTE), FONTE)


@pytest.fixture
def servico_com_precos(criar_banco):
    conexao, servico = _servico_da_base(criar_banco(PRECOS_BRONZINAS))
    yield servico
    conexao.close()


def codigos(resposta) -> list[int]:
    return [p.codigo_produto for p in resposta.dados]


def test_detalhe_de_peca_sem_preco_exige_revisao(servico):
    """Fora da busca por veículo, a peça sem preço continua visível no detalhe, com PRECO_AUSENTE (revisão)."""
    r = servico.obter(6809)
    assert r.dados.preco.normalizado is None and r.dados.preco.original is None
    assert CodigoAlerta.PRECO_AUSENTE in r.revisao_humana.motivos


def test_possivel_duplicidade_nac_sinalizada_sem_mesclar(servico_com_precos):
    r = servico_com_precos.da_aplicacao(35368, grupo=39)
    assert len(r.dados) == 6
    duplicidade = alerta(r, CodigoAlerta.POSSIVEL_PRODUTO_DUPLICADO)
    assert duplicidade.contexto["grupos_duplicidade"] == [[6810, 11838], [6811, 11839], [6809, 11837]]
    numeros = {e.valor_original for e in duplicidade.evidencias}
    assert {"55.455.007", "#NAC_55.455.007"} <= numeros


def test_filtro_grupo_bronzina_exclui_guia_de_valvula_bronze(servico):
    assert 3118 in codigos(servico.da_aplicacao(35368))
    assert 3118 not in codigos(servico.da_aplicacao(35368, grupo=39))


@pytest.mark.parametrize(
    ("texto", "esperado"),
    # 3118 = "GUIA DE VALVULA TEMPRA 16V BRONZE STD" (grupo GUIAS DE VALVULA, depois de BRONZINA)
    [("std", [6809, 11837, 3118]), ("mancal +0,25", [6810, 11838]), ("bronz", []), ("bronze", [3118])],
)
def test_filtro_por_texto_usa_palavras_inteiras(servico_com_precos, texto, esperado):
    assert codigos(servico_com_precos.da_aplicacao(35368, texto=texto)) == esperado


def test_da_aplicacao_inexistente(servico):
    assert servico.da_aplicacao(999999) is None


def test_produto_com_preco_e_grupo_rastreados(servico):
    r = servico.da_aplicacao(15365)
    assert codigos(r) == [5581, 5580]
    produto = r.dados[0]
    assert produto.preco.normalizado == Decimal("11.1")
    assert produto.grupo.normalizado == "GUIAS DE VALVULA"
    assert produto.grupo.evidencia.model_dump() == {
        "tabela": "GRUPOPRODUTO", "chave": {"CodigoGrupoProduto": 7}, "coluna": "DescricaoGrupoProduto", "valor_original": "GUIAS DE VÁLVULA",
    }
    assert produto.codigos_aplicacao == [15365]
    assert CodigoAlerta.PRECO_AUSENTE not in {a.codigo for a in r.alertas}


def test_por_veiculo_sem_chave_motor_com_varios_motores_exige_revisao(servico_com_precos):
    r = servico_com_precos.por_veiculo("frontier", 2008, grupo=39)
    assert codigos(r) == [6656, 11758] + BRONZINAS_35368_ORDENADAS
    motor = alerta(r, CodigoAlerta.MOTOR_NAO_IDENTIFICADO)
    assert motor.severidade == "revisao"
    assert len(motor.contexto["chaves_candidatas"]) == 6
    assert r.revisao_humana.necessaria is True
    assert next(p for p in r.dados if p.codigo_produto == 6809).codigos_aplicacao == [35368, 35369]


def test_por_veiculo_com_chave_motor_restringe_aplicacoes(servico_com_precos):
    r = servico_com_precos.por_veiculo("frontier", 2008, chave_motor="YD25ETI|2.5|16V|L4|DOHC", grupo=39)
    assert codigos(r) == BRONZINAS_35368_ORDENADAS
    assert CodigoAlerta.MOTOR_NAO_IDENTIFICADO not in {a.codigo for a in r.alertas}
    assert r.consulta["chave_motor"] == ParametroEcoado(original="YD25ETI|2.5|16V|L4|DOHC", normalizado="YD25ETI|2.5|16V|L4|DOHC")
    assert r.consulta["grupo"] == ParametroEcoado(original=39, normalizado=39)


def test_por_veiculo_traz_alertas_das_aplicacoes(servico):
    r = servico.por_veiculo("frontier", 2008)
    assert CodigoAlerta.ANO_FIM_AUSENTE in {a.codigo for a in r.alertas}


def test_por_veiculo_chave_motor_inexistente(servico):
    r = servico.por_veiculo("frontier", 2008, chave_motor="X")
    assert r.dados == [] and r.total == 0
    assert CodigoAlerta.MOTOR_NAO_ENCONTRADO in {a.codigo for a in r.alertas}


def test_paginacao_deterministica(servico_com_precos):
    r = servico_com_precos.por_veiculo("frontier", 2008, grupo=39, pagina=2, limite=3)
    assert r.total == 8
    assert codigos(r) == [11838, 6811, 11839]
    assert [6656, 11758] in alerta(r, CodigoAlerta.POSSIVEL_PRODUTO_DUPLICADO).contexto["grupos_duplicidade"]


def test_detalhe_lista_vinculos_orfaos_e_campos_nao_interpretados(servico):
    r = servico.obter(1946)
    assert r.dados.codigos_aplicacao == []
    assert r.dados.vinculos_orfaos == [15098]
    orfao = alerta(r, CodigoAlerta.VINCULO_ORFAO)
    assert orfao.evidencias[0].model_dump() == {
        "tabela": "PRODUTO_APLICACAO", "chave": {"CodigoProduto": 1946, "CodigoAplicacao": 15098},
        "coluna": "CodigoAplicacao", "valor_original": 15098,
    }
    assert set(r.dados.campos_nao_interpretados) == {"CodigoSimilar", "CpoAuxProd5", "CpoAuxProd25", "PCs", "NumeroProdutoPesq"}


def test_detalhe_traz_todas_as_aplicacoes_existentes(servico):
    assert servico.obter(6809).dados.codigos_aplicacao == [35368, 35369, 35374]
    assert servico.obter(999999) is None


def test_qtd_embalagem_ausente_gera_dado_ausente(servico):
    r = servico.obter(6238)
    assert r.dados.qtd_embalagem.normalizado is None
    ausente = alerta(r, CodigoAlerta.DADO_AUSENTE)
    assert any(e.coluna == "QtdEmbalagem" for e in ausente.evidencias)


# --- regressões da revisão final -------------------------------------------------------


def test_por_veiculo_com_combustivel_mantem_conflito(servico):
    """C1: o filtro de combustível não esconde o conflito do motor."""
    r = servico.por_veiculo("kicks", 2018, combustivel="gasolina")
    assert CodigoAlerta.COMBUSTIVEL_CONFLITANTE in r.revisao_humana.motivos


def test_pecas_nao_encontradas_exigem_revisao(servico):
    """I1: veículo encontrado, mas nenhuma peça com os filtros: alerta com as aplicações consultadas."""
    r = servico.por_veiculo("sentra", 2015, grupo=39)
    assert r.total == 0
    vazio = alerta(r, CodigoAlerta.PECAS_NAO_ENCONTRADAS)
    assert vazio.contexto["codigos_aplicacao"] == [34568, 34569]
    assert vazio.contexto["grupo"] == 39
    assert r.revisao_humana.necessaria is True


def test_aplicacao_sem_pecas_exige_revisao(servico):
    r = servico.da_aplicacao(34568)
    assert r.dados == []
    assert alerta(r, CodigoAlerta.PECAS_NAO_ENCONTRADAS).contexto["codigos_aplicacao"] == [34568]


def test_preco_zerado_ou_negativo_e_suspeito(criar_banco):
    """I3: preço ≤ 0 não é preço válido: alerta de revisão, sem PRECO_AUSENTE."""
    from catalogo_pecas.dados.conexao import abrir_somente_leitura
    from catalogo_pecas.dados.repositorio import Repositorio

    banco = criar_banco(
        "UPDATE PRODUTO SET PrecoProduto = 0 WHERE CodigoProduto = 5580;"
        "UPDATE PRODUTO SET PrecoProduto = -1.5 WHERE CodigoProduto = 5581;"
    )
    conexao = abrir_somente_leitura(banco)
    try:
        repo = Repositorio(conexao)
        r = ServicoPecas(repo, ServicoVeiculos(repo, FONTE), FONTE).da_aplicacao(15365)
    finally:
        conexao.close()
    suspeito = alerta(r, CodigoAlerta.PRECO_SUSPEITO)
    assert {(e.chave["CodigoProduto"], e.valor_original) for e in suspeito.evidencias} == {(5580, 0.0), (5581, -1.5)}
    assert CodigoAlerta.PRECO_AUSENTE not in {a.codigo for a in r.alertas}
    assert CodigoAlerta.PRECO_SUSPEITO in r.revisao_humana.motivos


# --- peças de uma lista de aplicações --------------------------------------------------


def test_da_aplicacoes_e_a_uniao_das_pecas_de_cada_aplicacao(servico):
    r = servico.da_aplicacoes([35368, 15365])
    esperado = set(codigos(servico.da_aplicacao(35368))) | set(codigos(servico.da_aplicacao(15365)))
    assert set(codigos(r)) == esperado
    assert len(codigos(r)) == len(esperado) and r.total == len(esperado)
    assert r.consulta["codigos_aplicacao"].normalizado == "15365,35368"


def test_da_aplicacoes_com_um_codigo_equivale_a_da_aplicacao(servico_com_precos):
    unico = servico_com_precos.da_aplicacao(35368, grupo=39)
    lista = servico_com_precos.da_aplicacoes([35368], grupo=39)
    assert codigos(lista) == codigos(unico) == BRONZINAS_35368_ORDENADAS
    assert [a.codigo for a in lista.alertas] == [a.codigo for a in unico.alertas]


def test_da_aplicacoes_codigos_aplicacao_do_produto_so_da_consulta(servico):
    r = servico.da_aplicacoes([35368], grupo=39)
    assert all(p.codigos_aplicacao == [35368] for p in r.dados)


def test_da_aplicacoes_remove_codigos_repetidos(servico_com_precos):
    assert codigos(servico_com_precos.da_aplicacoes([35368, 35368], grupo=39)) == BRONZINAS_35368_ORDENADAS


def test_da_aplicacoes_codigo_inexistente_gera_alerta_de_revisao(servico_com_precos):
    r = servico_com_precos.da_aplicacoes([35368, 999999], grupo=39)
    assert codigos(r) == BRONZINAS_35368_ORDENADAS
    assert alerta(r, CodigoAlerta.APLICACAO_NAO_ENCONTRADA).contexto["codigos_aplicacao_inexistentes"] == [999999]
    assert CodigoAlerta.APLICACAO_NAO_ENCONTRADA in r.revisao_humana.motivos


def test_da_aplicacoes_todos_inexistentes(servico):
    assert servico.da_aplicacoes([999999, 888888]) is None


def test_da_aplicacoes_sem_pecas_responde_vazio_com_alerta(servico):
    r = servico.da_aplicacoes([35368], texto="palavra inexistente")
    assert r.dados == [] and r.total == 0
    assert CodigoAlerta.PECAS_NAO_ENCONTRADAS in {a.codigo for a in r.alertas}


# --- quantidade disponível (PRODUTO.QtdProduto; significado confirmado pelo usuário em 2026-12-01) -------------

def test_quantidade_disponivel_rastreada(servico):
    quantidade = servico.obter(5580).dados.quantidade_disponivel
    assert quantidade.normalizado == 15
    ev = quantidade.evidencia
    assert (ev.tabela, ev.chave, ev.coluna, ev.valor_original) == ("PRODUTO", {"CodigoProduto": 5580}, "QtdProduto", 15)


def test_quantidade_nao_inteira_gera_dado_ausente(servico):
    r = servico.obter(6238)
    assert r.dados.quantidade_disponivel.normalizado is None
    assert any(e.coluna == "QtdProduto" for e in alerta(r, CodigoAlerta.DADO_AUSENTE).evidencias)


def test_quantidade_negativa_gera_alerta_de_revisao(servico):
    r = servico.obter(3118)
    assert r.dados.quantidade_disponivel.normalizado == -3
    suspeita = alerta(r, CodigoAlerta.QUANTIDADE_SUSPEITA)
    assert suspeita.severidade == "revisao" and suspeita.evidencias[0].coluna == "QtdProduto"


# --- peças sem preço fora da busca por veículo (regra do usuário, 2026-12-06) -----------------------------------

BRONZINAS_SEM_PRECO_35368 = [6809, 6810, 6811, 11837, 11838, 11839]


def test_pecas_sem_preco_ficam_fora_da_busca_e_viram_alerta(servico):
    r = servico.da_aplicacao(35368)
    assert [p.codigo_produto for p in r.dados] == [3118]
    oculto = alerta(r, CodigoAlerta.PRODUTOS_SEM_PRECO_OCULTOS)
    assert oculto.severidade == "info"
    assert sorted(oculto.contexto["codigos_produto"]) == BRONZINAS_SEM_PRECO_35368
    assert {(e.tabela, e.coluna, e.valor_original) for e in oculto.evidencias} == {("PRODUTO", "PrecoProduto", None)}
    assert not {CodigoAlerta.PRECO_AUSENTE, CodigoAlerta.POSSIVEL_PRODUTO_DUPLICADO} & {a.codigo for a in r.alertas}


def test_alerta_so_lista_as_pecas_que_passariam_no_filtro_de_texto(servico):
    r = servico.da_aplicacao(35368, texto="mancal std")
    assert r.dados == []
    assert sorted(alerta(r, CodigoAlerta.PRODUTOS_SEM_PRECO_OCULTOS).contexto["codigos_produto"]) == [6809, 11837]


def test_veiculo_so_com_pecas_sem_preco(servico):
    r = servico.da_aplicacao(35369)
    assert r.dados == [] and r.total == 0
    assert alerta(r, CodigoAlerta.PECAS_NAO_ENCONTRADAS) and alerta(r, CodigoAlerta.PRODUTOS_SEM_PRECO_OCULTOS)


def test_varias_aplicacoes_sem_as_pecas_sem_preco(servico):
    r = servico.da_aplicacoes([35368, 15365])
    assert sorted(p.codigo_produto for p in r.dados) == [3118, 5580, 5581]
    assert r.total == 3


def test_busca_por_veiculo_conta_so_as_pecas_visiveis(servico):
    r = servico.por_veiculo("frontier", 2008)
    assert r.dados and all(p.preco.original is not None for p in r.dados)
    assert r.total == len(r.dados)
    assert alerta(r, CodigoAlerta.PRODUTOS_SEM_PRECO_OCULTOS)


def test_detalhe_da_peca_sem_preco_continua_respondendo(servico):
    r = servico.obter(6809)
    assert r.dados.codigo_produto == 6809 and alerta(r, CodigoAlerta.PRECO_AUSENTE)


def test_preco_nao_numerico_continua_visivel_com_revisao(criar_banco):
    """Só o NULL fica fora da busca; preço preenchido mas não numérico aparece, com PRECO_AUSENTE e o original."""
    conexao, servico = _servico_da_base(criar_banco("UPDATE PRODUTO SET PrecoProduto = 'abc' WHERE CodigoProduto = 6809;"))
    try:
        r = servico.da_aplicacao(35368, grupo=39)
        assert codigos(r) == [6809]
        assert r.dados[0].preco.normalizado is None and r.dados[0].preco.original == "abc"
        assert alerta(r, CodigoAlerta.PRECO_AUSENTE).contexto["codigos_produto"] == [6809]
    finally:
        conexao.close()
