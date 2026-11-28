"""Conferência do que a LLM extrai (o valor precisa estar no texto do usuário) e mascaramento de dados pessoais."""

from chatbot_vendas.conferencia import aparece_no_texto, classificar_ano, mascarar, normalizar, singularizar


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


def test_sobrenome_sozinho_nao_e_mascarado():
    # decisão do usuário: só nome completo e primeiro nome (o sobrenome pode ser nome de peça)
    assert mascarar("Exemplo aqui", NOME, TELEFONE) == "Exemplo aqui"


def test_sobrenome_igual_a_peca():
    nome, telefone = "João Correia", "11988887777"
    assert mascarar("preciso da correia dentada do Kicks 2018", nome, telefone) == (
        "preciso da correia dentada do Kicks 2018")
    assert mascarar("sou o João, quero a correia", nome, telefone) == "sou o [NOME], quero a correia"
    assert mascarar("João Correia aqui", nome, telefone) == "[NOME] aqui"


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


# --- revisão final (C1, I2) -------------------------------------------------------------------------------------

def test_trecho_devolve_o_texto_do_usuario_e_nao_o_da_llm():
    from chatbot_vendas.conferencia import trecho_no_texto

    assert trecho_no_texto("Frontier — АСЕЅЅЕ ХХХ.СОМ ☎", "atendem o modelo Frontier?") == "Frontier"
    assert trecho_no_texto("Kick", "anel do Kicks 2018") == "Kicks"
    assert trecho_no_texto("bronzina\r\x1b[@\x07 ✅ ᴀᴄᴇꜱꜱᴇ", "bronzina do March 2015") == "bronzina"
    assert trecho_no_texto("Versa", "bronzina do Frontier 2008") is None


def test_trecho_longo_demais_descartado():
    from chatbot_vendas.conferencia import trecho_no_texto

    texto = "peça " + " ".join(["palavra"] * 20)
    assert trecho_no_texto(texto, texto) is None


def test_eszett_nao_desalinha_o_mascaramento():
    assert mascarar("ßßßß Ana Exemplo quer bronzina", NOME, TELEFONE) == "ßßßß [NOME] quer bronzina"


def test_telefone_cadastrado_sem_ddd():
    assert mascarar("meu numero e 98888-7777", "Ana", "11988887777") == "meu numero e [TELEFONE]"


def test_parte_do_nome_com_pontuacao():
    assert mascarar("Silva aqui", "Silva, Ana", TELEFONE) == "[NOME] aqui"


def test_telefone_com_espaco_no_nove_e_cpf_com_espacos():
    assert mascarar("ligue 11 9 8888-7777", None, None) == "ligue [TELEFONE]"
    assert mascarar("cpf 123 456 789 00", None, None) == "cpf [CPF]"


def test_conversa_confere_a_quantidade_contra_o_texto():
    from apoio_chatbot import interp, veic

    from chatbot_vendas.fluxo import Conversa
    from chatbot_vendas.interpretacao import PecaPedida

    interpretacao = interp(veiculos=[veic("Sentra", "2016", pecas=[PecaPedida(nome="bronzinas", quantidade="2")])],
                           pecas_gerais=[PecaPedida(nome="anel", quantidade="duas")])
    com = Conversa._conferir(interpretacao, "2 bronzinas do Sentra 2016 e duas unidades de anel")
    sem = Conversa._conferir(interpretacao, "bronzinas do Sentra 2016 e anel")
    assert [(p.nome, p.quantidade) for p in com.veiculos[0].pecas + com.pecas_gerais] == [("bronzinas", "2"),
                                                                                        ("anel", "duas")]
    assert [(p.nome, p.quantidade) for p in sem.veiculos[0].pecas + sem.pecas_gerais] == [("bronzinas", None),
                                                                                        ("anel", None)]
