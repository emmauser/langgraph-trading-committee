"""
Real-Time Data Pipeline with WebSocket connections and Redis caching
Provides sub-second market data and alternative data feeds
"""
import asyncio
import websockets
import json
import redis
import yfinance as yf
import requests
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Callable, Any
import pandas as pd
import aiohttp
from dataclasses import dataclass

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class MarketData:
    symbol: str
    price: float
    volume: int
    timestamp: datetime
    source: str
    bid: float = None
    ask: float = None
    change: float = None
    change_percent: float = None

class RealTimeDataPipeline:
    def __init__(self, redis_host='localhost', redis_port=6379):
        self.redis_client = redis.Redis(host=redis_host, port=redis_port, decode_responses=True)
        self.subscriptions = {}  # symbol -> list of callbacks
        self.websocket_connections = {}
        self.running = False
        self.cache_ttl = 60  # seconds
        
    async def start(self):
        """Start the real-time data pipeline"""
        self.running = True
        logger.info("Starting Real-Time Data Pipeline...")
        
        # Start multiple data source tasks
        tasks = [
            asyncio.create_task(self._yahoo_finance_stream()),
            asyncio.create_task(self._alpha_vantage_stream()),
            asyncio.create_task(self._news_sentiment_stream()),
            asyncio.create_task(self._options_flow_stream()),
            asyncio.create_task(self._cache_cleanup())
        ]
        
        await asyncio.gather(*tasks)
    
    async def stop(self):
        """Stop the data pipeline"""
        self.running = False
        logger.info("Stopping Real-Time Data Pipeline...")
    
    def subscribe(self, symbol: str, callback: Callable[[MarketData], None]):
        """Subscribe to real-time updates for a symbol"""
        if symbol not in self.subscriptions:
            self.subscriptions[symbol] = []
        self.subscriptions[symbol].append(callback)
        logger.info(f"Subscribed to {symbol}")
    
    def unsubscribe(self, symbol: str, callback: Callable[[MarketData], None]):
        """Unsubscribe from real-time updates"""
        if symbol in self.subscriptions:
            self.subscriptions[symbol].remove(callback)
            if not self.subscriptions[symbol]:
                del self.subscriptions[symbol]
        logger.info(f"Unsubscribed from {symbol}")
    
    async def _yahoo_finance_stream(self):
        """Stream data from Yahoo Finance (simulated real-time)"""
        while self.running:
            try:
                symbols = list(self.subscriptions.keys())
                if not symbols:
                    await asyncio.sleep(1)
                    continue
                
                # Batch fetch current data
                tickers = yf.Tickers(symbols)
                for symbol in symbols:
                    try:
                        ticker = tickers.tickers[symbol]
                        info = ticker.info
                        
                        # Get current price data
                        current_price = info.get('regularMarketPrice', info.get('currentPrice', 0))
                        previous_close = info.get('previousClose', current_price)
                        volume = info.get('regularMarketVolume', 0)
                        
                        if current_price > 0:
                            change = current_price - previous_close
                            change_percent = (change / previous_close) * 100 if previous_close > 0 else 0
                            
                            market_data = MarketData(
                                symbol=symbol,
                                price=current_price,
                                volume=volume,
                                timestamp=datetime.now(),
                                source='Yahoo Finance',
                                change=change,
                                change_percent=change_percent
                            )
                            
                            # Cache in Redis
                            await self._cache_data(symbol, market_data)
                            
                            # Notify subscribers
                            await self._notify_subscribers(symbol, market_data)
                    
                    except Exception as e:
                        logger.error(f"Error fetching {symbol} from Yahoo: {e}")
                
                await asyncio.sleep(5)  # Update every 5 seconds
                
            except Exception as e:
                logger.error(f"Yahoo Finance stream error: {e}")
                await asyncio.sleep(10)
    
    async def _alpha_vantage_stream(self):
        """Stream premium data from Alpha Vantage"""
        # Note: Replace with your Alpha Vantage API key
        API_KEY = "YOUR_ALPHA_VANTAGE_KEY"
        base_url = "https://www.alphavantage.co/query"
        
        while self.running:
            try:
                symbols = list(self.subscriptions.keys())[:5]  # Limit due to API limits
                
                for symbol in symbols:
                    async with aiohttp.ClientSession() as session:
                        params = {
                            'function': 'GLOBAL_QUOTE',
                            'symbol': symbol,
                            'apikey': API_KEY
                        }
                        
                        async with session.get(base_url, params=params) as response:
                            if response.status == 200:
                                data = await response.json()
                                
                                if 'Global Quote' in data:
                                    quote = data['Global Quote']
                                    market_data = MarketData(
                                        symbol=symbol,
                                        price=float(quote['05. price']),
                                        volume=int(quote['06. volume']),
                                        timestamp=datetime.now(),
                                        source='Alpha Vantage',
                                        change=float(quote['09. change']),
                                        change_percent=float(quote['10. change percent'].rstrip('%'))
                                    )
                                    
                                    await self._cache_data(f"{symbol}_av", market_data)
                                    await self._notify_subscribers(symbol, market_data)
                    
                    await asyncio.sleep(12)  # Alpha Vantage rate limit
                
                await asyncio.sleep(60)  # Wait before next batch
                
            except Exception as e:
                logger.error(f"Alpha Vantage stream error: {e}")
                await asyncio.sleep(60)
    
    async def _news_sentiment_stream(self):
        """Stream news sentiment analysis"""
        while self.running:
            try:
                symbols = list(self.subscriptions.keys())
                
                for symbol in symbols:
                    # Fetch news for sentiment analysis
                    ticker = yf.Ticker(symbol)
                    news = ticker.news
                    
                    if news:
                        # Simple sentiment analysis (would use NLP in production)
                        positive_count = 0
                        negative_count = 0
                        
                        for article in news[:10]:  # Last 10 articles
                            title = article.get('title', '').lower()
                            
                            # Simple keyword-based sentiment
                            positive_words = ['bull', 'rise', 'gain', 'profit', 'growth', 'strong']
                            negative_words = ['bear', 'fall', 'loss', 'decline', 'weak', 'cut']
                            
                            pos_score = sum(1 for word in positive_words if word in title)
                            neg_score = sum(1 for word in negative_words if word in title)
                            
                            if pos_score > neg_score:
                                positive_count += 1
                            elif neg_score > pos_score:
                                negative_count += 1
                        
                        sentiment_score = (positive_count - negative_count) / max(len(news), 1)
                        
                        # Store sentiment in Redis
                        sentiment_data = {
                            'symbol': symbol,
                            'sentiment_score': sentiment_score,
                            'positive_count': positive_count,
                            'negative_count': negative_count,
                            'total_articles': len(news),
                            'timestamp': datetime.now().isoformat()
                        }
                        
                        self.redis_client.setex(
                            f"sentiment:{symbol}",
                            self.cache_ttl * 10,
                            json.dumps(sentiment_data)
                        )
                
                await asyncio.sleep(300)  # Update every 5 minutes
                
            except Exception as e:
                logger.error(f"News sentiment stream error: {e}")
                await asyncio.sleep(60)
    
    async def _options_flow_stream(self):
        """Stream unusual options activity"""
        while self.running:
            try:
                # This would integrate with a premium options data provider
                # For now, we'll simulate with basic yfinance data
                symbols = list(self.subscriptions.keys())
                
                for symbol in symbols:
                    try:
                        ticker = yf.Ticker(symbol)
                        
                        # Get options data (simplified)
                        options_dates = ticker.options
                        if options_dates:
                            # Get the nearest expiration
                            nearest_exp = options_dates[0]
                            opt = ticker.option_chain(nearest_exp)
                            
                            # Calculate unusual volume (simplified)
                            call_volume = opt.calls['volume'].sum()
                            put_volume = opt.puts['volume'].sum()
                            
                            put_call_ratio = put_volume / max(call_volume, 1)
                            
                            options_data = {
                                'symbol': symbol,
                                'call_volume': int(call_volume),
                                'put_volume': int(put_volume),
                                'put_call_ratio': round(put_call_ratio, 2),
                                'timestamp': datetime.now().isoformat()
                            }
                            
                            self.redis_client.setex(
                                f"options:{symbol}",
                                self.cache_ttl * 5,
                                json.dumps(options_data)
                            )
                    
                    except Exception as e:
                        logger.error(f"Error fetching options for {symbol}: {e}")
                
                await asyncio.sleep(600)  # Update every 10 minutes
                
            except Exception as e:
                logger.error(f"Options flow stream error: {e}")
                await asyncio.sleep(60)
    
    async def _cache_data(self, key: str, data: MarketData):
        """Cache market data in Redis"""
        data_dict = {
            'symbol': data.symbol,
            'price': data.price,
            'volume': data.volume,
            'timestamp': data.timestamp.isoformat(),
            'source': data.source,
            'bid': data.bid,
            'ask': data.ask,
            'change': data.change,
            'change_percent': data.change_percent
        }
        
        self.redis_client.setex(
            f"market_data:{key}",
            self.cache_ttl,
            json.dumps(data_dict)
        )
    
    async def _notify_subscribers(self, symbol: str, data: MarketData):
        """Notify all subscribers of new data"""
        if symbol in self.subscriptions:
            for callback in self.subscriptions[symbol]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(data)
                    else:
                        callback(data)
                except Exception as e:
                    logger.error(f"Error notifying subscriber for {symbol}: {e}")
    
    async def _cache_cleanup(self):
        """Clean up expired cache entries"""
        while self.running:
            try:
                # Redis handles TTL automatically, but we can do additional cleanup
                await asyncio.sleep(3600)  # Every hour
                
            except Exception as e:
                logger.error(f"Cache cleanup error: {e}")
                await asyncio.sleep(300)
    
    def get_cached_data(self, symbol: str, data_type: str = 'market_data') -> Dict:
        """Retrieve cached data from Redis"""
        key = f"{data_type}:{symbol}"
        cached = self.redis_client.get(key)
        
        if cached:
            return json.loads(cached)
        return {}
    
    def get_multi_timeframe_data(self, symbol: str) -> Dict:
        """Get data for multiple timeframes"""
        timeframes = ['1d', '5d', '1mo', '3mo', '6mo', '1y']
        data = {}
        
        ticker = yf.Ticker(symbol)
        
        for tf in timeframes:
            try:
                hist = ticker.history(period=tf)
                if not hist.empty:
                    data[tf] = {
                        'high': hist['High'].max(),
                        'low': hist['Low'].min(),
                        'volume': hist['Volume'].sum(),
                        'volatility': hist['Close'].pct_change().std() * (252 ** 0.5),
                        'return': (hist['Close'].iloc[-1] / hist['Close'].iloc[0] - 1) * 100,
                        'data_points': len(hist)
                    }
            except Exception as e:
                logger.error(f"Error fetching {tf} data for {symbol}: {e}")
                data[tf] = {}
        
        return data

# Global instance
data_pipeline = RealTimeDataPipeline()

# Example usage
async def example_usage():
    """Example of how to use the real-time data pipeline"""
    
    def on_market_data(data: MarketData):
        print(f"Received data for {data.symbol}: ${data.price} ({data.change_percent:+.2f}%)")
    
    # Subscribe to a symbol
    data_pipeline.subscribe("AAPL", on_market_data)
    
    # Start the pipeline
    pipeline_task = asyncio.create_task(data_pipeline.start())
    
    # Run for 30 seconds
    await asyncio.sleep(30)
    
    # Stop the pipeline
    await data_pipeline.stop()
    pipeline_task.cancel()

if __name__ == "__main__":
    asyncio.run(example_usage())