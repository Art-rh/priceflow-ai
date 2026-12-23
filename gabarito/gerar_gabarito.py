"""Transcrição do PDF feita à parte, olhando a página e não a saída do protótipo.

Registra o que está IMPRESSO, inclusive o 1.389,00 suspeito e o 7.490,00 que a errata corrige.
"""
import csv
from pathlib import Path

GRADES = ["Grade 1", "Grade 2", "Grade 3", "Grade 4", "Couro"]
MATRIZ = """
2|JAT-01|Sofá Jatobá|2 lugares|9.870,00 10.540,00 11.620,00 12.380,00 15.900,00
2|JAT-02|Sofá Jatobá|3 lugares|12.950,00 1.389,00 15.210,00 16.240,00 20.850,00
2|JAT-03|Sofá Jatobá|3 lugares com chaise|17.480,00 18.750,00 20.530,00 21.920,00 28.140,00
2|CAM-01|Poltrona Cambará|Única|4.290,00 4.580,00 5.040,00 — 7.490,00
2|ING-01|Poltrona Ingá|Com braços|3.690,00 3.940,00 4.340,00 4.630,00 5.950,00
2|ING-02|Poltrona Ingá|Sem braços|3.150,00 3.360,00 3.700,00 3.950,00 5.080,00
2|ARO-01|Chaise Aroeira|Única|6.120,00 6.540,00 7.200,00 7.690,00 9.880,00
2|IPE-01|Sofá Ipê|Módulo de canto|5.980,00 6.390,00 7.040,00 7.510,00 sob_consulta
2|IPE-02|Sofá Ipê|Módulo central|4.870,00 5.200,00 5.730,00 6.110,00 7.860,00
3|IPE-03|Sofá Ipê|Módulo chaise|6.640,00 7.090,00 7.810,00 8.340,00 10.720,00
3|IPE-04|Sofá Ipê|Pufe do módulo|2.380,00 2.540,00 2.800,00 2.990,00 3.840,00
3|PER-01|Sofá Peroba|2 lugares|8.640,00 9.230,00 10.170,00 10.860,00 13.960,00
3|PER-02|Sofá Peroba|3 lugares|10.980,00 11.730,00 12.920,00 13.800,00 17.730,00
3|SEI-01|Pufe Seixo|Redondo Ø 50|1.240,00 1.320,00 1.460,00 1.560,00 2.010,00
3|SEI-02|Pufe Seixo|Redondo Ø 70|1.690,00 1.800,00 1.990,00 2.120,00 2.730,00
5|JUC-01|Poltrona Juçara||5.290,00 5.640,00 6.180,00 — 7.350,00
"""
LISTA = """
4|BAS-180|Mesa de jantar Basalto||Freijó||6.850,00
4|BAS-180|Mesa de jantar Basalto||Nogueira||7.320,00
4|BAS-180|Mesa de jantar Basalto||Laca off-white||6.240,00
4|BAS-220|Mesa de jantar Basalto||Freijó||8.190,00
4|BAS-220|Mesa de jantar Basalto||Nogueira||8.760,00
4|BAS-220|Mesa de jantar Basalto||Laca off-white||7.450,00
4|SAL-01|Cadeira Sálvia||Freijó|Grade 1|1.890,00
4|SAL-01|Cadeira Sálvia||Freijó|Grade 2|2.040,00
4|SAL-01|Cadeira Sálvia||Freijó|Couro|2.380,00
4|SAL-01|Cadeira Sálvia||Nogueira|Grade 1|1.990,00
4|SAL-01|Cadeira Sálvia||Nogueira|Grade 2|2.140,00
4|SAL-01|Cadeira Sálvia||Nogueira|Couro|2.480,00
4|QUA-45|Mesa lateral Quartzo||Mármore branco||2.480,00
4|QUA-45|Mesa lateral Quartzo||Mármore Marquina||2.690,00
4|QUA-45|Mesa lateral Quartzo||Travertino||2.350
4|ALE-65|Banqueta Alecrim|Assento a 65 cm (balcão)|Freijó||1.390,00
4|ALE-65|Banqueta Alecrim|Assento a 65 cm (balcão)|Preto fosco||1.480,00
4|ALE-75|Banqueta Alecrim|Assento a 75 cm (bar)|Freijó||1.720,00
4|ALE-75|Banqueta Alecrim|Assento a 75 cm (bar)|Preto fosco||1.560,00
4|ARD-160|Aparador Ardósia||Freijó||5.980,00
4|ARD-160|Aparador Ardósia||Nogueira||6.420,00
4|ARD-160|Aparador Ardósia||Laca colorida||sob consulta
5|CAL-01|Mesa de centro Calcário||Freijó||3.780,00
5|CAL-01|Mesa de centro Calcário||Travertino||4.250,00
"""

if __name__ == "__main__":
    linhas = []
    for x in MATRIZ.strip().splitlines():
        pagina, sku, produto, config, precos = x.split("|")
        for grade, preco in zip(GRADES, precos.split(), strict=True):
            linhas.append([pagina, sku, produto, config, "", grade, preco.replace("_", " ")])
    linhas += [x.split("|") for x in LISTA.strip().splitlines()]
    with (Path(__file__).parent / "tabela_27.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["pagina", "sku", "produto", "configuracao", "acabamento", "grade", "preco"])
        w.writerows(linhas)
    print(len(linhas), "combinações")
