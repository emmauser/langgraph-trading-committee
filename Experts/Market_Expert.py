import time
# V2

from google import genai
import yfinance as yf
from perplexity import Perplexity
import os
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

        prompt = f"""
        You are a Market Structure Analyst.
        
        TASK:
        Analyze recent price action and volatility for {ticker}
        to predict movement over the next {days_horizon} days.
        
        Data:
        - Trend: {trend}
        - Volatility (std): {volatility:.4f}
        - Recent Prices:
        {hist.tail(15).to_string()}
        
        RULES:
        - Analyze ONLY this ticker.
        - Return EXACTLY ONE analysis block.
        - Do NOT repeat or invent tickers.
        
        Keep reasoning concise and technical.
        Maximum 3 bullet points.
        Avoid adjectives and repetition.
        Base confidence on signal clarity.
        
        OUTPUT FORMAT (STRICT):
        
        [{ticker}]
        Reasoning:
        - Trend analysis:
        - Volatility assessment:
        - Momentum signals:
        Overall Bias: [Bullish | Bearish | Neutral]
        Prediction: [Rise | Fall | Neutral]
        Confidence: [0–100%]
        """

        # response = client.models.generate_content(
        #     model="gemini-2.0-flash",
        #     contents=prompt
        # )

        response = client.chat.completions.create(
            model="sonar", messages=[{"role": "user", "content": prompt}]
        )

        reports += response.choices[0].message.content.strip() + "\n\n"

    return reports


if __name__ == "__main__":
    print(get_market_analysis(["AAPL", "TSLA"]))
