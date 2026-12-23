"""Orquestra: PDF -> IA por página -> conferência -> regras -> Resultado."""
from __future__ import annotations

import hashlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from . import conferencia, ia, regras
from .dinheiro import chave, ler_data, ler_preco
from .modelos import Condicao, ItemIA, LeituraPagina, PaginaIA, Pendencia, RegraIA, Resultado, Variacao
from .pdf import Pagina, ler_pdf, sha256

GRAVACOES = Path(__file__).resolve().parents[2] / "gravacoes"


def processar(
    caminho: Path, modelo: str = ia.MODELO_PADRAO, ao_vivo: bool = False, gravacoes: Path = GRAVACOES, chamar=None,
    progresso=None,
) -> Resultado:
    """progresso(prontas, total) é chamado ao começar e a cada página lida."""
    caminho = Path(caminho)
    paginas = ler_pdf(caminho)
    sha = sha256(caminho)

    def ler(p: Pagina) -> tuple[Pagina, PaginaIA | None, LeituraPagina]:
        try:
            saida, info = ia.extrair(p, sha, gravacoes, modelo, ao_vivo, chamar)
            return p, saida, info
        except ia.FalhaIA as erro:
            return p, None, LeituraPagina(pagina=p.numero, metodo=p.metodo, itens=0, modelo=modelo, erro=str(erro))

    avisar = progresso or (lambda prontas, total: None)
    avisar(0, len(paginas))
    with ThreadPoolExecutor(max_workers=5) as fila:
        tarefas = [fila.submit(ler, p) for p in paginas]
        for prontas, _ in enumerate(as_completed(tarefas), 1):
            avisar(prontas, len(paginas))
    lidas = [t.result() for t in tarefas]
    return montar(caminho.name, sha, lidas)


def montar(nome: str, sha: str, lidas: list[tuple[Pagina, PaginaIA | None, LeituraPagina]]) -> Resultado:
    pendencias: list[Pendencia] = []
    variacoes: list[Variacao] = []
    notas: list[tuple[int, RegraIA]] = []
    condicoes: list[Condicao] = []
    vezes: Counter[str] = Counter()
    produto_anterior: tuple[str, str, int] | None = None  # família do código, nome, página

    for pagina, saida, info in lidas:
        n = pagina.numero
        if saida is None:
            pendencias.append(regras.pendencia("PAGINA_NAO_LIDA", "BLOQUEIO", f"Página {n} não foi lida: {info.erro}", n))
            produto_anterior = None
            continue
        skus = conferencia.palavras_sku(pagina, saida)
        for item in saida.itens:
            familia = chave(item.sku).split(" ")[0]
            herdado_de = None
            if item.produto:
                produto_anterior = (familia, item.produto, n)
            elif produto_anterior and produto_anterior[0] == familia:
                herdado_de = produto_anterior[2]
                item = item.model_copy(update={"produto": produto_anterior[1]})
            v = _variacao(item, pagina, skus, herdado_de)
            vezes[v.id] += 1
            if vezes[v.id] > 1:  # cada linha repetida precisa da própria decisão
                v.id = f"{v.id}-{vezes[v.id]}"
            variacoes.append(v)
            pendencias += _checar(v, pagina, herdado_de)
        for valor in conferencia.valores_nao_extraidos(pagina, saida):
            pendencias.append(
                regras.pendencia("VALOR_NAO_EXTRAIDO", "BLOQUEIO", f"“{valor}” está na página {n} e não virou item", n)
            )
        for r in saida.regras:
            notas.append((n, r))
            condicoes.append(Condicao(tipo=r.tipo, texto=r.texto, pagina=n))
        for duvida in saida.duvidas:
            pendencias.append(regras.pendencia("DUVIDA_DA_IA", "AVISO", duvida, n))

    for v in variacoes:
        total = vezes[v.id.split("-")[0]]
        if total > 1:
            pendencias.append(
                regras.pendencia("VARIACAO_REPETIDA", "BLOQUEIO", f"{v.sku} | {v.variacao} aparece {total} vezes",
                                 v.paginas[0], v)
            )  # fmt: skip

    cabecalhos = [s for _, s, _ in lidas if s]
    vigencia = _unico(cabecalhos, "vigencia_inicio")
    inicio = ler_data(vigencia)
    for campo, valor in (("fornecedor", _unico(cabecalhos, "fornecedor")), ("vigência", inicio)):
        if not valor:
            pendencias.append(
                regras.pendencia("CABECALHO_INCOMPLETO", "BLOQUEIO", f"Não foi possível identificar: {campo}", 1)
            )
    pendencias += regras.aplicar_regras(variacoes, notas, inicio)
    pendencias += regras.precos_fora_do_padrao(variacoes)

    ordem = {"BLOQUEIO": 0, "AVISO": 1, "INFO": 2}
    return Resultado(
        arquivo=nome,
        sha256=sha,
        fornecedor=_unico(cabecalhos, "fornecedor"),
        tabela=_unico(cabecalhos, "tabela_numero"),
        substitui=_unico(cabecalhos, "substitui_numero"),
        vigencia_inicio=inicio,
        processado_em=datetime.now().astimezone().isoformat(timespec="seconds"),
        total_paginas=len(lidas),
        paginas=[info for _, _, info in lidas],
        variacoes=variacoes,
        condicoes=condicoes,
        pendencias=sorted({p.id: p for p in pendencias}.values(), key=lambda p: ordem[p.severidade]),
    )


