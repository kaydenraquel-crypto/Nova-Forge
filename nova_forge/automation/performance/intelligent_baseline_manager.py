"""
Intelligent Performance Baseline Manager for Nova Forge

Advanced baseline management with machine learning-based baseline establishment,
adaptive threshold calculation, seasonal adjustment, and intelligent baseline evolution
for enterprise-grade performance management.
"""

import asyncio
import logging
import json
import os
import pickle
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass, asdict, field
from enum import Enum
from statistics import mean, median, stdev
from collections import defaultdict, deque
import sqlite3

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, IsolationForest
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, r2_score
import joblib


class BaselineType(Enum):
    """Types of performance baselines."""
    STATIC = "static"                    # Fixed baseline values
    ROLLING_AVERAGE = "rolling_average"  # Moving average baseline
    SEASONAL = "seasonal"               # Seasonal pattern-aware baseline
    ML_ADAPTIVE = "ml_adaptive"         # Machine learning adaptive baseline
    PERCENTILE = "percentile"           # Percentile-based baseline
    TREND_ADJUSTED = "trend_adjusted"   # Trend-adjusted baseline


class BaselineStatus(Enum):
    """Status of baseline validity."""
    VALID = "valid"
    OUTDATED = "outdated"
    INSUFFICIENT_DATA = "insufficient_data"
    UPDATING = "updating"
    INVALID = "invalid"


@dataclass
class BaselineConfiguration:
    """Configuration for baseline calculation."""
    baseline_type: BaselineType
    window_size_hours: int = 168  # 1 week default
    minimum_data_points: int = 100
    confidence_level: float = 0.95
    outlier_threshold: float = 2.0
    seasonal_adjustment: bool = True
    trend_adjustment: bool = True
    adaptive_learning: bool = True
    update_frequency_hours: int = 24
    percentile_threshold: float = 0.95


@dataclass
class PerformanceBaseline:
    """Enhanced performance baseline with ML insights."""
    metric_name: str
    baseline_type: BaselineType
    baseline_value: float
    confidence_interval: Tuple[float, float]
    standard_deviation: float
    data_points_count: int
    last_updated: str
    valid_until: str
    status: BaselineStatus

    # Enhanced attributes
    seasonal_patterns: Optional[Dict[str, float]] = None
    trend_coefficient: Optional[float] = None
    ml_model_accuracy: Optional[float] = None
    feature_importance: Optional[Dict[str, float]] = None
    adaptation_history: List[Dict[str, Any]] = field(default_factory=list)
    context_factors: Dict[str, Any] = field(default_factory=dict)

    # Statistical properties
    percentiles: Dict[str, float] = field(default_factory=dict)
    autocorrelation: Optional[float] = None
    volatility: Optional[float] = None

    # Business context
    business_hours_baseline: Optional[float] = None
    off_hours_baseline: Optional[float] = None
    peak_hours_baseline: Optional[float] = None


@dataclass
class BaselineUpdateResult:
    """Result of baseline update operation."""
    metric_name: str
    previous_baseline: float
    new_baseline: float
    improvement_score: float
    confidence_score: float
    data_quality_score: float
    update_reason: str
    validation_results: Dict[str, Any]
    recommendations: List[str]


