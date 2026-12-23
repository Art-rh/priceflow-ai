"""Compara um Resultado com o gabarito. O pipeline nunca lê o gabarito."""
from __future__ import annotations

import csv
from pathlib import Path

from .dinheiro import chave, ler_preco
from .modelos import Resultado


def _chave(sku: str, configuracao: str, acabamento: str, grade: str) -> tuple:
    return tuple(chave(x) for x in (sku, configuracao, acabamento, grade))


def avaliar(r: Resultado, gabarito: Path) -> dict:
    with gabarito.open(encoding="utf-8") as f:
        esperado = {_chave(x["sku"], x["configuracao"], x["acabamento"], x["grade"]): x for x in csv.DictReader(f)}
    obtido = {_chave(v.sku, v.configuracao, v.acabamento, v.grade): v for v in r.variacoes}
    erros = [f"faltou {k}" for k in esperado.keys() - obtido.keys()]
    erros += [f"sobrou {k}" for k in obtido.keys() - esperado.keys()]
    certos_preco = certos_nulo = nomes = 0
    for k in esperado.keys() & obtido.keys():
        centavos, situacao = ler_preco(esperado[k]["preco"])
        v = obtido[k]
        if (v.centavos_impresso, v.situacao) == (centavos, situacao):
            certos_preco += centavos is not None
            certos_nulo += centavos is None
        else:
            erros.append(f"{k}: esperado {esperado[k]['preco']}, obtido {v.preco_texto}")
        if chave(v.produto) == chave(esperado[k]["produto"]):
            nomes += 1
        else:
            erros.append(f"{k}: produto {v.produto!r}")
    com_preco = sum(ler_preco(x["preco"])[0] is not None for x in esperado.values())
    return {
        "Combinações": f"{len(esperado.keys() & obtido.keys())}/{len(esperado)}",
        "Combinações a mais": len(obtido.keys() - esperado.keys()) + len(r.variacoes) - len(obtido),
        "Preços corretos": f"{certos_preco}/{com_preco}",
        "Sem preço corretos": f"{certos_nulo}/{len(esperado) - com_preco}",
        "Nomes corretos": f"{nomes}/{len(esperado)}",
        "Confirmados no PDF": f"{sum(bool(v.evidencia) for v in r.variacoes)}/{len(r.variacoes)}",
        "Custo da IA (US$)": round(sum(p.custo_usd or 0 for p in r.paginas), 4),
        "Erros": sorted(erros),
    }
