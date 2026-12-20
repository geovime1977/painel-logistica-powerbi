"""Gera o projeto Power BI (PBIP) do painel no Mac: tabelas, relações, calendário e medidas DAX. Uso: [--pasta-windows C:\\...]

O Power BI Desktop (Windows) abre `powerbi/painel-logistica.pbip`. Os gráficos são montados à mão (ROTEIRO-POWERBI.md).
A pasta dos CSV no Windows fica no parâmetro PastaDados (Transformar dados → Editar parâmetros).
"""
import argparse
import json
import shutil
import uuid
from pathlib import Path

RAIZ = Path(__file__).parent
SAIDA = RAIZ / "powerbi"
NOME = "painel-logistica"
PASTA_PADRAO = r"C:\painel-logistica-powerbi\dados\tratados"

TABELAS = {
    "fato_producao": [("data", "dateTime"), ("ferrovia", "string"), ("mercadoria_antt", "string"),
                      ("estacao_origem", "string"), ("uf_origem", "string"), ("estacao_destino", "string"),
                      ("uf_destino", "string"), ("corredor_uf", "string"), ("fluxo_interestadual", "string"),
                      ("tu", "int64"), ("tku", "int64")],
    "dim_ferrovia": [("ferrovia", "string"), ("nome_ferrovia", "string"), ("grupo_operador", "string")],
    "dim_mercadoria": [("mercadoria_antt", "string"), ("grupo_mercadoria", "string")],
    "dim_uf": [("uf", "string"), ("regiao", "string"), ("uf_mapa", "string")],
}
TIPO_M = {"dateTime": "type date", "string": "type text", "int64": "Int64.Type"}

MEDIDAS = [
    ("Toneladas", "SUM(fato_producao[tu])", "#,0"),
    ("Toneladas (Mt)", "[Toneladas] / 1e6", "#,0.0"),
    ("TKU (bi)", "SUM(fato_producao[tku]) / 1e9", "#,0.0"),
    ("Distancia Media (km)", "DIVIDE(SUM(fato_producao[tku]), [Toneladas])", "#,0"),
    ("Toneladas Ano Anterior", "CALCULATE([Toneladas], SAMEPERIODLASTYEAR(FILTER(VALUES(dCalendario[Date]), dCalendario[Date] <= EOMONTH(CALCULATE(MAX(fato_producao[data]), ALL(fato_producao)), 0))))", "#,0"),
    ("Variacao % AA", "DIVIDE([Toneladas] - [Toneladas Ano Anterior], [Toneladas Ano Anterior])", "0.0%"),
    ("Participacao %", "DIVIDE([Toneladas], CALCULATE([Toneladas], ALLSELECTED(fato_producao)))", "0.0%"),
    ("Toneladas Acum Ano", "TOTALYTD([Toneladas], dCalendario[Date])", "#,0"),
    ("Toneladas por UF Destino", "CALCULATE([Toneladas], USERELATIONSHIP(fato_producao[uf_destino], dim_uf[uf]))", "#,0"),
]
RELACOES = [
    ("fato_producao.ferrovia", "dim_ferrovia.ferrovia", True),
    ("fato_producao.mercadoria_antt", "dim_mercadoria.mercadoria_antt", True),
    ("fato_producao.uf_origem", "dim_uf.uf", True),
    ("fato_producao.uf_destino", "dim_uf.uf", False),
    ("fato_producao.data", "dCalendario.Date", True),
]
PAGINAS = ["Visão geral", "Mercadorias", "Corredores", "Sazonalidade do agro"]


def tag() -> str:
    return str(uuid.uuid4())


def q(nome: str) -> str:
    return f"'{nome}'" if not nome.isidentifier() else nome


def tabela_csv(nome: str, colunas: list) -> str:
    linhas = [f"table {nome}", f"\tlineageTag: {tag()}", ""]
    for c, t in colunas:
        linhas += [f"\tcolumn {c}", f"\t\tdataType: {t}"]
        if t == "dateTime":
            linhas.append("\t\tformatString: dd/mm/yyyy")
        elif t == "int64":
            linhas.append("\t\tformatString: #,0")
        linhas += [f"\t\tlineageTag: {tag()}", f"\t\tsummarizeBy: {'sum' if t == 'int64' else 'none'}",
                   f"\t\tsourceColumn: {c}", ""]
    if nome == "fato_producao":
        for m, expr, fmt in MEDIDAS:
            linhas += [f"\tmeasure {q(m)} = {expr}", f"\t\tformatString: {fmt}", f"\t\tlineageTag: {tag()}", ""]
    tipos = ", ".join(f'{{"{c}", {TIPO_M[t]}}}' for c, t in colunas)
    m = [
        "let",
        f'    Fonte = Csv.Document(File.Contents(PastaDados & "\\{nome}.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        "    Cabecalho = Table.PromoteHeaders(Fonte, [PromoteAllScalars=true]),",
        f'    Tipos = Table.TransformColumnTypes(Cabecalho, {{{tipos}}}, "en-US")',
        "in",
        "    Tipos",
    ]
    linhas += [f"\tpartition {nome} = m", "\t\tmode: import", "\t\tsource ="]
    linhas += [f"\t\t\t\t{l}" for l in m]
    return "\n".join(linhas) + "\n"


