"""TXT da sessão: saidas/chat/ddmmaaaa_chat_{#}.txt, uma linha por mensagem e a seção de pendências no fim.

Cada linha é gravada e descarregada na hora, para que uma queda não perca a conversa. O arquivo é criado em modo
"x": nunca sobrescreve outro. A codificação é UTF-8 com BOM (leia com encoding="utf-8-sig").
"""

import re
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path
from typing import IO, Literal

Autor = Literal["Chatbot", "Usuário"]


class Registro:
    def __init__(self, pasta: Path, agora: Callable[[], datetime] = datetime.now) -> None:
        self._pasta = Path(pasta)
        self._agora = agora
        self._arquivo: IO[str] | None = None
        self.caminho: Path | None = None

    def abrir(self) -> Path:
        self._pasta.mkdir(parents=True, exist_ok=True)
        data = self._agora().strftime("%d%m%Y")
        padrao = re.compile(rf"^{data}_chat_(\d+)\.txt$")
        usados = [int(m.group(1)) for p in self._pasta.iterdir() if (m := padrao.match(p.name))]
        numero = max(usados, default=0) + 1
        while True:
            self.caminho = self._pasta / f"{data}_chat_{numero}.txt"
            try:
                # UTF-8 com BOM: sem ele, o PowerShell 5.1 (Get-Content), o Excel e outros programas do Windows leem o
                # arquivo como ANSI (cp1252) e mostram "OlÃ¡" no lugar de "Olá". O BOM é escrito uma vez, no início.
                self._arquivo = self.caminho.open("x", encoding="utf-8-sig")
                return self.caminho
            except FileExistsError:  # outra sessão (outra aba da web) abriu este número depois da listagem
                numero += 1

    def agora(self) -> datetime:
        """O relógio do registro (fixo nos testes), usado também no JSON do pedido."""
        return self._agora()

    def _gravar(self, texto: str) -> None:
        if self._arquivo is None:
            raise RuntimeError("registro não aberto")
        self._arquivo.write(texto)
        self._arquivo.flush()

    def escrever(self, autor: Autor, texto: str) -> None:
        primeira, *demais = texto.split("\n")
        linhas = [f"[{self._agora().strftime('%H:%M:%S')}] {autor}: {primeira}", *(f"  {l}" for l in demais)]
        self._gravar("\n".join(linhas) + "\n")

    def fechar(self, pendencias: Sequence[str]) -> Path:
        corpo = "\n".join(pendencias) if pendencias else "Nenhuma pendência."
        self._gravar(f"\n=== Pendências da sessão ===\n{corpo}\n")
        assert self._arquivo is not None and self.caminho is not None
        self._arquivo.close()
        self._arquivo = None
        return self.caminho
