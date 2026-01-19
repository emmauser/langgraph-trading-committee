from google import genai
import yfinance as yf
import pandas_ta as ta

# Initialize client
client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")


def get_alpha_analysis(ticker, days_horizon=5):
    """Calculates Technical Indicators and generates a prediction."""
    try:
        # FIX 1: Use .history() instead of .download() for cleaner data
        stock = yf.Ticker(ticker)
        df = stock.history(period="6mo")

        # FIX 2: Check if data is empty
        if df.empty:
            return f"Error: No price data found for {ticker}."

        # Calculate Indicators (Alphas) safely
        # RSI
        df['RSI'] = ta.rsi(df['Close'], length=14)

        # SMA
        df['SMA_50'] = ta.sma(df['Close'], length=50)

        # MACD - FIX 3: Calculate separately and check for None
        macd_df = ta.macd(df['Close'])
        if macd_df is None:
            df['MACD'] = 0  # Fallback if calculation fails
        else:
            # pandas_ta returns columns like MACD_12_26_9, MACDh_..., MACDs_...
            # We grab the main MACD line. The name depends on params (default 12, 26, 9)
            macd_col = 'MACD_12_26_9'
            if macd_col in macd_df.columns:
                df['MACD'] = macd_df[macd_col]
            else:
                df['MACD'] = macd_df.iloc[:, 0]  # Grab first column if name mismatch

        # Get latest values for the prompt
        latest = df.iloc[-1]

        # Handle cases where indicators might still be NaN (e.g., if not enough data)
        rsi_val = latest.get('RSI', 50)
        sma_val = latest.get('SMA_50', latest['Close'])
        macd_val = latest.get('MACD', 0)

        prompt = f"""
        You are a Technical Alpha Expert.
        Instruction: Analyze the following technical indicators for {ticker} to predict the price movement for the next {days_horizon} days.

        Technical Indicators (Current):
        - Price: {latest['Close']:.2f}
        - RSI (14): {rsi_val:.2f} (Over 70 is overbought, under 30 is oversold)
        - SMA (50): {sma_val:.2f}
        - MACD: {macd_val:.4f}

        Your response must strictly follow this format:
        Reasoning: [Interpret the indicators combined]
        Prediction: [Rise or Fall or Neutral]
        """

        # Call LLM
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        return response.text.strip()

    except Exception as e:
        return f"Alpha Expert Error: {str(e)}"


if __name__ == "__main__":
    print(get_alpha_analysis("AAPL"))