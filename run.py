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
import sys
sys.stdout.reconfigure(encoding='utf-8')
import argparse
import sys
sys.stdout.reconfigure(encoding='utf-8')
from dotenv import load_dotenv

warnings.filterwarnings("ignore", category=UserWarning)

# Load environment variables
load_dotenv()

# Import Supabase integration
from Supabase.supabase_integration import TradingDatabase
from Config.settings import PERPLEXITY_API_KEY

db = None


def get_wallet_choice(db=None):
    print("\nEnter the name of the wallet you want to use:")
    wallet_name = input("Wallet Name: ").strip()
    if not wallet_name:
        wallet_name = "default"

    if db:
        existing_wallet = db.get_wallet_by_name(wallet_name)
        if existing_wallet:
            print(f"[OK] Found existing wallet: {wallet_name}")
            print(f"   Cash: ${existing_wallet.get('cash', 0):,.2f}")
            holdings = existing_wallet.get("holdings", {})
            if holdings:
                print(f"   Holdings: {holdings}")
            return existing_wallet, wallet_name
        else:
            print(f"[NOTE] Wallet '{wallet_name}' not found. Creating new wallet...")
            initial_cash = get_cash()
            holdings = get_holdings()
            wallet_id = db.create_wallet(wallet_name, initial_cash, holdings)
            if wallet_id:
                return {
                    "id": wallet_id,
                    "name": wallet_name,
                    "cash": initial_cash,
                    "holdings": holdings,
                }, wallet_name
            else:
                print("[ERR] Failed to create wallet, using in-memory mode")
                return {
                    "id": None,
                    "name": wallet_name,
                    "cash": initial_cash,
                    "holdings": holdings,
                }, wallet_name

    return {"id": None, "name": wallet_name, "cash": 0, "holdings": {}}, wallet_name


def calculate_portfolio_worth(holdings, cash, prices):
    """Calculate total portfolio worth"""
    holdings_value = sum(holdings.get(t, 0) * prices.get(t, 0) for t in holdings)
    total_worth = holdings_value + cash
    return {
        "holdings_value": holdings_value,
        "cash": cash,
        "total_worth": total_worth,
        "holdings_breakdown": {
            t: {
                "qty": holdings.get(t, 0),
                "price": prices.get(t, 0),
                "value": holdings.get(t, 0) * prices.get(t, 0),
            }
            for t in holdings
            if prices.get(t, 0) > 0
        },
    }


def check_portfolio_value(wallet_name, db=None, prices=None):
    """Check portfolio value for a given wallet name"""
    if not db:
        print("[ERR] No database connection")
        return None

    wallet = db.get_wallet_by_name(wallet_name)
    if not wallet:
        print(f"[ERR] Wallet '{wallet_name}' not found")
        return None

    holdings = wallet.get("holdings", {})
    cash = wallet.get("cash", 0)

    if prices is None:
        tickers = list(holdings.keys())
        if tickers:
            prices = get_current_prices(tickers)
        else:
            prices = {}

    worth = calculate_portfolio_worth(holdings, cash, prices)
    print(f"\n[INFO] Wallet: {wallet_name}")
    print(f"   Cash: ${worth['cash']:,.2f}")
    print(f"   Holdings Value: ${worth['holdings_value']:,.2f}")
    print(f"   TOTAL WORTH: ${worth['total_worth']:,.2f}")
    print(f"\n[INFO] Holdings Breakdown:")
    for t, info in worth["holdings_breakdown"].items():
        print(
            f"   {t}: {info['qty']:.2f} shares @ ${info['price']:.2f} = ${info['value']:,.2f}"
        )

    return worth


def list_wallets(db=None):
    """List all wallets"""
    if not db:
        print("[ERR] No database connection")
        return []

    wallets = db.get_all_wallets()
    if not wallets:
        print("No wallets found")
        return []

    print("\n[INFO] Available Wallets:")
    print("-" * 40)
    for w in wallets:
        print(
            f"   - {w['name']}: ${w.get('cash', 0):,.2f} cash, {len(w.get('holdings', {}))} positions"
        )
    return wallets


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


