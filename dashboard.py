# dashboard.py
import streamlit as st
import pandas as pd
import os
import json
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
import yfinance as yf
import plotly.express as px

from Supabase.supabase_integration import TradingDatabase

st.set_page_config(page_title="Dashboard Trading IA", layout="wide", page_icon="📈")

@st.cache_data(ttl=3600)
def get_prices(ticker, date_str):
    try:
        session_date = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        start_date = session_date.strftime('%Y-%m-%d')
        end_date = (session_date + timedelta(days=3)).strftime('%Y-%m-%d')
        hist = yf.Ticker(ticker).history(start=start_date, end=end_date)
        h_price = hist['Close'].iloc[0] if not hist.empty else 0.0
        c_data = yf.Ticker(ticker).history(period="1d")
        c_price = c_data['Close'].iloc[-1] if not c_data.empty else 0.0
        return h_price, c_price
    except: return 0.0, 0.0

def safe_json_load(data):
    if isinstance(data, str):
        try: return json.loads(data)
        except: return {}
    return data or {}

load_dotenv()
db = TradingDatabase(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))

st.title("📈 Tableau de Bord : Forward Testing IA")
st.markdown("Suivi historique des performances et détails de la dernière session de trading.")

# --- PARTIE 1 : LA COURBE HISTORIQUE ---
st.header("1. Évolution du Capital")
try:
    history_res = db.supabase.table("evaluation_history").select("*").order("evaluated_at").execute()
    if history_res.data:
        df_hist = pd.DataFrame(history_res.data)
        df_hist['Date'] = pd.to_datetime(df_hist['evaluated_at']).dt.strftime('%d/%m/%Y %H:%M')
        
        fig = px.line(df_hist, x='Date', y='final_total', title='Évolution de la richesse totale ($)', markers=True)
        fig.update_traces(line_color='#00CC96')
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("La courbe apparaîtra ici une fois la première évaluation sauvegardée par le système.")
except Exception as e:
    st.error(f"Erreur de lecture de l'historique : {e}")

st.divider()

# --- PARTIE 2 : DÉTAIL DE LA VEILLE (Les 4 Tableaux) ---
st.header("2. Analyse de la dernière session (Veille)")

sessions = db.get_recent_sessions(limit=100)
today_utc = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
target_session = next((s for s in sessions if datetime.fromisoformat(s['created_at'].replace('Z', '+00:00')) < today_utc), None)

if not target_session:
    st.warning("⚠️ Aucune session de la veille trouvée.")
    st.stop()

created_at = target_session['created_at']
session_date = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
initial_cash = float(target_session.get('portfolio_amount', 0))
holdings = safe_json_load(target_session.get('holdings', {}))
watchlist = safe_json_load(target_session.get('watchlist', []))
decisions = safe_json_load(target_session.get('supervisor_decisions', {}))

all_tickers = set(list(holdings.keys()) + watchlist)

with st.spinner('Téléchargement des données de marché en cours...'):
    prices_ref, prices_now = {}, {}
    for ticker in all_tickers:
        p_ref, p_now = get_prices(ticker, created_at)
        prices_ref[ticker] = p_ref
        prices_now[ticker] = p_now

initial_holdings_value = sum(qty * prices_ref[t] for t, qty in holdings.items())
initial_total = initial_cash + initial_holdings_value

simulated_cash = initial_cash
simulated_holdings = {}
for t, qty in holdings.items():
    action = decisions.get(t, {}).get('action', 'HOLD').upper()
    if "SELL" in action or "VEND" in action:
        simulated_cash += (qty * prices_ref[t])
        simulated_holdings[t] = 0.0
    else: simulated_holdings[t] = qty

for t in watchlist:
    dec = decisions.get(t, {})
    action = dec.get('action', 'WATCH').upper()
    rec_qty = float(dec.get('quantity', 0))
    if ("BUY" in action or "ACHET" in action) and rec_qty > 0:
        simulated_cash -= (rec_qty * prices_ref[t])
        simulated_holdings[t] = rec_qty

current_holdings_value = sum(qty * prices_now[t] for t, qty in simulated_holdings.items() if qty > 0)
final_total = simulated_cash + current_holdings_value
delta_total = final_total - initial_total
pct_total = (delta_total / initial_total) * 100 if initial_total > 0 else 0

col1, col2, col3 = st.columns(3)
col1.metric("Capital Initial (J-1)", f"${initial_total:,.2f}")
col2.metric("Capital Actuel (J)", f"${final_total:,.2f}", f"{delta_total:+.2f}$ ({pct_total:+.2f}%)")
col3.metric("Cash Réalloué IA", f"${simulated_cash:,.2f}")

st.write("")
col_gauche, col_droite = st.columns(2)

with col_gauche:
    st.markdown("### 📁 Tableau 1 : État Initial")
    st.dataframe(pd.DataFrame([{"Actif": t, "Qte": q, "Prix ($)": round(prices_ref[t], 2), "Valeur ($)": round(q * prices_ref[t], 2)} for t, q in holdings.items()]), use_container_width=True, hide_index=True)

    st.markdown("### 👀 Tableau 3 : Watchlist")
    st.dataframe(pd.DataFrame([{"Actif": t, "Action LLM": decisions.get(t, {}).get('action', 'WATCH'), "Prix ($)": round(prices_ref[t], 2), "Qte Réc.": float(decisions.get(t, {}).get('quantity', 0))} for t in watchlist]), use_container_width=True, hide_index=True)

with col_droite:
    st.markdown("### 🤖 Tableau 2 : Réallocation LLM")
    st.dataframe(pd.DataFrame([{"Actif": t, "Nouv. Qte": q, "Prix ($)": round(prices_ref[t], 2), "Valeur ($)": round(q * prices_ref[t], 2)} for t, q in simulated_holdings.items()]), use_container_width=True, hide_index=True)

    st.markdown("### ⚖️ Tableau 4 : Évaluation")
    st.dataframe(pd.DataFrame([{"Actif": t, "Qte": q, "Prix Actuel ($)": round(prices_now[t], 2), "PnL ($)": round((q * prices_now[t]) - (q * prices_ref[t]), 2)} for t, q in simulated_holdings.items() if q > 0]), use_container_width=True, hide_index=True)