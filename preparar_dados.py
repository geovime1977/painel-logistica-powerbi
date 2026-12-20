"""Baixa a carga ferroviária da ANTT (2019-2026) e gera o modelo estrela do painel Power BI. Uso: [--baixar]"""
import re
import sys
import urllib.request
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).parent
BRUTOS = RAIZ / "dados" / "brutos"
TRATADOS = RAIZ / "dados" / "tratados"
ANOS = range(2019, 2027)
URL_PACOTE = ("https://dados.antt.gov.br/api/3/action/package_show"
              "?id=sistema-de-acompanhamento-do-desempenho-operacional-das-concessionarias-siade")

FERROVIAS = {
    "EFC": ("Estrada de Ferro Carajás", "Vale"),
    "EFVM": ("Estrada de Ferro Vitória a Minas", "Vale"),
    "FCA": ("Ferrovia Centro-Atlântica", "VLI"),
    "FNSTN": ("Ferrovia Norte-Sul Tramo Norte", "VLI"),
    "MRS": ("MRS Logística", "MRS"),
    "FTC": ("Ferrovia Tereza Cristina", "Outras"),
    "FTL": ("Ferrovia Transnordestina Logística", "Outras"),
    "EFPO": ("Estrada de Ferro Paraná Oeste (Ferroeste)", "Outras"),
    "RMN": ("Rumo Malha Norte", "Rumo"),
    "RMP": ("Rumo Malha Paulista", "Rumo"),
    "RMS": ("Rumo Malha Sul", "Rumo"),
    "RMO": ("Rumo Malha Oeste", "Rumo"),
    "RMC": ("Rumo Malha Central", "Rumo"),
}

REGIOES = {
    "Norte": "AC AM AP PA RO RR TO", "Nordeste": "AL BA CE MA PB PE PI RN SE",
    "Centro-Oeste": "DF GO MS MT", "Sudeste": "ES MG RJ SP", "Sul": "PR RS SC",
}
UF_REGIAO = {uf: reg for reg, ufs in REGIOES.items() for uf in ufs.split()}

GRUPOS = [
    ("Minério de ferro", r"minério de ferro"),
    ("Grãos e farelos", r"soja|grãos|milho|trigo|cevada|farelo|óleo vegetal"),
    ("Açúcar", r"açúcar"),
    ("Celulose e madeira", r"celulose|madeira|toras"),
    ("Siderurgia", r"siderúrg|gusa|coque|carvão|antracito|sucata|escória|calcário siderúrgico|manganês|cromita"),
    ("Combustíveis", r"diesel|gasolina|álcool|combust"),
    ("Fertilizantes", r"adubo|fosfato|potássio|ureia|enxofre|fertiliz"),
    ("Contêineres", r"contêiner"),
    ("Construção", r"cimento|clínquer|areia|pedra|calcário|dolomita|gesso|\bcal\b|dormente"),
    ("Outros minerais", r"bauxita|cobre|alumínio|magnesita|graneis minerais"),
]


def grupo(mercadoria: str) -> str:
    m = mercadoria.lower()
    return next((g for g, rx in GRUPOS if re.search(rx, m)), "Outros")


def baixar():
    BRUTOS.mkdir(parents=True, exist_ok=True)
    req = lambda u: urllib.request.Request(u, headers={"User-Agent": "painel-logistica"})
    import json
    pacote = json.load(urllib.request.urlopen(req(URL_PACOTE), timeout=60))
    for r in pacote["result"]["resources"]:
        nome = r["url"].rsplit("/", 1)[1]
        m = re.fullmatch(r"producao_origem_destino_(\d{4})\.csv", nome)
        if m and int(m[1]) in ANOS:
            (BRUTOS / nome).write_bytes(urllib.request.urlopen(req(r["url"]), timeout=180).read())
            print("baixado", nome)


def ler(ano: int) -> pd.DataFrame:
    df = pd.read_csv(BRUTOS / f"producao_origem_destino_{ano}.csv", sep=";", encoding="latin-1",
                     thousands=".", dtype={"Mes_Ano": str})
    df.columns = [c.lower() for c in df.columns]
    return df


def main():
    if "--baixar" in sys.argv or not any(BRUTOS.glob("*.csv")):
        baixar()
    df = pd.concat([ler(a) for a in ANOS if (BRUTOS / f"producao_origem_destino_{a}.csv").exists()])
    for c in ["ferrovia", "mercadoria_antt", "estacao_origem", "uf_origem", "estacao_destino", "uf_destino"]:
        df[c] = df[c].astype(str).str.strip()
    df["data"] = pd.to_datetime("01/" + df.pop("mes_ano"), format="%d/%m/%Y")
    df["tu"] = pd.to_numeric(df["tu"], errors="coerce").fillna(0)
    df["tku"] = pd.to_numeric(df["tku"], errors="coerce").fillna(0)
    df = df[df["tu"] > 0]
    df["fluxo_interestadual"] = (df["uf_origem"] != df["uf_destino"]).map({True: "Sim", False: "Não"})
    df["corredor_uf"] = df["uf_origem"] + " → " + df["uf_destino"]

    fato = df[["data", "ferrovia", "mercadoria_antt", "estacao_origem", "uf_origem", "estacao_destino",
               "uf_destino", "corredor_uf", "fluxo_interestadual", "tu", "tku"]].sort_values("data")

    dim_ferrovia = pd.DataFrame(
        [(s, *FERROVIAS.get(s, (s, "Outras"))) for s in sorted(fato["ferrovia"].unique())],
        columns=["ferrovia", "nome_ferrovia", "grupo_operador"])
    dim_mercadoria = pd.DataFrame({"mercadoria_antt": sorted(fato["mercadoria_antt"].unique())})
    dim_mercadoria["grupo_mercadoria"] = dim_mercadoria["mercadoria_antt"].map(grupo)
    ufs = sorted(set(fato["uf_origem"]) | set(fato["uf_destino"]))
    dim_uf = pd.DataFrame({"uf": ufs, "regiao": [UF_REGIAO.get(u, "Não informada") for u in ufs]})
    dim_uf["uf_mapa"] = dim_uf["uf"] + ", Brasil"

    TRATADOS.mkdir(parents=True, exist_ok=True)
    tabelas = {"fato_producao": fato, "dim_ferrovia": dim_ferrovia,
               "dim_mercadoria": dim_mercadoria, "dim_uf": dim_uf}
    for nome, t in tabelas.items():
        t.to_csv(TRATADOS / f"{nome}.csv", index=False, encoding="utf-8-sig", date_format="%Y-%m-%d")
    with pd.ExcelWriter(TRATADOS / "painel_logistica.xlsx") as xl:
        for nome, t in tabelas.items():
            t.to_excel(xl, sheet_name=nome, index=False)

    fato = fato.assign(ano=fato["data"].dt.year)
    conf = fato.groupby("ano").agg(tu_mt=("tu", lambda s: s.sum() / 1e6), tku_bi=("tku", lambda s: s.sum() / 1e9),
                                   meses=("data", "nunique"), linhas=("tu", "size"))
    conf["dist_media_km"] = conf["tku_bi"] * 1e3 / conf["tu_mt"]
    conf.round(1).to_csv(TRATADOS / "conferencia_anual.csv", encoding="utf-8-sig")
    print(conf.round(1).to_string())
    print("sem grupo:", ", ".join(dim_mercadoria.loc[dim_mercadoria.grupo_mercadoria == "Outros", "mercadoria_antt"]))


if __name__ == "__main__":
    main()
