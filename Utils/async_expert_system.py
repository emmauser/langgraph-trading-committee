"""
Asyncio Parallel Processing System
High-performance parallel execution of all expert analyses and data pipelines
"""
import asyncio
import aiohttp
import yfinance as yf
import pandas as pd
import numpy as np
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from typing import Dict, List, Tuple, Optional, Callable, Any
import time
import logging
from datetime import datetime, timedelta
import json
from dataclasses import dataclass

# Import our existing modules
from News_Expert import get_news_analysis
from Market_Expert import get_market_analysis
from Alpha_Expert_Enhanced import get_enhanced_alpha_analysis
from Fundemental_Expert import get_fundamental_analysis
from hybrid_ml_system import get_hybrid_prediction
from multi_timeframe import get_multi_timeframe_analysis
from premium_data import get_premium_data_for_ticker
from risk_management import analyze_portfolio_risk, get_position_sizing

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class AnalysisResult:
    """Container for analysis results"""
    expert_type: str
    symbol: str
    result: Dict
    execution_time: float
    success: bool
    error_message: str = None

class AsyncExpertSystem:
    def __init__(self, max_concurrent_experts: int = 10, 
                 max_concurrent_tickers: int = 5):
        self.max_concurrent_experts = max_concurrent_experts
        self.max_concurrent_tickers = max_concurrent_tickers
        self.session = None
        self.thread_executor = ThreadPoolExecutor(max_workers=20)
        self.process_executor = ProcessPoolExecutor(max_workers=4)
        
    async def initialize(self):
        """Initialize async session and resources"""
        connector = aiohttp.TCPConnector(
            limit=100,
            limit_per_host=20,
            force_close=False,
            enable_cleanup_closed=True
        )
        timeout = aiohttp.ClientTimeout(total=60, connect=10)
        self.session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout
        )
        logger.info("Async expert system initialized")
    
    async def shutdown(self):
        """Cleanup resources"""
        if self.session:
            await self.session.close()
        # Don't shutdown executors - let them be reused
        # self.thread_executor.shutdown(wait=False)
        # self.process_executor.shutdown(wait=False)
        logger.info("Async expert system shutdown")
    
    async def run_parallel_expert_analysis(self, tickers: List[str], 
                                         days_horizon: int = 5) -> Dict[str, Dict]:
        """Run all expert analyses in parallel for multiple tickers"""
        start_time = time.time()
        logger.info(f"Starting parallel expert analysis for {len(tickers)} tickers")
        
        try:
            await self.initialize()
            
            # Create tasks for all ticker-expert combinations
            tasks = []
            for ticker in tickers:
                expert_tasks = [
                    self.run_expert_async('news', ticker, days_horizon),
                    self.run_expert_async('market', ticker, days_horizon),
                    self.run_expert_async('alpha', ticker, days_horizon),
                    self.run_expert_async('fundamental', ticker, days_horizon),
                    self.run_expert_async('hybrid_ml', ticker, days_horizon),
                    self.run_expert_async('multi_timeframe', ticker, days_horizon),
                    self.run_expert_async('premium_data', ticker, days_horizon)
                ]
                tasks.extend(expert_tasks)
            
            # Execute all tasks concurrently with semaphore control
            semaphore = asyncio.Semaphore(self.max_concurrent_experts)
            
            async def controlled_task(task):
                async with semaphore:
                    return await task
            
            controlled_tasks = [controlled_task(task) for task in tasks]
            results = await asyncio.gather(*controlled_tasks, return_exceptions=True)
            
            # Process and organize results
            organized_results = self._organize_results(results, tickers)
            
            total_time = time.time() - start_time
            logger.info(f"Parallel analysis completed in {total_time:.2f} seconds")
            
            organized_results['metadata'] = {
                'total_time': total_time,
                'tickers_analyzed': len(tickers),
                'total_expert_calls': len(tasks),
                'successful_calls': sum(1 for r in results if not isinstance(r, Exception)),
                'failed_calls': sum(1 for r in results if isinstance(r, Exception))
            }
            
            return organized_results
            
        except Exception as e:
            logger.error(f"Error in parallel expert analysis: {e}")
            return {'error': str(e)}
        finally:
            await self.shutdown()
    
    async def run_expert_async(self, expert_type: str, ticker: str, 
                              days_horizon: int) -> AnalysisResult:
        """Run a single expert analysis asynchronously"""
        start_time = time.time()
        
        try:
            if expert_type == 'news':
                result = await self.run_in_thread(
                    get_news_analysis, [ticker], days_horizon
                )
            elif expert_type == 'market':
                result = await self.run_in_thread(
                    get_market_analysis, [ticker], days_horizon
                )
            elif expert_type == 'alpha':
                result = await self.run_in_thread(
                    get_enhanced_alpha_analysis, [ticker], days_horizon
                )
            elif expert_type == 'fundamental':
                result = await self.run_in_thread(
                    get_fundamental_analysis, [ticker], days_horizon
                )
            elif expert_type == 'hybrid_ml':
                result = await self.run_in_thread(
                    get_hybrid_prediction, ticker, days_horizon
                )
            elif expert_type == 'multi_timeframe':
                result = await self.run_in_thread(
                    get_multi_timeframe_analysis, ticker
                )
            elif expert_type == 'premium_data':
                result = await self.run_premium_data_async(ticker)
            else:
                raise ValueError(f"Unknown expert type: {expert_type}")
            
            execution_time = time.time() - start_time
            
            return AnalysisResult(
                expert_type=expert_type,
                symbol=ticker,
                result=result,
                execution_time=execution_time,
                success=True
            )
            
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"Error in {expert_type} analysis for {ticker}: {e}")
            
            return AnalysisResult(
                expert_type=expert_type,
                symbol=ticker,
                result={},
                execution_time=execution_time,
                success=False,
                error_message=str(e)
            )
    
    async def run_in_thread(self, func: Callable, *args, **kwargs) -> Any:
        """Run a synchronous function in a thread pool"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(self.thread_executor, func, *args, **kwargs)
    
    async def run_in_process(self, func: Callable, *args, **kwargs) -> Any:
        """Run a CPU-intensive function in a process pool"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(self.process_executor, func, *args, **kwargs)
    
    async def run_premium_data_async(self, ticker: str) -> Dict:
        """Run premium data collection asynchronously"""
        return await get_premium_data_for_ticker(ticker)
    
    async def batch_process_tickers(self, tickers: List[str], 
                                  batch_size: int = 10,
                                  days_horizon: int = 5) -> Dict:
        """Process tickers in batches to manage rate limits"""
        all_results = {}
        batch_results = []
        
        for i in range(0, len(tickers), batch_size):
            batch = tickers[i:i + batch_size]
            logger.info(f"Processing batch {i//batch_size + 1}/{(len(tickers)-1)//batch_size + 1}")
            
            batch_result = await self.run_parallel_expert_analysis(batch, days_horizon)
            batch_results.append(batch_result)
            
            # Merge results
            for ticker in batch:
                if ticker in batch_result:
                    all_results[ticker] = batch_result[ticker]
            
            # Rate limiting delay between batches
            if i + batch_size < len(tickers):
                await asyncio.sleep(2)  # 2 second delay between batches
        
        return {
            'ticker_results': all_results,
            'batch_results': batch_results,
            'total_tickers': len(tickers),
            'successful_tickers': len(all_results)
        }
    
    async def real_time_analysis_stream(self, tickers: List[str], 
                                      update_interval: int = 60) -> None:
        """Stream real-time analysis for specified tickers"""
        logger.info(f"Starting real-time analysis stream for {tickers}")
        
        while True:
            try:
                start_time = time.time()
                
                # Run analysis
                results = await self.run_parallel_expert_analysis(tickers)
                
                # Process results and generate trading signals
                signals = self._generate_real_time_signals(results)
                
                # Output results
                print(f"\n=== REAL-TIME ANALYSIS - {datetime.now().strftime('%H:%M:%S')} ===")
                for ticker, signal in signals.items():
                    print(f"{ticker}: {signal['action']} (Confidence: {signal['confidence']:.1%})")
                
                # Wait for next update
                elapsed = time.time() - start_time
                sleep_time = max(update_interval - elapsed, 1)
                await asyncio.sleep(sleep_time)
                
            except KeyboardInterrupt:
                logger.info("Real-time analysis stopped by user")
                break
            except Exception as e:
                logger.error(f"Error in real-time analysis: {e}")
                await asyncio.sleep(10)
    
    def _organize_results(self, results: List[AnalysisResult], 
                         tickers: List[str]) -> Dict[str, Dict]:
        """Organize results by ticker and expert type"""
        organized = {}
        
        for ticker in tickers:
            organized[ticker] = {}
            
            # Find all results for this ticker
            ticker_results = [r for r in results if r.symbol == ticker]
            
            for result in ticker_results:
                if result.success:
                    organized[ticker][result.expert_type] = {
                        'result': result.result,
                        'execution_time': result.execution_time
                    }
                else:
                    organized[ticker][result.expert_type] = {
                        'error': result.error_message,
                        'execution_time': result.execution_time
                    }
        
        return organized
    
    def _generate_real_time_signals(self, results: Dict) -> Dict[str, Dict]:
        """Generate real-time trading signals from analysis results"""
        signals = {}
        
        for ticker, ticker_results in results.items():
            if 'ticker_results' in ticker_results:
                ticker_data = ticker_results['ticker_results']
            else:
                ticker_data = ticker_results
            
            # Collect predictions from different experts
            predictions = {}
            confidences = {}
            
            for expert_type, data in ticker_data.items():
                if 'result' in data and isinstance(data['result'], dict):
                    result = data['result']
                    
                    # Extract prediction based on expert type
                    if expert_type == 'hybrid_ml':
                        predictions[expert_type] = result.get('consensus_prediction', 'neutral')
                        confidences[expert_type] = result.get('consensus_confidence', 0.5)
                    elif expert_type == 'multi_timeframe':
                        predictions[expert_type] = result.get('consensus_prediction', 'neutral')
                        confidences[expert_type] = result.get('consensus_confidence', 0.5)
                    elif 'Overall Bias' in str(result):
                        bias = str(result).split('Overall Bias:')[1].split('\n')[0].strip()
                        predictions[expert_type] = bias.lower()
                        confidences[expert_type] = 0.6  # Default confidence
            
            # Generate consensus signal
            if predictions:
                bullish_votes = sum(1 for p in predictions.values() if 'bullish' in p.lower())
                bearish_votes = sum(1 for p in predictions.values() if 'bearish' in p.lower())
                total_votes = len(predictions)
                
                avg_confidence = np.mean(list(confidences.values())) if confidences else 0.5
                
                if bullish_votes > bearish_votes:
                    action = 'BUY'
                    confidence = (bullish_votes / total_votes) * avg_confidence
                elif bearish_votes > bullish_votes:
                    action = 'SELL'
                    confidence = (bearish_votes / total_votes) * avg_confidence
                else:
                    action = 'HOLD'
                    confidence = avg_confidence
                
                signals[ticker] = {
                    'action': action,
                    'confidence': confidence,
                    'bullish_votes': bullish_votes,
                    'bearish_votes': bearish_votes,
                    'total_votes': total_votes
                }
        
        return signals
    
    async def portfolio_optimization_async(self, current_holdings: Dict[str, float],
                                        cash: float, watchlist: List[str],
                                        days_horizon: int = 5) -> Dict:
        """Async portfolio optimization with risk management"""
        
        # Analyze all tickers (holdings + watchlist)
        all_tickers = list(current_holdings.keys()) + watchlist
        
        # Get analysis for all tickers
        analysis_results = await self.run_parallel_expert_analysis(all_tickers, days_horizon)
        
        # Get risk analysis
        portfolio_with_cash = current_holdings.copy()
        portfolio_with_cash['CASH'] = cash
        
        risk_analysis = await self.run_in_thread(
            analyze_portfolio_risk, current_holdings, analysis_results
        )
        
        # Generate position sizing recommendations
        position_sizing = {}
        for ticker in watchlist:
            if ticker in analysis_results and 'ticker_results' in analysis_results[ticker]:
                ticker_data = analysis_results[ticker]
                
                # Extract confidence from analysis
                confidence = 0.5  # Default
                for expert_data in ticker_data.values():
                    if 'result' in expert_data and isinstance(expert_data['result'], dict):
                        result = expert_data['result']
                        if 'consensus_confidence' in result:
                            confidence = result['consensus_confidence']
                            break
                
                sizing_rec = await self.run_in_thread(
                    get_position_sizing, ticker, confidence, 
                    cash + sum(current_holdings.values()), current_holdings
                )
                position_sizing[ticker] = sizing_rec
        
        return {
            'analysis_results': analysis_results,
            'risk_analysis': risk_analysis,
            'position_sizing': position_sizing,
            'current_portfolio_value': sum(current_holdings.values()) + cash,
            'recommendations': self._generate_portfolio_recommendations(
                analysis_results, risk_analysis, position_sizing, 
                current_holdings, watchlist
            )
        }
    
    def _generate_portfolio_recommendations(self, analysis_results: Dict,
                                           risk_analysis: Dict,
                                           position_sizing: Dict,
                                           current_holdings: Dict[str, float],
                                           watchlist: List[str]) -> List[Dict]:
        """Generate portfolio optimization recommendations"""
        recommendations = []
        
        # Check current holdings for sell signals
        for ticker in current_holdings:
            if ticker in analysis_results:
                ticker_data = analysis_results[ticker]
                
                # Simplified sell signal logic
                sell_signals = 0
                for expert_type, data in ticker_data.items():
                    if 'result' in data and isinstance(data['result'], dict):
                        result = data['result']
                        if ('Overall Bias' in str(result) and 
                            'bearish' in str(result).lower()):
                            sell_signals += 1
                
                if sell_signals >= 2:  # 2 or more experts say sell
                    recommendations.append({
                        'action': 'SELL',
                        'ticker': ticker,
                        'reason': f'{sell_signals} experts indicate bearish sentiment',
                        'priority': 'high'
                    })
        
        # Check watchlist for buy signals
        for ticker in watchlist:
            if ticker in position_sizing and ticker in analysis_results:
                sizing = position_sizing[ticker]
                ticker_data = analysis_results[ticker]
                
                # Check buy signals
                buy_signals = 0
                for expert_type, data in ticker_data.items():
                    if 'result' in data and isinstance(data['result'], dict):
                        result = data['result']
                        if ('Overall Bias' in str(result) and 
                            'bullish' in str(result).lower()):
                            buy_signals += 1
                
                if buy_signals >= 2 and sizing['recommended_position_value'] > 0:
                    recommendations.append({
                        'action': 'BUY',
                        'ticker': ticker,
                        'reason': f'{buy_signals} experts indicate bullish sentiment',
                        'position_size': sizing['recommended_position_value'],
                        'priority': 'medium'
                    })
        
        # Sort by priority
        priority_order = {'high': 3, 'medium': 2, 'low': 1}
        recommendations.sort(key=lambda x: priority_order.get(x['priority'], 0), reverse=True)
        
        return recommendations

