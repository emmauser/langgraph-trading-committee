from google import genai
import yfinance as yf

client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")


def get_fundamental_analysis(ticker, days_horizon=5):
    """Fetches fundamental info and generates a prediction."""
    stock = yf.Ticker(ticker)
    info = stock.info

    # Extract key metrics safely
    fundamentals = {
        "Forward P/E": info.get('forwardPE', 'N/A'),
        "Market Cap": info.get('marketCap', 'N/A'),
        "Revenue Growth": info.get('revenueGrowth', 'N/A'),
        "Profit Margins": info.get('profitMargins', 'N/A'),
        "Sector": info.get('sector', 'N/A'),
        "Recommendation": info.get('recommendationKey', 'N/A')
    }

    prompt = f"""
    You are a Fundamental Analyst Expert.
    Instruction: Analyze the fundamental data for {ticker}.

    Fundamental Data:
    {fundamentals}

    Your response must strictly follow this format:
    Reasoning: [Analyze the valuation and growth metrics]
    Prediction: [Rise or Fall or Neutral]
    """

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )
    return response.text.strip()


if __name__ == "__main__":
    print(get_fundamental_analysis("AAPL"))