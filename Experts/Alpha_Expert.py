# import time
#
# # V2
#
# from google import genai
# import yfinance as yf
# import pandas_ta as ta
# from perplexipy import PerplexityClient
#
# # Initialize client
# # client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")
#
#
# # Perplexity Key
# key = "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"
# client = PerplexityClient(key = key)
#
# def get_alpha_analysis(tickers, days_horizon=5):
#     """Calculates Technical Indicators and generates a prediction for each ticker."""
#
#     # Ensure tickers is a list
#     if isinstance(tickers, str):
#         tickers = [tickers]
#
#     reports = ""
#
#     for ticker in tickers:
#         time.sleep(3)
#         ticker = ticker.upper().strip()
#
#         try:
#             stock = yf.Ticker(ticker)
#             df = stock.history(period="6mo")
#
#             if df.empty:
#                 reports += f"""
#                 [{ticker}]
#                 Reasoning:
#                 - Insufficient price data for technical analysis.
#                 Overall Bias: Neutral
#                 Prediction: Neutral
#                 Confidence: 0%
#                 """
#                 continue
#
#             # Technical indicators
#             df['RSI'] = ta.rsi(df['Close'], length=14)
#             df['SMA_50'] = ta.sma(df['Close'], length=50)
#
#             macd_df = ta.macd(df['Close'])
#             if macd_df is None:
#                 df['MACD'] = 0
#             else:
#                 macd_col = 'MACD_12_26_9'
#                 if macd_col in macd_df.columns:
#                     df['MACD'] = macd_df[macd_col]
#                 else:
#                     df['MACD'] = macd_df.iloc[:, 0]
#
#             latest = df.iloc[-1]
#
#             rsi_val = latest.get('RSI', 50)
#             sma_val = latest.get('SMA_50', latest['Close'])
#             macd_val = latest.get('MACD', 0)
#
#             prompt = f"""
#             You are a Technical Alpha Expert.
#
#             TASK:
#             You will analyze ONLY the technical indicators provided below for the ticker {ticker}.
#             Do NOT fetch any external data or assume anything beyond what is provided.
#
#             Use the indicators to predict price movement over the next {days_horizon} days.
#
#             Technical Indicators (Current):
#             - Price: {latest['Close']:.2f}
#             - RSI (14): {rsi_val:.2f} (Over 70 is overbought, under 30 is oversold)
#             - SMA (50): {sma_val:.2f}
#             - MACD: {macd_val:.4f}
#
#             OUTPUT FORMAT (STRICT):
#             [{ticker}]
#             Reasoning:
#             - RSI interpretation:
#             - Price vs SMA:
#             - MACD trend:
#             Overall Bias: [Bullish | Bearish | Neutral]
#             Prediction: [Rise | Fall | Neutral]
#             Confidence: [0–100%]
#
#             RULES:
#             - Return exactly ONE block per ticker.
#             - Do NOT repeat tickers.
#             - Do NOT invent additional information.
#             - Keep reasoning concise (max 3 bullet points).
#             - If RSI is oversold but trend is bearish, prediction can be a short-term bounce, but bias remains bearish.
#             """
#
#             # response = client.models.generate_content(
#             #     model="gemini-2.0-flash",
#             #     contents=prompt
#             # )
#
#             response = client.query(prompt)
#             reports += response.strip() + "\n\n"
#
#         except Exception as e:
#             reports += f"""
#     [{ticker}]
#     Reasoning:
#     - Alpha Expert Error: {str(e)}
#     Overall Bias: Neutral
#     Prediction: Neutral
#     Confidence: 0%
#     """
#
#     return reports
#
#
# if __name__ == "__main__":
#     print(get_alpha_analysis(["AAPL", "NVDA"]))


# v2 Integrade Enzo's part
import time
import numpy as np
import yfinance as yf
import pandas_ta as ta
from perplexipy import PerplexityClient

# Perplexity Key
key = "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"
client = PerplexityClient(key=key)


