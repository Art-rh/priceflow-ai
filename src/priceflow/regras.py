"""Regras comerciais e detecção de preço fora do padrão. Nada aqui usa IA."""
from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import date, timedelta
from statistics import median

from .dinheiro import chave, formatar, ler_data, ler_preco
from .modelos import Pendencia, Periodo, RegraIA, Severidade, Variacao

DESVIO_BLOQUEIO = 0.30  # hipóteses iniciais: calibrar com tabelas reais no piloto
DESVIO_AVISO = 0.10
DESVIO_ACABAMENTO = 0.60


def pendencia(
    regra: str, severidade: Severidade, motivo: str, pagina: int | None = None, variacao: Variacao | None = None
) -> Pendencia:
    alvo = variacao.id if variacao else f"p{pagina}:{motivo}"
    return Pendencia(
        id=hashlib.sha256(f"{regra}|{alvo}".encode()).hexdigest()[:8],
        regra=regra,
        severidade=severidade,
        motivo=motivo,
        pagina=pagina,
        variacao_id=variacao.id if variacao else None,
        status="INFORMATIVA" if severidade == "INFO" else "ABERTA",
    )


def _alvos(regra: RegraIA, variacoes: list[Variacao]) -> list[Variacao]:
    return [
        v for v in variacoes
        if chave(v.sku) == chave(regra.sku)
        and (not regra.acabamento or chave(v.acabamento) == chave(regra.acabamento))
        and (not regra.grade or chave(v.grade) == chave(regra.grade))
    ]  # fmt: skip


def aplicar_regras(
    variacoes: list[Variacao], regras: list[tuple[int, RegraIA]], vigencia: date | None
) -> list[Pendencia]:
    """Monta os períodos de preço de cada variação e aplica errata, promoção e fim de linha."""
    avisos: list[Pendencia] = []
    for v in variacoes:
        v.periodos = [Periodo(inicio=vigencia, fim=None, centavos=v.centavos_impresso, tipo="NORMAL")]

    for pagina, regra in regras:
        if regra.tipo == "CORRECAO":
            avisos.append(_corrigir(regra, pagina, variacoes))
    avisos += _promocoes(variacoes, regras, vigencia)
    for pagina, regra in regras:
        if regra.tipo == "FIM_DE_LINHA":
            avisos.append(_encerrar(regra, pagina, variacoes))
    return avisos


def _corrigir(regra: RegraIA, pagina: int, variacoes: list[Variacao]) -> Pendencia:
    alvos = _alvos(regra, variacoes)
    novo, _ = ler_preco(regra.valor) if regra.valor else (None, None)
    if len(alvos) != 1 or novo is None or alvos[0].preco_riscado_texto:
        return pendencia(
            "ERRATA_SEM_ALVO", "BLOQUEIO", f"Errata não aplicada, alvo ou valor ambíguo: “{regra.texto}”", pagina
        )
    v = alvos[0]
    v.periodos = [p.model_copy(update={"centavos": novo, "tipo": "CORRIGIDO"}) for p in v.periodos]
    v.paginas = sorted({*v.paginas, pagina})
    return pendencia(
        "ERRATA_APLICADA", "INFO",
        f"Impresso {formatar(v.centavos_impresso)}, corrigido para {formatar(novo)} pela errata: “{regra.texto}”",
        pagina, v,
    )  # fmt: skip


def _promocoes(
    variacoes: list[Variacao], regras: list[tuple[int, RegraIA]], vigencia: date | None
) -> list[Pendencia]:
    avisos = []
    for v in (v for v in variacoes if v.preco_riscado_texto):
        # Vale a nota que cita o código, ou a nota de rodapé da mesma página sem código.
        notas = [
            (p, r) for p, r in regras
            if r.tipo == "PROMOCAO" and (v in _alvos(r, variacoes) or (not r.sku and p in v.paginas))
        ]  # fmt: skip
        fins = {ler_data(r.data) for _, r in notas} - {None}
        normal, _ = ler_preco(v.preco_riscado_texto)
        voltas = {ler_preco(r.valor)[0] for _, r in notas if r.valor} - {None, v.centavos_impresso}
        if len(fins) != 1 or normal is None or voltas - {normal}:
            avisos.append(
                pendencia("PROMOCAO_AMBIGUA", "BLOQUEIO", "Promoção sem prazo único ou com preço normal divergente",
                          v.paginas[0], v)
            )  # fmt: skip
            continue
        fim = fins.pop()
        v.periodos = [
            Periodo(inicio=vigencia, fim=fim, centavos=v.centavos_impresso, tipo="PROMOCAO"),
            Periodo(inicio=fim + timedelta(days=1), fim=None, centavos=normal, tipo="NORMAL"),
        ]
        avisos.append(
            pendencia("PROMOCAO", "INFO",
                      f"{formatar(v.centavos_impresso)} até {fim:%d/%m/%Y}; depois volta a {formatar(normal)}",
                      v.paginas[0], v)
        )  # fmt: skip
    return avisos


