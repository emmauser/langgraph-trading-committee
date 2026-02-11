# """
# Advanced Alpha Expert with Enhanced Features
# Includes sentiment analysis, options flow, insider trading patterns, and 10+ quantitative factors
# """
# import time
# import numpy as np
# import pandas as pd
# import yfinance as yf
# import pandas_ta as ta
# from perplexipy import PerplexityClient
# from datetime import datetime, timedelta
# import requests
# from typing import Dict, List, Tuple
# import json
# import re
#
# # Real-time data integration (optional)
# if not _realtime_warning_shown:
#     try:
#         from realtime_data import data_pipeline
#
#         print("✅ Real-time data pipeline loaded")
#         _realtime_warning_shown = True
#     except ImportError:
#         data_pipeline = None
#         print("⚠️ Real-time data pipeline not available, using fallback sentiment analysis")
#         _realtime_warning_shown = True
#
# # Perplexity Key
# key = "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"
# client = PerplexityClient(key=key)
#
#
# class AdvancedAlphaExpert:
#     def __init__(self):
#         self.sentiment_cache = {}
#         self.options_cache = {}
#         self.insider_cache = {}
#         self.realtime_data = data_pipeline
#
#     def calculate_advanced_alpha_factors(self, ticker: str) -> Dict:
#         """Calculate 15+ advanced alpha factors including sentiment and options data"""
#         try:
#             stock = yf.Ticker(ticker)
#             df = stock.history(period="2y")  # Extended history for better calculations
#
#             if df.empty:
#                 return {"error": "No price data found"}
#
#             info = stock.info
#             current_price = df['Close'].iloc[-1]
#
#             # FIX: Define close_series for calculations
#             close_series = df['Close']
#
#             # === ENHANCED ALPHA FACTORS ===
#
#             # 1. Momentum Factors (Multiple Timeframes)
#             momentum_1m = self._calculate_momentum(df, 21)  # 1 month
#             momentum_3m = self._calculate_momentum(df, 63)  # 3 months
#             momentum_6m = self._calculate_momentum(df, 126)  # 6 months
#             momentum_1y = self._calculate_momentum(df, 252)  # 1 year
#
#             # 2. Technical Indicators
#             rsi_14 = self._calculate_rsi(close_series, 14)
#             rsi_30 = self._calculate_rsi(close_series, 30)
#             macd_signal = self._calculate_macd_signal(close_series)
#
#             # 3. Volatility Metrics
#             historical_vol = self._calculate_volatility(df['Close'], 20)
#             volatility_regime = self._calculate_volatility_regime(historical_vol)
#
#             # 4. Volume Analysis
#             volume_trend = self._calculate_volume_trend(df)
#             relative_volume = self._calculate_relative_volume(df)
#
#             # 5. Price Patterns
#             support_resistance = self._calculate_support_resistance(df)
#             price_position = self._calculate_price_position(df, current_price)
#
#             # 6. Value Factors
#             pe_ratio = info.get('forwardPE', info.get('trailingPE', np.nan))
#             pb_ratio = info.get('priceToBook', np.nan)
#             ps_ratio = info.get('priceToSalesTrailing12Months', np.nan)
#             ev_ebitda = info.get('enterpriseToEbitda', np.nan)
#
#             # 7. Quality Factors
#             roe = info.get('returnOnEquity', 0)
#             roa = info.get('returnOnAssets', 0)
#             profit_margin = info.get('profitMargins', 0)
#             debt_to_equity = info.get('debtToEquity', 0)
#
#             # 8. Growth Factors
#             revenue_growth = info.get('revenueGrowth', 0)
#             earnings_growth = info.get('earningsGrowth', 0)
#             earnings_growth_quarterly = info.get('earningsQuarterlyGrowth', 0)
#
#             # 9. Sentiment Analysis (from news)
#             sentiment_score = self._get_sentiment_analysis(ticker)
#
#             # 10. Options Flow Analysis
#             options_signal = self._analyze_options_flow(ticker, stock)
#
#             # 11. Insider Trading Patterns
#             insider_signal = self._analyze_insider_trading(ticker)
#
#             # 12. Institutional Ownership
#             institutional_ownership = info.get('institutionalHolders', [])
#             inst_ownership_pct = sum(
#                 holder['percentage'] for holder in institutional_ownership) if institutional_ownership else 0
#
#             # 13. Short Interest
#             short_interest = info.get('shortPercentOfFloat', 0)
#             days_to_cover = info.get('shortRatio', 0)
#
#             # 14. Analyst Estimates
#             target_price = info.get('targetMeanPrice', current_price)
#             analyst_recommendation = info.get('recommendationKey', 'hold')
#             # Handle case where target_price is None or NaN
#             if target_price and not pd.isna(target_price) and current_price:
#                 price_target_upside = (target_price / current_price) - 1
#             else:
#                 price_target_upside = 0.0
#
#             # 15. Earnings Calendar
#             next_earnings_date = info.get('nextEarningsDate')
#             earnings_surprise_history = self._get_earnings_surprise_history(ticker)
#
#             return {
#                 'momentum': {
#                     '1m': momentum_1m,
#                     '3m': momentum_3m,
#                     '6m': momentum_6m,
#                     '1y': momentum_1y
#                 },
#                 'technical': {
#                     'rsi_14': rsi_14,
#                     'rsi_30': rsi_30,
#                     'macd_signal': macd_signal,
#                     'historical_vol': historical_vol,
#                     'volatility_regime': volatility_regime
#                 },
#                 'volume': {
#                     'trend': volume_trend,
#                     'relative_volume': relative_volume
#                 },
#                 'price_patterns': {
#                     'support_resistance': support_resistance,
#                     'price_position': price_position
#                 },
#                 'fundamentals': {
#                     'pe_ratio': pe_ratio,
#                     'pb_ratio': pb_ratio,
#                     'ps_ratio': ps_ratio,
#                     'ev_ebitda': ev_ebitda,
#                     'roe': roe,
#                     'roa': roa,
#                     'profit_margin': profit_margin,
#                     'debt_to_equity': debt_to_equity,
#                     'revenue_growth': revenue_growth,
#                     'earnings_growth': earnings_growth,
#                     'earnings_growth_quarterly': earnings_growth_quarterly
#                 },
#                 'sentiment': sentiment_score,
#                 'options': options_signal,
#                 'insider': insider_signal,
#                 'institutional': {
#                     'ownership_pct': inst_ownership_pct,
#                     'short_interest': short_interest,
#                     'days_to_cover': days_to_cover
#                 },
#                 'analyst': {
#                     'target_price': target_price,
#                     'recommendation': analyst_recommendation,
#                     'price_target_upside': price_target_upside
#                 },
#                 'earnings': {
#                     'next_date': next_earnings_date,
#                     'surprise_history': earnings_surprise_history
#                 },
#                 'metadata': {
#                     'current_price': current_price,
#                     'market_cap': info.get('marketCap', 0),
#                     'sector': info.get('sector', 'Unknown'),
#                     'beta': info.get('beta', 1.0)
#                 }
#             }
#
#         except Exception as e:
#             return {"error": f"Error calculating alpha factors: {str(e)}"}
#
#     def _calculate_momentum(self, df: pd.DataFrame, period: int) -> float:
#         """Calculate momentum over specified period"""
#         if len(df) < period + 1:
#             return 0.0
#         return (df['Close'].iloc[-1] / df['Close'].iloc[-period - 1]) - 1
#
#     def _calculate_rsi(self, close_series: pd.Series, period: int) -> float:
#         """Calculate RSI with proper type handling"""
#         if len(close_series) < period:
#             return 50.0
#
#         try:
#             rsi_series = ta.rsi(close_series, length=period)
#             if rsi_series is not None and not rsi_series.isna().iloc[-1]:
#                 return float(rsi_series.iloc[-1])
#         except:
#             pass
#
#         return 50.0
#
#     def _calculate_macd_signal(self, close_series: pd.Series) -> str:
#         """Calculate MACD signal"""
#         try:
#             macd_df = ta.macd(close_series)
#             if macd_df is not None and len(macd_df) > 1:
#                 macd_line = macd_df.iloc[-2:].iloc[:, 0].values if len(macd_df.columns) > 0 else [0, 0]
#                 signal_line = macd_df.iloc[-2:].iloc[:, 1].values if len(macd_df.columns) > 1 else [0, 0]
#
#                 if len(macd_line) == 2 and len(signal_line) == 2:
#                     current_diff = macd_line[1] - signal_line[1]
#                     previous_diff = macd_line[0] - signal_line[0]
#
#                     if current_diff > 0 and previous_diff <= 0:
#                         return "bullish_crossover"
#                     elif current_diff < 0 and previous_diff >= 0:
#                         return "bearish_crossover"
#                     elif current_diff > previous_diff:
#                         return "bullish"
#                     else:
#                         return "bearish"
#         except:
#             pass
#
#         return "neutral"
#
#     def _calculate_volatility(self, close_series: pd.Series, period: int) -> float:
#         """Calculate historical volatility"""
#         if len(close_series) < period:
#             return 0.0
#
#         returns = close_series.pct_change().dropna()
#         return returns.tail(period).std() * np.sqrt(252)
#
#     def _calculate_volatility_regime(self, current_vol: float) -> str:
#         """Classify volatility regime"""
#         if current_vol < 0.15:
#             return "low"
#         elif current_vol < 0.25:
#             return "normal"
#         elif current_vol < 0.35:
#             return "elevated"
#         else:
#             return "high"
#
#     def _calculate_volume_trend(self, df: pd.DataFrame) -> str:
#         """Calculate volume trend"""
#         if len(df) < 20:
#             return "neutral"
#
#         recent_vol = df['Volume'].tail(10).mean()
#         historical_vol = df['Volume'].head(-10).mean()
#
#         if recent_vol > historical_vol * 1.2:
#             return "increasing"
#         elif recent_vol < historical_vol * 0.8:
#             return "decreasing"
#         else:
#             return "stable"
#
#     def _calculate_relative_volume(self, df: pd.DataFrame) -> float:
#         """Calculate relative volume (current vs 30-day average)"""
#         if len(df) < 31:
#             return 1.0
#
#         current_vol = df['Volume'].iloc[-1]
#         avg_vol = df['Volume'].iloc[-31:-1].mean()
#
#         return current_vol / max(avg_vol, 1)
#
#     def _calculate_support_resistance(self, df: pd.DataFrame) -> Dict:
#         """Calculate support and resistance levels"""
#         if len(df) < 50:
#             return {"support": 0, "resistance": 0}
#
#         recent_prices = df['Close'].tail(50)
#
#         # Simple support/resistance using recent min/max
#         support = recent_prices.min()
#         resistance = recent_prices.max()
#
#         # More sophisticated: Find clusters of price levels
#         price_levels = {}
#         for price in recent_prices:
#             rounded_price = round(price, 2)
#             price_levels[rounded_price] = price_levels.get(rounded_price, 0) + 1
#
#         # Find most common price levels
#         sorted_levels = sorted(price_levels.items(), key=lambda x: x[1], reverse=True)
#
#         if len(sorted_levels) >= 2:
#             current_price = df['Close'].iloc[-1]
#             # Find nearest support and resistance
#             supports = [level[0] for level in sorted_levels if level[0] < current_price]
#             resistances = [level[0] for level in sorted_levels if level[0] > current_price]
#
#             if supports:
#                 support = max(supports)
#             if resistances:
#                 resistance = min(resistances)
#
#         return {"support": support, "resistance": resistance}
#
#     def _calculate_price_position(self, df: pd.DataFrame, current_price: float) -> str:
#         """Calculate where current price sits in recent range"""
#         if len(df) < 50:
#             return "middle"
#
#         recent_high = df['High'].tail(50).max()
#         recent_low = df['Low'].tail(50).min()
#
#         position = (current_price - recent_low) / (recent_high - recent_low)
#
#         if position < 0.2:
#             return "lower"
#         elif position < 0.8:
#             return "middle"
#         else:
#             return "upper"
#
#     def _get_sentiment_analysis(self, ticker: str) -> Dict:
#         """Get sentiment analysis from news and social media"""
#         # FIX: Corrected indentation here
#         # Use cached sentiment from data pipeline (if available)
#         pass
#
#         # Fallback: Simple sentiment calculation
#         try:
#             stock = yf.Ticker(ticker)
#             news = stock.news
#
#             if not news:
#                 return {'sentiment_score': 0, 'source': 'none'}
#
#             positive_words = ['bull', 'rise', 'gain', 'profit', 'growth', 'strong', 'buy']
#             negative_words = ['bear', 'fall', 'loss', 'decline', 'weak', 'sell', 'cut']
#
#             sentiment_score = 0
#             for article in news[:10]:
#                 title = article.get('title', '').lower()
#                 pos_count = sum(1 for word in positive_words if word in title)
#                 neg_count = sum(1 for word in negative_words if word in title)
#                 sentiment_score += pos_count - neg_count
#
#             return {
#                 'sentiment_score': sentiment_score / max(len(news), 1),
#                 'source': 'yfinance_news',
#                 'articles_analyzed': len(news)
#             }
#
#         except:
#             return {'sentiment_score': 0, 'source': 'error'}
#
#     def _analyze_options_flow(self, ticker: str, stock) -> Dict:
#         """Analyze unusual options activity"""
#         # Use cached options data
#         if data_pipeline:
#             cached = data_pipeline.get_cached_data(ticker, 'options')
#             if cached:
#                 return {
#                     'call_volume': cached.get('call_volume', 0),
#                     'put_volume': cached.get('put_volume', 0),
#                     'put_call_ratio': cached.get('put_call_ratio', 1.0),
#                     'unusual_activity': self._detect_unusual_options_activity(cached),
#                     'timestamp': cached.get('timestamp', datetime.now().isoformat())
#                 }
#
#         # Fallback: Basic options analysis
#         try:
#             options_dates = stock.options
#             if not options_dates:
#                 return {'signal': 'no_options_data'}
#
#             nearest_exp = options_dates[0]
#             opt = stock.option_chain(nearest_exp)
#
#             call_volume = opt.calls['volume'].sum()
#             put_volume = opt.puts['volume'].sum()
#             put_call_ratio = put_volume / max(call_volume, 1)
#
#             return {
#                 'call_volume': int(call_volume),
#                 'put_volume': int(put_volume),
#                 'put_call_ratio': round(put_call_ratio, 2),
#                 'signal': 'normal' if 0.5 <= put_call_ratio <= 2.0 else 'unusual'
#             }
#
#         except:
#             return {'signal': 'error'}
#
#     def _detect_unusual_options_activity(self, options_data: Dict) -> bool:
#         """Detect unusual options activity"""
#         call_volume = options_data.get('call_volume', 0)
#         put_volume = options_data.get('put_volume', 0)
#         put_call_ratio = options_data.get('put_call_ratio', 1.0)
#
#         # Unusual activity indicators
#         unusual_volume = (call_volume + put_volume) > 10000  # High volume
#         unusual_ratio = put_call_ratio < 0.3 or put_call_ratio > 3.0  # Extreme ratio
#
#         return unusual_volume or unusual_ratio
#
#     def _analyze_insider_trading(self, ticker: str) -> Dict:
#         """Analyze insider trading patterns"""
#         # This would integrate with a premium insider trading data source
#         # For now, we'll provide a placeholder
#
#         try:
#             # Simulate insider analysis (in production, use real data)
#             insider_data = {
#                 'recent_insider_activity': 'minimal',
#                 'buy_sell_ratio': 1.0,
#                 'insider_confidence': 'neutral',
#                 'notable_transactions': [],
#                 'source': 'simulated'
#             }
#
#             return insider_data
#
#         except:
#             return {'signal': 'error'}
#
#     def _get_earnings_surprise_history(self, ticker: str) -> List:
#         """Get earnings surprise history"""
#         # This would integrate with an earnings data provider
#         # For now, return empty list
#         return []
#
#
# # Initialize the advanced alpha expert
# advanced_alpha = AdvancedAlphaExpert()
#
#
# def get_enhanced_alpha_analysis(tickers, days_horizon=5):
#     """Enhanced alpha analysis with 15+ factors"""
#     if isinstance(tickers, str):
#         tickers = [tickers]
#
#     reports = ""
#
#     for ticker in tickers:
#         time.sleep(2)  # Rate limiting
#         ticker = ticker.upper().strip()
#
#         print(f"Analyzing enhanced alpha factors for {ticker}...")
#
#         # Get comprehensive alpha factors
#         alpha_data = advanced_alpha.calculate_advanced_alpha_factors(ticker)
#
#         if "error" in alpha_data:
#             reports += f"[{ticker}]\nError: {alpha_data['error']}\n\n"
#             continue
#
#         # Generate AI analysis
#         prompt = f"""
#         You are an Elite Quantitative Alpha Analyst with expertise in multi-factor models.
#
#         TASK:
#         Analyze the comprehensive alpha factors for {ticker} and provide a sophisticated prediction
#         for the next {days_horizon} days.
#
#         COMPREHENSIVE ALPHA FACTORS:
#
#         === MOMENTUM ANALYSIS ===
#         1-Month Momentum: {alpha_data['momentum']['1m']:.2%}
#         3-Month Momentum: {alpha_data['momentum']['3m']:.2%}
#         6-Month Momentum: {alpha_data['momentum']['6m']:.2%}
#         1-Year Momentum: {alpha_data['momentum']['1y']:.2%}
#
#         === TECHNICAL INDICATORS ===
#         RSI (14): {alpha_data['technical']['rsi_14']:.2f}
#         RSI (30): {alpha_data['technical']['rsi_30']:.2f}
#         MACD Signal: {alpha_data['technical']['macd_signal']}
#         Historical Volatility: {alpha_data['technical']['historical_vol']:.2%}
#         Volatility Regime: {alpha_data['technical']['volatility_regime']}
#
#         === VOLUME ANALYSIS ===
#         Volume Trend: {alpha_data['volume']['trend']}
#         Relative Volume: {alpha_data['volume']['relative_volume']:.2f}
#
#         === PRICE PATTERNS ===
#         Support: ${alpha_data['price_patterns']['support_resistance']['support']:.2f}
#         Resistance: ${alpha_data['price_patterns']['support_resistance']['resistance']:.2f}
#         Price Position: {alpha_data['price_patterns']['price_position']}
#
#         === FUNDAMENTAL METRICS ===
#         P/E Ratio: {alpha_data['fundamentals']['pe_ratio']:.2f}
#         P/B Ratio: {alpha_data['fundamentals']['pb_ratio']:.2f}
#         ROE: {alpha_data['fundamentals']['roe']:.2%}
#         Debt/Equity: {alpha_data['fundamentals']['debt_to_equity']:.2f}
#         Revenue Growth: {alpha_data['fundamentals']['revenue_growth']:.2%}
#
#         === SENTIMENT ANALYSIS ===
#         Sentiment Score: {alpha_data['sentiment'].get('sentiment_score', 0):.3f}
#         Articles Analyzed: {alpha_data['sentiment'].get('total_articles', 0)}
#
#         === OPTIONS FLOW ===
#         Call Volume: {alpha_data['options'].get('call_volume', 0):,}
#         Put Volume: {alpha_data['options'].get('put_volume', 0):,}
#         Put/Call Ratio: {alpha_data['options'].get('put_call_ratio', 1.0):.2f}
#         Unusual Activity: {alpha_data['options'].get('unusual_activity', False)}
#
#         === INSTITIONAL DATA ===
#         Institutional Ownership: {alpha_data['institutional']['ownership_pct']:.1f}%
#         Short Interest: {alpha_data['institutional']['short_interest']:.1f}%
#         Analyst Target Upside: {alpha_data['analyst']['price_target_upside']:.2%}
#
#         OUTPUT FORMAT (STRICT):
#         [{ticker}]
#         Reasoning:
#         - Momentum Profile: [Analysis of multi-timeframe momentum]
#         - Technical Setup: [RSI, MACD, volatility assessment]
#         - Volume & Flow: [Volume trends, options activity interpretation]
#         - Fundamental Context: [Valuation, quality, growth alignment]
#         Quantitative Score: [0-100 overall alpha score]
#         Overall Bias: [Bullish | Bearish | Neutral]
#         Prediction: [Rise | Fall | Neutral]
#         Confidence: [0–100%]
#         """
#
#         response = client.query(prompt)
#         reports += response.strip() + "\n\n"
#
#     return reports
#
#
# if __name__ == "__main__":
#     # Test the enhanced alpha expert
#     tickers = ["AAPL", "TSLA"]
#     for ticker in tickers:
#         print(f"--- Testing Enhanced Alpha for {ticker} ---")
#         print(get_enhanced_alpha_analysis([ticker]))


