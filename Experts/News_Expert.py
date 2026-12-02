# # v2.1
# # from google import genai
# from ddgs import DDGS
# from perplexipy import PerplexityClient
# import yfinance as yf
# import os
# from datetime import datetime
# import json
# from mistralai import Mistral
#
# # Initialize Gemini client (Optional/Commented out as in your original)
# # client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")
#
# # Perplexity Key
# # key = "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"
# # client = PerplexityClient(key=key)
#
# # Mitral Key
# key = "iX2LqoJdR3yVLmeO4kCPMSXnaUpICUQu"
# client = Mistral(api_key=key)
#
# # Database client
# _db = None
#
#
# def get_db():
#     """Lazy load database connection"""
#     global _db
#     if _db is None:
#         from Supabase.supabase_integration import TradingDatabase
#
#         supabase_url = os.getenv("SUPABASE_URL")
#         supabase_key = os.getenv("SUPABASE_KEY")
#         if supabase_url and supabase_key:
#             _db = TradingDatabase(supabase_url, supabase_key)
#     return _db
#
#
# def save_news_to_db(session_id, ticker, articles, tickers_related):
#     """Save news data to database"""
#     db = get_db()
#     if db:
#         db.save_news_data(
#             session_id=session_id,
#             ticker=ticker,
#             articles=articles,
#             tickers_related=tickers_related,
#         )
#
#
# def fetch_news(ticker, max_results=5):
#     """Fetch recent news from Yahoo Finance AND DuckDuckGo."""
#     news_text = ""
#
#     # --- SOURCE 1: Yahoo Finance ---
#     try:
#         yf_ticker = yf.Ticker(ticker)
#         # yfinance returns a list of dicts
#         yf_news = yf_ticker.news
#
#         if yf_news:
#             news_text += f"--- Source: Yahoo Finance ({ticker}) ---\n"
#             count = 0
#             for item in yf_news:
#                 if count >= max_results:
#                     break
#
#                 title = item.get("title", "No Title")
#                 publisher = item.get("publisher", "Unknown")
#                 # Some versions of yf return 'link', others 'url'
#                 link = item.get("link", item.get("url", ""))
#
#                 news_text += (
#                     f"- Title: {title}\n  Source: {publisher}\n  Link: {link}\n\n"
#                 )
#                 count += 1
#         else:
#             news_text += "--- Source: Yahoo Finance ---\nNo news found.\n\n"
#
#     except Exception as e:
#         news_text += f"--- Source: Yahoo Finance ---\nError fetching: {str(e)}\n\n"
#
#     # --- SOURCE 2: DuckDuckGo ---
#     try:
#         ddgs = DDGS()
#         results = ddgs.news(keywords=f"{ticker} stock news", max_results=max_results)
#
#         if results:
#             news_text += f"--- Source: DuckDuckGo ({ticker}) ---\n"
#             for item in results:
#                 title = item.get("title", "No Title")
#                 source = item.get("source", "Unknown Source")
#                 snippet = item.get("body", "No summary available.")
#
#                 news_text += (
#                     f"- Title: {title}\n  Source: {source}\n  Summary: {snippet}\n\n"
#                 )
#         else:
#             news_text += "--- Source: DuckDuckGo ---\nNo recent news found.\n"
#
#     except Exception as e:
#         news_text += f"--- Source: DuckDuckGo ---\nError fetching: {str(e)}\n"
#
#     return news_text
#
#
# def get_news_analysis(tickers, days_horizon=5, session_id=None):
#     all_news = ""
#     parsed_articles = []
#
#     for ticker in tickers:
#         # Rely on run.py for printing
#         ticker_news = fetch_news(ticker)
#         all_news += f"\n===== NEWS FOR {ticker} =====\n{ticker_news}\n"
#
#         # Parse articles for database storage
#         for line in ticker_news.split("\n"):
#             if "Title:" in line:
#                 parsed_articles.append({"title": line.split("Title:")[1].strip()})
#
#     # Save to database
#     if session_id:
#         save_news_to_db(
#             session_id=session_id,
#             ticker=tickers[0] if tickers else "",
#             articles=parsed_articles,
#             tickers_related=tickers,
#         )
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
#     - Note that news sources are combined (Yahoo & DuckDuckGo); look for recurring themes.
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
#     # response = client.query(prompt)
#
#     # return response.strip()
#
#     response = client.chat.complete(
#         model="mistral-small-latest",  # good balance quality/speed
#         messages=[
#             {"role": "user", "content": prompt}
#         ],
#     )
#
#     return response.choices[0].message.content.strip()
#
#
# if __name__ == "__main__":
#     tickers = ["AAPL", "TSLA"]
#     for ticker in tickers:
#         print(f"--- Testing {ticker} ---")
#         print(get_news_analysis([ticker]))  # Send as a list of 1
#         print("\n")