def _encerrar(regra: RegraIA, pagina: int, variacoes: list[Variacao]) -> Pendencia:
    alvos, fim = _alvos(regra, variacoes), ler_data(regra.data)
    if len(alvos) != 1 or fim is None:
        return pendencia(
            "FIM_DE_LINHA_SEM_ALVO", "BLOQUEIO", f"Nota não aplicada, alvo ou data ambíguos: “{regra.texto}”", pagina
        )
    v = alvos[0]
    v.periodos = [
        p.model_copy(update={"fim": min(p.fim or fim, fim)}) for p in v.periodos if p.inicio is None or p.inicio <= fim
    ]
    return pendencia("FIM_DE_LINHA", "INFO", f"Sai de linha: pedidos até {fim:%d/%m/%Y}", pagina, v)


def precos_fora_do_padrao(variacoes: list[Variacao]) -> list[Pendencia]:
    """Compara cada preço com o padrão da própria tabela. Só alerta, nunca corrige.

    Grades: em cada linha, a relação entre as grades deveria se repetir (Grade 2 custa ~7% a mais
    que Grade 1...). A mediana aguenta um valor errado sem contaminar os vizinhos.
    """
    achados = []
    linhas: dict[tuple, dict[str, Variacao]] = defaultdict(dict)
    produtos: dict[tuple, list[Variacao]] = defaultdict(list)
    for v in variacoes:
        if v.centavos_impresso is None:
            continue
        if v.grade and not v.acabamento:
            linhas[(v.sku, v.configuracao)][chave(v.grade)] = v
        else:
            produtos[(v.sku, v.configuracao)].append(v)

    completas = [linha for linha in linhas.values() if len(linha) >= 3]
    if len(completas) >= 4:
        fatores: dict[str, list[float]] = defaultdict(list)
        for linha in completas:
            meio = median(v.centavos_impresso for v in linha.values())
            for grade, v in linha.items():
                fatores[grade].append(v.centavos_impresso / meio)
        tipico = {g: median(f) for g, f in fatores.items()}
        for linha in completas:
            base = median(v.centavos_impresso / tipico[g] for g, v in linha.items())
            for grade, v in linha.items():
                esperado = base * tipico[grade]
                desvio = v.centavos_impresso / esperado - 1
                if abs(desvio) < DESVIO_AVISO:
                    continue
                vizinhos = ", ".join(f"{x.grade} {formatar(x.centavos_impresso)}" for x in linha.values() if x is not v)
                achados.append(
                    pendencia(
                        "PRECO_FORA_DO_PADRAO",
                        "BLOQUEIO" if abs(desvio) >= DESVIO_BLOQUEIO else "AVISO",
                        f"{formatar(v.centavos_impresso)} está {abs(desvio):.0%} {'abaixo' if desvio < 0 else 'acima'} "
                        f"do padrão desta tabela para {v.grade} (perto de {formatar(round(esperado, -3))}). "
                        f"Mesma linha: {vizinhos}. Confirmar com o fornecedor.",
                        v.paginas[0], v,
                    )  # fmt: skip
                )
    for grupo in produtos.values():
        if len(grupo) < 2:
            continue
        for v in grupo:
            outros = median(x.centavos_impresso for x in grupo if x is not v)
            if not 1 - DESVIO_ACABAMENTO < v.centavos_impresso / outros < 1 / (1 - DESVIO_ACABAMENTO):
                achados.append(
                    pendencia("PRECO_FORA_DO_PADRAO", "BLOQUEIO",
                              f"{formatar(v.centavos_impresso)} destoa dos outros acabamentos (perto de {formatar(int(outros))}).",
                              v.paginas[0], v)
                )  # fmt: skip
    return achados
