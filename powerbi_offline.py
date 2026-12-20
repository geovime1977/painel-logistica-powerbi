"""Faz sem internet tudo o que dá do painel Power BI (dados, conferência, PBIP, scripts para o powerbi.com, painel HTML, perguntas ao Ollama). Uso: python powerbi_offline.py [tudo|dados|confere|pbip|web|painel|consulta|pergunta "texto"]"""
import argparse
import json
import subprocess
import sys
import urllib.request
import webbrowser
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).parent
TRATADOS = RAIZ / "dados" / "tratados"
WEB = RAIZ / "powerbi" / "web"
PAINEL = RAIZ / "powerbi" / "painel-offline.html"
OLLAMA = "http://localhost:11434/api/chat"
AVISO = "[OFFLINE: resposta do modelo local, nada foi conferido. Confira os números na tabela de conferência.]\n\n"
PY = sys.executable

sys.path.insert(0, str(RAIZ))
from gerar_pbip import MEDIDAS  # noqa: E402

RELACOES_WEB = [
    ("rel_uf_origem", "fato_producao.uf_origem", "dim_uf.uf", True),
    ("rel_uf_destino", "fato_producao.uf_destino", "dim_uf.uf", False),
    ("rel_data", "fato_producao.data", "dCalendario.Date", True),
]


def ler(nome: str) -> pd.DataFrame:
    return pd.read_csv(TRATADOS / f"{nome}.csv", encoding="utf-8-sig")


def fato() -> pd.DataFrame:
    f = ler("fato_producao").merge(ler("dim_ferrovia"), on="ferrovia", how="left")
    f = f.merge(ler("dim_mercadoria"), on="mercadoria_antt", how="left")
    f["data"] = pd.to_datetime(f["data"])
    f["ano"], f["mes"] = f["data"].dt.year, f["data"].dt.month
    return f


def cmd_dados(_):
    subprocess.run([PY, str(RAIZ / "preparar_dados.py")], check=True)


def cmd_confere(_):
    print(ler("conferencia_anual").to_string(index=False))


def cmd_pbip(_):
    subprocess.run([PY, str(RAIZ / "gerar_pbip.py")], check=True)


def m_tabela(df: pd.DataFrame) -> str:
    linhas = ",".join("{" + ",".join(json.dumps(str(v), ensure_ascii=False) for v in r) + "}"
                      for r in df.itertuples(index=False))
    cols = ",".join(json.dumps(c) for c in df.columns)
    tipos = ",".join("{" + json.dumps(c) + ", type text}" for c in df.columns)
    return (f"let Fonte = Table.FromRows({{{linhas}}}, {{{cols}}}), "
            f"Tipo = Table.TransformColumnTypes(Fonte, {{{tipos}}}) in Tipo")


def cmd_web(_):
    WEB.mkdir(parents=True, exist_ok=True)
    for nome in ("dim_ferrovia", "dim_mercadoria", "dim_uf"):
        (WEB / f"{nome}.m").write_text(m_tabela(ler(nome)), encoding="utf-8")
    fim = pd.to_datetime(ler("fato_producao")["data"]).max().year
    (WEB / "dCalendario.m").write_text(
        f"let Datas = List.Dates(#date(2019,1,1), Duration.Days(#date({fim},12,31)-#date(2019,1,1))+1, #duration(1,0,0,0)), "
        "T = Table.FromList(Datas, Splitter.SplitByNothing(), {\"Date\"}), Tipo = Table.TransformColumnTypes(T, {{\"Date\", type date}}), "
        "Ano = Table.AddColumn(Tipo, \"Ano\", each Date.Year([Date]), Int64.Type), Mes = Table.AddColumn(Ano, \"Mes\", each Date.Month([Date]), Int64.Type), "
        "MesNome = Table.AddColumn(Mes, \"Mes Nome\", each Date.ToText([Date], \"MMM\", \"pt-BR\"), type text), "
        "AnoMes = Table.AddColumn(MesNome, \"Ano-Mes\", each Date.ToText([Date], \"yyyy-MM\"), type text) in AnoMes", encoding="utf-8")
    s = ["createOrReplace", "", "\tref table fato_producao", ""]
    for nome, dax, fmt in MEDIDAS:
        s += [f"\t\tmeasure '{nome}' = {dax}", f"\t\t\tformatString: {fmt}", ""]
    for nome, de, para, ativa in RELACOES_WEB:
        s.append(f"\trelationship {nome}")
        if not ativa:
            s.append("\t\tisActive: false")
        s += [f"\t\tfromColumn: {de}", f"\t\ttoColumn: {para}", ""]
    (WEB / "medidas_e_relacoes.tmdl").write_text("\n".join(s), encoding="utf-8")
    ano = int(ler("conferencia_anual")["ano"].iloc[-2])
    (WEB / "conferencia.dax").write_text(
        "EVALUATE\nSUMMARIZECOLUMNS(dCalendario[Ano], \"Mt\", [Toneladas (Mt)], \"TKU bi\", [TKU (bi)], "
        "\"km\", [Distancia Media (km)], \"Var AA\", [Variacao % AA])\nORDER BY dCalendario[Ano]\n", encoding="utf-8")
    (WEB / "LEIA-ME.txt").write_text(
        "Para refazer o modelo no app.powerbi.com quando houver internet:\n"
        "1. Criar > CSV > enviar dados/tratados/fato_producao.csv.\n"
        "2. Power Query: Obter dados > Consulta em branco; colar cada arquivo .m (nome da consulta = nome do arquivo).\n"
        "3. Abrir o modelo > Edicao > Exibicao TMDL > colar medidas_e_relacoes.tmdl > Aplicar.\n"
        "4. Meu workspace > Atualizar agora no modelo.\n"
        f"5. Consultas DAX > colar conferencia.dax > Executar; comparar com dados/tratados/conferencia_anual.csv ({ano} incluso).\n",
        encoding="utf-8")
    print(f"Scripts para o powerbi.com em {WEB}")