# v2.2 - DuckDuckGo Only
from ddgs import DDGS
import os
from perplexity import Perplexity
from langsmith import traceable
from Config.settings import PERPLEXITY_API_KEY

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


def save_news_to_db(session_id, ticker, articles, tickers_related):
    """Save news data to database"""
    db = get_db()
    if db:
        db.save_news_data(
            session_id=session_id,
            ticker=ticker,
            articles=articles,
            tickers_related=tickers_related,
        )


def fetch_news(ticker, max_results=5):
    """Fetch recent news via MCP (DuckDuckGo, Yahoo Finance, FMP)."""
    from Utils.mcp_client import mcp_client
    
    news_text = ""
    parsed_articles = []

    try:
        results = mcp_client.call_tool("search_financial_news", {"ticker": ticker, "max_results": max_results})

        if results and isinstance(results, list):
            news_text += f"--- News retrieved via MCP for {ticker} ---\n"
            for item in results:
                title = item.get("title", "No Title")
                source = item.get("source", "Unknown Source")
                snippet = item.get("summary", "No summary available.")

                news_text += (
                    f"- Title: {title}\n  Source: {source}\n  Summary: {snippet}\n\n"
                )
                parsed_articles.append(
                    {"title": title, "source": source, "summary": snippet}
                )
        else:
            news_text += "--- News MCP ---\nNo recent news found or error.\n"

    except Exception as e:
        news_text += f"--- News MCP ---\nError fetching: {str(e)}\n"

    # Print news for debug
    print(f"\n[DEBUG] News fetched for {ticker}:\n{news_text}\n")

    return news_text, parsed_articles


@traceable(name="Expert News")
def get_news_analysis(tickers, days_horizon=5, session_id=None):
    all_news = ""
    all_parsed_articles = []

    for ticker in tickers:
        ticker_news, parsed_articles = fetch_news(ticker)
        all_news += f"\n===== NEWS FOR {ticker} =====\n{ticker_news}\n"
        all_parsed_articles.extend(parsed_articles)

    # Save to database
    if session_id:
        save_news_to_db(
            session_id=session_id,
            ticker=tickers[0] if tickers else "",
            articles=all_parsed_articles,
            tickers_related=tickers,
        )

    from langchain_openai import ChatOpenAI
    from langchain_core.prompts import ChatPromptTemplate
    from Models.schemas import ExpertOutput

    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a professional financial news analyst. Predict performance based ONLY on the news."),
        ("user", "Analyze the news for {ticker} over {horizon} days:\n\nNEWS:\n{news}")
    ])

    api_key = os.getenv("PERPLEXITY_API_KEY", "")
    llm = ChatOpenAI(
        model="sonar",
        openai_api_key=api_key,
        openai_api_base="https://api.perplexity.ai",
        temperature=0.0
    ).with_structured_output(ExpertOutput)

    chain = prompt | llm
    reports = []
    for ticker in tickers:
        try:
            res = chain.invoke({"ticker": ticker, "horizon": days_horizon, "news": all_news})
            # Convert structured output to raw text to keep backwards compatibility with old run.py string parsing
            raw_text = f"[{ticker}]\n**Reasoning:** {res.reasoning}\n**Overall Bias:** {res.direction.capitalize()}\n**Prediction:** {res.direction.capitalize()}\n**Confidence:** {res.confidence:.1f}%"
            reports.append(raw_text)
        except Exception as e:
            reports.append(f"[{ticker}]\n**Reasoning:** Error: {e}\n**Overall Bias:** Neutral\n**Prediction:** Neutral\n**Confidence:** 0%")

    return "\n\n".join(reports)


if __name__ == "__main__":
    tickers = ["AAPL", "TSLA"]
    for ticker in tickers:
        print(f"--- Testing {ticker} ---")
        print(get_news_analysis([ticker]))
        print("\n")
