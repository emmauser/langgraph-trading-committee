import time
# V2

from google import genai
import yfinance as yf
from perplexipy import PerplexityClient

# client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")

# Perplexity Key
key = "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"
client = PerplexityClient(key = key)

def get_market_analysis(tickers, days_horizon=5):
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

        trend = "Upward" if hist['Close'].iloc[-1] > hist['Close'].iloc[0] else "Downward"
        volatility = hist['Close'].pct_change().std()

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

        response = client.query(prompt)

        reports += response.strip() + "\n\n"

    return reports


if __name__ == "__main__":
    print(get_market_analysis(["AAPL", "TSLA"]))
