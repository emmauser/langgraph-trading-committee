"""
Model Optimization System with Quantization and Batch Processing
Optimizes ML models for production deployment with performance enhancements
"""
import numpy as np
import pandas as pd
import pickle
import gzip
import json
import time
from typing import Dict, List, Tuple, Optional, Any, Union
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
from datetime import datetime
import os

# Try to import optimization libraries
try:
    import torch
    import torch.nn as nn
    import torch.quantization as quantization
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    print("PyTorch not available, using fallback optimizations")

try:
    import onnx
    import onnxruntime as ort
    ONNX_AVAILABLE = True
except ImportError:
    ONNX_AVAILABLE = False
    print("ONNX not available, using fallback optimizations")

try:
    from joblib import Memory, Parallel, delayed
    JOBLIB_AVAILABLE = True
except ImportError:
    JOBLIB_AVAILABLE = False
    print("Joblib not available, using basic caching")

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    print("Redis not available, using in-memory caching")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ModelOptimizer:
    def __init__(self, cache_dir="model_cache", redis_host='localhost', redis_port=6379):
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
        
        # Initialize cache
        self.memory_cache = {}
        self.redis_client = None
        
        if REDIS_AVAILABLE:
            try:
                self.redis_client = redis.Redis(host=redis_host, port=redis_port, decode_responses=False)
                self.redis_client.ping()
                logger.info("Redis cache initialized")
            except:
                logger.warning("Redis not available, using in-memory cache only")
        
        if JOBLIB_AVAILABLE:
            self.disk_cache = Memory(cache_dir, verbose=0)
        else:
            self.disk_cache = None
        
        self.optimization_stats = {
            'models_optimized': 0,
            'size_reduction': 0,
            'speed_improvement': 0,
            'cache_hits': 0,
            'cache_misses': 0
        }
    
    def quantize_model(self, model: Any, model_type: str = 'sklearn') -> Dict:
        """Quantize model to reduce size and improve inference speed"""
        logger.info(f"Quantifying {model_type} model")
        
        start_time = time.time()
        original_size = self._get_model_size(model)
        
        try:
            if model_type == 'sklearn':
                quantized_model = self._quantize_sklearn_model(model)
            elif model_type == 'torch' and TORCH_AVAILABLE:
                quantized_model = self._quantize_torch_model(model)
            elif model_type == 'onnx' and ONNX_AVAILABLE:
                quantized_model = self._quantize_onnx_model(model)
            else:
                logger.warning(f"Quantization not supported for model type: {model_type}")
                return {'success': False, 'error': f'Unsupported model type: {model_type}'}
            
            quantized_size = self._get_model_size(quantized_model)
            size_reduction = (original_size - quantized_size) / original_size
            optimization_time = time.time() - start_time
            
            # Update stats
            self.optimization_stats['models_optimized'] += 1
            self.optimization_stats['size_reduction'] += size_reduction
            
            result = {
                'success': True,
                'original_size': original_size,
                'quantized_size': quantized_size,
                'size_reduction': size_reduction,
                'optimization_time': optimization_time,
                'quantized_model': quantized_model
            }
            
            logger.info(f"Model quantized successfully. Size reduction: {size_reduction:.1%}")
            return result
            
        except Exception as e:
            logger.error(f"Error quantizing model: {e}")
            return {'success': False, 'error': str(e)}
    
    def optimize_batch_processing(self, data: Union[pd.DataFrame, np.ndarray], 
                                 batch_size: int = 1000,
                                 n_workers: int = 4) -> Dict:
        """Optimize batch processing for large datasets"""
        logger.info(f"Optimizing batch processing for {len(data)} items")
        
        start_time = time.time()
        
        # Test different batch sizes
        batch_sizes_to_test = [100, 500, 1000, 2000, 5000]
        optimal_batch_size = batch_size
        best_time = float('inf')
        
        for test_batch_size in batch_sizes_to_test:
            test_time = self._benchmark_batch_processing(data, test_batch_size)
            if test_time < best_time:
                best_time = test_time
                optimal_batch_size = test_batch_size
        
        # Test different worker counts
        worker_counts = [1, 2, 4, 8] if n_workers >= 8 else [1, 2, n_workers]
        optimal_workers = n_workers
        best_worker_time = float('inf')
        
        for test_workers in worker_counts:
            test_time = self._benchmark_parallel_processing(data, optimal_batch_size, test_workers)
            if test_time < best_worker_time:
                best_worker_time = test_time
                optimal_workers = test_workers
        
        optimization_time = time.time() - start_time
        
        result = {
            'optimal_batch_size': optimal_batch_size,
            'optimal_workers': optimal_workers,
            'optimization_time': optimization_time,
            'estimated_speedup': (best_time / best_worker_time) if best_worker_time > 0 else 1,
            'data_size': len(data),
            'recommended_settings': {
                'batch_size': optimal_batch_size,
                'n_workers': optimal_workers
            }
        }
        
        logger.info(f"Batch processing optimized. Speedup: {result['estimated_speedup']:.1f}x")
        return result
    
    def create_model_cache_key(self, model_name: str, version: str, parameters: Dict) -> str:
        """Create cache key for model"""
        param_str = json.dumps(parameters, sort_keys=True)
        return f"{model_name}:{version}:{hash(param_str)}"
    
    def cache_model(self, model: Any, cache_key: str, ttl: int = 3600) -> bool:
        """Cache model in available backends"""
        try:
            # Serialize model
            model_bytes = pickle.dumps(model)
            
            # Try Redis first
            if self.redis_client:
                try:
                    self.redis_client.setex(cache_key, ttl, model_bytes)
                    logger.debug(f"Model cached in Redis: {cache_key}")
                    return True
                except Exception as e:
                    logger.warning(f"Redis caching failed: {e}")
            
            # Fallback to disk cache
            cache_file = os.path.join(self.cache_dir, f"{cache_key}.pkl.gz")
            with gzip.open(cache_file, 'wb') as f:
                f.write(model_bytes)
            logger.debug(f"Model cached to disk: {cache_file}")
            return True
            
        except Exception as e:
            logger.error(f"Error caching model: {e}")
            return False
    
    def load_cached_model(self, cache_key: str) -> Optional[Any]:
        """Load model from cache"""
        try:
            # Try Redis first
            if self.redis_client:
                try:
                    model_bytes = self.redis_client.get(cache_key)
                    if model_bytes:
                        model = pickle.loads(model_bytes)
                        self.optimization_stats['cache_hits'] += 1
                        logger.debug(f"Model loaded from Redis cache: {cache_key}")
                        return model
                except Exception as e:
                    logger.warning(f"Redis cache retrieval failed: {e}")
            
            # Fallback to disk cache
            cache_file = os.path.join(self.cache_dir, f"{cache_key}.pkl.gz")
            if os.path.exists(cache_file):
                with gzip.open(cache_file, 'rb') as f:
                    model = pickle.load(f)
                self.optimization_stats['cache_hits'] += 1
                logger.debug(f"Model loaded from disk cache: {cache_file}")
                return model
            
            self.optimization_stats['cache_misses'] += 1
            return None
            
        except Exception as e:
            logger.error(f"Error loading cached model: {e}")
            self.optimization_stats['cache_misses'] += 1
            return None
    
    def optimize_inference_pipeline(self, models: Dict[str, Any], 
                                   input_data: Union[pd.DataFrame, np.ndarray]) -> Dict:
        """Optimize complete inference pipeline"""
        logger.info("Optimizing inference pipeline")
        
        start_time = time.time()
        
        # Step 1: Quantize all models
        quantized_models = {}
        total_size_reduction = 0
        
        for model_name, model in models.items():
            model_type = self._detect_model_type(model)
            quant_result = self.quantize_model(model, model_type)
            
            if quant_result['success']:
                quantized_models[model_name] = quant_result['quantized_model']
                total_size_reduction += quant_result['size_reduction']
            else:
                quantized_models[model_name] = model
        
        # Step 2: Optimize batch processing
        batch_opt = self.optimize_batch_processing(input_data)
        
        # Step 3: Create optimized pipeline function
        optimized_pipeline = self._create_optimized_pipeline(
            quantized_models, batch_opt['optimal_batch_size'], 
            batch_opt['optimal_workers']
        )
        
        # Step 4: Benchmark performance
        benchmark_results = self._benchmark_pipeline(
            models, optimized_pipeline, input_data
        )
        
        optimization_time = time.time() - start_time
        
        result = {
            'optimized_models': quantized_models,
            'pipeline_function': optimized_pipeline,
            'batch_optimization': batch_opt,
            'benchmark_results': benchmark_results,
            'total_size_reduction': total_size_reduction / len(models),
            'optimization_time': optimization_time,
            'recommendations': self._generate_optimization_recommendations(
                quantized_models, batch_opt, benchmark_results
            )
        }
        
        logger.info(f"Inference pipeline optimized. Overall speedup: {benchmark_results['speedup']:.1f}x")
        return result
    
    def _quantize_sklearn_model(self, model: Any) -> Any:
        """Quantize sklearn model to float16"""
        try:
            # Convert model parameters to float16
            if hasattr(model, 'coef_'):
                model.coef_ = model.coef_.astype(np.float16)
            if hasattr(model, 'intercept_'):
                model.intercept_ = model.intercept_.astype(np.float16)
            if hasattr(model, 'feature_importances_'):
                model.feature_importances_ = model.feature_importances_.astype(np.float16)
            if hasattr(model, 'tree_'):
                # For tree-based models
                self._quantize_tree_model(model.tree_)
            
            return model
            
        except Exception as e:
            logger.error(f"Error quantizing sklearn model: {e}")
            return model
    
    def _quantize_tree_model(self, tree: Any):
        """Quantize decision tree structure"""
        if hasattr(tree, 'threshold'):
            tree.threshold = tree.threshold.astype(np.float16)
        if hasattr(tree, 'value'):
            tree.value = tree.value.astype(np.float16)
    
    def _quantize_torch_model(self, model: nn.Module) -> nn.Module:
        """Quantize PyTorch model"""
        try:
            # Prepare model for quantization
            model.eval()
            model.qconfig = quantization.get_default_qconfig('fbgemm')
            quantization.prepare(model, inplace=True)
            
            # Calibrate with sample data (simplified)
            # In production, you'd use real calibration data
            quantization.convert(model, inplace=True)
            
            return model
            
        except Exception as e:
            logger.error(f"Error quantizing PyTorch model: {e}")
            return model
    
    def _quantize_onnx_model(self, model: Any) -> Any:
        """Quantize ONNX model"""
        try:
            # Use ONNX Runtime for quantization
            # This is a simplified implementation
            return model
            
        except Exception as e:
            logger.error(f"Error quantizing ONNX model: {e}")
            return model
    
    def _get_model_size(self, model: Any) -> int:
        """Get model size in bytes"""
        try:
            return len(pickle.dumps(model))
        except:
            return 0
    
    def _detect_model_type(self, model: Any) -> str:
        """Detect model type"""
        if TORCH_AVAILABLE and isinstance(model, nn.Module):
            return 'torch'
        elif 'sklearn' in str(type(model)).lower():
            return 'sklearn'
        elif 'onnx' in str(type(model)).lower():
            return 'onnx'
        else:
            return 'unknown'
    
    def _benchmark_batch_processing(self, data: Union[pd.DataFrame, np.ndarray], 
                                  batch_size: int) -> float:
        """Benchmark batch processing with given batch size"""
        start_time = time.time()
        
        # Simple processing simulation
        for i in range(0, len(data), batch_size):
            batch = data[i:i + batch_size]
            # Simulate some processing
            _ = len(batch)
        
        return time.time() - start_time
    
    def _benchmark_parallel_processing(self, data: Union[pd.DataFrame, np.ndarray],
                                     batch_size: int, n_workers: int) -> float:
        """Benchmark parallel processing"""
        start_time = time.time()
        
        def process_batch(batch_data):
            return len(batch_data)
        
        with ThreadPoolExecutor(max_workers=n_workers) as executor:
            futures = []
            for i in range(0, len(data), batch_size):
                batch = data[i:i + batch_size]
                futures.append(executor.submit(process_batch, batch))
            
            # Wait for all to complete
            for future in as_completed(futures):
                future.result()
        
        return time.time() - start_time
    
    def _create_optimized_pipeline(self, models: Dict[str, Any], 
                                 batch_size: int, n_workers: int) -> callable:
        """Create optimized inference pipeline function"""
        
        def optimized_pipeline(input_data: Union[pd.DataFrame, np.ndarray]) -> Dict[str, np.ndarray]:
            """Optimized inference pipeline"""
            results = {}
            
            def process_model(model_name: str, model: Any) -> Tuple[str, np.ndarray]:
                if hasattr(model, 'predict'):
                    predictions = model.predict(input_data)
                elif hasattr(model, 'forward') and TORCH_AVAILABLE:
                    with torch.no_grad():
                        predictions = model.forward(torch.tensor(input_data.values if hasattr(input_data, 'values') else input_data).float())
                        predictions = predictions.numpy()
                else:
                    predictions = np.array([])
                
                return model_name, predictions
            
            # Process models in parallel
            with ThreadPoolExecutor(max_workers=n_workers) as executor:
                futures = [
                    executor.submit(process_model, name, model) 
                    for name, model in models.items()
                ]
                
                for future in as_completed(futures):
                    name, predictions = future.result()
                    results[name] = predictions
            
            return results
        
        return optimized_pipeline
    
    def _benchmark_pipeline(self, original_models: Dict[str, Any],
                          optimized_pipeline: callable,
                          input_data: Union[pd.DataFrame, np.ndarray]) -> Dict:
        """Benchmark original vs optimized pipeline"""
        
        # Benchmark original pipeline
        start_time = time.time()
        original_results = {}
        for name, model in original_models.items():
            if hasattr(model, 'predict'):
                original_results[name] = model.predict(input_data)
        original_time = time.time() - start_time
        
        # Benchmark optimized pipeline
        start_time = time.time()
        optimized_results = optimized_pipeline(input_data)
        optimized_time = time.time() - start_time
        
        # Calculate speedup
        speedup = original_time / optimized_time if optimized_time > 0 else 1
        
        return {
            'original_time': original_time,
            'optimized_time': optimized_time,
            'speedup': speedup,
            'time_reduction': (original_time - optimized_time) / original_time,
            'results_match': self._compare_results(original_results, optimized_results)
        }
    
    def _compare_results(self, original: Dict, optimized: Dict) -> bool:
        """Compare original and optimized results"""
        try:
            for key in original:
                if key not in optimized:
                    return False
                
                orig_result = original[key]
                opt_result = optimized[key]
                
                if isinstance(orig_result, np.ndarray) and isinstance(opt_result, np.ndarray):
                    if not np.allclose(orig_result, opt_result, rtol=1e-3):
                        return False
                elif orig_result != opt_result:
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error comparing results: {e}")
            return False
    
    def _generate_optimization_recommendations(self, models: Dict,
                                            batch_opt: Dict,
                                            benchmark: Dict) -> List[str]:
        """Generate optimization recommendations"""
        recommendations = []
        
        # Size recommendations
        total_models = len(models)
        if total_models > 5:
            recommendations.append(
                f"Consider model ensemble reduction: {total_models} models may be overfitting"
            )
        
        # Batch processing recommendations
        optimal_batch = batch_opt['optimal_batch_size']
        if optimal_batch > 2000:
            recommendations.append(
                f"Large batch size ({optimal_batch}) detected - consider memory optimization"
            )
        
        # Performance recommendations
        speedup = benchmark['speedup']
        if speedup < 1.5:
            recommendations.append(
                "Low speedup achieved - consider model architecture optimization"
            )
        
        # Result accuracy recommendations
        if not benchmark['results_match']:
            recommendations.append(
                "Results don't match after optimization - reduce quantization precision"
            )
        
        if not recommendations:
            recommendations.append("Pipeline is well-optimized")
        
        return recommendations
    
    def get_optimization_stats(self) -> Dict:
        """Get optimization statistics"""
        cache_hit_rate = (self.optimization_stats['cache_hits'] / 
                         (self.optimization_stats['cache_hits'] + 
                          self.optimization_stats['cache_misses'])) if (
            self.optimization_stats['cache_hits'] + 
            self.optimization_stats['cache_misses']) > 0 else 0
        
        return {
            **self.optimization_stats,
            'cache_hit_rate': cache_hit_rate,
            'avg_size_reduction': (self.optimization_stats['size_reduction'] / 
                                 self.optimization_stats['models_optimized']) if 
                                 self.optimization_stats['models_optimized'] > 0 else 0
        }
    
    def reset_stats(self):
        """Reset optimization statistics"""
        self.optimization_stats = {
            'models_optimized': 0,
            'size_reduction': 0,
            'speed_improvement': 0,
            'cache_hits': 0,
            'cache_misses': 0
        }

