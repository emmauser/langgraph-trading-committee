# run.py
#!/usr/bin/env python3
"""
ULTIMATE TRADING SYSTEM - Professional Version with Supabase Integration
Features: Complete tracking of all data sources, analyses, recommendations AND Dual-Section PDF Generation
"""

import csv
from datetime import datetime
import time
import re
import json
import warnings
import os
from dotenv import load_dotenv

warnings.filterwarnings("ignore", category=UserWarning)

# Load environment variables
load_dotenv()

# Import Supabase integration
from Supabase.supabase_integration import TradingDatabase
from Config.settings import PERPLEXITY_API_KEY

db = None

def get_wallet_choice():
    print("\nEnter the name of the wallet you want to use:")
    wallet_name = input("Wallet Name: ").strip()
    if not wallet_name:
        wallet_name = "default"
    return wallet_name


# --- 0. DEBUG MODES ---
def get_debug_modes():
    print("\nDo you want to enable debug modes? (y/N)")
    inp = input("Debug Mode: ").strip().lower()
    if inp == "y":
        print("- Do you want to use the News Expert? (y/n)")
        inp = input("News Expert: ").strip().lower()
        if inp == "y":
            news_expert = False
        else:
            news_expert = True
        print("- Do you want to use the Market Expert? (y/n)")
        inp = input("Market Expert: ").strip().lower()
        if inp == "y":
            market_expert = False
        else:
            market_expert = True
        print("- Do you want to use the Fundamental Expert? (y/n)")
        inp = input("Fundamental Expert: ").strip().lower()
        if inp == "y":
            fundamental_expert = False
        else:
            fundamental_expert = True
        print("- Do you want to use the Alpha Expert? (y/n)")
        inp = input("Alpha Expert: ").strip().lower()
        if inp == "y":
            alpha_expert = False
        else:
            alpha_expert = True
        return [news_expert, market_expert, fundamental_expert, alpha_expert]
    else:
        return [False, False, False, False]


# --- 1. SETUP & INPUTS ---
def get_holdings():
    print("\nEnter your current holdings (format: TICKER:QTY,TICKER:QTY)")
    print("Example: AAPL:10,MSFT:5")
    print("Press Enter if no holdings")
    holdings_input = input("Holdings: ").strip()
    holdings = {}
    if holdings_input:
        try:
            for item in holdings_input.split(","):
                if ":" in item:
                    ticker, qty = item.split(":")
                    holdings[ticker.upper().strip()] = float(qty.strip())
        except:
            print("Invalid format, using empty holdings")
    return holdings


def get_cash():
    print(f"\nEnter available cash ($): ")
    try:
        return float(input().strip() or 0.0)
    except:
        return 0.0


def get_buy_limit():
    print("\nEnter your buy limit")
    print("This is the maximum quantity that will be use from the available cash for buying stuff")
    print("Press Enter if no buy limit")
    try:
        return float(input("Buy Limit: ").strip() or 0.0)
    except:
        return 0.0


def get_watchlist():
    print("\nEnter stocks you're interested in (comma separated)")
    print("Example: GOOGL,TSLA,NVDA")
    inp = input("Watchlist: ").strip()
    return [t.upper().strip() for t in inp.split(",")] if inp else []


def get_horizon():
    print("\nAnalysis horizon in days (default 5): ")
    try:
        return int(input().strip() or 5)
    except:
        return 5


def get_current_prices(tickers):
    print("\n📊 Getting current prices...")
    prices = {}
    import yfinance as yf

    for ticker in tickers:
        try:
            hist = yf.Ticker(ticker).history(period="5d")
            if not hist.empty:
                price = hist["Close"].iloc[-1]
                prices[ticker] = price
                print(f"   📊 {ticker}: ${price:.2f}")
            else:
                prices[ticker] = 0.0
                print(f"   ⚠️ {ticker}: Price unavailable")
        except Exception as e:
            prices[ticker] = 0.0
            print(f"   ❌ {ticker}: Error - {str(e)}")
    return prices


