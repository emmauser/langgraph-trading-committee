# !/usr/bin/env python3
"""
ULTIMATE TRADING SYSTEM - Professional Version
Features: Regex Signal Extraction + Real LLM Reasoning + Clean Logging
"""

import time
import re
import json
import warnings

warnings.filterwarnings("ignore", category=UserWarning)


# --- 1. SETUP & INPUTS ---

def get_holdings():
    print("\nEnter your current holdings (format: TICKER:QTY,TICKER:QTY)")
    print("Example: AAPL:10,MSFT:5")
    print("Press Enter if no holdings")
    holdings_input = input("Holdings: ").strip()
    holdings = {}
    if holdings_input:
        try:
            for item in holdings_input.split(','):
                if ':' in item:
                    ticker, qty = item.split(':')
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


def get_watchlist():
    print("\nEnter stocks you're interested in (comma separated)")
    print("Example: GOOGL,TSLA,NVDA")
    inp = input("Watchlist: ").strip()
    return [t.upper().strip() for t in inp.split(',')] if inp else []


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
            # Fetch last 5 days to ensure we get a close price even on weekends
            hist = yf.Ticker(ticker).history(period="5d")
            if not hist.empty:
                prices[ticker] = hist['Close'].iloc[-1]
                print(f"   📊 {ticker}: ${prices[ticker]:.2f}")
            else:
                prices[ticker] = 0.0
                print(f"   ⚠️ {ticker}: Price unavailable")
        except:
            prices[ticker] = 0.0
    return prices


# --- 2. ANALYSIS ENGINE ---

def analyze_ticker(ticker, horizon):
    """Analyze a single ticker using all experts"""
    print(f"\n🔍 Analyzing {ticker}...")
    results = {}

    # News
    try:
        print("   📰 Getting news...")
        from Experts.News_Expert import get_news_analysis
        results['news'] = str(get_news_analysis([ticker], horizon))
    except Exception as e:
        results['news'] = f"Error: {e}"

    # Market
    try:
        print("   📈 Getting market data...")
        from Experts.Market_Expert import get_market_analysis
        results['market'] = str(get_market_analysis([ticker], horizon))
    except Exception as e:
        results['market'] = f"Error: {e}"

    # Fundamental
    try:
        print("   💰 Getting fundamentals...")
        from Experts.Fundemental_Expert import get_fundamental_analysis
        results['fundamental'] = str(get_fundamental_analysis([ticker], horizon))
    except Exception as e:
        results['fundamental'] = f"Error: {e}"

    # Alpha
    try:
        print("   🧠 Getting enhanced alpha...")
        from Experts.Alpha_Expert_Enhanced import get_enhanced_alpha_analysis
        # Note: We removed the print inside Alpha_Expert, so this is the only one.
        results['alpha_enhanced'] = str(get_enhanced_alpha_analysis([ticker], horizon))
    except Exception as e:
        results['alpha_enhanced'] = f"Error: {e}"

    print(f"   ✅ {ticker} analysis complete")
    return results


def extract_signals_regex(analysis_results):
    """
    Parses the actual "Prediction" and "Confidence" lines from expert text.
    Much more accurate than keyword counting.
    """
    print("\n🧠 Extracting high-precision signals...")
    signals = {}

    for ticker, experts in analysis_results.items():
        buy_score = 0
        sell_score = 0
        hold_score = 0
        total_experts = 0
        confidence_sum = 0

        for expert_name, report in experts.items():
            if not isinstance(report, str): continue

            # Regex to find "Prediction: [Rise|Fall|Neutral]"
            # Matches: "Prediction: Rise", "Prediction: [Fall]", etc.
            pred_match = re.search(r"Prediction:\s*\[?(Rise|Fall|Neutral|Bullish|Bearish)\]?", report, re.IGNORECASE)
            conf_match = re.search(r"Confidence:\s*\[?(\d+)%?\]?", report)

            if pred_match:
                total_experts += 1
                prediction = pred_match.group(1).lower()

                # Get confidence or default to 50%
                confidence = float(conf_match.group(1)) if conf_match else 50.0
                confidence_sum += confidence

                if prediction in ['rise', 'bullish']:
                    buy_score += 1
                elif prediction in ['fall', 'bearish']:
                    sell_score += 1
                else:
                    hold_score += 1

        # Consensus Logic
        if total_experts == 0:
            final_signal = "HOLD"
            avg_conf = 0
        else:
            avg_conf = confidence_sum / total_experts

            if buy_score > sell_score and buy_score >= hold_score:
                final_signal = "BUY"
            elif sell_score > buy_score and sell_score >= hold_score:
                final_signal = "SELL"
            else:
                final_signal = "HOLD"

        signals[ticker] = {
            'signal': final_signal,
            'confidence': avg_conf,
            'votes': {'BUY': buy_score, 'SELL': sell_score, 'HOLD': hold_score}
        }

    return signals


