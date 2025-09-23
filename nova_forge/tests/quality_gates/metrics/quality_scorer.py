"""
Advanced Quality Scoring System for Nova Forge Phase 3.

This module provides comprehensive quality scoring with configurable metrics,
weighted scoring, trend analysis, and intelligent quality assessment
across multiple dimensions of software quality.
"""

import asyncio
import json
import logging
import statistics
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import numpy as np
from scipy import stats

from pydantic import BaseModel


class QualityDimension(Enum):
    """Quality assessment dimensions."""
    RELIABILITY = "reliability"
    MAINTAINABILITY = "maintainability"
    SECURITY = "security"
    PERFORMANCE = "performance"
    COVERAGE = "coverage"
    COMPLEXITY = "complexity"
    DUPLICATION = "duplication"
    DOCUMENTATION = "documentation"
    TESTING = "testing"
    COMPLIANCE = "compliance"


class MetricType(Enum):
    """Types of quality metrics."""
    PERCENTAGE = "percentage"
    COUNT = "count"
    RATIO = "ratio"
    SCORE = "score"
    DURATION = "duration"
    SIZE = "size"
    BOOLEAN = "boolean"


class ScoringMethod(Enum):
    """Scoring calculation methods."""
    LINEAR = "linear"
    LOGARITHMIC = "logarithmic"
    THRESHOLD = "threshold"
    INVERSE = "inverse"
    CUSTOM = "custom"


@dataclass
class QualityMetric:
    """Individual quality metric definition."""
    name: str
    dimension: QualityDimension
    metric_type: MetricType
    scoring_method: ScoringMethod
    weight: float = 1.0
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    target_value: Optional[float] = None
    threshold_values: Optional[Dict[str, float]] = None
    description: str = ""
    enabled: bool = True

    def __post_init__(self):
        if self.threshold_values is None:
            self.threshold_values = {}


@dataclass
class MetricScore:
    """Score for an individual metric."""
    metric: QualityMetric
    raw_value: Any
    normalized_score: float
    weighted_score: float
    grade: str
    status: str
    message: str
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now(timezone.utc)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'metric_name': self.metric.name,
            'dimension': self.metric.dimension.value,
            'raw_value': self.raw_value,
            'normalized_score': self.normalized_score,
            'weighted_score': self.weighted_score,
            'grade': self.grade,
            'status': self.status,
            'message': self.message,
            'timestamp': self.timestamp.isoformat()
        }


@dataclass
class DimensionScore:
    """Score for a quality dimension."""
    dimension: QualityDimension
    metric_scores: List[MetricScore]
    dimension_score: float
    weighted_score: float
    grade: str
    status: str
    improvement_areas: List[str]

    @property
    def metric_count(self) -> int:
        """Number of metrics in this dimension."""
        return len(self.metric_scores)

    @property
    def passing_metrics(self) -> int:
        """Number of passing metrics."""
        return len([m for m in self.metric_scores if m.status == 'passed'])

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'dimension': self.dimension.value,
            'dimension_score': self.dimension_score,
            'weighted_score': self.weighted_score,
            'grade': self.grade,
            'status': self.status,
            'metric_count': self.metric_count,
            'passing_metrics': self.passing_metrics,
            'improvement_areas': self.improvement_areas,
            'metric_scores': [m.to_dict() for m in self.metric_scores]
        }


@dataclass
class QualityAssessment:
    """Complete quality assessment result."""
    assessment_id: str
    timestamp: datetime
    overall_score: float
    overall_grade: str
    dimension_scores: List[DimensionScore]
    trend_analysis: Optional[Dict[str, Any]] = None
    recommendations: List[str] = None
    quality_gates_passed: bool = True
    assessment_metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.recommendations is None:
            self.recommendations = []
        if self.assessment_metadata is None:
            self.assessment_metadata = {}

    @property
    def total_metrics(self) -> int:
        """Total number of metrics assessed."""
        return sum(dim.metric_count for dim in self.dimension_scores)

    @property
    def passing_metrics(self) -> int:
        """Total number of passing metrics."""
        return sum(dim.passing_metrics for dim in self.dimension_scores)

    @property
    def success_rate(self) -> float:
        """Percentage of metrics passing."""
        return (self.passing_metrics / self.total_metrics) * 100 if self.total_metrics > 0 else 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'assessment_id': self.assessment_id,
            'timestamp': self.timestamp.isoformat(),
            'overall_score': self.overall_score,
            'overall_grade': self.overall_grade,
            'total_metrics': self.total_metrics,
            'passing_metrics': self.passing_metrics,
            'success_rate': self.success_rate,
            'quality_gates_passed': self.quality_gates_passed,
            'trend_analysis': self.trend_analysis,
            'recommendations': self.recommendations,
            'assessment_metadata': self.assessment_metadata,
            'dimension_scores': [d.to_dict() for d in self.dimension_scores]
        }