def get_buy_limit(total_cash):
    print("\n=== MAX AMOUNT PER TRADE ===")
    print(f"Available cash: ${total_cash:.2f}")

    max_per_trade = 0.0
    valid_input = False

    while not valid_input:
        try:
            max_per_trade_input = input("Max amount per trade ($): ").strip()
            if not max_per_trade_input:
                max_per_trade = total_cash
                valid_input = True
            else:
                max_per_trade = float(max_per_trade_input)
                if max_per_trade > total_cash:
                    print(
                        f"[ERR] Error: Max per trade (${max_per_trade:.2f}) cannot exceed available cash (${total_cash:.2f})"
                    )
                    print("   Please enter a valid amount.")
                else:
                    valid_input = True
        except ValueError:
            print("[ERR] Error: Please enter a valid number")

    return max_per_trade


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
    print("\n[INFO] Getting current prices...")
    prices = {}
    import yfinance as yf

    for ticker in tickers:
        try:
            hist = yf.Ticker(ticker).history(period="5d")
            if not hist.empty:
                price = hist["Close"].iloc[-1]
                prices[ticker] = price
                print(f"   [INFO] {ticker}: ${price:.2f}")
            else:
                prices[ticker] = 0.0
                print(f"   [WARN] {ticker}: Price unavailable")
        except Exception as e:
            prices[ticker] = 0.0
            print(f"   [ERR] {ticker}: Error - {str(e)}")
    return prices


# --- 2. ANALYSIS ENGINE WITH SUPABASE LOGGING ---
def analyze_ticker(
    ticker, horizon, session_id=None, unused_experts=[False, False, False, False]
):
    print(f"\n[INFO] Analyzing {ticker}...")
    results = {}
    expert_predictions = {}

    if not unused_experts[0]:
        try:
            print("   [INFO] Getting news...")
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
            print("   [INFO] Getting market data...")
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
            print("   [INFO] Getting fundamentals...")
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
            print("   [INFO] Getting enhanced alpha...")
            from Experts.Alpha_Expert import get_alpha_analysis

            alpha_result = str(get_alpha_analysis([ticker], horizon))
            results["alpha_enhanced"] = alpha_result
            parsed = parse_expert_output(alpha_result, ticker)
            if parsed:
                expert_predictions["alpha"] = parsed
        except Exception as e:
            results["alpha_enhanced"] = f"Error: {e}"

    print(f"   [OK] {ticker} analysis complete")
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


def extract_signals_from_results(
    expert_outputs, expert_text_results=None, debug: bool = True
):
    """
    Extract trading signals using Supervisor LLM.

    The Supervisor LLM receives the full analysis from all 4 expert LLMs
    and generates the final BUY/SELL/HOLD decision.
    """
    print("\n[INFO] Extracting signals using Supervisor LLM...")

    from Models.Supervisor import supervisor_llm_decision

    if expert_text_results is None:
        expert_text_results = {}

    signals = {}
    for ticker, predictions in expert_outputs.items():
        raw_expert_texts = expert_text_results.get(ticker, {})

        if debug:
            print(f"\n{'=' * 60}")
            print(f"   [INFO] {ticker} - EXPERT ANALYSIS")
            print(f"{'=' * 60}")

            expert_names = {
                "news": "NEWS EXPERT",
                "market": "MARKET EXPERT",
                "alpha_enhanced": "ALPHA EXPERT",
                "alpha": "ALPHA EXPERT",
                "fundamental": "FUNDAMENTAL EXPERT",
            }

            for expert_key, expert_name in expert_names.items():
                expert_text = raw_expert_texts.get(expert_key, "")
                if expert_text:
                    print(f"\n{expert_name}:")
                    print(f"{'-' * 50}")
                    print(expert_text[:2000])
                    if len(expert_text) > 2000:
                        print(f"... (truncated)")

            print(f"\n{'=' * 60}")
            print(f"   [TARGET] SUPERVISOR DECISION")
            print(f"{'=' * 60}")

        supervisor_result = supervisor_llm_decision(
            ticker=ticker,
            expert_outputs=raw_expert_texts,
            days_horizon=5,
        )

        action = supervisor_result.get("action", "HOLD")
        direction = supervisor_result.get("direction", "flat")
        confidence = supervisor_result.get("confidence", 50.0)
        reasoning = supervisor_result.get("reasoning", "")

        signals[ticker] = {
            "final_direction": direction,
            "confidence": confidence,
            "action": action,
            "reasoning": reasoning,
            "available_experts": list(predictions.keys()),
        }

        print(
            f"   [OK] Decision: {action:5} | Direction: {direction:5} | Confidence: {confidence:5.1f}%"
        )
        if reasoning:
            print(f"   [INFO] Reasoning: {reasoning}")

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


