"""Conferência do que a LLM extrai (o valor precisa estar no texto do usuário) e mascaramento de dados pessoais."""

from chatbot_pecas.conferencia import aparece_no_texto, classificar_ano, mascarar, normalizar, singularizar


def test_normalizar():
    assert normalizar("  Válvulas   do  motor ") == "VALVULAS DO MOTOR"


def test_singularizar():
    assert [singularizar(p) for p in ["BRONZINAS", "ANEIS", "PISTOES", "VALVULAS", "MOTORES", "MARCH"]] == [
        "BRONZINA", "ANEL", "PISTAO", "VALVULA", "MOTOR", "MARCH"]


def test_aparece_com_plural():
    assert aparece_no_texto("bronzina", "Preciso de bronzinas")
    assert aparece_no_texto("anel de pistão", "tem anéis de pistão?")
    assert aparece_no_texto("Rural Willys", "Quero um carburador para Rural Willys, ano 2000.")


def test_nao_aparece_valor_corrigido_ou_completado():
    assert not aparece_no_texto("Frontier", "bronzina do Fronter 2008")
    assert not aparece_no_texto("YD25ETI", "motor YD25")
    assert not aparece_no_texto("MARCH", "troca de marcha")


def test_classificar_ano():
    assert classificar_ano("08", "Frontier 08") == ("algarismos", None)
    assert classificar_ano("2008", "Frontier 08") == ("ausente", None)
    assert classificar_ano("2008", "Frontier 2008") == ("ok", 2008)
    assert classificar_ano(None, "Frontier") == ("ausente", None)
    assert classificar_ano("dois mil e oito", "Frontier dois mil e oito") == ("ausente", None)


def test_mascarar_nome_e_telefone():
    assert mascarar("sou a ANA exemplo, 11 90000-0000", "Ana Exemplo", "11900000000") == "sou a [NOME], [TELEFONE]"
    assert mascarar("Ána Exemplo quer bronzina do Frontier 2008", "Ana Exemplo", "11900000000") == (
        "[NOME] quer bronzina do Frontier 2008")


def test_mascarar_sem_dados_nao_muda():
    assert mascarar("bronzina do Frontier 2008", None, None) == "bronzina do Frontier 2008"