class QualityScorer:
    """
    Advanced quality scoring system for comprehensive quality assessment.

    Provides configurable quality metrics, intelligent scoring algorithms,
    trend analysis, and actionable quality insights.
    """

    def __init__(self, work_dir: Path = Path("quality_scoring")):
        """
        Initialize quality scorer.

        Args:
            work_dir: Working directory for scoring artifacts
        """
        self.work_dir = work_dir
        self.work_dir.mkdir(exist_ok=True, parents=True)

        # Configuration
        self.metrics: Dict[str, QualityMetric] = {}
        self.dimension_weights: Dict[QualityDimension, float] = {}

        # Assessment history
        self.assessment_history: List[QualityAssessment] = []

        # Custom scoring functions
        self.custom_scorers: Dict[str, Callable[[Any, QualityMetric], float]] = {}

        # Setup logging
        self._setup_logging()

        # Load configuration
        self._load_configuration()

    def _setup_logging(self):
        """Setup quality scorer logging."""
        log_dir = self.work_dir / "logs"
        log_dir.mkdir(exist_ok=True)

        self.logger = logging.getLogger(f"quality_scorer.{id(self)}")

        if not self.logger.handlers:
            handler = logging.FileHandler(log_dir / "quality_scoring.log")
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    def _load_configuration(self):
        """Load quality scoring configuration."""
        config_file = self.work_dir / "scoring_config.json"

        if config_file.exists():
            try:
                with open(config_file, 'r') as f:
                    config = json.load(f)

                # Load metrics
                for metric_name, metric_config in config.get('metrics', {}).items():
                    metric = QualityMetric(
                        name=metric_name,
                        dimension=QualityDimension(metric_config['dimension']),
                        metric_type=MetricType(metric_config['metric_type']),
                        scoring_method=ScoringMethod(metric_config['scoring_method']),
                        weight=metric_config.get('weight', 1.0),
                        min_value=metric_config.get('min_value'),
                        max_value=metric_config.get('max_value'),
                        target_value=metric_config.get('target_value'),
                        threshold_values=metric_config.get('threshold_values', {}),
                        description=metric_config.get('description', ''),
                        enabled=metric_config.get('enabled', True)
                    )
                    self.metrics[metric_name] = metric

                # Load dimension weights
                for dimension_name, weight in config.get('dimension_weights', {}).items():
                    self.dimension_weights[QualityDimension(dimension_name)] = weight

                self.logger.info(f"Loaded {len(self.metrics)} quality metrics")

            except Exception as e:
                self.logger.error(f"Failed to load configuration: {str(e)}")
                self._load_default_configuration()
        else:
            self._load_default_configuration()

        # Load assessment history
        history_file = self.work_dir / "assessment_history.json"
        if history_file.exists():
            try:
                with open(history_file, 'r') as f:
                    history_data = json.load(f)

                # Convert back to QualityAssessment objects (simplified)
                self.assessment_history = history_data

                self.logger.info(f"Loaded {len(self.assessment_history)} historical assessments")

            except Exception as e:
                self.logger.error(f"Failed to load assessment history: {str(e)}")

    def _load_default_configuration(self):
        """Load default quality scoring configuration."""
        # Define default metrics
        self.metrics = {
            # Coverage metrics
            'line_coverage': QualityMetric(
                name='line_coverage',
                dimension=QualityDimension.COVERAGE,
                metric_type=MetricType.PERCENTAGE,
                scoring_method=ScoringMethod.LINEAR,
                weight=2.0,
                min_value=0.0,
                max_value=100.0,
                target_value=85.0,
                threshold_values={'excellent': 90.0, 'good': 80.0, 'fair': 70.0},
                description='Line coverage percentage'
            ),

            'branch_coverage': QualityMetric(
                name='branch_coverage',
                dimension=QualityDimension.COVERAGE,
                metric_type=MetricType.PERCENTAGE,
                scoring_method=ScoringMethod.LINEAR,
                weight=1.8,
                min_value=0.0,
                max_value=100.0,
                target_value=80.0,
                threshold_values={'excellent': 85.0, 'good': 75.0, 'fair': 65.0},
                description='Branch coverage percentage'
            ),

            # Security metrics
            'critical_vulnerabilities': QualityMetric(
                name='critical_vulnerabilities',
                dimension=QualityDimension.SECURITY,
                metric_type=MetricType.COUNT,
                scoring_method=ScoringMethod.INVERSE,
                weight=3.0,
                min_value=0.0,
                max_value=10.0,
                target_value=0.0,
                threshold_values={'excellent': 0.0, 'good': 1.0, 'fair': 2.0},
                description='Number of critical security vulnerabilities'
            ),

            'high_vulnerabilities': QualityMetric(
                name='high_vulnerabilities',
                dimension=QualityDimension.SECURITY,
                metric_type=MetricType.COUNT,
                scoring_method=ScoringMethod.INVERSE,
                weight=2.0,
                min_value=0.0,
                max_value=20.0,
                target_value=0.0,
                threshold_values={'excellent': 0.0, 'good': 2.0, 'fair': 5.0},
                description='Number of high security vulnerabilities'
            ),

            # Performance metrics
            'response_time': QualityMetric(
                name='response_time',
                dimension=QualityDimension.PERFORMANCE,
                metric_type=MetricType.DURATION,
                scoring_method=ScoringMethod.INVERSE,
                weight=2.5,
                min_value=0.0,
                max_value=5000.0,
                target_value=500.0,
                threshold_values={'excellent': 500.0, 'good': 1000.0, 'fair': 2000.0},
                description='Average response time in milliseconds'
            ),

            'error_rate': QualityMetric(
                name='error_rate',
                dimension=QualityDimension.PERFORMANCE,
                metric_type=MetricType.PERCENTAGE,
                scoring_method=ScoringMethod.INVERSE,
                weight=2.5,
                min_value=0.0,
                max_value=10.0,
                target_value=1.0,
                threshold_values={'excellent': 1.0, 'good': 2.0, 'fair': 5.0},
                description='Error rate percentage'
            ),

            # Code quality metrics
            'cyclomatic_complexity': QualityMetric(
                name='cyclomatic_complexity',
                dimension=QualityDimension.COMPLEXITY,
                metric_type=MetricType.SCORE,
                scoring_method=ScoringMethod.INVERSE,
                weight=1.5,
                min_value=1.0,
                max_value=50.0,
                target_value=10.0,
                threshold_values={'excellent': 10.0, 'good': 15.0, 'fair': 20.0},
                description='Average cyclomatic complexity'
            ),

            'code_duplication': QualityMetric(
                name='code_duplication',
                dimension=QualityDimension.DUPLICATION,
                metric_type=MetricType.PERCENTAGE,
                scoring_method=ScoringMethod.INVERSE,
                weight=1.5,
                min_value=0.0,
                max_value=20.0,
                target_value=3.0,
                threshold_values={'excellent': 3.0, 'good': 5.0, 'fair': 10.0},
                description='Code duplication percentage'
            ),

            # Testing metrics
            'test_success_rate': QualityMetric(
                name='test_success_rate',
                dimension=QualityDimension.TESTING,
                metric_type=MetricType.PERCENTAGE,
                scoring_method=ScoringMethod.LINEAR,
                weight=2.0,
                min_value=0.0,
                max_value=100.0,
                target_value=98.0,
                threshold_values={'excellent': 98.0, 'good': 95.0, 'fair': 90.0},
                description='Test success rate percentage'
            ),

            'test_coverage': QualityMetric(
                name='test_coverage',
                dimension=QualityDimension.TESTING,
                metric_type=MetricType.PERCENTAGE,
                scoring_method=ScoringMethod.LINEAR,
                weight=1.8,
                min_value=0.0,
                max_value=100.0,
                target_value=85.0,
                threshold_values={'excellent': 90.0, 'good': 80.0, 'fair': 70.0},
                description='Test coverage percentage'
            ),

            # Documentation metrics
            'documentation_coverage': QualityMetric(
                name='documentation_coverage',
                dimension=QualityDimension.DOCUMENTATION,
                metric_type=MetricType.PERCENTAGE,
                scoring_method=ScoringMethod.LINEAR,
                weight=1.0,
                min_value=0.0,
                max_value=100.0,
                target_value=80.0,
                threshold_values={'excellent': 85.0, 'good': 75.0, 'fair': 60.0},
                description='Documentation coverage percentage'
            )
        }

        # Define default dimension weights
        self.dimension_weights = {
            QualityDimension.SECURITY: 3.0,
            QualityDimension.RELIABILITY: 2.8,
            QualityDimension.PERFORMANCE: 2.5,
            QualityDimension.COVERAGE: 2.0,
            QualityDimension.TESTING: 2.0,
            QualityDimension.MAINTAINABILITY: 1.8,
            QualityDimension.COMPLEXITY: 1.5,
            QualityDimension.DUPLICATION: 1.2,
            QualityDimension.DOCUMENTATION: 1.0,
            QualityDimension.COMPLIANCE: 1.5
        }

    def add_metric(self, metric: QualityMetric):
        """Add a quality metric."""
        self.metrics[metric.name] = metric
        self.logger.info(f"Added quality metric: {metric.name}")

    def add_custom_scorer(self, metric_name: str, scorer_func: Callable[[Any, QualityMetric], float]):
        """Add custom scoring function for a metric."""
        self.custom_scorers[metric_name] = scorer_func
        self.logger.info(f"Added custom scorer for metric: {metric_name}")

    def set_dimension_weight(self, dimension: QualityDimension, weight: float):
        """Set weight for a quality dimension."""
        self.dimension_weights[dimension] = weight
        self.logger.info(f"Set dimension weight: {dimension.value} = {weight}")

    async def calculate_metric_score(self, metric_name: str, raw_value: Any) -> MetricScore:
        """
        Calculate score for an individual metric.

        Args:
            metric_name: Name of the metric
            raw_value: Raw metric value

        Returns:
            Metric score
        """
        metric = self.metrics.get(metric_name)
        if not metric:
            raise ValueError(f"Metric '{metric_name}' not found")

        if not metric.enabled:
            return MetricScore(
                metric=metric,
                raw_value=raw_value,
                normalized_score=0.0,
                weighted_score=0.0,
                grade='N/A',
                status='disabled',
                message=f"Metric {metric_name} is disabled"
            )

        # Calculate normalized score (0-100)
        if metric_name in self.custom_scorers:
            normalized_score = self.custom_scorers[metric_name](raw_value, metric)
        else:
            normalized_score = self._calculate_normalized_score(raw_value, metric)

        # Ensure score is within bounds
        normalized_score = max(0.0, min(100.0, normalized_score))

        # Calculate weighted score
        weighted_score = normalized_score * metric.weight

        # Determine grade and status
        grade = self._calculate_grade(normalized_score, metric.threshold_values)
        status = self._determine_status(normalized_score, metric)

        # Generate message
        message = self._generate_metric_message(metric, raw_value, normalized_score, grade)

        return MetricScore(
            metric=metric,
            raw_value=raw_value,
            normalized_score=normalized_score,
            weighted_score=weighted_score,
            grade=grade,
            status=status,
            message=message
        )

    def _calculate_normalized_score(self, raw_value: Any, metric: QualityMetric) -> float:
        """Calculate normalized score (0-100) for a metric."""
        if raw_value is None:
            return 0.0

        try:
            value = float(raw_value)
        except (ValueError, TypeError):
            return 0.0

        if metric.scoring_method == ScoringMethod.LINEAR:
            return self._linear_scoring(value, metric)
        elif metric.scoring_method == ScoringMethod.LOGARITHMIC:
            return self._logarithmic_scoring(value, metric)
        elif metric.scoring_method == ScoringMethod.THRESHOLD:
            return self._threshold_scoring(value, metric)
        elif metric.scoring_method == ScoringMethod.INVERSE:
            return self._inverse_scoring(value, metric)
        else:
            return 50.0  # Default fallback

    def _linear_scoring(self, value: float, metric: QualityMetric) -> float:
        """Linear scoring calculation."""
        if metric.min_value is not None and metric.max_value is not None:
            # Normalize to 0-100 range
            if metric.max_value == metric.min_value:
                return 100.0 if value == metric.target_value else 0.0

            normalized = (value - metric.min_value) / (metric.max_value - metric.min_value)
            return max(0.0, min(100.0, normalized * 100.0))

        # Use target value as reference
        if metric.target_value is not None:
            if value >= metric.target_value:
                return 100.0
            else:
                return (value / metric.target_value) * 100.0

        return 50.0

    def _logarithmic_scoring(self, value: float, metric: QualityMetric) -> float:
        """Logarithmic scoring calculation."""
        if value <= 0:
            return 0.0

        if metric.target_value and metric.target_value > 0:
            # Use logarithmic scale relative to target
            log_value = np.log(value)
            log_target = np.log(metric.target_value)

            if log_target != 0:
                ratio = log_value / log_target
                return max(0.0, min(100.0, ratio * 100.0))

        return 50.0

    def _threshold_scoring(self, value: float, metric: QualityMetric) -> float:
        """Threshold-based scoring calculation."""
        thresholds = metric.threshold_values

        if 'excellent' in thresholds and value >= thresholds['excellent']:
            return 100.0
        elif 'good' in thresholds and value >= thresholds['good']:
            return 80.0
        elif 'fair' in thresholds and value >= thresholds['fair']:
            return 60.0
        else:
            return 30.0

    def _inverse_scoring(self, value: float, metric: QualityMetric) -> float:
        """Inverse scoring calculation (lower values = higher scores)."""
        if metric.target_value is not None:
            if value <= metric.target_value:
                return 100.0
            elif metric.max_value is not None:
                # Scale inversely from target to max
                range_remaining = metric.max_value - metric.target_value
                if range_remaining > 0:
                    excess = value - metric.target_value
                    penalty_ratio = min(1.0, excess / range_remaining)
                    return max(0.0, 100.0 - (penalty_ratio * 100.0))

        # Simple inverse relationship
        if metric.max_value is not None and metric.max_value > 0:
            ratio = value / metric.max_value
            return max(0.0, 100.0 - (ratio * 100.0))

        return 50.0

    def _calculate_grade(self, score: float, thresholds: Dict[str, float]) -> str:
        """Calculate letter grade based on score and thresholds."""
        if score >= 90.0:
            return 'A'
        elif score >= 80.0:
            return 'B'
        elif score >= 70.0:
            return 'C'
        elif score >= 60.0:
            return 'D'
        else:
            return 'F'

    def _determine_status(self, score: float, metric: QualityMetric) -> str:
        """Determine status based on score."""
        if score >= 80.0:
            return 'passed'
        elif score >= 60.0:
            return 'warning'
        else:
            return 'failed'

    def _generate_metric_message(self, metric: QualityMetric, raw_value: Any,
                                score: float, grade: str) -> str:
        """Generate descriptive message for metric score."""
        return (f"{metric.name}: {grade} grade (score: {score:.1f}) - "
                f"actual value: {raw_value}, target: {metric.target_value}")

    async def calculate_dimension_score(self, dimension: QualityDimension,
                                      metric_scores: List[MetricScore]) -> DimensionScore:
        """
        Calculate score for a quality dimension.

        Args:
            dimension: Quality dimension
            metric_scores: Metric scores in this dimension

        Returns:
            Dimension score
        """
        if not metric_scores:
            return DimensionScore(
                dimension=dimension,
                metric_scores=[],
                dimension_score=0.0,
                weighted_score=0.0,
                grade='N/A',
                status='no_data',
                improvement_areas=[]
            )

        # Calculate weighted average
        total_weight = sum(score.metric.weight for score in metric_scores)
        if total_weight > 0:
            dimension_score = sum(score.weighted_score for score in metric_scores) / total_weight
        else:
            dimension_score = 0.0

        # Apply dimension weight
        dimension_weight = self.dimension_weights.get(dimension, 1.0)
        weighted_score = dimension_score * dimension_weight

        # Determine grade and status
        grade = self._calculate_grade(dimension_score, {})
        status = self._determine_dimension_status(metric_scores)

        # Identify improvement areas
        improvement_areas = self._identify_improvement_areas(metric_scores)

        return DimensionScore(
            dimension=dimension,
            metric_scores=metric_scores,
            dimension_score=dimension_score,
            weighted_score=weighted_score,
            grade=grade,
            status=status,
            improvement_areas=improvement_areas
        )

    def _determine_dimension_status(self, metric_scores: List[MetricScore]) -> str:
        """Determine overall status for a dimension."""
        failed_metrics = [m for m in metric_scores if m.status == 'failed']
        warning_metrics = [m for m in metric_scores if m.status == 'warning']

        if failed_metrics:
            return 'failed'
        elif warning_metrics:
            return 'warning'
        else:
            return 'passed'

    def _identify_improvement_areas(self, metric_scores: List[MetricScore]) -> List[str]:
        """Identify areas for improvement within a dimension."""
        improvement_areas = []

        for score in metric_scores:
            if score.status in ['failed', 'warning']:
                improvement_areas.append(
                    f"Improve {score.metric.name} (current: {score.normalized_score:.1f})"
                )

        return improvement_areas

    async def assess_quality(self, metrics_data: Dict[str, Any],
                           assessment_id: Optional[str] = None) -> QualityAssessment:
        """
        Perform comprehensive quality assessment.

        Args:
            metrics_data: Raw metrics data
            assessment_id: Optional assessment identifier

        Returns:
            Complete quality assessment
        """
        if assessment_id is None:
            assessment_id = f"assessment_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        self.logger.info(f"Starting quality assessment: {assessment_id}")

        start_time = datetime.now()

        # Calculate metric scores
        all_metric_scores = []
        for metric_name in self.metrics.keys():
            if metric_name in metrics_data:
                raw_value = metrics_data[metric_name]
                metric_score = await self.calculate_metric_score(metric_name, raw_value)
                all_metric_scores.append(metric_score)

        # Group by dimension
        dimension_metric_scores = {}
        for score in all_metric_scores:
            dimension = score.metric.dimension
            if dimension not in dimension_metric_scores:
                dimension_metric_scores[dimension] = []
            dimension_metric_scores[dimension].append(score)

        # Calculate dimension scores
        dimension_scores = []
        for dimension, metric_scores in dimension_metric_scores.items():
            dimension_score = await self.calculate_dimension_score(dimension, metric_scores)
            dimension_scores.append(dimension_score)

        # Calculate overall score
        total_weight = sum(
            self.dimension_weights.get(dim_score.dimension, 1.0)
            for dim_score in dimension_scores
        )

        if total_weight > 0:
            overall_score = sum(dim_score.weighted_score for dim_score in dimension_scores) / total_weight
        else:
            overall_score = 0.0

        # Determine overall grade
        overall_grade = self._calculate_grade(overall_score, {})

        # Perform trend analysis
        trend_analysis = await self._analyze_quality_trends(overall_score, dimension_scores)

        # Generate recommendations
        recommendations = self._generate_quality_recommendations(dimension_scores)

        # Check quality gates
        quality_gates_passed = self._check_quality_gates(dimension_scores)

        # Create assessment
        assessment = QualityAssessment(
            assessment_id=assessment_id,
            timestamp=datetime.now(timezone.utc),
            overall_score=overall_score,
            overall_grade=overall_grade,
            dimension_scores=dimension_scores,
            trend_analysis=trend_analysis,
            recommendations=recommendations,
            quality_gates_passed=quality_gates_passed,
            assessment_metadata={
                'execution_time_seconds': (datetime.now() - start_time).total_seconds(),
                'metrics_processed': len(all_metric_scores),
                'dimensions_evaluated': len(dimension_scores)
            }
        )

        # Store assessment
        self.assessment_history.append(assessment.to_dict())
        await self._save_assessment(assessment)

        self.logger.info(f"Quality assessment completed: {assessment_id} - "
                        f"Score: {overall_score:.1f}, Grade: {overall_grade}")

        return assessment

    async def _analyze_quality_trends(self, current_score: float,
                                    current_dimensions: List[DimensionScore]) -> Dict[str, Any]:
        """Analyze quality trends over time."""
        if len(self.assessment_history) < 2:
            return {'error': 'Insufficient historical data for trend analysis'}

        # Get recent assessments for comparison
        recent_assessments = self.assessment_history[-5:]  # Last 5 assessments

        # Overall score trend
        recent_scores = [assessment.get('overall_score', 0) for assessment in recent_assessments]
        if len(recent_scores) >= 2:
            score_trend = recent_scores[-1] - recent_scores[0]
            trend_direction = 'improving' if score_trend > 1 else 'declining' if score_trend < -1 else 'stable'
        else:
            score_trend = 0
            trend_direction = 'stable'

        # Dimension trends
        dimension_trends = {}
        for dimension_score in current_dimensions:
            dimension_name = dimension_score.dimension.value
            dimension_history = []

            for assessment in recent_assessments:
                for dim_score in assessment.get('dimension_scores', []):
                    if dim_score.get('dimension') == dimension_name:
                        dimension_history.append(dim_score.get('dimension_score', 0))
                        break

            if len(dimension_history) >= 2:
                dim_trend = dimension_history[-1] - dimension_history[0]
                dim_direction = 'improving' if dim_trend > 1 else 'declining' if dim_trend < -1 else 'stable'
            else:
                dim_trend = 0
                dim_direction = 'stable'

            dimension_trends[dimension_name] = {
                'trend': dim_trend,
                'direction': dim_direction,
                'current_score': dimension_score.dimension_score
            }

        return {
            'overall_trend': {
                'score_change': score_trend,
                'direction': trend_direction,
                'current_score': current_score
            },
            'dimension_trends': dimension_trends,
            'data_points': len(recent_assessments)
        }

    def _generate_quality_recommendations(self, dimension_scores: List[DimensionScore]) -> List[str]:
        """Generate actionable quality improvement recommendations."""
        recommendations = []

        # Sort dimensions by score (lowest first for priority)
        sorted_dimensions = sorted(dimension_scores, key=lambda d: d.dimension_score)

        for dimension_score in sorted_dimensions:
            if dimension_score.status in ['failed', 'warning']:
                # Add dimension-specific recommendations
                dimension_name = dimension_score.dimension.value

                if dimension_score.dimension == QualityDimension.COVERAGE:
                    recommendations.append("Increase test coverage by adding more comprehensive tests")
                elif dimension_score.dimension == QualityDimension.SECURITY:
                    recommendations.append("Address security vulnerabilities before deployment")
                elif dimension_score.dimension == QualityDimension.PERFORMANCE:
                    recommendations.append("Optimize performance bottlenecks")
                elif dimension_score.dimension == QualityDimension.COMPLEXITY:
                    recommendations.append("Refactor complex code to improve maintainability")
                elif dimension_score.dimension == QualityDimension.DUPLICATION:
                    recommendations.append("Eliminate code duplication through refactoring")

                # Add specific metric recommendations
                recommendations.extend(dimension_score.improvement_areas)

        # Add general recommendations based on overall patterns
        failed_dimensions = [d for d in dimension_scores if d.status == 'failed']
        if len(failed_dimensions) > 2:
            recommendations.append("Consider a comprehensive code quality improvement initiative")

        return list(set(recommendations))  # Remove duplicates

    def _check_quality_gates(self, dimension_scores: List[DimensionScore]) -> bool:
        """Check if quality gates pass based on dimension scores."""
        # Simple quality gate: no dimensions should be failing
        failed_dimensions = [d for d in dimension_scores if d.status == 'failed']

        # Critical dimensions that cannot fail
        critical_dimensions = {QualityDimension.SECURITY, QualityDimension.RELIABILITY}

        for dimension_score in dimension_scores:
            if (dimension_score.dimension in critical_dimensions and
                dimension_score.status == 'failed'):
                return False

        # Allow up to 1 non-critical dimension to fail
        return len(failed_dimensions) <= 1

    async def _save_assessment(self, assessment: QualityAssessment):
        """Save quality assessment to storage."""
        assessments_dir = self.work_dir / "assessments"
        assessments_dir.mkdir(exist_ok=True)

        # Save individual assessment
        assessment_file = assessments_dir / f"{assessment.assessment_id}.json"
        with open(assessment_file, 'w') as f:
            json.dump(assessment.to_dict(), f, indent=2, default=str)

        # Update history file
        history_file = self.work_dir / "assessment_history.json"

        # Keep last 50 assessments
        recent_history = self.assessment_history[-50:]

        with open(history_file, 'w') as f:
            json.dump(recent_history, f, indent=2, default=str)

    def get_quality_statistics(self, days: int = 30) -> Dict[str, Any]:
        """Get quality statistics over time period."""
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)

        recent_assessments = [
            assessment for assessment in self.assessment_history
            if datetime.fromisoformat(assessment.get('timestamp', '1970-01-01')) >= cutoff_date
        ]

        if not recent_assessments:
            return {'error': 'No recent assessment data available'}

        # Overall statistics
        scores = [assessment.get('overall_score', 0) for assessment in recent_assessments]

        stats = {
            'period_days': days,
            'total_assessments': len(recent_assessments),
            'average_score': statistics.mean(scores) if scores else 0,
            'min_score': min(scores) if scores else 0,
            'max_score': max(scores) if scores else 0,
            'score_std_dev': statistics.stdev(scores) if len(scores) > 1 else 0,
            'quality_gates_pass_rate': sum(1 for a in recent_assessments if a.get('quality_gates_passed', False)) / len(recent_assessments) * 100
        }

        # Dimension statistics
        dimension_stats = {}
        for dimension in QualityDimension:
            dimension_scores = []

            for assessment in recent_assessments:
                for dim_score in assessment.get('dimension_scores', []):
                    if dim_score.get('dimension') == dimension.value:
                        dimension_scores.append(dim_score.get('dimension_score', 0))
                        break

            if dimension_scores:
                dimension_stats[dimension.value] = {
                    'average_score': statistics.mean(dimension_scores),
                    'min_score': min(dimension_scores),
                    'max_score': max(dimension_scores),
                    'assessments_count': len(dimension_scores)
                }

        stats['dimension_statistics'] = dimension_stats

        return stats

    def export_configuration(self, output_path: Path):
        """Export quality scoring configuration."""
        config = {
            'metrics': {
                name: {
                    'dimension': metric.dimension.value,
                    'metric_type': metric.metric_type.value,
                    'scoring_method': metric.scoring_method.value,
                    'weight': metric.weight,
                    'min_value': metric.min_value,
                    'max_value': metric.max_value,
                    'target_value': metric.target_value,
                    'threshold_values': metric.threshold_values,
                    'description': metric.description,
                    'enabled': metric.enabled
                }
                for name, metric in self.metrics.items()
            },
            'dimension_weights': {
                dimension.value: weight
                for dimension, weight in self.dimension_weights.items()
            }
        }

        with open(output_path, 'w') as f:
            json.dump(config, f, indent=2)

        self.logger.info(f"Configuration exported to {output_path}")

    async def cleanup(self):
        """Cleanup quality scorer resources."""
        self.logger.info("Cleaning up quality scorer")

        # Save final configuration
        config_file = self.work_dir / "scoring_config.json"
        self.export_configuration(config_file)


