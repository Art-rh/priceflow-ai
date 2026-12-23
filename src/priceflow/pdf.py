"""Leitura independente da IA: palavras com posição, vindas do texto do PDF ou de OCR local."""
from __future__ import annotations

import hashlib
import io
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from statistics import median

import pdfplumber

MIN_PALAVRAS_TEXTO = 15  # abaixo disso a página é tratada como imagem
DPI = 200


class PDFInvalido(Exception):
    pass


@dataclass
class Palavra:
    texto: str
    x0: float
    x1: float
    y0: float
    y1: float
    riscada: bool = False
    caixa: tuple[float, float, float, float] | None = None  # posição na imagem, de 0 a 1

    @property
    def meio(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def altura(self) -> float:
        return self.y1 - self.y0


@dataclass
class Pagina:
    numero: int
    metodo: str  # TEXTO ou OCR
    palavras: list[Palavra]
    texto: str  # texto com o layout preservado, enviado à IA quando existe
    png: bytes


def sha256(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def ler_pdf(caminho: Path) -> list[Pagina]:
    if not caminho.is_file() or not caminho.read_bytes()[:1024].lstrip().startswith(b"%PDF"):
        raise PDFInvalido(f"{caminho.name} não é um PDF válido.")
    try:
        with pdfplumber.open(caminho) as pdf:
            return [_ler_pagina(p) for p in pdf.pages]
    except Exception as erro:
        raise PDFInvalido(
            f"Não foi possível abrir {caminho.name} (corrompido ou com senha): {type(erro).__name__}"
        ) from erro


def _ler_pagina(p) -> Pagina:
    imagem = p.to_image(resolution=DPI).original.convert("RGB")
    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG", optimize=True)
    brutas = p.extract_words()
    if len(brutas) >= MIN_PALAVRAS_TEXTO:
        riscos = [
            o for o in [*p.lines, *p.rects] if abs(o["bottom"] - o["top"]) < 2 and o["x1"] - o["x0"] < 120
        ]
        palavras = [
            Palavra(
                w["text"], w["x0"], w["x1"], w["top"], w["bottom"], _riscada(w, riscos),
                (w["x0"] / p.width, w["top"] / p.height, w["x1"] / p.width, w["bottom"] / p.height),
            )
            for w in brutas
        ]
        return Pagina(p.page_number, "TEXTO", palavras, p.extract_text(layout=True) or "", buffer.getvalue())
    return Pagina(p.page_number, "OCR", _ocr(imagem), "", buffer.getvalue())


def _riscada(w: dict, riscos: list[dict]) -> bool:
    altura = w["bottom"] - w["top"]
    for r in riscos:
        y = (r["top"] + r["bottom"]) / 2
        cobre = min(w["x1"], r["x1"]) - max(w["x0"], r["x0"])
        if w["top"] + altura * 0.25 < y < w["bottom"] - altura * 0.2 and cobre > 0.8 * (w["x1"] - w["x0"]):
            return True
    return False


@lru_cache(maxsize=1)
def _motor_ocr():
    import logging

    from rapidocr import RapidOCR

    motor = RapidOCR()
    logging.getLogger("RapidOCR").setLevel(logging.ERROR)
    return motor


def _ocr(imagem) -> list[Palavra]:
    import numpy as np

    r = _motor_ocr()(np.array(imagem)[:, :, ::-1])  # RGB -> BGR
    if r.boxes is None:
        return []
    # Página escaneada costuma vir torta: mede a inclinação e endireita as coordenadas.
    largas = [b for b in r.boxes if b[1][0] - b[0][0] > 150]
    angulo = median(math.atan2(b[1][1] - b[0][1], b[1][0] - b[0][0]) for b in largas) if largas else 0.0
    cos, sen = math.cos(-angulo), math.sin(-angulo)
    palavras: list[Palavra] = []
    for caixa, texto in zip(r.boxes, r.txts):
        xs = [x * cos - y * sen for x, y in caixa]
        ys = [x * sen + y * cos for x, y in caixa]
        # A caixa cobre a frase toda; reparte a largura pelos caracteres de cada palavra.
        por_letra = (max(xs) - min(xs)) / max(len(texto), 1)
        largura, altura = imagem.size
        original = (
            float(min(x for x, _ in caixa)) / largura, float(min(y for _, y in caixa)) / altura,
            float(max(x for x, _ in caixa)) / largura, float(max(y for _, y in caixa)) / altura,
        )  # fmt: skip
        inicio = 0
        for parte in texto.split():
            i = texto.index(parte, inicio)
            inicio = i + len(parte)
            palavras.append(
                Palavra(parte, min(xs) + i * por_letra, min(xs) + inicio * por_letra, min(ys), max(ys),
                        caixa=original)
            )
    return palavras
