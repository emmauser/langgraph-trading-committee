# # V2
#
# from google import genai
# from perplexipy import PerplexityClient
#
# from News_Expert import get_news_analysis
# from Market_Expert import get_market_analysis
# from Alpha_Expert import get_alpha_analysis
# from Fundemental_Expert import get_fundamental_analysis
# import time
#
# # client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")
#
# # Perplexity Key
# key = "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"
# client = PerplexityClient(key = key)
#
# def run_supervisor(tickers, days_horizon=5, capital=None):
#     # Prepare output
#     final_reports = ""
#
#     for ticker in tickers:
#         ticker = ticker.strip().upper()
#         print(f"--- Starting Analysis for {ticker} ---")
#
#         # 1. Gather Reports from Experts
#         print("1. Consulting News Analyst...")
#         news_report = get_news_analysis([ticker], days_horizon)
#         time.sleep(4)
#
#         print("2. Consulting Market Analyst...")
#         market_report = get_market_analysis([ticker], days_horizon)
#         time.sleep(4)
#
#         print("3. Consulting Alpha Expert...")
#         alpha_report = get_alpha_analysis([ticker], days_horizon)
#         time.sleep(4)
#
#         print("4. Consulting Fundamental Analyst...")
#         fund_report = get_fundamental_analysis([ticker], days_horizon)
#         time.sleep(4)
#
#         # 2. Supervisor LLM
#         print("5. Supervisor is synthesizing results...")
#
#         prompt = f"""
#         You are the Supervisor of a Quantitative Trading Desk.
#         You have received reports from 4 specialized experts regarding the stock {ticker}.
#
#         Your Goal: synthesize these reports and provide a final trading recommendation.
#
#         --- Report 1: News Analyst ---
#         {news_report}
#
#         --- Report 2: Market Analyst (Price Action) ---
#         {market_report}
#
#         --- Report 3: Alpha Expert (Technical Indicators) ---
#         {alpha_report}
#
#         --- Report 4: Fundamental Analyst ---
#         {fund_report}
#
#         ---
#         Instruction:
#         Weigh the conflicting evidence. If News and Technicals are negative but Fundamentals are positive, explain your weighting.
#
#         Output format (STRICT):
#
#         [{ticker}]
#         FINAL DECISION: [BUY / SELL / HOLD]
#         CONFIDENCE SCORE: [0-100%]
#         SUMMARY REASONING: [Your synthesis of the experts]
#         """
#
#         # response = client.models.generate_content(
#         #     model="gemini-2.0-flash",
#         #     contents=prompt
#         # )
#
#         response = client.query(prompt)
#         final_reports += response.strip() + "\n\n"
#
#     # If capital is provided, allocate based on confidence
#     if capital:
#         final_reports += allocate_capital(final_reports, capital)
#
#     return final_reports
#
#
# def allocate_capital(report_text, capital):
#     """
#     Parses the supervisor report and allocates capital proportionally to confidence.
#     This is a simple implementation; you can improve parsing logic if needed.
#     """
#     allocations = []
#     lines = report_text.splitlines()
#
#     for line in lines:
#         if "FINAL DECISION" in line:
#             decision = line.split(":")[1].strip()
#         if "CONFIDENCE SCORE" in line:
#             # confidence = int(line.split(":")[1].strip().replace("%", ""))
#             confidence = int(''.join(filter(str.isdigit, line.split(":")[1])))
#             allocations.append((decision, confidence))
#
#     # Normalize confidence
#     total_conf = sum([c for _, c in allocations]) or 1
#     allocation_text = "\nCapital Allocation:\n"
#     for dec, conf in allocations:
#         amount = round((conf / total_conf) * capital, 2)
#         allocation_text += f"- {dec}: ${amount}\n"
#
#     return allocation_text
#
#
# if __name__ == "__main__":
#     user_input = input("Enter tickers (comma separated): ")
#     tickers = user_input.split(",")
#
#     days = input("Enter horizon in days (default 5): ")
#     days_horizon = int(days) if days else 5
#
#     capital = input("Enter capital amount (optional): ")
#     capital = float(capital) if capital else None
#
#     print(run_supervisor(tickers, days_horizon, capital))


# V3 - Portfolio Manager Upgrade

from google import genai
from perplexipy import PerplexityClient
import json

# Import your existing experts
from News_Expert import get_news_analysis
from Market_Expert import get_market_analysis
from Alpha_Expert import get_alpha_analysis
from Fundemental_Expert import get_fundamental_analysis
import time

# Perplexity Key
key = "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"
client = PerplexityClient(key=key)


