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


NOME, TELEFONE = "Ana Exemplo", "11900000000"


def test_nome_parcial():
    assert mascarar("sou a Ana, quero bronzina", NOME, TELEFONE) == "sou a [NOME], quero bronzina"


def test_sobrenome():
    assert mascarar("Exemplo aqui", NOME, TELEFONE) == "[NOME] aqui"


def test_cpf_formatado_e_sem_formato():
    assert mascarar("CPF 123.456.789-00", None, None) == "CPF [CPF]"
    assert mascarar("cpf 12345678900 ok", None, None) == "cpf [CPF] ok"


def test_cnpj():
    assert mascarar("CNPJ 12.345.678/0001-90", None, None) == "CNPJ [CNPJ]"


def test_email():
    assert mascarar("escreva para ana.exemplo@x.com.br", None, None) == "escreva para [EMAIL]"


def test_telefone_internacional():
    assert mascarar("ligue +55 (21) 98888-7777", None, None) == "ligue [TELEFONE]"
    assert mascarar("ou 21 3333-4444", None, None) == "ou [TELEFONE]"


def test_telefone_cadastrado_sem_formato():
    assert mascarar("meu número 11900000000", NOME, TELEFONE) == "meu número [TELEFONE]"


def test_veiculo_intacto():
    texto = "bronzina do Frontier 2008 YD25ETI 2.5 16V, anos 2008 2010 2012"
    assert mascarar(texto, NOME, TELEFONE) == texto
