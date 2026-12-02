# dashboard.py
"""Thin-client Streamlit UI communicating strictly with the FastAPI Backend."""

import os
import pandas as pd
import plotly.express as px
import requests
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")

st.set_page_config(page_title="Dashboard Trading IA (LangGraph + MCP)", layout="wide", page_icon="📈")

st.title("📈 Ultimate Trading System — Architecture v2 (LangGraph + MCP)")
st.caption("Interface Thin Client : toute l'orchestration, les appels MCP, le Risk Engine et Supabase tournent côté Backend FastAPI.")

# --- SIDEBAR ---
st.sidebar.header("⚙️ Paramètres du Portefeuille")
wallet_name = st.sidebar.text_input("Nom du Wallet", value="default").strip() or "default"
cash_input = st.sidebar.number_input("Cash Disponible ($)", min_value=0.0, value=10000.0, step=500.0)
holdings_str = st.sidebar.text_area("Holdings actuels (TICKER:QTE)", value="AAPL:5", placeholder="AAPL:5,NVDA:10")
watchlist_str = st.sidebar.text_input("Watchlist (séparés par des virgules)", value="NVDA,MSFT,TSLA")
buy_limit_input = st.sidebar.number_input("Limite max par Achat ($)", min_value=0.0, value=2000.0, step=100.0)
horizon_input = st.sidebar.slider("Horizon temporel (jours)", min_value=1, max_value=30, value=5)

run_analysis = st.sidebar.button("🚀 Lancer l'Analyse")


def parse_holdings(raw: str) -> dict:
    holdings = {}
    for item in raw.split(","):
        if ":" in item:
            t, q = item.split(":", 1)
            try:
                qty = float(q.strip())
                if qty > 0:
                    holdings[t.upper().strip()] = qty
            except ValueError:
                pass
    return holdings


def parse_watchlist(raw: str) -> list:
    return [t.upper().strip() for t in raw.split(",") if t.strip()]


if run_analysis:
    payload = {
        "wallet_name": wallet_name,
        "cash": float(cash_input),
        "holdings": parse_holdings(holdings_str),
        "watchlist": parse_watchlist(watchlist_str),
        "horizon_days": int(horizon_input),
        "max_per_trade": float(buy_limit_input),
    }

    with st.spinner("Exécution du pipeline LangGraph + 4 serveurs MCP + Risk Engine..."):
        try:
            resp = requests.post(f"{BACKEND_URL}/api/analyze", json=payload, timeout=180)
            resp.raise_for_status()
            st.session_state["last_result"] = resp.json()
        except requests.exceptions.ConnectionError:
            st.error(
                f"Impossible de joindre le Backend FastAPI sur `{BACKEND_URL}`. "
                "Lancez-le avec : `uvicorn backend.main:app --reload`"
            )
        except Exception as exc:
            st.error(f"Erreur lors de l'analyse : {exc}")

# --- RÉSULTATS DE LA DERNIÈRE ANALYSE ---
result = st.session_state.get("last_result")
if result:
    metrics = result.get("portfolio_metrics", {})
    recs = result.get("final_recommendations", [])
    ticker_results = result.get("ticker_results", {})

    st.success(f"Analyse terminée (Session ID: {result.get('session_id') or 'in-memory'})")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Richesse Totale", f"${metrics.get('total_worth', 0):,.2f}")
    col2.metric("Cash Initial", f"${metrics.get('initial_cash', 0):,.2f}")
    col3.metric("Cash Restant Estimé", f"${metrics.get('remaining_cash_after_buys', 0):,.2f}")
    col4.metric("Concentration HHI", f"{metrics.get('hhi_concentration', 0):.3f}")

    if metrics.get("concentrated_warning"):
        st.warning("⚠️ Concentration HHI > 0.25 : le Risk Engine a plafonné certaines positions.")

    st.subheader("🎯 Recommandations Finales (Risk Engine Global)")
    if recs:
        df_recs = pd.DataFrame(recs)
        display_cols = [
            "ticker", "action", "direction", "confidence", "price",
            "current_qty", "delta_qty", "quantity", "investment_amount",
            "judge_score", "judge_coherent", "risk_note", "reasoning",
        ]
        df_show = df_recs[[c for c in display_cols if c in df_recs.columns]]
        st.dataframe(df_show, use_container_width=True, hide_index=True)

        csv_bytes = df_show.to_csv(index=False).encode("utf-8")
        st.download_button(
            "📥 Télécharger CSV",
            data=csv_bytes,
            file_name=f"recommendations_{wallet_name}.csv",
            mime="text/csv",
        )

    st.subheader("🔍 Détails par Ticker (4 Experts MCP · MetaSynthesizer · Judge)")
    for ticker, detail in ticker_results.items():
        with st.expander(f"{ticker} — Décision : {detail.get('supervisor_decision', {}).get('action', 'HOLD')}"):
            experts = detail.get("expert_analyses", {})
            exp_rows = [
                {
                    "Expert": name.capitalize(),
                    "Direction": data.get("direction"),
                    "Confiance (%)": data.get("confidence"),
                    "Raisonnement": data.get("reasoning"),
                }
                for name, data in experts.items()
            ]
            if exp_rows:
                st.table(exp_rows)
            meta = detail.get("meta_synthesis", {})
            judge = detail.get("judge_evaluation", {})
            st.write(
                f"**MetaSynthesizer :** direction=`{meta.get('final_direction')}` | "
                f"score=`{meta.get('weighted_score')}` | désaccord=`{meta.get('disagreement_score')}`"
            )
            st.write(
                f"**LLM-as-a-Judge :** cohérent=`{judge.get('coherent')}` | "
                f"score=`{judge.get('logic_score')}/5` | {judge.get('explanation')}"
            )

# --- HISTORIQUE & FORWARD TESTING ---
st.divider()
st.header("📊 Évolution du Capital (Forward Testing)")

col_eval, _ = st.columns([1, 3])
if col_eval.button("⚖️ Lancer l'évaluation J+1"):
    try:
        ev_resp = requests.post(f"{BACKEND_URL}/api/evaluate", timeout=60)
        ev_resp.raise_for_status()
        st.info(f"Évaluation exécutée : {ev_resp.json()}")
    except Exception as exc:
        st.error(f"Erreur évaluation : {exc}")

try:
    hist_resp = requests.get(f"{BACKEND_URL}/api/history", timeout=15)
    if hist_resp.status_code == 200:
        eval_data = hist_resp.json().get("evaluation_history", [])
        if eval_data:
            df_hist = pd.DataFrame(eval_data)
            df_hist["Date"] = pd.to_datetime(df_hist["evaluated_at"]).dt.strftime("%d/%m/%Y %H:%M")
            fig = px.line(df_hist, x="Date", y="final_total", title="Évolution de la richesse totale ($)", markers=True)
            fig.update_traces(line_color="#00CC96")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Aucune évaluation enregistrée pour le moment.")
except requests.exceptions.ConnectionError:
    st.caption(f"Backend non démarré sur `{BACKEND_URL}` — historique indisponible.")
except Exception as exc:
    st.error(f"Erreur de lecture de l'historique : {exc}")