def export_prediction_csv(
    recommendations, holdings, prices, cash, buy_limit, signals, wallet_name
):
    now = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')


    # --- Calcul de la richesse AVANT ---
    portfolio_value_before = sum(
        holdings.get(t, 0) * prices.get(t, 0) for t in holdings
    )
    total_wealth_before = portfolio_value_before + cash

    # --- Simulation de la richesse APRÈS en appliquant les recommandations ---
    cash_after = cash
    holdings_after = dict(holdings)  # copie

    for rec in recommendations:
        ticker = rec["ticker"]
        action = rec["action"]
        qty = rec.get("quantity", 0)
        price = prices.get(ticker, 0)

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

    portfolio_value_after = sum(
        holdings_after.get(t, 0) * prices.get(t, 0) for t in holdings_after
    )
    total_wealth_after = portfolio_value_after + cash_after

    # --- Construction des lignes CSV ---
    rows = []

    # Ligne de synthèse globale
    rows.append(
        {
            "timestamp": now,
            "type": "SUMMARY",
            "ticker": "",
            "signal_direction": "",
            "signal_confidence_%": "",
            "action": "",
            "qty_before": "",
            "value_before_$": "",
            "qty_after": "",
            "value_after_$": "",
            "cash_before_$": round(cash, 2),
            "cash_after_$": round(cash_after, 2),
            "portfolio_value_before_$": round(portfolio_value_before, 2),
            "portfolio_value_after_$": round(portfolio_value_after, 2),
            "total_wealth_before_$": round(total_wealth_before, 2),
            "total_wealth_after_$": round(total_wealth_after, 2),
            "buy_limit_$": buy_limit if buy_limit is not None else "no limit",
        }
    )

    # Une ligne par ticker
    all_tickers = list(
        set(list(holdings.keys()) + [r["ticker"] for r in recommendations])
    )
    for ticker in all_tickers:
        rec = next((r for r in recommendations if r["ticker"] == ticker), {})
        qty_before = holdings.get(ticker, 0)
        val_before = round(qty_before * prices.get(ticker, 0), 2)
        qty_after = holdings_after.get(ticker, 0)
        val_after = round(qty_after * prices.get(ticker, 0), 2)
        sig = signals.get(ticker, {})

        rows.append(
            {
                "timestamp": now,
                "type": "POSITION",
                "ticker": ticker,
                "signal_direction": sig.get("final_direction", ""),
                "signal_confidence_%": round(sig.get("confidence", 0), 2),
                "action": rec.get("action", ""),
                "qty_before": qty_before,
                "value_before_$": val_before,
                "qty_after": qty_after,
                "value_after_$": val_after,
                "cash_before_$": "",
                "cash_after_$": "",
                "portfolio_value_before_$": "",
                "portfolio_value_after_$": "",
                "total_wealth_before_$": "",
                "total_wealth_after_$": "",
                "buy_limit_$": "",
            }
        )

    # --- Écriture du CSV ---
    fieldnames = list(rows[0].keys())
    path = f"wallets/{wallet_name}/export_{now}.csv"
    file_exists = os.path.isfile(path)

    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()  # Header seulement à la première création
        writer.writerows(rows)

    print(f"[OK] CSV exporté → {path}")
    return path


