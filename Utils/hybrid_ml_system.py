"""
Hybrid ML + LLM Prediction System
Combines traditional machine learning (XGBoost, LSTM) with LLM qualitative analysis
"""

import numpy as np
import pandas as pd
import yfinance as yf
import joblib
import tensorflow as tf
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout
from sklearn.ensemble import RandomForestClassifier, GradientBoostingRegressor
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, MinMaxScaler
from sklearn.metrics import accuracy_score, mean_squared_error
import warnings

warnings.filterwarnings("ignore")

from datetime import datetime, timedelta
import json
import os
from typing import Dict, List, Tuple, Optional
from perplexity import Perplexity
from Config.settings import PERPLEXITY_API_KEY

# Import our components
from Alpha_Expert_Enhanced import advanced_alpha
from ensemble_weights import ensemble_weights


class HybridMLSystem:
    def __init__(self, model_dir="ml_models"):
        self.model_dir = model_dir
        os.makedirs(model_dir, exist_ok=True)

        # Initialize ML models
        self.xgb_classifier = None
        self.lstm_model = None
        self.rf_classifier = None

        # Scalers
        self.feature_scaler = StandardScaler()
        self.price_scaler = MinMaxScaler()

        # Perplexity client for LLM analysis
        self.client = Perplexity()

        # Feature engineering parameters
        self.lookback_period = 60
        self.prediction_horizon = 5

    def prepare_training_data(
        self, ticker: str, years_back: int = 3
    ) -> Tuple[pd.DataFrame, pd.Series]:
        """Prepare comprehensive training data with 50+ features"""
        print(f"Preparing training data for {ticker}...")

        # Fetch historical data
        end_date = datetime.now()
        start_date = end_date - timedelta(days=years_back * 365)

        stock = yf.Ticker(ticker)
        df = stock.history(start=start_date, end=end_date)

        if df.empty or len(df) < self.lookback_period + self.prediction_horizon:
            raise ValueError(f"Insufficient data for {ticker}")

        # Get fundamental data
        info = stock.info

        # Create comprehensive features
        features = pd.DataFrame(index=df.index)

        # === PRICE FEATURES ===
        features["returns_1d"] = df["Close"].pct_change(1)
        features["returns_5d"] = df["Close"].pct_change(5)
        features["returns_10d"] = df["Close"].pct_change(10)
        features["returns_20d"] = df["Close"].pct_change(20)

        # === VOLATILITY FEATURES ===
        features["volatility_5d"] = features["returns_1d"].rolling(5).std()
        features["volatility_20d"] = features["returns_1d"].rolling(20).std()
        features["volatility_ratio"] = (
            features["volatility_5d"] / features["volatility_20d"]
        )

        # === MOMENTUM FEATURES ===
        features["momentum_10d"] = df["Close"] / df["Close"].shift(10) - 1
        features["momentum_30d"] = df["Close"] / df["Close"].shift(30) - 1
        features["momentum_60d"] = df["Close"] / df["Close"].shift(60) - 1

        # === TECHNICAL INDICATORS ===
        # RSI
        features["rsi_14"] = self._calculate_rsi(df["Close"], 14)
        features["rsi_30"] = self._calculate_rsi(df["Close"], 30)

        # Moving averages
        features["sma_10"] = df["Close"].rolling(10).mean()
        features["sma_30"] = df["Close"].rolling(30).mean()
        features["sma_60"] = df["Close"].rolling(60).mean()
        features["price_sma10_ratio"] = df["Close"] / features["sma_10"]
        features["price_sma30_ratio"] = df["Close"] / features["sma_30"]

        # Bollinger Bands
        features["bb_upper"] = features["sma_20"] + (
            features["returns_1d"].rolling(20).std() * 2
        )
        features["bb_lower"] = features["sma_20"] - (
            features["returns_1d"].rolling(20).std() * 2
        )
        features["bb_position"] = (df["Close"] - features["bb_lower"]) / (
            features["bb_upper"] - features["bb_lower"]
        )

        # === VOLUME FEATURES ===
        features["volume_sma10"] = df["Volume"].rolling(10).mean()
        features["volume_sma30"] = df["Volume"].rolling(30).mean()
        features["volume_ratio"] = df["Volume"] / features["volume_sma10"]
        features["price_volume"] = df["Close"] * df["Volume"]

        # === PRICE PATTERNS ===
        features["high_low_ratio"] = df["High"] / df["Low"]
        features["open_close_ratio"] = df["Open"] / df["Close"]
        features["gap"] = (df["Open"] - df["Close"].shift(1)) / df["Close"].shift(1)

        # === LAGGED FEATURES ===
        for lag in [1, 2, 3, 5, 10]:
            features[f"return_lag_{lag}"] = features["returns_1d"].shift(lag)
            features[f"volume_lag_{lag}"] = features["volume_ratio"].shift(lag)

        # === FUNDAMENTAL FEATURES (static but repeated) ===
        fundamental_features = {
            "pe_ratio": info.get("forwardPE", info.get("trailingPE", np.nan)),
            "pb_ratio": info.get("priceToBook", np.nan),
            "roe": info.get("returnOnEquity", 0),
            "debt_equity": info.get("debtToEquity", 0),
            "market_cap": info.get("marketCap", 0),
            "beta": info.get("beta", 1.0),
            "sector": info.get("sector", "Unknown"),
        }

        for key, value in fundamental_features.items():
            if isinstance(value, (int, float)):
                features[key] = value

        # === TARGET VARIABLE ===
        # Create target: 5-day return direction
        future_returns = df["Close"].shift(-self.prediction_horizon) / df["Close"] - 1
        target_direction = (future_returns > 0.02).astype(
            int
        )  # 2% threshold for buy signal
        target_return = future_returns

        # Remove NaN values
        valid_idx = ~(features.isna().any(axis=1) | target_direction.isna())
        features_clean = features[valid_idx]
        target_direction_clean = target_direction[valid_idx]
        target_return_clean = target_return[valid_idx]

        return features_clean, target_direction_clean, target_return_clean

    def _calculate_rsi(self, prices: pd.Series, period: int) -> pd.Series:
        """Calculate RSI"""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi

    def train_xgboost_model(self, features: pd.DataFrame, target: pd.Series) -> None:
        """Train XGBoost classifier"""
        print("Training XGBoost model...")

        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            features, target, test_size=0.2, random_state=42, stratify=target
        )

        # Scale features
        X_train_scaled = self.feature_scaler.fit_transform(X_train)
        X_test_scaled = self.feature_scaler.transform(X_test)

        # Train model
        self.xgb_classifier = GradientBoostingRegressor(
            n_estimators=100, learning_rate=0.1, max_depth=6, random_state=42
        )

        self.xgb_classifier.fit(X_train_scaled, y_train)

        # Evaluate
        y_pred = self.xgb_classifier.predict(X_test_scaled)
        mse = mean_squared_error(y_test, y_pred)

        print(f"XGBoost MSE: {mse:.6f}")

        # Save model
        joblib.dump(self.xgb_classifier, f"{self.model_dir}/xgboost_model.joblib")

    def train_lstm_model(
        self, features: pd.DataFrame, target_returns: pd.Series
    ) -> None:
        """Train LSTM model for time series prediction"""
        print("Training LSTM model...")

        # Prepare sequences
        sequences = []
        targets = []

        for i in range(self.lookback_period, len(features)):
            seq_features = features.iloc[i - self.lookback_period : i].values
            target_val = target_returns.iloc[i]

            if not np.isnan(seq_features).any() and not np.isnan(target_val):
                sequences.append(seq_features)
                targets.append(target_val)

        if len(sequences) < 100:
            print("Insufficient sequences for LSTM training")
            return

        X = np.array(sequences)
        y = np.array(targets)

        # Scale features
        n_samples, timesteps, n_features = X.shape
        X_reshaped = X.reshape(-1, n_features)
        X_scaled = self.feature_scaler.fit_transform(X_reshaped)
        X_scaled = X_scaled.reshape(n_samples, timesteps, n_features)

        # Scale targets
        y_scaled = self.price_scaler.fit_transform(y.reshape(-1, 1)).flatten()

        # Split data
        split_idx = int(0.8 * len(X_scaled))
        X_train, X_test = X_scaled[:split_idx], X_scaled[split_idx:]
        y_train, y_test = y_scaled[:split_idx], y_scaled[split_idx:]

        # Build LSTM model
        self.lstm_model = Sequential(
            [
                LSTM(50, return_sequences=True, input_shape=(timesteps, n_features)),
                Dropout(0.2),
                LSTM(50, return_sequences=False),
                Dropout(0.2),
                Dense(25),
                Dense(1),
            ]
        )

        self.lstm_model.compile(optimizer="adam", loss="mse", metrics=["mae"])

        # Train model
        history = self.lstm_model.fit(
            X_train, y_train, epochs=50, batch_size=32, validation_split=0.2, verbose=0
        )

        # Evaluate
        test_loss, test_mae = self.lstm_model.evaluate(X_test, y_test, verbose=0)
        print(f"LSTM Test Loss: {test_loss:.6f}, MAE: {test_mae:.6f}")

        # Save model
        self.lstm_model.save(f"{self.model_dir}/lstm_model.h5")

    def train_random_forest(self, features: pd.DataFrame, target: pd.Series) -> None:
        """Train Random Forest classifier"""
        print("Training Random Forest model...")

        X_train, X_test, y_train, y_test = train_test_split(
            features, target, test_size=0.2, random_state=42, stratify=target
        )

        X_train_scaled = self.feature_scaler.transform(X_train)
        X_test_scaled = self.feature_scaler.transform(X_test)

        self.rf_classifier = RandomForestClassifier(
            n_estimators=200, max_depth=10, random_state=42, n_jobs=-1
        )

        self.rf_classifier.fit(X_train_scaled, y_train)

        # Evaluate
        y_pred = self.rf_classifier.predict(X_test_scaled)
        accuracy = accuracy_score(y_test, y_pred)

        print(f"Random Forest Accuracy: {accuracy:.4f}")

        # Save model
        joblib.dump(self.rf_classifier, f"{self.model_dir}/rf_model.joblib")

    def load_models(self):
        """Load pre-trained models"""
        try:
            self.xgb_classifier = joblib.load(f"{self.model_dir}/xgboost_model.joblib")
            self.rf_classifier = joblib.load(f"{self.model_dir}/rf_model.joblib")
            self.lstm_model = tf.keras.models.load_model(
                f"{self.model_dir}/lstm_model.h5"
            )
            print("Models loaded successfully")
        except:
            print("No pre-trained models found, need to train first")

    def predict_hybrid(self, ticker: str, days_horizon: int = 5) -> Dict:
        """Generate hybrid prediction combining ML models and LLM analysis"""
        print(f"Generating hybrid prediction for {ticker}...")

        # Get current features
        try:
            features, _, _ = self.prepare_training_data(ticker, years_back=1)
            if features.empty:
                return {"error": "Unable to prepare features"}

            current_features = features.iloc[-1:].values

            # ML Predictions
            ml_predictions = self._get_ml_predictions(current_features)

            # LLM Analysis
            llm_analysis = self._get_llm_analysis(ticker, ml_predictions, days_horizon)

            # Ensemble weights
            expert_predictions = {
                "ml_xgboost": ml_predictions.get("xgboost_direction", "neutral"),
                "ml_random_forest": ml_predictions.get("rf_direction", "neutral"),
                "ml_lstm": ml_predictions.get("lstm_direction", "neutral"),
                "llm_qualitative": llm_analysis.get("prediction", "neutral"),
            }

            # Get consensus from ensemble system
            consensus_prediction, consensus_confidence = (
                ensemble_weights.get_consensus_score(expert_predictions)
            )

            return {
                "ticker": ticker,
                "ml_predictions": ml_predictions,
                "llm_analysis": llm_analysis,
                "expert_predictions": expert_predictions,
                "consensus_prediction": consensus_prediction,
                "consensus_confidence": consensus_confidence,
                "recommendation": self._generate_final_recommendation(
                    ml_predictions,
                    llm_analysis,
                    consensus_prediction,
                    consensus_confidence,
                ),
                "timestamp": datetime.now().isoformat(),
            }

        except Exception as e:
            return {"error": f"Prediction failed: {str(e)}"}

    def _get_ml_predictions(self, features: np.ndarray) -> Dict:
        """Get predictions from all ML models"""
        predictions = {}

        # Scale features
        features_scaled = self.feature_scaler.transform(features)

        # XGBoost prediction
        if self.xgb_classifier:
            xgb_pred = self.xgb_classifier.predict(features_scaled)[0]
            predictions["xgboost_score"] = float(xgb_pred)
            predictions["xgboost_direction"] = (
                "bullish"
                if xgb_pred > 0.5
                else "bearish"
                if xgb_pred < 0.3
                else "neutral"
            )

        # Random Forest prediction
        if self.rf_classifier:
            rf_pred = self.rf_classifier.predict(features_scaled)[0]
            predictions["rf_score"] = float(rf_pred)
            predictions["rf_direction"] = (
                "bullish"
                if rf_pred > 0.5
                else "bearish"
                if rf_pred < 0.3
                else "neutral"
            )

            # Get feature importance
            if hasattr(self.rf_classifier, "feature_importances_"):
                predictions["rf_feature_importance"] = dict(
                    zip(
                        [
                            f"feature_{i}"
                            for i in range(len(self.rf_classifier.feature_importances_))
                        ],
                        self.rf_classifier.feature_importances_,
                    )
                )

        # LSTM prediction
        if self.lstm_model:
            # For LSTM, we need a sequence - use recent history
            lstm_pred = self.lstm_model.predict(features_scaled.reshape(1, 1, -1))[0][0]
            predictions["lstm_score"] = float(lstm_pred)
            predictions["lstm_direction"] = (
                "bullish"
                if lstm_pred > 0.02
                else "bearish"
                if lstm_pred < -0.02
                else "neutral"
            )

        return predictions

    def _get_llm_analysis(
        self, ticker: str, ml_predictions: Dict, days_horizon: int
    ) -> Dict:
        """Get qualitative LLM analysis incorporating ML predictions"""
        # Get enhanced alpha data
        alpha_data = advanced_alpha.calculate_advanced_alpha_factors(ticker)

        if "error" in alpha_data:
            return {"error": "Failed to get alpha data"}

        prompt = f"""
        You are a Senior Quantitative Analyst integrating ML model outputs with fundamental analysis.

        TASK:
        Provide sophisticated analysis for {ticker} for the next {days_horizon} days, incorporating ML model predictions.

        ML MODEL OUTPUTS:
        XGBoost Score: {ml_predictions.get("xgboost_score", "N/A")} (Direction: {ml_predictions.get("xgboost_direction", "N/A")})
        Random Forest Score: {ml_predictions.get("rf_score", "N/A")} (Direction: {ml_predictions.get("rf_direction", "N/A")})
        LSTM Score: {ml_predictions.get("lstm_score", "N/A")} (Direction: {ml_predictions.get("lstm_direction", "N/A")})

        MARKET DATA:
        Current Price: ${alpha_data["metadata"]["current_price"]:.2f}
        RSI (14): {alpha_data["technical"]["rsi_14"]:.2f}
        Momentum (1M): {alpha_data["momentum"]["1m"]:.2%}
        Volatility: {alpha_data["technical"]["historical_vol"]:.2%}
        Volume Trend: {alpha_data["volume"]["trend"]}
        P/E Ratio: {alpha_data["fundamentals"]["pe_ratio"]:.2f}
        ROE: {alpha_data["fundamentals"]["roe"]:.2%}
        Sentiment Score: {alpha_data["sentiment"].get("sentiment_score", 0):.3f}

        ANALYSIS REQUIREMENTS:
        1. Evaluate ML model consensus and confidence
        2. Cross-reference with technical and fundamental indicators
        3. Assess risk factors and potential catalysts
        4. Consider market regime and volatility
        5. Provide actionable recommendation with risk assessment

        OUTPUT FORMAT:
        {{
            "analysis": "Detailed qualitative analysis integrating ML and market data",
            "ml_assessment": "Evaluation of ML model predictions and consensus",
            "risk_factors": ["Risk factor 1", "Risk factor 2"],
            "catalysts": ["Catalyst 1", "Catalyst 2"],
            "prediction": "bullish/bearish/neutral",
            "confidence_level": 85,
            "key_factors": ["Factor 1", "Factor 2", "Factor 3"],
            "price_target": "$XXX.XX",
            "time_horizon": {days_horizon} days
        }}
        """

        response = self.client.chat.completions.create(
            model="sonar", messages=[{"role": "user", "content": prompt}]
        )

        try:
            # Parse JSON response
            analysis_data = json.loads(response.choices[0].message.content)
            return analysis_data
        except:
            # Fallback if JSON parsing fails
            return {
                "analysis": response.choices[0].message.content,
                "prediction": "neutral",
                "confidence_level": 50,
            }

    def _generate_final_recommendation(
        self,
        ml_predictions: Dict,
        llm_analysis: Dict,
        consensus_prediction: str,
        consensus_confidence: float,
    ) -> Dict:
        """Generate final trading recommendation"""

        # Calculate ML confidence
        ml_scores = [
            ml_predictions.get("xgboost_score", 0.5),
            ml_predictions.get("rf_score", 0.5),
            abs(ml_predictions.get("lstm_score", 0)) * 10,  # Scale LSTM score
        ]
        ml_confidence = np.mean(ml_scores)

        # Get LLM confidence
        llm_confidence = llm_analysis.get("confidence_level", 50) / 100

        # Weighted confidence (ML gets 60% weight, LLM gets 40%)
        final_confidence = ml_confidence * 0.6 + llm_confidence * 0.4

        # Position sizing based on confidence
        if final_confidence > 0.8:
            position_size = "large"
        elif final_confidence > 0.6:
            position_size = "medium"
        elif final_confidence > 0.4:
            position_size = "small"
        else:
            position_size = "avoid"

        return {
            "action": "BUY"
            if consensus_prediction == "Bullish"
            else "SELL"
            if consensus_prediction == "Bearish"
            else "HOLD",
            "confidence": min(final_confidence * 100, 100),
            "position_size": position_size,
            "ml_weight": ml_confidence,
            "llm_weight": llm_confidence,
            "risk_level": "high"
            if consensus_confidence < 0.3
            else "medium"
            if consensus_confidence < 0.7
            else "low",
        }