def tabela_calendario() -> str:
    cols = [("Date", "dateTime", "dd/mm/yyyy"), ("Ano", "int64", "0"), ("Mes", "int64", "0"),
            ("Mes Nome", "string", None), ("Ano-Mes", "string", None)]
    linhas = ["table dCalendario", f"\tlineageTag: {tag()}", "\tdataCategory: Time", ""]
    for c, t, fmt in cols:
        linhas += [f"\tcolumn {q(c)}", f"\t\tdataType: {t}", "\t\tisNameInferred"]
        if c == "Date":
            linhas.append("\t\tisKey")
        if fmt:
            linhas.append(f"\t\tformatString: {fmt}")
        linhas += [f"\t\tlineageTag: {tag()}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: [{c}]"]
        if c == "Mes Nome":
            linhas.append("\t\tsortByColumn: Mes")
        linhas.append("")
    expr = ('ADDCOLUMNS(CALENDAR(DATE(2019, 1, 1), DATE(2026, 12, 31)), "Ano", YEAR([Date]), "Mes", MONTH([Date]), '
            '"Mes Nome", FORMAT([Date], "mmm"), "Ano-Mes", FORMAT([Date], "yyyy-mm"))')
    linhas += ["\tpartition dCalendario = calculated", "\t\tmode: import", f"\t\tsource = {expr}"]
    return "\n".join(linhas) + "\n"


def escrever(p: Path, texto: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texto, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pasta-windows", default=PASTA_PADRAO, help="onde ficam os CSV no Windows")
    a = ap.parse_args()
    if SAIDA.exists():
        shutil.rmtree(SAIDA)

    sm = SAIDA / f"{NOME}.SemanticModel"
    defs = sm / "definition"
    escrever(sm / "definition.pbism", json.dumps({"version": "4.0", "settings": {}}, indent=2))
    escrever(defs / "database.tmdl", "database\n\tcompatibilityLevel: 1567\n")
    nomes = [*TABELAS, "dCalendario"]
    escrever(defs / "model.tmdl", "\n".join([
        "model Model", "\tculture: pt-BR", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: pt-BR", "", *[f"ref table {n}" for n in nomes], ""]))
    pasta = a.pasta_windows.replace('"', '""')
    escrever(defs / "expressions.tmdl",
             f'expression PastaDados = "{pasta}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
             f"\tlineageTag: {tag()}\n")
    for nome, cols in TABELAS.items():
        escrever(defs / "tables" / f"{nome}.tmdl", tabela_csv(nome, cols))
    escrever(defs / "tables" / "dCalendario.tmdl", tabela_calendario())
    rel = []
    for de, para, ativa in RELACOES:
        rel += [f"relationship {tag()}"] + ([] if ativa else ["\tisActive: false"]) + [f"\tfromColumn: {de}", f"\ttoColumn: {para}", ""]
    escrever(defs / "relationships.tmdl", "\n".join(rel))

    rp = SAIDA / f"{NOME}.Report"
    escrever(rp / "definition.pbir", json.dumps(
        {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{NOME}.SemanticModel"}}}, indent=2))
    secoes = [{"name": uuid.uuid4().hex[:20], "displayName": p, "displayOption": 1, "width": 1280, "height": 720,
               "config": "{}", "filters": "[]", "visualContainers": [], "ordinal": i} for i, p in enumerate(PAGINAS)]
    escrever(rp / "report.json", json.dumps({"config": json.dumps({"version": "5.43", "activeSectionIndex": 0}),
                                             "layoutOptimization": 0, "resourcePackages": [], "filters": "[]",
                                             "sections": secoes}, ensure_ascii=False, indent=2))
    escrever(SAIDA / f"{NOME}.pbip", json.dumps(
        {"version": "1.0", "artifacts": [{"report": {"path": f"{NOME}.Report"}}], "settings": {"enableAutoRecovery": True}}, indent=2))
    escrever(SAIDA / ".gitignore", "**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")
    print(f"Projeto gerado em {SAIDA}/{NOME}.pbip")
    print(f"Pasta dos CSV no Windows: {a.pasta_windows}")


if __name__ == "__main__":
    main()
