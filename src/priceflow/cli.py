"""Uso: priceflow processar tabela.pdf [--ao-vivo] [--data 2027-02-01] | priceflow avaliar tabela.pdf gabarito.csv"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from .avaliacao import avaliar
from .dinheiro import chave
from .excel import exportar
from .ia import MODELO_PADRAO
from .pdf import PDFInvalido
from .pipeline import processar


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="priceflow", description="Tabela de preços em PDF para planilha conferida")
    sub = ap.add_subparsers(dest="comando", required=True)
    for nome in ("processar", "avaliar"):
        s = sub.add_parser(nome)
        s.add_argument("pdf", type=Path)
        s.add_argument("--modelo", default=MODELO_PADRAO)
        s.add_argument("--ao-vivo", action="store_true", help="ignora a gravação e chama a IA")
        if nome == "processar":
            s.add_argument("--saida", type=Path, default=Path("saida"))
            s.add_argument("--data", type=date.fromisoformat, help="data de referência dos preços (AAAA-MM-DD)")
        else:
            s.add_argument("gabarito", type=Path)
    a = ap.parse_args()

    try:
        r = processar(a.pdf, modelo=a.modelo, ao_vivo=a.ao_vivo)
    except PDFInvalido as erro:
        print(f"Erro: {erro}")
        return 2
    if a.comando == "avaliar":
        notas = avaliar(r, a.gabarito)
        erros = notas.pop("Erros")
        for k, v in notas.items():
            print(f"{k}: {v}")
        print(*erros, sep="\n")
        return 1 if erros else 0

    base = chave(f"{r.fornecedor} tabela {r.tabela}").replace(" ", "_")
    planilha = exportar(r, a.saida / f"{base}_CONFERENCIA.xlsx", a.data)
    (a.saida / f"{base}.json").write_text(r.model_dump_json(indent=1), encoding="utf-8")
    origem = {p.origem for p in r.paginas if p.origem}
    print(f"{r.fornecedor}, tabela {r.tabela}, vigência {r.vigencia_inicio}  [leitura: {', '.join(origem) or 'falhou'}]")
    print(f"{len(r.variacoes)} combinações, {len({v.sku for v in r.variacoes})} códigos, {r.total_paginas} páginas")
    for p in r.pendencias:
        if p.status == "ABERTA":
            v = r.variacao_por_id(p.variacao_id)
            print(f"  {p.severidade}: {f'{v.sku or v.produto} {v.variacao}. ' if v else ''}{p.motivo}")
    print(f"Planilha: {planilha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