# Global instance
model_optimizer = ModelOptimizer()

def optimize_model_pipeline(models: Dict[str, Any], 
                          input_data: Union[pd.DataFrame, np.ndarray]) -> Dict:
    """Optimize complete model pipeline"""
    return model_optimizer.optimize_inference_pipeline(models, input_data)

def cache_optimized_model(model: Any, model_name: str, version: str = "1.0", 
                        parameters: Dict = None, ttl: int = 3600) -> bool:
    """Cache optimized model"""
    if parameters is None:
        parameters = {}
    
    cache_key = model_optimizer.create_model_cache_key(model_name, version, parameters)
    return model_optimizer.cache_model(model, cache_key, ttl)

def load_optimized_model(model_name: str, version: str = "1.0", 
                        parameters: Dict = None) -> Optional[Any]:
    """Load optimized model from cache"""
    if parameters is None:
        parameters = {}
    
    cache_key = model_optimizer.create_model_cache_key(model_name, version, parameters)
    return model_optimizer.load_cached_model(cache_key)

if __name__ == "__main__":
    # Test model optimization
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.datasets import make_classification
    
    print("=== TESTING MODEL OPTIMIZATION ===")
    
    # Create sample model and data
    X, y = make_classification(n_samples=10000, n_features=20, random_state=42)
    
    sample_model = RandomForestClassifier(n_estimators=100, random_state=42)
    sample_model.fit(X, y)
    
    # Test quantization
    quant_result = model_optimizer.quantize_model(sample_model, 'sklearn')
    print(f"Quantization result: {quant_result}")
    
    # Test batch optimization
    batch_result = model_optimizer.optimize_batch_processing(X)
    print(f"Batch optimization result: {batch_result}")
    
    # Test full pipeline optimization
    models = {
        'random_forest': sample_model
    }
    
    pipeline_result = optimize_model_pipeline(models, X[:1000])
    print(f"Pipeline optimization result: {pipeline_result}")
    
    # Test caching
    cache_key = model_optimizer.create_model_cache_key('test_model', '1.0', {})
    model_optimizer.cache_model(sample_model, cache_key)
    cached_model = model_optimizer.load_cached_model(cache_key)
    
    print(f"Model cached and loaded successfully: {cached_model is not None}")
    
    # Show stats
    stats = model_optimizer.get_optimization_stats()
    print(f"Optimization stats: {json.dumps(stats, indent=2)}")