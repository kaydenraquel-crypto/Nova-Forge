"""
Anomaly Detection Models for Failure Prediction

ML-001-A: Advanced anomaly detection using Isolation Forest, LSTM autoencoders,
and ensemble methods for identifying potential system failures.
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, List, Optional, Tuple, Any, Union
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
import warnings

# ML Libraries
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler, MinMaxScaler
from sklearn.metrics import precision_recall_curve, roc_auc_score
import tensorflow as tf
from tensorflow.keras.models import Model, Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout, RepeatVector, TimeDistributed
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.callbacks import EarlyStopping
import joblib

warnings.filterwarnings('ignore')


@dataclass
class AnomalyResult:
    """Result of anomaly detection."""
    timestamp: datetime
    anomaly_score: float
    is_anomaly: bool
    confidence: float
    feature_contributions: Dict[str, float]
    predicted_failure_time: Optional[datetime] = None
    severity: str = "low"  # low, medium, high, critical


@dataclass
class TrainingMetrics:
    """Metrics from anomaly detector training."""
    precision: float
    recall: float
    f1_score: float
    auc_score: float
    training_time: float
    validation_loss: Optional[float] = None


class AnomalyDetector(ABC):
    """
    Abstract base class for anomaly detection models.
    """

    def __init__(self, name: str, config: Optional[Dict[str, Any]] = None):
        """Initialize anomaly detector."""
        self.name = name
        self.config = config or {}
        self.logger = logging.getLogger(f"{__name__}.{name}")
        self.is_trained = False
        self.scaler = None
        self.model = None
        self.training_metrics = None

    @abstractmethod
    async def train(
        self,
        training_data: pd.DataFrame,
        validation_data: Optional[pd.DataFrame] = None,
        labels: Optional[np.ndarray] = None
    ) -> TrainingMetrics:
        """Train the anomaly detection model."""
        pass

    @abstractmethod
    async def predict(self, data: pd.DataFrame) -> List[AnomalyResult]:
        """Predict anomalies in the given data."""
        pass

    @abstractmethod
    async def predict_single(self, data_point: Dict[str, Any]) -> AnomalyResult:
        """Predict anomaly for a single data point."""
        pass

    async def save_model(self, file_path: str) -> None:
        """Save the trained model."""
        model_data = {
            "name": self.name,
            "config": self.config,
            "is_trained": self.is_trained,
            "training_metrics": self.training_metrics,
            "scaler": self.scaler,
            "model": self.model
        }
        joblib.dump(model_data, file_path)
        self.logger.info(f"Model saved to {file_path}")

    async def load_model(self, file_path: str) -> None:
        """Load a trained model."""
        model_data = joblib.load(file_path)
        self.name = model_data["name"]
        self.config = model_data["config"]
        self.is_trained = model_data["is_trained"]
        self.training_metrics = model_data["training_metrics"]
        self.scaler = model_data["scaler"]
        self.model = model_data["model"]
        self.logger.info(f"Model loaded from {file_path}")

    def _preprocess_data(self, data: pd.DataFrame) -> np.ndarray:
        """Preprocess data for anomaly detection."""
        # Handle missing values
        data_clean = data.fillna(data.mean())

        # Scale features
        if self.scaler is None:
            self.scaler = StandardScaler()
            scaled_data = self.scaler.fit_transform(data_clean)
        else:
            scaled_data = self.scaler.transform(data_clean)

        return scaled_data

    def _calculate_severity(self, anomaly_score: float) -> str:
        """Calculate severity level based on anomaly score."""
        if anomaly_score >= 0.9:
            return "critical"
        elif anomaly_score >= 0.7:
            return "high"
        elif anomaly_score >= 0.5:
            return "medium"
        else:
            return "low"


class IsolationForestDetector(AnomalyDetector):
    """
    Isolation Forest-based anomaly detector for outlier detection.

    Excellent for detecting isolated anomalies in high-dimensional data.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize Isolation Forest detector."""
        default_config = {
            "n_estimators": 100,
            "contamination": 0.1,
            "max_samples": "auto",
            "max_features": 1.0,
            "random_state": 42
        }
        if config:
            default_config.update(config)

        super().__init__("IsolationForest", default_config)

    async def train(
        self,
        training_data: pd.DataFrame,
        validation_data: Optional[pd.DataFrame] = None,
        labels: Optional[np.ndarray] = None
    ) -> TrainingMetrics:
        """Train the Isolation Forest model."""
        self.logger.info("Training Isolation Forest anomaly detector")
        start_time = datetime.now()

        try:
            # Preprocess data
            X_train = self._preprocess_data(training_data)

            # Initialize and train model
            self.model = IsolationForest(
                n_estimators=self.config["n_estimators"],
                contamination=self.config["contamination"],
                max_samples=self.config["max_samples"],
                max_features=self.config["max_features"],
                random_state=self.config["random_state"],
                n_jobs=-1
            )

            self.model.fit(X_train)
            self.is_trained = True

            # Calculate training metrics
            training_time = (datetime.now() - start_time).total_seconds()

            if labels is not None:
                predictions = self.model.predict(X_train)
                scores = self.model.score_samples(X_train)

                # Convert to binary (1 for normal, -1 for anomaly)
                binary_preds = (predictions == -1).astype(int)

                precision, recall, _ = precision_recall_curve(labels, -scores)
                auc_score = roc_auc_score(labels, -scores)

                f1_score = 2 * (precision.mean() * recall.mean()) / (precision.mean() + recall.mean())

                self.training_metrics = TrainingMetrics(
                    precision=precision.mean(),
                    recall=recall.mean(),
                    f1_score=f1_score,
                    auc_score=auc_score,
                    training_time=training_time
                )
            else:
                # Unsupervised metrics
                self.training_metrics = TrainingMetrics(
                    precision=0.0,
                    recall=0.0,
                    f1_score=0.0,
                    auc_score=0.0,
                    training_time=training_time
                )

            self.logger.info(f"Isolation Forest training completed in {training_time:.2f}s")
            return self.training_metrics

        except Exception as e:
            self.logger.error(f"Training failed: {e}")
            raise

    async def predict(self, data: pd.DataFrame) -> List[AnomalyResult]:
        """Predict anomalies using Isolation Forest."""
        if not self.is_trained:
            raise ValueError("Model must be trained before prediction")

        # Preprocess data
        X = self._preprocess_data(data)

        # Get predictions and scores
        predictions = self.model.predict(X)
        scores = self.model.score_samples(X)

        # Convert scores to anomaly scores (0-1)
        anomaly_scores = self._normalize_scores(scores)

        results = []
        for i, (pred, score) in enumerate(zip(predictions, anomaly_scores)):
            is_anomaly = pred == -1
            confidence = score if is_anomaly else 1 - score

            # Calculate feature contributions (simplified)
            feature_contributions = self._calculate_feature_contributions(
                X[i], data.columns
            )

            result = AnomalyResult(
                timestamp=datetime.now(),
                anomaly_score=score,
                is_anomaly=is_anomaly,
                confidence=confidence,
                feature_contributions=feature_contributions,
                severity=self._calculate_severity(score)
            )
            results.append(result)

        return results

    async def predict_single(self, data_point: Dict[str, Any]) -> AnomalyResult:
        """Predict anomaly for a single data point."""
        # Convert to DataFrame
        df = pd.DataFrame([data_point])
        results = await self.predict(df)
        return results[0]

    def _normalize_scores(self, scores: np.ndarray) -> np.ndarray:
        """Normalize anomaly scores to 0-1 range."""
        min_score = scores.min()
        max_score = scores.max()

        if max_score == min_score:
            return np.zeros_like(scores)

        # Invert scores (lower score = higher anomaly)
        normalized = 1 - (scores - min_score) / (max_score - min_score)
        return normalized

    def _calculate_feature_contributions(
        self,
        data_point: np.ndarray,
        feature_names: List[str]
    ) -> Dict[str, float]:
        """Calculate feature contributions to anomaly score."""
        # Simplified feature importance calculation
        contributions = {}

        for i, feature_name in enumerate(feature_names):
            # Use absolute value of scaled feature as contribution
            contributions[feature_name] = abs(data_point[i])

        # Normalize contributions
        total = sum(contributions.values())
        if total > 0:
            contributions = {k: v/total for k, v in contributions.items()}

        return contributions


class LSTMAutoencoderDetector(AnomalyDetector):
    """
    LSTM Autoencoder for time series anomaly detection.

    Excellent for detecting temporal anomalies and sequence patterns.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize LSTM Autoencoder detector."""
        default_config = {
            "sequence_length": 10,
            "encoding_dim": 32,
            "lstm_units": [64, 32],
            "dropout_rate": 0.2,
            "learning_rate": 0.001,
            "epochs": 100,
            "batch_size": 32,
            "validation_split": 0.2,
            "early_stopping_patience": 10,
            "reconstruction_threshold": 0.95
        }
        if config:
            default_config.update(config)

        super().__init__("LSTMAutoencoder", default_config)
        self.sequence_length = self.config["sequence_length"]

    async def train(
        self,
        training_data: pd.DataFrame,
        validation_data: Optional[pd.DataFrame] = None,
        labels: Optional[np.ndarray] = None
    ) -> TrainingMetrics:
        """Train the LSTM Autoencoder model."""
        self.logger.info("Training LSTM Autoencoder anomaly detector")
        start_time = datetime.now()

        try:
            # Preprocess data
            X_train = self._preprocess_data(training_data)

            # Create sequences
            X_sequences = self._create_sequences(X_train)

            # Build model
            self.model = self._build_autoencoder(X_sequences.shape[1], X_sequences.shape[2])

            # Compile model
            self.model.compile(
                optimizer=Adam(learning_rate=self.config["learning_rate"]),
                loss='mse'
            )

            # Callbacks
            callbacks = [
                EarlyStopping(
                    monitor='val_loss',
                    patience=self.config["early_stopping_patience"],
                    restore_best_weights=True
                )
            ]

            # Train model
            history = self.model.fit(
                X_sequences, X_sequences,
                epochs=self.config["epochs"],
                batch_size=self.config["batch_size"],
                validation_split=self.config["validation_split"],
                callbacks=callbacks,
                verbose=0
            )

            self.is_trained = True
            training_time = (datetime.now() - start_time).total_seconds()

            # Calculate reconstruction threshold
            reconstructions = self.model.predict(X_sequences)
            reconstruction_errors = np.mean(np.square(X_sequences - reconstructions), axis=(1, 2))
            threshold_percentile = self.config["reconstruction_threshold"] * 100
            self.reconstruction_threshold = np.percentile(reconstruction_errors, threshold_percentile)

            # Training metrics
            final_loss = history.history['loss'][-1]
            val_loss = history.history['val_loss'][-1] if 'val_loss' in history.history else None

            self.training_metrics = TrainingMetrics(
                precision=0.0,  # Will be calculated during validation
                recall=0.0,
                f1_score=0.0,
                auc_score=0.0,
                training_time=training_time,
                validation_loss=val_loss
            )

            self.logger.info(f"LSTM Autoencoder training completed in {training_time:.2f}s")
            return self.training_metrics

        except Exception as e:
            self.logger.error(f"Training failed: {e}")
            raise

    async def predict(self, data: pd.DataFrame) -> List[AnomalyResult]:
        """Predict anomalies using LSTM Autoencoder."""
        if not self.is_trained:
            raise ValueError("Model must be trained before prediction")

        # Preprocess data
        X = self._preprocess_data(data)

        # Create sequences
        X_sequences = self._create_sequences(X)

        if len(X_sequences) == 0:
            return []

        # Get reconstructions
        reconstructions = self.model.predict(X_sequences)

        # Calculate reconstruction errors
        reconstruction_errors = np.mean(np.square(X_sequences - reconstructions), axis=(1, 2))

        # Normalize errors to anomaly scores
        anomaly_scores = reconstruction_errors / (self.reconstruction_threshold + 1e-8)
        anomaly_scores = np.clip(anomaly_scores, 0, 1)

        results = []
        for i, score in enumerate(anomaly_scores):
            is_anomaly = score > 1.0  # Above threshold
            confidence = min(score, 1.0)

            # Calculate feature contributions
            feature_contributions = self._calculate_reconstruction_contributions(
                X_sequences[i], reconstructions[i], data.columns
            )

            result = AnomalyResult(
                timestamp=datetime.now(),
                anomaly_score=confidence,
                is_anomaly=is_anomaly,
                confidence=confidence,
                feature_contributions=feature_contributions,
                severity=self._calculate_severity(confidence)
            )
            results.append(result)

        return results

    async def predict_single(self, data_point: Dict[str, Any]) -> AnomalyResult:
        """Predict anomaly for a single data point."""
        # For single point prediction, we need historical context
        # This is a simplified implementation
        df = pd.DataFrame([data_point] * self.sequence_length)
        results = await self.predict(df)
        return results[0] if results else AnomalyResult(
            timestamp=datetime.now(),
            anomaly_score=0.0,
            is_anomaly=False,
            confidence=0.0,
            feature_contributions={}
        )

    def _build_autoencoder(self, timesteps: int, features: int) -> Model:
        """Build LSTM Autoencoder model."""
        model = Sequential()

        # Encoder
        for i, units in enumerate(self.config["lstm_units"]):
            return_sequences = i < len(self.config["lstm_units"]) - 1
            model.add(LSTM(
                units,
                return_sequences=return_sequences,
                dropout=self.config["dropout_rate"]
            ))

        # Repeat vector to match decoder input shape
        model.add(RepeatVector(timesteps))

        # Decoder
        for i, units in enumerate(reversed(self.config["lstm_units"])):
            model.add(LSTM(
                units,
                return_sequences=True,
                dropout=self.config["dropout_rate"]
            ))

        # Output layer
        model.add(TimeDistributed(Dense(features)))

        return model

    def _create_sequences(self, data: np.ndarray) -> np.ndarray:
        """Create sequences for LSTM input."""
        sequences = []

        for i in range(len(data) - self.sequence_length + 1):
            sequences.append(data[i:i + self.sequence_length])

        return np.array(sequences)

    def _calculate_reconstruction_contributions(
        self,
        original: np.ndarray,
        reconstruction: np.ndarray,
        feature_names: List[str]
    ) -> Dict[str, float]:
        """Calculate feature contributions based on reconstruction errors."""
        errors = np.mean(np.square(original - reconstruction), axis=0)

        contributions = {}
        for i, feature_name in enumerate(feature_names):
            if i < len(errors):
                contributions[feature_name] = float(errors[i])

        # Normalize contributions
        total = sum(contributions.values())
        if total > 0:
            contributions = {k: v/total for k, v in contributions.items()}

        return contributions


class EnsembleAnomalyDetector(AnomalyDetector):
    """
    Ensemble anomaly detector combining multiple detection methods.

    Provides robust anomaly detection by combining different approaches.
    """

    def __init__(self, detectors: List[AnomalyDetector], config: Optional[Dict[str, Any]] = None):
        """Initialize ensemble detector."""
        default_config = {
            "voting_strategy": "weighted_average",  # "majority", "weighted_average", "max"
            "weights": None  # If None, equal weights are used
        }
        if config:
            default_config.update(config)

        super().__init__("EnsembleAnomalyDetector", default_config)
        self.detectors = detectors
        self.weights = self.config["weights"] or [1.0] * len(detectors)

    async def train(
        self,
        training_data: pd.DataFrame,
        validation_data: Optional[pd.DataFrame] = None,
        labels: Optional[np.ndarray] = None
    ) -> TrainingMetrics:
        """Train all ensemble detectors."""
        self.logger.info("Training ensemble anomaly detectors")
        start_time = datetime.now()

        training_metrics = []

        for detector in self.detectors:
            try:
                metrics = await detector.train(training_data, validation_data, labels)
                training_metrics.append(metrics)
            except Exception as e:
                self.logger.error(f"Failed to train {detector.name}: {e}")
                # Create dummy metrics for failed detector
                training_metrics.append(TrainingMetrics(0.0, 0.0, 0.0, 0.0, 0.0))

        self.is_trained = True
        training_time = (datetime.now() - start_time).total_seconds()

        # Aggregate metrics
        avg_precision = np.mean([m.precision for m in training_metrics])
        avg_recall = np.mean([m.recall for m in training_metrics])
        avg_f1 = np.mean([m.f1_score for m in training_metrics])
        avg_auc = np.mean([m.auc_score for m in training_metrics])

        self.training_metrics = TrainingMetrics(
            precision=avg_precision,
            recall=avg_recall,
            f1_score=avg_f1,
            auc_score=avg_auc,
            training_time=training_time
        )

        self.logger.info(f"Ensemble training completed in {training_time:.2f}s")
        return self.training_metrics

    async def predict(self, data: pd.DataFrame) -> List[AnomalyResult]:
        """Predict anomalies using ensemble method."""
        if not self.is_trained:
            raise ValueError("Ensemble must be trained before prediction")

        # Get predictions from all detectors
        all_predictions = []
        for detector in self.detectors:
            try:
                if detector.is_trained:
                    predictions = await detector.predict(data)
                    all_predictions.append(predictions)
            except Exception as e:
                self.logger.warning(f"Failed to get predictions from {detector.name}: {e}")

        if not all_predictions:
            return []

        # Combine predictions
        ensemble_results = []
        num_samples = len(all_predictions[0])

        for i in range(num_samples):
            sample_predictions = [preds[i] for preds in all_predictions if i < len(preds)]

            if not sample_predictions:
                continue

            # Combine based on voting strategy
            combined_result = self._combine_predictions(sample_predictions)
            ensemble_results.append(combined_result)

        return ensemble_results

    async def predict_single(self, data_point: Dict[str, Any]) -> AnomalyResult:
        """Predict anomaly for a single data point."""
        df = pd.DataFrame([data_point])
        results = await self.predict(df)
        return results[0] if results else AnomalyResult(
            timestamp=datetime.now(),
            anomaly_score=0.0,
            is_anomaly=False,
            confidence=0.0,
            feature_contributions={}
        )

    def _combine_predictions(self, predictions: List[AnomalyResult]) -> AnomalyResult:
        """Combine predictions from multiple detectors."""
        strategy = self.config["voting_strategy"]

        if strategy == "majority":
            # Majority voting
            votes = [pred.is_anomaly for pred in predictions]
            is_anomaly = sum(votes) > len(votes) / 2
            anomaly_score = sum(pred.anomaly_score for pred in predictions) / len(predictions)
            confidence = anomaly_score

        elif strategy == "weighted_average":
            # Weighted average
            total_weight = sum(self.weights[:len(predictions)])
            weighted_scores = sum(
                pred.anomaly_score * weight
                for pred, weight in zip(predictions, self.weights[:len(predictions)])
            )
            anomaly_score = weighted_scores / total_weight
            is_anomaly = anomaly_score > 0.5
            confidence = anomaly_score

        elif strategy == "max":
            # Maximum anomaly score
            max_pred = max(predictions, key=lambda x: x.anomaly_score)
            anomaly_score = max_pred.anomaly_score
            is_anomaly = max_pred.is_anomaly
            confidence = max_pred.confidence

        else:
            raise ValueError(f"Unknown voting strategy: {strategy}")

        # Combine feature contributions
        combined_contributions = {}
        for pred in predictions:
            for feature, contrib in pred.feature_contributions.items():
                combined_contributions[feature] = combined_contributions.get(feature, 0) + contrib

        # Normalize combined contributions
        total_contrib = sum(combined_contributions.values())
        if total_contrib > 0:
            combined_contributions = {k: v/total_contrib for k, v in combined_contributions.items()}

        return AnomalyResult(
            timestamp=datetime.now(),
            anomaly_score=anomaly_score,
            is_anomaly=is_anomaly,
            confidence=confidence,
            feature_contributions=combined_contributions,
            severity=self._calculate_severity(anomaly_score)
        )


# Factory function for creating anomaly detectors
def create_anomaly_detector(
    detector_type: str,
    config: Optional[Dict[str, Any]] = None
) -> AnomalyDetector:
    """
    Factory function to create anomaly detectors.

    Args:
        detector_type: Type of detector ("isolation_forest", "lstm_autoencoder", "ensemble")
        config: Configuration dictionary

    Returns:
        AnomalyDetector instance
    """
    if detector_type == "isolation_forest":
        return IsolationForestDetector(config)
    elif detector_type == "lstm_autoencoder":
        return LSTMAutoencoderDetector(config)
    elif detector_type == "ensemble":
        # Create default ensemble with both detectors
        detectors = [
            IsolationForestDetector(),
            LSTMAutoencoderDetector()
        ]
        return EnsembleAnomalyDetector(detectors, config)
    else:
        raise ValueError(f"Unknown detector type: {detector_type}")