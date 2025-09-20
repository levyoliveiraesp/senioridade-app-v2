
import pandas as pd
import numpy as np
import streamlit as st
import matplotlib.pyplot as plt

st.set_page_config(page_title="Análise de Senioridade | Falconi", layout="wide")

st.title("Análise de Senioridade (Transacional) — v2")
st.caption("Suba uma base .xlsx com as colunas: area, colaborador, cargo, nivel (JR/PL/SR), custo, periodicidade (Mensal/Anual).")
st.markdown("""
**Premissas**
1) Proporções alvo: **50% JR, 30% PL, 20% SR** (mantendo HC total da área).  
2) **Assistente** e **Estagiário** sempre **JR**. **Especialista** sempre **SR**.  
3) Para cálculo do **Custo Ideal**, quando houver redução: remover **os maiores salários** do nível excedente.  
   Quando houver aumento: usar o **custo médio do nível na área**; se não existir, usar a **média global** do nível.  
4) Incluir explicação do cálculo por área.
""")

prop = {"JR": 0.50, "PL": 0.30, "SR": 0.20}

def normalize_level(row):
    cargo = str(row.get("cargo", "")).upper()
    nivel = str(row.get("nivel", "")).upper().strip()

    if "ASSISTENTE" in cargo or "ESTAG" in cargo:
        return "JR"
    if "ESPECIALISTA" in cargo:
        return "SR"
    if nivel in {"JR","JUNIOR","JÚNIOR"}:
        return "JR"
    if nivel in {"PL","PLENO"}:
        return "PL"
    if nivel in {"SR","SENIOR","SÊNIOR"}:
        return "SR"
    return "JR"

def to_annual(row):
    custo = float(row.get("custo", 0) or 0)
    per = str(row.get("periodicidade",""))
    if str(per).strip().lower().startswith("mensal"):
        return custo * 12.0
    return custo

def int_targets(total, prop):
    raw = {k: total * v for k, v in prop.items()}
    base = {k: int(np.floor(v)) for k, v in raw.items()}
    remainder = total - sum(base.values())
    order = sorted(prop.keys(), key=lambda k: (raw[k]-np.floor(raw[k]), {"JR":3,"PL":2,"SR":1}[k]), reverse=True)
    for k in order:
        if remainder<=0: break
        base[k]+=1
        remainder-=1
    return base

def compute(df):
    df = df.copy()
    for col in ["area","colaborador","cargo","nivel","periodicidade","custo"]:
        if col not in df.columns:
            st.error(f"Coluna obrigatória ausente: {col}")
            st.stop()

    df["nivel"] = df.apply(normalize_level, axis=1)
    df["custo_anual"] = df.apply(to_annual, axis=1)

    medias_global = df.groupby("nivel")["custo_anual"].mean().to_dict()

    areas = sorted(df["area"].unique().tolist())
    resultados = []

    for area in areas:
        df_a = df[df["area"]==area].copy()

        hc_atual = {lvl: int((df_a["nivel"]==lvl).sum()) for lvl in ["JR","PL","SR"]}
        custos_por_nivel = {lvl: df_a[df_a["nivel"]==lvl]["custo_anual"].sort_values().tolist() for lvl in ["JR","PL","SR"]}
        hc_total = sum(hc_atual.values())

        medias_area = {lvl: (np.mean(custos_por_nivel[lvl]) if len(custos_por_nivel[lvl])>0 else np.nan) for lvl in ["JR","PL","SR"]}

        ideal_hc = int_targets(hc_total, prop)

        custo_atual_area = float(df_a["custo_anual"].sum())
        custo_ideal_area = 0.0
        explicacoes = []

        for lvl in ["JR","PL","SR"]:
            atual = hc_atual[lvl]
            ideal = ideal_hc[lvl]
            custos = sorted(custos_por_nivel[lvl])  # crescente

            if atual == ideal:
                custo_lvl = sum(custos)
                custo_ideal_area += custo_lvl
                if atual>0:
                    explicacoes.append(f"{lvl}: manteve {atual} posições existentes (sem ajuste)." )
                else:
                    m_area = medias_area[lvl]
                    m_glob = medias_global.get(lvl, np.nan)
                    explicacoes.append(f"{lvl}: sem posições; ideal {ideal}; custo baseado em média {'da área' if not np.isnan(m_area) else 'global'} * {ideal}." )
            elif atual > ideal:
                excedente = atual - ideal
                manter = custos[:ideal] if ideal>0 else []
                custo_lvl = sum(manter)
                custo_ideal_area += custo_lvl
                if excedente>0:
                    explicacoes.append(f"{lvl}: reduziu {excedente}; removidos os maiores custos para maximizar ganho." )
            else:
                deficit = ideal - atual
                m_area = medias_area[lvl]
                m_glob = medias_global.get(lvl, np.nan)
                custo_adicional_unit = m_area if not np.isnan(m_area) else m_glob
                custo_lvl = sum(custos) + deficit * (custo_adicional_unit if not np.isnan(custo_adicional_unit) else 0.0)
                custo_ideal_area += custo_lvl
                explicacoes.append(f"{lvl}: aumentou {deficit}; custo adicional usa média {'da área' if not np.isnan(m_area) else 'global'} do nível." )

        oportunidade = custo_atual_area - custo_ideal_area

        resultados.append({
            "area": area,
            "HC Total": hc_total,
            "HC JR": hc_atual["JR"],
            "HC PL": hc_atual["PL"],
            "HC SR": hc_atual["SR"],
            "Custo Atual (R$/ano)": round(custo_atual_area,2),
            "Ideal HC JR (50%)": ideal_hc["JR"],
            "Ideal HC PL (30%)": ideal_hc["PL"],
            "Ideal HC SR (20%)": ideal_hc["SR"],
            "Custo Ideal (R$/ano)": round(custo_ideal_area,2),
            "Oportunidade (R$/ano)": round(oportunidade,2),
            "Explicação do Cálculo": " ".join(explicacoes) if explicacoes else "Sem ajustes."
        })

    result = pd.DataFrame(resultados).sort_values("area")
    total_row = {
        "area": "TOTAL",
        "HC Total": int(result["HC Total"].sum()),
        "HC JR": int(result["HC JR"].sum()),
        "HC PL": int(result["HC PL"].sum()),
        "HC SR": int(result["HC SR"].sum()),
        "Custo Atual (R$/ano)": round(result["Custo Atual (R$/ano)"].sum(),2),
        "Ideal HC JR (50%)": int(result["Ideal HC JR (50%)"].sum()),
        "Ideal HC PL (30%)": int(result["Ideal HC PL (30%)"].sum()),
        "Ideal HC SR (20%)": int(result["Ideal HC SR (20%)"].sum()),
        "Custo Ideal (R$/ano)": round(result["Custo Ideal (R$/ano)"].sum(),2),
        "Oportunidade (R$/ano)": round(result["Oportunidade (R$/ano)"].sum(),2),
        "Explicação do Cálculo": "Total agregado das áreas."
    }
    result = pd.concat([result, pd.DataFrame([total_row])], ignore_index=True)
    return df, result