class SeasonalPatternAnalyzer:
    """Analyzes seasonal patterns in performance metrics."""

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    async def analyze_seasonal_patterns(
        self,
        timestamps: List[str],
        values: List[float],
        metric_name: str
    ) -> Dict[str, Any]:
        """Analyze seasonal patterns in performance data."""
        try:
            if len(timestamps) < 168:  # Need at least 1 week of hourly data
                return {"patterns_detected": False, "reason": "insufficient_data"}

            # Convert to pandas for easier time series analysis
            df = pd.DataFrame({
                'timestamp': pd.to_datetime(timestamps),
                'value': values
            })
            df.set_index('timestamp', inplace=True)

            patterns = {
                "patterns_detected": True,
                "hourly_patterns": {},
                "daily_patterns": {},
                "weekly_patterns": {},
                "seasonal_strength": 0.0,
                "dominant_pattern": "none"
            }

            # Hourly patterns
            hourly_stats = self._analyze_hourly_patterns(df)
            patterns["hourly_patterns"] = hourly_stats

            # Daily patterns
            daily_stats = self._analyze_daily_patterns(df)
            patterns["daily_patterns"] = daily_stats

            # Weekly patterns
            weekly_stats = self._analyze_weekly_patterns(df)
            patterns["weekly_patterns"] = weekly_stats

            # Calculate seasonal strength
            patterns["seasonal_strength"] = self._calculate_seasonal_strength(df)

            # Determine dominant pattern
            patterns["dominant_pattern"] = self._identify_dominant_pattern(patterns)

            return patterns

        except Exception as e:
            self.logger.error(f"Error analyzing seasonal patterns: {e}")
            return {"patterns_detected": False, "error": str(e)}

    def _analyze_hourly_patterns(self, df: pd.DataFrame) -> Dict[str, float]:
        """Analyze hourly performance patterns."""
        try:
            hourly_means = df.groupby(df.index.hour)['value'].agg(['mean', 'std']).to_dict()

            # Calculate coefficient of variation for each hour
            hourly_cv = {}
            for hour in range(24):
                mean_val = hourly_means['mean'].get(hour, 0)
                std_val = hourly_means['std'].get(hour, 0)
                hourly_cv[f"hour_{hour:02d}"] = (std_val / mean_val) if mean_val > 0 else 0

            return {
                "means": hourly_means['mean'],
                "stds": hourly_means['std'],
                "coefficients_of_variation": hourly_cv,
                "peak_hour": max(hourly_means['mean'], key=hourly_means['mean'].get),
                "off_peak_hour": min(hourly_means['mean'], key=hourly_means['mean'].get)
            }

        except Exception as e:
            self.logger.error(f"Error in hourly pattern analysis: {e}")
            return {}

    def _analyze_daily_patterns(self, df: pd.DataFrame) -> Dict[str, float]:
        """Analyze daily performance patterns."""
        try:
            daily_means = df.groupby(df.index.dayofweek)['value'].agg(['mean', 'std']).to_dict()

            day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
            daily_patterns = {}

            for day_idx, day_name in enumerate(day_names):
                daily_patterns[day_name] = {
                    "mean": daily_means['mean'].get(day_idx, 0),
                    "std": daily_means['std'].get(day_idx, 0)
                }

            return {
                "daily_patterns": daily_patterns,
                "weekday_avg": np.mean([daily_means['mean'].get(i, 0) for i in range(5)]),
                "weekend_avg": np.mean([daily_means['mean'].get(i, 0) for i in [5, 6]]),
                "weekday_weekend_ratio": self._safe_ratio(
                    np.mean([daily_means['mean'].get(i, 0) for i in range(5)]),
                    np.mean([daily_means['mean'].get(i, 0) for i in [5, 6]])
                )
            }

        except Exception as e:
            self.logger.error(f"Error in daily pattern analysis: {e}")
            return {}

    def _analyze_weekly_patterns(self, df: pd.DataFrame) -> Dict[str, float]:
        """Analyze weekly performance patterns."""
        try:
            # Group by week and calculate weekly statistics
            weekly_means = df.resample('W')['value'].mean()

            if len(weekly_means) < 4:  # Need at least 4 weeks
                return {"insufficient_data": True}

            return {
                "weekly_mean": float(weekly_means.mean()),
                "weekly_std": float(weekly_means.std()),
                "weekly_trend": float(np.polyfit(range(len(weekly_means)), weekly_means, 1)[0]),
                "weekly_volatility": float(weekly_means.std() / weekly_means.mean()) if weekly_means.mean() > 0 else 0
            }

        except Exception as e:
            self.logger.error(f"Error in weekly pattern analysis: {e}")
            return {}

    def _calculate_seasonal_strength(self, df: pd.DataFrame) -> float:
        """Calculate the strength of seasonal patterns."""
        try:
            # Simple seasonal strength calculation based on variance decomposition
            overall_variance = df['value'].var()

            if overall_variance == 0:
                return 0.0

            # Calculate hourly variance component
            hourly_means = df.groupby(df.index.hour)['value'].mean()
            hourly_variance = hourly_means.var()

            # Calculate daily variance component
            daily_means = df.groupby(df.index.dayofweek)['value'].mean()
            daily_variance = daily_means.var()

            # Seasonal strength as ratio of pattern variance to total variance
            seasonal_variance = hourly_variance + daily_variance
            seasonal_strength = min(1.0, seasonal_variance / overall_variance)

            return float(seasonal_strength)

        except Exception as e:
            self.logger.error(f"Error calculating seasonal strength: {e}")
            return 0.0

    def _identify_dominant_pattern(self, patterns: Dict[str, Any]) -> str:
        """Identify the dominant seasonal pattern."""
        try:
            hourly_variation = 0.0
            daily_variation = 0.0

            # Calculate hourly variation
            if patterns.get("hourly_patterns", {}).get("means"):
                hourly_values = list(patterns["hourly_patterns"]["means"].values())
                hourly_variation = np.std(hourly_values) / np.mean(hourly_values) if np.mean(hourly_values) > 0 else 0

            # Calculate daily variation
            if patterns.get("daily_patterns", {}).get("daily_patterns"):
                daily_values = [p["mean"] for p in patterns["daily_patterns"]["daily_patterns"].values()]
                daily_variation = np.std(daily_values) / np.mean(daily_values) if np.mean(daily_values) > 0 else 0

            # Determine dominant pattern
            if hourly_variation > 0.2 and hourly_variation > daily_variation * 1.5:
                return "hourly"
            elif daily_variation > 0.1:
                return "daily"
            elif patterns.get("seasonal_strength", 0) > 0.3:
                return "weekly"
            else:
                return "none"

        except Exception as e:
            self.logger.error(f"Error identifying dominant pattern: {e}")
            return "none"

    def _safe_ratio(self, numerator: float, denominator: float) -> float:
        """Calculate ratio safely handling division by zero."""
        return numerator / denominator if denominator != 0 else 0.0