def cmd_painel(a):
    import plotly.express as px
    f = fato()
    anos = sorted(f["ano"].unique())
    ano = a.ano or int(anos[-2] if len(anos) > 1 else anos[-1])
    fa = f[f["ano"] == ano]
    ant = f[(f["ano"] == ano - 1) & (f["mes"] <= fa["mes"].max())]
    mt, tku = fa["tu"].sum() / 1e6, fa["tku"].sum() / 1e9
    km = fa["tku"].sum() / fa["tu"].sum()
    var = fa["tu"].sum() / ant["tu"].sum() - 1 if len(ant) else float("nan")
    graf = []
    mensal = f.groupby("data", as_index=False)["tu"].sum().assign(Mt=lambda d: d.tu / 1e6)
    graf.append(px.line(mensal, x="data", y="Mt", title="Toneladas por mês (Mt)"))
    for col, tit in (("grupo_operador", "Operador"), ("grupo_mercadoria", "Grupo de mercadoria")):
        g = fa.groupby(col, as_index=False)["tu"].sum().assign(Mt=lambda d: d.tu / 1e6).sort_values("Mt")
        graf.append(px.bar(g, x="Mt", y=col, orientation="h", title=f"{tit} em {ano} (Mt)"))
    mat = f.pivot_table(index="grupo_mercadoria", columns="ano", values="tu", aggfunc="sum") / 1e6
    graf.append(px.imshow(mat.round(1), text_auto=True, aspect="auto", color_continuous_scale="Blues",
                          title="Mercadorias por ano (Mt)"))
    cor = (fa.groupby("corredor_uf").agg(tu=("tu", "sum"), tku=("tku", "sum"))
           .assign(Mt=lambda d: d.tu / 1e6, km=lambda d: d.tku / d.tu, part=lambda d: d.tu / d.tu.sum())
           .sort_values("Mt", ascending=False).head(15))
    agro = f[f["grupo_mercadoria"].isin(["Grãos e farelos", "Açúcar"])]
    saz = agro.groupby(["ano", "mes"], as_index=False)["tu"].sum().assign(Mt=lambda d: d.tu / 1e6)
    graf.append(px.line(saz, x="mes", y="Mt", color=saz["ano"].astype(str), title="Sazonalidade do agro: grãos e açúcar (Mt)"))
    tabela = "".join(f"<tr><td>{i}</td><td>{r.Mt:,.1f}</td><td>{r.km:,.0f}</td><td>{r.part:.1%}</td></tr>"
                     for i, r in cor.iterrows())
    corpo = "".join(g.to_html(full_html=False, include_plotlyjs=(n == 0)) for n, g in enumerate(graf))
    PAINEL.write_text(f"""<!DOCTYPE html><html lang="pt-BR"><meta charset="utf-8"><title>Painel Logística Ferroviária (offline)</title>
<style>body{{font-family:system-ui;margin:24px;max-width:1200px}}.k{{display:flex;gap:16px}}.k div{{border:1px solid #ddd;padding:12px 18px;border-radius:8px}}
.k b{{display:block;font-size:24px}}table{{border-collapse:collapse}}td,th{{border-bottom:1px solid #eee;padding:4px 10px;text-align:right}}td:first-child{{text-align:left}}</style>
<h1>Carga ferroviária ANTT — {ano}</h1><p>Gerado offline a partir de dados/tratados. Fonte: ANTT SIADE.</p>
<div class="k"><div>Toneladas<b>{mt:,.1f} Mt</b></div><div>TKU<b>{tku:,.1f} bi</b></div><div>Distância média<b>{km:,.0f} km</b></div>
<div>Variação no ano<b>{var:+.1%}</b></div></div>{corpo}
<h2>Top 15 corredores em {ano}</h2><table><tr><th>Corredor</th><th>Mt</th><th>km</th><th>Part.</th></tr>{tabela}</table></html>""",
                      encoding="utf-8")
    print(f"Painel offline: {PAINEL}")
    if a.abrir:
        webbrowser.open(PAINEL.as_uri())


