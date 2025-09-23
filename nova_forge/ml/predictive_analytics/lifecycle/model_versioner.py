"""
Model Versioner

Advanced ML model versioning and management system for Nova Forge.
Handles model registration, versioning, metadata tracking, and rollback capabilities.

Author: Nova Forge ML Engineering Team
"""

import logging
import hashlib
import json
import pickle
import os
import shutil
from typing import Dict, List, Optional, Tuple, Any, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from pathlib import Path
import joblib
import numpy as np
from sklearn.base import BaseEstimator


@dataclass
class ModelMetadata:
    """Model metadata container."""
    model_id: str
    version: str
    name: str
    model_type: str  # 'classifier', 'regressor', 'detector', 'predictor'
    framework: str  # 'sklearn', 'tensorflow', 'pytorch', 'custom'
    created_at: datetime
    created_by: str
    description: str
    tags: List[str]
    hyperparameters: Dict[str, Any]
    training_data_info: Dict[str, Any]
    performance_metrics: Dict[str, float]
    file_path: str
    file_size: int
    checksum: str
    dependencies: List[str]
    status: str  # 'development', 'testing', 'staging', 'production', 'deprecated'


@dataclass
class ModelVersion:
    """Model version information."""
    version: str
    metadata: ModelMetadata
    parent_version: Optional[str] = None
    is_active: bool = False
    deployment_info: Optional[Dict[str, Any]] = None


@dataclass
class ModelExperiment:
    """Model experiment tracking."""
    experiment_id: str
    name: str
    description: str
    created_at: datetime
    created_by: str
    models: List[str]  # Model IDs in this experiment
    parameters: Dict[str, Any]
    results: Dict[str, Any]
    status: str  # 'running', 'completed', 'failed'


