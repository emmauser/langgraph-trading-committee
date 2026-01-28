import time

# V2

from google import genai
import yfinance as yf
import pandas_ta as ta
from perplexipy import PerplexityClient

# Initialize client
# client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")


# Perplexity Key
key = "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"
client = PerplexityClient(key = key)

def get_alpha_analysis(tickers, days_horizon=5):
    """Calculates Technical Indicators and generates a prediction for each ticker."""

    # Ensure tickers is a list
    if isinstance(tickers, str):
        tickers = [tickers]

    reports = ""

    for ticker in tickers:
        time.sleep(3)
        ticker = ticker.upper().strip()

        try:
            stock = yf.Ticker(ticker)
            df = stock.history(period="6mo")

            if df.empty:
                reports += f"""
                [{ticker}]
                Reasoning:
                - Insufficient price data for technical analysis.
                Overall Bias: Neutral
                Prediction: Neutral
                Confidence: 0%
                """
                continue

            # Technical indicators
            df['RSI'] = ta.rsi(df['Close'], length=14)
            df['SMA_50'] = ta.sma(df['Close'], length=50)

            macd_df = ta.macd(df['Close'])
            if macd_df is None:
                df['MACD'] = 0
            else:
                macd_col = 'MACD_12_26_9'
                if macd_col in macd_df.columns:
                    df['MACD'] = macd_df[macd_col]
                else:
                    df['MACD'] = macd_df.iloc[:, 0]

            latest = df.iloc[-1]

            rsi_val = latest.get('RSI', 50)
            sma_val = latest.get('SMA_50', latest['Close'])
            macd_val = latest.get('MACD', 0)

            prompt = f"""
            You are a Technical Alpha Expert.
            
            TASK:
            You will analyze ONLY the technical indicators provided below for the ticker {ticker}.
            Do NOT fetch any external data or assume anything beyond what is provided.
            
            Use the indicators to predict price movement over the next {days_horizon} days.
            
            Technical Indicators (Current):
            - Price: {latest['Close']:.2f}
            - RSI (14): {rsi_val:.2f} (Over 70 is overbought, under 30 is oversold)
            - SMA (50): {sma_val:.2f}
            - MACD: {macd_val:.4f}
            
            OUTPUT FORMAT (STRICT):
            [{ticker}]
            Reasoning:
            - RSI interpretation:
            - Price vs SMA:
            - MACD trend:
            Overall Bias: [Bullish | Bearish | Neutral]
            Prediction: [Rise | Fall | Neutral]
            Confidence: [0–100%]
            
            RULES:
            - Return exactly ONE block per ticker.
            - Do NOT repeat tickers.
            - Do NOT invent additional information.
            - Keep reasoning concise (max 3 bullet points).
            - If RSI is oversold but trend is bearish, prediction can be a short-term bounce, but bias remains bearish.
            """

            # response = client.models.generate_content(
            #     model="gemini-2.0-flash",
            #     contents=prompt
            # )

            response = client.query(prompt)
            reports += response.strip() + "\n\n"

        except Exception as e:
            reports += f"""
    [{ticker}]
    Reasoning:
    - Alpha Expert Error: {str(e)}
    Overall Bias: Neutral
    Prediction: Neutral
    Confidence: 0%
    """

    return reports


if __name__ == "__main__":
    print(get_alpha_analysis(["AAPL", "NVDA"]))
