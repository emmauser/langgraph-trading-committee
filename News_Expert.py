# # V2
# from google import genai
# from duckduckgo_search import DDGS
# from perplexipy import PerplexityClient
#
# # Initialize Gemini client
# # client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")
#
# # Perplexity Key
# key = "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"
# client = PerplexityClient(key = key)
#
#
# def fetch_news(ticker, max_results=10):
#     """Fetch recent news for a single ticker."""
#     news_text = ""
#
#     try:
#         results = DDGS().news(
#             keywords=f"{ticker} stock news",
#             max_results=max_results
#         )
#
#         if results:
#             for item in results:
#                 title = item.get("title", "No Title")
#                 source = item.get("source", "Unknown Source")
#                 snippet = item.get("body", "No summary available.")
#
#                 news_text += (
#                     f"- Title: {title}\n"
#                     f"  Source: {source}\n"
#                     f"  Summary: {snippet}\n\n"
#                 )
#         else:
#             news_text = "No recent news found."
#
#     except Exception as e:
#         news_text = f"Error fetching news: {str(e)}"
#
#     return news_text
#
#
# def get_news_analysis(tickers, days_horizon=5):
#     all_news = ""
#
#     for ticker in tickers:
#         print(f"Fetching news for {ticker}...")
#         ticker_news = fetch_news(ticker)
#         all_news += f"\n===== NEWS FOR {ticker} =====\n{ticker_news}\n"
#
#     prompt = f"""
#     You are a professional financial news analyst.
#
#     TASK:
#     Analyze the provided news for EACH ticker and predict expected short-term performance
#     over the next {days_horizon} days.
#
#     RULES:
#     - Use ONLY the provided news.
#     - Do NOT assume or fetch missing information.
#     - If news is weak or irrelevant, state Neutral.
#
#     OUTPUT FORMAT (STRICT, repeat per ticker):
#
#     [TICKER]
#     Reasoning:
#     - Key positive catalysts:
#     - Key negative risks:
#     - Market sentiment:
#     Overall Bias: [Bullish | Bearish | Neutral]
#     Prediction: [Rise | Fall | Neutral]
#     Confidence: [0–100%]
#
#     NEWS:
#     {all_news}
#     """
#
#     # response = client.models.generate_content(
#     #     model="gemini-2.0-flash",
#     #     contents=prompt
#     # )
#
#     response = client.query(prompt)
#
#     return response.strip()
#
#
# if __name__ == "__main__":
#     tickers = ["AAPL", "TSLA"]
#     print(get_news_analysis(tickers))
#

# v2.1
from google import genai
from ddgs import DDGS
from perplexipy import PerplexityClient
import yfinance as yf

# Initialize Gemini client (Optional/Commented out as in your original)
# client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")

# Perplexity Key
key = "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"
client = PerplexityClient(key=key)


def fetch_news(ticker, max_results=5):
    """Fetch recent news from Yahoo Finance AND DuckDuckGo."""
    news_text = ""

    # --- SOURCE 1: Yahoo Finance ---
    try:
        yf_ticker = yf.Ticker(ticker)
        # yfinance returns a list of dicts
        yf_news = yf_ticker.news

        if yf_news:
            news_text += f"--- Source: Yahoo Finance ({ticker}) ---\n"
            count = 0
            for item in yf_news:
                if count >= max_results: break

                title = item.get("title", "No Title")
                publisher = item.get("publisher", "Unknown")
                # Some versions of yf return 'link', others 'url'
                link = item.get("link", item.get("url", ""))

                news_text += (
                    f"- Title: {title}\n"
                    f"  Source: {publisher}\n"
                    f"  Link: {link}\n\n"
                )
                count += 1
        else:
            news_text += "--- Source: Yahoo Finance ---\nNo news found.\n\n"

    except Exception as e:
        news_text += f"--- Source: Yahoo Finance ---\nError fetching: {str(e)}\n\n"

    # --- SOURCE 2: DuckDuckGo ---
    try:
        ddgs = DDGS()
        results = ddgs.news(
            keywords=f"{ticker} stock news",
            max_results=max_results
        )

        if results:
            news_text += f"--- Source: DuckDuckGo ({ticker}) ---\n"
            for item in results:
                title = item.get("title", "No Title")
                source = item.get("source", "Unknown Source")
                snippet = item.get("body", "No summary available.")

                news_text += (
                    f"- Title: {title}\n"
                    f"  Source: {source}\n"
                    f"  Summary: {snippet}\n\n"
                )
        else:
            news_text += "--- Source: DuckDuckGo ---\nNo recent news found.\n"

    except Exception as e:
        news_text += f"--- Source: DuckDuckGo ---\nError fetching: {str(e)}\n"

    return news_text


def get_news_analysis(tickers, days_horizon=5):
    all_news = ""

    for ticker in tickers:
        print(f"Fetching news for {ticker}...")
        ticker_news = fetch_news(ticker)
        all_news += f"\n===== NEWS FOR {ticker} =====\n{ticker_news}\n"

    prompt = f"""
    You are a professional financial news analyst.

    TASK:
    Analyze the provided news for EACH ticker and predict expected short-term performance
    over the next {days_horizon} days.

    RULES:
    - Use ONLY the provided news.
    - Do NOT assume or fetch missing information.
    - If news is weak or irrelevant, state Neutral.
    - Note that news sources are combined (Yahoo & DuckDuckGo); look for recurring themes.

    OUTPUT FORMAT (STRICT, repeat per ticker):

    [TICKER]
    Reasoning:
    - Key positive catalysts:
    - Key negative risks:
    - Market sentiment:
    Overall Bias: [Bullish | Bearish | Neutral]
    Prediction: [Rise | Fall | Neutral]
    Confidence: [0–100%]

    NEWS:
    {all_news}
    """

    # response = client.models.generate_content(
    #     model="gemini-2.0-flash",
    #     contents=prompt
    # )

    response = client.query(prompt)

    return response.strip()


if __name__ == "__main__":
    tickers = ["AAPL", "TSLA"]
    for ticker in tickers:
        print(f"--- Testing {ticker} ---")
        print(get_news_analysis([ticker]))  # Send as a list of 1
        print("\n")