# v2 Integrade Enzo's part
import time
import numpy as np
import yfinance as yf
from langsmith import traceable
try:
    import pandas_ta as ta
except ImportError:
    # Fallback implementations using pandas
    class _TAFallback:
        @staticmethod
        def rsi(series, length=14):
            # Calculate RSI using the classic formula
            delta = series.diff()
            up = delta.clip(lower=0)
            down = -delta.clip(upper=0)
            roll_up = up.ewm(alpha=1/length, adjust=False).mean()
            roll_down = down.ewm(alpha=1/length, adjust=False).mean()
            rs = roll_up / (roll_down + 1e-10)
            rsi = 100 - (100 / (1 + rs))
            return rsi
        
        @staticmethod
        def sma(series, length=50):
            return series.rolling(window=length).mean()
        
        @staticmethod
        def macd(series, fast=12, slow=26, signal=9):
            fast_ema = series.ewm(span=fast, adjust=False).mean()
            slow_ema = series.ewm(span=slow, adjust=False).mean()
            macd_line = fast_ema - slow_ema
            signal_line = macd_line.ewm(span=signal, adjust=False).mean()
            histogram = macd_line - signal_line
            return {
                "MACD": macd_line,
                "Signal": signal_line,
                "Histogram": histogram,
            }
    
    ta = _TAFallback
from perplexity import Perplexity
import os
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


def save_alpha_to_db(session_id, ticker, alpha_factors):
    """Save alpha data to database"""
    db = get_db()
    if db:
        db.save_alpha_data(
            session_id=session_id,
            ticker=ticker,
            alpha_factors=alpha_factors,
        )