def resumo_para_ia() -> str:
    f = fato()
    partes = ["Conferência anual:\n" + ler("conferencia_anual").to_csv(index=False)]
    for col in ("grupo_operador", "grupo_mercadoria"):
        t = (f.pivot_table(index=col, columns="ano", values="tu", aggfunc="sum") / 1e6).round(1)
        partes.append(f"Toneladas (Mt) por {col} e ano:\n" + t.to_csv())
    c = (f.groupby(["ano", "corredor_uf"])["tu"].sum() / 1e6).round(1).reset_index()
    c = c.sort_values(["ano", "tu"], ascending=[True, False]).groupby("ano").head(8)
    partes.append("Top 8 corredores (Mt) por ano:\n" + c.to_csv(index=False))
    return "\n".join(partes)


def cmd_pergunta(a):
    modelo = a.modelo
    sistema = ("Você é analista de dados de logística ferroviária. Responda em português, curto, usando SÓ os números "
               "das tabelas abaixo; se a resposta não estiver nelas, diga que não está. Dados de 2026 vão só até o último mês "
               "disponível.\n\n" + resumo_para_ia())
    corpo = json.dumps({"model": modelo, "stream": False, "options": {"num_ctx": 8192, "temperature": 0.1},
                        "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": a.texto}]}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(OLLAMA, corpo, {"Content-Type": "application/json"}), timeout=300) as r:
            print(AVISO + json.loads(r.read())["message"]["content"])
    except OSError as e:
        sys.exit(f"Ollama não respondeu ({e}). Ligue com: ollama serve")


COLUNAS = {"operador": "grupo_operador", "ferrovia": "nome_ferrovia", "mercadoria": "grupo_mercadoria",
           "produto": "mercadoria_antt", "corredor": "corredor_uf", "origem": "uf_origem", "destino": "uf_destino", "mes": "mes"}


def cmd_consulta(a):
    f = fato()
    if a.ano:
        f = f[f["ano"] == a.ano]
    t = (f.groupby(COLUNAS[a.por]).agg(tu=("tu", "sum"), tku=("tku", "sum"))
         .assign(Mt=lambda d: (d.tu / 1e6).round(1), km=lambda d: (d.tku / d.tu).round(0),
                 part=lambda d: (d.tu / d.tu.sum() * 100).round(1))
         .sort_values("Mt", ascending=False)[["Mt", "km", "part"]].head(a.top))
    print(f"Toneladas por {a.por}" + (f" em {a.ano}" if a.ano else " (todos os anos)") + " — part em %")
    print(t.to_string())


def cmd_tudo(a):
    cmd_dados(a)
    cmd_confere(a)
    cmd_pbip(a)
    cmd_web(a)
    cmd_painel(a)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="acao")
    for nome in ("tudo", "dados", "confere", "pbip", "web", "painel"):
        p = sub.add_parser(nome)
        p.add_argument("--ano", type=int)
        p.add_argument("--abrir", action="store_true")
    p = sub.add_parser("consulta")
    p.add_argument("--por", choices=list(COLUNAS), default="operador")
    p.add_argument("--ano", type=int)
    p.add_argument("--top", type=int, default=15)
    p = sub.add_parser("pergunta")
    p.add_argument("texto")
    p.add_argument("--modelo", default="qwen2.5:3b-instruct-q4_K_M")
    a = ap.parse_args()
    if not a.acao:
        ap.print_help()
        return
    globals()[f"cmd_{a.acao}"](a)


if __name__ == "__main__":
    main()