def get_llm_reasoning(ticker, analysis_results):
    """
    Generates a 1-sentence summary of WHY the decision was made.
    """
    try:
        from perplexipy import PerplexityClient
        # Initialize client here to ensure it's available
        client = PerplexityClient(key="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")

        # Create a mini-context for the LLM
        context = ""
        for expert, text in analysis_results.items():
            # grab the first 250 chars of "Reasoning" if possible
            match = re.search(r"Reasoning:(.*?)(Overall|Prediction)", text, re.DOTALL)
            if match:
                clean_text = match.group(1).strip().replace('\n', ' ')[:250]
                context += f"{expert.upper()}: {clean_text} | "

        # PROMPT
        prompt = (
            f"Based on these expert snippets for {ticker}: [{context}]... "
            f"Provide a single, professional sentence explaining the trading recommendation. "
            f"Mention the key conflict or agreement. Max 20 words."
        )

        response = client.query(prompt)
        return response.strip().replace('"', '')

    except Exception as e:
        return f"Consensus based on technical and fundamental alignment."


def generate_recommendations(signals, holdings, cash, watchlist, prices, analysis_results):
    print("\n🎯 Generating recommendations with AI reasoning...")
    recommendations = []
    all_tickers = list(holdings.keys()) + watchlist

    for ticker in all_tickers:
        if ticker not in signals: continue

        data = signals[ticker]
        signal = data['signal']
        conf = data['confidence']

        # Get REAL reasoning
        reasoning = get_llm_reasoning(ticker, analysis_results.get(ticker, {}))

        rec = {
            'ticker': ticker,
            'action': 'HOLD',  # Default
            'reasoning': reasoning,
            'confidence': conf,
            'priority': 'LOW'
        }

        # 1. HOLDINGS LOGIC
        if ticker in holdings:
            rec['shares'] = holdings[ticker]
            rec['current_value'] = holdings[ticker] * prices.get(ticker, 0)

            if signal == 'SELL' and conf > 60:
                rec['action'] = 'SELL'
                rec['priority'] = 'HIGH' if conf > 75 else 'MEDIUM'
            elif signal == 'BUY' and conf > 75:
                rec['action'] = 'BUY_MORE'
                rec['priority'] = 'MEDIUM'
            else:
                rec['action'] = 'HOLD'

        # 2. WATCHLIST LOGIC
        elif ticker in watchlist:
            if signal == 'BUY' and conf > 60:
                rec['action'] = 'BUY'
                # Position Sizing: Max 20% of cash, capped at $2000
                alloc = min(cash * 0.20, 2000)
                rec['position_size'] = alloc
                rec['shares_to_buy'] = alloc / prices.get(ticker, 1) if prices.get(ticker) else 0
                rec['priority'] = 'HIGH' if conf > 75 else 'MEDIUM'
            else:
                rec['action'] = 'WATCH'
                rec['reasoning'] = f"Wait for stronger signal (Curr: {signal})"

        recommendations.append(rec)

    # Sort: HIGH priority first, then by confidence
    prio_map = {'HIGH': 3, 'MEDIUM': 2, 'LOW': 1}
    recommendations.sort(key=lambda x: (prio_map[x['priority']], x['confidence']), reverse=True)
    return recommendations


def display_results(recommendations, portfolio_value, cash, count, start_time):
    elapsed = time.time() - start_time
    total_net = portfolio_value + cash

    print("\n" + "=" * 60)
    print("📊 ULTIMATE TRADING ANALYSIS RESULTS")
    print("=" * 60)
    print(f"⏱️  Response Time: {elapsed:.2f} seconds")
    print(f"📈 Stocks Analyzed: {count}")
    print(f"💰 Net Worth: ${total_net:,.2f} (Cash: ${cash:,.2f})")

    print(f"\n🎯 TRADING RECOMMENDATIONS:")
    print("-" * 40)

    for i, r in enumerate(recommendations, 1):
        emoji = "🟢" if "BUY" in r['action'] else "🔴" if "SELL" in r['action'] else "🟡"
        print(f"{i}. {emoji} {r['action']} {r['ticker']}")
        print(f"   📝 {r['reasoning']}")
        print(f"   🎯 Conf: {r['confidence']:.1f}% | ⚡ Prio: {r['priority']}")

        if 'shares_to_buy' in r:
            print(f"   🛒 Buy {r['shares_to_buy']:.2f} shares (~${r['position_size']:.0f})")
        if 'current_value' in r:
            print(f"   💼 Holding Value: ${r['current_value']:.2f}")
        print("")


# --- MAIN ---
if __name__ == "__main__":
    start_time = time.time()  # Capture start time

    print("🌟 Starting ULTIMATE Trading System...")
    holdings = get_holdings()
    cash = get_cash()
    watchlist = get_watchlist()
    horizon = get_horizon()

    all_tickers = list(set(list(holdings.keys()) + watchlist))

    if all_tickers:
        prices = get_current_prices(all_tickers)

        # 1. Analyze
        results = {}
        for t in all_tickers:
            results[t] = analyze_ticker(t, horizon)

        # 2. Extract Signals (REGEX METHOD)
        signals = extract_signals_regex(results)

        # 3. Recommend (LLM REASONING)
        recs = generate_recommendations(signals, holdings, cash, watchlist, prices, results)

        # 4. Display
        curr_val = sum(holdings[t] * prices.get(t, 0) for t in holdings)
        display_results(recs, curr_val, cash, len(all_tickers), start_time)
    else:
        print("No tickers provided.")