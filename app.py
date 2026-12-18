"""Etanol no Brasil — visão por empresa.

App Streamlit que lê as planilhas de capacidade autorizada de produção de etanol
(uma linha por usina e mês) e analisa o setor no nível da empresa.

Empresa = raiz do CNPJ (8 primeiros dígitos), ou seja, a pessoa jurídica.
Grupos econômicos formados por várias empresas aparecem separados.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DATA_DIR = Path(__file__).parent / "data"
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

st.set_page_config(page_title="Etanol · Empresas", page_icon="🌱", layout="wide")


# ---------------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------------
def _num(s: pd.Series) -> pd.Series:
    """Converte números no formato brasileiro (1.234,5) ou simples (1234)."""
    s = s.astype(str).str.strip()
    s = s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    return pd.to_numeric(s, errors="coerce").fillna(0.0)


@st.cache_data(show_spinner="Lendo planilhas de capacidade…")
def carregar() -> pd.DataFrame:
    # Procura na pasta data/ e também na raiz do repositório.
    arquivos = sorted(DATA_DIR.glob("Etanol_Capacidade_*.csv")) or sorted(
        Path(__file__).parent.glob("Etanol_Capacidade_*.csv")
    )
    if not arquivos:
        st.error(
            "Nenhum arquivo Etanol_Capacidade_*.csv encontrado na pasta data/ "
            f"nem na raiz do repositório ({Path(__file__).parent})."
        )
        st.stop()
    partes = [pd.read_csv(a, dtype=str, encoding="utf-8-sig") for a in arquivos]
    df = pd.concat(partes, ignore_index=True)
    df.columns = [c.strip() for c in df.columns]

    def col(trecho: str) -> str:
        return next(c for c in df.columns if trecho.lower() in c.lower())

    out = pd.DataFrame(
        {
            "mes": pd.to_datetime("01/" + df[col("Ano")].str.strip(), format="%d/%m/%Y"),
            "razao_social": df[col("Raz")].str.strip(),
            "cnpj": df[col("CNPJ")].str.replace(r"\D", "", regex=True).str.zfill(14),
            "regiao": df[col("Regi")].str.strip().str.title(),
            "estado": df[col("Estado")].str.strip(),
            "municipio": df[col("Munic")].str.strip().str.title(),
            "anidro": _num(df[col("Anidro")]),
            "hidratado": _num(df[col("Hidratado")]),
        }
    )
    out["raiz"] = out["cnpj"].str[:8]
    out["rj"] = out["razao_social"].str.contains("RECUPERA", case=False, na=False)
    out = out.drop_duplicates(["mes", "cnpj"], keep="last")

    # Nome da empresa: razão social da maior usina da raiz no mês mais recente em que aparece.
    ult = out.sort_values(["mes", "hidratado", "anidro"]).groupby("raiz").tail(1)
    nomes = ult.set_index("raiz")["razao_social"]
    out["empresa"] = out["raiz"].map(nomes)
    return out


def fmt_mes(ts: pd.Timestamp) -> str:
    return f"{MESES[ts.month - 1]}/{ts.year}"


def fmt_n(v: float, casas: int = 0) -> str:
    s = f"{v:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_cnpj(c: str) -> str:
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}" if len(c) == 14 else c


def por_empresa(df_mes: pd.DataFrame) -> pd.DataFrame:
    g = df_mes.groupby("raiz").agg(
        empresa=("empresa", "first"),
        usinas=("cnpj", "nunique"),
        estados=("estado", "nunique"),
        anidro=("anidro", "sum"),
        hidratado=("hidratado", "sum"),
        usinas_rj=("rj", "sum"),
    )
    return g


df = carregar()
meses = sorted(df["mes"].unique())
meses = [pd.Timestamp(m) for m in meses]

# ---------------------------------------------------------------------------
# Barra lateral
# ---------------------------------------------------------------------------
st.sidebar.header("Filtros")
ref = st.sidebar.selectbox("Mês de referência", meses[::-1], index=0, format_func=fmt_mes)
candidatos_base = [m for m in meses if m < ref]
padrao_base = ref - pd.DateOffset(months=12)
idx_base = candidatos_base[::-1].index(padrao_base) if padrao_base in candidatos_base else 0
base = st.sidebar.selectbox(
    "Comparar com", candidatos_base[::-1], index=idx_base, format_func=fmt_mes,
    help="Mês usado para calcular variações, entradas e saídas.",
) if candidatos_base else ref

regioes = sorted(df["regiao"].unique())
f_reg = st.sidebar.multiselect("Região", regioes)
estados = sorted(df.loc[df["regiao"].isin(f_reg) if f_reg else slice(None), "estado"].unique())
f_uf = st.sidebar.multiselect("Estado", estados)
metrica = st.sidebar.radio("Capacidade para ranking", ["hidratado", "anidro"], format_func=str.capitalize, horizontal=True)
st.sidebar.caption(
    "Empresa = raiz do CNPJ (8 primeiros dígitos). Capacidades em m³/dia. "
    "Hidratado e anidro não se somam: a mesma usina costuma poder fazer um ou outro."
)

filt = df
if f_reg:
    filt = filt[filt["regiao"].isin(f_reg)]
if f_uf:
    filt = filt[filt["estado"].isin(f_uf)]

d_ref = filt[filt["mes"] == ref]
d_base = filt[filt["mes"] == base]
e_ref = por_empresa(d_ref)
e_base = por_empresa(d_base)

ranking = e_ref.join(e_base[["usinas", "anidro", "hidratado"]], rsuffix="_base", how="outer")
nomes_empresa = df.drop_duplicates("raiz").set_index("raiz")["empresa"]
ranking["empresa"] = ranking["empresa"].fillna(pd.Series(ranking.index.map(nomes_empresa), index=ranking.index))
for c in ["usinas", "estados", "anidro", "hidratado", "usinas_rj", "usinas_base", "anidro_base", "hidratado_base"]:
    ranking[c] = ranking[c].fillna(0)
ranking["var_hidratado"] = ranking["hidratado"] - ranking["hidratado_base"]
ranking["var_anidro"] = ranking["anidro"] - ranking["anidro_base"]
tot = ranking[metrica].sum()
ranking["participacao"] = ranking[metrica] / tot * 100 if tot else 0
ranking = ranking.sort_values(metrica, ascending=False)
ranking["posicao"] = range(1, len(ranking) + 1)

# ---------------------------------------------------------------------------
# Cabeçalho e indicadores
# ---------------------------------------------------------------------------
st.title("Etanol no Brasil · visão por empresa")
escopo = ", ".join(f_uf) if f_uf else (", ".join(f_reg) if f_reg else "Brasil")
st.caption(f"Capacidade autorizada em {fmt_mes(ref)}, comparada com {fmt_mes(base)} · {escopo}")

ativas = ranking[ranking["usinas"] > 0]
top10 = ativas[metrica].nlargest(10).sum() / tot * 100 if tot else 0
tot_base = e_base[metrica].sum()
top10_base = e_base[metrica].nlargest(10).sum() / tot_base * 100 if tot_base else 0
novas = set(d_ref["cnpj"]) - set(d_base["cnpj"])
saidas = set(d_base["cnpj"]) - set(d_ref["cnpj"])

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Empresas", fmt_n(len(ativas)), fmt_n(len(ativas) - (e_base["usinas"] > 0).sum()))
c2.metric("Usinas", fmt_n(d_ref["cnpj"].nunique()), f"+{len(novas)} / −{len(saidas)}", delta_color="off")
c3.metric(
    f"Capacidade {metrica} (mil m³/dia)",
    fmt_n(tot / 1000, 1),
    f"{fmt_n((tot / tot_base - 1) * 100, 1)}%" if tot_base else None,
)
c4.metric("Fatia das 10 maiores", f"{fmt_n(top10, 1)}%", f"{fmt_n(top10 - top10_base, 1)} p.p.", delta_color="off")
c5.metric("Usinas em recuperação judicial", fmt_n(d_ref["rj"].sum()),
          help="Razão social contém 'recuperação judicial'.")

aba_geral, aba_rank, aba_emp, aba_usinas, aba_mov = st.tabs(
    ["Visão geral", "Ranking de empresas", "Empresa", "Usinas", "Entradas e saídas"]
)

# ---------------------------------------------------------------------------
# Visão geral
# ---------------------------------------------------------------------------
with aba_geral:
    col_a, col_b = st.columns(2)
    with col_a:
        n_top = st.slider("Quantas empresas mostrar", 5, 30, 15)
        top = ativas.head(n_top).iloc[::-1]
        fig = px.bar(
            top, x=metrica, y="empresa", orientation="h",
            labels={metrica: f"{metrica.capitalize()} (m³/dia)", "empresa": ""},
            title=f"Maiores empresas por capacidade de {metrica} · {fmt_mes(ref)}",
            hover_data={"usinas": True, "estados": True, "participacao": ":.1f"},
        )
        fig.update_layout(height=max(380, 28 * n_top), margin=dict(l=0, r=10, t=50, b=0))
        st.plotly_chart(fig, width="stretch")
    with col_b:
        var_col = f"var_{metrica}"
        mov = ranking[ranking[var_col] != 0]
        mov = pd.concat([mov.nlargest(10, var_col), mov.nsmallest(5, var_col)]).drop_duplicates()
        mov = mov.sort_values(var_col)
        fig = px.bar(
            mov, x=var_col, y="empresa", orientation="h",
            color=mov[var_col] > 0, color_discrete_map={True: "#2a9d8f", False: "#e76f51"},
            labels={var_col: "Variação (m³/dia)", "empresa": ""},
            title=f"Quem mais ganhou e perdeu capacidade de {metrica} desde {fmt_mes(base)}",
        )
        fig.update_layout(showlegend=False, height=max(380, 28 * len(mov)), margin=dict(l=0, r=10, t=50, b=0))
        st.plotly_chart(fig, width="stretch")

    # Concentração ao longo do tempo
    serie = []
    for m in meses:
        dm = por_empresa(filt[filt["mes"] == m])
        t = dm[metrica].sum()
        if t <= 0:
            continue
        s = dm[metrica] / t
        serie.append({
            "mes": m,
            "Top 5 (%)": s.nlargest(5).sum() * 100,
            "Top 10 (%)": s.nlargest(10).sum() * 100,
            "HHI": (s.pow(2).sum() * 10_000),
            "Empresas": (dm["usinas"] > 0).sum(),
        })
    serie = pd.DataFrame(serie)
    if not serie.empty:
        cc1, cc2 = st.columns(2)
        fig = px.line(serie, x="mes", y=["Top 5 (%)", "Top 10 (%)"], title=f"Concentração da capacidade de {metrica}",
                      labels={"value": "% do total", "mes": "", "variable": ""})
        cc1.plotly_chart(fig, width="stretch")
        fig = px.line(serie, x="mes", y="HHI", title="Índice Herfindahl-Hirschman (0 a 10.000)", labels={"mes": ""})
        cc2.plotly_chart(fig, width="stretch")
        st.caption("O cadastro ainda estava sendo preenchido ao longo de 2018, então os primeiros meses têm menos usinas.")

# ---------------------------------------------------------------------------
# Ranking
# ---------------------------------------------------------------------------
with aba_rank:
    busca = st.text_input("Buscar empresa ou CNPJ", placeholder="ex.: Raízen, Inpasa, 08070508")
    tab = ranking.reset_index()
    if busca:
        b = busca.strip().lower()
        tab = tab[tab["empresa"].str.lower().str.contains(b, na=False) | tab["raiz"].str.contains(b.replace(".", ""), na=False)]
    so_ativas = st.toggle("Só empresas com usinas no mês de referência", value=True)
    if so_ativas:
        tab = tab[tab["usinas"] > 0]
    mostrar = tab[["posicao", "empresa", "raiz", "usinas", "estados", "hidratado", "anidro", "participacao",
                   "hidratado_base", "var_hidratado", "anidro_base", "var_anidro", "usinas_rj"]]
    st.dataframe(
        mostrar, hide_index=True, width="stretch", height=560,
        column_config={
            "posicao": st.column_config.NumberColumn("#", width="small"),
            "empresa": st.column_config.TextColumn("Empresa", width="large"),
            "raiz": "Raiz CNPJ",
            "usinas": st.column_config.NumberColumn("Usinas"),
            "estados": st.column_config.NumberColumn("Estados"),
            "hidratado": st.column_config.NumberColumn("Hidratado (m³/d)", format="localized"),
            "anidro": st.column_config.NumberColumn("Anidro (m³/d)", format="localized"),
            "participacao": st.column_config.ProgressColumn(f"Fatia {metrica}", format="%.1f%%", min_value=0,
                                                            max_value=float(max(1, ranking["participacao"].max()))),
            "hidratado_base": st.column_config.NumberColumn(f"Hidratado {fmt_mes(base)}", format="localized"),
            "var_hidratado": st.column_config.NumberColumn("Var. hidratado", format="localized"),
            "anidro_base": st.column_config.NumberColumn(f"Anidro {fmt_mes(base)}", format="localized"),
            "var_anidro": st.column_config.NumberColumn("Var. anidro", format="localized"),
            "usinas_rj": st.column_config.NumberColumn("Usinas em RJ"),
        },
    )
    st.download_button("Baixar ranking (CSV)", mostrar.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                       file_name=f"ranking_empresas_{ref:%Y-%m}.csv", mime="text/csv")

# ---------------------------------------------------------------------------
# Empresa
# ---------------------------------------------------------------------------
with aba_emp:
    opcoes = ranking.index.tolist()
    rotulo = lambda r: f"{ranking.at[r, 'empresa']} · {r}"  # noqa: E731
    escolha = st.selectbox("Empresa", opcoes, format_func=rotulo)
    hist = filt[filt["raiz"] == escolha]
    if hist.empty:
        st.info("Essa empresa não tem usinas nos filtros escolhidos.")
    else:
        linha = ranking.loc[escolha]
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Posição no ranking", f"{int(linha['posicao'])}º")
        k2.metric("Usinas", fmt_n(linha["usinas"]), fmt_n(linha["usinas"] - linha["usinas_base"]))
        k3.metric("Hidratado (m³/dia)", fmt_n(linha["hidratado"]), fmt_n(linha["var_hidratado"]))
        k4.metric("Anidro (m³/dia)", fmt_n(linha["anidro"]), fmt_n(linha["var_anidro"]))

        mensal = hist.groupby("mes").agg(hidratado=("hidratado", "sum"), anidro=("anidro", "sum"),
                                         usinas=("cnpj", "nunique")).reset_index()
        fig = go.Figure()
        fig.add_scatter(x=mensal["mes"], y=mensal["hidratado"], name="Hidratado", mode="lines")
        fig.add_scatter(x=mensal["mes"], y=mensal["anidro"], name="Anidro", mode="lines")
        fig.add_bar(x=mensal["mes"], y=mensal["usinas"], name="Usinas", yaxis="y2", opacity=0.25)
        fig.update_layout(
            title="Capacidade (m³/dia) e número de usinas por mês",
            yaxis=dict(title="m³/dia"), yaxis2=dict(title="Usinas", overlaying="y", side="right", rangemode="tozero"),
            legend=dict(orientation="h", y=-0.15), margin=dict(t=50),
        )
        st.plotly_chart(fig, width="stretch")

        us = hist[hist["mes"] == ref].sort_values("hidratado", ascending=False)
        st.subheader(f"Usinas em {fmt_mes(ref)}")
        st.dataframe(
            us.assign(cnpj=us["cnpj"].map(fmt_cnpj))[["razao_social", "cnpj", "municipio", "estado", "hidratado", "anidro", "rj"]],
            hide_index=True, width="stretch",
            column_config={
                "razao_social": "Razão social", "cnpj": "CNPJ", "municipio": "Município", "estado": "Estado",
                "hidratado": st.column_config.NumberColumn("Hidratado (m³/d)", format="localized"),
                "anidro": st.column_config.NumberColumn("Anidro (m³/d)", format="localized"),
                "rj": st.column_config.CheckboxColumn("Rec. judicial"),
            },
        )

# ---------------------------------------------------------------------------
# Usinas
# ---------------------------------------------------------------------------
with aba_usinas:
    b_ref = d_ref.set_index("cnpj")
    b_base = d_base.set_index("cnpj")
    todos = sorted(set(b_ref.index) | set(b_base.index))
    u = pd.DataFrame(index=pd.Index(todos, name="cnpj"))
    info = pd.concat([b_base[["razao_social", "empresa", "municipio", "estado"]], b_ref[["razao_social", "empresa", "municipio", "estado"]]])
    info = info[~info.index.duplicated(keep="last")]
    u = u.join(info)
    u["hidratado"] = b_ref["hidratado"]
    u["anidro"] = b_ref["anidro"]
    u["hidratado_base"] = b_base["hidratado"]
    u["anidro_base"] = b_base["anidro"]
    u["situacao"] = "Ativa nos dois meses"
    u.loc[u.index.isin(novas), "situacao"] = "Nova"
    u.loc[u.index.isin(saidas), "situacao"] = "Saiu"
    u = u.reset_index().sort_values(["hidratado", "hidratado_base"], ascending=False)
    f_sit = st.multiselect("Situação", ["Ativa nos dois meses", "Nova", "Saiu"])
    if f_sit:
        u = u[u["situacao"].isin(f_sit)]
    st.caption(f"{fmt_n(len(u))} usinas")
    st.dataframe(
        u.assign(cnpj=u["cnpj"].map(fmt_cnpj)), hide_index=True, width="stretch", height=560,
        column_config={
            "cnpj": "CNPJ", "razao_social": st.column_config.TextColumn("Usina (razão social)", width="large"),
            "empresa": "Empresa", "municipio": "Município", "estado": "Estado",
            "hidratado": st.column_config.NumberColumn(f"Hidratado {fmt_mes(ref)}", format="localized"),
            "anidro": st.column_config.NumberColumn(f"Anidro {fmt_mes(ref)}", format="localized"),
            "hidratado_base": st.column_config.NumberColumn(f"Hidratado {fmt_mes(base)}", format="localized"),
            "anidro_base": st.column_config.NumberColumn(f"Anidro {fmt_mes(base)}", format="localized"),
            "situacao": "Situação",
        },
    )
    st.download_button("Baixar usinas (CSV)", u.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                       file_name=f"usinas_{base:%Y-%m}_{ref:%Y-%m}.csv", mime="text/csv")

# ---------------------------------------------------------------------------
# Entradas e saídas
# ---------------------------------------------------------------------------
with aba_mov:
    st.caption(
        "Uma usina nova tem CNPJ no mês de referência e não tinha no mês de comparação; uma que saiu, o contrário. "
        "Troca de CNPJ por venda ou reorganização aparece como uma saída e uma entrada."
    )
    m1, m2 = st.columns(2)
    cols = ["razao_social", "estado", "municipio", "hidratado", "anidro"]
    cfg = {
        "razao_social": st.column_config.TextColumn("Usina", width="large"), "estado": "Estado", "municipio": "Município",
        "hidratado": st.column_config.NumberColumn("Hidratado (m³/d)", format="localized"),
        "anidro": st.column_config.NumberColumn("Anidro (m³/d)", format="localized"),
    }
    with m1:
        n = d_ref[d_ref["cnpj"].isin(novas)].sort_values("hidratado", ascending=False)
        st.subheader(f"Entraram: {len(n)} usinas")
        st.metric("Capacidade de hidratado adicionada (m³/dia)", fmt_n(n["hidratado"].sum()))
        st.dataframe(n[cols], hide_index=True, width="stretch", column_config=cfg)
    with m2:
        s = d_base[d_base["cnpj"].isin(saidas)].sort_values("hidratado", ascending=False)
        st.subheader(f"Saíram: {len(s)} usinas")
        st.metric(f"Capacidade de hidratado em {fmt_mes(base)} (m³/dia)", fmt_n(s["hidratado"].sum()))
        st.dataframe(s[cols], hide_index=True, width="stretch", column_config=cfg)

    por_uf = pd.DataFrame({
        "Entraram": d_ref[d_ref["cnpj"].isin(novas)].groupby("estado")["hidratado"].sum(),
        "Saíram": -d_base[d_base["cnpj"].isin(saidas)].groupby("estado")["hidratado"].sum(),
    }).fillna(0)
    if not por_uf.empty:
        por_uf["saldo"] = por_uf.sum(axis=1)
        por_uf = por_uf.sort_values("saldo")
        fig = px.bar(por_uf.reset_index(), y="estado", x=["Entraram", "Saíram"], orientation="h", barmode="relative",
                     title="Capacidade de hidratado que entrou e saiu, por estado (m³/dia)",
                     labels={"value": "m³/dia", "estado": "", "variable": ""},
                     color_discrete_map={"Entraram": "#2a9d8f", "Saíram": "#e76f51"})
        st.plotly_chart(fig, width="stretch")

st.divider()
st.caption(
    "Fonte: planilhas de capacidade autorizada de produção de etanol por usina "
    f"({fmt_mes(meses[0])} a {fmt_mes(meses[-1])}). Para atualizar, troque ou acrescente arquivos "
    "Etanol_Capacidade_*.csv na pasta data/."
)
