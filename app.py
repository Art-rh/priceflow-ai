"""Tela de conferência. Rodar: streamlit run app.py"""
import io
import tempfile
import time
from pathlib import Path

import streamlit as st
from PIL import Image, ImageDraw

from priceflow import revisao
from priceflow.dinheiro import formatar, ler_preco
from priceflow.excel import exportar
from priceflow.ia import provedor_disponivel
from priceflow.pdf import PDFInvalido, ler_pdf
from priceflow.pipeline import processar

EXEMPLO = Path(__file__).parent / "amostras" / "Case_IA_Tabela_de_Precos_Exemplo.pdf"

st.set_page_config(page_title="PriceFlow", layout="wide")
st.title("Conferência de tabela de preços")


@st.cache_data(show_spinner=False)
def imagens(conteudo: bytes) -> list[bytes]:
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = Path(pasta) / "x.pdf"
        arquivo.write_bytes(conteudo)
        return [p.png for p in ler_pdf(arquivo)]


def recorte(png: bytes, caixa: tuple) -> Image.Image:
    """Faixa da página em volta do preço, com o preço contornado."""
    imagem = Image.open(io.BytesIO(png)).convert("RGB")
    largura, altura = imagem.size
    x0, y0, x1, y1 = caixa[0] * largura, caixa[1] * altura, caixa[2] * largura, caixa[3] * altura
    ImageDraw.Draw(imagem).rectangle((x0 - 10, y0 - 8, x1 + 10, y1 + 8), outline="#C00000", width=4)
    return imagem.crop((0, max(0, int(y0) - 170), largura, min(altura, int(y1) + 110)))


with st.sidebar:
    enviado = st.file_uploader("PDF do fornecedor", type="pdf")
    ao_vivo = st.toggle(
        "Ler de novo com a IA", disabled=provedor_disponivel() is None,
        help="PDF novo sempre chama a IA. Ligue só para refazer a leitura de um PDF que já foi lido.",
    )  # fmt: skip
    if st.button("Processar" if enviado else "Processar PDF de exemplo", type="primary", width="stretch"):
        conteudo = enviado.getvalue() if enviado else EXEMPLO.read_bytes()
        nome = Path(enviado.name).name if enviado else EXEMPLO.name
        barra = st.progress(0.0, "Abrindo o PDF...")
        inicio = time.perf_counter()

        def andamento(prontas: int, total: int) -> None:
            barra.progress(prontas / total, f"{prontas} de {total} páginas lidas. Pode levar 1 minuto ou mais.")

        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / nome
            arquivo.write_bytes(conteudo)
            try:
                st.session_state.r = processar(arquivo, ao_vivo=ao_vivo, progresso=andamento)
                st.session_state.pdf = conteudo
                st.session_state.pronto = f"{nome}: pronto em {time.perf_counter() - inicio:.0f} s."
            except PDFInvalido as erro:
                st.session_state.pop("pronto", None)
                st.error(str(erro))
        barra.empty()
    if "pronto" in st.session_state:
        st.success(st.session_state.pronto + " Feche esta barra se ela cobrir o resultado.")

if "r" not in st.session_state:
    st.info("Envie um PDF ou processe o exemplo na barra lateral.")
    st.stop()

r = st.session_state.r
aprovado = revisao.aprovado(r)
abertas = [p for p in r.pendencias if p.status == "ABERTA"]
vigencia = f"{r.vigencia_inicio:%d/%m/%Y}" if r.vigencia_inicio else "não identificada"
st.caption(
    f"{r.fornecedor} | Tabela nº {r.tabela} | Vigência a partir de {vigencia} | "
    + ("Leitura ao vivo" if any(p.origem == "AO_VIVO" for p in r.paginas) else "Leitura gravada de chamada real")
)
c = st.columns(5)
c[0].metric("Combinações", len(r.variacoes))
c[1].metric("Confirmadas no PDF", sum(bool(v.evidencia) for v in r.variacoes))
c[2].metric("Bloqueios", len(r.bloqueios_abertos))
c[3].metric("Avisos", len(abertas) - len(r.bloqueios_abertos))
c[4].metric("Status", "Aprovada" if aprovado else "Pendente")

aba_fila, aba_precos, aba_notas = st.tabs([f"Fila de conferência ({len(abertas)})", "Preços", "Regras aplicadas"])

