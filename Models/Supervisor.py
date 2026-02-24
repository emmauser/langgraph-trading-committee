# V4 Parallelized Supervisor
import time
import json
import concurrent.futures
import os

# --- CRITICAL FIX FOR PARALLEL EXECUTION ---
# yfinance uses a local SQLite database for caching. When running in parallel threads,
# this often causes "sqlite3.OperationalError: database is locked".
# We disable the cache to ensure thread safety.
os.environ["YFINANCE_CACHE_DIR"] = "/tmp/yfinance_cache_null"

from perplexipy import PerplexityClient
from Config.settings import PERPLEXITY_API_KEY

# Import your existing experts
from Experts.News_Expert import get_news_analysis
from Experts.Market_Expert import get_market_analysis
from Experts.Alpha_Expert import get_alpha_analysis
from Experts.Fundemental_Expert import get_fundamental_analysis

# Perplexity Key
key = PERPLEXITY_API_KEY
client = PerplexityClient(key=key)

# Database client
_db = None


def get_db():
    """Lazy load database connection"""
    global _db
    if _db is None:
        from Supabase.supabase_integration import TradingDatabase

        supabase_url = os.getenv("SUPABASE_URL")
        supabase_key = os.getenv("SUPABASE_KEY")
        if supabase_url and supabase_key:
            _db = TradingDatabase(supabase_url, supabase_key)
    return _db


def save_supervisor_session(
    portfolio_amount, holdings, watchlist, expert_outputs, supervisor_decisions
):
    """Save supervisor session to database"""
    db = get_db()
    if db:
        return db.save_supervisor_session(
            portfolio_amount=portfolio_amount,
            holdings=holdings,
            watchlist=watchlist,
            expert_outputs=expert_outputs,
            supervisor_decisions=supervisor_decisions,
        )
    return None


def run_expert_task(expert_func, ticker, days_horizon):
    """
    Wrapper to run a single expert safely.
    Catches errors so one failure doesn't crash the whole portfolio.
    """
    try:
        # The experts expect a list [ticker]
        return expert_func([ticker], days_horizon)
    except Exception as e:
        return f"Error executing expert: {str(e)}"


def get_single_ticker_intelligence(ticker, days_horizon):
    """
    Runs all 4 experts for a SINGLE ticker in parallel.
    """
    print(f"   ... Launching Agent Swarm for {ticker} ...")

    # We use a thread pool to run the 4 experts at once
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        future_news = executor.submit(
            run_expert_task, get_news_analysis, ticker, days_horizon
        )
        future_market = executor.submit(
            run_expert_task, get_market_analysis, ticker, days_horizon
        )
        future_alpha = executor.submit(
            run_expert_task, get_alpha_analysis, ticker, days_horizon
        )
        future_fund = executor.submit(
            run_expert_task, get_fundamental_analysis, ticker, days_horizon
        )

        # Wait for results
        news = future_news.result()
        market = future_market.result()
        alpha = future_alpha.result()
        fund = future_fund.result()

    return f"""
    === {ticker} EXPERT REPORTS ===
    [NEWS INTEL]:
    {news}

    [MARKET ACTION]:
    {market}

    [TECHNICALS (ALPHA)]:
    {alpha}

    [FUNDAMENTALS]:
    {fund}
    ===============================
    """


def get_expert_briefs_parallel(tickers, days_horizon):
    """
    Gather reports for ALL tickers in parallel.
    """
    expert_data = {}
    tickers = list(set(tickers))

    print(f"\n🚀 STARTING PARALLEL ANALYSIS FOR: {tickers}")
    start_time = time.time()

    # Process up to 5 stocks at once (adjust max_workers if you hit API rate limits)
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        future_to_ticker = {
            executor.submit(get_single_ticker_intelligence, t, days_horizon): t
            for t in tickers
        }

        for future in concurrent.futures.as_completed(future_to_ticker):
            ticker = future_to_ticker[future]
            try:
                data = future.result()
                expert_data[ticker] = data
                print(f"✅ Intelligence secured for {ticker}")
            except Exception as e:
                print(f"❌ Critical failure for {ticker}: {e}")
                expert_data[ticker] = f"Error: {e}"

    elapsed = time.time() - start_time
    print(f"🏁 All reports gathered in {elapsed:.2f} seconds.\n")
    return expert_data


def run_portfolio_manager(current_holdings, cash, watchlist, days_horizon=5):
    """
    The Core Supervisor Logic
    """
    # 1. Identify all tickers
    all_tickers = list(current_holdings.keys()) + watchlist
    if not all_tickers:
        return "No tickers to analyze."

    # 2. Gather Intelligence (Parallelized)
    expert_reports_map = get_expert_briefs_parallel(all_tickers, days_horizon)

    # 3. Combine reports for the LLM
    combined_intelligence = "\n".join(expert_reports_map.values())

    # 4. Construct the Supervisor Prompt
    print(">>> Supervisor: Synthesizing Portfolio Strategy...")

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

    --- CRITICAL INSTRUCTIONS ---
    1. **EXTRACT PRICES:** Look at the Market/Fundamental reports to find the *current price* for every ticker.
    2. **DO THE MATH:** - Calculate total value of current holdings (Price * Qty).
       - If selling, calculate EXACT cash generated. 
       - Do NOT guess. If you sell 5 TSLA at $400, you have $2,000, not $25,000.
    3. **CHECK FUNDAMENTALS:**
       - If Debt/Equity is > 2.0 (from Fundamental Report), flag as HIGH RISK.
       - If P/E is > 50 and Growth is low, flag as OVERVALUED.

    OUTPUT FORMAT (STRICT):

    ## 1. VALUATION CHECK & MATH
    - AAPL: Price $X | Value: 10 * $X = $Y
    - TSLA: Price $X | Value: 5 * $X = $Y
    - Total Net Worth: $Z

    ## 2. PORTFOLIO HEALTH
    [Assessment of current exposure and risk based on expert data]

    ## 3. TRADING DECISIONS
    1. [TICKER]: [ACTION: BUY/SELL/HOLD] | Quantity: [Num Shares] | Reasoning: [Why?]
    2. [TICKER]: ...

    ## 4. EXPECTED OUTCOME
    [Brief summary of how this rebalancing improves the portfolio]
    """

    # Query the LLM
    response = client.query(prompt)
    return response.strip()


if __name__ == "__main__":
    print("=== AI PORTFOLIO MANAGER V3 (Parallel & Robust) ===")

    # 1. Get User Holdings
    print(
        "Enter your current portfolio (format: Ticker:Qty,Ticker:Qty). Press Enter if empty."
    )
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
    watchlist = (
        [x.strip() for x in watchlist_input.split(",")] if watchlist_input else []
    )

    # 4. Run
    days = 5  # default

    if not current_holdings and not watchlist:
        print("Nothing to analyze. Exiting.")
    else:
        final_decision = run_portfolio_manager(current_holdings, cash, watchlist, days)
        print("\n\n" + "=" * 40)
        print(final_decision)
        print("=" * 40)
