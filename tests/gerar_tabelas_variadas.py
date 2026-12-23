"""Cria tabelas fictícias em quatro formatos e o gabarito de cada uma, a partir dos mesmos dados.

Uso: python tests/gerar_tabelas_variadas.py
"""
import csv
import random
from pathlib import Path

import pdfplumber
from fpdf import FPDF

DESTINO = Path(__file__).parent.parent / "amostras" / "variadas"
CAMPOS = ["sku", "produto", "configuracao", "acabamento", "grade", "preco"]
GRADES = ["Grade 1", "Grade 2", "Grade 3", "Couro"]
NOMES = ["Sofá Paineira", "Poltrona Sucupira", "Sofá Angico", "Puff Pitanga", "Poltrona Imbuia", "Sofá Aroeira",
         "Cadeira Caju", "Banqueta Umbu", "Sofá Peroba", "Poltrona Canela", "Chaise Jequitibá", "Banco Mangaba"]  # fmt: skip
TAMANHOS = ["2 lugares", "3 lugares", "4 lugares"]


def reais(valor: int) -> str:
    return f"{valor:,}".replace(",", ".") + ",00"


def novo_pdf(titulo: str, sub: str) -> FPDF:
    pdf = FPDF()
    pdf.core_fonts_encoding = "cp1252"  # travessão
    pdf.set_auto_page_break(True, 18)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, titulo, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 7, sub, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    return pdf


def linha(pdf: FPDF, celulas, larguras, negrito=False, altura=7) -> None:
    pdf.set_font("Helvetica", "B" if negrito else "", 9)
    for i, (texto, w) in enumerate(zip(celulas, larguras)):
        pdf.cell(w, altura, texto, border="B", align="L" if i < len(celulas) - len(GRADES) else "R")
    pdf.ln()


def grade_por_bloco(sorteio: random.Random) -> tuple[FPDF, list]:
    """Mesmo jeito do PDF do case: nome no título do bloco, código por tamanho, uma coluna por tecido."""
    pdf = novo_pdf("Oficina Modelo Móveis", "Tabela de preços nº 28. Substitui a nº 27. Vigência a partir de 01/02/2027.")
    linhas = []
    for n, nome in enumerate(NOMES):
        if pdf.get_y() > 235:
            pdf.add_page()
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 9, nome, new_x="LMARGIN", new_y="NEXT")
        linha(pdf, ["Código", "Tamanho", *GRADES], [25, 35, 30, 30, 30, 30], True)
        base = sorteio.randrange(3000, 9000, 10)
        for i, tamanho in enumerate(TAMANHOS):
            sku = f"{nome.split()[1][:3].upper().replace('Ç', 'C')}-{n + 10}{i + 1}"
            precos = [reais(round(base * (1 + 0.3 * i) * f / 10) * 10) for f in (1, 1.08, 1.18, 1.62)]
            if n == 4 and i == 1:
                precos[3] = "—"
            linha(pdf, [sku, tamanho, *precos], [25, 35, 30, 30, 30, 30])
            linhas += [(sku, nome, tamanho, "", g, p) for g, p in zip(GRADES, precos)]
        pdf.ln(4)
    return pdf, linhas


def lista(sorteio: random.Random) -> tuple[FPDF, list]:
    """Uma linha por combinação e um preço só, em várias páginas."""
    pdf = novo_pdf("Marcenaria Vale Claro", "Lista 03/2027. Preços válidos a partir de 01/03/2027.")
    linhas = []
    larguras = [28, 62, 50, 40]
    linha(pdf, ["Ref.", "Produto", "Acabamento", "Preço R$"], larguras, True)
    for n in range(20):
        nome = f"{sorteio.choice(['Mesa', 'Aparador', 'Estante', 'Buffet'])} {NOMES[n % 12].split()[1]} {n + 1}"
        base = sorteio.randrange(900, 6000, 5)
        for i, cor in enumerate(["Carvalho", "Nogueira", "Laca branca"]):
            sku, preco = f"VC{5000 + n * 10 + i}", reais(round(base * (1 + 0.12 * i)))
            pdf.set_font("Helvetica", "", 9)
            for texto, w in zip((sku, nome, cor, preco), larguras):
                pdf.cell(w, 7, texto, border="B", align="R" if w == 40 else "L")
            pdf.ln()
            linhas.append((sku, nome, "", cor, "", preco))
    return pdf, linhas


def sem_codigo(sorteio: random.Random) -> tuple[FPDF, list]:
    pdf = novo_pdf("Ateliê Sem Código", "Tabela 5. Vigência a partir de 01/02/2027.")
    linhas = []
    for nome in NOMES[:6]:
        preco = reais(sorteio.randrange(800, 5000, 10))
        pdf.cell(80, 8, nome, border="B")
        pdf.cell(40, 8, preco, border="B", align="R", new_x="LMARGIN", new_y="NEXT")
        linhas.append(("", nome, "", "", "", preco))
    return pdf, linhas


def digitalizar(origem: Path, destino: Path) -> None:
    """Transforma cada página em imagem levemente torta, como um scan."""
    scan = FPDF()
    scan.set_auto_page_break(False)
    with pdfplumber.open(origem) as pdf:
        for p in pdf.pages:
            img = p.to_image(resolution=170).original.convert("L").rotate(0.7, fillcolor=255)
            scan.add_page()
            scan.image(img, 0, 0, scan.w, scan.h)
    scan.output(str(destino))


def gravar(nome: str, linhas: list) -> None:
    with open(DESTINO / f"{nome}.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([CAMPOS, *linhas])


if __name__ == "__main__":
    DESTINO.mkdir(parents=True, exist_ok=True)
    for nome, criar in {"mesmo_formato": grade_por_bloco, "lista": lista, "sem_codigo": sem_codigo}.items():
        pdf, linhas = criar(random.Random(28))
        pdf.output(str(DESTINO / f"{nome}.pdf"))
        gravar(nome, linhas)
        print(nome, pdf.page, "páginas,", len(linhas), "preços")
    digitalizar(DESTINO / "mesmo_formato.pdf", DESTINO / "escaneada.pdf")
    gravar("escaneada", grade_por_bloco(random.Random(28))[1])