def get_expert_briefs(tickers, days_horizon):
    """
    Helper function to gather reports for a list of tickers.
    Returns a dictionary of reports keyed by ticker to keep things organized.
    """
    expert_data = {}

    # Remove duplicates
    tickers = list(set(tickers))

    for ticker in tickers:
        print(f"\n--- Gathering Intelligence for {ticker} ---")

        # We fetch all reports.
        # Note: In a production env, you might want to parallelize this,
        # but we will keep it sequential to respect your rate limits.

        print(f"1. News ({ticker})...")
        news = get_news_analysis([ticker], days_horizon)
        time.sleep(2)

        print(f"2. Market ({ticker})...")
        market = get_market_analysis([ticker], days_horizon)
        time.sleep(2)

        print(f"3. Alpha ({ticker})...")
        alpha = get_alpha_analysis([ticker], days_horizon)
        time.sleep(2)

        print(f"4. Fundamental ({ticker})...")
        fund = get_fundamental_analysis([ticker], days_horizon)
        time.sleep(2)

        expert_data[ticker] = f"""
        === {ticker} EXPERT REPORTS ===
        [NEWS]: {news}
        [PRICE ACTION]: {market}
        [TECHNICALS]: {alpha}
        [FUNDAMENTALS]: {fund}
        ===============================
        """

    return expert_data


def run_portfolio_manager(current_holdings, cash, watchlist, days_horizon=5):
    """
    current_holdings: dict { 'AAPL': 10, 'TSLA': 5 }
    cash: float
    watchlist: list ['NVDA', 'AMD'] (Stocks to consider buying)
    """

    # 1. Identify all tickers involved (What we have + What we might want)
    all_tickers = list(current_holdings.keys()) + watchlist

    # 2. Gather Intelligence on ALL of them
    print(">>> Supervisor: Dispatching Experts to analyze market conditions...")
    expert_reports_map = get_expert_briefs(all_tickers, days_horizon)

    # Combine all reports into one text block for the LLM
    combined_intelligence = "\n".join(expert_reports_map.values())

    # 3. Supervisor Portfolio Prompt
    print("\n>>> Supervisor: Synthesizing Portfolio Strategy...")

    prompt = f"""
    You are a Senior Portfolio Manager at a Quantitative Hedge Fund.

    YOUR OBJECTIVE:
    Optimize the user's portfolio for the next {days_horizon} days.
    You must decide which assets to HOLD, SELL (to free up cash), or BUY (using available cash).

    --- CURRENT PORTFOLIO STATE ---
    Cash Available: ${cash}
    Current Positions (Shares held):
    {json.dumps(current_holdings, indent=2)}

    --- WATCHLIST (Candidates for new positions) ---
    {json.dumps(watchlist)}

    --- MARKET INTELLIGENCE (Expert Reports) ---
    {combined_intelligence}

    --- INSTRUCTIONS ---
    1. Analyze the expert reports for each ticker.
    2. Weigh the confidence and signals (e.g., if Technicals says SELL but Fundamentals says BUY, decide based on the {days_horizon}-day horizon).
    3. Calculate estimated position values based on current prices (found in the Alpha/Market reports).
    4. Issue specific trade instructions.

    --- RULES ---
    - Do NOT recommend spending more cash than available.
    - Do NOT recommend selling shares you do not own.
    - If a stock in the holdings is Bearish, recommend a SELL.
    - If a stock in the watchlist is Bullish and you have cash (or created cash by selling), recommend a BUY.
    - Be decisive.

    OUTPUT FORMAT (STRICT):

    ## PORTFOLIO ANALYSIS
    [Brief commentary on the current health of the portfolio based on expert data]

    ## TRADING DECISIONS
    1. [TICKER]: [ACTION: BUY/SELL/HOLD] | Quantity: [Num Shares] | Reasoning: [Why?]
    2. [TICKER]: ...

    ## EXPECTED OUTCOME
    [Brief summary of how this rebalancing improves the portfolio]
    """

    # Query the LLM
    response = client.query(prompt)
    return response.strip()


if __name__ == "__main__":
    print("=== AI PORTFOLIO MANAGER V1 ===")

    # 1. Get User Holdings
    print("Enter your current portfolio (format: Ticker:Qty,Ticker:Qty). Press Enter if empty.")
    holdings_input = input("Holdings: ").upper().strip()

    current_holdings = {}
    if holdings_input:
        pairs = holdings_input.split(",")
        for p in pairs:
            if ":" in p:
                t, q = p.split(":")
                current_holdings[t.strip()] = float(q)

    # 2. Get Cash
    cash_input = input("Enter available Cash ($): ")
    cash = float(cash_input) if cash_input else 0.0

    # 3. Get Watchlist
    print("Enter stocks you are interested in buying (comma separated).")
    watchlist_input = input("Watchlist: ").upper().strip()
    watchlist = [x.strip() for x in watchlist_input.split(",")] if watchlist_input else []

    # 4. Run
    days = 5  # default

    if not current_holdings and not watchlist:
        print("Nothing to analyze. Exiting.")
    else:
        final_decision = run_portfolio_manager(current_holdings, cash, watchlist, days)
        print("\n\n" + "=" * 40)
        print(final_decision)
        print("=" * 40)