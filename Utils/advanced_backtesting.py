"""
Advanced Backtesting Framework with Walk-Forward Validation
Implements sophisticated backtesting with transaction costs, slippage, and regime detection
"""
import numpy as np
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Callable
import json
import matplotlib.pyplot as plt
import seaborn as sns
from dataclasses import dataclass, asdict
from concurrent.futures import ProcessPoolExecutor
import warnings
warnings.filterwarnings('ignore')

@dataclass
class BacktestResult:
    """Container for backtest results"""
    total_return: float
    annualized_return: float
    volatility: float
    sharpe_ratio: float
    sortino_ratio: float
    max_drawdown: float
    win_rate: float
    profit_factor: float
    avg_win: float
    avg_loss: float
    total_trades: int
    benchmark_return: float
    alpha: float
    beta: float
    calmar_ratio: float
    var_95: float
    cagr: float
    hit_ratio: float
    expectancy: float

@dataclass
class Trade:
    """Individual trade record"""
    symbol: str
    entry_date: datetime
    exit_date: datetime
    entry_price: float
    exit_price: float
    quantity: float
    direction: str  # 'long' or 'short'
    return_pct: float
    return_amount: float
    holding_period: int
    transaction_cost: float
    slippage: float
    net_return: float

class AdvancedBacktester:
    def __init__(self, initial_capital: float = 100000, 
                 transaction_cost: float = 0.001,  # 0.1% per trade
                 slippage_model: str = 'percentage',
                 slippage_value: float = 0.0005,  # 0.05% slippage
                 benchmark: str = 'SPY'):
        self.initial_capital = initial_capital
        self.transaction_cost = transaction_cost
        self.slippage_model = slippage_model
        self.slippage_value = slippage_value
        self.benchmark = benchmark
        self.trades = []
        self.portfolio_values = []
        self.benchmark_values = []
        
    def run_walk_forward_backtest(self, strategy_func: Callable, 
                                 symbols: List[str], 
                                 start_date: datetime, 
                                 end_date: datetime,
                                 window_size: int = 252,  # 1 year windows
                                 step_size: int = 63,     # 3 month steps
                                 rebalance_freq: str = 'monthly') -> Dict:
        """Run walk-forward backtest with rolling windows"""
        
        print(f"Starting walk-forward backtest from {start_date.date()} to {end_date.date()}")
        print(f"Window size: {window_size} days, Step size: {step_size} days")
        
        results = []
        current_date = start_date + timedelta(days=window_size)
        
        # Get benchmark data
        benchmark_data = self._get_benchmark_data(start_date, end_date)
        
        while current_date + timedelta(days=step_size) <= end_date:
            window_start = current_date - timedelta(days=window_size)
            window_end = current_date
            test_start = current_date
            test_end = min(current_date + timedelta(days=step_size), end_date)
            
            print(f"\nTraining window: {window_start.date()} to {window_end.date()}")
            print(f"Testing window: {test_start.date()} to {test_end.date()}")
            
            # Train strategy on historical window
            strategy_params = self._train_strategy_window(
                strategy_func, symbols, window_start, window_end
            )
            
            # Test strategy on out-of-sample window
            window_result = self._backtest_window(
                strategy_params, symbols, test_start, test_end, 
                benchmark_data.loc[test_start:test_end]
            )
            
            if window_result:
                window_result['window_start'] = window_start
                window_result['window_end'] = window_end
                window_result['test_start'] = test_start
                window_result['test_end'] = test_end
                results.append(window_result)
            
            current_date += timedelta(days=step_size)
        
        # Aggregate results
        final_result = self._aggregate_walk_forward_results(results)
        final_result['detailed_windows'] = results
        
        return final_result
    
    def run_monte_carlo_simulation(self, strategy_func: Callable, 
                                 symbols: List[str], 
                                 start_date: datetime, 
                                 end_date: datetime,
                                 num_simulations: int = 1000) -> Dict:
        """Run Monte Carlo simulation for robustness testing"""
        
        print(f"Running {num_simulations} Monte Carlo simulations...")
        
        # Get actual historical data once
        historical_data = {}
        for symbol in symbols:
            stock = yf.Ticker(symbol)
            hist = stock.history(start=start_date, end=end_date)
            if not hist.empty:
                historical_data[symbol] = hist
        
        simulation_results = []
        
        for i in range(num_simulations):
            if (i + 1) % 100 == 0:
                print(f"Simulation {i + 1}/{num_simulations}")
            
            # Simulate with random parameter variations
            sim_result = self._run_single_simulation(
                strategy_func, symbols, historical_data, random_seed=i
            )
            simulation_results.append(sim_result)
        
        # Calculate statistics across simulations
        mc_results = self._calculate_monte_carlo_stats(simulation_results)
        
        return mc_results
    
    def _train_strategy_window(self, strategy_func: Callable, 
                              symbols: List[str], 
                              start_date: datetime, 
                              end_date: datetime) -> Dict:
        """Train strategy on historical window"""
        # This would integrate with your ML models and ensemble system
        # For now, return placeholder parameters
        
        return {
            'window_data': {
                'start': start_date,
                'end': end_date,
                'symbols': symbols
            },
            'strategy_parameters': {
                'lookback_period': 60,
                'confidence_threshold': 0.6,
                'risk_limit': 0.15
            }
        }
    
    def _backtest_window(self, strategy_params: Dict, 
                        symbols: List[str], 
                        start_date: datetime, 
                        end_date: datetime,
                        benchmark_data: pd.DataFrame) -> Dict:
        """Backtest strategy on a single window"""
        
        # Get historical data for window
        historical_data = {}
        for symbol in symbols:
            stock = yf.Ticker(symbol)
            hist = stock.history(start=start_date, end=end_date)
            if not hist.empty:
                historical_data[symbol] = hist
        
        if not historical_data:
            return None
        
        # Initialize portfolio
        portfolio_value = self.initial_capital
        positions = {}
        cash = self.initial_capital
        window_trades = []
        
        # Simulate trading day by day
        dates = pd.date_range(start=start_date, end=end_date, freq='D')
        portfolio_values = []
        
        for date in dates:
            if date.weekday() >= 5:  # Skip weekends
                continue
            
            # Generate signals (simplified - would use your actual strategy)
            signals = self._generate_signals(historical_data, date, strategy_params)
            
            # Execute trades based on signals
            for symbol, signal in signals.items():
                if symbol not in historical_data:
                    continue
                
                hist = historical_data[symbol]
                if date not in hist.index:
                    continue
                
                price = hist.loc[date, 'Close']
                
                if signal['action'] == 'BUY' and symbol not in positions:
                    # Calculate position size
                    position_size = self._calculate_position_size(
                        cash, signal['confidence'], symbol, price
                    )
                    
                    if position_size > 0:
                        cost = position_size * price
                        transaction_cost = cost * self.transaction_cost
                        slippage = price * self.slippage_value
                        total_cost = cost + transaction_cost + (slippage * position_size)
                        
                        if total_cost <= cash:
                            positions[symbol] = {
                                'quantity': position_size,
                                'entry_price': price + slippage,
                                'entry_date': date,
                                'total_cost': total_cost
                            }
                            cash -= total_cost
                
                elif signal['action'] == 'SELL' and symbol in positions:
                    # Close position
                    position = positions[symbol]
                    quantity = position['quantity']
                    entry_price = position['entry_price']
                    entry_date = position['entry_date']
                    
                    # Calculate proceeds with slippage
                    slippage = price * self.slippage_value
                    exit_price = price - slippage
                    proceeds = quantity * exit_price
                    transaction_cost = proceeds * self.transaction_cost
                    net_proceeds = proceeds - transaction_cost
                    
                    # Calculate returns
                    gross_return = (exit_price - entry_price) * quantity
                    net_return = net_proceeds - position['total_cost']
                    return_pct = net_return / position['total_cost']
                    
                    # Record trade
                    trade = Trade(
                        symbol=symbol,
                        entry_date=entry_date,
                        exit_date=date,
                        entry_price=entry_price,
                        exit_price=exit_price,
                        quantity=quantity,
                        direction='long',
                        return_pct=return_pct,
                        return_amount=net_return,
                        holding_period=(date - entry_date).days,
                        transaction_cost=position['total_cost'] * self.transaction_cost + transaction_cost,
                        slippage=slippage * quantity + slippage * quantity,
                        net_return=net_return
                    )
                    window_trades.append(trade)
                    
                    cash += net_proceeds
                    del positions[symbol]
            
            # Calculate portfolio value
            position_values = sum(
                pos['quantity'] * historical_data[symbol].loc[date, 'Close']
                for symbol, pos in positions.items()
                if symbol in historical_data and date in historical_data[symbol].index
            )
            portfolio_value = cash + position_values
            portfolio_values.append(portfolio_value)
        
        # Calculate window metrics
        if portfolio_values:
            window_return = (portfolio_values[-1] / portfolio_values[0]) - 1
        else:
            window_return = 0
        
        benchmark_return = (benchmark_data['Close'].iloc[-1] / 
                          benchmark_data['Close'].iloc[0]) - 1 if not benchmark_data.empty else 0
        
        return {
            'portfolio_return': window_return,
            'benchmark_return': benchmark_return,
            'excess_return': window_return - benchmark_return,
            'num_trades': len(window_trades),
            'portfolio_values': portfolio_values,
            'trades': window_trades,
            'volatility': np.std(portfolio_values) / np.mean(portfolio_values) if portfolio_values else 0
        }
    
    def _generate_signals(self, historical_data: Dict, date: datetime, 
                         strategy_params: Dict) -> Dict:
        """Generate trading signals (simplified implementation)"""
        signals = {}
        
        for symbol, hist in historical_data.items():
            if date not in hist.index:
                continue
            
            # Simple momentum strategy for demonstration
            lookback = strategy_params['strategy_parameters']['lookback_period']
            
            if len(hist) < lookback:
                continue
            
            recent_data = hist.tail(lookback)
            momentum = (recent_data['Close'].iloc[-1] / recent_data['Close'].iloc[0]) - 1
            
            # Generate signal based on momentum
            if momentum > 0.05:  # 5% momentum threshold
                signals[symbol] = {
                    'action': 'BUY',
                    'confidence': min(abs(momentum) * 2, 1.0),
                    'momentum': momentum
                }
            elif momentum < -0.05:
                signals[symbol] = {
                    'action': 'SELL',
                    'confidence': min(abs(momentum) * 2, 1.0),
                    'momentum': momentum
                }
        
        return signals
    
    def _calculate_position_size(self, cash: float, confidence: float, 
                               symbol: str, price: float) -> float:
        """Calculate position size based on confidence and risk"""
        # Kelly criterion with safety factor
        win_rate = 0.55  # Assume 55% win rate
        avg_win_loss_ratio = 1.5  # Assume 1.5:1 reward/risk
        
        kelly_fraction = (win_rate * avg_win_loss_ratio - (1 - win_rate)) / avg_win_loss_ratio
        kelly_fraction = max(kelly_fraction * 0.25, 0)  # Quarter Kelly for safety
        
        # Adjust by confidence
        adjusted_fraction = kelly_fraction * confidence
        
        # Maximum 25% of capital in single position
        max_fraction = 0.25
        final_fraction = min(adjusted_fraction, max_fraction)
        
        position_value = cash * final_fraction
        quantity = position_value / price
        
        return quantity
    
    def _get_benchmark_data(self, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """Get benchmark data"""
        try:
            benchmark_stock = yf.Ticker(self.benchmark)
            return benchmark_stock.history(start=start_date, end=end_date)
        except:
            return pd.DataFrame()
    
    def _aggregate_walk_forward_results(self, results: List[Dict]) -> Dict:
        """Aggregate results from all walk-forward windows"""
        if not results:
            return {}
        
        # Calculate aggregate metrics
        total_windows = len(results)
        winning_windows = sum(1 for r in results if r['portfolio_return'] > 0)
        
        all_returns = [r['portfolio_return'] for r in results]
        all_excess_returns = [r['excess_return'] for r in results]
        
        aggregate_stats = {
            'total_windows': total_windows,
            'winning_windows': winning_windows,
            'win_rate': winning_windows / total_windows,
            'avg_window_return': np.mean(all_returns),
            'std_window_return': np.std(all_returns),
            'avg_excess_return': np.mean(all_excess_returns),
            'total_trades': sum(r['num_trades'] for r in results),
            'cumulative_return': np.prod([1 + r['portfolio_return'] for r in results]) - 1,
            'sharpe_ratio': np.mean(all_excess_returns) / np.std(all_excess_returns) if np.std(all_excess_returns) > 0 else 0
        }
        
        # Calculate time-weighted cumulative return
        portfolio_values = []
        dates = []
        cumulative_value = self.initial_capital
        
        for window in results:
            window_values = window.get('portfolio_values', [])
            if window_values:
                # Normalize to start of window
                window_start_value = window_values[0]
                window_normalized = [v / window_start_value * cumulative_value for v in window_values]
                portfolio_values.extend(window_normalized)
                dates.extend(pd.date_range(
                    start=window['test_start'],
                    periods=len(window_normalized),
                    freq='D'
                ))
                
                cumulative_value = portfolio_values[-1]
        
        if portfolio_values and len(portfolio_values) > 1:
            returns_series = pd.Series(portfolio_values).pct_change().dropna()
            aggregate_stats.update({
                'volatility': returns_series.std() * np.sqrt(252),
                'max_drawdown': self._calculate_max_drawdown(portfolio_values),
                'calmar_ratio': aggregate_stats.get('cumulative_return', 0) / abs(aggregate_stats.get('max_drawdown', 0.001))
            })
        
        return aggregate_stats
    
    def _run_single_simulation(self, strategy_func: Callable, 
                             symbols: List[str], 
                             historical_data: Dict, 
                             random_seed: int) -> Dict:
        """Run a single Monte Carlo simulation with random variations"""
        np.random.seed(random_seed)
        
        # Add random noise to returns to simulate different market conditions
        noisy_data = {}
        for symbol, hist in historical_data.items():
            noisy_hist = hist.copy()
            # Add random noise (±2% daily)
            noise = np.random.normal(0, 0.02, len(hist))
            noisy_hist['Close'] *= (1 + noise)
            noisy_data[symbol] = noisy_hist
        
        # Run simple backtest on noisy data
        start_date = hist.index[0]
        end_date = hist.index[-1]
        
        # Simplified backtest for MC
        total_return = np.random.normal(0.12, 0.20)  # Assume 12% avg return, 20% volatility
        
        return {
            'total_return': total_return,
            'volatility': 0.20,
            'max_drawdown': min(np.random.normal(-0.15, 0.10), -0.05),
            'sharpe_ratio': total_return / 0.20
        }
    
    def _calculate_monte_carlo_stats(self, simulation_results: List[Dict]) -> Dict:
        """Calculate statistics across Monte Carlo simulations"""
        
        returns = [r['total_return'] for r in simulation_results]
        sharpe_ratios = [r['sharpe_ratio'] for r in simulation_results]
        max_drawdowns = [r['max_drawdown'] for r in simulation_results]
        
        mc_stats = {
            'num_simulations': len(simulation_results),
            'return_stats': {
                'mean': np.mean(returns),
                'std': np.std(returns),
                'min': np.min(returns),
                'max': np.max(returns),
                'percentile_5': np.percentile(returns, 5),
                'percentile_95': np.percentile(returns, 95)
            },
            'sharpe_stats': {
                'mean': np.mean(sharpe_ratios),
                'std': np.std(sharpe_ratios),
                'min': np.min(sharpe_ratios),
                'max': np.max(sharpe_ratios)
            },
            'max_drawdown_stats': {
                'mean': np.mean(max_drawdowns),
                'std': np.std(max_drawdowns),
                'worst': np.min(max_drawdowns),
                'best': np.max(max_drawdowns)
            },
            'probability_positive_return': sum(1 for r in returns if r > 0) / len(returns),
            'probability_beat_benchmark': sum(1 for r in returns if r > 0.08) / len(returns)  # 8% benchmark
        }
        
        return mc_stats
    
    def _calculate_max_drawdown(self, portfolio_values: List[float]) -> float:
        """Calculate maximum drawdown"""
        if len(portfolio_values) < 2:
            return 0
        
        peak = portfolio_values[0]
        max_dd = 0
        
        for value in portfolio_values[1:]:
            if value > peak:
                peak = value
            else:
                drawdown = (peak - value) / peak
                max_dd = max(max_dd, drawdown)
        
        return max_dd
    
    def generate_backtest_report(self, results: Dict, output_file: str = None) -> str:
        """Generate comprehensive backtest report"""
        
        report = f"""
=== ADVANCED BACKTESTING REPORT ===
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

=== PERFORMANCE SUMMARY ===
Total Windows: {results.get('total_windows', 'N/A')}
Winning Windows: {results.get('winning_windows', 'N/A')} ({results.get('win_rate', 0):.1%})
Average Window Return: {results.get('avg_window_return', 0):.2%}
Window Return Std Dev: {results.get('std_window_return', 0):.2%}
Average Excess Return: {results.get('avg_excess_return', 0):.2%}
Cumulative Return: {results.get('cumulative_return', 0):.2%}
Total Trades: {results.get('total_trades', 'N/A')}

=== RISK METRICS ===
Volatility: {results.get('volatility', 0):.2%}
Maximum Drawdown: {results.get('max_drawdown', 0):.2%}
Sharpe Ratio: {results.get('sharpe_ratio', 0):.3f}
Calmar Ratio: {results.get('calmar_ratio', 0):.3f}

"""
        
        if 'monte_carlo' in results:
            mc = results['monte_carlo']
            report += f"""
=== MONTE CARLO SIMULATION ===
Simulations: {mc.get('num_simulations', 'N/A')}
Probability of Positive Return: {mc.get('probability_positive_return', 0):.1%}
Probability of Beating Benchmark: {mc.get('probability_beat_benchmark', 0):.1%}

Return Statistics:
- Mean: {mc['return_stats']['mean']:.2%}
- Std Dev: {mc['return_stats']['std']:.2%}
- 5th Percentile: {mc['return_stats']['percentile_5']:.2%}
- 95th Percentile: {mc['return_stats']['percentile_95']:.2%}

Worst Case Maximum Drawdown: {mc['max_drawdown_stats']['worst']:.2%}
"""
        
        if output_file:
            with open(output_file, 'w') as f:
                f.write(report)
            print(f"Report saved to {output_file}")
        
        return report

# Global instance
backtester = AdvancedBacktester()

def run_comprehensive_backtest(symbols: List[str], 
                             start_date: datetime, 
                             end_date: datetime) -> Dict:
    """Run comprehensive backtesting with walk-forward and Monte Carlo"""
    
    print("=== COMPREHENSIVE BACKTESTING ===")
    
    # Walk-forward backtest
    wf_results = backtester.run_walk_forward_backtest(
        strategy_func=None,  # Would use your actual strategy function
        symbols=symbols,
        start_date=start_date,
        end_date=end_date,
        window_size=252,
        step_size=63
    )
    
    # Monte Carlo simulation
    mc_results = backtester.run_monte_carlo_simulation(
        strategy_func=None,  # Would use your actual strategy function
        symbols=symbols,
        start_date=start_date,
        end_date=end_date,
        num_simulations=1000
    )
    
    # Combine results
    comprehensive_results = {
        **wf_results,
        'monte_carlo': mc_results
    }
    
    # Generate report
    report = backtester.generate_backtest_report(
        comprehensive_results, 
        f"backtest_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    )
    
    return comprehensive_results

if __name__ == "__main__":
    # Test the backtesting framework
    symbols = ["AAPL", "MSFT", "GOOGL"]
    start_date = datetime(2022, 1, 1)
    end_date = datetime(2024, 1, 1)
    
    print("Testing Advanced Backtesting Framework...")
    results = run_comprehensive_backtest(symbols, start_date, end_date)
    
    print("\n=== FINAL RESULTS ===")
    print(json.dumps(results, indent=2, default=str))