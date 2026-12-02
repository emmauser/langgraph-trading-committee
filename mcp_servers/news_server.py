"""MCP Server for Financial News & Academic Research (DuckDuckGo, Yahoo Finance, FMP, OpenAlex)."""

import os
from typing import Any, Dict, List
import requests
import yfinance as yf
from ddgs import DDGS
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

mcp = FastMCP("news-mcp")


@mcp.tool()
def get_financial_news(ticker: str, max_results: int = 5) -> List[Dict[str, str]]:
    """Fetch recent financial news for a stock ticker from DuckDuckGo, Yahoo Finance, and FMP."""
    ticker = ticker.upper().strip()
    articles: List[Dict[str, str]] = []

    # 1. DuckDuckGo News
    try:
        with DDGS() as ddgs:
            results = list(ddgs.news(f"{ticker} stock news", max_results=max_results))
        for item in results:
            articles.append(
                {
                    "title": str(item.get("title", "")),
                    "source": str(item.get("source", "DuckDuckGo")),
                    "summary": str(item.get("body", ""))[:400],
                    "date": str(item.get("date", "")),
                }
            )
    except Exception as exc:
        articles.append({"title": "DuckDuckGo Error", "source": "DuckDuckGo", "summary": str(exc), "date": ""})

    # 2. Yahoo Finance News
    try:
        yf_news = yf.Ticker(ticker).news or []
        for item in yf_news[:max_results]:
            content = item.get("content", item) if isinstance(item, dict) else {}
            title = content.get("title", item.get("title", ""))
            provider = content.get("provider", {})
            source = provider.get("displayName", item.get("publisher", "Yahoo Finance")) if isinstance(provider, dict) else "Yahoo Finance"
            summary = content.get("summary", item.get("link", ""))
            if title:
                articles.append(
                    {
                        "title": str(title),
                        "source": str(source),
                        "summary": str(summary)[:400],
                        "date": str(content.get("pubDate", "")),
                    }
                )
    except Exception as exc:
        articles.append({"title": "Yahoo News Error", "source": "Yahoo Finance", "summary": str(exc), "date": ""})

    # 3. FMP News (optional if API key is configured)
    fmp_key = os.getenv("FINANCIAL_MODELING_PREP_API_KEY", "")
    if fmp_key:
        try:
            url = f"https://financialmodelingprep.com/api/v3/stock_news?tickers={ticker}&limit={max_results}&apikey={fmp_key}"
            resp = requests.get(url, timeout=8)
            if resp.status_code == 200:
                for item in resp.json():
                    articles.append(
                        {
                            "title": str(item.get("title", "")),
                            "source": str(item.get("site", "FMP")),
                            "summary": str(item.get("text", ""))[:400],
                            "date": str(item.get("publishedDate", "")),
                        }
                    )
        except Exception:
            pass

    return articles


@mcp.tool()
def get_academic_articles(ticker: str, max_results: int = 3) -> List[Dict[str, Any]]:
    """Search OpenAlex for recent academic papers mentioning the company or ticker."""
    ticker = ticker.upper().strip()
    try:
        url = f"https://api.openalex.org/works?search={ticker}+stock+finance&per-page={max_results}&sort=publication_year:desc"
        resp = requests.get(url, timeout=8)
        if resp.status_code != 200:
            return []
        results = resp.json().get("results", [])
        return [
            {
                "title": item.get("title", ""),
                "year": item.get("publication_year"),
                "cited_by_count": item.get("cited_by_count", 0),
            }
            for item in results
        ]
    except Exception as exc:
        return [{"error": str(exc)}]


if __name__ == "__main__":
    mcp.run(transport="stdio")
