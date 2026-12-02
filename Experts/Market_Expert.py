import time
# V2

import yfinance as yf
from perplexity import Perplexity
import os
from langsmith import traceable
from Config.settings import PERPLEXITY_API_KEY

# client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")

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


def save_market_to_db(session_id, ticker, price_history, trend, volatility):
    """Save market data to database"""
    db = get_db()
    if db:
        db.save_market_data(
            session_id=session_id,
            ticker=ticker,
            price_history=price_history,
            trend=trend,
            volatility=volatility,
        )


@traceable(name="Expert Marché")
def get_market_analysis(tickers, days_horizon=5, session_id=None):
    # Ensure tickers is always a list
    if isinstance(tickers, str):
        tickers = [tickers]

    reports = ""

    for ticker in tickers:
        time.sleep(3)
        ticker = ticker.upper().strip()

        stock = yf.Ticker(ticker)
        hist = stock.history(period="2wk")

        if hist.empty:
            reports += f"""
        [{ticker}]
        Reasoning:
        - Insufficient market data to assess trend or momentum
        Overall Bias: Neutral
        Prediction: Neutral
        Confidence: 0%
        """
            continue

        trend = (
            "Upward" if hist["Close"].iloc[-1] > hist["Close"].iloc[0] else "Downward"
        )
        volatility = hist["Close"].pct_change().std()

        # Prepare price history for database
        price_history = []
        for idx, row in hist.iterrows():
            price_history.append(
                {
                    "date": idx.isoformat(),
                    "open": float(row["Open"]),
                    "high": float(row["High"]),
                    "low": float(row["Low"]),
                    "close": float(row["Close"]),
                    "volume": int(row["Volume"]),
                }
            )

        # Save to database
        if session_id:
            save_market_to_db(
                session_id=session_id,
                ticker=ticker,
                price_history=price_history,
                trend=trend.lower(),
                volatility=float(volatility),
            )

        from langchain_openai import ChatOpenAI
        from langchain_core.prompts import ChatPromptTemplate
        from Models.schemas import ExpertOutput

        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a professional Market Structure Analyst. Analyze price action, trend, and volatility. Just predict; do not question the data."),
            ("user", "Analyze market data for {ticker} over {horizon} days:\n\nTrend: {trend}\nVolatility: {volatility:.4f}\nRecent Prices:\n{prices_str}")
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
                "trend": trend,
                "volatility": volatility,
                "prices_str": hist.tail(15).to_string()
            })
            reports += f"[{ticker}]\n**Reasoning:** {res.reasoning}\n**Overall Bias:** {res.direction.capitalize()}\n**Prediction:** {res.direction.capitalize()}\n**Confidence:** {res.confidence:.1f}%\n\n"
        except Exception as e:
            reports += f"[{ticker}]\n**Reasoning:** Error: {e}\n**Overall Bias:** Neutral\n**Prediction:** Neutral\n**Confidence:** 0%\n\n"

    return reports


if __name__ == "__main__":
    print(get_market_analysis(["AAPL", "TSLA"]))