"""
Advanced Alpha Expert with Enhanced Features
Includes sentiment analysis, options flow, insider trading patterns, and 10+ quantitative factors
"""
import time
import numpy as np
import pandas as pd
import yfinance as yf
import pandas_ta as ta
from perplexipy import PerplexityClient
from datetime import datetime, timedelta
import requests
from typing import Dict, List, Tuple
import json
import re

# Real-time data integration (optional)
_realtime_warning_shown = False

# Perplexity Key
key = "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"
client = PerplexityClient(key=key)


class AdvancedAlphaExpert:
    def __init__(self):
        self.sentiment_cache = {}
        self.options_cache = {}
        self.insider_cache = {}
        self.realtime_data = None

        # Check for realtime data once
        global _realtime_warning_shown
        if not _realtime_warning_shown:
            try:
                from realtime_data import data_pipeline
                self.realtime_data = data_pipeline
                print("✅ Real-time data pipeline loaded")
            except ImportError:
                print("⚠️ Real-time data pipeline not available, using fallback sentiment analysis")
            _realtime_warning_shown = True

    def calculate_advanced_alpha_factors(self, ticker: str) -> Dict:
        """Calculate 15+ advanced alpha factors including sentiment and options data"""
        try:
            stock = yf.Ticker(ticker)
            df = stock.history(period="2y")  # Extended history for better calculations

            if df.empty:
                return {"error": "No price data found"}

            info = stock.info
            current_price = df['Close'].iloc[-1]

            # FIX: Define close_series for calculations
            close_series = df['Close']

            # === ENHANCED ALPHA FACTORS ===

            # 1. Momentum Factors (Multiple Timeframes)
            momentum_1m = self._calculate_momentum(df, 21)  # 1 month
            momentum_3m = self._calculate_momentum(df, 63)  # 3 months
            momentum_6m = self._calculate_momentum(df, 126)  # 6 months
            momentum_1y = self._calculate_momentum(df, 252)  # 1 year

            # 2. Technical Indicators
            rsi_14 = self._calculate_rsi(close_series, 14)
            rsi_30 = self._calculate_rsi(close_series, 30)
            macd_signal = self._calculate_macd_signal(close_series)

            # 3. Volatility Metrics
            historical_vol = self._calculate_volatility(df['Close'], 20)
            volatility_regime = self._calculate_volatility_regime(historical_vol)

            # 4. Volume Analysis
            volume_trend = self._calculate_volume_trend(df)
            relative_volume = self._calculate_relative_volume(df)

            # 5. Price Patterns
            support_resistance = self._calculate_support_resistance(df)
            price_position = self._calculate_price_position(df, current_price)

            # 6. Value Factors
            pe_ratio = info.get('forwardPE', info.get('trailingPE', np.nan))
            pb_ratio = info.get('priceToBook', np.nan)
            ps_ratio = info.get('priceToSalesTrailing12Months', np.nan)
            ev_ebitda = info.get('enterpriseToEbitda', np.nan)

            # 7. Quality Factors
            roe = info.get('returnOnEquity', 0)
            roa = info.get('returnOnAssets', 0)
            profit_margin = info.get('profitMargins', 0)
            debt_to_equity = info.get('debtToEquity', 0)

            # 8. Growth Factors
            revenue_growth = info.get('revenueGrowth', 0)
            earnings_growth = info.get('earningsGrowth', 0)
            earnings_growth_quarterly = info.get('earningsQuarterlyGrowth', 0)

            # 9. Sentiment Analysis (from news)
            sentiment_score = self._get_sentiment_analysis(ticker)

            # 10. Options Flow Analysis
            options_signal = self._analyze_options_flow(ticker, stock)

            # 11. Insider Trading Patterns
            insider_signal = self._analyze_insider_trading(ticker)

            # 12. Institutional Ownership
            institutional_ownership = info.get('institutionalHolders', [])
            inst_ownership_pct = sum(
                holder['percentage'] for holder in institutional_ownership) if institutional_ownership else 0

            # 13. Short Interest
            short_interest = info.get('shortPercentOfFloat', 0)
            days_to_cover = info.get('shortRatio', 0)

            # 14. Analyst Estimates
            target_price = info.get('targetMeanPrice', current_price)
            analyst_recommendation = info.get('recommendationKey', 'hold')
            # Handle case where target_price is None or NaN
            if target_price and not pd.isna(target_price) and current_price:
                price_target_upside = (target_price / current_price) - 1
            else:
                price_target_upside = 0.0

            # 15. Earnings Calendar
            next_earnings_date = info.get('nextEarningsDate')
            earnings_surprise_history = self._get_earnings_surprise_history(ticker)

            return {
                'momentum': {
                    '1m': momentum_1m,
                    '3m': momentum_3m,
                    '6m': momentum_6m,
                    '1y': momentum_1y
                },
                'technical': {
                    'rsi_14': rsi_14,
                    'rsi_30': rsi_30,
                    'macd_signal': macd_signal,
                    'historical_vol': historical_vol,
                    'volatility_regime': volatility_regime
                },
                'volume': {
                    'trend': volume_trend,
                    'relative_volume': relative_volume
                },
                'price_patterns': {
                    'support_resistance': support_resistance,
                    'price_position': price_position
                },
                'fundamentals': {
                    'pe_ratio': pe_ratio,
                    'pb_ratio': pb_ratio,
                    'ps_ratio': ps_ratio,
                    'ev_ebitda': ev_ebitda,
                    'roe': roe,
                    'roa': roa,
                    'profit_margin': profit_margin,
                    'debt_to_equity': debt_to_equity,
                    'revenue_growth': revenue_growth,
                    'earnings_growth': earnings_growth,
                    'earnings_growth_quarterly': earnings_growth_quarterly
                },
                'sentiment': sentiment_score,
                'options': options_signal,
                'insider': insider_signal,
                'institutional': {
                    'ownership_pct': inst_ownership_pct,
                    'short_interest': short_interest,
                    'days_to_cover': days_to_cover
                },
                'analyst': {
                    'target_price': target_price,
                    'recommendation': analyst_recommendation,
                    'price_target_upside': price_target_upside
                },
                'earnings': {
                    'next_date': next_earnings_date,
                    'surprise_history': earnings_surprise_history
                },
                'metadata': {
                    'current_price': current_price,
                    'market_cap': info.get('marketCap', 0),
                    'sector': info.get('sector', 'Unknown'),
                    'beta': info.get('beta', 1.0)
                }
            }

        except Exception as e:
            return {"error": f"Error calculating alpha factors: {str(e)}"}

    def _calculate_momentum(self, df: pd.DataFrame, period: int) -> float:
        """Calculate momentum over specified period"""
        if len(df) < period + 1:
            return 0.0
        return (df['Close'].iloc[-1] / df['Close'].iloc[-period - 1]) - 1

    def _calculate_rsi(self, close_series: pd.Series, period: int) -> float:
        """Calculate RSI with proper type handling"""
        if len(close_series) < period:
            return 50.0

        try:
            rsi_series = ta.rsi(close_series, length=period)
            if rsi_series is not None and not rsi_series.isna().iloc[-1]:
                return float(rsi_series.iloc[-1])
        except:
            pass

        return 50.0

    def _calculate_macd_signal(self, close_series: pd.Series) -> str:
        """Calculate MACD signal"""
        try:
            macd_df = ta.macd(close_series)
            if macd_df is not None and len(macd_df) > 1:
                macd_line = macd_df.iloc[-2:].iloc[:, 0].values if len(macd_df.columns) > 0 else [0, 0]
                signal_line = macd_df.iloc[-2:].iloc[:, 1].values if len(macd_df.columns) > 1 else [0, 0]

                if len(macd_line) == 2 and len(signal_line) == 2:
                    current_diff = macd_line[1] - signal_line[1]
                    previous_diff = macd_line[0] - signal_line[0]

                    if current_diff > 0 and previous_diff <= 0:
                        return "bullish_crossover"
                    elif current_diff < 0 and previous_diff >= 0:
                        return "bearish_crossover"
                    elif current_diff > previous_diff:
                        return "bullish"
                    else:
                        return "bearish"
        except:
            pass

        return "neutral"

    def _calculate_volatility(self, close_series: pd.Series, period: int) -> float:
        """Calculate historical volatility"""
        if len(close_series) < period:
            return 0.0

        returns = close_series.pct_change().dropna()
        return returns.tail(period).std() * np.sqrt(252)

    def _calculate_volatility_regime(self, current_vol: float) -> str:
        """Classify volatility regime"""
        if current_vol < 0.15:
            return "low"
        elif current_vol < 0.25:
            return "normal"
        elif current_vol < 0.35:
            return "elevated"
        else:
            return "high"

    def _calculate_volume_trend(self, df: pd.DataFrame) -> str:
        """Calculate volume trend"""
        if len(df) < 20:
            return "neutral"

        recent_vol = df['Volume'].tail(10).mean()
        historical_vol = df['Volume'].head(-10).mean()

        if recent_vol > historical_vol * 1.2:
            return "increasing"
        elif recent_vol < historical_vol * 0.8:
            return "decreasing"
        else:
            return "stable"

    def _calculate_relative_volume(self, df: pd.DataFrame) -> float:
        """Calculate relative volume (current vs 30-day average)"""
        if len(df) < 31:
            return 1.0

        current_vol = df['Volume'].iloc[-1]
        avg_vol = df['Volume'].iloc[-31:-1].mean()

        return current_vol / max(avg_vol, 1)

    def _calculate_support_resistance(self, df: pd.DataFrame) -> Dict:
        """Calculate support and resistance levels"""
        if len(df) < 50:
            return {"support": 0, "resistance": 0}

        recent_prices = df['Close'].tail(50)

        # Simple support/resistance using recent min/max
        support = recent_prices.min()
        resistance = recent_prices.max()

        # More sophisticated: Find clusters of price levels
        price_levels = {}
        for price in recent_prices:
            rounded_price = round(price, 2)
            price_levels[rounded_price] = price_levels.get(rounded_price, 0) + 1

        # Find most common price levels
        sorted_levels = sorted(price_levels.items(), key=lambda x: x[1], reverse=True)

        if len(sorted_levels) >= 2:
            current_price = df['Close'].iloc[-1]
            # Find nearest support and resistance
            supports = [level[0] for level in sorted_levels if level[0] < current_price]
            resistances = [level[0] for level in sorted_levels if level[0] > current_price]

            if supports:
                support = max(supports)
            if resistances:
                resistance = min(resistances)

        return {"support": support, "resistance": resistance}

    def _calculate_price_position(self, df: pd.DataFrame, current_price: float) -> str:
        """Calculate where current price sits in recent range"""
        if len(df) < 50:
            return "middle"

        recent_high = df['High'].tail(50).max()
        recent_low = df['Low'].tail(50).min()

        position = (current_price - recent_low) / (recent_high - recent_low)

        if position < 0.2:
            return "lower"
        elif position < 0.8:
            return "middle"
        else:
            return "upper"

    def _get_sentiment_analysis(self, ticker: str) -> Dict:
        """Get sentiment analysis from news and social media"""
        # Fallback: Simple sentiment calculation
        try:
            stock = yf.Ticker(ticker)
            news = stock.news

            if not news:
                return {'sentiment_score': 0, 'source': 'none'}

            positive_words = ['bull', 'rise', 'gain', 'profit', 'growth', 'strong', 'buy']
            negative_words = ['bear', 'fall', 'loss', 'decline', 'weak', 'sell', 'cut']

            sentiment_score = 0
            for article in news[:10]:
                title = article.get('title', '').lower()
                pos_count = sum(1 for word in positive_words if word in title)
                neg_count = sum(1 for word in negative_words if word in title)
                sentiment_score += pos_count - neg_count

            return {
                'sentiment_score': sentiment_score / max(len(news), 1),
                'source': 'yfinance_news',
                'articles_analyzed': len(news)
            }

        except:
            return {'sentiment_score': 0, 'source': 'error'}

    def _analyze_options_flow(self, ticker: str, stock) -> Dict:
        """Analyze unusual options activity"""
        # Fallback: Basic options analysis
        try:
            options_dates = stock.options
            if not options_dates:
                return {'signal': 'no_options_data'}

            nearest_exp = options_dates[0]
            opt = stock.option_chain(nearest_exp)

            call_volume = opt.calls['volume'].sum()
            put_volume = opt.puts['volume'].sum()
            put_call_ratio = put_volume / max(call_volume, 1)

            return {
                'call_volume': int(call_volume),
                'put_volume': int(put_volume),
                'put_call_ratio': round(put_call_ratio, 2),
                'signal': 'normal' if 0.5 <= put_call_ratio <= 2.0 else 'unusual'
            }

        except:
            return {'signal': 'error'}

    def _detect_unusual_options_activity(self, options_data: Dict) -> bool:
        """Detect unusual options activity"""
        call_volume = options_data.get('call_volume', 0)
        put_volume = options_data.get('put_volume', 0)
        put_call_ratio = options_data.get('put_call_ratio', 1.0)

        # Unusual activity indicators
        unusual_volume = (call_volume + put_volume) > 10000  # High volume
        unusual_ratio = put_call_ratio < 0.3 or put_call_ratio > 3.0  # Extreme ratio

        return unusual_volume or unusual_ratio

    def _analyze_insider_trading(self, ticker: str) -> Dict:
        """Analyze insider trading patterns"""
        # This would integrate with a premium insider trading data source
        # For now, we'll provide a placeholder

        try:
            # Simulate insider analysis (in production, use real data)
            insider_data = {
                'recent_insider_activity': 'minimal',
                'buy_sell_ratio': 1.0,
                'insider_confidence': 'neutral',
                'notable_transactions': [],
                'source': 'simulated'
            }

            return insider_data

        except:
            return {'signal': 'error'}

    def _get_earnings_surprise_history(self, ticker: str) -> List:
        """Get earnings surprise history"""
        return []