# Global instance
async_expert_system = AsyncExpertSystem()

async def run_parallel_portfolio_analysis(current_holdings: Dict[str, float],
                                      cash: float, 
                                      watchlist: List[str],
                                      days_horizon: int = 5) -> Dict:
    """Run complete portfolio analysis with async processing"""
    return await async_expert_system.portfolio_optimization_async(
        current_holdings, cash, watchlist, days_horizon
    )

async def run_parallel_ticker_analysis(tickers: List[str], 
                                     days_horizon: int = 5) -> Dict:
    """Run parallel analysis for multiple tickers"""
    return await async_expert_system.run_parallel_expert_analysis(tickers, days_horizon)

async def start_real_time_monitoring(tickers: List[str], 
                                   update_interval: int = 60) -> None:
    """Start real-time monitoring of specified tickers"""
    await async_expert_system.real_time_analysis_stream(tickers, update_interval)

if __name__ == "__main__":
    # Test the async expert system
    async def test_async_system():
        tickers = ["AAPL", "MSFT", "GOOGL", "TSLA"]
        
        print("=== TESTING ASYNC EXPERT SYSTEM ===")
        
        # Test parallel analysis
        results = await run_parallel_ticker_analysis(tickers, 5)
        
        print(f"\nAnalysis completed for {len(tickers)} tickers")
        print(f"Metadata: {results.get('metadata', {})}")
        
        # Test portfolio optimization
        current_holdings = {"AAPL": 10, "MSFT": 5}
        cash = 10000
        watchlist = ["GOOGL", "TSLA"]
        
        print("\n=== TESTING PORTFOLIO OPTIMIZATION ===")
        portfolio_results = await run_parallel_portfolio_analysis(
            current_holdings, cash, watchlist, 5
        )
        
        print("Portfolio optimization completed")
        recommendations = portfolio_results.get('recommendations', [])
        print(f"Generated {len(recommendations)} recommendations")
        
        for rec in recommendations[:3]:  # Show top 3
            print(f"- {rec['action']} {rec['ticker']}: {rec['reason']}")
    
    asyncio.run(test_async_system())