# --- 2. ANALYSIS ENGINE WITH SUPABASE LOGGING ---
def analyze_ticker(
    ticker, horizon, session_id=None, unused_experts=[False, False, False, False]
):
    print(f"\n🔍 Analyzing {ticker}...")
    results = {}
    expert_predictions = {}

    if not unused_experts[0]:
        try:
            print("   📰 Getting news...")
            from Experts.News_Expert import get_news_analysis

            news_result = str(get_news_analysis([ticker], horizon))
            results["news"] = news_result
            parsed = parse_expert_output(news_result, ticker)
            if parsed:
                expert_predictions["news"] = parsed
        except Exception as e:
            results["news"] = f"Error: {e}"

    if not unused_experts[1]:
        try:
            print("   📈 Getting market data...")
            from Experts.Market_Expert import get_market_analysis

            market_result = str(get_market_analysis([ticker], horizon))
            results["market"] = market_result
            parsed = parse_expert_output(market_result, ticker)
            if parsed:
                expert_predictions["market"] = parsed
        except Exception as e:
            results["market"] = f"Error: {e}"

    if not unused_experts[2]:
        try:
            print("   💰 Getting fundamentals...")
            from Experts.Fundemental_Expert import get_fundamental_analysis

            fund_result = str(get_fundamental_analysis([ticker], horizon))
            results["fundamental"] = fund_result
            parsed = parse_expert_output(fund_result, ticker)
            if parsed:
                expert_predictions["fundamental"] = parsed
        except Exception as e:
            results["fundamental"] = f"Error: {e}"

    if not unused_experts[3]:
        try:
            print("   🧠 Getting enhanced alpha...")
            from Experts.Alpha_Expert import get_alpha_analysis

            alpha_result = str(get_alpha_analysis([ticker], horizon))
            results["alpha_enhanced"] = alpha_result
            parsed = parse_expert_output(alpha_result, ticker)
            if parsed:
                expert_predictions["alpha"] = parsed
        except Exception as e:
            results["alpha_enhanced"] = f"Error: {e}"

    print(f"   ✅ {ticker} analysis complete")
    results["expert_predictions"] = expert_predictions
    return results


def parse_expert_output(text, ticker):
    try:
        direction = "flat"
        confidence = 0.5

        text_lower = text.lower() if text else ""

        pred_patterns = [
            r"prediction:\s*\[?(rise|fall|neutral|bullish|bearish|up|down|flat)\]?",
            r"overall bias:\s*\[?(bullish|bearish|neutral)\]?",
            r"sentiment:\s*\[?(bullish|bearish|neutral)\]?",
            r"recommendation:\s*\[?(buy|sell|hold|bullish|bearish|neutral)\]?",
        ]

        for pattern in pred_patterns:
            pred_match = re.search(pattern, text_lower)
            if pred_match:
                pred_raw = pred_match.group(1).lower()
                direction_map = {
                    "rise": "up",
                    "bullish": "up",
                    "up": "up",
                    "buy": "up",
                    "fall": "down",
                    "bearish": "down",
                    "down": "down",
                    "sell": "down",
                    "neutral": "flat",
                    "flat": "flat",
                    "hold": "flat",
                }
                direction = direction_map.get(pred_raw, "flat")
                break

        conf_patterns = [
            r"confidence:\s*\[?(\d+(?:\.\d+)?)\s*%?\]?",
            r"confidence level:\s*\[?(\d+(?:\.\d+)?)\s*%?\]?",
            r"conf:\s*\[?(\d+(?:\.\d+)?)\s*%?\]?",
        ]

        for pattern in conf_patterns:
            conf_match = re.search(pattern, text_lower)
            if conf_match:
                confidence = float(conf_match.group(1))
                if confidence > 1:
                    confidence = confidence / 100.0
                break

        confidence = max(0.2, min(1.0, confidence))

        return {"direction": direction, "confidence": confidence}
    except Exception as e:
        return {"direction": "flat", "confidence": 0.5}


