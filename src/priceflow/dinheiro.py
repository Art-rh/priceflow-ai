"""Conversão de preço e data no formato brasileiro. Sem float e sem adivinhação."""
from __future__ import annotations

import re
import unicodedata
from datetime import date

from .modelos import Situacao

_PRECO = re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{2}))?")
PRECO_NO_TEXTO = re.compile(r"(?<![\d.,/-])(?:\d{1,3}(?:\.\d{3})+(?:,\d{2})?|\d+,\d{2})(?![\d/]|[.,]\d)")
_TRACOS = {"—", "–", "-", "--"}


def limpar_preco(texto: str) -> str:
    return re.sub(r"R\$|\s", "", texto)


def ler_preco(texto: str) -> tuple[int | None, Situacao]:
    """'R$ 2.350' -> (235000, COM_PRECO); '—' -> (None, SEM_PRECO_INFORMADO)."""
    if texto.strip() in _TRACOS:
        return None, "SEM_PRECO_INFORMADO"
    if "consulta" in texto.lower():
        return None, "SOB_CONSULTA"
    m = _PRECO.fullmatch(limpar_preco(texto))
    if not m or int(m[1].replace(".", "")) == 0:
        return None, "ILEGIVEL"
    return int(m[1].replace(".", "")) * 100 + int(m[2] or 0), "COM_PRECO"


def formatar(centavos: int | None) -> str:
    if centavos is None:
        return "sem preço"
    return "R$ " + f"{centavos / 100:,.2f}".translate(str.maketrans(",.", ".,"))


def ler_data(texto: str) -> date | None:
    m = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", texto)
    if not m:
        return None
    try:
        return date(int(m[3]), int(m[2]), int(m[1]))
    except ValueError:
        return None


def chave(texto: str) -> str:
    """Forma de comparação: sem acento, caixa, pontuação ou asterisco."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[a-z0-9]+", sem_acento.lower()))
