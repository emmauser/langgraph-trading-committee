# evaluator.py
#!/usr/bin/env python3
"""
FORWARD TESTING ENGINE - Évaluateur de Rentabilité Complet (4 Tableaux)
Simule l'exécution des recommandations du LLM de la veille et évalue la rentabilité actuelle.
"""

import os
import json
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
import yfinance as yf

from Supabase.supabase_integration import TradingDatabase

# Couleurs pour le terminal
GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
CYAN = '\033[96m'
RESET = '\033[0m'

def get_prices(ticker, date_str):
    """Récupère le prix à la date de référence (J) et le prix actuel (J+1 ou plus)."""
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
    """Sécurise le parsing des données JSON venant de Supabase."""
    if isinstance(data, str):
        try: return json.loads(data)
        except: return {}
    return data or {}

def format_row(cols, widths):
    """Formate une ligne de tableau avec des largeurs fixes."""
    return " | ".join(f"{str(item):<{widths[i]}}" for i, item in enumerate(cols))

def evaluate_portfolio():
    load_dotenv()
    db = TradingDatabase(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))
    
    print(f"\n{CYAN}================================================================================{RESET}")
    print(f"{CYAN}⚖️  MOTEUR D'ÉVALUATION DE PORTEFEUILLE (FORWARD TESTING){RESET}")
    print(f"{CYAN}================================================================================{RESET}\n")

    sessions = db.get_recent_sessions(limit=20)
    if not sessions:
        print("Aucune session trouvée.")
        return

    # Trouver la dernière session d'avant aujourd'hui
    today_utc = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    target_session = next((s for s in sessions if datetime.fromisoformat(s['created_at'].replace('Z', '+00:00')) < today_utc), None)

    if not target_session:
        print(f"{YELLOW}⚠️ Aucune session de la veille trouvée.{RESET}")
        return

    # --- EXTRACTION DES DONNÉES DE LA SESSION ---
    created_at = target_session['created_at']
    session_date = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
    date_str = session_date.strftime('%d/%m/%Y')
    
    initial_cash = float(target_session.get('portfolio_amount', 0))
    holdings = safe_json_load(target_session.get('holdings', {}))
    watchlist = safe_json_load(target_session.get('watchlist', []))
    decisions = safe_json_load(target_session.get('supervisor_decisions', {}))

    # Récupération de tous les prix nécessaires
    all_tickers = set(list(holdings.keys()) + watchlist)
    prices_ref = {}
    prices_now = {}
    
    print(f"🔄 Téléchargement des prix historiques et actuels pour {len(all_tickers)} actifs...\n")
    for ticker in all_tickers:
        p_ref, p_now = get_prices(ticker, created_at)
        prices_ref[ticker] = p_ref
        prices_now[ticker] = p_now

    # ====================================================================
    # TABLEAU 1 - ÉTAT INITIAL
    # ====================================================================
    print(f"{YELLOW}TABLEAU 1 - ÉTAT INITIAL DU PORTEFEUILLE (Date réf: {date_str}){RESET}")
    print("-" * 80)
    w = [10, 10, 15, 20]
    print(format_row(["Actif", "Qte", "Prix Réf ($)", "Valeur Totale ($)"], w))
    print("-" * 80)
    
    initial_holdings_value = 0.0
    for ticker, qty in holdings.items():
        val = qty * prices_ref[ticker]
        initial_holdings_value += val
        print(format_row([ticker, qty, f"{prices_ref[ticker]:.2f}", f"{val:.2f}"], w))
        
    initial_total = initial_cash + initial_holdings_value
    print("-" * 80)
    print(f"Cash Disponible : ${initial_cash:,.2f}")
    print(f"TOTAL GÉNÉRAL   : ${initial_total:,.2f}\n")

    # ====================================================================
    # TABLEAU 2 - PRÉDICTION / RECOMMANDATION LLM
    # ====================================================================
    print(f"{YELLOW}TABLEAU 2 - SIMULATION DES ORDRES DU LLM{RESET}")
    print("-" * 80)
    w2 = [10, 15, 12, 15, 20]
    print(format_row(["Actif", "Action LLM", "Qte Finale", "Prix Réf ($)", "Valeur Estimée ($)"], w2))
    print("-" * 80)

    simulated_cash = initial_cash
    simulated_holdings = {}
    
    # Traitement Holdings
    for ticker, qty in holdings.items():
        dec = decisions.get(ticker, {})
        action = dec.get('action', 'HOLD').upper()
        
        if "SELL" in action or "VEND" in action:
            simulated_cash += (qty * prices_ref[ticker])
            final_qty = 0.0
            act_fr = "VENDRE"
        else:
            final_qty = qty # On suppose qu'on garde
            act_fr = "CONSERVER"
            
        simulated_holdings[ticker] = final_qty
        val = final_qty * prices_ref[ticker]
        print(format_row([ticker, act_fr, final_qty, f"{prices_ref[ticker]:.2f}", f"{val:.2f}"], w2))

    # Traitement Watchlist (Achats)
    for ticker in watchlist:
        dec = decisions.get(ticker, {})
        action = dec.get('action', 'WATCH').upper()
        rec_qty = float(dec.get('quantity', 0))
        
        if ("BUY" in action or "ACHET" in action) and rec_qty > 0:
            cost = rec_qty * prices_ref[ticker]
            simulated_cash -= cost
            simulated_holdings[ticker] = rec_qty
            print(format_row([ticker, "ACHETER", rec_qty, f"{prices_ref[ticker]:.2f}", f"{cost:.2f}"], w2))

    sim_holdings_value = sum(qty * prices_ref[t] for t, qty in simulated_holdings.items())
    sim_total = simulated_cash + sim_holdings_value
    
    print("-" * 80)
    print(f"Cash Réalloué   : ${simulated_cash:,.2f}")
    print(f"TOTAL ESTIMÉ    : ${sim_total:,.2f} (Équilibre mathématique conservé)\n")

    # ====================================================================
    # TABLEAU 3 - WATCHLIST
    # ====================================================================
    print(f"{YELLOW}TABLEAU 3 - FOCUS WATCHLIST (À la date de référence){RESET}")
    print("-" * 80)
    w3 = [10, 15, 15, 18, 15]
    print(format_row(["Actif", "Action LLM", "Prix Réf ($)", "Cash Alloué ($)", "Qte Théorique"], w3))
    print("-" * 80)
    
    for ticker in watchlist:
        dec = decisions.get(ticker, {})
        action = dec.get('action', 'WATCH').upper()
        act_fr = "ACHETER" if "BUY" in action or "ACHET" in action else "OBSERVER"
        rec_qty = float(dec.get('quantity', 0))
        cost = rec_qty * prices_ref[ticker] if act_fr == "ACHETER" else 0.0
        
        print(format_row([ticker, act_fr, f"{prices_ref[ticker]:.2f}", f"{cost:.2f}", rec_qty], w3))
    print("\n")

    # ====================================================================
    # TABLEAU 4 - ÉVALUATION DE LA DÉCISION (LE JUGEMENT)
    # ====================================================================
    print(f"{YELLOW}TABLEAU 4 - ÉVALUATION AU PRIX ACTUEL (Aujourd'hui){RESET}")
    print("-" * 80)
    w4 = [10, 12, 18, 20, 15]
    print(format_row(["Actif", "Qte Finale", "Prix Actuel ($)", "Valeur Actuelle ($)", "PnL Actif ($)"], w4))
    print("-" * 80)

    current_holdings_value = 0.0
    for ticker, qty in simulated_holdings.items():
        if qty > 0:
            current_val = qty * prices_now[ticker]
            ref_val = qty * prices_ref[ticker]
            pnl = current_val - ref_val
            current_holdings_value += current_val
            
            pnl_color = GREEN if pnl > 0 else RED if pnl < 0 else RESET
            print(format_row([ticker, qty, f"{prices_now[ticker]:.2f}", f"{current_val:.2f}", f"{pnl_color}{pnl:+.2f}{RESET}"], w4))

    final_total = simulated_cash + current_holdings_value
    delta_total = final_total - initial_total
    pct_total = (delta_total / initial_total) * 100 if initial_total > 0 else 0

    print("-" * 80)
    print(f"Cash Restant    : ${simulated_cash:,.2f}")
    print(f"NOUVEAU TOTAL   : ${final_total:,.2f}\n")

    # --- CONCLUSION ---
    print(f"{CYAN}================================================================================{RESET}")
    print(f"COMPARAISON         : ${final_total:,.2f} (Aujourd'hui) vs ${initial_total:,.2f} (Initial)")
    
    perf_color = GREEN if delta_total > 0 else RED if delta_total < 0 else YELLOW
    status = "GAIN" if delta_total > 0 else "PERTE" if delta_total < 0 else "AUCUN CHANGEMENT"
    
    print(f"PERFORMANCE GLOBALE : {perf_color}{delta_total:+.2f}$ ({pct_total:+.2f}%) [{status}]{RESET}")
    
    print("CONCLUSION          : ", end="")
    if delta_total > 0:
        print(f"{GREEN}La stratégie du LLM s'est avérée RENTABLE. Les recommandations ont généré de la valeur.{RESET}")
    elif delta_total < 0:
        print(f"{RED}La stratégie du LLM s'est avérée DÉFICITAIRE. Le marché a invalidé les prédictions.{RESET}")
    else:
        print(f"{YELLOW}Statut quo. La stratégie n'a pas impacté la richesse globale.{RESET}")
    print(f"{CYAN}================================================================================{RESET}\n")

if __name__ == "__main__":
    evaluate_portfolio()