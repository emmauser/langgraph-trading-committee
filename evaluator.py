# evaluator.py
#!/usr/bin/env python3
"""
FORWARD TESTING ENGINE - Évaluateur de Rentabilité Automatisé
Évalue la session de la veille et sauvegarde l'historique dans Supabase.
"""

import os
import json
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
import yfinance as yf

from Supabase.supabase_integration import TradingDatabase

GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
CYAN = '\033[96m'
RESET = '\033[0m'

def get_prices(ticker, date_str):
    try:
        session_date = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        start_date = session_date.strftime('%Y-%m-%d')
        end_date = (session_date + timedelta(days=3)).strftime('%Y-%m-%d')
        
        hist = yf.Ticker(ticker).history(start=start_date, end=end_date)
        historical_price = hist['Close'].iloc[0] if not hist.empty else 0.0

        current_data = yf.Ticker(ticker).history(period="1d")
        current_price = current_data['Close'].iloc[-1] if not current_data.empty else 0.0
        return historical_price, current_price
    except Exception:
        return 0.0, 0.0

def safe_json_load(data):
    if isinstance(data, str):
        try: return json.loads(data)
        except: return {}
    return data or {}

def format_row(cols, widths):
    return " | ".join(f"{str(item):<{widths[i]}}" for i, item in enumerate(cols))

def evaluate_portfolio():
    load_dotenv()
    db = TradingDatabase(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))
    
    print(f"\n{CYAN}================================================================================{RESET}")
    print(f"{CYAN}⚖️  MOTEUR D'ÉVALUATION DE PORTEFEUILLE (FORWARD TESTING){RESET}")
    print(f"{CYAN}================================================================================{RESET}\n")

    sessions = db.get_recent_sessions(limit=100)
    if not sessions:
        print("Aucune session trouvée dans Supabase.")
        return

    today_utc = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    target_session = next((s for s in sessions if datetime.fromisoformat(s['created_at'].replace('Z', '+00:00')) < today_utc), None)

    if not target_session:
        print(f"{YELLOW}⚠️ Aucune session de la veille trouvée. Reviens demain !{RESET}")
        return

    created_at = target_session['created_at']
    session_date = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
    
    initial_cash = float(target_session.get('portfolio_amount', 0))
    holdings = safe_json_load(target_session.get('holdings', {}))
    watchlist = safe_json_load(target_session.get('watchlist', []))
    decisions = safe_json_load(target_session.get('supervisor_decisions', {}))

    all_tickers = set(list(holdings.keys()) + watchlist)
    prices_ref = {}
    prices_now = {}
    
    print(f"🔄 Téléchargement des prix pour {len(all_tickers)} actifs...\n")
    for ticker in all_tickers:
        p_ref, p_now = get_prices(ticker, created_at)
        prices_ref[ticker] = p_ref
        prices_now[ticker] = p_now

    initial_holdings_value = sum(qty * prices_ref[t] for t, qty in holdings.items())
    initial_total = initial_cash + initial_holdings_value

    simulated_cash = initial_cash
    simulated_holdings = {}
    
    for ticker, qty in holdings.items():
        action = decisions.get(ticker, {}).get('action', 'HOLD').upper()
        if "SELL" in action or "VEND" in action:
            simulated_cash += (qty * prices_ref[ticker])
            simulated_holdings[ticker] = 0.0
        else:
            simulated_holdings[ticker] = qty

    for ticker in watchlist:
        dec = decisions.get(ticker, {})
        action = dec.get('action', 'WATCH').upper()
        rec_qty = float(dec.get('quantity', 0))
        if ("BUY" in action or "ACHET" in action) and rec_qty > 0:
            simulated_cash -= (rec_qty * prices_ref[ticker])
            simulated_holdings[ticker] = rec_qty

    current_holdings_value = 0.0
    active_positions = 0
    winning_positions = 0

    for ticker, qty in simulated_holdings.items():
        if qty > 0:
            active_positions += 1
            current_val = qty * prices_now[ticker]
            ref_val = qty * prices_ref[ticker]
            current_holdings_value += current_val
            if (current_val - ref_val) > 0:
                winning_positions += 1

    final_total = simulated_cash + current_holdings_value
    delta_total = final_total - initial_total
    pct_total = (delta_total / initial_total) * 100 if initial_total > 0 else 0

    print(f"{YELLOW}TABLEAU RÉCAPITULATIF{RESET}")
    print("-" * 80)
    print(f"Capital Initial (J-1) : ${initial_total:,.2f}")
    print(f"Capital Actuel (J)    : ${final_total:,.2f}")
    
    perf_color = GREEN if delta_total > 0 else RED if delta_total < 0 else YELLOW
    print(f"PERFORMANCE           : {perf_color}{delta_total:+.2f}$ ({pct_total:+.2f}%){RESET}")
    print("-" * 80)

    # --- SAUVEGARDE EN BASE DE DONNÉES ---
    print(f"\n💾 Sauvegarde de l'évaluation dans l'historique Supabase...")
    try:
        winrate = (winning_positions / active_positions * 100) if active_positions > 0 else 0.0
        eval_data = {
            "session_id": target_session['id'],
            "initial_total": float(initial_total),
            "final_total": float(final_total),
            "delta_value": float(delta_total),
            "delta_pct": float(pct_total),
            "winrate": float(winrate)
        }
        db.supabase.table("evaluation_history").insert(eval_data).execute()
        print(f"{GREEN}✅ Évaluation sauvegardée avec succès !{RESET}\n")
    except Exception as e:
        print(f"{RED}❌ Erreur lors de la sauvegarde : {e}{RESET}\n")

if __name__ == "__main__":
    evaluate_portfolio()