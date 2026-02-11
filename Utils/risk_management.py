"""
Advanced Risk Management System
Provides correlation analysis, position sizing, VaR calculation, and portfolio risk metrics
"""
import numpy as np
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import json
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from scipy import stats
import warnings
warnings.filterwarnings('ignore')

@dataclass
class Position:
    symbol: str
    shares: float
    current_price: float
    market_value: float
    weight: float
    beta: float
    volatility: float
    expected_return: float
    confidence: float

@dataclass
class RiskMetrics:
    portfolio_value: float
    total_risk: float
    var_95: float  # Value at Risk 95%
    var_99: float  # Value at Risk 99%
    max_drawdown: float
    sharpe_ratio: float
    sortino_ratio: float
    beta_portfolio: float
    correlation_matrix: pd.DataFrame
    concentration_risk: float
    liquidity_risk: float
    sector_exposure: Dict[str, float]
    recommendations: List[str]

class RiskManager:
    def __init__(self, max_portfolio_risk: float = 0.15, max_position_size: float = 0.25):
        self.max_portfolio_risk = max_portfolio_risk  # 15% max portfolio risk
        self.max_position_size = max_position_size  # 25% max single position
        self.risk_free_rate = 0.02  # 2% annual risk-free rate
        
    def analyze_portfolio_risk(self, portfolio: Dict[str, float], 
                            recommendations: Dict[str, Dict]) -> RiskMetrics:
        """Comprehensive portfolio risk analysis"""
        print("Analyzing portfolio risk...")
        
        # Get current positions and market data
        positions = self._get_positions_data(portfolio)
        
        if not positions:
            return self._empty_risk_metrics()
        
        # Calculate correlation matrix
        correlation_matrix = self._calculate_correlation_matrix(positions)
        
        # Calculate portfolio metrics
        portfolio_value = sum(pos.market_value for pos in positions)
        total_risk = self._calculate_portfolio_risk(positions, correlation_matrix)
        
        # Calculate VaR
        var_95, var_99 = self._calculate_var(positions, correlation_matrix)
        
        # Calculate historical metrics
        max_drawdown, sharpe_ratio, sortino_ratio = self._calculate_performance_metrics(positions)
        
        # Calculate portfolio beta
        beta_portfolio = sum(pos.beta * pos.weight for pos in positions)
        
        # Concentration risk
        concentration_risk = self._calculate_concentration_risk(positions)
        
        # Liquidity risk
        liquidity_risk = self._calculate_liquidity_risk(positions)
        
        # Sector exposure
        sector_exposure = self._calculate_sector_exposure(positions)
        
        # Generate risk recommendations
        risk_recommendations = self._generate_risk_recommendations(
            positions, total_risk, concentration_risk, beta_portfolio, 
            correlation_matrix, sector_exposure
        )
        
        return RiskMetrics(
            portfolio_value=portfolio_value,
            total_risk=total_risk,
            var_95=var_95,
            var_99=var_99,
            max_drawdown=max_drawdown,
            sharpe_ratio=sharpe_ratio,
            sortino_ratio=sortino_ratio,
            beta_portfolio=beta_portfolio,
            correlation_matrix=correlation_matrix,
            concentration_risk=concentration_risk,
            liquidity_risk=liquidity_risk,
            sector_exposure=sector_exposure,
            recommendations=risk_recommendations
        )
    
    def _get_positions_data(self, portfolio: Dict[str, float]) -> List[Position]:
        """Get comprehensive position data"""
        positions = []
        
        for symbol, shares in portfolio.items():
            try:
                stock = yf.Ticker(symbol)
                hist = stock.history(period="1y")
                info = stock.info
                
                if hist.empty:
                    continue
                
                current_price = hist['Close'].iloc[-1]
                market_value = shares * current_price
                
                # Calculate daily returns for volatility
                returns = hist['Close'].pct_change().dropna()
                volatility = returns.std() * np.sqrt(252)
                
                # Expected return based on historical average
                expected_return = returns.mean() * 252
                
                # Get beta and other metrics
                beta = info.get('beta', 1.0)
                confidence = 0.5  # Default confidence
                
                positions.append(Position(
                    symbol=symbol,
                    shares=shares,
                    current_price=current_price,
                    market_value=market_value,
                    weight=0,  # Will be calculated after all positions are known
                    beta=beta,
                    volatility=volatility,
                    expected_return=expected_return,
                    confidence=confidence
                ))
                
            except Exception as e:
                print(f"Error getting data for {symbol}: {e}")
                continue
        
        # Calculate weights
        total_value = sum(pos.market_value for pos in positions)
        for pos in positions:
            pos.weight = pos.market_value / total_value if total_value > 0 else 0
        
        return positions
    
    def _calculate_correlation_matrix(self, positions: List[Position]) -> pd.DataFrame:
        """Calculate correlation matrix between positions"""
        if len(positions) < 2:
            return pd.DataFrame()
        
        # Get historical price data for all positions
        price_data = {}
        
        for pos in positions:
            try:
                stock = yf.Ticker(pos.symbol)
                hist = stock.history(period="1y")
                if not hist.empty:
                    price_data[pos.symbol] = hist['Close']
            except:
                continue
        
        if len(price_data) < 2:
            return pd.DataFrame()
        
        # Create DataFrame and calculate correlations
        price_df = pd.DataFrame(price_data)
        returns_df = price_df.pct_change().dropna()
        
        correlation_matrix = returns_df.corr()
        
        return correlation_matrix
    
    def _calculate_portfolio_risk(self, positions: List[Position], 
                                 correlation_matrix: pd.DataFrame) -> float:
        """Calculate portfolio volatility using correlation matrix"""
        if len(positions) < 2:
            return positions[0].volatility if positions else 0
        
        # Build covariance matrix from correlation and volatilities
        n = len(positions)
        cov_matrix = np.zeros((n, n))
        
        for i in range(n):
            for j in range(n):
                if i == j:
                    cov_matrix[i, j] = positions[i].volatility ** 2
                else:
                    symbol_i = positions[i].symbol
                    symbol_j = positions[j].symbol
                    correlation = correlation_matrix.loc[symbol_i, symbol_j] if (
                        symbol_i in correlation_matrix.index and 
                        symbol_j in correlation_matrix.columns
                    ) else 0.5  # Default correlation
                    
                    cov_matrix[i, j] = (positions[i].volatility * 
                                       positions[j].volatility * correlation)
        
        # Calculate portfolio variance
        weights = np.array([pos.weight for pos in positions])
        portfolio_variance = np.dot(weights.T, np.dot(cov_matrix, weights))
        
        return np.sqrt(portfolio_variance)
    
    def _calculate_var(self, positions: List[Position], 
                      correlation_matrix: pd.DataFrame) -> Tuple[float, float]:
        """Calculate Value at Risk (95% and 99%)"""
        portfolio_value = sum(pos.market_value for pos in positions)
        portfolio_volatility = self._calculate_portfolio_risk(positions, correlation_matrix)
        
        # VaR calculation (assuming normal distribution)
        z_95 = stats.norm.ppf(0.05)  # 5% quantile
        z_99 = stats.norm.ppf(0.01)  # 1% quantile
        
        # 1-day VaR
        var_95_1d = portfolio_value * portfolio_volatility * z_95 / np.sqrt(252)
        var_99_1d = portfolio_value * portfolio_volatility * z_99 / np.sqrt(252)
        
        # Convert to absolute values
        var_95 = abs(var_95_1d)
        var_99 = abs(var_99_1d)
        
        return var_95, var_99
    
    def _calculate_performance_metrics(self, positions: List[Position]) -> Tuple[float, float, float]:
        """Calculate historical performance metrics"""
        if not positions:
            return 0.0, 0.0, 0.0
        
        # Get portfolio historical returns
        portfolio_returns = pd.Series()
        
        for pos in positions:
            try:
                stock = yf.Ticker(pos.symbol)
                hist = stock.history(period="1y")
                if not hist.empty:
                    returns = hist['Close'].pct_change().dropna()
                    weighted_returns = returns * pos.weight
                    portfolio_returns = portfolio_returns.add(weighted_returns, fill_value=0)
            except:
                continue
        
        if portfolio_returns.empty:
            return 0.0, 0.0, 0.0
        
        # Max drawdown
        cumulative_returns = (1 + portfolio_returns).cumprod()
        running_max = cumulative_returns.expanding().max()
        drawdown = (cumulative_returns - running_max) / running_max
        max_drawdown = drawdown.min()
        
        # Sharpe ratio
        annual_return = portfolio_returns.mean() * 252
        annual_volatility = portfolio_returns.std() * np.sqrt(252)
        excess_return = annual_return - self.risk_free_rate
        sharpe_ratio = excess_return / annual_volatility if annual_volatility > 0 else 0
        
        # Sortino ratio
        negative_returns = portfolio_returns[portfolio_returns < 0]
        if len(negative_returns) > 0:
            downside_deviation = negative_returns.std() * np.sqrt(252)
            sortino_ratio = excess_return / downside_deviation if downside_deviation > 0 else 0
        else:
            sortino_ratio = sharpe_ratio
        
        return max_drawdown, sharpe_ratio, sortino_ratio
    
    def _calculate_concentration_risk(self, positions: List[Position]) -> float:
        """Calculate concentration risk (Herfindahl-Hirschman Index)"""
        if not positions:
            return 0.0
        
        hhi = sum(pos.weight ** 2 for pos in positions)
        return hhi
    
    def _calculate_liquidity_risk(self, positions: List[Position]) -> float:
        """Calculate liquidity risk based on trading volume"""
        if not positions:
            return 0.0
        
        liquidity_scores = []
        
        for pos in positions:
            try:
                stock = yf.Ticker(pos.symbol)
                hist = stock.history(period="30d")
                
                if not hist.empty:
                    # Average daily volume in dollars
                    avg_daily_volume_dollars = (hist['Volume'] * hist['Close']).mean()
                    position_value = pos.market_value
                    
                    # Days to liquidate at 10% of daily volume
                    days_to_liquidate = position_value / (avg_daily_volume_dollars * 0.1)
                    
                    # Liquidity score (lower is better)
                    if days_to_liquidate < 1:
                        score = 1.0  # Highly liquid
                    elif days_to_liquidate < 5:
                        score = 0.7
                    elif days_to_liquidate < 20:
                        score = 0.4
                    else:
                        score = 0.1  # Illiquid
                    
                    liquidity_scores.append(score)
                    
            except:
                liquidity_scores.append(0.5)  # Default
        
        # Weighted average liquidity score
        total_weight = sum(pos.weight for pos in positions)
        weighted_liquidity = sum(pos.weight * liquidity_scores[i] 
                               for i, pos in enumerate(positions)) / total_weight
        
        return 1 - weighted_liquidity  # Convert to risk measure
    
    def _calculate_sector_exposure(self, positions: List[Position]) -> Dict[str, float]:
        """Calculate sector exposure"""
        sector_weights = {}
        
        for pos in positions:
            try:
                stock = yf.Ticker(pos.symbol)
                info = stock.info
                sector = info.get('sector', 'Unknown')
                
                if sector not in sector_weights:
                    sector_weights[sector] = 0
                
                sector_weights[sector] += pos.weight
                
            except:
                sector_weights['Unknown'] = sector_weights.get('Unknown', 0) + pos.weight
        
        return sector_weights
    
    def _generate_risk_recommendations(self, positions: List[Position], total_risk: float,
                                     concentration_risk: float, beta_portfolio: float,
                                     correlation_matrix: pd.DataFrame, 
                                     sector_exposure: Dict[str, float]) -> List[str]:
        """Generate risk management recommendations"""
        recommendations = []
        
        # Portfolio risk recommendations
        if total_risk > self.max_portfolio_risk:
            recommendations.append(
                f"⚠️ High portfolio risk ({total_risk:.1%}). "
                f"Consider reducing position sizes or adding uncorrelated assets."
            )
        
        # Concentration risk
        if concentration_risk > 0.25:
            recommendations.append(
                f"⚠️ High concentration risk ({concentration_risk:.2f}). "
                "Diversify across more assets."
            )
        
        # Single position size
        max_position = max((pos.weight for pos in positions), default=0)
        if max_position > self.max_position_size:
            recommendations.append(
                f"⚠️ Large single position ({max_position:.1%}). "
                "Consider reducing to below 25% of portfolio."
            )
        
        # Beta exposure
        if beta_portfolio > 1.3:
            recommendations.append(
                f"⚠️ High beta exposure ({beta_portfolio:.2f}). "
                "Portfolio is highly sensitive to market movements."
            )
        elif beta_portfolio < 0.7:
            recommendations.append(
                f"ℹ️ Low beta exposure ({beta_portfolio:.2f}). "
                "Portfolio may underperform in bull markets."
            )
        
        # Sector concentration
        max_sector = max(sector_exposure.values()) if sector_exposure else 0
        if max_sector > 0.4:
            recommendations.append(
                f"⚠️ High sector concentration ({max_sector:.1%}). "
                "Consider diversifying across sectors."
            )
        
        # Correlation analysis
        if not correlation_matrix.empty and len(correlation_matrix) > 1:
            avg_correlation = correlation_matrix.values[np.triu_indices_from(correlation_matrix.values, k=1)].mean()
            if avg_correlation > 0.7:
                recommendations.append(
                    f"⚠️ High average correlation ({avg_correlation:.2f}). "
                    "Positions move together - consider adding uncorrelated assets."
                )
        
        # Positive recommendations
        if len(recommendations) == 0:
            recommendations.append("✅ Risk metrics within acceptable ranges.")
        
        return recommendations
    
    def calculate_optimal_position_size(self, symbol: str, signal_confidence: float,
                                     portfolio_value: float, current_positions: Dict[str, float]) -> Dict:
        """Calculate optimal position size using Kelly Criterion and risk constraints"""
        
        # Base position size from Kelly Criterion
        # Kelly % = (bp - q) / b where:
        # b = odds (expected return/loss)
        # p = probability of win
        # q = probability of loss (1-p)
        
        win_prob = signal_confidence
        loss_prob = 1 - win_prob
        
        # Assume 2:1 reward:risk ratio for long positions
        odds = 2.0
        kelly_fraction = (odds * win_prob - loss_prob) / odds
        
        # Apply safety factor (quarter Kelly for safety)
        kelly_fraction = max(kelly_fraction * 0.25, 0)
        
        # Apply constraints
        max_size_by_risk = self.max_position_size
        max_size_by_kelly = kelly_fraction
        
        # Get current exposure to this symbol
        current_exposure = current_positions.get(symbol, 0) / portfolio_value if portfolio_value > 0 else 0
        
        # Calculate recommended position size
        recommended_size = min(max_size_by_kelly, max_size_by_risk - current_exposure)
        
        # Risk adjustment based on portfolio volatility
        try:
            current_positions_data = self._get_positions_data(current_positions)
            if len(current_positions_data) > 1:
                portfolio_volatility = self._calculate_portfolio_risk(
                    current_positions_data, 
                    self._calculate_correlation_matrix(current_positions_data)
                )
                
                # Reduce position size if portfolio is already volatile
                risk_adjustment = max(1 - (portfolio_volatility / self.max_portfolio_risk), 0.5)
                recommended_size *= risk_adjustment
        except:
            pass
        
        return {
            'symbol': symbol,
            'kelly_fraction': kelly_fraction,
            'recommended_position_pct': max(recommended_size, 0),
            'recommended_position_value': max(recommended_size * portfolio_value, 0),
            'max_allowed_size': max_size_by_risk,
            'current_exposure': current_exposure,
            'risk_adjustment_factor': risk_adjustment if 'risk_adjustment' in locals() else 1.0,
            'confidence_level': signal_confidence
        }
    
    def _empty_risk_metrics(self) -> RiskMetrics:
        """Return empty risk metrics for empty portfolio"""
        return RiskMetrics(
            portfolio_value=0,
            total_risk=0,
            var_95=0,
            var_99=0,
            max_drawdown=0,
            sharpe_ratio=0,
            sortino_ratio=0,
            beta_portfolio=0,
            correlation_matrix=pd.DataFrame(),
            concentration_risk=0,
            liquidity_risk=0,
            sector_exposure={},
            recommendations=["No positions to analyze"]
        )

