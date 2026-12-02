"""MCP Server for Market Data & Technical Indicators (yfinance OHLCV, RSI, SMA, Volatility)."""

from typing import Any, Dict
import numpy as np
import yfinance as yf
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("market-mcp")


def _compute_rsi(closes, period: int = 14) -> float:
    if len(closes) < period + 1:
        return 50.0
    delta = closes.diff()
    gain = delta.clip(lower=0).rolling(window=period).mean()
    loss = (-delta.clip(upper=0)).rolling(window=period).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    val = rsi.iloc[-1]
    return round(float(val), 2) if not np.isnan(val) else 50.0


@mcp.tool()
def get_current_price(ticker: str) -> float:
    """Get the latest closing price for a stock ticker."""
    ticker = ticker.upper().strip()
    try:
        hist = yf.Ticker(ticker).history(period="5d")
        if not hist.empty:
            return round(float(hist["Close"].iloc[-1]), 4)
        return 0.0
    except Exception:
        return 0.0


@mcp.tool()
def get_market_technicals(ticker: str, period: str = "1mo") -> Dict[str, Any]:
    """Compute price action, trend, volatility, RSI(14), SMA20, and volume change for a ticker."""
    ticker = ticker.upper().strip()
    try:
        hist = yf.Ticker(ticker).history(period=period)
        if hist.empty or len(hist) < 2:
            return {"ticker": ticker, "error": "Insufficient market data"}

        closes = hist["Close"]
        volumes = hist["Volume"]
        current_price = float(closes.iloc[-1])
        start_price = float(closes.iloc[0])
        pct_change = ((current_price - start_price) / start_price) * 100 if start_price > 0 else 0.0
        volatility = float(closes.pct_change().std() or 0.0)
        sma20 = float(closes.tail(20).mean())
        rsi14 = _compute_rsi(closes, 14)
        avg_vol = float(volumes.mean()) if len(volumes) > 0 else 0.0
        last_vol = float(volumes.iloc[-1]) if len(volumes) > 0 else 0.0
        vol_ratio = (last_vol / avg_vol) if avg_vol > 0 else 1.0

        recent_bars = [
            {
                "date": idx.strftime("%Y-%m-%d"),
                "close": round(float(row["Close"]), 2),
                "volume": int(row["Volume"]),
            }
            for idx, row in hist.tail(7).iterrows()
        ]

        return {
            "ticker": ticker,
            "period": period,
            "current_price": round(current_price, 2),
            "period_return_pct": round(pct_change, 2),
            "trend": "upward" if pct_change > 0.5 else "downward" if pct_change < -0.5 else "flat",
            "daily_volatility": round(volatility, 4),
            "rsi_14": rsi14,
            "sma_20": round(sma20, 2),
            "price_vs_sma20": "above" if current_price >= sma20 else "below",
            "volume_ratio_vs_avg": round(vol_ratio, 2),
            "recent_bars": recent_bars,
        }
    except Exception as exc:
        return {"ticker": ticker, "error": str(exc)}


if __name__ == "__main__":
    mcp.run(transport="stdio")