class MLBaselinePredictor:
    """Machine learning-based baseline prediction and adaptation."""

    def __init__(self, model_path: str = "automation/models/baseline"):
        self.logger = logging.getLogger(__name__)
        self.model_path = model_path
        self.models = {}
        self.scalers = {}
        self.feature_columns = [
            'hour', 'day_of_week', 'is_weekend', 'is_business_hour',
            'rolling_mean_24h', 'rolling_std_24h', 'rolling_mean_7d'
        ]

    async def train_baseline_model(
        self,
        metric_name: str,
        timestamps: List[str],
        values: List[float],
        context_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Train ML model for baseline prediction."""
        try:
            if len(timestamps) < 200:  # Need sufficient data for ML
                return {"success": False, "reason": "insufficient_data"}

            # Prepare features and target
            features_df = await self._prepare_features(timestamps, values, context_data)

            if features_df.empty:
                return {"success": False, "reason": "feature_preparation_failed"}

            # Split data
            X = features_df[self.feature_columns]
            y = features_df['target']

            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42, shuffle=False
            )

            # Scale features
            scaler = StandardScaler()
            X_train_scaled = scaler.fit_transform(X_train)
            X_test_scaled = scaler.transform(X_test)

            # Train Random Forest model
            model = RandomForestRegressor(
                n_estimators=100,
                max_depth=15,
                min_samples_split=5,
                min_samples_leaf=2,
                random_state=42
            )
            model.fit(X_train_scaled, y_train)

            # Evaluate model
            y_pred = model.predict(X_test_scaled)
            mae = mean_absolute_error(y_test, y_pred)
            r2 = r2_score(y_test, y_pred)

            # Save model and scaler
            os.makedirs(self.model_path, exist_ok=True)
            joblib.dump(model, f"{self.model_path}/{metric_name}_model.pkl")
            joblib.dump(scaler, f"{self.model_path}/{metric_name}_scaler.pkl")

            # Store in memory
            self.models[metric_name] = model
            self.scalers[metric_name] = scaler

            # Feature importance
            feature_importance = dict(zip(self.feature_columns, model.feature_importances_))

            return {
                "success": True,
                "model_accuracy": {
                    "mae": float(mae),
                    "r2_score": float(r2),
                    "training_samples": len(X_train),
                    "test_samples": len(X_test)
                },
                "feature_importance": feature_importance,
                "model_path": f"{self.model_path}/{metric_name}_model.pkl"
            }

        except Exception as e:
            self.logger.error(f"Error training baseline model for {metric_name}: {e}")
            return {"success": False, "error": str(e)}

    async def _prepare_features(
        self,
        timestamps: List[str],
        values: List[float],
        context_data: Optional[Dict[str, Any]] = None
    ) -> pd.DataFrame:
        """Prepare features for ML model training."""
        try:
            # Create DataFrame
            df = pd.DataFrame({
                'timestamp': pd.to_datetime(timestamps),
                'value': values
            })
            df.set_index('timestamp', inplace=True)
            df.sort_index(inplace=True)

            # Time-based features
            df['hour'] = df.index.hour
            df['day_of_week'] = df.index.dayofweek
            df['is_weekend'] = (df.index.dayofweek >= 5).astype(int)
            df['is_business_hour'] = ((df.index.hour >= 9) & (df.index.hour <= 17) &
                                     (df.index.dayofweek < 5)).astype(int)

            # Rolling statistics features
            df['rolling_mean_24h'] = df['value'].rolling(window=24, min_periods=1).mean()
            df['rolling_std_24h'] = df['value'].rolling(window=24, min_periods=1).std().fillna(0)
            df['rolling_mean_7d'] = df['value'].rolling(window=24*7, min_periods=1).mean()

            # Lag features
            df['lag_1h'] = df['value'].shift(1)
            df['lag_24h'] = df['value'].shift(24)

            # Target variable (next hour's value)
            df['target'] = df['value'].shift(-1)

            # Remove rows with NaN target
            df.dropna(subset=['target'], inplace=True)

            # Fill any remaining NaN values
            df.fillna(method='forward', inplace=True)
            df.fillna(0, inplace=True)

            return df

        except Exception as e:
            self.logger.error(f"Error preparing features: {e}")
            return pd.DataFrame()

    async def predict_baseline(
        self,
        metric_name: str,
        timestamp: str,
        context_data: Optional[Dict[str, Any]] = None
    ) -> Optional[float]:
        """Predict baseline value using trained ML model."""
        try:
            # Load model if not in memory
            if metric_name not in self.models:
                await self._load_model(metric_name)

            if metric_name not in self.models:
                return None

            # Prepare features for prediction
            dt = pd.to_datetime(timestamp)
            features = {
                'hour': dt.hour,
                'day_of_week': dt.dayofweek,
                'is_weekend': 1 if dt.dayofweek >= 5 else 0,
                'is_business_hour': 1 if (9 <= dt.hour <= 17 and dt.dayofweek < 5) else 0,
                'rolling_mean_24h': context_data.get('rolling_mean_24h', 0) if context_data else 0,
                'rolling_std_24h': context_data.get('rolling_std_24h', 0) if context_data else 0,
                'rolling_mean_7d': context_data.get('rolling_mean_7d', 0) if context_data else 0
            }

            # Create feature array
            feature_array = np.array([[features[col] for col in self.feature_columns]])

            # Scale features
            scaler = self.scalers[metric_name]
            feature_array_scaled = scaler.transform(feature_array)

            # Make prediction
            model = self.models[metric_name]
            prediction = model.predict(feature_array_scaled)[0]

            return float(prediction)

        except Exception as e:
            self.logger.error(f"Error predicting baseline for {metric_name}: {e}")
            return None

    async def _load_model(self, metric_name: str):
        """Load trained model from disk."""
        try:
            model_file = f"{self.model_path}/{metric_name}_model.pkl"
            scaler_file = f"{self.model_path}/{metric_name}_scaler.pkl"

            if os.path.exists(model_file) and os.path.exists(scaler_file):
                self.models[metric_name] = joblib.load(model_file)
                self.scalers[metric_name] = joblib.load(scaler_file)
                self.logger.info(f"Loaded ML model for {metric_name}")

        except Exception as e:
            self.logger.error(f"Error loading model for {metric_name}: {e}")


class IntelligentBaselineManager:
    """Intelligent baseline manager with ML capabilities."""

    def __init__(self, config_path: Optional[str] = None, data_path: str = "automation/data/baselines"):
        """Initialize the intelligent baseline manager."""
        self.logger = logging.getLogger(__name__)
        self.config = self._load_config(config_path)
        self.data_path = data_path

        # Initialize components
        self.seasonal_analyzer = SeasonalPatternAnalyzer()
        self.ml_predictor = MLBaselinePredictor()

        # Data storage
        self.baselines = {}
        self.historical_data = defaultdict(list)

        # Initialize database
        self._init_database()

        # Load existing baselines
        asyncio.create_task(self._load_existing_baselines())

    def _load_config(self, config_path: Optional[str]) -> Dict[str, Any]:
        """Load configuration for baseline manager."""
        default_config = {
            "baseline_defaults": {
                "baseline_type": "ml_adaptive",
                "window_size_hours": 168,  # 1 week
                "minimum_data_points": 100,
                "confidence_level": 0.95,
                "outlier_threshold": 2.0,
                "update_frequency_hours": 24
            },
            "ml_config": {
                "enabled": True,
                "min_training_samples": 200,
                "retrain_frequency_days": 7,
                "model_validation_threshold": 0.7
            },
            "seasonal_config": {
                "enabled": True,
                "seasonal_adjustment": True,
                "trend_adjustment": True,
                "business_hours": {"start": 9, "end": 17}
            },
            "adaptive_config": {
                "enabled": True,
                "adaptation_rate": 0.1,
                "volatility_threshold": 0.3,
                "trend_sensitivity": 0.05
            }
        }

        if config_path and os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    import yaml
                    user_config = yaml.safe_load(f)
                    default_config.update(user_config)
            except Exception as e:
                self.logger.warning(f"Could not load config from {config_path}: {e}")

        return default_config

    def _init_database(self):
        """Initialize SQLite database for baseline storage."""
        try:
            os.makedirs(self.data_path, exist_ok=True)
            self.db_path = os.path.join(self.data_path, "baselines.db")

            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Create baselines table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS baselines (
                    metric_name TEXT PRIMARY KEY,
                    baseline_type TEXT,
                    baseline_value REAL,
                    confidence_lower REAL,
                    confidence_upper REAL,
                    standard_deviation REAL,
                    data_points_count INTEGER,
                    last_updated TEXT,
                    valid_until TEXT,
                    status TEXT,
                    seasonal_patterns TEXT,
                    trend_coefficient REAL,
                    ml_model_accuracy REAL,
                    context_factors TEXT
                )
            """)

            # Create historical data table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS historical_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    metric_name TEXT,
                    timestamp TEXT,
                    value REAL,
                    context TEXT,
                    FOREIGN KEY (metric_name) REFERENCES baselines (metric_name)
                )
            """)

            conn.commit()
            conn.close()

        except Exception as e:
            self.logger.error(f"Error initializing database: {e}")

    async def _load_existing_baselines(self):
        """Load existing baselines from database."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("SELECT * FROM baselines")
            rows = cursor.fetchall()

            for row in rows:
                baseline = PerformanceBaseline(
                    metric_name=row[0],
                    baseline_type=BaselineType(row[1]),
                    baseline_value=row[2],
                    confidence_interval=(row[3], row[4]),
                    standard_deviation=row[5],
                    data_points_count=row[6],
                    last_updated=row[7],
                    valid_until=row[8],
                    status=BaselineStatus(row[9]),
                    seasonal_patterns=json.loads(row[10]) if row[10] else None,
                    trend_coefficient=row[11],
                    ml_model_accuracy=row[12],
                    context_factors=json.loads(row[13]) if row[13] else {}
                )

                self.baselines[baseline.metric_name] = baseline

            conn.close()
            self.logger.info(f"Loaded {len(self.baselines)} existing baselines")

        except Exception as e:
            self.logger.error(f"Error loading existing baselines: {e}")

    async def establish_baseline(
        self,
        metric_name: str,
        timestamps: List[str],
        values: List[float],
        baseline_config: Optional[BaselineConfiguration] = None,
        context_data: Optional[Dict[str, Any]] = None
    ) -> PerformanceBaseline:
        """Establish intelligent baseline for a performance metric."""
        try:
            self.logger.info(f"Establishing baseline for {metric_name}")

            if baseline_config is None:
                baseline_config = BaselineConfiguration(
                    baseline_type=BaselineType(self.config["baseline_defaults"]["baseline_type"]),
                    **self.config["baseline_defaults"]
                )

            if len(values) < baseline_config.minimum_data_points:
                return PerformanceBaseline(
                    metric_name=metric_name,
                    baseline_type=baseline_config.baseline_type,
                    baseline_value=0.0,
                    confidence_interval=(0.0, 0.0),
                    standard_deviation=0.0,
                    data_points_count=len(values),
                    last_updated=datetime.utcnow().isoformat(),
                    valid_until=(datetime.utcnow() + timedelta(hours=1)).isoformat(),
                    status=BaselineStatus.INSUFFICIENT_DATA
                )

            # Clean data (remove outliers)
            cleaned_values = await self._clean_data(values, baseline_config.outlier_threshold)

            # Analyze seasonal patterns
            seasonal_patterns = None
            if baseline_config.seasonal_adjustment:
                seasonal_patterns = await self.seasonal_analyzer.analyze_seasonal_patterns(
                    timestamps, cleaned_values, metric_name
                )

            # Calculate baseline based on type
            baseline_result = await self._calculate_baseline(
                metric_name, timestamps, cleaned_values, baseline_config, seasonal_patterns, context_data
            )

            # Store historical data
            await self._store_historical_data(metric_name, timestamps, values, context_data)

            # Save baseline to database
            await self._save_baseline(baseline_result)

            # Store in memory
            self.baselines[metric_name] = baseline_result

            self.logger.info(f"Established baseline for {metric_name}: {baseline_result.baseline_value:.2f}")
            return baseline_result

        except Exception as e:
            self.logger.error(f"Error establishing baseline for {metric_name}: {e}")
            raise

    async def _clean_data(self, values: List[float], outlier_threshold: float) -> List[float]:
        """Clean data by removing outliers using IQR method."""
        try:
            if len(values) < 10:
                return values

            # Calculate IQR
            q1 = np.percentile(values, 25)
            q3 = np.percentile(values, 75)
            iqr = q3 - q1

            # Define outlier bounds
            lower_bound = q1 - outlier_threshold * iqr
            upper_bound = q3 + outlier_threshold * iqr

            # Filter outliers
            cleaned_values = [v for v in values if lower_bound <= v <= upper_bound]

            if len(cleaned_values) < len(values) * 0.8:  # Too many outliers removed
                self.logger.warning(f"High outlier rate detected: {len(values) - len(cleaned_values)}/{len(values)} outliers")
                return values  # Return original data

            return cleaned_values

        except Exception as e:
            self.logger.error(f"Error cleaning data: {e}")
            return values

    async def _calculate_baseline(
        self,
        metric_name: str,
        timestamps: List[str],
        values: List[float],
        config: BaselineConfiguration,
        seasonal_patterns: Optional[Dict[str, Any]],
        context_data: Optional[Dict[str, Any]]
    ) -> PerformanceBaseline:
        """Calculate baseline using specified method."""
        try:
            baseline_value = 0.0
            confidence_interval = (0.0, 0.0)
            ml_accuracy = None
            trend_coefficient = None
            feature_importance = None

            if config.baseline_type == BaselineType.STATIC:
                baseline_value = np.mean(values)
                std_dev = np.std(values)
                margin = 1.96 * std_dev / np.sqrt(len(values))  # 95% CI
                confidence_interval = (baseline_value - margin, baseline_value + margin)

            elif config.baseline_type == BaselineType.ROLLING_AVERAGE:
                window_size = min(config.window_size_hours, len(values) // 4)
                rolling_avg = pd.Series(values).rolling(window=window_size, min_periods=1).mean()
                baseline_value = rolling_avg.iloc[-1]
                std_dev = np.std(rolling_avg.dropna())
                confidence_interval = (baseline_value - std_dev, baseline_value + std_dev)

            elif config.baseline_type == BaselineType.PERCENTILE:
                baseline_value = np.percentile(values, config.percentile_threshold * 100)
                # Bootstrap confidence interval for percentile
                bootstrap_percentiles = []
                for _ in range(1000):
                    bootstrap_sample = np.random.choice(values, len(values), replace=True)
                    bootstrap_percentiles.append(np.percentile(bootstrap_sample, config.percentile_threshold * 100))
                confidence_interval = (
                    np.percentile(bootstrap_percentiles, 2.5),
                    np.percentile(bootstrap_percentiles, 97.5)
                )

            elif config.baseline_type == BaselineType.ML_ADAPTIVE:
                # Train ML model
                ml_result = await self.ml_predictor.train_baseline_model(
                    metric_name, timestamps, values, context_data
                )

                if ml_result.get("success", False):
                    # Use ML prediction for current baseline
                    current_baseline = await self.ml_predictor.predict_baseline(
                        metric_name, timestamps[-1], context_data
                    )
                    baseline_value = current_baseline if current_baseline is not None else np.mean(values)
                    ml_accuracy = ml_result.get("model_accuracy", {}).get("r2_score", 0)
                    feature_importance = ml_result.get("feature_importance", {})
                else:
                    # Fallback to simple average
                    baseline_value = np.mean(values)

                # Calculate confidence interval based on prediction uncertainty
                std_dev = np.std(values)
                confidence_interval = (baseline_value - std_dev, baseline_value + std_dev)

            elif config.baseline_type == BaselineType.SEASONAL:
                # Apply seasonal adjustment
                baseline_value = await self._calculate_seasonal_baseline(
                    timestamps, values, seasonal_patterns
                )
                std_dev = np.std(values)
                confidence_interval = (baseline_value - std_dev, baseline_value + std_dev)

            elif config.baseline_type == BaselineType.TREND_ADJUSTED:
                # Apply trend adjustment
                baseline_value, trend_coefficient = await self._calculate_trend_adjusted_baseline(
                    timestamps, values
                )
                std_dev = np.std(values)
                confidence_interval = (baseline_value - std_dev, baseline_value + std_dev)

            # Calculate additional statistics
            std_dev = np.std(values)
            percentiles = {
                "p50": float(np.percentile(values, 50)),
                "p75": float(np.percentile(values, 75)),
                "p90": float(np.percentile(values, 90)),
                "p95": float(np.percentile(values, 95)),
                "p99": float(np.percentile(values, 99))
            }

            # Business hours analysis
            business_hours_baseline = await self._calculate_business_hours_baseline(
                timestamps, values, seasonal_patterns
            )

            # Create baseline object
            baseline = PerformanceBaseline(
                metric_name=metric_name,
                baseline_type=config.baseline_type,
                baseline_value=float(baseline_value),
                confidence_interval=confidence_interval,
                standard_deviation=float(std_dev),
                data_points_count=len(values),
                last_updated=datetime.utcnow().isoformat(),
                valid_until=(datetime.utcnow() + timedelta(hours=config.update_frequency_hours)).isoformat(),
                status=BaselineStatus.VALID,
                seasonal_patterns=seasonal_patterns,
                trend_coefficient=trend_coefficient,
                ml_model_accuracy=ml_accuracy,
                feature_importance=feature_importance,
                percentiles=percentiles,
                business_hours_baseline=business_hours_baseline.get("business_hours") if business_hours_baseline else None,
                off_hours_baseline=business_hours_baseline.get("off_hours") if business_hours_baseline else None,
                context_factors=context_data or {}
            )

            return baseline

        except Exception as e:
            self.logger.error(f"Error calculating baseline: {e}")
            raise

    async def _calculate_seasonal_baseline(
        self,
        timestamps: List[str],
        values: List[float],
        seasonal_patterns: Optional[Dict[str, Any]]
    ) -> float:
        """Calculate baseline with seasonal adjustment."""
        try:
            if not seasonal_patterns or not seasonal_patterns.get("patterns_detected", False):
                return np.mean(values)

            # Apply seasonal adjustment based on dominant pattern
            dominant_pattern = seasonal_patterns.get("dominant_pattern", "none")

            if dominant_pattern == "hourly":
                return await self._apply_hourly_adjustment(timestamps, values, seasonal_patterns)
            elif dominant_pattern == "daily":
                return await self._apply_daily_adjustment(timestamps, values, seasonal_patterns)
            elif dominant_pattern == "weekly":
                return await self._apply_weekly_adjustment(timestamps, values, seasonal_patterns)
            else:
                return np.mean(values)

        except Exception as e:
            self.logger.error(f"Error calculating seasonal baseline: {e}")
            return np.mean(values)

    async def _apply_hourly_adjustment(
        self,
        timestamps: List[str],
        values: List[float],
        seasonal_patterns: Dict[str, Any]
    ) -> float:
        """Apply hourly seasonal adjustment."""
        try:
            hourly_means = seasonal_patterns["hourly_patterns"]["means"]
            overall_mean = np.mean(values)

            # Weight current hour more heavily
            latest_timestamp = pd.to_datetime(timestamps[-1])
            current_hour_mean = hourly_means.get(latest_timestamp.hour, overall_mean)

            # Weighted average favoring current hour pattern
            seasonal_baseline = 0.7 * current_hour_mean + 0.3 * overall_mean
            return float(seasonal_baseline)

        except Exception as e:
            self.logger.error(f"Error applying hourly adjustment: {e}")
            return np.mean(values)

    async def _apply_daily_adjustment(
        self,
        timestamps: List[str],
        values: List[float],
        seasonal_patterns: Dict[str, Any]
    ) -> float:
        """Apply daily seasonal adjustment."""
        try:
            daily_patterns = seasonal_patterns["daily_patterns"]["daily_patterns"]
            overall_mean = np.mean(values)

            # Get current day pattern
            latest_timestamp = pd.to_datetime(timestamps[-1])
            day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
            current_day = day_names[latest_timestamp.dayofweek]

            current_day_mean = daily_patterns.get(current_day, {}).get("mean", overall_mean)

            # Weighted average
            seasonal_baseline = 0.6 * current_day_mean + 0.4 * overall_mean
            return float(seasonal_baseline)

        except Exception as e:
            self.logger.error(f"Error applying daily adjustment: {e}")
            return np.mean(values)

    async def _apply_weekly_adjustment(
        self,
        timestamps: List[str],
        values: List[float],
        seasonal_patterns: Dict[str, Any]
    ) -> float:
        """Apply weekly seasonal adjustment."""
        try:
            weekly_mean = seasonal_patterns["weekly_patterns"]["weekly_mean"]
            overall_mean = np.mean(values)

            # Weighted average favoring weekly pattern
            seasonal_baseline = 0.5 * weekly_mean + 0.5 * overall_mean
            return float(seasonal_baseline)

        except Exception as e:
            self.logger.error(f"Error applying weekly adjustment: {e}")
            return np.mean(values)

    async def _calculate_trend_adjusted_baseline(
        self,
        timestamps: List[str],
        values: List[float]
    ) -> Tuple[float, float]:
        """Calculate baseline with trend adjustment."""
        try:
            # Convert timestamps to numeric values for trend analysis
            time_numeric = [(pd.to_datetime(ts) - pd.to_datetime(timestamps[0])).total_seconds() / 3600
                           for ts in timestamps]

            # Linear regression for trend
            coefficients = np.polyfit(time_numeric, values, 1)
            trend_slope = coefficients[0]
            intercept = coefficients[1]

            # Project trend to current time
            current_time = time_numeric[-1]
            trend_adjusted_baseline = intercept + trend_slope * current_time

            return float(trend_adjusted_baseline), float(trend_slope)

        except Exception as e:
            self.logger.error(f"Error calculating trend adjusted baseline: {e}")
            return np.mean(values), 0.0

    async def _calculate_business_hours_baseline(
        self,
        timestamps: List[str],
        values: List[float],
        seasonal_patterns: Optional[Dict[str, Any]]
    ) -> Dict[str, float]:
        """Calculate separate baselines for business and off hours."""
        try:
            business_config = self.config["seasonal_config"]["business_hours"]
            business_start = business_config["start"]
            business_end = business_config["end"]

            business_values = []
            off_hours_values = []

            for timestamp, value in zip(timestamps, values):
                dt = pd.to_datetime(timestamp)
                is_business_hour = (business_start <= dt.hour <= business_end and dt.dayofweek < 5)

                if is_business_hour:
                    business_values.append(value)
                else:
                    off_hours_values.append(value)

            result = {}
            if business_values:
                result["business_hours"] = float(np.mean(business_values))
            if off_hours_values:
                result["off_hours"] = float(np.mean(off_hours_values))

            return result

        except Exception as e:
            self.logger.error(f"Error calculating business hours baseline: {e}")
            return {}

    async def _store_historical_data(
        self,
        metric_name: str,
        timestamps: List[str],
        values: List[float],
        context_data: Optional[Dict[str, Any]]
    ):
        """Store historical data for future baseline calculations."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            context_json = json.dumps(context_data) if context_data else None

            for timestamp, value in zip(timestamps, values):
                cursor.execute(
                    "INSERT OR REPLACE INTO historical_data (metric_name, timestamp, value, context) VALUES (?, ?, ?, ?)",
                    (metric_name, timestamp, value, context_json)
                )

            conn.commit()
            conn.close()

        except Exception as e:
            self.logger.error(f"Error storing historical data: {e}")

    async def _save_baseline(self, baseline: PerformanceBaseline):
        """Save baseline to database."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            seasonal_patterns_json = json.dumps(baseline.seasonal_patterns) if baseline.seasonal_patterns else None
            context_factors_json = json.dumps(baseline.context_factors) if baseline.context_factors else None

            cursor.execute("""
                INSERT OR REPLACE INTO baselines
                (metric_name, baseline_type, baseline_value, confidence_lower, confidence_upper,
                 standard_deviation, data_points_count, last_updated, valid_until, status,
                 seasonal_patterns, trend_coefficient, ml_model_accuracy, context_factors)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                baseline.metric_name,
                baseline.baseline_type.value,
                baseline.baseline_value,
                baseline.confidence_interval[0],
                baseline.confidence_interval[1],
                baseline.standard_deviation,
                baseline.data_points_count,
                baseline.last_updated,
                baseline.valid_until,
                baseline.status.value,
                seasonal_patterns_json,
                baseline.trend_coefficient,
                baseline.ml_model_accuracy,
                context_factors_json
            ))

            conn.commit()
            conn.close()

        except Exception as e:
            self.logger.error(f"Error saving baseline: {e}")

    async def update_baseline(
        self,
        metric_name: str,
        new_data_points: List[Tuple[str, float]],
        context_data: Optional[Dict[str, Any]] = None
    ) -> BaselineUpdateResult:
        """Update existing baseline with new data points."""
        try:
            if metric_name not in self.baselines:
                raise ValueError(f"No baseline exists for metric {metric_name}")

            current_baseline = self.baselines[metric_name]
            previous_value = current_baseline.baseline_value

            # Get recent historical data
            timestamps, values = await self._get_recent_data(metric_name, current_baseline.baseline_type)

            # Add new data points
            new_timestamps, new_values = zip(*new_data_points) if new_data_points else ([], [])
            all_timestamps = list(timestamps) + list(new_timestamps)
            all_values = list(values) + list(new_values)

            # Re-establish baseline with updated data
            config = BaselineConfiguration(
                baseline_type=current_baseline.baseline_type,
                **self.config["baseline_defaults"]
            )

            updated_baseline = await self.establish_baseline(
                metric_name, all_timestamps, all_values, config, context_data
            )

            # Calculate improvement score
            improvement_score = await self._calculate_improvement_score(
                current_baseline, updated_baseline, all_values
            )

            # Calculate confidence score
            confidence_score = await self._calculate_confidence_score(updated_baseline)

            # Calculate data quality score
            data_quality_score = await self._calculate_data_quality_score(all_values, all_timestamps)

            # Determine update reason
            update_reason = await self._determine_update_reason(current_baseline, updated_baseline)

            # Generate recommendations
            recommendations = await self._generate_baseline_recommendations(
                current_baseline, updated_baseline, improvement_score
            )

            return BaselineUpdateResult(
                metric_name=metric_name,
                previous_baseline=previous_value,
                new_baseline=updated_baseline.baseline_value,
                improvement_score=improvement_score,
                confidence_score=confidence_score,
                data_quality_score=data_quality_score,
                update_reason=update_reason,
                validation_results={
                    "data_points": len(all_values),
                    "time_span_hours": self._calculate_time_span(all_timestamps),
                    "outlier_percentage": await self._calculate_outlier_percentage(all_values)
                },
                recommendations=recommendations
            )

        except Exception as e:
            self.logger.error(f"Error updating baseline for {metric_name}: {e}")
            raise

    async def _get_recent_data(
        self,
        metric_name: str,
        baseline_type: BaselineType
    ) -> Tuple[List[str], List[float]]:
        """Get recent historical data for baseline update."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Determine how much historical data to include
            hours_back = self.config["baseline_defaults"]["window_size_hours"]

            cutoff_time = datetime.utcnow() - timedelta(hours=hours_back)

            cursor.execute("""
                SELECT timestamp, value FROM historical_data
                WHERE metric_name = ? AND timestamp >= ?
                ORDER BY timestamp
            """, (metric_name, cutoff_time.isoformat()))

            rows = cursor.fetchall()
            conn.close()

            if rows:
                timestamps, values = zip(*rows)
                return list(timestamps), list(values)
            else:
                return [], []

        except Exception as e:
            self.logger.error(f"Error getting recent data: {e}")
            return [], []

    def _calculate_time_span(self, timestamps: List[str]) -> float:
        """Calculate time span of data in hours."""
        try:
            if len(timestamps) < 2:
                return 0.0

            start_time = pd.to_datetime(timestamps[0])
            end_time = pd.to_datetime(timestamps[-1])
            time_span = (end_time - start_time).total_seconds() / 3600

            return float(time_span)

        except Exception:
            return 0.0

    async def _calculate_improvement_score(
        self,
        old_baseline: PerformanceBaseline,
        new_baseline: PerformanceBaseline,
        data_values: List[float]
    ) -> float:
        """Calculate improvement score for baseline update."""
        try:
            # Compare accuracy of old vs new baseline
            old_accuracy = old_baseline.ml_model_accuracy or 0.5
            new_accuracy = new_baseline.ml_model_accuracy or 0.5

            # Compare data quality
            old_data_points = old_baseline.data_points_count
            new_data_points = new_baseline.data_points_count

            # Calculate composite improvement score
            accuracy_improvement = (new_accuracy - old_accuracy) / max(old_accuracy, 0.1)
            data_improvement = (new_data_points - old_data_points) / max(old_data_points, 1)

            # Normalize to 0-1 scale
            improvement_score = max(0.0, min(1.0, 0.5 + 0.3 * accuracy_improvement + 0.2 * data_improvement))

            return float(improvement_score)

        except Exception as e:
            self.logger.error(f"Error calculating improvement score: {e}")
            return 0.5

    async def _calculate_confidence_score(self, baseline: PerformanceBaseline) -> float:
        """Calculate confidence score for baseline."""
        try:
            # Factors affecting confidence
            data_points_score = min(1.0, baseline.data_points_count / 1000)
            ml_accuracy_score = baseline.ml_model_accuracy or 0.5
            ci_width = baseline.confidence_interval[1] - baseline.confidence_interval[0]
            ci_score = max(0.0, 1.0 - ci_width / baseline.baseline_value) if baseline.baseline_value > 0 else 0.5

            # Weighted average
            confidence_score = 0.4 * data_points_score + 0.4 * ml_accuracy_score + 0.2 * ci_score

            return float(confidence_score)

        except Exception as e:
            self.logger.error(f"Error calculating confidence score: {e}")
            return 0.5

    async def _calculate_data_quality_score(
        self,
        values: List[float],
        timestamps: List[str]
    ) -> float:
        """Calculate data quality score."""
        try:
            if not values:
                return 0.0

            quality_factors = []

            # Completeness score (no missing values in time series)
            time_gaps = await self._calculate_time_gaps(timestamps)
            completeness_score = max(0.0, 1.0 - time_gaps / len(timestamps))
            quality_factors.append(completeness_score)

            # Consistency score (low variance in consecutive values)
            if len(values) > 1:
                consecutive_diffs = [abs(values[i] - values[i-1]) for i in range(1, len(values))]
                consistency_score = max(0.0, 1.0 - np.std(consecutive_diffs) / np.mean(values))
                quality_factors.append(consistency_score)

            # Outlier score (few outliers)
            outlier_count = await self._count_outliers(values)
            outlier_score = max(0.0, 1.0 - outlier_count / len(values))
            quality_factors.append(outlier_score)

            return float(np.mean(quality_factors))

        except Exception as e:
            self.logger.error(f"Error calculating data quality score: {e}")
            return 0.5

    async def _calculate_time_gaps(self, timestamps: List[str]) -> int:
        """Calculate number of significant time gaps in data."""
        try:
            if len(timestamps) < 2:
                return 0

            gaps = 0
            expected_interval = 3600  # 1 hour in seconds

            for i in range(1, len(timestamps)):
                current_time = pd.to_datetime(timestamps[i])
                previous_time = pd.to_datetime(timestamps[i-1])
                actual_interval = (current_time - previous_time).total_seconds()

                if actual_interval > expected_interval * 2:  # More than double expected
                    gaps += 1

            return gaps

        except Exception:
            return 0

    async def _count_outliers(self, values: List[float]) -> int:
        """Count outliers using IQR method."""
        try:
            if len(values) < 4:
                return 0

            q1 = np.percentile(values, 25)
            q3 = np.percentile(values, 75)
            iqr = q3 - q1

            lower_bound = q1 - 1.5 * iqr
            upper_bound = q3 + 1.5 * iqr

            outliers = sum(1 for v in values if v < lower_bound or v > upper_bound)
            return outliers

        except Exception:
            return 0

    async def _calculate_outlier_percentage(self, values: List[float]) -> float:
        """Calculate percentage of outliers in data."""
        try:
            if not values:
                return 0.0

            outlier_count = await self._count_outliers(values)
            return (outlier_count / len(values)) * 100

        except Exception:
            return 0.0

    async def _determine_update_reason(
        self,
        old_baseline: PerformanceBaseline,
        new_baseline: PerformanceBaseline
    ) -> str:
        """Determine reason for baseline update."""
        try:
            # Check if baseline is outdated
            if old_baseline.status == BaselineStatus.OUTDATED:
                return "scheduled_update"

            # Check for significant change
            change_percent = abs(new_baseline.baseline_value - old_baseline.baseline_value) / old_baseline.baseline_value * 100
            if change_percent > 20:
                return "significant_change_detected"

            # Check for improved accuracy
            old_accuracy = old_baseline.ml_model_accuracy or 0.5
            new_accuracy = new_baseline.ml_model_accuracy or 0.5
            if new_accuracy > old_accuracy + 0.1:
                return "improved_accuracy"

            # Check for more data
            if new_baseline.data_points_count > old_baseline.data_points_count * 1.5:
                return "increased_data_availability"

            return "routine_update"

        except Exception:
            return "unknown"

    async def _generate_baseline_recommendations(
        self,
        old_baseline: PerformanceBaseline,
        new_baseline: PerformanceBaseline,
        improvement_score: float
    ) -> List[str]:
        """Generate recommendations based on baseline update."""
        recommendations = []

        try:
            # Accuracy-based recommendations
            if new_baseline.ml_model_accuracy and new_baseline.ml_model_accuracy < 0.7:
                recommendations.append("Consider collecting more training data to improve ML model accuracy")

            # Change-based recommendations
            change_percent = abs(new_baseline.baseline_value - old_baseline.baseline_value) / old_baseline.baseline_value * 100
            if change_percent > 30:
                recommendations.append(f"Significant baseline change detected ({change_percent:.1f}%) - investigate root cause")

            # Data quality recommendations
            if new_baseline.data_points_count < 500:
                recommendations.append("Increase data collection frequency for more reliable baselines")

            # Confidence recommendations
            ci_width = new_baseline.confidence_interval[1] - new_baseline.confidence_interval[0]
            if ci_width > new_baseline.baseline_value * 0.5:
                recommendations.append("High uncertainty in baseline - consider additional data collection")

            # Improvement recommendations
            if improvement_score < 0.3:
                recommendations.append("Baseline update shows limited improvement - review data quality and model parameters")

            # Seasonal recommendations
            if new_baseline.seasonal_patterns and new_baseline.seasonal_patterns.get("seasonal_strength", 0) > 0.5:
                recommendations.append("Strong seasonal patterns detected - enable seasonal adjustment for better accuracy")

        except Exception as e:
            self.logger.error(f"Error generating recommendations: {e}")

        return recommendations

    async def get_baseline(self, metric_name: str) -> Optional[PerformanceBaseline]:
        """Get current baseline for a metric."""
        return self.baselines.get(metric_name)

    async def check_baseline_validity(self, metric_name: str) -> BaselineStatus:
        """Check if baseline is still valid."""
        try:
            baseline = self.baselines.get(metric_name)
            if not baseline:
                return BaselineStatus.INVALID

            # Check expiration
            valid_until = datetime.fromisoformat(baseline.valid_until.replace('Z', '+00:00').replace('+00:00', ''))
            if datetime.utcnow() > valid_until:
                baseline.status = BaselineStatus.OUTDATED
                return BaselineStatus.OUTDATED

            return baseline.status

        except Exception as e:
            self.logger.error(f"Error checking baseline validity: {e}")
            return BaselineStatus.INVALID

    async def get_baseline_summary(self) -> Dict[str, Any]:
        """Get summary of all baselines."""
        try:
            summary = {
                "total_baselines": len(self.baselines),
                "baselines_by_type": defaultdict(int),
                "baselines_by_status": defaultdict(int),
                "ml_enabled_baselines": 0,
                "seasonal_adjusted_baselines": 0,
                "avg_confidence": 0.0,
                "recent_updates": 0
            }

            confidence_scores = []
            recent_cutoff = datetime.utcnow() - timedelta(hours=24)

            for baseline in self.baselines.values():
                # Count by type
                summary["baselines_by_type"][baseline.baseline_type.value] += 1

                # Count by status
                summary["baselines_by_status"][baseline.status.value] += 1

                # ML enabled
                if baseline.ml_model_accuracy is not None:
                    summary["ml_enabled_baselines"] += 1

                # Seasonal adjusted
                if baseline.seasonal_patterns:
                    summary["seasonal_adjusted_baselines"] += 1

                # Confidence scores
                ci_width = baseline.confidence_interval[1] - baseline.confidence_interval[0]
                confidence = max(0.0, 1.0 - ci_width / baseline.baseline_value) if baseline.baseline_value > 0 else 0.5
                confidence_scores.append(confidence)

                # Recent updates
                last_updated = datetime.fromisoformat(baseline.last_updated.replace('Z', '+00:00').replace('+00:00', ''))
                if last_updated > recent_cutoff:
                    summary["recent_updates"] += 1

            summary["avg_confidence"] = float(np.mean(confidence_scores)) if confidence_scores else 0.0
            summary["baselines_by_type"] = dict(summary["baselines_by_type"])
            summary["baselines_by_status"] = dict(summary["baselines_by_status"])

            return summary

        except Exception as e:
            self.logger.error(f"Error getting baseline summary: {e}")
            return {"error": str(e)}