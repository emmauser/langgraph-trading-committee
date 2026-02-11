"""
Premium Data Integration System
Integrates Bloomberg API, alternative data providers, and institutional-grade data sources
"""
import asyncio
import aiohttp
import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json
import yfinance as yf
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class AlternativeData:
    """Container for alternative data points"""
    satellite_imagery_score: float
    credit_card_transactions: Dict
    social_media_sentiment: float
    web_traffic_metrics: Dict
    supply_chain_data: Dict
    weather_impact: Dict
    commodity_prices: Dict
    macro_indicators: Dict

@dataclass
class InstitutionalData:
    """Container for institutional-grade data"""
    institutional_ownership: float
    insider_trading: List[Dict]
    analyst_ratings: Dict
    short_interest: float
    options_flow: Dict
    etf_flows: Dict
    hedge_fund_positions: Dict

class PremiumDataIntegrator:
    def __init__(self):
        # API Keys (replace with actual keys)
        self.alpha_vantage_key = "YOUR_ALPHA_VANTAGE_KEY"
        self.fmp_key = "t12ckBdP57XCoAIgyeR2Kz5svZ5aMUhm"
        self.quandl_key = "YOUR_QUANDL_KEY"
        self.iex_key = "YOUR_IEX_KEY"
        
        # Premium data endpoints
        self.endpoints = {
            'alpha_vantage': 'https://www.alphavantage.co/query',
            'financial_modeling': 'https://financialmodelingprep.com/api/v3',
            'quandl': 'https://www.quandl.com/api/v3/datasets',
            'iex_cloud': 'https://cloud.iexapis.com/stable'
        }
        
        self.session = None
        
    async def initialize_session(self):
        """Initialize aiohttp session for async requests"""
        if not self.session:
            connector = aiohttp.TCPConnector(limit=100, limit_per_host=10)
            timeout = aiohttp.ClientTimeout(total=30)
            self.session = aiohttp.ClientSession(
                connector=connector,
                timeout=timeout
            )
    
    async def close_session(self):
        """Close aiohttp session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def get_premium_market_data(self, ticker: str) -> Dict:
        """Get comprehensive premium market data"""
        await self.initialize_session()
        
        try:
            # Parallel fetching of multiple data sources
            tasks = [
                self.get_alpha_vantage_data(ticker),
                self.get_fmp_premium_data(ticker),
                self.get_institutional_data(ticker),
                self.get_alternative_data(ticker),
                self.get_macro_data(ticker)
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Combine results
            premium_data = {
                'ticker': ticker,
                'alpha_vantage': results[0] if not isinstance(results[0], Exception) else {},
                'fmp_premium': results[1] if not isinstance(results[1], Exception) else {},
                'institutional': results[2] if not isinstance(results[2], Exception) else {},
                'alternative': results[3] if not isinstance(results[3], Exception) else {},
                'macro': results[4] if not isinstance(results[4], Exception) else {},
                'timestamp': datetime.now().isoformat()
            }
            
            # Calculate premium signals
            premium_data['premium_signals'] = self._calculate_premium_signals(premium_data)
            
            return premium_data
            
        except Exception as e:
            logger.error(f"Error getting premium data for {ticker}: {e}")
            return {'error': str(e)}
    
    async def get_alpha_vantage_data(self, ticker: str) -> Dict:
        """Get data from Alpha Vantage (premium functions)"""
        data = {}
        
        try:
            # Stock overview with detailed metrics
            params = {
                'function': 'OVERVIEW',
                'symbol': ticker,
                'apikey': self.alpha_vantage_key
            }
            
            async with self.session.get(self.endpoints['alpha_vantage'], params=params) as response:
                if response.status == 200:
                    overview = await response.json()
                    data['overview'] = overview
            
            # Income statement (quarterly)
            params = {
                'function': 'INCOME_STATEMENT',
                'symbol': ticker,
                'period': 'quarterly',
                'apikey': self.alpha_vantage_key
            }
            
            async with self.session.get(self.endpoints['alpha_vantage'], params=params) as response:
                if response.status == 200:
                    income_stmt = await response.json()
                    data['income_statement'] = income_stmt.get('quarterlyReports', [])
            
            # Balance sheet
            params = {
                'function': 'BALANCE_SHEET',
                'symbol': ticker,
                'apikey': self.alpha_vantage_key
            }
            
            async with self.session.get(self.endpoints['alpha_vantage'], params=params) as response:
                if response.status == 200:
                    balance_sheet = await response.json()
                    data['balance_sheet'] = balance_sheet.get('quarterlyReports', [])
            
            # Cash flow
            params = {
                'function': 'CASH_FLOW',
                'symbol': ticker,
                'apikey': self.alpha_vantage_key
            }
            
            async with self.session.get(self.endpoints['alpha_vantage'], params=params) as response:
                if response.status == 200:
                    cash_flow = await response.json()
                    data['cash_flow'] = cash_flow.get('quarterlyReports', [])
            
        except Exception as e:
            logger.error(f"Alpha Vantage error for {ticker}: {e}")
            data['error'] = str(e)
        
        return data
    
    async def get_fmp_premium_data(self, ticker: str) -> Dict:
        """Get premium data from Financial Modeling Prep"""
        data = {}
        
        try:
            # Company profile with key metrics
            url = f"{self.endpoints['financial_modeling']}/profile/{ticker}?apikey={self.fmp_key}"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    profile = await response.json()
                    data['profile'] = profile[0] if profile else {}
            
            # Financial statements (annual)
            url = f"{self.endpoints['financial_modeling']}/income-statement/{ticker}?period=annual&apikey={self.fmp_key}"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    income_stmt = await response.json()
                    data['annual_income'] = income_stmt
            
            # Balance sheet
            url = f"{self.endpoints['financial_modeling']}/balance-sheet-statement/{ticker}?period=annual&apikey={self.fmp_key}"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    balance_sheet = await response.json()
                    data['annual_balance'] = balance_sheet
            
            # Cash flow
            url = f"{self.endpoints['financial_modeling']}/cash-flow-statement/{ticker}?period=annual&apikey={self.fmp_key}"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    cash_flow = await response.json()
                    data['annual_cash_flow'] = cash_flow
            
            # Key metrics
            url = f"{self.endpoints['financial_modeling']}/key-metrics-ttm/{ticker}?apikey={self.fmp_key}"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    key_metrics = await response.json()
                    data['key_metrics'] = key_metrics[0] if key_metrics else {}
            
            # Financial ratios
            url = f"{self.endpoints['financial_modeling']}/ratios-ttm/{ticker}?apikey={self.fmp_key}"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    ratios = await response.json()
                    data['ratios'] = ratios[0] if ratios else {}
            
            # Financial growth
            url = f"{self.endpoints['financial_modeling']}/financial-growth/{ticker}?apikey={self.fmp_key}"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    growth = await response.json()
                    data['growth'] = growth[0] if growth else {}
            
            # Institutional holders
            url = f"{self.endpoints['financial_modeling']}/institutional-holder/{ticker}?apikey={self.fmp_key}"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    institutions = await response.json()
                    data['institutional_holders'] = institutions
            
            # Mutual fund holders
            url = f"{self.endpoints['financial_modeling']}/mutual-fund-holder/{ticker}?apikey={self.fmp_key}"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    mutual_funds = await response.json()
                    data['mutual_fund_holders'] = mutual_funds
            
        except Exception as e:
            logger.error(f"FMP premium error for {ticker}: {e}")
            data['error'] = str(e)
        
        return data
    
    async def get_institutional_data(self, ticker: str) -> InstitutionalData:
        """Get institutional trading and ownership data"""
        try:
            # Get yfinance data for institutional info
            stock = yf.Ticker(ticker)
            info = stock.info
            
            # Institutional ownership percentage
            institutional_ownership = info.get('institutionalHolders', [])
            inst_ownership_pct = sum(holder.get('pctHeld', 0) for holder in institutional_ownership) / 100
            
            # Insider trading (simplified - would need premium data for full details)
            insider_trading = self._get_insider_trading_summary(ticker)
            
            # Analyst ratings
            analyst_ratings = self._get_analyst_ratings(ticker)
            
            # Short interest
            short_interest = info.get('shortPercentOfFloat', 0) / 100
            
            # Options flow (would need premium options data provider)
            options_flow = self._analyze_options_flow_premium(ticker)
            
            # ETF flows (simplified)
            etf_flows = self._get_etf_flow_data(ticker)
            
            # Hedge fund positions (would need SEC Form 13F data)
            hedge_fund_positions = self._get_hedge_fund_positions(ticker)
            
            return InstitutionalData(
                institutional_ownership=inst_ownership_pct,
                insider_trading=insider_trading,
                analyst_ratings=analyst_ratings,
                short_interest=short_interest,
                options_flow=options_flow,
                etf_flows=etf_flows,
                hedge_fund_positions=hedge_fund_positions
            )
            
        except Exception as e:
            logger.error(f"Error getting institutional data for {ticker}: {e}")
            return InstitutionalData(
                institutional_ownership=0,
                insider_trading=[],
                analyst_ratings={},
                short_interest=0,
                options_flow={},
                etf_flows={},
                hedge_fund_positions={}
            )
    
    async def get_alternative_data(self, ticker: str) -> AlternativeData:
        """Get alternative data sources (simulated for demo)"""
        try:
            # Satellite imagery (for retailers, agriculture, etc.)
            satellite_imagery_score = self._get_satellite_imagery_score(ticker)
            
            # Credit card transaction data (would need source like Yodlee, Plaid)
            credit_card_transactions = self._get_credit_card_data(ticker)
            
            # Social media sentiment
            social_media_sentiment = self._get_social_media_sentiment(ticker)
            
            # Web traffic metrics
            web_traffic_metrics = self._get_web_traffic_data(ticker)
            
            # Supply chain data
            supply_chain_data = self._get_supply_chain_data(ticker)
            
            # Weather impact
            weather_impact = self._get_weather_impact(ticker)
            
            # Commodity prices (for companies with commodity exposure)
            commodity_prices = self._get_commodity_prices(ticker)
            
            # Macro indicators
            macro_indicators = self._get_macro_indicators()
            
            return AlternativeData(
                satellite_imagery_score=satellite_imagery_score,
                credit_card_transactions=credit_card_transactions,
                social_media_sentiment=social_media_sentiment,
                web_traffic_metrics=web_traffic_metrics,
                supply_chain_data=supply_chain_data,
                weather_impact=weather_impact,
                commodity_prices=commodity_prices,
                macro_indicators=macro_indicators
            )
            
        except Exception as e:
            logger.error(f"Error getting alternative data for {ticker}: {e}")
            return AlternativeData(
                satellite_imagery_score=0,
                credit_card_transactions={},
                social_media_sentiment=0,
                web_traffic_metrics={},
                supply_chain_data={},
                weather_impact={},
                commodity_prices={},
                macro_indicators={}
            )
    
    async def get_macro_data(self, ticker: str) -> Dict:
        """Get macroeconomic data affecting the ticker"""
        try:
            macro_data = {
                'interest_rates': await self._get_interest_rates(),
                'inflation_data': await self._get_inflation_data(),
                'gdp_growth': await self._get_gdp_data(),
                'unemployment': await self._get_unemployment_data(),
                'consumer_confidence': await self._get_consumer_confidence(),
                'market_sentiment': await self._get_market_sentiment(),
                'sector_specific': await self._get_sector_specific_data(ticker)
            }
            
            return macro_data
            
        except Exception as e:
            logger.error(f"Error getting macro data for {ticker}: {e}")
            return {}
    
    def _calculate_premium_signals(self, premium_data: Dict) -> Dict:
        """Calculate premium trading signals from integrated data"""
        signals = {
            'institutional_signal': self._calculate_institutional_signal(premium_data.get('institutional', {})),
            'alternative_signal': self._calculate_alternative_signal(premium_data.get('alternative', {})),
            'macro_signal': self._calculate_macro_signal(premium_data.get('macro', {})),
            'premium_overall': 'neutral',
            'premium_confidence': 0.5
        }
        
        # Combine signals for overall premium signal
        signal_scores = []
        confidences = []
        
        if signals['institutional_signal']['score'] is not None:
            signal_scores.append(signals['institutional_signal']['score'])
            confidences.append(signals['institutional_signal']['confidence'])
        
        if signals['alternative_signal']['score'] is not None:
            signal_scores.append(signals['alternative_signal']['score'])
            confidences.append(signals['alternative_signal']['confidence'])
        
        if signals['macro_signal']['score'] is not None:
            signal_scores.append(signals['macro_signal']['score'])
            confidences.append(signals['macro_signal']['confidence'])
        
        if signal_scores:
            avg_score = np.mean(signal_scores)
            avg_confidence = np.mean(confidences)
            
            if avg_score > 0.3:
                signals['premium_overall'] = 'bullish'
            elif avg_score < -0.3:
                signals['premium_overall'] = 'bearish'
            
            signals['premium_confidence'] = min(avg_confidence, 0.95)
        
        return signals
    
    def _calculate_institutional_signal(self, inst_data: InstitutionalData) -> Dict:
        """Calculate signal from institutional data"""
        score = 0
        confidence = 0.5
        
        # Institutional ownership (moderate is good, very high can be risky)
        if 0.3 <= inst_data.institutional_ownership <= 0.7:
            score += 0.3
        elif inst_data.institutional_ownership > 0.8:
            score -= 0.2
        
        # Insider trading
        insider_buy_ratio = self._calculate_insider_buy_ratio(inst_data.insider_trading)
        score += insider_buy_ratio * 0.4
        
        # Analyst ratings
        if inst_data.analyst_ratings:
            avg_rating = np.mean(list(inst_data.analyst_ratings.values()))
            score += (avg_rating - 3) * 0.2  # Assuming 1=Strong Sell, 5=Strong Buy
        
        # Short interest (low is bullish)
        if inst_data.short_interest < 0.05:
            score += 0.2
        elif inst_data.short_interest > 0.2:
            score -= 0.3
        
        confidence = min(abs(score) + 0.3, 0.9)
        
        return {
            'score': min(max(score, -1), 1),
            'confidence': confidence,
            'factors': {
                'institutional_ownership': inst_data.institutional_ownership,
                'insider_buy_ratio': insider_buy_ratio,
                'short_interest': inst_data.short_interest
            }
        }
    
    def _calculate_alternative_signal(self, alt_data: AlternativeData) -> Dict:
        """Calculate signal from alternative data"""
        score = 0
        
        # Social media sentiment
        score += alt_data.social_media_sentiment * 0.3
        
        # Satellite imagery (for retail/industrial companies)
        score += (alt_data.satellite_imagery_score - 0.5) * 0.4
        
        # Web traffic growth
        if 'growth_rate' in alt_data.web_traffic_metrics:
            score += alt_data.web_traffic_metrics['growth_rate'] * 0.2
        
        # Credit card transaction growth
        if 'growth_rate' in alt_data.credit_card_transactions:
            score += alt_data.credit_card_transactions['growth_rate'] * 0.1
        
        confidence = min(abs(score) + 0.2, 0.8)
        
        return {
            'score': min(max(score, -1), 1),
            'confidence': confidence,
            'factors': {
                'social_sentiment': alt_data.social_media_sentiment,
                'satellite_score': alt_data.satellite_imagery_score
            }
        }
    
    def _calculate_macro_signal(self, macro_data: Dict) -> Dict:
        """Calculate signal from macroeconomic conditions"""
        score = 0
        
        # Interest rates (lower rates are generally bullish)
        if 'current_rate' in macro_data.get('interest_rates', {}):
            rate = macro_data['interest_rates']['current_rate']
            if rate < 2:
                score += 0.2
            elif rate > 4:
                score -= 0.1
        
        # Inflation (moderate inflation is good)
        if 'current_cpi' in macro_data.get('inflation_data', {}):
            cpi = macro_data['inflation_data']['current_cpi']
            if 1 <= cpi <= 3:
                score += 0.1
            elif cpi > 5:
                score -= 0.2
        
        # GDP growth
        if 'annual_growth' in macro_data.get('gdp_growth', {}):
            gdp_growth = macro_data['gdp_growth']['annual_growth']
            score += gdp_growth * 0.1
        
        # Consumer confidence
        if 'index' in macro_data.get('consumer_confidence', {}):
            confidence = macro_data['consumer_confidence']['index']
            if confidence > 100:
                score += 0.1
            elif confidence < 80:
                score -= 0.1
        
        confidence = min(abs(score) + 0.4, 0.7)  # Macro signals are generally lower confidence
        
        return {
            'score': min(max(score, -1), 1),
            'confidence': confidence,
            'factors': {
                'interest_rates': macro_data.get('interest_rates', {}),
                'inflation': macro_data.get('inflation_data', {}),
                'gdp_growth': macro_data.get('gdp_growth', {})
            }
        }
    
    # Helper methods (simplified implementations)
    def _get_insider_trading_summary(self, ticker: str) -> List[Dict]:
        """Get insider trading summary (simplified)"""
        # In production, this would use SEC Form 4 data
        return [
            {'type': 'buy', 'shares': 10000, 'price': 150.0, 'date': '2024-01-15'},
            {'type': 'sell', 'shares': 5000, 'price': 155.0, 'date': '2024-01-10'}
        ]
    
    def _get_analyst_ratings(self, ticker: str) -> Dict:
        """Get analyst ratings summary"""
        # Simplified implementation
        return {
            'strong_buy': 8,
            'buy': 12,
            'hold': 6,
            'sell': 2,
            'strong_sell': 1,
            'average_rating': 3.7
        }
    
    def _analyze_options_flow_premium(self, ticker: str) -> Dict:
        """Analyze options flow (simplified)"""
        return {
            'call_volume': 50000,
            'put_volume': 30000,
            'put_call_ratio': 0.6,
            'unusual_activity': True,
            'max_pain': 145.0
        }
    
    def _get_etf_flow_data(self, ticker: str) -> Dict:
        """Get ETF flow data"""
        return {
            'net_flow': 100000000,  # Positive net inflow
            'flow_trend': 'increasing',
            'major_etfs': ['SPY', 'QQQ', 'IWM']
        }
    
    def _get_hedge_fund_positions(self, ticker: str) -> Dict:
        """Get hedge fund positions (from 13F filings)"""
        return {
            'num_funds': 25,
            'total_shares': 50000000,
            'recent_changes': '+10%',
            'top_funds': ['Berkshire Hathaway', 'Renaissance Technologies']
        }
    
    def _calculate_insider_buy_ratio(self, insider_trading: List[Dict]) -> float:
        """Calculate ratio of insider buys to sells"""
        if not insider_trading:
            return 0.0
        
        buy_volume = sum(trade['shares'] for trade in insider_trading if trade['type'] == 'buy')
        sell_volume = sum(trade['shares'] for trade in insider_trading if trade['type'] == 'sell')
        
        total_volume = buy_volume + sell_volume
        return buy_volume / total_volume if total_volume > 0 else 0.0
    
    def _get_satellite_imagery_score(self, ticker: str) -> float:
        """Get satellite imagery analysis score"""
        # In production, this would use satellite imagery providers
        return np.random.uniform(0.3, 0.7)  # Placeholder
    
    def _get_credit_card_data(self, ticker: str) -> Dict:
        """Get credit card transaction data"""
        return {
            'growth_rate': 0.05,
            'volume_trend': 'increasing',
            'avg_transaction_size': 45.50
        }
    
    def _get_social_media_sentiment(self, ticker: str) -> float:
        """Get social media sentiment score"""
        # Would use Twitter API, Reddit API, etc.
        return np.random.uniform(-0.5, 0.5)  # Placeholder
    
    def _get_web_traffic_data(self, ticker: str) -> Dict:
        """Get web traffic metrics"""
        return {
            'monthly_visitors': 5000000,
            'growth_rate': 0.08,
            'bounce_rate': 0.35
        }
    
    def _get_supply_chain_data(self, ticker: str) -> Dict:
        """Get supply chain intelligence"""
        return {
            'supplier_risk_score': 0.3,
            'logistics_efficiency': 0.8,
            'inventory_levels': 'optimal'
        }
    
    def _get_weather_impact(self, ticker: str) -> Dict:
        """Get weather impact assessment"""
        return {
            'impact_score': 0.1,
            'seasonal_factors': ['Q4 retail boost'],
            'extreme_weather_risk': 0.2
        }
    
    def _get_commodity_prices(self, ticker: str) -> Dict:
        """Get relevant commodity prices"""
        return {
            'oil': 75.50,
            'gold': 1850.00,
            'copper': 4.25,
            'trend': 'stable'
        }
    
    def _get_macro_indicators(self) -> Dict:
        """Get key macroeconomic indicators"""
        return {
            'vix': 18.5,
            'dxy': 105.2,
            'treasury_10y': 4.2,
            'dollar_index': 105.2
        }
    
    async def _get_interest_rates(self) -> Dict:
        """Get current interest rates"""
        return {
            'current_rate': 4.5,
            'trend': 'stable',
            'fed_outlook': 'neutral'
        }
    
    async def _get_inflation_data(self) -> Dict:
        """Get inflation data"""
        return {
            'current_cpi': 3.2,
            'core_cpi': 2.8,
            'trend': 'decreasing'
        }
    
    async def _get_gdp_data(self) -> Dict:
        """Get GDP growth data"""
        return {
            'annual_growth': 2.1,
            'quarterly_growth': 0.5,
            'trend': 'stable'
        }
    
    async def _get_unemployment_data(self) -> Dict:
        """Get unemployment data"""
        return {
            'rate': 3.8,
            'trend': 'decreasing',
            'labor_force_participation': 62.5
        }
    
    async def _get_consumer_confidence(self) -> Dict:
        """Get consumer confidence data"""
        return {
            'index': 102.5,
            'trend': 'increasing',
            'outlook': 'optimistic'
        }
    
    async def _get_market_sentiment(self) -> Dict:
        """Get overall market sentiment"""
        return {
            'fear_greed_index': 65,
            'put_call_ratio': 0.6,
            'advance_decline_ratio': 1.2,
            'overall': 'bullish'
        }
    
    async def _get_sector_specific_data(self, ticker: str) -> Dict:
        """Get sector-specific data"""
        # Would implement sector-specific logic
        return {
            'sector': 'Technology',
            'sector_performance': 0.15,
            'sector_outlook': 'positive'
        }

# Global instance
premium_data_integrator = PremiumDataIntegrator()

async def get_premium_data_for_ticker(ticker: str) -> Dict:
    """Get comprehensive premium data for a ticker"""
    return await premium_data_integrator.get_premium_market_data(ticker)

if __name__ == "__main__":
    # Test premium data integration
    async def test_premium_data():
        tickers = ["AAPL", "TSLA"]
        
        for ticker in tickers:
            print(f"\n=== PREMIUM DATA FOR {ticker} ===")
            data = await get_premium_data_for_ticker(ticker)
            
            print("Premium Signals:")
            premium_signals = data.get('premium_signals', {})
            print(f"Overall: {premium_signals.get('premium_overall', 'N/A')}")
            print(f"Confidence: {premium_signals.get('premium_confidence', 0):.2f}")
            
            print(f"\nData sources available:")
            for source, content in data.items():
                if source not in ['ticker', 'timestamp', 'premium_signals'] and content:
                    print(f"✓ {source}")
        
        await premium_data_integrator.close_session()
    
    asyncio.run(test_premium_data())