# Initialize the advanced alpha expert
advanced_alpha = AdvancedAlphaExpert()


def get_enhanced_alpha_analysis(tickers, days_horizon=5):
    """Enhanced alpha analysis with 15+ factors"""
    if isinstance(tickers, str):
        tickers = [tickers]

    reports = ""

    for ticker in tickers:
        time.sleep(2)  # Rate limiting
        ticker = ticker.upper().strip()

        # REMOVED PRINT STATEMENT HERE TO FIX "ECHO" BUG

        # Get comprehensive alpha factors
        alpha_data = advanced_alpha.calculate_advanced_alpha_factors(ticker)

        if "error" in alpha_data:
            reports += f"[{ticker}]\nError: {alpha_data['error']}\n\n"
            continue

        # Generate AI analysis
        prompt = f"""
        You are an Elite Quantitative Alpha Analyst with expertise in multi-factor models.

        TASK:
        Analyze the comprehensive alpha factors for {ticker} and provide a sophisticated prediction
        for the next {days_horizon} days.

        COMPREHENSIVE ALPHA FACTORS:

        === MOMENTUM ANALYSIS ===
        1-Month Momentum: {alpha_data['momentum']['1m']:.2%}
        3-Month Momentum: {alpha_data['momentum']['3m']:.2%}
        6-Month Momentum: {alpha_data['momentum']['6m']:.2%}
        1-Year Momentum: {alpha_data['momentum']['1y']:.2%}

        === TECHNICAL INDICATORS ===
        RSI (14): {alpha_data['technical']['rsi_14']:.2f}
        RSI (30): {alpha_data['technical']['rsi_30']:.2f}
        MACD Signal: {alpha_data['technical']['macd_signal']}
        Historical Volatility: {alpha_data['technical']['historical_vol']:.2%}
        Volatility Regime: {alpha_data['technical']['volatility_regime']}

        === VOLUME ANALYSIS ===
        Volume Trend: {alpha_data['volume']['trend']}
        Relative Volume: {alpha_data['volume']['relative_volume']:.2f}

        === PRICE PATTERNS ===
        Support: ${alpha_data['price_patterns']['support_resistance']['support']:.2f}
        Resistance: ${alpha_data['price_patterns']['support_resistance']['resistance']:.2f}
        Price Position: {alpha_data['price_patterns']['price_position']}

        === FUNDAMENTAL METRICS ===
        P/E Ratio: {alpha_data['fundamentals']['pe_ratio']:.2f}
        P/B Ratio: {alpha_data['fundamentals']['pb_ratio']:.2f}
        ROE: {alpha_data['fundamentals']['roe']:.2%}
        Debt/Equity: {alpha_data['fundamentals']['debt_to_equity']:.2f}
        Revenue Growth: {alpha_data['fundamentals']['revenue_growth']:.2%}

        === SENTIMENT ANALYSIS ===
        Sentiment Score: {alpha_data['sentiment'].get('sentiment_score', 0):.3f}
        Articles Analyzed: {alpha_data['sentiment'].get('total_articles', 0)}

        === OPTIONS FLOW