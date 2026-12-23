"""Etapa de IA: um modelo de visão transcreve cada página para o contrato PaginaIA.

Três fontes, mesma saída:
- API da Anthropic (ANTHROPIC_API_KEY);
- linha de comando da Anthropic instalada e logada na máquina (comando `claude`);
- gravação de uma chamada real anterior, sempre identificada como GRAVACAO na planilha.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError

from .modelos import LeituraPagina, PaginaIA
from .pdf import Pagina

MODELO_PADRAO = "claude-haiku-5-5"
PROMPT = (Path(__file__).parent / "prompt.txt").read_text(encoding="utf-8")
ESQUEMA = json.dumps(PaginaIA.model_json_schema(), ensure_ascii=False)
VERSAO_PROMPT = hashlib.sha256((PROMPT + ESQUEMA).encode()).hexdigest()[:8]
TENTATIVAS = 2


class FalhaIA(Exception):
    pass


def _pedido(pagina: Pagina) -> str:
    if pagina.texto:
        return f"Página {pagina.numero}. Texto com layout:\n<documento>\n{pagina.texto}\n</documento>"
    return f"Página {pagina.numero}. Página digitalizada, sem camada de texto: leia pela imagem."


def _chamar_api(pagina: Pagina, modelo: str) -> tuple[PaginaIA, dict]:
    import anthropic

    resposta = anthropic.Anthropic(timeout=180, max_retries=2).messages.parse(
        model=modelo,
        max_tokens=20000,
        system=PROMPT,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": base64.b64encode(pagina.png).decode(),
                        },
                    },
                    {"type": "text", "text": _pedido(pagina)},
                ],
            }
        ],
        output_format=PaginaIA,
    )
    if resposta.stop_reason != "end_turn" or resposta.parsed_output is None:
        raise FalhaIA(f"resposta incompleta ({resposta.stop_reason})")
    uso = {"tokens_entrada": resposta.usage.input_tokens, "tokens_saida": resposta.usage.output_tokens}
    return resposta.parsed_output, uso


def _chamar_linha_de_comando(pagina: Pagina, modelo: str) -> tuple[PaginaIA, dict]:
    pedido = (
        f"{PROMPT}\nLeia primeiro a imagem pagina.png com a ferramenta Read.\n\n{_pedido(pagina)}\n\n"
        f"Responda somente com um JSON válido neste esquema, sem comentários:\n{ESQUEMA}"
    )
    with tempfile.TemporaryDirectory() as pasta:
        (Path(pasta) / "pagina.png").write_bytes(pagina.png)
        r = subprocess.run(
            [
                shutil.which("claude") or "claude", "-p", "--model", modelo, "--output-format", "json",
                "--safe-mode", "--strict-mcp-config", "--no-session-persistence",
                "--tools", "Read", "--allowedTools", "Read",
                "--system-prompt", "Extrator de dados de documentos.",
            ],
            input=pedido, capture_output=True, text=True, encoding="utf-8", cwd=pasta, timeout=120,
        )  # fmt: skip
    try:
        saida = json.loads(r.stdout)
    except json.JSONDecodeError as erro:
        raise FalhaIA(f"a linha de comando da Anthropic não respondeu: {(r.stderr or r.stdout)[:200]}") from erro
    if saida.get("is_error"):
        raise FalhaIA(str(saida.get("result"))[:200])
    texto = saida["result"]
    dados = PaginaIA.model_validate_json(texto[texto.index("{") : texto.rindex("}") + 1])
    uso = saida["usage"]
    return dados, {
        "tokens_entrada": uso["input_tokens"]
        + uso.get("cache_creation_input_tokens", 0)
        + uso.get("cache_read_input_tokens", 0),
        "tokens_saida": uso["output_tokens"],
        "custo_usd": saida.get("total_cost_usd"),
    }


def provedor_disponivel():
    if os.getenv("ANTHROPIC_API_KEY"):
        return _chamar_api
    if shutil.which("claude"):
        return _chamar_linha_de_comando
    return None


def extrair(
    pagina: Pagina, sha: str, gravacoes: Path, modelo: str = MODELO_PADRAO, ao_vivo: bool = False, chamar=None
) -> tuple[PaginaIA, LeituraPagina]:
    """Lê uma página. Usa a gravação se existir, a não ser que ao_vivo=True."""
    arquivo = gravacoes / sha[:12] / f"{modelo.removeprefix('claude-')}-{VERSAO_PROMPT}" / f"pagina_{pagina.numero}.json"
    if arquivo.exists() and not ao_vivo:
        gravado = json.loads(arquivo.read_text(encoding="utf-8"))
        info = LeituraPagina(**gravado["info"])
        info.origem = "GRAVACAO"
        return PaginaIA(**gravado["saida"]), info

    chamar = chamar or provedor_disponivel()
    if chamar is None:
        raise FalhaIA("sem gravação para este PDF e sem provedor: defina ANTHROPIC_API_KEY ou instale a linha de comando da Anthropic")
    inicio = time.perf_counter()
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            saida, uso = chamar(pagina, modelo)
            break
        except Exception as erro:
            if tentativa == TENTATIVAS:
                detalhe = "JSON fora do esquema" if isinstance(erro, (ValidationError, ValueError)) else str(erro)[:200]
                raise FalhaIA(f"{type(erro).__name__}: {detalhe}") from erro
            time.sleep(2)
    info = LeituraPagina(
        pagina=pagina.numero,
        metodo=pagina.metodo,
        itens=len(saida.itens),
        modelo=modelo,
        origem="AO_VIVO",
        lido_em=datetime.now().astimezone().isoformat(timespec="seconds"),
        segundos=round(time.perf_counter() - inicio, 1),
        **uso,
    )
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(
        json.dumps({"info": info.model_dump(), "saida": saida.model_dump()}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    return saida, info
