from google import genai
import yfinance as yf
import pandas as pd

client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")


def get_market_analysis(ticker, days_horizon=5):
    """Fetches OHLCV data and generates a prediction."""
    stock = yf.Ticker(ticker)
    hist = stock.history(period="1mo")  # Get last month of data

    # Calculate simple stats for the prompt [cite: 129]
    min_close = hist['Close'].min()
    max_close = hist['Close'].max()
    current_close = hist['Close'].iloc[-1]
    trend = "Upward" if hist['Close'].iloc[-1] > hist['Close'].iloc[0] else "Downward"

    data_string = hist.tail(20).to_string()  # Last 20 days data

    prompt = f"""
    You are a Market Analyst Expert.
    Instruction: You are provided with historical OHLCV data of the past 20 days and statistics.
    Predict how the stock {ticker} will perform in the next {days_horizon} days.

    Statistics:
    - Current Price: {current_close}
    - 20-Day Low: {min_close}
    - 20-Day High: {max_close}
    - Overall Trend: {trend}

    Raw Data (Last 20 Days):
    {data_string}

    Your response must strictly follow this format:
    Reasoning: [Analyze the price action and volatility]
    Prediction: [Rise or Fall or Neutral]
    """

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )
    return response.text.strip()


if __name__ == "__main__":
    print(get_market_analysis("AAPL"))