def generate_recommendations(
    signals,
    holdings,
    cash,
    watchlist,
    prices,
    max_per_trade=0.0,
):
    """
    Generate recommendations directly from Supervisor LLM decision.

    Logic:
    - Skip tickers with no valid price data
    - For WATCHLIST tickers with BUY signal: allocate budget normally
    - For HOLDINGS with UP direction: buy more (30% of normal allocation)
    - For HOLDINGS with DOWN direction: sell 20-30% of holdings
    """
    print("\n[INFO] Generating recommendations from Supervisor LLM...")
    print(f"   [INFO] Budget: max ${max_per_trade:.2f} per trade, ${cash:.2f} total")

    recommendations = []

    valid_holdings = {t: qty for t, qty in holdings.items() if prices.get(t, 0) > 0}
    valid_watchlist = [t for t in watchlist if prices.get(t, 0) > 0]

    invalid_tickers = set(holdings.keys()) - set(valid_holdings.keys())
    if invalid_tickers:
        print(f"   [WARN] Skipping invalid tickers (no price data): {invalid_tickers}")

    watchlist_sorted = sorted(
        valid_watchlist,
        key=lambda t: signals.get(t, {}).get("confidence", 0),
        reverse=True,
    )
    all_tickers = list(valid_holdings.keys()) + watchlist_sorted

    available_budget = cash

    buy_signals = []
    for ticker in watchlist_sorted:
        if ticker not in signals:
            continue
        data = signals[ticker]
        llm_action = data.get("action", "HOLD")

        if llm_action == "BUY":
            buy_signals.append(ticker)

    num_buy_signals = len(buy_signals)

    if num_buy_signals > 0 and available_budget > 0:
        max_per_trade_effective = (
            max_per_trade if max_per_trade > 0 else available_budget
        )
        base_allocation = min(
            available_budget / num_buy_signals, max_per_trade_effective
        )
    else:
        base_allocation = 0

    remaining_budget = available_budget
    holdings_buy_allocation = base_allocation * 0.30

    for ticker in all_tickers:
        if ticker not in signals:
            continue
        data = signals[ticker]
        direction = data.get("final_direction", "flat")
        conf = data.get("confidence", 0.0)
        llm_action = data.get("action", "HOLD")
        reasoning = data.get("reasoning", "")

        price = prices.get(ticker, 0)
        if not price or price <= 0:
            continue

        rec = {
            "ticker": ticker,
            "action": llm_action,
            "direction": direction,
            "confidence": conf,
            "priority": "HIGH" if llm_action in ["BUY", "SELL"] else "LOW",
            "reasoning": reasoning or f"Supervisor LLM: {llm_action}",
            "quantity": 0,
            "investment_amount": 0.0,
            "shares_to_sell": 0,
        }

        if ticker in valid_holdings:
            rec["quantity"] = valid_holdings[ticker]

            if (
                direction == "up"
                and llm_action == "BUY"
                and remaining_budget > holdings_buy_allocation
            ):
                actual_alloc = min(remaining_budget, holdings_buy_allocation)
                qty = round(actual_alloc / price, 2)
                if qty > 0:
                    rec["action"] = "BUY_MORE"
                    rec["quantity"] = valid_holdings[ticker] + qty
                    rec["investment_amount"] = round(qty * price, 2)
                    remaining_budget -= rec["investment_amount"]

            elif direction == "down" and llm_action == "SELL":
                sell_pct = 0.25
                shares_to_sell = round(valid_holdings[ticker] * sell_pct)
                if shares_to_sell > 0:
                    rec["action"] = "SELL_PARTIAL"
                    rec["quantity"] = valid_holdings[ticker] - shares_to_sell
                    rec["shares_to_sell"] = shares_to_sell

        elif (
            ticker in watchlist_sorted and llm_action == "BUY" and remaining_budget > 0
        ):
            actual_allocation = min(remaining_budget, base_allocation)
            qty = round(actual_allocation / price, 2)

            if qty > 0:
                rec["quantity"] = qty
                rec["investment_amount"] = round(qty * price, 2)
                remaining_budget -= rec["investment_amount"]

        action_display = rec["action"]
        extra_info = ""
        if rec["action"] == "BUY_MORE":
            extra_info = f" | +{rec.get('quantity', 0) - valid_holdings.get(ticker, 0):.2f} shares (${rec.get('investment_amount', 0):.2f})"
        elif rec["action"] == "SELL_PARTIAL":
            extra_info = f" | sell {rec.get('shares_to_sell', 0)} shares"
        elif rec.get("investment_amount", 0) > 0:
            extra_info = f" | invest: ${rec.get('investment_amount', 0):.2f}"

        print(
            f"   [TARGET] {ticker}: {action_display:10} | dir={direction:5} | conf={conf:5.1f}%{extra_info}"
        )
        recommendations.append(rec)

    total_invested = sum(r.get("investment_amount", 0) for r in recommendations)
    print(
        f"\n   [INFO] Total invested: ${total_invested:.2f} / ${available_budget:.2f} | Remaining: ${remaining_budget:.2f}"
    )

    return recommendations


