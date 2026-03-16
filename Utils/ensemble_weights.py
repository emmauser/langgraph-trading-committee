"""
Advanced Ensemble System with Dynamic Weighting and MetaSynthesizer
Stacking ensemble with meta-synthesizer layer for expert prediction fusion
"""

import json
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Any, Optional
import sqlite3
import os

DIRECTION_MAP = {"up": 1, "down": -1, "flat": 0}

REVERSE_DIRECTION_MAP = {1: "up", -1: "down", 0: "flat"}


class MetaSynthesizer:
    """
    Meta-synthesizer layer with improved logic:
    - Dynamic disagreement handling (adjusts confidence, doesn't nullify)
    - Weighted expert contributions
    - Confidence scaled to 0-100%
    """

    def __init__(
        self, disagreement_threshold: float = 0.5, dominance_threshold: float = 0.7
    ):
        self.disagreement_threshold = disagreement_threshold
        self.dominance_threshold = dominance_threshold

    def compute_disagreement(self, expert_outputs: Dict[str, Dict]) -> float:
        """
        Compute disagreement score using std(confidence × signed_direction)
        Returns 0-1 range where 0 = full agreement, 1 = full disagreement
        """
        if not expert_outputs:
            return 0.0

        contributions = []
        for expert, data in expert_outputs.items():
            direction = DIRECTION_MAP.get(data.get("direction", "flat"), 0)
            confidence = data.get("confidence", 0.5)

            if confidence > 1.0:
                confidence = confidence / 100.0

            contributions.append(confidence * direction)

        if len(contributions) < 2:
            return 0.0

        std_val = float(np.std(contributions))
        return min(1.0, std_val * 2)

    def compute_signal_strength(
        self, expert_outputs: Dict[str, Dict], weights: Dict[str, float]
    ) -> Tuple[float, str]:
        """
        Compute weighted signal strength considering all experts.
        Returns (strength, direction) where:
        - strength: 0-1 (weighted average of confidence)
        - direction: "up", "down", or "flat"
        """
        if not expert_outputs:
            return 0.0, "flat"

        total_weight = 0.0
        weighted_direction_sum = 0.0

        for expert, data in expert_outputs.items():
            direction = DIRECTION_MAP.get(data.get("direction", "flat"), 0)
            confidence = data.get("confidence", 0.5)

            if confidence > 1.0:
                confidence = confidence / 100.0

            confidence = max(0.0, min(1.0, confidence))
            weight = weights.get(expert, 0.25)

            weighted_direction_sum += direction * confidence * weight
            total_weight += weight

        if total_weight == 0:
            return 0.0, "flat"

        avg_direction = weighted_direction_sum / total_weight
        strength = abs(avg_direction)

        if avg_direction > 0.1:
            direction = "up"
        elif avg_direction < -0.1:
            direction = "down"
        else:
            direction = "flat"

        return min(1.0, strength * 1.5), direction

    def synthesize(
        self,
        weighted_score: float,
        weighted_direction: str,
        expert_outputs: Dict[str, Dict],
        expert_weights: Dict[str, float],
    ) -> Dict[str, Any]:
        """
        Synthesize final decision with improved logic:
        - High disagreement ADJUSTS confidence, doesn't nullify it
        - Dominant expert can override with high confidence
        - Final confidence scaled to 0-100%
        """
        disagreement = self.compute_disagreement(expert_outputs)
        signal_strength, signal_direction = self.compute_signal_strength(
            expert_outputs, expert_weights
        )

        override_applied = False
        override_reason = None
        final_direction = weighted_direction

        if disagreement >= self.disagreement_threshold:
            dominant_expert = self._find_dominant_expert(expert_outputs, expert_weights)
            if dominant_expert:
                exp_data = expert_outputs[dominant_expert]
                if exp_data.get("confidence", 0) >= self.dominance_threshold:
                    final_direction = exp_data.get("direction", weighted_direction)
                    override_applied = True
                    override_reason = (
                        f"dominant_expert_{dominant_expert}_overrode_disagreement"
                    )

        base_confidence = signal_strength

        disagreement_factor = 1.0 - (disagreement * 0.5)
        final_confidence = base_confidence * disagreement_factor

        if final_direction != "flat":
            final_confidence = max(0.30, final_confidence)
        else:
            final_confidence = max(0.15, final_confidence)

        final_confidence = min(1.0, final_confidence)

        confidence_100 = round(final_confidence * 100, 1)

        return {
            "final_direction": final_direction,
            "confidence": confidence_100,
            "confidence_raw": round(final_confidence, 4),
            "disagreement_score": round(disagreement, 4),
            "signal_strength": round(signal_strength, 4),
            "override_applied": override_applied,
            "override_reason": override_reason,
            "weighted_score": round(weighted_score, 4),
            "weighted_direction": weighted_direction,
        }

    def _find_dominant_expert(
        self, expert_outputs: Dict[str, Dict], expert_weights: Dict[str, float]
    ) -> Optional[str]:
        """Find expert with dominant signal (high confidence + high weight)"""
        best_expert = None
        best_score = 0.0

        for expert, data in expert_outputs.items():
            confidence = data.get("confidence", 0.5)
            direction = DIRECTION_MAP.get(data.get("direction", "flat"), 0)
            weight = expert_weights.get(expert, 0.25)

            if direction != 0 and confidence >= 0.5:
                score = confidence * weight
                if score > best_score:
                    best_score = score
                    best_expert = expert

        return best_expert


