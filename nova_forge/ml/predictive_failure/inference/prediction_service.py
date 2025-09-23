"""
Real-time Prediction Service for Failure Detection

ML-001: Real-time inference service for predicting component failures
with low-latency processing and batch capabilities.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from dataclasses import dataclass
import pandas as pd
import numpy as np

from ..models.failure_predictor import FailurePredictionEngine, FailurePrediction
from ..models.anomaly_detector import AnomalyDetector, create_anomaly_detector
from ..models.root_cause_analyzer import RootCauseAnalyzer
from ..training.feature_engineer import FeatureEngineer


@dataclass
class PredictionRequest:
    """Request for failure prediction."""
    component_id: str
    metrics: Dict[str, Any]
    timestamp: datetime
    context: Optional[Dict[str, Any]] = None


@dataclass
class PredictionResponse:
    """Response from prediction service."""
    component_id: str
    prediction: FailurePrediction
    processing_time_ms: float
    confidence: float
    anomalies_detected: bool


class PredictionService:
    """
    High-performance prediction service for real-time failure detection.

    Provides low-latency predictions with caching and batch processing.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize prediction service."""
        self.config = config or self._get_default_config()
        self.logger = logging.getLogger(__name__)

        # Core components
        self.failure_predictor = FailurePredictionEngine()
        self.anomaly_detector = create_anomaly_detector("ensemble")
        self.root_cause_analyzer = RootCauseAnalyzer()
        self.feature_engineer = FeatureEngineer()

        # Service state
        self.is_ready = False
        self.prediction_cache = {}
        self.cache_ttl = timedelta(minutes=5)

        # Performance tracking
        self.prediction_stats = {
            "total_predictions": 0,
            "cache_hits": 0,
            "avg_latency_ms": 0.0,
            "error_count": 0
        }

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            "cache_enabled": True,
            "cache_ttl_minutes": 5,
            "batch_size": 100,
            "max_latency_ms": 100,
            "enable_anomaly_detection": True,
            "enable_root_cause_analysis": True,
            "confidence_threshold": 0.6
        }

    async def initialize(self, model_path: str) -> None:
        """Initialize the prediction service with trained models."""
        self.logger.info("Initializing prediction service")

        try:
            # Load trained models
            await self.failure_predictor.load_models(model_path)
            await self.feature_engineer.load_pipeline(f"{model_path}/feature_pipeline.pkl")

            # Initialize anomaly detector if available
            try:
                await self.anomaly_detector.load_model(f"{model_path}/anomaly_detector.pkl")
            except:
                self.logger.warning("Anomaly detector not loaded - will use basic detection")

            self.is_ready = True
            self.logger.info("Prediction service initialized successfully")

        except Exception as e:
            self.logger.error(f"Failed to initialize prediction service: {e}")
            raise

    async def predict(self, request: PredictionRequest) -> PredictionResponse:
        """
        Predict failure for a single component.

        Args:
            request: Prediction request with component data

        Returns:
            PredictionResponse: Prediction result with metadata
        """
        if not self.is_ready:
            raise RuntimeError("Prediction service not initialized")

        start_time = datetime.now()

        try:
            # Check cache first
            cache_key = f"{request.component_id}_{request.timestamp}"
            if self.config["cache_enabled"] and cache_key in self.prediction_cache:
                cached_result = self.prediction_cache[cache_key]
                if datetime.now() - cached_result["timestamp"] < self.cache_ttl:
                    self.prediction_stats["cache_hits"] += 1
                    return cached_result["response"]

            # Detect anomalies first
            anomalies_detected = False
            if self.config["enable_anomaly_detection"]:
                anomaly_result = await self.anomaly_detector.predict_single(request.metrics)
                anomalies_detected = anomaly_result.is_anomaly

            # Predict failure
            prediction = await self.failure_predictor.predict_failure(
                request.metrics,
                request.component_id,
                request.timestamp
            )

            # Calculate processing time
            processing_time = (datetime.now() - start_time).total_seconds() * 1000

            response = PredictionResponse(
                component_id=request.component_id,
                prediction=prediction,
                processing_time_ms=processing_time,
                confidence=prediction.confidence_score,
                anomalies_detected=anomalies_detected
            )

            # Cache result
            if self.config["cache_enabled"]:
                self.prediction_cache[cache_key] = {
                    "response": response,
                    "timestamp": datetime.now()
                }

            # Update stats
            self._update_stats(processing_time)

            return response

        except Exception as e:
            self.logger.error(f"Prediction failed for {request.component_id}: {e}")
            self.prediction_stats["error_count"] += 1
            raise

    async def batch_predict(
        self,
        requests: List[PredictionRequest]
    ) -> List[PredictionResponse]:
        """
        Process multiple prediction requests in batch.

        Args:
            requests: List of prediction requests

        Returns:
            List of prediction responses
        """
        if not self.is_ready:
            raise RuntimeError("Prediction service not initialized")

        self.logger.info(f"Processing batch of {len(requests)} predictions")

        try:
            # Process in parallel with limited concurrency
            semaphore = asyncio.Semaphore(self.config["batch_size"])

            async def predict_with_semaphore(request: PredictionRequest):
                async with semaphore:
                    return await self.predict(request)

            # Execute batch predictions
            responses = await asyncio.gather(
                *[predict_with_semaphore(req) for req in requests],
                return_exceptions=True
            )

            # Handle exceptions
            valid_responses = []
            for i, response in enumerate(responses):
                if isinstance(response, Exception):
                    self.logger.error(f"Batch prediction {i} failed: {response}")
                    # Create error response
                    error_response = PredictionResponse(
                        component_id=requests[i].component_id,
                        prediction=None,
                        processing_time_ms=0.0,
                        confidence=0.0,
                        anomalies_detected=False
                    )
                    valid_responses.append(error_response)
                else:
                    valid_responses.append(response)

            return valid_responses

        except Exception as e:
            self.logger.error(f"Batch prediction failed: {e}")
            raise

    async def health_check(self) -> Dict[str, Any]:
        """Check service health and return status."""
        return {
            "service_ready": self.is_ready,
            "models_loaded": {
                "failure_predictor": self.failure_predictor.is_trained,
                "anomaly_detector": self.anomaly_detector.is_trained,
                "feature_engineer": bool(self.feature_engineer.scalers)
            },
            "cache_size": len(self.prediction_cache),
            "stats": self.prediction_stats,
            "timestamp": datetime.now().isoformat()
        }

    async def get_prediction_stats(self) -> Dict[str, Any]:
        """Get prediction service statistics."""
        return {
            **self.prediction_stats,
            "cache_hit_rate": (
                self.prediction_stats["cache_hits"] /
                max(self.prediction_stats["total_predictions"], 1)
            ),
            "uptime": datetime.now().isoformat()
        }

    def _update_stats(self, processing_time_ms: float) -> None:
        """Update prediction statistics."""
        self.prediction_stats["total_predictions"] += 1

        # Update average latency
        total = self.prediction_stats["total_predictions"]
        current_avg = self.prediction_stats["avg_latency_ms"]
        new_avg = (current_avg * (total - 1) + processing_time_ms) / total
        self.prediction_stats["avg_latency_ms"] = new_avg

    async def clear_cache(self) -> None:
        """Clear prediction cache."""
        self.prediction_cache.clear()
        self.logger.info("Prediction cache cleared")

    async def cleanup_expired_cache(self) -> None:
        """Remove expired entries from cache."""
        current_time = datetime.now()
        expired_keys = []

        for key, cached_data in self.prediction_cache.items():
            if current_time - cached_data["timestamp"] > self.cache_ttl:
                expired_keys.append(key)

        for key in expired_keys:
            del self.prediction_cache[key]

        if expired_keys:
            self.logger.debug(f"Removed {len(expired_keys)} expired cache entries")