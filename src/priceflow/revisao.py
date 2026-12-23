"""Conferência humana: decisões registradas e trava de aprovação."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime

from .modelos import Aprovacao, Decisao, Resultado


class RevisaoInvalida(Exception):
    pass


def _agora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def assinatura(r: Resultado) -> str:
    dados = [v.model_dump(mode="json") for v in r.variacoes] + [p.model_dump(mode="json") for p in r.pendencias]
    return hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()[:16]


def decidir(
    r: Resultado, pendencia_id: str, acao: str, responsavel: str, motivo: str,
    referencia: str = "", novo_centavos: int | None = None,
) -> Decisao:  # fmt: skip
    """CONFIRMAR mantém o valor, CORRIGIR troca, EXCLUIR tira a linha da importação."""
    p = next((p for p in r.pendencias if p.id == pendencia_id), None)
    if p is None or p.status == "INFORMATIVA":
        raise RevisaoInvalida("Pendência não encontrada.")
    if not responsavel.strip() or not motivo.strip():
        raise RevisaoInvalida("Informe responsável e motivo.")
    v = r.variacao_por_id(p.variacao_id)
    if p.regra == "PAGINA_NAO_LIDA":
        raise RevisaoInvalida("Página não lida não se resolve por decisão: processe o PDF de novo.")
    antes = v.centavos_impresso if v else None
    if acao in ("CORRIGIR", "EXCLUIR") and v is None:
        raise RevisaoInvalida("Esta pendência não é de uma linha de preço: só pode ser confirmada.")
    if acao in ("CONFIRMAR", "CORRIGIR") and p.severidade == "BLOQUEIO" and not referencia.strip():
        raise RevisaoInvalida("Informe quem ou o que confirmou o valor (e-mail, ligação, nova tabela).")
    if acao == "CORRIGIR":
        if not novo_centavos or novo_centavos <= 0:
            raise RevisaoInvalida("Informe o preço correto.")
        if len(v.periodos) != 1:
            raise RevisaoInvalida("Item com mais de um período de preço: exclua e trate à parte.")
        v.periodos[0].centavos = novo_centavos
        v.periodos[0].tipo = "REVISADO"
        v.situacao = "COM_PRECO"
    elif acao == "EXCLUIR":
        v.excluida = True
    elif acao != "CONFIRMAR":
        raise RevisaoInvalida(f"Ação desconhecida: {acao}")
    p.status = "RESOLVIDA"
    decisao = Decisao(
        pendencia_id=p.id, acao=acao, responsavel=responsavel.strip(), motivo=motivo.strip(),
        referencia=referencia.strip(), centavos_antes=antes,
        centavos_depois=novo_centavos if acao == "CORRIGIR" else (None if acao == "EXCLUIR" else antes),
        quando=_agora(),
    )  # fmt: skip
    r.decisoes.append(decisao)
    r.aprovacao = None
    return decisao


def aprovar(r: Resultado, responsavel: str) -> Aprovacao:
    if r.bloqueios_abertos:
        raise RevisaoInvalida(f"{len(r.bloqueios_abertos)} bloqueio(s) em aberto: resolva antes de aprovar.")
    if not responsavel.strip():
        raise RevisaoInvalida("Informe quem está aprovando.")
    r.aprovacao = Aprovacao(responsavel=responsavel.strip(), quando=_agora(), assinatura=assinatura(r))
    return r.aprovacao


def aprovado(r: Resultado) -> bool:
    return r.aprovacao is not None and not r.bloqueios_abertos and r.aprovacao.assinatura == assinatura(r)