def display_results(recommendations, portfolio_value, cash, count, start_time):
    elapsed = time.time() - start_time
    total_net = portfolio_value + cash
    print("\n" + "=" * 60)
    print("[INFO] ULTIMATE TRADING ANALYSIS RESULTS")
    print("=" * 60)
    print(f"💰 Net Worth: ${total_net:,.2f} (Cash: ${cash:,.2f})")
    print("-" * 40)
    for i, r in enumerate(recommendations, 1):
        conf_pct = r["confidence"]
        print(
            f"{i}. {r['action']} {r['ticker']} | Qty: {r['quantity']} | Conf: {conf_pct:.1f}%"
        )


# --- MAIN ---
def parse_cli_args():
    parser = argparse.ArgumentParser(description="Run Ultimate Trading System with optional CLI arguments")
    parser.add_argument('--wallet-name', type=str, default=None, help='Name of the wallet')
    parser.add_argument('--cash', type=float, default=None, help='Initial cash amount')
    parser.add_argument('--holdings', type=str, default=None, help='Holdings in format TICKER:QTY,...')
    parser.add_argument('--watchlist', type=str, default=None, help='Comma separated list of tickers')
    parser.add_argument('--horizon', type=int, default=None, help='Analysis horizon in days')
    parser.add_argument('--debug', action='store_true', help='Enable debug modes')
    return parser.parse_args()

