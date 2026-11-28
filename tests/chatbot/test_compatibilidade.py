"""Regra de compatibilidade de motor (skill: fluxo-e-mensagens.md, "Compatibilidade de motor").

Candidatos montados à mão com os valores reais da API (base 8a700b84…cd2a): Frontier 2008, March 2015, Sentra 2016.
"""

from chatbot_vendas.compatibilidade import AtributosMotor, candidatos_compativeis, extrair_atributos


def _c(chave: str, codigos: list[str], cilindrada: str, valvulas: int, cilindros: str | None, comando: str | None) -> dict:
    return {"chave_motor": chave, "motor": {"codigos": codigos, "cilindrada_l": cilindrada, "valvulas": valvulas,
                                            "cilindros": cilindros, "comando": comando}}


FRONTIER_2008 = [
    _c("4.07 TCE SPRINT|2.8|12V|L4|SOHC", ["4.07 TCE SPRINT"], "2.8", 12, "L4", "SOHC"),
    _c("M9T|2.3|16V|L4|DOHC", ["M9T"], "2.3", 16, "L4", "DOHC"),
    _c("SPRINT EURO 3|2.8|12V|L4|SOHC", ["SPRINT EURO 3"], "2.8", 12, "L4", "SOHC"),
    _c("YD25 SELL|2.5|16V|?|?", ["YD25 SELL"], "2.5", 16, None, None),
    _c("YD25DDTI+YD25ETI|2.5|16V|L4|DOHC", ["YD25DDTI", "YD25ETI"], "2.5", 16, "L4", "DOHC"),
    _c("YD25ETI|2.5|16V|L4|DOHC", ["YD25ETI"], "2.5", 16, "L4", "DOHC"),
]
MARCH_2015 = [
    _c("D4D HI-POWER|1.0|16V|L4|SOHC", ["D4D HI-POWER"], "1.0", 16, "L4", "SOHC"),
    _c("D4D|1.0|16V|L4|DOHC", ["D4D"], "1.0", 16, "L4", "DOHC"),
    _c("HR10|1.0|12V|L3|DOHC", ["HR10"], "1.0", 12, "L3", "DOHC"),
    _c("HR16DE|1.6|16V|L4|DOHC", ["HR16DE"], "1.6", 16, "L4", "DOHC"),
    _c("HR16|1.6|16V|L4|DOHC", ["HR16"], "1.6", 16, "L4", "DOHC"),
]
SENTRA_2016 = [_c("CVVTCS|2.0|16V|L4|DOHC", ["CVVTCS"], "2.0", 16, "L4", "DOHC")]


def _codigos(candidatos: list[dict]) -> list[str]:
    return [c for cand in candidatos for c in cand["motor"]["codigos"]]


def _compativeis(texto: str, candidatos: list[dict]) -> list[str]:
    atributos = extrair_atributos(texto, _codigos(candidatos))
    return [c["chave_motor"] for c in candidatos_compativeis(candidatos, atributos)]


def test_codigo_por_prefixo_quando_nenhum_e_igual():
    assert _compativeis("YD25", FRONTIER_2008) == [
        "YD25 SELL|2.5|16V|?|?", "YD25DDTI+YD25ETI|2.5|16V|L4|DOHC", "YD25ETI|2.5|16V|L4|DOHC"]


def test_codigo_igual_vence_o_prefixo():
    assert _compativeis("o HR16", MARCH_2015) == ["HR16|1.6|16V|L4|DOHC"]


def test_cilindrada():
    assert len(_compativeis("2.5", FRONTIER_2008)) == 3


def test_valvulas():
    assert len(_compativeis("16V", FRONTIER_2008)) == 4


def test_atributo_nulo_no_candidato_nao_casa():
    assert _compativeis("L4 2.5", FRONTIER_2008) == ["YD25DDTI+YD25ETI|2.5|16V|L4|DOHC", "YD25ETI|2.5|16V|L4|DOHC"]


def test_candidato_unico_incompativel():
    assert _compativeis("1.8", SENTRA_2016) == []


def test_extrair_atributos_texto_livre():
    atributos = extrair_atributos("o de 1,8 litros 16 válvulas", [])
    assert (atributos.cilindrada, atributos.valvulas, atributos.codigo) == ("1.8", 16, None)
    assert extrair_atributos("4 cilindros DOHC", []) == AtributosMotor(cilindros="L4", comando="DOHC")


def test_texto_sem_atributo():
    assert extrair_atributos("não sei", _codigos(MARCH_2015)).vazio
