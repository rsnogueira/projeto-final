"""Normalização de texto do chatbot (implementação própria: o chatbot não importa orcamento_pecas)."""

import re
import unicodedata


def normalizar(texto: str) -> str:
    """Maiúsculas, sem acentos, espaços colapsados."""
    sem_acentos = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sem_acentos).strip().upper()