@traceable(name="Expert Alpha")
def get_alpha_analysis(tickers, days_horizon=5, session_id=None):
    """Calculates 10 Quantitative Alpha Factors and generates a prediction."""

    if isinstance(tickers, str):
        tickers = [tickers]

    reports = ""

    for ticker in tickers:
        time.sleep(2)  # Sleep to avoid rate limits
        ticker = ticker.upper().strip()

        try:
            stock = yf.Ticker(ticker)

            # 1. FETCH DATA (Changed from '6mo' to '1y' for Momentum calculation)
            df = stock.history(period="1y")

            # Fetch 'info' for Fundamental factors (PE, Beta, ROE)
            # Note: This can be slow. If it fails, we handle it gracefully.
            try:
                info = stock.info
            except:
                info = {}

            if df.empty:
                reports += f"[{ticker}]\nError: No price data found.\n"
                continue

            # --- 2. CALCULATE 10 ALPHA FACTORS (Friend's Logic) ---

            # A. Momentum (12-month return)
            # We use safe .get methods or checks to ensure we don't crash on new stocks
            try:
                mom_period = 252
                if len(df) >= mom_period:
                    momentum = (
                        df["Close"].iloc[-1] / df["Close"].iloc[-mom_period]
                    ) - 1
                else:
                    momentum = (
                        df["Close"].iloc[-1] / df["Close"].iloc[0]
                    ) - 1  # Fallback
            except:
                momentum = 0.0

            # B. Value (Inverse P/E or P/B)
            pb = info.get("priceToBook", np.nan)
            pe = info.get("trailingPE", np.nan)
            # Logic: Higher is "cheaper" (better value)
            if pb and not np.isnan(pb):
                value_score = 1 / pb
            elif pe and not np.isnan(pe):
                value_score = 1 / pe
            else:
                value_score = 0.0

            # C. Quality (ROE)
            quality = info.get("returnOnEquity", 0.0)

            # D. Volatility (Annualized Std Dev)
            returns = df["Close"].pct_change().dropna()
            volatility = returns.std() * np.sqrt(252)

            # E. Size (Log Market Cap)
            mktcap = info.get("marketCap", 0)
            size_factor = np.log(mktcap) if mktcap > 0 else 0

            # F. Growth (Earnings Growth)
            growth = info.get("earningsQuarterlyGrowth", 0.0)

            # G. Dividend Yield
            div_yield = info.get("dividendYield", 0.0)

            # Sanity check: If yield > 1.0 (100%), it's likely a raw number, not a decimal
            if div_yield > 1.0:
                div_yield = div_yield / 100.0

            if div_yield is None:
                div_yield = 0.0

            # H. Liquidity (Avg Dollar Volume)
            avg_vol = df["Volume"].tail(30).mean()
            avg_price = df["Close"].tail(30).mean()
            liquidity = avg_vol * avg_price

            # I. Earnings Revision (Target Price vs Current)
            target_mean = info.get("targetMeanPrice", np.nan)
            current_price = df["Close"].iloc[-1]
            if target_mean and not np.isnan(target_mean):
                earnings_revision = (target_mean / current_price) - 1
            else:
                earnings_revision = 0.0

            # J. Beta
            beta = info.get("beta", 1.0)  # Default to 1.0 (market beta) if missing

            # Calculate RSI/MACD just for extra context (optional, but good to keep)
            close_series = df["Close"]
            rsi_series = ta.rsi(close_series, length=14)
            sma_series = ta.sma(close_series, length=50)

            rsi = (
                rsi_series.iloc[-1]
                if rsi_series is not None and not rsi_series.isna().iloc[-1]
                else 50
            )
            sma_50 = (
                sma_series.iloc[-1]
                if len(df) > 50
                and sma_series is not None
                and not sma_series.isna().iloc[-1]
                else current_price
            )

            # --- 3. CONSTRUCT AI PROMPT ---

            # Build alpha factors dict for database
            alpha_factors = {
                "momentum": {"1y": float(momentum)},
                "technical": {"rsi_14": float(rsi), "sma_50": float(sma_50)},
                "fundamentals": {
                    "pe_ratio": float(pe) if pe and not np.isnan(pe) else None,
                    "pb_ratio": float(pb) if pb and not np.isnan(pb) else None,
                    "roe": float(quality),
                    "growth": float(growth),
                },
                "volume": {"liquidity": float(liquidity)},
                "metadata": {
                    "current_price": float(current_price),
                    "beta": float(beta),
                    "volatility": float(volatility),
                },
            }

            # Save to database
            if session_id:
                save_alpha_to_db(
                    session_id=session_id,
                    ticker=ticker,
                    alpha_factors=alpha_factors,
                )

            from langchain_openai import ChatOpenAI
            from langchain_core.prompts import ChatPromptTemplate
            from Models.schemas import ExpertOutput

            prompt = ChatPromptTemplate.from_messages([
                ("system", "You are a Quantitative Alpha Expert. Analyze factor-based quantitative signals (Momentum, Value, Quality, Volatility, Beta)."),
                ("user", "Analyze the quantitative factors for {ticker} over {horizon} days:\n\nMomentum: {momentum:.2%}\nValue Score: {val_score:.4f}\nQuality (ROE): {quality:.2%}\nVolatility: {volatility:.2%}\nGrowth: {growth:.2%}\nBeta: {beta:.2f}")
            ])

            api_key = os.getenv("PERPLEXITY_API_KEY", "")
            llm = ChatOpenAI(
                model="sonar",
                openai_api_key=api_key,
                openai_api_base="https://api.perplexity.ai",
                temperature=0.0
            ).with_structured_output(ExpertOutput)

            chain = prompt | llm
            try:
                res = chain.invoke({
                    "ticker": ticker,
                    "horizon": days_horizon,
                    "momentum": momentum,
                    "val_score": value_score,
                    "quality": quality,
                    "volatility": volatility,
                    "growth": growth,
                    "beta": beta
                })
                reports += f"[{ticker}]\n**Reasoning:** {res.reasoning}\n**Overall Bias:** {res.direction.capitalize()}\n**Prediction:** {res.direction.capitalize()}\n**Confidence:** {res.confidence:.1f}%\n\n"
            except Exception as e:
                reports += f"[{ticker}]\n**Reasoning:** Error: {e}\n**Overall Bias:** Neutral\n**Prediction:** Neutral\n**Confidence:** 0%\n\n"

        except Exception as e:
            reports += f"""
            [{ticker}]
            Reasoning:
            - Alpha Expert Error: {str(e)}
            Overall Bias: Neutral
            Prediction: Neutral
            Confidence: 0%
            """

    return reports


if __name__ == "__main__":
    print(get_alpha_analysis(["AAPL", "NVDA"]))
