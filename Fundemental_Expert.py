# V2

from google import genai
import yfinance as yf
from perplexipy import PerplexityClient

# client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")

# Perplexity Key
key = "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"
client = PerplexityClient(key = key)

def get_fundamental_analysis(tickers, days_horizon=5):
    reports = ""

    for ticker in tickers:
        stock = yf.Ticker(ticker)

        # Basic info
        fast_info = stock.fast_info

        # Financials
        info = {
            "Market Cap": fast_info.get("market_cap", "N/A"),
            "Forward P/E": fast_info.get("forward_pe", "N/A"),
            "52 Week High": fast_info.get("year_high", "N/A"),
            "52 Week Low": fast_info.get("year_low", "N/A"),
            "Sector": stock.info.get("sector", "N/A"),
            "Recommendation": stock.info.get("recommendationKey", "N/A"),
        }

        # Get revenue growth if possible
        try:
            financials = stock.financials
            revenue = financials.loc["Total Revenue"].iloc[0]
            prev_revenue = financials.loc["Total Revenue"].iloc[1]
            revenue_growth = (revenue - prev_revenue) / prev_revenue
            info["Revenue Growth"] = round(revenue_growth * 100, 2)
        except Exception:
            info["Revenue Growth"] = "N/A"

        prompt = f"""
        You are a Fundamental Analyst Expert.
        TASK: Analyze the fundamental data for {ticker} and predict the stock movement for the next {days_horizon} days.

        Fundamental Data:
        - Market Cap: {info['Market Cap']}
        - Forward P/E: {info['Forward P/E']}
        - Revenue Growth: {info['Revenue Growth']}
        - Sector: {info['Sector']}
        - Recommendation: {info['Recommendation']}
        - 52W High: {info['52 Week High']}
        - 52W Low: {info['52 Week Low']}

        RULES:
        1) If data is missing, mention it.
        2) Provide a short valuation summary.
        3) Provide growth analysis.
        4) Provide overall sentiment and prediction.

        OUTPUT FORMAT (STRICT):
        [{ticker}]
        Reasoning:
        - Valuation:
        - Growth:
        - Market Sentiment:
        Prediction: [Rise | Fall | Neutral]
        Confidence: [0-100%]
        """

        # response = client.models.generate_content(
        #     model="gemini-2.0-flash",
        #     contents=prompt
        # )

        response = client.query(prompt)
        reports += response.strip() + "\n\n"

    return reports


if __name__ == "__main__":
    tickers = ["AAPL", "TSLA"]
    print(get_fundamental_analysis(tickers))