def extract_signals_from_results(expert_outputs, debug: bool = True):
    print("\n🧠 Extracting signals from expert outputs (Stacking Ensemble v2)...")

    from Utils.ensemble_weights import ensemble_weights

    signals = {}
    for ticker, predictions in expert_outputs.items():
        if debug:
            print(f"\n   === {ticker} Expert Inputs ===")
            for expert, data in predictions.items():
                conf = data.get("confidence", 0)
                if conf > 1:
                    conf = conf / 100.0
                print(
                    f"      {expert:15}: dir={data.get('direction'):5}, conf={conf:.2f}"
                )

        result = ensemble_weights.stacking_ensemble(
            expert_outputs=predictions,
            ticker=ticker,
        )

        signals[ticker] = {
            "final_direction": result["final_direction"],
            "confidence": result["confidence"],
            "weighted_score": result["weighted_score"],
            "disagreement_score": result["disagreement_score"],
            "expert_weights": result["expert_weights"],
            "override_applied": result["override_applied"],
            "override_reason": result.get("override_reason"),
            "available_experts": result.get("available_experts", []),
        }

        print(
            f"   📊 {ticker}: {result['final_direction']:5} "
            f"(conf: {result['confidence']:5.1f}%, score: {result['weighted_score']:5.2f}, "
            f"disagree: {result['disagreement_score']:.2f})"
        )
        if result.get("override_applied"):
            print(f"      ⚠️ Override: {result.get('override_reason')}")

    return signals


def get_llm_reasoning(ticker, analysis_results):
    """Generates a 1-sentence summary of WHY the decision was made."""
    try:
        from perplexity import Perplexity

        client = Perplexity()

        context = ""
        for expert, text in analysis_results.items():
            match = re.search(r"Reasoning:(.*?)(Overall|Prediction)", text, re.DOTALL)
            if match:
                clean_text = match.group(1).strip().replace("\n", " ")[:250]
                context += f"{expert.upper()}: {clean_text} | "

        prompt = (
            f"Based on these expert snippets for {ticker}: [{context}]... "
            f"Provide a single, professional sentence explaining the trading recommendation. "
            f"Mention the key conflict or agreement. Max 20 words."
        )

        response = client.chat.completions.create(
            model="sonar", messages=[{"role": "user", "content": prompt}]
        )
        return response.choices[0].message.content.strip().replace('"', "")

    except Exception as e:
        return f"Consensus based on technical and fundamental alignment."


<<<<<<< run.py
def export_prediction_csv(
    recommendations, holdings, prices, cash, buy_limit, signals, wallet_name
):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # --- Calcul de la richesse AVANT ---
    portfolio_value_before = sum(holdings.get(t, 0) * prices.get(t, 0) for t in holdings)
    total_wealth_before = portfolio_value_before + cash

    # --- Simulation de la richesse APRÈS en appliquant les recommandations ---
    cash_after = cash
    holdings_after = dict(holdings)  # copie

    for rec in recommendations:
        ticker  = rec["ticker"]
        action  = rec["action"]
        qty     = rec.get("quantity", 0)
        price   = prices.get(ticker, 0)

        if action == "BUY":
            cost = qty * price
            cash_after -= cost
            holdings_after[ticker] = holdings_after.get(ticker, 0) + qty

        elif action == "SELL":
            revenue = qty * price
            cash_after += revenue
            holdings_after[ticker] = holdings_after.get(ticker, 0) - qty
            if holdings_after[ticker] <= 0:
                del holdings_after[ticker]

    portfolio_value_after = sum(holdings_after.get(t, 0) * prices.get(t, 0) for t in holdings_after)
    total_wealth_after = portfolio_value_after + cash_after

    # --- Construction des lignes CSV ---
    rows = []

    # Ligne de synthèse globale
    rows.append({
        "timestamp":             now,
        "type":                  "SUMMARY",
        "ticker":                "",
        "signal_direction":      "",
        "signal_confidence_%":   "",
        "action":                "",
        "qty_before":            "",
        "value_before_$":        "",
        "qty_after":             "",
        "value_after_$":         "",
        "cash_before_$":         round(cash, 2),
        "cash_after_$":          round(cash_after, 2),
        "portfolio_value_before_$": round(portfolio_value_before, 2),
        "portfolio_value_after_$":  round(portfolio_value_after, 2),
        "total_wealth_before_$": round(total_wealth_before, 2),
        "total_wealth_after_$":  round(total_wealth_after, 2),
        "buy_limit_$":           buy_limit if buy_limit is not None else "no limit",
    })

    # Une ligne par ticker
    all_tickers = list(set(list(holdings.keys()) + [r["ticker"] for r in recommendations]))
    for ticker in all_tickers:
        rec = next((r for r in recommendations if r["ticker"] == ticker), {})
        qty_before   = holdings.get(ticker, 0)
        val_before   = round(qty_before * prices.get(ticker, 0), 2)
        qty_after    = holdings_after.get(ticker, 0)
        val_after    = round(qty_after  * prices.get(ticker, 0), 2)
        sig          = signals.get(ticker, {})

        rows.append({
            "timestamp":             now,
            "type":                  "POSITION",
            "ticker":                ticker,
            "signal_direction":      sig.get("final_direction", ""),
            "signal_confidence_%":   round(sig.get("confidence", 0), 2),
            "action":                rec.get("action", ""),
            "qty_before":            qty_before,
            "value_before_$":        val_before,
            "qty_after":             qty_after,
            "value_after_$":         val_after,
            "cash_before_$":         "",
            "cash_after_$":          "",
            "portfolio_value_before_$": "",
            "portfolio_value_after_$":  "",
            "total_wealth_before_$": "",
            "total_wealth_after_$":  "",
            "buy_limit_$":           "",
        })

    # --- Écriture du CSV ---
    fieldnames = list(rows[0].keys())
    path = f"wallets/{wallet_name}/export_{now}.csv"
    file_exists = os.path.isfile(path)

    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()  # Header seulement à la première création
        writer.writerows(rows)

    print(f"✅ CSV exporté → {path}")
    return path



