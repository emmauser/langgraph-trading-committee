"""
Multi-Timeframe Analysis System
Analyzes stocks across 1-day, 5-day, 1-week, 1-month, 3-month, 6-month, 1-year horizons
Provides time-weighted predictions and trend consistency analysis
"""
import numpy as np
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import json
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from perplexipy import PerplexityClient

@dataclass
class TimeframeAnalysis:
    timeframe: str
    period_days: int
    return_pct: float
    volatility: float
    trend_strength: float
    support_level: float
    resistance_level: float
    volume_trend: str
    momentum_score: float
    prediction: str
    confidence: float

class MultiTimeframeAnalyzer:
    def __init__(self):
        self.client = PerplexityClient(key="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")
        
        # Define timeframes
        self.timeframes = {
            '1d': {'period': 1, 'weight': 0.10},
            '5d': {'period': 5, 'weight': 0.10},
            '1w': {'period': 7, 'weight': 0.10},
            '1m': {'period': 30, 'weight': 0.15},
            '3m': {'period': 90, 'weight': 0.20},
            '6m': {'period': 180, 'weight': 0.20},
            '1y': {'period': 365, 'weight': 0.15}
        }
    
    def analyze_all_timeframes(self, ticker: str) -> Dict[str, TimeframeAnalysis]:
        """Analyze ticker across all defined timeframes"""
        print(f"Analyzing {ticker} across multiple timeframes...")
        
        # Get extended historical data
        end_date = datetime.now()
        start_date = end_date - timedelta(days=400)  # Get extra data for calculations
        
        try:
            stock = yf.Ticker(ticker)
            df = stock.history(start=start_date, end=end_date)
            
            if df.empty:
                return {"error": "No historical data available"}
            
            current_price = df['Close'].iloc[-1]
            analyses = {}
            
            for tf_name, tf_config in self.timeframes.items():
                analysis = self._analyze_single_timeframe(
                    df, ticker, tf_name, tf_config['period'], current_price
                )
                analyses[tf_name] = analysis
            
            return analyses
            
        except Exception as e:
            return {"error": f"Timeframe analysis failed: {str(e)}"}
    
    def _analyze_single_timeframe(self, df: pd.DataFrame, ticker: str, 
                                 timeframe_name: str, period_days: int, 
                                 current_price: float) -> TimeframeAnalysis:
        """Analyze a single timeframe"""
        if len(df) < period_days + 20:  # Need extra data for calculations
            period_days = len(df) - 20
        
        if period_days <= 0:
            return TimeframeAnalysis(
                timeframe=timeframe_name,
                period_days=0,
                return_pct=0.0,
                volatility=0.0,
                trend_strength=0.0,
                support_level=current_price,
                resistance_level=current_price,
                volume_trend="neutral",
                momentum_score=0.0,
                prediction="neutral",
                confidence=0.0
            )
        
        # Get data for the specific period
        tf_data = df.tail(period_days + 1)
        start_price = tf_data['Close'].iloc[0]
        tf_data = tf_data.iloc[1:]  # Exclude start price for calculations
        
        # Calculate metrics
        return_pct = (current_price / start_price - 1) * 100
        
        # Volatility (annualized)
        returns = tf_data['Close'].pct_change().dropna()
        volatility = returns.std() * np.sqrt(252) * 100
        
        # Trend strength (using linear regression slope)
        x = np.arange(len(tf_data))
        y = tf_data['Close'].values
        trend_slope = np.polyfit(x, y, 1)[0]
        trend_strength = abs(trend_slope) / current_price * 100  # Normalize by price
        
        # Support and resistance levels
        support_level, resistance_level = self._calculate_support_resistance(tf_data)
        
        # Volume trend
        volume_trend = self._analyze_volume_trend(tf_data)
        
        # Momentum score (combination of return and trend strength)
        momentum_score = (return_pct / 100) + (trend_strength / 50)  # Normalize
        
        # Prediction based on metrics
        prediction, confidence = self._generate_timeframe_prediction(
            return_pct, volatility, trend_strength, momentum_score, volume_trend
        )
        
        return TimeframeAnalysis(
            timeframe=timeframe_name,
            period_days=period_days,
            return_pct=return_pct,
            volatility=volatility,
            trend_strength=trend_strength,
            support_level=support_level,
            resistance_level=resistance_level,
            volume_trend=volume_trend,
            momentum_score=momentum_score,
            prediction=prediction,
            confidence=confidence
        )
    
    def _calculate_support_resistance(self, df: pd.DataFrame) -> Tuple[float, float]:
        """Calculate dynamic support and resistance levels"""
        if len(df) < 10:
            return df['Close'].min(), df['Close'].max()
        
        # Find local minima and maxima
        lows = []
        highs = []
        
        for i in range(2, len(df) - 2):
            # Local minimum (support)
            if (df['Low'].iloc[i] < df['Low'].iloc[i-1] and 
                df['Low'].iloc[i] < df['Low'].iloc[i-2] and
                df['Low'].iloc[i] < df['Low'].iloc[i+1] and 
                df['Low'].iloc[i] < df['Low'].iloc[i+2]):
                lows.append(df['Low'].iloc[i])
            
            # Local maximum (resistance)
            if (df['High'].iloc[i] > df['High'].iloc[i-1] and 
                df['High'].iloc[i] > df['High'].iloc[i-2] and
                df['High'].iloc[i] > df['High'].iloc[i+1] and 
                df['High'].iloc[i] > df['High'].iloc[i+2]):
                highs.append(df['High'].iloc[i])
        
        # If no clear levels found, use recent min/max
        if not lows:
            lows = [df['Low'].tail(20).min()]
        if not highs:
            highs = [df['High'].tail(20).max()]
        
        # Use the most recent levels
        support = max(lows[-3:]) if len(lows) >= 3 else max(lows)
        resistance = min(highs[-3:]) if len(highs) >= 3 else min(highs)
        
        return support, resistance
    
    def _analyze_volume_trend(self, df: pd.DataFrame) -> str:
        """Analyze volume trend within timeframe"""
        if len(df) < 10:
            return "neutral"
        
        # Split into two halves for comparison
        mid_point = len(df) // 2
        first_half_volume = df['Volume'].iloc[:mid_point].mean()
        second_half_volume = df['Volume'].iloc[mid_point:].mean()
        
        if second_half_volume > first_half_volume * 1.3:
            return "increasing"
        elif second_half_volume < first_half_volume * 0.7:
            return "decreasing"
        else:
            return "stable"
    
    def _generate_timeframe_prediction(self, return_pct: float, volatility: float, 
                                      trend_strength: float, momentum_score: float, 
                                      volume_trend: str) -> Tuple[str, float]:
        """Generate prediction and confidence for timeframe"""
        
        # Score calculation
        score = 0
        
        # Return contribution
        if return_pct > 5:
            score += 2
        elif return_pct > 2:
            score += 1
        elif return_pct < -5:
            score -= 2
        elif return_pct < -2:
            score -= 1
        
        # Trend strength contribution
        if trend_strength > 2:
            score += 2 if return_pct > 0 else -2
        elif trend_strength > 1:
            score += 1 if return_pct > 0 else -1
        
        # Volume trend contribution
        if volume_trend == "increasing":
            score += 1
        elif volume_trend == "decreasing":
            score -= 0.5
        
        # Momentum contribution
        score += momentum_score * 5
        
        # Volatility adjustment (higher volatility reduces confidence)
        confidence_adjustment = max(0, 1 - (volatility / 100))
        
        # Determine prediction
        if score > 2:
            prediction = "bullish"
        elif score < -2:
            prediction = "bearish"
        else:
            prediction = "neutral"
        
        # Calculate confidence
        confidence = min(abs(score) / 4 * confidence_adjustment, 0.95)
        
        return prediction, confidence
    
    def get_consensus_analysis(self, ticker: str, analyses: Dict[str, TimeframeAnalysis]) -> Dict:
        """Generate consensus across all timeframes"""
        if "error" in analyses:
            return analyses
        
        # Weighted prediction
        weighted_score = 0
        total_weight = 0
        confidence_scores = []
        
        timeframe_predictions = {}
        
        for tf_name, analysis in analyses.items():
            weight = self.timeframes[tf_name]['weight']
            
            # Convert prediction to score
            pred_score = 0
            if analysis.prediction == "bullish":
                pred_score = analysis.confidence
            elif analysis.prediction == "bearish":
                pred_score = -analysis.confidence
            
            weighted_score += pred_score * weight
            total_weight += weight
            confidence_scores.append(analysis.confidence)
            
            timeframe_predictions[tf_name] = {
                'prediction': analysis.prediction,
                'confidence': analysis.confidence,
                'return_pct': analysis.return_pct,
                'volatility': analysis.volatility
            }
        
        # Final consensus
        if total_weight > 0:
            final_score = weighted_score / total_weight
        else:
            final_score = 0
        
        if final_score > 0.3:
            consensus_prediction = "bullish"
        elif final_score < -0.3:
            consensus_prediction = "bearish"
        else:
            consensus_prediction = "neutral"
        
        consensus_confidence = abs(final_score)
        avg_confidence = np.mean(confidence_scores) if confidence_scores else 0
        
        # Trend consistency analysis
        trend_consistency = self._analyze_trend_consistency(analyses)
        
        # Time-weighted return forecast
        time_weighted_return = self._calculate_time_weighted_return(analyses)
        
        return {
            'ticker': ticker,
            'consensus_prediction': consensus_prediction,
            'consensus_confidence': consensus_confidence,
            'average_confidence': avg_confidence,
            'trend_consistency': trend_consistency,
            'time_weighted_return_30d': time_weighted_return,
            'timeframe_predictions': timeframe_predictions,
            'detailed_analysis': {tf_name: {
                'return_pct': analysis.return_pct,
                'volatility': analysis.volatility,
                'trend_strength': analysis.trend_strength,
                'support': analysis.support_level,
                'resistance': analysis.resistance_level,
                'volume_trend': analysis.volume_trend,
                'momentum_score': analysis.momentum_score,
                'prediction': analysis.prediction,
                'confidence': analysis.confidence
            } for tf_name, analysis in analyses.items()},
            'analysis_summary': self._generate_analysis_summary(analyses, consensus_prediction),
            'timestamp': datetime.now().isoformat()
        }
    
    def _analyze_trend_consistency(self, analyses: Dict[str, TimeframeAnalysis]) -> Dict:
        """Analyze how consistent trends are across timeframes"""
        predictions = [analysis.prediction for analysis in analyses.values()]
        
        # Count predictions
        bullish_count = predictions.count("bullish")
        bearish_count = predictions.count("bearish")
        neutral_count = predictions.count("neutral")
        
        total = len(predictions)
        
        # Consistency score
        max_count = max(bullish_count, bearish_count, neutral_count)
        consistency_score = max_count / total if total > 0 else 0
        
        # Dominant trend
        if bullish_count >= bearish_count and bullish_count >= neutral_count:
            dominant_trend = "bullish"
        elif bearish_count >= bullish_count and bearish_count >= neutral_count:
            dominant_trend = "bearish"
        else:
            dominant_trend = "neutral"
        
        return {
            'consistency_score': consistency_score,
            'dominant_trend': dominant_trend,
            'prediction_distribution': {
                'bullish': bullish_count,
                'bearish': bearish_count,
                'neutral': neutral_count
            },
            'is_consistent': consistency_score > 0.6
        }
    
    def _calculate_time_weighted_return(self, analyses: Dict[str, TimeframeAnalysis]) -> float:
        """Calculate time-weighted return forecast for next 30 days"""
        # Use shorter timeframes for near-term prediction
        short_tf_weights = {
            '1d': 0.3,
            '5d': 0.3,
            '1w': 0.2,
            '1m': 0.2
        }
        
        weighted_return = 0
        total_weight = 0
        
        for tf_name, weight in short_tf_weights.items():
            if tf_name in analyses:
                analysis = analyses[tf_name]
                # Normalize return to 30-day period
                period_ratio = 30 / analysis.period_days
                normalized_return = analysis.return_pct * period_ratio
                
                weighted_return += normalized_return * weight
                total_weight += weight
        
        if total_weight > 0:
            return weighted_return / total_weight
        else:
            return 0.0
    
    def _generate_analysis_summary(self, analyses: Dict[str, TimeframeAnalysis], 
                                  consensus_prediction: str) -> str:
        """Generate LLM-powered analysis summary"""
        
        # Prepare data for LLM
        analysis_data = []
        for tf_name, analysis in analyses.items():
            analysis_data.append(
                f"{tf_name}: {analysis.prediction} ({analysis.confidence:.1%} confidence), "
                f"Return: {analysis.return_pct:.2f}%, Volatility: {analysis.volatility:.2f}%"
            )
        
        analysis_text = "\n".join(analysis_data)
        
        prompt = f"""
        You are an expert technical analyst specializing in multi-timeframe analysis.

        TASK:
        Provide a concise summary of the multi-timeframe analysis results.

        CONSENSUS: {consensus_prediction}

        TIMEFRAME BREAKDOWN:
        {analysis_text}

        Focus on:
        1. Trend consistency across timeframes
        2. Key support/resistance levels
        3. Volatility patterns
        4. Volume confirmation
        5. Key timeframe drivers

        Provide a 2-3 sentence summary that captures the essential trading implications.
        """
        
        try:
            response = self.client.query(prompt)
            return response.strip()
        except:
            return f"Multi-timeframe analysis shows {consensus_prediction} consensus with mixed timeframe signals."

# Global instance
multi_timeframe_analyzer = MultiTimeframeAnalyzer()

def get_multi_timeframe_analysis(ticker: str) -> Dict:
    """Get comprehensive multi-timeframe analysis"""
    analyses = multi_timeframe_analyzer.analyze_all_timeframes(ticker)
    return multi_timeframe_analyzer.get_consensus_analysis(ticker, analyses)

if __name__ == "__main__":
    # Test the multi-timeframe analyzer
    tickers = ["AAPL", "TSLA", "MSFT"]
    
    for ticker in tickers:
        print(f"\n=== MULTI-TIMEFRAME ANALYSIS FOR {ticker} ===")
        analysis = get_multi_timeframe_analysis(ticker)
        print(json.dumps(analysis, indent=2, default=str))