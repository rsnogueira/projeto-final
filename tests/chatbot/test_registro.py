"""TXT da sessão (skill: references/registro-sessao.md): nome, linhas com hora e autor, seção de pendências."""

from datetime import datetime
from pathlib import Path

from chatbot_vendas.registro import Registro

AGORA = datetime(2026, 11, 20, 14, 2, 10)


def _registro(pasta: Path) -> Registro:
    return Registro(pasta, agora=lambda: AGORA)


def test_nome_primeiro_do_dia(tmp_path):
    assert _registro(tmp_path).abrir().name == "20112026_chat_1.txt"


def test_nome_sequencial_com_lacunas(tmp_path):
    for nome in ("20112026_chat_1.txt", "20112026_chat_3.txt", "19112026_chat_9.txt"):
        (tmp_path / nome).write_text("anterior", encoding="utf-8")
    caminho = _registro(tmp_path).abrir()
    assert caminho.name == "20112026_chat_4.txt"
    assert (tmp_path / "20112026_chat_3.txt").read_text(encoding="utf-8") == "anterior"


def test_cria_a_pasta(tmp_path):
    assert _registro(tmp_path / "saidas" / "chat").abrir().exists()


def test_linha_e_continuacao(tmp_path):
    registro = _registro(tmp_path)
    caminho = registro.abrir()
    registro.escrever("Usuário", "Preciso de anel de pistão do March 2015.")
    registro.escrever("Chatbot", "O motor do seu veículo é um destes da lista?\n1. HR10 1.0 12V L3 DOHC\n2. HR16 - 1.6L 16V DOHC L4")
    assert caminho.read_text(encoding="utf-8-sig").splitlines() == [
        "[14:02:10] Usuário: Preciso de anel de pistão do March 2015.",
        "[14:02:10] Chatbot: O motor do seu veículo é um destes da lista?",
        "  1. HR10 1.0 12V L3 DOHC",
        "  2. HR16 - 1.6L 16V DOHC L4",
    ]


def test_secao_pendencias(tmp_path):
    registro = _registro(tmp_path)
    registro.abrir()
    registro.escrever("Chatbot", "Como posso ajudar?")
    caminho = registro.fechar(["[PEÇA NÃO CONSULTADA] bronzina: consulta de peças fora da v2"])
    assert caminho.read_text(encoding="utf-8-sig").splitlines()[-3:] == [
        "", "=== Pendências da sessão ===", "[PEÇA NÃO CONSULTADA] bronzina: consulta de peças fora da v2"]


def test_sem_pendencias(tmp_path):
    registro = _registro(tmp_path)
    registro.abrir()
    caminho = registro.fechar([])
    assert caminho.read_text(encoding="utf-8-sig").splitlines()[-2:] == ["=== Pendências da sessão ===", "Nenhuma pendência."]


def test_utf8_com_bom_para_os_programas_do_windows(tmp_path):
    """Sem BOM, o PowerShell 5.1 (Get-Content), o Excel e outros programas do Windows leem o TXT como ANSI (cp1252):
    "Olá" vira "OlÃ¡". O BOM do UTF-8 vai uma vez só, no início do arquivo."""
    registro = _registro(tmp_path)
    caminho = registro.abrir()
    registro.escrever("Chatbot", "Olá! Peças de motor.")
    registro.fechar(["[REVISÃO] PRECO_AUSENTE: Preço ausente."])
    bruto = caminho.read_bytes()
    assert bruto.startswith(b"\xef\xbb\xbf") and bruto.count(b"\xef\xbb\xbf") == 1
    assert caminho.read_text(encoding="utf-8-sig").startswith("[14:02:10] Chatbot: Olá! Peças de motor.\n")


def test_numero_ocupado_entre_a_listagem_e_a_abertura_usa_o_proximo(tmp_path, monkeypatch):
    """Duas abas da página web abrindo ao mesmo tempo: o número listado já foi criado pela outra. Nunca sobrescreve."""
    (tmp_path / "20112026_chat_1.txt").write_text("anterior", encoding="utf-8")
    registro = _registro(tmp_path)
    monkeypatch.setattr(type(tmp_path), "iterdir", lambda self: iter([]))  # a listagem ainda não via o _1
    assert registro.abrir().name == "20112026_chat_2.txt"
    assert (tmp_path / "20112026_chat_1.txt").read_text(encoding="utf-8") == "anterior"