def generate_recommendations(signals, holdings, cash, watchlist, prices, buy_limit=0.0):
    """Generate recommendations with adjusted thresholds for more actionable signals"""
=======
def generate_recommendations(signals, holdings, cash, watchlist, prices, buy_limit=0.0):
>>>>>>> run.py
    print("\n🎯 Generating recommendations with adjusted thresholds...")
    recommendations = []
    # Tri des tickers par ordre de confiance pour priorisé le budget vers les tickers les plus confiants
    watchlist_sorted = sorted(watchlist, key=lambda t: signals.get(t, {}).get("confidence", 0), reverse=True)
    all_tickers = list(holdings.keys()) + watchlist_sorted


    BUY_THRESHOLD = 30
    SELL_THRESHOLD = 30

    # Budget disponible pour les achats
    # Si buy_limit est défini et > 0, on l'utilise comme plafond
    # Sinon, on utilise le cash total
    available_budget = buy_limit if buy_limit > 0 else cash

    for ticker in all_tickers:
        if ticker not in signals:
            continue
        data = signals[ticker]
        direction = data.get("final_direction", "flat")
        conf = data.get("confidence", 0.0)
        score = data.get("weighted_score", 0.0)
        disagreement = data.get("disagreement_score", 0.0)

        rec = {
            "ticker": ticker,
            "action": "HOLD",
            "direction": direction,
            "confidence": conf,
            "score": score,
            "disagreement": disagreement,
            "priority": "LOW",
            "reasoning": "Standard holding",
            "quantity": 0,
        }

        if ticker in holdings:
            rec["quantity"] = holdings[ticker]
            if direction == "down" and conf >= SELL_THRESHOLD:
                rec["action"], rec["priority"] = "SELL", "HIGH"
                rec["reasoning"] = f"SELL: negative momentum ({direction}) with confidence {conf:.1f}%"
            elif direction == "up" and conf >= BUY_THRESHOLD:
                rec["action"], rec["priority"] = "BUY", "HIGH"
                rec["reasoning"] = f"BUY: positive momentum ({direction}) with confidence {conf:.1f}%"
            else:
                rec["action"], rec["priority"] = "HOLD", "LOW"
                rec["reasoning"] = f"HOLD: {direction} direction, confidence {conf:.1f}%"

        elif ticker in watchlist:
            if direction == "down" and conf >= SELL_THRESHOLD:
                rec["action"], rec["priority"] = "NOT_BUY", "HIGH"
                rec["reasoning"] = f"NOT_BUY: negative momentum ({direction}) with confidence {conf:.1f}%"

            elif direction == "up" and conf >= BUY_THRESHOLD:
                if available_budget <= 0:
                    # Budget épuisé → on surveille sans acheter
                    rec["action"], rec["priority"] = "WATCH", "MEDIUM"
                    rec["reasoning"] = f"WATCH: budget buy_limit épuisé ({direction}, conf {conf:.1f}%)"
                else:
                    # Allocation par position : 30% du budget RESTANT, plafonné à 5000$
                    alloc = min(available_budget * 0.30, 5000)
                    price = prices.get(ticker, 1) or 1
                    qty   = round(alloc / price, 2)

                    if qty > 0:
                        rec["action"], rec["priority"] = "BUY", "HIGH"
                        rec["quantity"] = qty
                        rec["reasoning"] = f"BUY: positive momentum ({direction}) with confidence {conf:.1f}%"
                        available_budget -= alloc  # 🔑 On déduit du budget restant
                        print(f"      💸 Budget restant après {ticker}: ${available_budget:.2f}")
                    else:
                        rec["action"], rec["priority"] = "WATCH", "MEDIUM"
                        rec["reasoning"] = f"WATCH: prix trop élevé par rapport au budget restant"

            else:
                rec["action"], rec["priority"] = "WATCH", "MEDIUM"
                rec["reasoning"] = f"WATCH: {direction} direction, confidence {conf:.1f}%"

        print(
            f"   🎯 {ticker}: {rec['action']:10} | dir={direction:5} | conf={conf:5.1f}% | "
            f"score={score:5.2f} | disagree={disagreement:.2f}"
        )
        recommendations.append(rec)

    print(f"\n   📊 Budget total utilisé: ${(buy_limit - available_budget):.2f} / ${buy_limit:.2f}")
    return recommendations