# Factory function
def create_quality_scorer(work_dir: str = "quality_scoring") -> QualityScorer:
    """
    Create quality scorer.

    Args:
        work_dir: Working directory

    Returns:
        Configured quality scorer
    """
    return QualityScorer(Path(work_dir))


# CLI integration
async def main():
    """Main CLI entry point for quality scoring."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Quality Scorer")
    parser.add_argument("--metrics", required=True, help="Metrics file path")
    parser.add_argument("--assessment-id", help="Assessment identifier")
    parser.add_argument("--work-dir", default="quality_scoring", help="Working directory")

    args = parser.parse_args()

    # Create scorer
    scorer = create_quality_scorer(args.work_dir)

    try:
        # Load metrics
        with open(args.metrics, 'r') as f:
            metrics_data = json.load(f)

        # Perform assessment
        assessment = await scorer.assess_quality(metrics_data, args.assessment_id)

        # Print results
        print(f"\nQuality Assessment Results:")
        print(f"Assessment ID: {assessment.assessment_id}")
        print(f"Overall Score: {assessment.overall_score:.1f}")
        print(f"Overall Grade: {assessment.overall_grade}")
        print(f"Quality Gates: {'PASSED' if assessment.quality_gates_passed else 'FAILED'}")

        print(f"\nDimension Scores:")
        for dim_score in assessment.dimension_scores:
            print(f"{dim_score.dimension.value}: {dim_score.dimension_score:.1f} ({dim_score.grade})")

        if assessment.recommendations:
            print(f"\nRecommendations:")
            for rec in assessment.recommendations:
                print(f"  - {rec}")

        # Exit with appropriate code
        if not assessment.quality_gates_passed:
            exit(1)
        else:
            exit(0)

    finally:
        await scorer.cleanup()


if __name__ == "__main__":
    asyncio.run(main())