"""
Feature Engineering Pipeline for Failure Detection

ML-001-A: Advanced feature engineering pipeline for creating predictive features
from system metrics, logs, and operational data.
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, List, Optional, Tuple, Any, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from sklearn.preprocessing import StandardScaler, MinMaxScaler, RobustScaler
from sklearn.feature_selection import SelectKBest, f_classif, mutual_info_classif
from sklearn.decomposition import PCA
from scipy import stats
from scipy.signal import find_peaks
import warnings

warnings.filterwarnings('ignore')


@dataclass
class FeatureConfig:
    """Configuration for feature engineering."""
    time_windows: List[int] = field(default_factory=lambda: [5, 15, 30, 60, 180])  # minutes
    statistical_features: List[str] = field(default_factory=lambda: [
        'mean', 'std', 'min', 'max', 'median', 'skew', 'kurtosis', 'percentile_95'
    ])
    temporal_features: List[str] = field(default_factory=lambda: [
        'trend', 'seasonality', 'anomaly_score', 'change_points'
    ])
    interaction_features: bool = True
    lag_features: List[int] = field(default_factory=lambda: [1, 5, 15, 30])  # minutes
    rolling_features: List[int] = field(default_factory=lambda: [5, 15, 30])  # minutes
    feature_selection_k: int = 100
    scaling_method: str = "standard"  # "standard", "minmax", "robust"


@dataclass
class FeatureImportance:
    """Feature importance information."""
    feature_name: str
    importance_score: float
    feature_type: str
    description: str


@dataclass
class FeatureEngineering:
    """Result of feature engineering process."""
    features: pd.DataFrame
    feature_names: List[str]
    feature_importance: List[FeatureImportance]
    scaling_params: Dict[str, Any]
    selected_features: List[str]
    engineering_time: float


class FeatureEngineer:
    """
    Advanced feature engineering for failure prediction.

    Creates comprehensive feature sets from raw system metrics including:
    - Statistical aggregations over time windows
    - Temporal patterns and trends
    - Lag features and rolling statistics
    - Interaction features
    - Anomaly detection features
    """

    def __init__(self, config: Optional[FeatureConfig] = None):
        """Initialize feature engineer."""
        self.config = config or FeatureConfig()
        self.logger = logging.getLogger(__name__)

        # Scalers and transformers
        self.scalers = {}
        self.feature_selector = None
        self.pca_transformer = None

        # Feature metadata
        self.feature_metadata = {}
        self.base_features = []
        self.engineered_features = []

        self.logger.info("Feature Engineer initialized")

    async def engineer_features(
        self,
        data: pd.DataFrame,
        target: Optional[pd.Series] = None,
        component_id: Optional[str] = None,
        fit_transformers: bool = True
    ) -> FeatureEngineering:
        """
        Engineer comprehensive feature set from raw data.

        Args:
            data: Raw time series data with system metrics
            target: Optional target variable for supervised feature selection
            component_id: Component identifier for component-specific features
            fit_transformers: Whether to fit scalers and selectors

        Returns:
            FeatureEngineering: Engineered features and metadata
        """
        self.logger.info(f"Engineering features for {len(data)} data points")
        start_time = datetime.now()

        try:
            # Validate and prepare data
            data = self._prepare_data(data)

            # Extract base features
            base_features = await self._extract_base_features(data, component_id)

            # Create statistical features
            statistical_features = await self._create_statistical_features(data)

            # Create temporal features
            temporal_features = await self._create_temporal_features(data)

            # Create lag features
            lag_features = await self._create_lag_features(data)

            # Create rolling features
            rolling_features = await self._create_rolling_features(data)

            # Create interaction features
            interaction_features = await self._create_interaction_features(data)

            # Combine all features
            all_features = pd.concat([
                base_features,
                statistical_features,
                temporal_features,
                lag_features,
                rolling_features,
                interaction_features
            ], axis=1)

            # Handle missing values
            all_features = self._handle_missing_values(all_features)

            # Scale features
            scaled_features, scaling_params = await self._scale_features(
                all_features, fit_transformers
            )

            # Feature selection
            selected_features, feature_importance = await self._select_features(
                scaled_features, target, fit_transformers
            )

            # Update metadata
            self._update_feature_metadata(selected_features.columns.tolist())

            engineering_time = (datetime.now() - start_time).total_seconds()

            result = FeatureEngineering(
                features=selected_features,
                feature_names=selected_features.columns.tolist(),
                feature_importance=feature_importance,
                scaling_params=scaling_params,
                selected_features=selected_features.columns.tolist(),
                engineering_time=engineering_time
            )

            self.logger.info(f"Feature engineering completed in {engineering_time:.2f}s")
            self.logger.info(f"Generated {len(selected_features.columns)} features")

            return result

        except Exception as e:
            self.logger.error(f"Feature engineering failed: {e}")
            raise

    async def engineer_single_sample(
        self,
        data_point: Dict[str, Any],
        component_id: Optional[str] = None
    ) -> np.ndarray:
        """
        Engineer features for a single data point (for real-time prediction).

        Args:
            data_point: Single data point with system metrics
            component_id: Component identifier

        Returns:
            Feature vector for the data point
        """
        if not self.scalers or not self.feature_selector:
            raise ValueError("Feature engineer must be fitted before transforming single samples")

        try:
            # Convert to DataFrame
            df = pd.DataFrame([data_point])

            # Apply the same feature engineering pipeline
            # (simplified for single point)
            base_features = await self._extract_base_features(df, component_id)

            # For single point, we can't compute all temporal features
            # Use default values or cached statistics
            simple_features = self._create_simple_features(data_point)

            # Combine features
            features = pd.concat([base_features, simple_features], axis=1)

            # Handle missing values
            features = self._handle_missing_values(features)

            # Scale features
            scaled_features = self.scalers[self.config.scaling_method].transform(features)

            # Select features
            selected_features = self.feature_selector.transform(scaled_features)

            return selected_features[0]  # Return single sample

        except Exception as e:
            self.logger.error(f"Single sample feature engineering failed: {e}")
            raise

    async def _extract_base_features(
        self,
        data: pd.DataFrame,
        component_id: Optional[str] = None
    ) -> pd.DataFrame:
        """Extract base features from raw data."""
        base_features = data.copy()

        # Add component-specific features
        if component_id:
            base_features[f'{component_id}_component_health'] = self._calculate_component_health(data)

        # Add time-based features
        if 'timestamp' in data.columns:
            base_features['hour_of_day'] = pd.to_datetime(data['timestamp']).dt.hour
            base_features['day_of_week'] = pd.to_datetime(data['timestamp']).dt.dayofweek
            base_features['is_weekend'] = (pd.to_datetime(data['timestamp']).dt.dayofweek >= 5).astype(int)

        # Add derived metrics
        base_features = self._add_derived_metrics(base_features)

        # Remove non-numeric columns except timestamp
        numeric_columns = base_features.select_dtypes(include=[np.number]).columns.tolist()
        if 'timestamp' in base_features.columns:
            numeric_columns.append('timestamp')

        self.base_features = numeric_columns
        return base_features[numeric_columns]

    async def _create_statistical_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """Create statistical features over time windows."""
        statistical_features = pd.DataFrame(index=data.index)

        numeric_columns = data.select_dtypes(include=[np.number]).columns.tolist()
        if 'timestamp' in numeric_columns:
            numeric_columns.remove('timestamp')

        for window in self.config.time_windows:
            window_suffix = f"_{window}min"

            for column in numeric_columns:
                if column in data.columns:
                    rolling_data = data[column].rolling(window=window, min_periods=1)

                    for stat in self.config.statistical_features:
                        feature_name = f"{column}_{stat}{window_suffix}"

                        if stat == 'mean':
                            statistical_features[feature_name] = rolling_data.mean()
                        elif stat == 'std':
                            statistical_features[feature_name] = rolling_data.std()
                        elif stat == 'min':
                            statistical_features[feature_name] = rolling_data.min()
                        elif stat == 'max':
                            statistical_features[feature_name] = rolling_data.max()
                        elif stat == 'median':
                            statistical_features[feature_name] = rolling_data.median()
                        elif stat == 'skew':
                            statistical_features[feature_name] = rolling_data.skew()
                        elif stat == 'kurtosis':
                            statistical_features[feature_name] = rolling_data.kurt()
                        elif stat == 'percentile_95':
                            statistical_features[feature_name] = rolling_data.quantile(0.95)

        return statistical_features

    async def _create_temporal_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """Create temporal pattern features."""
        temporal_features = pd.DataFrame(index=data.index)

        numeric_columns = data.select_dtypes(include=[np.number]).columns.tolist()
        if 'timestamp' in numeric_columns:
            numeric_columns.remove('timestamp')

        for column in numeric_columns:
            if column in data.columns:
                values = data[column].fillna(method='ffill').fillna(0)

                # Trend features
                temporal_features[f"{column}_trend"] = self._calculate_trend(values)

                # Change rate
                temporal_features[f"{column}_change_rate"] = values.pct_change().fillna(0)

                # Anomaly score (using z-score)
                temporal_features[f"{column}_anomaly_score"] = np.abs(stats.zscore(values))

                # Volatility
                temporal_features[f"{column}_volatility"] = values.rolling(
                    window=30, min_periods=1
                ).std().fillna(0)

                # Acceleration (second derivative)
                first_diff = values.diff().fillna(0)
                temporal_features[f"{column}_acceleration"] = first_diff.diff().fillna(0)

                # Peak detection
                temporal_features[f"{column}_is_peak"] = self._detect_peaks(values)

        return temporal_features

    async def _create_lag_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """Create lagged features."""
        lag_features = pd.DataFrame(index=data.index)

        numeric_columns = data.select_dtypes(include=[np.number]).columns.tolist()
        if 'timestamp' in numeric_columns:
            numeric_columns.remove('timestamp')

        for lag in self.config.lag_features:
            for column in numeric_columns:
                if column in data.columns:
                    feature_name = f"{column}_lag_{lag}"
                    lag_features[feature_name] = data[column].shift(lag).fillna(0)

        return lag_features

    async def _create_rolling_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """Create rolling window features."""
        rolling_features = pd.DataFrame(index=data.index)

        numeric_columns = data.select_dtypes(include=[np.number]).columns.tolist()
        if 'timestamp' in numeric_columns:
            numeric_columns.remove('timestamp')

        for window in self.config.rolling_features:
            for column in numeric_columns:
                if column in data.columns:
                    rolling_data = data[column].rolling(window=window, min_periods=1)

                    # Rolling aggregations
                    rolling_features[f"{column}_rolling_mean_{window}"] = rolling_data.mean()
                    rolling_features[f"{column}_rolling_std_{window}"] = rolling_data.std().fillna(0)
                    rolling_features[f"{column}_rolling_sum_{window}"] = rolling_data.sum()

                    # Rolling ratios
                    current_mean = rolling_data.mean()
                    if window > 1:
                        prev_window = max(1, window // 2)
                        prev_mean = data[column].rolling(window=prev_window, min_periods=1).mean()
                        rolling_features[f"{column}_ratio_{window}_{prev_window}"] = (
                            current_mean / (prev_mean + 1e-8)
                        ).fillna(1.0)

        return rolling_features

    async def _create_interaction_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """Create interaction features between metrics."""
        interaction_features = pd.DataFrame(index=data.index)

        if not self.config.interaction_features:
            return interaction_features

        numeric_columns = data.select_dtypes(include=[np.number]).columns.tolist()
        if 'timestamp' in numeric_columns:
            numeric_columns.remove('timestamp')

        # Common interaction patterns
        interactions = [
            ('cpu_usage', 'memory_usage'),
            ('cpu_usage', 'response_time'),
            ('memory_usage', 'error_rate'),
            ('network_latency', 'response_time'),
            ('disk_usage', 'throughput')
        ]

        for col1, col2 in interactions:
            if col1 in numeric_columns and col2 in numeric_columns:
                # Product interaction
                interaction_features[f"{col1}_x_{col2}"] = data[col1] * data[col2]

                # Ratio interaction
                interaction_features[f"{col1}_div_{col2}"] = (
                    data[col1] / (data[col2] + 1e-8)
                ).fillna(0)

                # Difference interaction
                interaction_features[f"{col1}_minus_{col2}"] = data[col1] - data[col2]

        return interaction_features

    async def _scale_features(
        self,
        features: pd.DataFrame,
        fit_transformers: bool
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """Scale features using configured method."""
        scaling_method = self.config.scaling_method

        if scaling_method == "standard":
            scaler = StandardScaler()
        elif scaling_method == "minmax":
            scaler = MinMaxScaler()
        elif scaling_method == "robust":
            scaler = RobustScaler()
        else:
            raise ValueError(f"Unknown scaling method: {scaling_method}")

        if fit_transformers:
            scaled_data = scaler.fit_transform(features)
            self.scalers[scaling_method] = scaler
        else:
            if scaling_method not in self.scalers:
                raise ValueError("Scaler not fitted. Call with fit_transformers=True first.")
            scaled_data = self.scalers[scaling_method].transform(features)

        scaled_features = pd.DataFrame(
            scaled_data,
            columns=features.columns,
            index=features.index
        )

        scaling_params = {
            "method": scaling_method,
            "feature_count": len(features.columns),
            "fitted": fit_transformers
        }

        return scaled_features, scaling_params

    async def _select_features(
        self,
        features: pd.DataFrame,
        target: Optional[pd.Series],
        fit_selector: bool
    ) -> Tuple[pd.DataFrame, List[FeatureImportance]]:
        """Select most important features."""
        if target is None:
            # No target provided, return all features
            feature_importance = [
                FeatureImportance(
                    feature_name=col,
                    importance_score=1.0,
                    feature_type="base",
                    description=f"Feature: {col}"
                )
                for col in features.columns
            ]
            return features, feature_importance

        k = min(self.config.feature_selection_k, len(features.columns))

        if fit_selector:
            # Use mutual information for feature selection
            self.feature_selector = SelectKBest(
                score_func=mutual_info_classif,
                k=k
            )
            selected_features = self.feature_selector.fit_transform(features, target)
            scores = self.feature_selector.scores_
        else:
            if self.feature_selector is None:
                raise ValueError("Feature selector not fitted. Call with fit_selector=True first.")
            selected_features = self.feature_selector.transform(features)
            scores = self.feature_selector.scores_

        # Get selected feature names
        selected_indices = self.feature_selector.get_support(indices=True)
        selected_feature_names = features.columns[selected_indices].tolist()

        # Create feature importance list
        feature_importance = []
        for i, (idx, score) in enumerate(zip(selected_indices, scores[selected_indices])):
            feature_name = features.columns[idx]
            feature_type = self._determine_feature_type(feature_name)

            importance = FeatureImportance(
                feature_name=feature_name,
                importance_score=float(score),
                feature_type=feature_type,
                description=f"{feature_type.title()} feature: {feature_name}"
            )
            feature_importance.append(importance)

        # Sort by importance
        feature_importance.sort(key=lambda x: x.importance_score, reverse=True)

        # Convert back to DataFrame
        selected_df = pd.DataFrame(
            selected_features,
            columns=selected_feature_names,
            index=features.index
        )

        return selected_df, feature_importance

    # Helper methods

    def _prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """Prepare and validate input data."""
        # Sort by timestamp if available
        if 'timestamp' in data.columns:
            data = data.sort_values('timestamp')

        # Handle missing values
        numeric_columns = data.select_dtypes(include=[np.number]).columns
        data[numeric_columns] = data[numeric_columns].fillna(method='ffill').fillna(0)

        return data

    def _calculate_component_health(self, data: pd.DataFrame) -> pd.Series:
        """Calculate overall component health score."""
        health_metrics = ['cpu_usage', 'memory_usage', 'error_rate', 'response_time']
        available_metrics = [col for col in health_metrics if col in data.columns]

        if not available_metrics:
            return pd.Series(0.5, index=data.index)  # Default neutral health

        # Normalize metrics to 0-1 scale where 1 is unhealthy
        normalized_scores = pd.DataFrame(index=data.index)

        for metric in available_metrics:
            values = data[metric].fillna(0)

            if metric in ['cpu_usage', 'memory_usage']:
                # Higher is worse, cap at 100%
                normalized_scores[metric] = np.clip(values / 100.0, 0, 1)
            elif metric == 'error_rate':
                # Higher is worse, cap at 50%
                normalized_scores[metric] = np.clip(values / 0.5, 0, 1)
            elif metric == 'response_time':
                # Higher is worse, normalize by 95th percentile
                p95 = values.quantile(0.95)
                normalized_scores[metric] = np.clip(values / (p95 + 1e-8), 0, 1)

        # Health is inverse of average normalized score
        health_score = 1.0 - normalized_scores.mean(axis=1)
        return health_score.fillna(0.5)

    def _add_derived_metrics(self, data: pd.DataFrame) -> pd.DataFrame:
        """Add derived metrics from base measurements."""
        derived = data.copy()

        # CPU-Memory interaction
        if 'cpu_usage' in data.columns and 'memory_usage' in data.columns:
            derived['cpu_memory_load'] = data['cpu_usage'] * data['memory_usage'] / 10000

        # Performance efficiency
        if 'throughput' in data.columns and 'response_time' in data.columns:
            derived['performance_efficiency'] = (
                data['throughput'] / (data['response_time'] + 1e-8)
            ).fillna(0)

        # Error severity
        if 'error_rate' in data.columns and 'response_time' in data.columns:
            derived['error_severity'] = data['error_rate'] * data['response_time']

        # Resource utilization
        if 'cpu_usage' in data.columns and 'memory_usage' in data.columns:
            derived['resource_utilization'] = (data['cpu_usage'] + data['memory_usage']) / 2

        return derived

    def _calculate_trend(self, values: pd.Series, window: int = 30) -> pd.Series:
        """Calculate trend using linear regression slope."""
        trends = []

        for i in range(len(values)):
            start_idx = max(0, i - window + 1)
            window_values = values.iloc[start_idx:i+1]

            if len(window_values) >= 2:
                x = np.arange(len(window_values))
                trend = np.polyfit(x, window_values, 1)[0]
                trends.append(trend)
            else:
                trends.append(0.0)

        return pd.Series(trends, index=values.index)

    def _detect_peaks(self, values: pd.Series) -> pd.Series:
        """Detect peaks in time series."""
        peak_indicators = pd.Series(0, index=values.index)

        if len(values) < 3:
            return peak_indicators

        try:
            # Find peaks
            peaks, _ = find_peaks(values.values, height=values.mean())

            # Mark peaks
            for peak_idx in peaks:
                if peak_idx < len(peak_indicators):
                    peak_indicators.iloc[peak_idx] = 1

        except Exception:
            pass  # Return zeros if peak detection fails

        return peak_indicators

    def _create_simple_features(self, data_point: Dict[str, Any]) -> pd.DataFrame:
        """Create simple features for single data point."""
        features = {}

        # Basic features
        for key, value in data_point.items():
            if isinstance(value, (int, float)):
                features[key] = [value]

        # Simple derived features
        if 'cpu_usage' in data_point and 'memory_usage' in data_point:
            features['cpu_memory_load'] = [
                data_point['cpu_usage'] * data_point['memory_usage'] / 10000
            ]

        if 'error_rate' in data_point:
            features['error_severity'] = [data_point['error_rate']]

        return pd.DataFrame(features)

    def _handle_missing_values(self, features: pd.DataFrame) -> pd.DataFrame:
        """Handle missing values in feature matrix."""
        # Forward fill first, then backward fill, then fill with median
        features = features.fillna(method='ffill').fillna(method='bfill')

        # Fill remaining NaNs with median
        for column in features.columns:
            if features[column].dtype in ['float64', 'int64']:
                median_value = features[column].median()
                features[column] = features[column].fillna(median_value)

        # Fill any remaining NaNs with 0
        features = features.fillna(0)

        return features

    def _determine_feature_type(self, feature_name: str) -> str:
        """Determine the type of feature based on its name."""
        if any(stat in feature_name for stat in self.config.statistical_features):
            return "statistical"
        elif any(temp in feature_name for temp in ['trend', 'anomaly', 'volatility', 'acceleration']):
            return "temporal"
        elif 'lag_' in feature_name:
            return "lag"
        elif 'rolling_' in feature_name:
            return "rolling"
        elif '_x_' in feature_name or '_div_' in feature_name or '_minus_' in feature_name:
            return "interaction"
        else:
            return "base"

    def _update_feature_metadata(self, feature_names: List[str]) -> None:
        """Update feature metadata."""
        self.feature_metadata = {}

        for feature_name in feature_names:
            self.feature_metadata[feature_name] = {
                'type': self._determine_feature_type(feature_name),
                'description': f"Engineered feature: {feature_name}",
                'created_at': datetime.now()
            }

    def get_feature_info(self) -> Dict[str, Any]:
        """Get information about engineered features."""
        return {
            "total_features": len(self.feature_metadata),
            "feature_types": {
                feature_type: len([f for f in self.feature_metadata.values() if f['type'] == feature_type])
                for feature_type in ['base', 'statistical', 'temporal', 'lag', 'rolling', 'interaction']
            },
            "config": {
                "time_windows": self.config.time_windows,
                "scaling_method": self.config.scaling_method,
                "feature_selection_k": self.config.feature_selection_k
            },
            "is_fitted": bool(self.scalers and self.feature_selector)
        }

    async def save_pipeline(self, filepath: str) -> None:
        """Save the feature engineering pipeline."""
        import joblib

        pipeline_data = {
            "config": self.config,
            "scalers": self.scalers,
            "feature_selector": self.feature_selector,
            "feature_metadata": self.feature_metadata,
            "base_features": self.base_features,
            "engineered_features": self.engineered_features
        }

        joblib.dump(pipeline_data, filepath)
        self.logger.info(f"Feature engineering pipeline saved to {filepath}")

    async def load_pipeline(self, filepath: str) -> None:
        """Load a feature engineering pipeline."""
        import joblib

        pipeline_data = joblib.load(filepath)

        self.config = pipeline_data["config"]
        self.scalers = pipeline_data["scalers"]
        self.feature_selector = pipeline_data["feature_selector"]
        self.feature_metadata = pipeline_data["feature_metadata"]
        self.base_features = pipeline_data["base_features"]
        self.engineered_features = pipeline_data["engineered_features"]

        self.logger.info(f"Feature engineering pipeline loaded from {filepath}")