with aba_fila:
    if not abertas:
        st.success("Nenhuma pendência em aberto.")
    else:
        p = st.selectbox(
            "Pendência", abertas,
            format_func=lambda p: f"{p.severidade} | "
            + (f"{v.sku} {v.variacao}" if (v := r.variacao_por_id(p.variacao_id)) else p.motivo[:80]),
        )  # fmt: skip
        v = r.variacao_por_id(p.variacao_id)
        esquerda, direita = st.columns([1, 1.4])
        with direita:
            if p.pagina:
                pagina = imagens(st.session_state.pdf)[p.pagina - 1]
                if v and v.caixa:
                    st.image(recorte(pagina, v.caixa), caption="Linha conferida")
                st.image(pagina, caption=f"Página {p.pagina} do PDF")
        with esquerda:
            (st.error if p.severidade == "BLOQUEIO" else st.warning)(p.motivo)
            if v:
                st.write(f"**{v.produto}**, {v.variacao}")
                st.write(f"Impresso no PDF: **{formatar(v.centavos_impresso)}**")
            with st.form(f"decisao-{p.id}", clear_on_submit=False):
                opcoes = {"Manter o valor": "CONFIRMAR"}
                if v:
                    opcoes = {"Excluir da importação": "EXCLUIR", "Corrigir o preço": "CORRIGIR", **opcoes}
                acao = opcoes[st.radio("Decisão", list(opcoes))]
                novo = st.text_input("Preço correto, se for corrigir", placeholder="1.234,00")
                motivo = st.text_input("Motivo")
                referencia = st.text_input("Quem ou o que confirmou o valor", placeholder="E-mail do fornecedor de ...")
                responsavel = st.text_input("Responsável", value=st.session_state.get("responsavel", ""))
                if st.form_submit_button("Registrar decisão", type="primary"):
                    try:
                        revisao.decidir(r, p.id, acao, responsavel, motivo, referencia, ler_preco(novo)[0])
                        st.session_state.responsavel = responsavel
                        st.rerun()
                    except revisao.RevisaoInvalida as erro:
                        st.error(str(erro))

dia = st.sidebar.date_input("Preços na data", value=r.vigencia_inicio, format="DD/MM/YYYY")
with aba_precos:
    busca = st.text_input("Buscar por código, produto ou variação").lower()
    tabela = []
    for v in r.variacoes:
        periodo = v.periodo_em(dia) if dia else None
        if busca in f"{v.sku} {v.produto} {v.variacao}".lower():
            pend = [p for p in abertas if p.variacao_id == v.id]
            tabela.append(
                {
                    "Produto": v.produto, "Variação": v.variacao, "Código": v.sku,
                    "Preço": formatar(periodo.centavos) if periodo else "fora de vigência",
                    "Impresso": formatar(v.centavos_impresso),
                    "Conferência": "Excluído" if v.excluida else pend[0].severidade if pend else "OK",
                    "Onde está": v.evidencia,
                }
            )  # fmt: skip
    st.dataframe(tabela, width="stretch", hide_index=True, height=560)

with aba_notas:
    for p in r.pendencias:
        if p.status == "INFORMATIVA" and p.regra != "NOME_HERDADO":
            v = r.variacao_por_id(p.variacao_id)
            st.write(f"**{v.sku if v else ''}** {v.variacao if v else ''}: {p.motivo}")
    st.divider()
    for x in r.condicoes:
        if x.tipo in ("CONDICAO", "GRADE_TECIDO"):
            st.write(f"p.{x.pagina}: {x.texto}")

with st.sidebar:
    st.divider()
    quem = st.text_input("Aprovar como", value=st.session_state.get("responsavel", ""))
    if st.button("Aprovar tabela", disabled=bool(r.bloqueios_abertos) or aprovado, width="stretch"):
        try:
            revisao.aprovar(r, quem)
            st.rerun()
        except revisao.RevisaoInvalida as erro:
            st.error(str(erro))
    if r.bloqueios_abertos:
        st.caption("Aprovação travada enquanto houver bloqueio.")
    nome = f"tabela_{r.tabela or 'sem_numero'}_{'APROVADA' if aprovado else 'CONFERENCIA'}.xlsx"
    with tempfile.TemporaryDirectory() as pasta:
        dados = exportar(r, Path(pasta) / nome, dia).read_bytes()
    st.download_button("Baixar planilha", dados, file_name=nome, width="stretch")