# Global instance
risk_manager = RiskManager()

def analyze_portfolio_risk(portfolio: Dict[str, float], 
                         recommendations: Dict[str, Dict]) -> RiskMetrics:
    """Analyze portfolio risk metrics"""
    return risk_manager.analyze_portfolio_risk(portfolio, recommendations)

def get_position_sizing(symbol: str, signal_confidence: float,
                      portfolio_value: float, current_positions: Dict[str, float]) -> Dict:
    """Get optimal position sizing recommendation"""
    return risk_manager.calculate_optimal_position_size(
        symbol, signal_confidence, portfolio_value, current_positions
    )

if __name__ == "__main__":
    # Test risk management
    test_portfolio = {
        'AAPL': 10,
        'MSFT': 5,
        'GOOGL': 3,
        'TSLA': 2
    }
    
    test_recommendations = {
        'AAPL': {'prediction': 'bullish', 'confidence': 0.75},
        'MSFT': {'prediction': 'neutral', 'confidence': 0.6},
        'GOOGL': {'prediction': 'bearish', 'confidence': 0.8},
        'TSLA': {'prediction': 'bullish', 'confidence': 0.65}
    }
    
    print("=== PORTFOLIO RISK ANALYSIS ===")
    risk_metrics = analyze_portfolio_risk(test_portfolio, test_recommendations)
    
    print(f"Portfolio Value: ${risk_metrics.portfolio_value:,.2f}")
    print(f"Total Risk: {risk_metrics.total_risk:.2%}")
    print(f"VaR 95%: ${risk_metrics.var_95:,.2f}")
    print(f"Sharpe Ratio: {risk_metrics.sharpe_ratio:.3f}")
    print(f"Max Drawdown: {risk_metrics.max_drawdown:.2%}")
    print(f"Concentration Risk: {risk_metrics.concentration_risk:.3f}")
    
    print("\nRECOMMENDATIONS:")
    for rec in risk_metrics.recommendations:
        print(f"• {rec}")
    
    print("\nSector Exposure:")
    for sector, weight in risk_metrics.sector_exposure.items():
        print(f"• {sector}: {weight:.1%}")
    
    # Test position sizing
    print(f"\n=== POSITION SIZING TEST ===")
    position_rec = get_position_sizing('NVDA', 0.8, 100000, test_portfolio)
    print(json.dumps(position_rec, indent=2))