def _variacao(item: ItemIA, pagina: Pagina, skus, herdado_de: int | None) -> Variacao:
    centavos, situacao = ler_preco(item.preco)
    evidencia, caixa = conferencia.localizar(item, pagina, skus) or ("", None)
    codigo = item.sku or item.produto
    identidade = "|".join(chave(x) for x in (codigo, item.configuracao, item.acabamento, item.grade))
    return Variacao(
        id=hashlib.sha256(identidade.encode()).hexdigest()[:12],
        sku=item.sku.strip(),
        produto=item.produto.strip(),
        categoria=item.categoria.strip(),
        configuracao=item.configuracao.strip(),
        medidas=item.medidas.strip(),
        acabamento=item.acabamento.strip(" *"),
        grade=item.grade.strip(),
        preco_texto=item.preco,
        preco_riscado_texto=item.preco_riscado,
        centavos_impresso=centavos,
        situacao=situacao,
        paginas=sorted({pagina.numero, herdado_de or pagina.numero}, reverse=True),
        metodo=pagina.metodo,
        evidencia=evidencia,
        caixa=caixa,
    )


def _checar(v: Variacao, pagina: Pagina, herdado_de: int | None) -> list[Pendencia]:
    achados = []
    n = pagina.numero

    def anotar(regra, severidade, motivo):
        achados.append(regras.pendencia(regra, severidade, motivo, n, v))

    if not v.sku or not v.produto:
        anotar("SEM_IDENTIFICACAO", "BLOQUEIO", "Linha sem código ou sem nome de produto confirmado")
    if v.situacao == "ILEGIVEL":
        anotar("PRECO_ILEGIVEL", "BLOQUEIO", f"Preço não reconhecido: “{v.preco_texto}”")
    elif not v.evidencia:
        anotar("SEM_EVIDENCIA", "BLOQUEIO",
               f"“{v.preco_texto}” não foi confirmado na linha e na coluna indicadas pela IA")  # fmt: skip
    if v.situacao == "SOB_CONSULTA":
        anotar("SOB_CONSULTA", "INFO", "Preço sob consulta: pedir cotação")
    if v.situacao == "SEM_PRECO_INFORMADO":
        anotar("SEM_PRECO", "INFO", "Travessão no PDF: opção sem preço nesta tabela")
    if herdado_de and herdado_de != n:
        anotar("NOME_HERDADO", "INFO", f"Nome “{v.produto}” veio da página {herdado_de}")
    return achados


def _unico(cabecalhos: list[PaginaIA], campo: str) -> str:
    valores = Counter(getattr(c, campo).strip() for c in cabecalhos if getattr(c, campo).strip())
    return valores.most_common(1)[0][0] if valores else ""