def get_alpha_analysis(tickers, days_horizon=5):
    """Calculates 10 Quantitative Alpha Factors and generates a prediction."""

    if isinstance(tickers, str):
        tickers = [tickers]

    reports = ""

    for ticker in tickers:
        time.sleep(2)  # Sleep to avoid rate limits
        ticker = ticker.upper().strip()

        try:
            stock = yf.Ticker(ticker)

            # 1. FETCH DATA (Changed from '6mo' to '1y' for Momentum calculation)
            df = stock.history(period="1y")

            # Fetch 'info' for Fundamental factors (PE, Beta, ROE)
            # Note: This can be slow. If it fails, we handle it gracefully.
            try:
                info = stock.info
            except:
                info = {}

            if df.empty:
                reports += f"[{ticker}]\nError: No price data found.\n"
                continue

            # --- 2. CALCULATE 10 ALPHA FACTORS (Friend's Logic) ---

            # A. Momentum (12-month return)
            # We use safe .get methods or checks to ensure we don't crash on new stocks
            try:
                mom_period = 252
                if len(df) >= mom_period:
                    momentum = (df['Close'].iloc[-1] / df['Close'].iloc[-mom_period]) - 1
                else:
                    momentum = (df['Close'].iloc[-1] / df['Close'].iloc[0]) - 1  # Fallback
            except:
                momentum = 0.0

            # B. Value (Inverse P/E or P/B)
            pb = info.get("priceToBook", np.nan)
            pe = info.get("trailingPE", np.nan)
            # Logic: Higher is "cheaper" (better value)
            if pb and not np.isnan(pb):
                value_score = 1 / pb
            elif pe and not np.isnan(pe):
                value_score = 1 / pe
            else:
                value_score = 0.0

            # C. Quality (ROE)
            quality = info.get("returnOnEquity", 0.0)

            # D. Volatility (Annualized Std Dev)
            returns = df['Close'].pct_change().dropna()
            volatility = returns.std() * np.sqrt(252)

            # E. Size (Log Market Cap)
            mktcap = info.get("marketCap", 0)
            size_factor = np.log(mktcap) if mktcap > 0 else 0

            # F. Growth (Earnings Growth)
            growth = info.get("earningsQuarterlyGrowth", 0.0)

            # G. Dividend Yield
            div_yield = info.get("dividendYield", 0.0)

            # Sanity check: If yield > 1.0 (100%), it's likely a raw number, not a decimal
            if div_yield > 1.0:
                div_yield = div_yield / 100.0


            if div_yield is None: div_yield = 0.0

            # H. Liquidity (Avg Dollar Volume)
            avg_vol = df['Volume'].tail(30).mean()
            avg_price = df['Close'].tail(30).mean()
            liquidity = avg_vol * avg_price

            # I. Earnings Revision (Target Price vs Current)
            target_mean = info.get("targetMeanPrice", np.nan)
            current_price = df['Close'].iloc[-1]
            if target_mean and not np.isnan(target_mean):
                earnings_revision = (target_mean / current_price) - 1
            else:
                earnings_revision = 0.0

            # J. Beta
            beta = info.get("beta", 1.0)  # Default to 1.0 (market beta) if missing

            # Calculate RSI/MACD just for extra context (optional, but good to keep)
            close_series = df['Close']
            rsi_series = ta.rsi(close_series, length=14)
            sma_series = ta.sma(close_series, length=50)
            
            rsi = rsi_series.iloc[-1] if rsi_series is not None and not rsi_series.isna().iloc[-1] else 50
            sma_50 = sma_series.iloc[-1] if len(df) > 50 and sma_series is not None and not sma_series.isna().iloc[-1] else current_price

            # --- 3. CONSTRUCT AI PROMPT ---

            prompt = f"""
            You are a Quantitative Alpha Expert.

            TASK:
            Analyze the following 10 Alpha Factors for {ticker}.
            Predict price movement for the next {days_horizon} days based on the "Factor Exposure".

            Alpha Factors (Quantitative Data):
            1. Momentum (1y Return): {momentum:.2%} (Positive is bullish trend)
            2. Value (Inverse Valuation): {value_score:.4f} (Higher is cheaper/better value)
            3. Quality (ROE): {quality:.2%} (Higher is better management)
            4. Volatility (Ann. StdDev): {volatility:.2%} (Lower is stable, Higher is risky)
            5. Size (Log Market Cap): {size_factor:.2f}
            6. Growth (EPS Growth): {growth:.2%}
            7. Dividend Yield: {div_yield:.2%}
            8. Liquidity (Avg $ Vol): ${liquidity:,.0f}
            9. Earnings Revision (Target Upside): {earnings_revision:.2%}
            10. Beta: {beta:.2f} (High beta = amplifies market moves)

            Technical Context:
            - Price: {current_price:.2f} (vs SMA50: {sma_50:.2f})
            - RSI: {rsi:.2f}

            OUTPUT FORMAT (STRICT):
            [{ticker}]
            Reasoning:
            - Factor Strengths: [Which factors are bullish? e.g. "Strong Momentum, High Quality"]
            - Factor Weaknesses: [Which factors are bearish? e.g. "High Valuation (Low Value), Negative Revisions"]
            - Quantitative Setup: [Summary of the math]
            Overall Bias: [Bullish | Bearish | Neutral]
            Prediction: [Rise | Fall | Neutral]
            Confidence: [0–100%]
            """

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