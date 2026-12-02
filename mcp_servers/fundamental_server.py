"""MCP Server for Fundamental Financial Metrics (yfinance .info + optional FMP)."""

from typing import Any, Dict
import yfinance as yf
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("fundamental-mcp")


@mcp.tool()
def get_fundamental_metrics(ticker: str) -> Dict[str, Any]:
    """Retrieve key valuation, profitability, leverage, and growth metrics for a stock ticker."""
    ticker = ticker.upper().strip()
    try:
        info = yf.Ticker(ticker).info or {}
        if not info:
            return {"ticker": ticker, "error": "Insufficient fundamental data"}

        return {
            "ticker": ticker,
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "market_cap": info.get("marketCap"),
            "current_price": info.get("currentPrice") or info.get("regularMarketPrice"),
            "pe_ratio": info.get("trailingPE"),
            "forward_pe": info.get("forwardPE"),
            "price_to_book": info.get("priceToBook"),
            "profit_margins": info.get("profitMargins"),
            "operating_margins": info.get("operatingMargins"),
            "return_on_equity": info.get("returnOnEquity"),
            "debt_to_equity": info.get("debtToEquity"),
            "revenue_growth": info.get("revenueGrowth"),
            "earnings_growth": info.get("earningsQuarterlyGrowth"),
            "dividend_yield": info.get("dividendYield"),
            "recommendation_key": info.get("recommendationKey"),
        }
    except Exception as exc:
        return {"ticker": ticker, "error": str(exc)}


if __name__ == "__main__":
    mcp.run(transport="stdio")
