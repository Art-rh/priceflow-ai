"""Planilha de saída. A primeira aba responde ao pedido: produto, variação e preço."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import VERSAO
from .ia import VERSAO_PROMPT
from .modelos import Resultado, Variacao
from .revisao import aprovado

_CABECALHO = PatternFill("solid", fgColor="1F4E4A")
_CORES = {
    "BLOQUEIO": PatternFill("solid", fgColor="F8CBAD"),
    "AVISO": PatternFill("solid", fgColor="FFF2CC"),
}
_REAIS = '"R$" #,##0.00'
_DATA = "dd/mm/yyyy"
_SITUACAO = {
    "COM_PRECO": "Com preço",
    "SEM_PRECO_INFORMADO": "Sem preço na tabela",
    "SOB_CONSULTA": "Sob consulta",
    "ILEGIVEL": "Ilegível",
}


def _reais(centavos: int | None) -> float | None:
    return None if centavos is None else centavos / 100


def _aba(wb: Workbook, nome: str, colunas: list[tuple[str, int, str | None]], linhas: list[tuple], cores=None):
    ws = wb.create_sheet(nome)
    ws.append([c[0] for c in colunas])
    for linha in linhas:
        ws.append(linha)
    for i, (_, largura, formato) in enumerate(colunas, 1):
        letra = get_column_letter(i)
        ws.column_dimensions[letra].width = largura
        topo = ws[f"{letra}1"]
        topo.font, topo.fill = Font(bold=True, color="FFFFFF"), _CABECALHO
        topo.alignment = Alignment(vertical="center", wrap_text=True)
        for celula in ws[letra][1:]:
            celula.alignment = Alignment(vertical="top", wrap_text=largura >= 40)
            if formato:
                celula.number_format = formato
            if isinstance(celula.value, str):
                celula.data_type = "s"  # texto do PDF nunca vira fórmula
    for n, cor in enumerate(cores or [], 2):
        if cor:
            for celula in ws[n]:
                celula.fill = cor
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    return ws


def exportar(r: Resultado, destino: Path, referencia: date | None = None) -> Path:
    """Gera o .xlsx com os preços válidos na data de referência (padrão: início da vigência)."""
    dia = referencia or r.vigencia_inicio or date.today()
    ok = aprovado(r)
    abertas = {}
    for p in r.pendencias:
        if p.variacao_id and p.status == "ABERTA":
            atual = abertas.get(p.variacao_id)
            if atual is None or p.severidade == "BLOQUEIO":
                abertas[p.variacao_id] = p
    observacoes: dict[str, list[str]] = {}
    for p in r.pendencias:
        if p.variacao_id:
            observacoes.setdefault(p.variacao_id, []).append(p.motivo)
    for d in r.decisoes:
        p = next(p for p in r.pendencias if p.id == d.pendencia_id)
        if p.variacao_id:
            observacoes[p.variacao_id].append(f"{d.acao} por {d.responsavel}: {d.motivo}")

    def conferencia(v: Variacao) -> str:
        if v.excluida:
            return "EXCLUÍDO DA IMPORTAÇÃO"
        if v.id in abertas:
            return "BLOQUEADO" if abertas[v.id].severidade == "BLOQUEIO" else "VERIFICAR"
        return "Aprovado" if ok else "Sem pendência"

    wb = Workbook()
    wb.remove(wb.active)

    linhas, cores = [], []
    for v in r.variacoes:
        p = v.periodo_em(dia)
        linhas.append((
            v.produto, v.variacao, _reais(p.centavos) if p else None, conferencia(v), v.sku, v.medidas,
            _SITUACAO[v.situacao] if p else "Fora de vigência na data", _reais(v.centavos_impresso),
            p.tipo.capitalize().replace("Promocao", "Promoção") if p and p.centavos is not None else None,
            p.inicio if p else None, p.fim if p else None,
            ", ".join(map(str, v.paginas)), " ".join(observacoes.get(v.id, [])),
        ))  # fmt: skip
        cores.append(_CORES.get(abertas[v.id].severidade) if v.id in abertas else None)
    _aba(wb, "Preços", [
        ("Produto", 26, None), ("Variação", 36, None), (f"Preço em {dia:%d/%m/%Y}", 16, _REAIS),
        ("Conferência", 18, None), ("Código", 11, None), ("Medidas (cm)", 17, None), ("Situação", 20, None),
        ("Preço impresso", 16, _REAIS), ("Tipo", 12, None), ("Válido de", 12, _DATA), ("Válido até", 12, _DATA),
        ("Página", 8, None), ("Observação", 80, None),
    ], linhas, cores)  # fmt: skip

    _aba(wb, "Vigências", [
        ("Código", 11, None), ("Produto", 26, None), ("Variação", 36, None), ("Preço", 16, _REAIS),
        ("Tipo", 12, None), ("Válido de", 12, _DATA), ("Válido até", 12, _DATA), ("Situação", 20, None),
    ], [
        (v.sku, v.produto, v.variacao, _reais(p.centavos), p.tipo.capitalize().replace("Promocao", "Promoção"),
         p.inicio, p.fim, _SITUACAO[v.situacao])
        for v in r.variacoes for p in v.periodos
    ])  # fmt: skip

    linhas, cores = [], []
    for p in r.pendencias:
        v = r.variacao_por_id(p.variacao_id)
        d = next((d for d in reversed(r.decisoes) if d.pendencia_id == p.id), None)
        linhas.append((
            p.severidade, p.status, p.regra, v.sku if v else None, v.produto if v else None,
            v.variacao if v else None, _reais(v.centavos_impresso) if v else None, p.motivo, p.pagina,
            d.acao if d else None, d.responsavel if d else None, d.motivo if d else None,
            d.referencia if d else None, d.quando if d else None,
        ))  # fmt: skip
        cores.append(_CORES.get(p.severidade) if p.status == "ABERTA" else None)
    _aba(wb, "Conferência", [
        ("Severidade", 12, None), ("Status", 14, None), ("Regra", 24, None), ("Código", 11, None),
        ("Produto", 24, None), ("Variação", 30, None), ("Preço impresso", 16, _REAIS), ("Motivo", 80, None),
        ("Página", 8, None), ("Decisão", 12, None), ("Responsável", 16, None), ("Justificativa", 40, None),
        ("Referência", 24, None), ("Quando", 26, None),
    ], linhas, cores)  # fmt: skip

    _aba(wb, "Condições", [("Tipo", 18, None), ("Texto original", 110, None), ("Página", 8, None)],
         [(c.tipo, c.texto, c.pagina) for c in r.condicoes])  # fmt: skip

    _aba(wb, "Auditoria", [
        ("Código", 11, None), ("Variação", 36, None), ("Lido pela IA (literal)", 20, None),
        ("Riscado no PDF", 16, None), ("Confirmado em", 48, None), ("Segunda leitura", 16, None),
        ("ID da variação", 16, None),
    ], [
        (v.sku, v.variacao, v.preco_texto, v.preco_riscado_texto or None, v.evidencia or "NÃO CONFIRMADO",
         "Texto do PDF" if v.metodo == "TEXTO" else "OCR local", v.id)
        for v in r.variacoes
    ])  # fmt: skip

    contagem = [
        ("Status da tabela", "APROVADA" if ok else "EM CONFERÊNCIA: não importar para o sistema"),
        ("Aprovada por", f"{r.aprovacao.responsavel} em {r.aprovacao.quando}" if ok else None),
        ("Fornecedor", r.fornecedor),
        ("Tabela", f"nº {r.tabela}" + (f" (substitui a nº {r.substitui})" if r.substitui else "")),
        ("Vigência a partir de", r.vigencia_inicio),
        ("Data de referência dos preços", dia),
        ("Combinações de produto e variação", len(r.variacoes)),
        ("Códigos", len({v.sku for v in r.variacoes})),
        ("Com preço", sum(v.centavos_impresso is not None for v in r.variacoes)),
        ("Sem preço (travessão ou sob consulta)", sum(v.centavos_impresso is None for v in r.variacoes)),
        ("Bloqueios em aberto", len(r.bloqueios_abertos)),
        ("Avisos em aberto", sum(p.severidade == "AVISO" and p.status == "ABERTA" for p in r.pendencias)),
        ("Páginas lidas", f"{sum(not p.erro for p in r.paginas)} de {r.total_paginas}"),
        ("Arquivo", r.arquivo),
        ("SHA-256 do PDF", r.sha256),
        ("Processado em", r.processado_em),
        ("Versão", f"PriceFlow {VERSAO}, prompt {VERSAO_PROMPT}"),
    ]
    ws = _aba(wb, "Resumo", [("Campo", 40, None), ("Valor", 70, None)], contagem)
    for celula in ws["B"]:
        celula.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        if isinstance(celula.value, date):
            celula.number_format = _DATA
    ws.append([])
    ws.append(["Página", "Leitura"])
    for p in r.paginas:
        origem = "chamada ao vivo" if p.origem == "AO_VIVO" else "gravação de chamada real"
        ws.append([
            f"Página {p.pagina}",
            f"FALHOU: {p.erro}" if p.erro else
            f"{p.itens} itens | {p.modelo} | {origem} de {p.lido_em[:16].replace('T', ' ')} | {p.segundos}s | "
            f"conferida por {'texto do PDF' if p.metodo == 'TEXTO' else 'OCR local'}",
        ])  # fmt: skip
    destino.parent.mkdir(parents=True, exist_ok=True)
    wb.save(destino)
    return destino