if __name__ == "__main__":
    start_time = time.time()
    print("[START] Starting ULTIMATE Trading System with Supabase Integration...")

    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_KEY = os.getenv("SUPABASE_KEY")

    db = None
    if SUPABASE_URL and SUPABASE_KEY:
        try:
            db = TradingDatabase(SUPABASE_URL, SUPABASE_KEY)
            print("[OK] Connected to Supabase database\n")
        except Exception as e:
            print(f"[ERR] Failed to connect to Supabase: {e}")

    wallet_data, wallet_name = get_wallet_choice(db)
    wallet_id = wallet_data.get("id")
    holdings = wallet_data.get("holdings", {})
    cash = wallet_data.get("cash", 0)

    os.makedirs("wallets", exist_ok=True)
    os.makedirs(f"wallets/{wallet_name}", exist_ok=True)
    unused_experts = [False, False, False, False]
    unused_experts = get_debug_modes()

    if not db or not wallet_id:
        print("\n⚠️ No Supabase wallet found. Please enter holdings manually:")
        holdings = get_holdings()
        cash = get_cash()

    max_per_trade = get_buy_limit(cash)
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
            from Models.graph import graph
            initial_state = {
                "ticker": t,
                "horizon_days": horizon,
                "raw_data": {},
                "expert_analyses": {},
                "supervisor_decision": {},
                "final_recommendations": [],
                "judge_evaluation": {},
                "errors": []
            }
            try:
                final_state = graph.invoke(initial_state)
                results[t] = final_state
                expert_outputs[t] = final_state["expert_analyses"]
            except Exception as e:
                print(f"❌ Error running LangGraph for {t}: {e}")
                expert_outputs[t] = {}

        # Re-map signals format for generate_recommendations compatibility
        signals = {}
        for t, final_state in results.items():
            dec = final_state.get("supervisor_decision", {})
            signals[t] = {
                "final_direction": dec.get("direction", "flat"),
                "confidence": dec.get("confidence", 50.0),
                "action": dec.get("action", "HOLD"),
                "reasoning": dec.get("reasoning", "No signal"),
                "available_experts": list(final_state.get("expert_analyses", {}).keys()),
            }
        recs = generate_recommendations(
            signals,
            holdings,
            cash,
            watchlist,
            prices,
            max_per_trade,
        )

        csv_path = export_prediction_csv(
            recommendations=recs,
            holdings=holdings,
            prices=prices,
            cash=cash,
            buy_limit=max_per_trade,
            signals=signals,
            wallet_name=wallet_name,
        )

        print("\n" + "=" * 60)
        print("💼 PORTFOLIO UPDATE")
        print("=" * 60)

        updated_holdings = dict(holdings)
        updated_cash = cash

        for rec in recs:
            ticker = rec["ticker"]
            action = rec["action"]
            price = prices.get(ticker, 0)

            if price <= 0:
                continue

            if action in ["BUY", "BUY_MORE"]:
                invest_amount = rec.get("investment_amount", 0)
                if invest_amount > 0 and updated_cash >= invest_amount:
                    qty_to_buy = rec.get("quantity", 0)
                    if action == "BUY_MORE":
                        qty_to_buy = qty_to_buy - holdings.get(ticker, 0)
                    if qty_to_buy > 0:
                        updated_holdings[ticker] = (
                            updated_holdings.get(ticker, 0) + qty_to_buy
                        )
                        updated_cash -= qty_to_buy * price
                        print(
                            f"   ✅ BUY: {ticker} x {qty_to_buy:.2f} @ ${price:.2f} = ${qty_to_buy * price:.2f}"
                        )

            elif action == "SELL_PARTIAL":
                shares_to_sell = rec.get("shares_to_sell", 0)
                if (
                    shares_to_sell > 0
                    and updated_holdings.get(ticker, 0) >= shares_to_sell
                ):
                    revenue = shares_to_sell * price
                    updated_holdings[ticker] -= shares_to_sell
                    updated_cash += revenue
                    print(
                        f"   ✅ SELL: {ticker} x {shares_to_sell} @ ${price:.2f} = ${revenue:.2f}"
                    )
                    if updated_holdings[ticker] <= 0:
                        del updated_holdings[ticker]

        portfolio_worth = calculate_portfolio_worth(
            updated_holdings, updated_cash, prices
        )
        print(f"\n📊 Portfolio Worth: ${portfolio_worth['total_worth']:,.2f}")
        print(f"   Cash: ${portfolio_worth['cash']:,.2f}")
        print(f"   Holdings Value: ${portfolio_worth['holdings_value']:,.2f}")

        if db and wallet_id:
            print("\n💾 Saving portfolio to Supabase...")
            db.update_wallet(wallet_id, updated_cash, updated_holdings)
            db.save_portfolio_history(
                wallet_id,
                portfolio_worth["total_worth"],
                updated_holdings,
                updated_cash,
            )
            print("✅ Portfolio saved successfully!")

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
        try:
            from Models.Supervisor import generate_llm_summary, generate_user_report
            
            pdf_data = generate_llm_summary(cash, holdings, watchlist, recs, prices)

            # Génération du PDF avec la nouvelle structure
            pdf_path = generate_user_report(
                holdings, pdf_data, cash, prices, wallet_name
            )
            print(f"✅ SUCCÈS : Le rapport a été généré -> {pdf_path}")

        except Exception as e:
            print(f"\n❌ Erreur lors du formatage PDF : {e}")
        # =====================================================================

    else:
        print("No tickers provided.")
