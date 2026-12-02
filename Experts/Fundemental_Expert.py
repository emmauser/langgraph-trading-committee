# v3
import requests
import yfinance as yf
from perplexity import Perplexity
import os
from langsmith import traceable
from Config.settings import FINANCIAL_MODELING_PREP_API_KEY, PERPLEXITY_API_KEY

# --- CONFIGURATION ---
# Your Working Key
FMP_API_KEY = FINANCIAL_MODELING_PREP_API_KEY

# Perplexity Key
client = Perplexity()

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


def save_fundamental_to_db(
    session_id, ticker, market_cap, price, pe_ratio, debt_equity, revenue_growth, sector
):
    """Save fundamental data to database"""
    db = get_db()
    if db:
        db.save_fundamental_data(
            session_id=session_id,
            ticker=ticker,
            market_cap=market_cap,
            price=price,
            pe_ratio=pe_ratio,
            debt_equity=debt_equity,
            revenue_growth=revenue_growth,
            sector=sector,
        )


def get_fmp_data(ticker):
    """
    Fetches Price and Market Cap from the user's working FMP URL.
    """
    try:
        # Using the specific 'stable' URL you found
        url = f"https://financialmodelingprep.com/stable/quote?symbol={ticker}&apikey={FMP_API_KEY}"

        response = requests.get(url)
        data = response.json()

        # Error check
        if isinstance(data, dict) and "Error Message" in data:
            print(f"⚠️ FMP Error: {data['Error Message']}")
            return None
        if not data:
            return None

        # Extract the fields available in your JSON
        item = data[0]
        return {
            "Market Cap": item.get("marketCap", "N/A"),
            "Price": item.get("price", "N/A"),
            "52W High": item.get("yearHigh", "N/A"),
            "52W Low": item.get("yearLow", "N/A"),
            "Source": "FMP (Stable Quote)",
        }
    except Exception as e:
        print(f"⚠️ FMP Connection Failed: {str(e)}")
        return None


@traceable(name="Expert Fondamental")
def get_fundamental_analysis(tickers, days_horizon=5, session_id=None):
    reports = ""

    for ticker in tickers:
        ticker = ticker.upper().strip()

        # 1. GET HARD DATA (Price/Cap) FROM FMP
        fmp_data = get_fmp_data(ticker)

        # 2. GET RATIOS (P/E, Debt) FROM YAHOO
        # We always call this because your FMP URL doesn't have P/E or Debt
        yf_data = {}
        try:
            stock = yf.Ticker(ticker)
            info = stock.info
            yf_data = {
                "P/E Ratio": info.get("forwardPE", info.get("trailingPE", "N/A")),
                "Debt/Equity": info.get("debtToEquity", "N/A"),
                "Revenue Growth": info.get("revenueGrowth", "N/A"),
                "Sector": info.get("sector", "N/A"),
            }
        except:
            yf_data = {"P/E Ratio": "N/A", "Debt/Equity": "N/A"}

        # Extract numeric values for database
        market_cap = None
        price = None
        pe_ratio = None
        debt_equity = None
        revenue_growth = None
        sector = None

        if fmp_data:
            mc = fmp_data.get("Market Cap")
            if mc and mc != "N/A":
                market_cap = float(mc)
            p = fmp_data.get("Price")
            if p and p != "N/A":
                price = float(p)

        pe_val = yf_data.get("P/E Ratio")
        if pe_val and pe_val != "N/A":
            pe_ratio = float(pe_val)

        de_val = yf_data.get("Debt/Equity")
        if de_val and de_val != "N/A":
            debt_equity = float(de_val)

        rg_val = yf_data.get("Revenue Growth")
        if rg_val and rg_val != "N/A":
            revenue_growth = float(rg_val)

        sector_val = yf_data.get("Sector")
        if sector_val and sector_val != "N/A":
            sector = str(sector_val)

        # Save to database
        if session_id:
            save_fundamental_to_db(
                session_id=session_id,
                ticker=ticker,
                market_cap=market_cap,
                price=price,
                pe_ratio=pe_ratio,
                debt_equity=debt_equity,
                revenue_growth=revenue_growth,
                sector=sector,
            )

        # 3. MERGE DATA (Prefer FMP for Cap/Price, Yahoo for Ratios)
        final_data = {
            "Market Cap": fmp_data["Market Cap"]
            if fmp_data
            else yf_data.get("marketCap", "N/A"),
            "Price": fmp_data["Price"] if fmp_data else "Check Market Expert",
            "P/E Ratio": yf_data.get("P/E Ratio"),
            "Debt/Equity": yf_data.get("Debt/Equity"),
            "Revenue Growth": yf_data.get("Revenue Growth"),
            "Source": f"{fmp_data['Source']} + Yahoo" if fmp_data else "Yahoo Only",
        }

        from langchain_openai import ChatOpenAI
        from langchain_core.prompts import ChatPromptTemplate
        from Models.schemas import ExpertOutput

        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a Fundamental Analyst Expert. Evaluate company metrics like PE ratio, debt, margins, and yield. Just predict; do not question the data."),
            ("user", "Analyze fundamental data for {ticker} over {horizon} days:\n\nMarket Cap: {market_cap}\nP/E Ratio: {pe_ratio}\nDebt/Equity: {debt_equity}\nRevenue Growth: {rev_growth}")
        ])

        api_key = os.getenv("PERPLEXITY_API_KEY", "")
        llm = ChatOpenAI(
            model="sonar",
            openai_api_key=api_key,
            openai_api_base="https://api.perplexity.ai",
            temperature=0.0
        ).with_structured_output(ExpertOutput)

        chain = prompt | llm
        try:
            res = chain.invoke({
                "ticker": ticker,
                "horizon": days_horizon,
                "market_cap": final_data["Market Cap"],
                "pe_ratio": final_data["P/E Ratio"],
                "debt_equity": final_data["Debt/Equity"],
                "rev_growth": final_data["Revenue Growth"]
            })
            reports += f"[{ticker}]\n**Reasoning:** {res.reasoning}\n**Overall Bias:** {res.direction.capitalize()}\n**Prediction:** {res.direction.capitalize()}\n**Confidence:** {res.confidence:.1f}%\n\n"
        except Exception as e:
            reports += f"[{ticker}]\n**Reasoning:** Error: {e}\n**Overall Bias:** Neutral\n**Prediction:** Neutral\n**Confidence:** 0%\n\n"

    return reports


if __name__ == "__main__":
    print(get_fundamental_analysis(["AAPL"]))