# Global instance
hybrid_system = HybridMLSystem()


def train_hybrid_models(tickers: List[str]) -> None:
    """Train hybrid models for multiple tickers"""
    print("=== Training Hybrid ML Models ===")

    all_features = []
    all_targets = []
    all_returns = []

    for ticker in tickers:
        try:
            features, target, returns = hybrid_system.prepare_training_data(ticker)
            all_features.append(features)
            all_targets.append(target)
            all_returns.append(returns)
            print(f"✅ Prepared data for {ticker}")
        except Exception as e:
            print(f"❌ Error preparing data for {ticker}: {e}")

    if all_features:
        # Combine all data
        combined_features = pd.concat(all_features, ignore_index=True)
        combined_target = pd.concat(all_targets, ignore_index=True)
        combined_returns = pd.concat(all_returns, ignore_index=True)

        # Train models
        hybrid_system.train_xgboost_model(combined_features, combined_target)
        hybrid_system.train_random_forest(combined_features, combined_target)
        hybrid_system.train_lstm_model(combined_features, combined_returns)

        print("🎉 All models trained successfully!")


def get_hybrid_prediction(ticker: str, days_horizon: int = 5) -> Dict:
    """Get hybrid prediction for a single ticker"""
    return hybrid_system.predict_hybrid(ticker, days_horizon)


if __name__ == "__main__":
    # Example usage
    tickers = ["AAPL", "MSFT", "GOOGL"]

    # Train models (first time only)
    # train_hybrid_models(tickers)

    # Load existing models
    hybrid_system.load_models()

    # Get prediction
    for ticker in tickers[:1]:  # Test with one ticker
        prediction = get_hybrid_prediction(ticker)
        print(f"\n=== HYBRID PREDICTION FOR {ticker} ===")
        print(json.dumps(prediction, indent=2))
