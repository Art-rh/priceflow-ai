"""Percorre a tela de verdade: processar, tentar aprovar, decidir e aprovar."""
from pathlib import Path

from streamlit.testing.v1 import AppTest


def _botao(at, rotulo):
    return next(b for b in at.button if b.label == rotulo)


def test_fluxo_de_conferencia():
    at = AppTest.from_file(str(Path(__file__).parent.parent / "app.py"), default_timeout=90).run()
    _botao(at, "Processar PDF de exemplo").click().run()
    assert not at.exception
    assert [m.value for m in at.metric] == ["104", "104", "1", "1", "Pendente"]
    assert _botao(at, "Aprovar tabela").disabled

    _botao(at, "Registrar decisão").click().run()
    assert at.error[-1].value == "Informe responsável e motivo."

    campos = {t.label: t for t in at.text_input}
    campos["Motivo"].input("Aguardando o fornecedor confirmar")
    campos["Responsável"].input("Analista de teste")
    _botao(at, "Registrar decisão").click().run()
    assert not at.exception
    assert at.metric[2].value == "0"

    next(t for t in at.text_input if t.label == "Aprovar como").input("Analista de teste").run()
    _botao(at, "Aprovar tabela").click().run()
    assert at.metric[4].value == "Aprovada"
