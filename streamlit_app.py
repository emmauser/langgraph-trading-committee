# streamlit_app.py
"""Streamlit front‑end for the ULTIMATE Trading System.
All emojis have been replaced by ASCII tags (e.g. [OK], [ERR]) to avoid Windows encoding issues.
The heavy‑lifting logic (analysis, supervisor LLM, etc.) lives in run.py and is imported here.
"""

import os
import time
import re
import streamlit as st
from dotenv import load_dotenv
from Supabase.supabase_integration import TradingDatabase
from run import (
    calculate_portfolio_worth,
    export_prediction_csv,
    generate_recommendations,
    extract_signals_from_results,
    display_results,
    get_current_prices,
    analyze_ticker,
)

# ----------------------------------------------------------------------
# Helper parsers (same as CLI version, but without print statements)
# ----------------------------------------------------------------------
def parse_holdings(text: str) -> dict:
    holdings = {}
    if text:
        try:
            for item in text.split(","):
                if ":" in item:
                    ticker, qty = item.split(":")
                    holdings[ticker.upper().strip()] = float(qty.strip())
        except Exception:
            st.warning("Format de holdings invalide – aucune holding n’est prise en compte.")
    return holdings


def parse_watchlist(text: str) -> list:
    if not text:
        return []
    return [t.upper().strip() for t in text.split(",") if t.strip()]

# ----------------------------------------------------------------------
# Page layout
# ----------------------------------------------------------------------
st.set_page_config(page_title="ULTIMATE Trading System", layout="wide")
st.title("[START] ULTIMATE Trading System – Interface Streamlit")
st.markdown(
    """
**Objectif** : saisir vos paramètres (wallet, cash, holdings, watchlist, horizon…) et obtenir les recommandations d’investissement.

Tous les emojis du code original ont été remplacés par des libellés `[OK]`, `[ERR]`, `[INFO]` … pour garantir la compatibilité Windows.
"""
)

# ------------------------------------------------------------------
# Sidebar – parameters
# ------------------------------------------------------------------
st.sidebar.header("Paramètres de la session")
wallet_name = st.sidebar.text_input("Nom du wallet", value="default")
cash_input = st.sidebar.number_input("Cash disponible ($)", min_value=0.0, value=0.0, step=100.0)
holdings_input = st.sidebar.text_area(
    "Holdings actuels (exemple : AAPL:10,MSFT:5)",
    placeholder="AAPL:10,MSFT:5",
)
watchlist_input = st.sidebar.text_area(
    "Watchlist (exemple : GOOGL,TSLA,NVDA)",
    placeholder="GOOGL,TSLA,NVDA",
)
horizon = st.sidebar.number_input("Horizon d’analyse (jours)", min_value=1, max_value=30, value=5, step=1)
max_per_trade = st.sidebar.number_input(
    "Montant max par trade ($) – 0 = illimité",
    min_value=0.0,
    value=0.0,
    step=100.0,
)
run_button = st.sidebar.button("Lancer l’analyse")