class ModelVersioner:
    """
    Comprehensive ML model versioning and lifecycle management system.

    Features:
    - Semantic versioning for ML models
    - Model metadata tracking
    - Performance comparison across versions
    - Automated model packaging
    - Rollback capabilities
    - Experiment tracking
    """

    def __init__(self,
                 models_directory: str = "./ml_models",
                 metadata_file: str = "model_registry.json",
                 max_versions_per_model: int = 10):
        """
        Initialize model versioner.

        Args:
            models_directory: Directory to store model files
            metadata_file: File to store model metadata
            max_versions_per_model: Maximum versions to keep per model
        """
        self.models_directory = Path(models_directory)
        self.metadata_file = Path(metadata_file)
        self.max_versions_per_model = max_versions_per_model

        # Create directories
        self.models_directory.mkdir(parents=True, exist_ok=True)

        # Model registry
        self.model_registry = {}
        self.experiments = {}

        # Load existing metadata
        self._load_registry()

        # Logger
        self.logger = logging.getLogger(__name__)

    def register_model(self,
                      model: Any,
                      name: str,
                      model_type: str,
                      description: str = "",
                      tags: Optional[List[str]] = None,
                      hyperparameters: Optional[Dict[str, Any]] = None,
                      training_data_info: Optional[Dict[str, Any]] = None,
                      performance_metrics: Optional[Dict[str, float]] = None,
                      created_by: str = "system") -> str:
        """
        Register a new model or new version of existing model.

        Args:
            model: Trained model object
            name: Model name
            model_type: Type of model
            description: Model description
            tags: Model tags
            hyperparameters: Model hyperparameters
            training_data_info: Training data information
            performance_metrics: Model performance metrics
            created_by: Creator identifier

        Returns:
            Model ID for the registered model
        """
        try:
            # Generate model ID
            model_id = self._generate_model_id(name, model)

            # Determine version
            if name in self.model_registry:
                version = self._increment_version(self.model_registry[name][-1].version)
            else:
                version = "1.0.0"

            # Save model to file
            model_path = self.models_directory / f"{model_id}_{version}.pkl"
            self._save_model(model, model_path)

            # Calculate file info
            file_size = model_path.stat().st_size
            checksum = self._calculate_checksum(model_path)

            # Detect framework
            framework = self._detect_framework(model)

            # Create metadata
            metadata = ModelMetadata(
                model_id=model_id,
                version=version,
                name=name,
                model_type=model_type,
                framework=framework,
                created_at=datetime.now(),
                created_by=created_by,
                description=description,
                tags=tags or [],
                hyperparameters=hyperparameters or {},
                training_data_info=training_data_info or {},
                performance_metrics=performance_metrics or {},
                file_path=str(model_path),
                file_size=file_size,
                checksum=checksum,
                dependencies=self._extract_dependencies(model),
                status="development"
            )

            # Create model version
            model_version = ModelVersion(
                version=version,
                metadata=metadata,
                parent_version=self._get_latest_version(name) if name in self.model_registry else None,
                is_active=False
            )

            # Add to registry
            if name not in self.model_registry:
                self.model_registry[name] = []

            self.model_registry[name].append(model_version)

            # Cleanup old versions if needed
            self._cleanup_old_versions(name)

            # Save registry
            self._save_registry()

            self.logger.info(f"Model registered: {name} v{version} (ID: {model_id})")
            return model_id

        except Exception as e:
            self.logger.error(f"Error registering model: {e}")
            raise

    def load_model(self, name: str, version: Optional[str] = None) -> Tuple[Any, ModelMetadata]:
        """
        Load a model by name and version.

        Args:
            name: Model name
            version: Model version (latest if None)

        Returns:
            Tuple of (model, metadata)
        """
        try:
            if name not in self.model_registry:
                raise ValueError(f"Model '{name}' not found in registry")

            # Get specific version or latest
            if version:
                model_versions = [v for v in self.model_registry[name] if v.version == version]
                if not model_versions:
                    raise ValueError(f"Version '{version}' not found for model '{name}'")
                model_version = model_versions[0]
            else:
                model_version = self.model_registry[name][-1]  # Latest version

            # Load model from file
            model_path = Path(model_version.metadata.file_path)
            if not model_path.exists():
                raise FileNotFoundError(f"Model file not found: {model_path}")

            model = self._load_model(model_path)

            self.logger.info(f"Model loaded: {name} v{model_version.version}")
            return model, model_version.metadata

        except Exception as e:
            self.logger.error(f"Error loading model: {e}")
            raise

    def promote_model(self, name: str, version: str, target_status: str) -> bool:
        """
        Promote model to a different status/stage.

        Args:
            name: Model name
            version: Model version
            target_status: Target status ('testing', 'staging', 'production')

        Returns:
            True if promotion successful, False otherwise
        """
        try:
            if name not in self.model_registry:
                raise ValueError(f"Model '{name}' not found")

            # Find the specific version
            model_version = None
            for v in self.model_registry[name]:
                if v.version == version:
                    model_version = v
                    break

            if not model_version:
                raise ValueError(f"Version '{version}' not found for model '{name}'")

            # Validate promotion path
            valid_promotions = {
                'development': ['testing'],
                'testing': ['staging', 'development'],
                'staging': ['production', 'testing'],
                'production': ['deprecated'],
                'deprecated': []
            }

            current_status = model_version.metadata.status
            if target_status not in valid_promotions.get(current_status, []):
                raise ValueError(f"Cannot promote from '{current_status}' to '{target_status}'")

            # If promoting to production, deactivate other production models
            if target_status == 'production':
                for v in self.model_registry[name]:
                    if v.metadata.status == 'production':
                        v.metadata.status = 'deprecated'
                        v.is_active = False

                model_version.is_active = True

            # Update status
            model_version.metadata.status = target_status

            # Save registry
            self._save_registry()

            self.logger.info(f"Model promoted: {name} v{version} -> {target_status}")
            return True

        except Exception as e:
            self.logger.error(f"Error promoting model: {e}")
            return False

    def compare_models(self, name: str, versions: List[str]) -> Dict[str, Any]:
        """
        Compare performance metrics across model versions.

        Args:
            name: Model name
            versions: List of versions to compare

        Returns:
            Comparison results
        """
        try:
            if name not in self.model_registry:
                raise ValueError(f"Model '{name}' not found")

            comparison = {
                'model_name': name,
                'versions': [],
                'metrics_comparison': {},
                'best_performing': {}
            }

            # Collect metadata for specified versions
            version_data = []
            for version in versions:
                model_version = None
                for v in self.model_registry[name]:
                    if v.version == version:
                        model_version = v
                        break

                if model_version:
                    version_data.append({
                        'version': version,
                        'metadata': model_version.metadata,
                        'created_at': model_version.metadata.created_at,
                        'status': model_version.metadata.status,
                        'metrics': model_version.metadata.performance_metrics
                    })

            comparison['versions'] = version_data

            # Compare metrics
            all_metrics = set()
            for v_data in version_data:
                all_metrics.update(v_data['metrics'].keys())

            for metric in all_metrics:
                metric_values = {}
                for v_data in version_data:
                    if metric in v_data['metrics']:
                        metric_values[v_data['version']] = v_data['metrics'][metric]

                comparison['metrics_comparison'][metric] = metric_values

                # Find best performing version for this metric
                if metric_values:
                    if 'accuracy' in metric or 'precision' in metric or 'recall' in metric:
                        # Higher is better
                        best_version = max(metric_values.items(), key=lambda x: x[1])
                    else:
                        # Lower is better (loss, error, etc.)
                        best_version = min(metric_values.items(), key=lambda x: x[1])

                    comparison['best_performing'][metric] = {
                        'version': best_version[0],
                        'value': best_version[1]
                    }

            return comparison

        except Exception as e:
            self.logger.error(f"Error comparing models: {e}")
            raise

    def rollback_model(self, name: str, target_version: str) -> bool:
        """
        Rollback to a previous model version.

        Args:
            name: Model name
            target_version: Version to rollback to

        Returns:
            True if rollback successful, False otherwise
        """
        try:
            if name not in self.model_registry:
                raise ValueError(f"Model '{name}' not found")

            # Find target version
            target_model = None
            for v in self.model_registry[name]:
                if v.version == target_version:
                    target_model = v
                    break

            if not target_model:
                raise ValueError(f"Target version '{target_version}' not found")

            # Verify model file exists
            model_path = Path(target_model.metadata.file_path)
            if not model_path.exists():
                raise FileNotFoundError(f"Model file not found for rollback: {model_path}")

            # Deactivate current production model
            for v in self.model_registry[name]:
                if v.metadata.status == 'production':
                    v.metadata.status = 'deprecated'
                    v.is_active = False

            # Activate target version
            target_model.metadata.status = 'production'
            target_model.is_active = True

            # Save registry
            self._save_registry()

            self.logger.info(f"Model rolled back: {name} -> v{target_version}")
            return True

        except Exception as e:
            self.logger.error(f"Error rolling back model: {e}")
            return False

    def create_experiment(self,
                         name: str,
                         description: str = "",
                         parameters: Optional[Dict[str, Any]] = None,
                         created_by: str = "system") -> str:
        """
        Create a new experiment for tracking related models.

        Args:
            name: Experiment name
            description: Experiment description
            parameters: Experiment parameters
            created_by: Creator identifier

        Returns:
            Experiment ID
        """
        try:
            experiment_id = f"exp_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{name}"

            experiment = ModelExperiment(
                experiment_id=experiment_id,
                name=name,
                description=description,
                created_at=datetime.now(),
                created_by=created_by,
                models=[],
                parameters=parameters or {},
                results={},
                status="running"
            )

            self.experiments[experiment_id] = experiment

            # Save registry (experiments are included)
            self._save_registry()

            self.logger.info(f"Experiment created: {experiment_id}")
            return experiment_id

        except Exception as e:
            self.logger.error(f"Error creating experiment: {e}")
            raise

    def add_model_to_experiment(self, experiment_id: str, model_id: str):
        """Add a model to an experiment."""
        try:
            if experiment_id not in self.experiments:
                raise ValueError(f"Experiment '{experiment_id}' not found")

            self.experiments[experiment_id].models.append(model_id)
            self._save_registry()

            self.logger.info(f"Model {model_id} added to experiment {experiment_id}")

        except Exception as e:
            self.logger.error(f"Error adding model to experiment: {e}")
            raise

    def _generate_model_id(self, name: str, model: Any) -> str:
        """Generate unique model ID."""
        # Create hash from model name and current timestamp
        content = f"{name}_{datetime.now().isoformat()}"
        return hashlib.md5(content.encode()).hexdigest()[:12]

    def _increment_version(self, current_version: str) -> str:
        """Increment semantic version."""
        try:
            major, minor, patch = map(int, current_version.split('.'))
            return f"{major}.{minor}.{patch + 1}"
        except ValueError:
            return "1.0.0"

    def _get_latest_version(self, name: str) -> Optional[str]:
        """Get latest version of a model."""
        if name not in self.model_registry or not self.model_registry[name]:
            return None
        return self.model_registry[name][-1].version

    def _save_model(self, model: Any, path: Path):
        """Save model to file."""
        try:
            if hasattr(model, 'save'):  # TensorFlow/Keras models
                model.save(str(path).replace('.pkl', ''))
            else:  # Scikit-learn and other pickle-able models
                joblib.dump(model, path)
        except Exception as e:
            # Fallback to pickle
            with open(path, 'wb') as f:
                pickle.dump(model, f)

    def _load_model(self, path: Path) -> Any:
        """Load model from file."""
        try:
            # Try joblib first
            return joblib.load(path)
        except Exception:
            # Fallback to pickle
            with open(path, 'rb') as f:
                return pickle.load(f)

    def _calculate_checksum(self, path: Path) -> str:
        """Calculate file checksum."""
        hasher = hashlib.md5()
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hasher.update(chunk)
        return hasher.hexdigest()

    def _detect_framework(self, model: Any) -> str:
        """Detect ML framework used for the model."""
        model_type = type(model).__module__

        if 'sklearn' in model_type:
            return 'sklearn'
        elif 'tensorflow' in model_type or 'keras' in model_type:
            return 'tensorflow'
        elif 'torch' in model_type:
            return 'pytorch'
        elif 'xgboost' in model_type:
            return 'xgboost'
        elif 'lightgbm' in model_type:
            return 'lightgbm'
        else:
            return 'custom'

    def _extract_dependencies(self, model: Any) -> List[str]:
        """Extract model dependencies."""
        dependencies = []

        # Basic framework dependency
        framework = self._detect_framework(model)
        dependencies.append(framework)

        # Add common dependencies based on model type
        if isinstance(model, BaseEstimator):
            dependencies.append('scikit-learn')

        dependencies.extend(['numpy', 'pandas'])

        return list(set(dependencies))

    def _cleanup_old_versions(self, name: str):
        """Remove old model versions beyond the limit."""
        try:
            versions = self.model_registry[name]

            if len(versions) > self.max_versions_per_model:
                # Keep the most recent versions and any production models
                versions_to_keep = versions[-self.max_versions_per_model:]
                production_versions = [v for v in versions if v.metadata.status == 'production']

                # Combine and deduplicate
                all_versions_to_keep = set(v.version for v in versions_to_keep + production_versions)

                # Remove old versions
                new_versions = []
                for v in versions:
                    if v.version in all_versions_to_keep:
                        new_versions.append(v)
                    else:
                        # Delete model file
                        model_path = Path(v.metadata.file_path)
                        if model_path.exists():
                            model_path.unlink()
                        self.logger.info(f"Removed old model version: {name} v{v.version}")

                self.model_registry[name] = new_versions

        except Exception as e:
            self.logger.error(f"Error cleaning up old versions: {e}")

    def _load_registry(self):
        """Load model registry from file."""
        try:
            if self.metadata_file.exists():
                with open(self.metadata_file, 'r') as f:
                    data = json.load(f)

                # Load model registry
                if 'models' in data:
                    for name, versions_data in data['models'].items():
                        versions = []
                        for v_data in versions_data:
                            metadata = ModelMetadata(**v_data['metadata'])
                            # Convert string datetime back to datetime object
                            metadata.created_at = datetime.fromisoformat(metadata.created_at)

                            version = ModelVersion(
                                version=v_data['version'],
                                metadata=metadata,
                                parent_version=v_data.get('parent_version'),
                                is_active=v_data.get('is_active', False),
                                deployment_info=v_data.get('deployment_info')
                            )
                            versions.append(version)

                        self.model_registry[name] = versions

                # Load experiments
                if 'experiments' in data:
                    for exp_id, exp_data in data['experiments'].items():
                        experiment = ModelExperiment(**exp_data)
                        experiment.created_at = datetime.fromisoformat(experiment.created_at)
                        self.experiments[exp_id] = experiment

        except Exception as e:
            self.logger.error(f"Error loading registry: {e}")

    def _save_registry(self):
        """Save model registry to file."""
        try:
            data = {
                'models': {},
                'experiments': {}
            }

            # Save model registry
            for name, versions in self.model_registry.items():
                versions_data = []
                for v in versions:
                    metadata_dict = asdict(v.metadata)
                    # Convert datetime to string for JSON serialization
                    metadata_dict['created_at'] = v.metadata.created_at.isoformat()

                    version_data = {
                        'version': v.version,
                        'metadata': metadata_dict,
                        'parent_version': v.parent_version,
                        'is_active': v.is_active,
                        'deployment_info': v.deployment_info
                    }
                    versions_data.append(version_data)

                data['models'][name] = versions_data

            # Save experiments
            for exp_id, experiment in self.experiments.items():
                exp_data = asdict(experiment)
                exp_data['created_at'] = experiment.created_at.isoformat()
                data['experiments'][exp_id] = exp_data

            with open(self.metadata_file, 'w') as f:
                json.dump(data, f, indent=2)

        except Exception as e:
            self.logger.error(f"Error saving registry: {e}")

    def get_model_info(self, name: str, version: Optional[str] = None) -> Dict[str, Any]:
        """Get comprehensive model information."""
        try:
            if name not in self.model_registry:
                raise ValueError(f"Model '{name}' not found")

            if version:
                model_versions = [v for v in self.model_registry[name] if v.version == version]
                if not model_versions:
                    raise ValueError(f"Version '{version}' not found")
                model_version = model_versions[0]
            else:
                model_version = self.model_registry[name][-1]  # Latest

            return {
                'name': name,
                'version': model_version.version,
                'metadata': asdict(model_version.metadata),
                'is_active': model_version.is_active,
                'parent_version': model_version.parent_version,
                'deployment_info': model_version.deployment_info,
                'available_versions': [v.version for v in self.model_registry[name]],
                'total_versions': len(self.model_registry[name])
            }

        except Exception as e:
            self.logger.error(f"Error getting model info: {e}")
            raise

    def list_models(self, status_filter: Optional[str] = None) -> List[Dict[str, Any]]:
        """List all models in registry."""
        models = []

        for name, versions in self.model_registry.items():
            for version in versions:
                if status_filter and version.metadata.status != status_filter:
                    continue

                models.append({
                    'name': name,
                    'version': version.version,
                    'status': version.metadata.status,
                    'created_at': version.metadata.created_at.isoformat(),
                    'model_type': version.metadata.model_type,
                    'framework': version.metadata.framework,
                    'is_active': version.is_active,
                    'performance_metrics': version.metadata.performance_metrics
                })

        return sorted(models, key=lambda x: x['created_at'], reverse=True)

    def get_registry_summary(self) -> Dict[str, Any]:
        """Get comprehensive registry summary."""
        total_models = sum(len(versions) for versions in self.model_registry.values())
        unique_models = len(self.model_registry)

        status_counts = {}
        framework_counts = {}
        type_counts = {}

        for versions in self.model_registry.values():
            for version in versions:
                # Count by status
                status = version.metadata.status
                status_counts[status] = status_counts.get(status, 0) + 1

                # Count by framework
                framework = version.metadata.framework
                framework_counts[framework] = framework_counts.get(framework, 0) + 1

                # Count by type
                model_type = version.metadata.model_type
                type_counts[model_type] = type_counts.get(model_type, 0) + 1

        return {
            'total_models': total_models,
            'unique_models': unique_models,
            'total_experiments': len(self.experiments),
            'status_distribution': status_counts,
            'framework_distribution': framework_counts,
            'type_distribution': type_counts,
            'storage_info': {
                'models_directory': str(self.models_directory),
                'metadata_file': str(self.metadata_file)
            }
        }