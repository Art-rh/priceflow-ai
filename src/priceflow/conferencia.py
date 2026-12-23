"""Conferência automática da IA contra o próprio PDF.

A IA diz "JAT-01, Grade 2, 10.540,00". Aqui o código procura esse valor nas palavras da página
(texto do PDF ou OCR local) e exige que ele esteja na linha do código e na coluna da grade.
"""
from __future__ import annotations

from collections import Counter

from .dinheiro import PRECO_NO_TEXTO, chave, ler_preco, limpar_preco
from .modelos import ItemIA, PaginaIA
from .pdf import Pagina, Palavra


def _mesma_linha(a: Palavra, b: Palavra) -> bool:
    return abs(a.meio - b.meio) < 0.6 * max(a.altura, b.altura)


def _junto(texto: str) -> str:
    return chave(texto).replace(" ", "")


def _frases(palavras: list[Palavra], alvo: str) -> list[Palavra]:
    """Ocorrências de uma expressão de uma ou mais palavras, como uma caixa única."""
    procurado = _junto(alvo)
    achadas = []
    for primeira in palavras:
        lido, atual = _junto(primeira.texto), primeira
        while lido and lido != procurado and procurado.startswith(lido):
            seguintes = [p for p in palavras if _mesma_linha(p, atual) and -2 <= p.x0 - atual.x1 < 1.5 * atual.altura]
            if not seguintes:
                break
            atual = min(seguintes, key=lambda p: p.x0)
            lido += _junto(atual.texto)
        if lido and lido == procurado:
            achadas.append(
                Palavra(alvo, primeira.x0, atual.x1, primeira.y0, primeira.y1, caixa=primeira.caixa)
            )
    return achadas


def _valores(palavras: list[Palavra], preco: str) -> list[Palavra]:
    if "consulta" in preco.lower():
        return _frases(palavras, preco)
    alvo = limpar_preco(preco)
    return [p for p in palavras if limpar_preco(p.texto) == alvo]


def _sku_da_celula(valor: Palavra, skus: list[Palavra]) -> Palavra | None:
    """Código a que o valor pertence: na coluna de códigos mais próxima à esquerda, o último acima dele."""
    antes = [s for s in skus if s.x0 < valor.x0 and s.meio <= valor.meio + 0.6 * valor.altura]
    if not antes:
        return None
    coluna = max(s.x0 for s in antes)
    return max((s for s in antes if coluna - s.x0 < 3 * valor.altura), key=lambda s: s.meio)


def _rotulo_confere(valor: Palavra, sku: Palavra, rotulo: str, palavras: list[Palavra]) -> bool:
    """O rótulo está na mesma linha, à esquerda, ou é o cabeçalho da coluna do valor."""
    for f in _frases(palavras, rotulo):
        if _mesma_linha(f, valor) and sku.x0 - 2 <= f.x0 and f.x1 <= valor.x0 + 1:
            return True
        if f.y1 <= valor.y0 + 1 and abs(f.x1 - valor.x1) < 1.5 * valor.altura:
            return True
    return False


def localizar(item: ItemIA, pagina: Pagina, skus: list[Palavra]) -> tuple[str, tuple | None] | None:
    """Descrição e posição de onde o valor foi confirmado, ou None se a posição não bate com o que a IA disse."""
    rotulos = [r for r in (item.acabamento, item.grade) if r]
    for valor in _valores(pagina.palavras, item.preco):
        sku = _sku_da_celula(valor, skus)
        if sku is None or chave(sku.texto) != chave(item.sku) or valor.riscada:
            continue
        if not all(_rotulo_confere(valor, sku, r, pagina.palavras) for r in rotulos):
            continue
        if item.preco_riscado and not any(
            _mesma_linha(v, valor) and (v.riscada or pagina.metodo == "OCR")
            for v in _valores(pagina.palavras, item.preco_riscado)
        ):
            continue
        onde = f"p.{pagina.numero}, linha {item.sku}" + (f", {' / '.join(rotulos)}" if rotulos else "")
        return onde, valor.caixa
    if pagina.metodo == "OCR" and ler_preco(item.preco)[1] == "SEM_PRECO_INFORMADO":
        return _celula_vazia(item, pagina, skus)
    return None


def _celula_vazia(item: ItemIA, pagina: Pagina, skus: list[Palavra]) -> tuple[str, None] | None:
    """OCR não enxerga travessão: confirma que não há valor nenhum no cruzamento de linha e coluna."""
    linha = next((s for s in skus if chave(s.texto) == chave(item.sku)), None)
    coluna = next(iter(_frases(pagina.palavras, item.grade or item.acabamento)), None)
    if linha is None or coluna is None:
        return None
    ocupada = any(
        _mesma_linha(p, linha) and p.x0 < coluna.x1 + 5 and p.x1 > coluna.x0 - 5 for p in pagina.palavras
    )
    if ocupada:
        return None
    return f"p.{pagina.numero}, linha {item.sku}, {item.grade}: célula sem valor no OCR", None


def palavras_sku(pagina: Pagina, extraida: PaginaIA) -> list[Palavra]:
    codigos = {chave(i.sku) for i in extraida.itens if i.sku}
    return [p for p in pagina.palavras if chave(p.texto) in codigos]


def valores_nao_extraidos(pagina: Pagina, extraida: PaginaIA) -> list[str]:
    """Todo valor visível na página precisa ter virado item ou regra. Devolve o que sobrou."""
    na_pagina = Counter(v for p in pagina.palavras for v in PRECO_NO_TEXTO.findall(limpar_preco(p.texto)))
    na_pagina["—"] = sum(p.texto in "—–" for p in pagina.palavras)
    na_pagina["sob consulta"] = len(_frases(pagina.palavras, "sob consulta"))
    usados: Counter[str] = Counter()
    for i in extraida.itens:
        for texto in (i.preco, i.preco_riscado):
            situacao = ler_preco(texto)[1] if texto else None
            if situacao == "COM_PRECO":
                usados[limpar_preco(texto)] += 1
            elif situacao == "SEM_PRECO_INFORMADO":
                usados["—"] += 1
            elif situacao == "SOB_CONSULTA":
                usados["sob consulta"] += 1
    for texto in {r.texto for r in extraida.regras}:
        usados.update(PRECO_NO_TEXTO.findall(texto))
    return sorted((na_pagina - usados).elements())