# ------------------------------------------------------------------
# Main execution when button is pressed
# ------------------------------------------------------------------
if run_button:
    # Load env & Supabase (optional)
    load_dotenv()
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_KEY")
    db = None
    if supabase_url and supabase_key:
        try:
            db = TradingDatabase(supabase_url, supabase_key)
            st.success("[OK] Connected to Supabase database")
        except Exception as e:
            st.error(f"[ERR] Failed to connect to Supabase: {e}")

    # Build wallet dictionary from UI values
    wallet = {
        "id": None,
        "name": wallet_name,
        "cash": cash_input,
        "holdings": parse_holdings(holdings_input),
    }

    # ----------------------------------------------------------------
    # 1️⃣  Get current prices for all tickers
    # ----------------------------------------------------------------
    tickers = list(wallet["holdings"].keys()) + parse_watchlist(watchlist_input)
    tickers = list(set(tickers))
    if not tickers:
        st.warning("Aucun ticker fourni – rien à analyser.")
    else:
        prices = get_current_prices(tickers)

        # ----------------------------------------------------------------
        # 2️⃣ Analyse each ticker via the existing analyze_ticker function
        # ----------------------------------------------------------------
        all_results = {}
        for ticker in tickers:
            all_results[ticker] = analyze_ticker(ticker, horizon)

        # ----------------------------------------------------------------
        # 3️⃣ Extract signals (Supervisor LLM)
        # ----------------------------------------------------------------
        signals = extract_signals_from_results(all_results)

        # ----------------------------------------------------------------
        # 4️⃣ Generate recommendations
        # ----------------------------------------------------------------
        recommendations = generate_recommendations(
            signals,
            wallet["holdings"],
            wallet["cash"],
            parse_watchlist(watchlist_input),
            prices,
            max_per_trade=max_per_trade,
        )

        # ----------------------------------------------------------------
        # 5️⃣ Generate LLM Summary for Bilan de Richesse
        # ----------------------------------------------------------------
        st.info("Génération du Bilan de Richesse IA en cours (cela peut prendre quelques secondes)...")
        from Models.Supervisor import generate_llm_summary
        watchlist_parsed = parse_watchlist(watchlist_input)
        try:
            pdf_data = generate_llm_summary(
                wallet["cash"], 
                wallet["holdings"], 
                watchlist_parsed, 
                recommendations, 
                prices
            )
        except Exception as e:
            st.error(f"Erreur lors de la génération du résumé LLM: {e}")
            pdf_data = {}

        # ----------------------------------------------------------------
        # 6️⃣ Show UI
        # ----------------------------------------------------------------
        st.header("BILAN DE RICHESSE IA")

        # 1. ÉTAT DE LA RICHESSE ACTUELLE
        st.subheader("1. ÉTAT DE LA RICHESSE ACTUELLE")
        worth = calculate_portfolio_worth(wallet["holdings"], wallet["cash"], prices)
        
        current_holdings_list = []
        for t, q in wallet["holdings"].items():
            p = prices.get(t, 0)
            current_holdings_list.append({"Ticker": t, "Qte": q, "Prix ($)": f"{p:.2f}", "Valeur ($)": f"{(p*q):.2f}"})
        
        if current_holdings_list:
            st.table(current_holdings_list)
        st.write(f"**CASH DISPONIBLE :** ${wallet['cash']:,.2f}")
        st.write(f"**RICHESSE TOTALE INITIALE :** ${worth['total_worth']:,.2f}")

        # 2. ANALYSE DU PORTEFEUILLE ACTUEL
        st.subheader("2. ANALYSE DU PORTEFEUILLE ACTUEL")
        st.write(pdf_data.get("portfolio_health", "Aucune analyse disponible."))
        holdings_decisions = pdf_data.get("holdings_decisions", [])
        if holdings_decisions:
            st.table(holdings_decisions)
        else:
            st.write("Aucun actif dans le portefeuille principal.")

        # 3. OPPORTUNITÉS DE LA WATCHLIST
        st.subheader("3. OPPORTUNITÉS DE LA WATCHLIST")
        st.write(pdf_data.get("watchlist_analysis", "Aucune analyse disponible."))
        watchlist_decisions = pdf_data.get("watchlist_decisions", [])
        if watchlist_decisions:
            st.table(watchlist_decisions)
        else:
            st.write("Aucun actif dans la watchlist.")

        # 4. SYNTHÈSE AVANT / APRES EXECUTION
        st.subheader("4. SYNTHÈSE AVANT / APRES EXECUTION")
        
        cash_apres = wallet["cash"]
        all_decisions = holdings_decisions + watchlist_decisions
        for d in all_decisions:
            action = str(d.get("action", "")).upper()
            qty = float(d.get("quantity", 0))
            price = float(d.get("price", 0))
            if "ACHET" in action or "BUY" in action:
                cash_apres -= qty * price
            elif "VEND" in action or "SELL" in action:
                cash_apres += qty * price

        richesse_apres = worth['total_worth'] # Delta calculé globalement
        delta_cash = cash_apres - wallet["cash"]
        
        synth_data = [
            {"Indicateur": "Total Richesse ($)", "Avant Execution": f"{worth['total_worth']:.2f}", "Apres Execution": f"{richesse_apres:.2f}", "Delta": f"{0:.2f}"},
            {"Indicateur": "Cash Disponible ($)", "Avant Execution": f"{wallet['cash']:.2f}", "Apres Execution": f"{cash_apres:.2f}", "Delta": f"{delta_cash:+.2f}"}
        ]
        st.table(synth_data)

        # ----------------------------------------------------------------
        # 7️⃣ Export CSV button
        # ----------------------------------------------------------------
        if st.button("Exporter CSV"):
            csv_path = export_prediction_csv(
                recommendations,
                wallet["holdings"],
                prices,
                wallet["cash"],
                max_per_trade,
                signals,
                wallet_name,
            )
            st.success(f"[OK] CSV exporté → {csv_path}")
else:
    st.info("Configurez les paramètres dans la barre latérale puis cliquez **Lancer l’analyse**.")
