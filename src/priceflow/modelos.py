"""Contratos de dados. A IA só preenche as classes *IA; o resto é calculado por código."""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

# --- O que a IA devolve: apenas transcrição, tudo em texto literal. "" = não consta. ---


class ItemIA(BaseModel):
    sku: str
    produto: str
    categoria: str
    configuracao: str
    medidas: str
    acabamento: str
    grade: str
    preco: str
    preco_riscado: str


TipoRegra = Literal["CORRECAO", "PROMOCAO", "FIM_DE_LINHA", "GRADE_TECIDO", "CONDICAO"]


class RegraIA(BaseModel):
    tipo: TipoRegra
    texto: str
    sku: str
    acabamento: str
    grade: str
    valor: str
    data: str


class PaginaIA(BaseModel):
    fornecedor: str
    tabela_numero: str
    substitui_numero: str
    vigencia_inicio: str
    itens: list[ItemIA]
    regras: list[RegraIA]
    duvidas: list[str]


# --- Domínio ---

Situacao = Literal["COM_PRECO", "SEM_PRECO_INFORMADO", "SOB_CONSULTA", "ILEGIVEL"]
Severidade = Literal["BLOQUEIO", "AVISO", "INFO"]


class Periodo(BaseModel):
    inicio: date | None
    fim: date | None  # inclusivo; None = sem data final no documento
    centavos: int | None
    tipo: Literal["NORMAL", "PROMOCAO", "CORRIGIDO", "REVISADO"]


class Variacao(BaseModel):
    id: str
    sku: str
    produto: str
    categoria: str = ""
    configuracao: str = ""
    medidas: str = ""
    acabamento: str = ""
    grade: str = ""
    preco_texto: str
    preco_riscado_texto: str = ""
    centavos_impresso: int | None
    situacao: Situacao
    periodos: list[Periodo] = Field(default_factory=list)
    paginas: list[int]
    metodo: str  # como a conferência independente leu a página: TEXTO ou OCR
    evidencia: str = ""
    caixa: tuple[float, float, float, float] | None = None  # onde o preço está na imagem, de 0 a 1
    excluida: bool = False

    @property
    def variacao(self) -> str:
        # Sem configuração, a medida é o que diferencia dois SKUs do mesmo produto.
        partes = [self.configuracao or self.medidas, self.acabamento, self.grade]
        return " | ".join(p for p in partes if p)

    def periodo_em(self, dia: date) -> Periodo | None:
        for p in self.periodos:
            if (p.inicio is None or p.inicio <= dia) and (p.fim is None or dia <= p.fim):
                return p
        return None


class Pendencia(BaseModel):
    id: str
    regra: str
    severidade: Severidade
    motivo: str
    pagina: int | None = None
    variacao_id: str | None = None
    status: Literal["ABERTA", "RESOLVIDA", "INFORMATIVA"] = "ABERTA"


class Condicao(BaseModel):
    tipo: str
    texto: str
    pagina: int


class LeituraPagina(BaseModel):
    pagina: int
    metodo: str
    itens: int
    modelo: str = ""
    origem: str = ""  # AO_VIVO ou GRAVACAO
    lido_em: str = ""
    segundos: float = 0
    tokens_entrada: int = 0
    tokens_saida: int = 0
    custo_usd: float | None = None
    erro: str = ""


class Decisao(BaseModel):
    pendencia_id: str
    acao: Literal["CONFIRMAR", "CORRIGIR", "EXCLUIR"]
    responsavel: str
    motivo: str
    referencia: str = ""
    centavos_antes: int | None = None
    centavos_depois: int | None = None
    quando: str


class Aprovacao(BaseModel):
    responsavel: str
    quando: str
    assinatura: str  # hash dos dados aprovados: se algo mudar, a aprovação cai


class Resultado(BaseModel):
    arquivo: str
    sha256: str
    fornecedor: str
    tabela: str
    substitui: str
    vigencia_inicio: date | None
    processado_em: str
    total_paginas: int
    paginas: list[LeituraPagina]
    variacoes: list[Variacao]
    condicoes: list[Condicao]
    pendencias: list[Pendencia]
    decisoes: list[Decisao] = Field(default_factory=list)
    aprovacao: Aprovacao | None = None

    def variacao_por_id(self, id_: str | None) -> Variacao | None:
        return next((v for v in self.variacoes if v.id == id_), None)

    @property
    def bloqueios_abertos(self) -> list[Pendencia]:
        return [p for p in self.pendencias if p.severidade == "BLOQUEIO" and p.status == "ABERTA"]