class EnsembleWeights:
    """
    Dynamic performance-based weighting system with rolling accuracy tracking.
    """

    def __init__(self, db_path="ensemble_weights.db", rolling_window: int = 30):
        self.db_path = db_path
        self.rolling_window = rolling_window
        self.min_weight_floor = 0.05
        self.low_accuracy_threshold = 0.45
        self.default_experts = ["news", "market", "alpha", "fundamental"]
        self.init_database()

    def init_database(self):
        """Initialize SQLite database for tracking expert performance"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS expert_performance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                expert_type TEXT,
                ticker TEXT,
                prediction TEXT,
                actual_result TEXT,
                confidence REAL,
                timestamp DATETIME,
                correct BOOLEAN,
                days_horizon INTEGER
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS expert_weights (
                expert_type TEXT PRIMARY KEY,
                weight REAL,
                accuracy_score REAL,
                sample_size INTEGER,
                last_updated DATETIME
            )
        """)

        for expert in self.default_experts:
            cursor.execute(
                """
                INSERT OR IGNORE INTO expert_weights 
                (expert_type, weight, accuracy_score, sample_size, last_updated)
                VALUES (?, ?, ?, ?, ?)
            """,
                (expert, 0.25, 0.5, 0, datetime.now()),
            )

        conn.commit()
        conn.close()

    def get_current_weights(self) -> Dict[str, float]:
        """Get current ensemble weights for all experts (normalized to sum to 1)"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("SELECT expert_type, weight FROM expert_weights")
        results = cursor.fetchall()
        conn.close()

        weights = {expert: weight for expert, weight in results}
        return self._normalize_weights(weights)

    def _normalize_weights(self, weights: Dict[str, float]) -> Dict[str, float]:
        """Normalize weights to sum to 1 with minimum floor"""
        total = sum(weights.values())
        if total == 0:
            if not weights:
                return {}
            return {expert: 1.0 / len(weights) for expert in weights}

        normalized = {}
        for expert, weight in weights.items():
            normalized[expert] = max(weight, self.min_weight_floor)

        total = sum(normalized.values())
        for expert in normalized:
            normalized[expert] = normalized[expert] / total

        return normalized

    def compute_rolling_accuracy(self, expert_type: str) -> float:
        """Compute rolling accuracy over last N predictions"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        thirty_days_ago = datetime.now() - timedelta(days=30)

        cursor.execute(
            """
            SELECT correct, confidence 
            FROM expert_performance 
            WHERE expert_type = ? AND timestamp > ?
            ORDER BY timestamp DESC
            LIMIT ?
        """,
            (expert_type, thirty_days_ago, self.rolling_window),
        )

        results = cursor.fetchall()
        conn.close()

        if not results:
            return 0.5

        weighted_correct = sum(1.0 if correct else 0.0 for correct, _ in results)
        total = len(results)

        return weighted_correct / total if total > 0 else 0.5

    def recalculate_all_weights(self) -> Dict[str, float]:
        """Recalculate all expert weights based on rolling accuracy"""
        accuracies = {}

        for expert in self.default_experts:
            accuracies[expert] = self.compute_rolling_accuracy(expert)

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for expert, accuracy in accuracies.items():
            sample_size_query = """
                SELECT COUNT(*) FROM expert_performance 
                WHERE expert_type = ? AND timestamp > ?
            """
            thirty_days_ago = datetime.now() - timedelta(days=30)
            cursor.execute(sample_size_query, (expert, thirty_days_ago))
            sample_size = cursor.fetchone()[0]

            if accuracy < self.low_accuracy_threshold:
                accuracy = accuracy * 0.5

            cursor.execute(
                """
                UPDATE expert_weights 
                SET accuracy_score = ?, sample_size = ?, last_updated = ?
                WHERE expert_type = ?
            """,
                (accuracy, sample_size, datetime.now(), expert),
            )

        conn.commit()

        weights = {}
        all_accuracies = [accuracies.get(e, 0.5) for e in self.default_experts]
        total_accuracy = sum(all_accuracies)

        if total_accuracy == 0:
            weights = {e: 1.0 / len(self.default_experts) for e in self.default_experts}
        else:
            for expert in self.default_experts:
                acc = accuracies.get(expert, 0.5)
                if acc < self.low_accuracy_threshold:
                    acc = acc * 0.5
                weights[expert] = acc / total_accuracy

        weights = self._normalize_weights(weights)

        for expert, weight in weights.items():
            cursor.execute(
                """
                UPDATE expert_weights SET weight = ? WHERE expert_type = ?
            """,
                (weight, expert),
            )

        conn.commit()
        conn.close()

        return weights

    def update_performance(
        self,
        expert_type: str,
        ticker: str,
        prediction: str,
        actual_result: str,
        confidence: float,
        days_horizon: int,
    ):
        """Record expert performance for learning"""
        correct = self._is_prediction_correct(prediction, actual_result)

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO expert_performance 
            (expert_type, ticker, prediction, actual_result, confidence, 
             timestamp, correct, days_horizon)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                expert_type,
                ticker,
                prediction,
                actual_result,
                confidence,
                datetime.now(),
                correct,
                days_horizon,
            ),
        )

        conn.commit()
        conn.close()

        self.recalculate_all_weights()

    def _is_prediction_correct(self, prediction: str, actual_result: str) -> bool:
        """Determine if prediction was correct"""
        pred_clean = prediction.lower().strip()

        pred_dir = DIRECTION_MAP.get(pred_clean, 0)

        actual_clean = actual_result.lower().strip()
        if actual_clean.endswith("+"):
            actual_dir = 1
        elif actual_clean.endswith("-"):
            actual_dir = -1
        else:
            actual_dir = 0

        return pred_dir == actual_dir

    def get_expert_stats(self) -> Dict:
        """Get detailed statistics for all experts"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT expert_type, weight, accuracy_score, sample_size, last_updated
            FROM expert_weights
        """)

        results = cursor.fetchall()
        conn.close()

        return {
            expert: {
                "weight": weight,
                "accuracy_score": accuracy_score,
                "sample_size": sample_size,
                "last_updated": last_updated,
            }
            for expert, weight, accuracy_score, sample_size, last_updated in results
        }

    def get_consensus_score(
        self, expert_predictions: Dict[str, Dict]
    ) -> Tuple[str, float]:
        """
        Calculate weighted consensus from expert predictions (legacy method).
        Prefer using the stacking_ensemble method for full structured output.
        """
        weights = self.get_current_weights()

        weighted_score = 0.0
        total_weight = 0.0

        for expert, pred_data in expert_predictions.items():
            if expert not in weights:
                continue

            direction = DIRECTION_MAP.get(pred_data.get("direction", "flat"), 0)
            confidence = pred_data.get("confidence", 0.5)
            weight = weights[expert]

            weighted_score += direction * weight * confidence
            total_weight += weight

        if total_weight == 0:
            return "flat", 0.5

        normalized_score = weighted_score / total_weight if total_weight > 0 else 0

        final_direction = REVERSE_DIRECTION_MAP.get(
            1 if normalized_score > 0 else (-1 if normalized_score < 0 else 0), "flat"
        )
        confidence = abs(normalized_score)

        return final_direction, confidence

    def stacking_ensemble(
        self,
        expert_outputs: Dict[str, Dict],
        ticker: str = "",
        horizon: int = 5,
        boost_factor: float = 1.0,
        use_equal_weights: bool = False,
    ) -> Dict[str, Any]:
        """
        Full stacking ensemble with improved meta-synthesizer.

        NEW LOGIC:
        - Fixed weights: market ≥30%, alpha ≥30%, fundamentals 25%, news 20%
        - Handle missing experts gracefully (redistribute weights)
        - Confidence scaled to 0-100%
        - Actionable thresholds: up/down with conf ≥ 30 → BUY/SELL

        Returns structured output:
        {
            final_direction: str,
            confidence: float (0-100),
            weighted_score: float,
            disagreement_score: float,
            expert_outputs: Dict,
            expert_weights: Dict,
            override_applied: bool,
            override_reason: str
        }
        """
        BASE_WEIGHTS = {
            "news": 0.20,
            "market": 0.30,
            "alpha": 0.30,
            "fundamental": 0.20,
        }

        available_experts = list(expert_outputs.keys())
        available_types = [e for e in available_experts if e in BASE_WEIGHTS]

        if not available_types:
            weights = {}
        elif len(available_types) == len(BASE_WEIGHTS):
            weights = BASE_WEIGHTS.copy()
        else:
            total_base = sum(BASE_WEIGHTS.get(e, 0) for e in available_types)
            weights = {}
            for e in available_types:
                weights[e] = (
                    BASE_WEIGHTS.get(e, 0.25) / total_base * sum(BASE_WEIGHTS.values())
                )

            for e in available_experts:
                if e not in weights:
                    weights[e] = 0.25

        signed_direction_sum = 0.0
        total_weight = 0.0

        for expert, pred_data in expert_outputs.items():
            direction = DIRECTION_MAP.get(pred_data.get("direction", "flat"), 0)
            confidence = pred_data.get("confidence", 0.5)

            if confidence > 1.0:
                confidence = confidence / 100.0

            confidence = max(0.2, min(1.0, confidence))

            weight = weights.get(expert, 0.25)

            signed_direction_sum += direction * weight * confidence
            total_weight += weight

        if not available_experts:
            weighted_score = 0.0
            weighted_direction = "flat"
        elif total_weight == 0:
            weighted_score = 0.0
            weighted_direction = "flat"
        else:
            weighted_score = (
                signed_direction_sum / total_weight if total_weight > 0 else 0
            )
            weighted_score = max(-1.0, min(1.0, weighted_score))

            if weighted_score > 0.1:
                weighted_direction = "up"
            elif weighted_score < -0.1:
                weighted_direction = "down"
            else:
                weighted_direction = "flat"

        synthesizer = MetaSynthesizer()

        result = synthesizer.synthesize(
            weighted_score=weighted_score,
            weighted_direction=weighted_direction,
            expert_outputs=expert_outputs,
            expert_weights=weights,
        )

        return {
            "final_direction": result["final_direction"],
            "confidence": result["confidence"],
            "confidence_raw": result.get("confidence_raw", result["confidence"] / 100),
            "weighted_score": result["weighted_score"],
            "disagreement_score": result["disagreement_score"],
            "signal_strength": result.get("signal_strength", 0),
            "expert_outputs": expert_outputs,
            "expert_weights": weights,
            "override_applied": result["override_applied"],
            "override_reason": result.get("override_reason"),
            "available_experts": available_experts,
        }


ensemble_weights = EnsembleWeights()
