"""MCP Server for Quantitative Alpha Factors (deterministic Python computations)."""

from typing import Any, Dict
import numpy as np
import yfinance as yf
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("quant-mcp")


@mcp.tool()
def compute_alpha_factors(ticker: str) -> Dict[str, Any]:
    """Compute quantitative alpha factors (Momentum, Value, Quality, Volatility, Technicals, Beta) over 1 year."""
    ticker = ticker.upper().strip()
    try:
        tk = yf.Ticker(ticker)
        hist = tk.history(period="1y")
        if hist.empty or len(hist) < 20:
            return {"ticker": ticker, "error": "No price data found"}

        closes = hist["Close"]
        returns = closes.pct_change().dropna()
        current_price = float(closes.iloc[-1])

        mom_1y = ((current_price / float(closes.iloc[0])) - 1.0) * 100
        mom_3m = ((current_price / float(closes.iloc[-min(63, len(closes))])) - 1.0) * 100
        mom_1m = ((current_price / float(closes.iloc[-min(21, len(closes))])) - 1.0) * 100

        ann_vol = float(returns.std() * np.sqrt(252)) if len(returns) > 1 else 0.0
        ann_ret = float(returns.mean() * 252) if len(returns) > 1 else 0.0
        sharpe_proxy = (ann_ret - 0.02) / ann_vol if ann_vol > 0 else 0.0

        sma50 = float(closes.tail(50).mean())
        sma200 = float(closes.tail(200).mean())

        delta = closes.diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean()
        rs = gain / loss.replace(0, np.nan)
        rsi_series = 100 - (100 / (1 + rs))
        rsi_val = float(rsi_series.iloc[-1]) if not np.isnan(rsi_series.iloc[-1]) else 50.0

        info = tk.info or {}
        pe = info.get("trailingPE")
        pb = info.get("priceToBook")
        roe = info.get("returnOnEquity")
        margin = info.get("profitMargins")
        beta = info.get("beta", 1.0)

        value_score = round(1.0 / pe, 4) if pe and pe > 0 else 0.0
        quality_score = round(float(roe) * float(margin), 4) if roe is not None and margin is not None else 0.0

        return {
            "ticker": ticker,
            "momentum_1y_pct": round(mom_1y, 2),
            "momentum_3m_pct": round(mom_3m, 2),
            "momentum_1m_pct": round(mom_1m, 2),
            "annualized_volatility": round(ann_vol, 4),
            "sharpe_proxy": round(sharpe_proxy, 2),
            "rsi_14": round(rsi_val, 2),
            "price_vs_sma50_pct": round(((current_price / sma50) - 1.0) * 100, 2) if sma50 > 0 else 0.0,
            "sma50_above_sma200": sma50 > sma200,
            "value_score_inv_pe": value_score,
            "price_to_book": pb,
            "quality_score": quality_score,
            "beta": beta,
        }
    except Exception as exc:
        return {"ticker": ticker, "error": str(exc)}


if __name__ == "__main__":
    mcp.run(transport="stdio")
