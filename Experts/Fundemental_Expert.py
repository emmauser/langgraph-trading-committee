# v3
import requests
import yfinance as yf
from perplexipy import PerplexityClient

# --- CONFIGURATION ---
# Your Working Key
FMP_API_KEY = "t12ckBdP55XCoAIgyeR2Kz5svZ5aMUhm"

# Perplexity Key
key = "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"
client = PerplexityClient(key=key)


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
            "Source": "FMP (Stable Quote)"
        }
    except Exception as e:
        print(f"⚠️ FMP Connection Failed: {str(e)}")
        return None


def get_fundamental_analysis(tickers, days_horizon=5):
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
                "Sector": info.get("sector", "N/A")
            }
        except:
            yf_data = {"P/E Ratio": "N/A", "Debt/Equity": "N/A"}

        # 3. MERGE DATA (Prefer FMP for Cap/Price, Yahoo for Ratios)
        final_data = {
            "Market Cap": fmp_data["Market Cap"] if fmp_data else yf_data.get("marketCap", "N/A"),
            "Price": fmp_data["Price"] if fmp_data else "Check Market Expert",
            "P/E Ratio": yf_data.get("P/E Ratio"),
            "Debt/Equity": yf_data.get("Debt/Equity"),
            "Revenue Growth": yf_data.get("Revenue Growth"),
            "Source": f"{fmp_data['Source']} + Yahoo" if fmp_data else "Yahoo Only"
        }

        # 4. GENERATE REPORT
        prompt = f"""
        You are a Fundamental Analyst Expert.

        TASK: 
        Analyze the fundamental health of {ticker}.

        DATA:
        - Source: {final_data['Source']}
        - Market Cap: {final_data['Market Cap']}
        - P/E Ratio: {final_data['P/E Ratio']} (Benchmark: Tech ~25-30)
        - Debt/Equity: {final_data['Debt/Equity']} (Risk if > 200)
        - Revenue Growth: {final_data['Revenue Growth']}

        OUTPUT FORMAT (STRICT):
        [{ticker}]
        Reasoning:
        - Valuation (P/E vs Growth):
        - Financial Health (Debt/Cash):
        Overall Bias: [Bullish | Bearish | Neutral]
        Prediction: [Rise | Fall | Neutral]
        Confidence: [0-100%]
        """

        response = client.query(prompt)
        reports += response.strip() + "\n\n"

    return reports


if __name__ == "__main__":
    print(get_fundamental_analysis(["AAPL"]))