def display_results(recommendations, portfolio_value, cash, count, start_time):
    elapsed = time.time() - start_time
    total_net = portfolio_value + cash
    print("\n" + "=" * 60)
    print("📊 ULTIMATE TRADING ANALYSIS RESULTS")
    print("=" * 60)
    print(f"💰 Net Worth: ${total_net:,.2f} (Cash: ${cash:,.2f})")
    print("-" * 40)
    for i, r in enumerate(recommendations, 1):
        conf_pct = r["confidence"]
        print(
            f"{i}. {r['action']} {r['ticker']} | Qty: {r['quantity']} | Conf: {conf_pct:.1f}%"
        )


# --- MAIN ---
if __name__ == "__main__":
    start_time = time.time()
    print("🌟 Starting ULTIMATE Trading System with Supabase Integration...")

    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_KEY = os.getenv("SUPABASE_KEY")

    if SUPABASE_URL and SUPABASE_KEY and TradingDatabase:
        try:
            db = TradingDatabase(SUPABASE_URL, SUPABASE_KEY)
            print("✅ Connected to Supabase database\n")
        except Exception as e:
            print(f"❌ Failed to connect to Supabase: {e}")

    wallet_name = get_wallet_choice()
    os.makedirs("wallets", exist_ok=True)
    os.makedirs(f"wallets/{wallet_name}", exist_ok=True) 
    unused_experts = [False, False, False, False]
    unused_experts = get_debug_modes()
    holdings = get_holdings()
    cash = get_cash()
    buy_limit = get_buy_limit()
    watchlist = get_watchlist()
    horizon = get_horizon()

    all_tickers = list(set(list(holdings.keys()) + watchlist))

    if all_tickers:
        prices = get_current_prices(all_tickers)
        session_id = "pending"
        expert_outputs = {}

        from Models.Supervisor import save_supervisor_session

        session_id = (
            save_supervisor_session(cash, holdings, watchlist, {}, {}) or "pending"
        )

        results = {}
        for t in all_tickers:
            result = analyze_ticker(t, horizon, session_id, unused_experts)
            results[t] = result
            expert_outputs[t] = result.get("expert_predictions", {})

        signals = extract_signals_from_results(expert_outputs)
        recs = generate_recommendations(signals, holdings, cash, watchlist, prices)

        csv_path = export_prediction_csv(
            recommendations=recs,
            holdings=holdings,
            prices=prices,
            cash=cash,
            buy_limit=0,
            signals=signals,
            wallet_name=wallet_name
        )

        curr_val = sum(holdings[t] * prices.get(t, 0) for t in holdings)
        display_results(recs, curr_val, cash, len(all_tickers), start_time)

        if session_id != "pending" and db:
            db.update_supervisor_session(
                session_id=session_id,
                expert_outputs=expert_outputs,
                supervisor_decisions={},
            )
            print(f"\n✅ Analysis saved to Supabase (Session ID: {session_id})")

        # =====================================================================
        # 📝 LE HOOK PDF (Sections séparées : Portefeuille vs Watchlist)
        # =====================================================================
        print("\n📄 Lancement du formatage PDF (Bilan Richesse Utilisateur)...")
        pdf_response = ""
        try:
            from Models.Supervisor import generate_user_report, client
            import json

            prompt_pdf = f"""
            En tant que Portfolio Manager, génère l'audit final de RICHESSE en FRANÇAIS.
            Tu dois SEPARER l'analyse des actifs du portefeuille de ceux de la watchlist.
            
            Cash : ${cash}
            Portefeuille (Quantités détenues) : {list(holdings.keys())}
            Watchlist (Actifs surveillés) : {watchlist}
            Recommandations calculées : {json.dumps(recs)}

            Tu DOIS retourner un JSON STRICT avec cette structure exacte, SANS AUCUN texte introductif :
            {{
                "portfolio_health": "Paragraphe sur l'état des actifs actuellement dans le portefeuille.",
                "holdings_decisions": [
                    {{
                        "ticker": "AAPL",
                        "price": 0.0,
                        "action": "ACHETER/VENDRE/CONSERVER",
                        "prediction_trend": "Rise/Fall/Neutral",
                        "quantity": 1.5
                    }}
                ],
                "watchlist_analysis": "Paragraphe sur les opportunités identifiées dans la watchlist.",
                "watchlist_decisions": [
                    {{
                        "ticker": "TSLA",
                        "price": 0.0,
                        "action": "ACHETER/OBSERVER",
                        "prediction_trend": "Rise/Fall/Neutral",
                        "quantity": 0
                    }}
                ]
            }}
            Note : 
            - Place les actifs de la liste 'Portefeuille' UNIQUEMENT dans 'holdings_decisions'.
            - Place les actifs de la liste 'Watchlist' UNIQUEMENT dans 'watchlist_decisions'.
            - Utilise les quantités fournies dans les 'Recommandations calculées'.
            """
            pdf_response = client.chat.completions.create(
                model="sonar", messages=[{"role": "user", "content": prompt_pdf}]
            )
            pdf_response = pdf_response.choices[0].message.content

            # Nettoyage robuste
            clean_json = pdf_response.strip()
            start_idx = clean_json.find("{")
            end_idx = clean_json.rfind("}")

            if start_idx != -1 and end_idx != -1:
                clean_json = clean_json[start_idx : end_idx + 1]
            else:
                raise ValueError("JSON introuvable dans la réponse de l'IA.")

            pdf_data = json.loads(clean_json)

            # Injection sécurisée des vrais prix du marché (Portefeuille + Watchlist)
            all_decisions = pdf_data.get("holdings_decisions", []) + pdf_data.get(
                "watchlist_decisions", []
            )
            for dec in all_decisions:
                t = dec.get("ticker")
                if t in prices:
                    dec["price"] = prices[t]

            # Génération du PDF avec la nouvelle structure
            pdf_path = generate_user_report(holdings, pdf_data, cash, prices, wallet_name)
            print(f"✅ SUCCÈS : Le rapport a été généré -> {pdf_path}")

        except Exception as e:
            print(f"\n❌ Erreur lors du formatage PDF : {e}")
            print(f"⚠️ Réponse brute reçue de l'IA :\n{pdf_response}")
        # =====================================================================

    else:
        print("No tickers provided.")