uploaded = st.file_uploader("Carregue o Excel (.xlsx)", type=["xlsx"])

if uploaded:
    try:
        df_input = pd.read_excel(uploaded)
    except Exception as e:
        st.error(f"Erro ao ler o arquivo: {e}")
        st.stop()

    df_norm, resumo = compute(df_input)

    st.subheader("Resumo por Área")
    st.dataframe(resumo, use_container_width=True)

    st.subheader("Gráficos")
    df_plot = resumo[resumo["area"]!="TOTAL"].copy()

    # Pizza da Oportunidade por Área
    fig1, ax1 = plt.subplots()
    ax1.pie(df_plot["Oportunidade (R$/ano)"], labels=df_plot["area"], autopct="%1.1f%%")
    ax1.set_title("Oportunidade por Área (%)")
    st.pyplot(fig1)

    # Colunas: Custo Atual, Custo Ideal, Oportunidade
    fig2, ax2 = plt.subplots()
    x = np.arange(len(df_plot))
    width = 0.25
    ax2.bar(x - width, df_plot["Custo Atual (R$/ano)"], width, label="Custo Atual (R$/ano)")
    ax2.bar(x, df_plot["Custo Ideal (R$/ano)"], width, label="Custo Ideal (R$/ano)")
    ax2.bar(x + width, df_plot["Oportunidade (R$/ano)"], width, label="Oportunidade (R$/ano)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(df_plot["area"], rotation=0)
    ax2.set_title("Custos e Oportunidade por Área (R$/ano)")
    ax2.legend()
    st.pyplot(fig2)

    st.subheader("Base Normalizada")
    st.dataframe(df_norm, use_container_width=True)

    out_path = "resultado_senioridade_v2.xlsx"
    with pd.ExcelWriter(out_path, engine="xlsxwriter") as xl:
        df_norm.to_excel(xl, sheet_name="Base_Normalizada", index=False)
        resumo.to_excel(xl, sheet_name="Resumo", index=False)
    with open(out_path, "rb") as f:
        st.download_button("Baixar resultado (Excel)", f, file_name=out_path)

with st.expander("Detalhes da Metodologia"):
    st.markdown("""
    - Normalizamos níveis: Assistente/Estagiário ⇒ JR; **Especialista ⇒ SR**.  
    - Custo anual: mensal × 12.  
    - Headcount ideal: 50/30/20 com soma preservada (inteiros).  
    - **Reduções**: retiramos os **maiores custos** do nível excedente.  
    - **Aumentos**: custo adicional pela média do nível na **área**; se ausente, média **global**.  
    - Oportunidade = Custo Atual – Custo Ideal.
    """)
