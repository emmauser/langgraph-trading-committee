"""
Advanced Ensemble System with Dynamic Weighting
Tracks expert accuracy and adjusts weights accordingly
"""
import json
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
import sqlite3
import os

class EnsembleWeights:
    def __init__(self, db_path="ensemble_weights.db"):
        self.db_path = db_path
        self.init_database()
        
    def init_database(self):
        """Initialize SQLite database for tracking expert performance"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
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
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS expert_weights (
                expert_type TEXT PRIMARY KEY,
                weight REAL,
                accuracy_score REAL,
                sample_size INTEGER,
                last_updated DATETIME
            )
        ''')
        
        # Initialize default weights if not exists
        default_experts = ['news', 'market', 'alpha', 'fundamental']
        for expert in default_experts:
            cursor.execute('''
                INSERT OR IGNORE INTO expert_weights 
                (expert_type, weight, accuracy_score, sample_size, last_updated)
                VALUES (?, ?, ?, ?, ?)
            ''', (expert, 0.25, 0.5, 0, datetime.now()))
        
        conn.commit()
        conn.close()
    
    def get_current_weights(self) -> Dict[str, float]:
        """Get current ensemble weights for all experts"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT expert_type, weight FROM expert_weights')
        results = cursor.fetchall()
        conn.close()
        
        return {expert: weight for expert, weight in results}
    
    def update_performance(self, expert_type: str, ticker: str, 
                          prediction: str, actual_result: str, 
                          confidence: float, days_horizon: int):
        """Record expert performance for learning"""
        # Determine if prediction was correct
        correct = self._is_prediction_correct(prediction, actual_result)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Record performance
        cursor.execute('''
            INSERT INTO expert_performance 
            (expert_type, ticker, prediction, actual_result, confidence, 
             timestamp, correct, days_horizon)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (expert_type, ticker, prediction, actual_result, confidence,
              datetime.now(), correct, days_horizon))
        
        # Update expert accuracy and weight
        self._recalculate_weights(cursor, expert_type)
        
        conn.commit()
        conn.close()
    
    def _is_prediction_correct(self, prediction: str, actual_result: str) -> bool:
        """Determine if prediction was correct"""
        pred_clean = prediction.lower().strip()
        actual_clean = actual_result.lower().strip()
        
        # Map to directions
        pred_dir = 'up' if 'rise' in pred_clean or 'bullish' in pred_clean else \
                  'down' if 'fall' in pred_clean or 'bearish' in pred_clean else 'neutral'
        
        actual_dir = 'up' if actual_result.endswith('+') else \
                    'down' if actual_result.endswith('-') else 'neutral'
        
        return pred_dir == actual_dir
    
    def _recalculate_weights(self, cursor, expert_type: str):
        """Recalculate expert weights based on recent performance"""
        # Get recent performance (last 30 days)
        thirty_days_ago = datetime.now() - timedelta(days=30)
        
        cursor.execute('''
            SELECT correct, confidence 
            FROM expert_performance 
            WHERE expert_type = ? AND timestamp > ?
        ''', (expert_type, thirty_days_ago))
        
        results = cursor.fetchall()
        if not results:
            return
        
        # Calculate weighted accuracy
        weighted_correct = sum(correct * confidence for correct, confidence in results)
        total_weight = sum(confidence for _, confidence in results)
        
        if total_weight > 0:
            accuracy_score = weighted_correct / total_weight
        else:
            accuracy_score = 0.5
        
        sample_size = len(results)
        
        # Calculate new weight using softmax on accuracy scores
        cursor.execute('SELECT expert_type, accuracy_score FROM expert_weights')
        all_experts = cursor.fetchall()
        
        # Update this expert's accuracy
        cursor.execute('''
            UPDATE expert_weights 
            SET accuracy_score = ?, sample_size = ?, last_updated = ?
            WHERE expert_type = ?
        ''', (accuracy_score, sample_size, datetime.now(), expert_type))
        
        # Recalculate all weights using softmax
        all_experts.append((expert_type, accuracy_score))  # Ensure current expert is included
        unique_experts = list(set(all_experts))
        
        accuracies = [acc for _, acc in unique_experts]
        
        # Apply softmax with temperature (higher temperature = more equal weights)
        temperature = 2.0
        exp_accuracies = np.exp(np.array(accuracies) / temperature)
        softmax_weights = exp_accuracies / np.sum(exp_accuracies)
        
        # Update weights
        for (expert, _), weight in zip(unique_experts, softmax_weights):
            cursor.execute('''
                UPDATE expert_weights 
                SET weight = ?
                WHERE expert_type = ?
            ''', (float(weight), expert))
    
    def get_expert_stats(self) -> Dict:
        """Get detailed statistics for all experts"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT expert_type, weight, accuracy_score, sample_size, last_updated
            FROM expert_weights
        ''')
        
        results = cursor.fetchall()
        conn.close()
        
        return {
            expert: {
                'weight': weight,
                'accuracy_score': accuracy_score,
                'sample_size': sample_size,
                'last_updated': last_updated
            }
            for expert, weight, accuracy_score, sample_size, last_updated in results
        }
    
    def get_consensus_score(self, expert_predictions: Dict[str, str]) -> Tuple[str, float]:
        """Calculate weighted consensus from expert predictions"""
        weights = self.get_current_weights()
        
        # Convert predictions to numerical scores (-1, 0, 1)
        prediction_scores = {}
        for expert, pred in expert_predictions.items():
            if expert not in weights:
                continue
                
            pred_clean = pred.lower()
            if 'rise' in pred_clean or 'bullish' in pred_clean:
                score = 1
            elif 'fall' in pred_clean or 'bearish' in pred_clean:
                score = -1
            else:
                score = 0
            
            prediction_scores[expert] = score
        
        # Calculate weighted average
        weighted_sum = sum(weights[expert] * prediction_scores[expert] 
                          for expert in prediction_scores)
        total_weight = sum(weights[expert] for expert in prediction_scores)
        
        if total_weight == 0:
            return "Neutral", 0.5
        
        consensus_score = weighted_sum / total_weight
        
        # Convert back to prediction
        if consensus_score > 0.3:
            prediction = "Bullish"
        elif consensus_score < -0.3:
            prediction = "Bearish"
        else:
            prediction = "Neutral"
        
        confidence = abs(consensus_score)
        
        return prediction, confidence

# Singleton instance
ensemble_weights = EnsembleWeights()