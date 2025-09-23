"""
Model Deployment Automator

Automated deployment system for ML models in Nova Forge infrastructure.
Handles containerization, scaling, health checks, and blue-green deployments.

Author: Nova Forge ML Engineering Team
"""

import logging
import json
import yaml
import docker
import subprocess
import time
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from pathlib import Path
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed


@dataclass
class DeploymentConfig:
    """Deployment configuration."""
    model_name: str
    model_version: str
    environment: str  # 'development', 'staging', 'production'
    replicas: int
    resource_limits: Dict[str, str]  # CPU, memory limits
    health_check_endpoint: str
    scaling_policy: Dict[str, Any]
    rollback_strategy: str  # 'immediate', 'gradual', 'manual'
    monitoring_config: Dict[str, Any]


@dataclass
class DeploymentStatus:
    """Deployment status information."""
    deployment_id: str
    model_name: str
    model_version: str
    environment: str
    status: str  # 'pending', 'deploying', 'running', 'failed', 'stopping'
    created_at: datetime
    updated_at: datetime
    replicas_ready: int
    replicas_desired: int
    health_check_url: str
    deployment_type: str  # 'blue_green', 'rolling', 'recreate'
    error_message: Optional[str] = None


@dataclass
class HealthCheckResult:
    """Health check result."""
    timestamp: datetime
    endpoint: str
    status_code: int
    response_time: float
    is_healthy: bool
    error_message: Optional[str] = None


class ModelDeploymentAutomator:
    """
    Automated ML model deployment system with advanced deployment strategies
    and infrastructure management.

    Features:
    - Blue-green deployments
    - Rolling updates
    - Auto-scaling
    - Health monitoring
    - Rollback automation
    - Multi-environment support
    """

    def __init__(self,
                 docker_registry: str = "localhost:5000",
                 kubernetes_config: Optional[str] = None,
                 monitoring_enabled: bool = True):
        """
        Initialize deployment automator.

        Args:
            docker_registry: Docker registry URL
            kubernetes_config: Path to Kubernetes config file
            monitoring_enabled: Enable monitoring and health checks
        """
        self.docker_registry = docker_registry
        self.kubernetes_config = kubernetes_config
        self.monitoring_enabled = monitoring_enabled

        # Docker client
        try:
            self.docker_client = docker.from_env()
        except Exception as e:
            self.logger.warning(f"Docker client initialization failed: {e}")
            self.docker_client = None

        # Active deployments
        self.active_deployments = {}
        self.deployment_history = []

        # Health check executor
        self.health_check_executor = ThreadPoolExecutor(max_workers=5)

        # Logger
        self.logger = logging.getLogger(__name__)

    def deploy_model(self,
                    model_name: str,
                    model_version: str,
                    config: DeploymentConfig,
                    deployment_type: str = "rolling") -> str:
        """
        Deploy a model with specified configuration.

        Args:
            model_name: Name of the model to deploy
            model_version: Version of the model to deploy
            config: Deployment configuration
            deployment_type: Deployment strategy ('blue_green', 'rolling', 'recreate')

        Returns:
            Deployment ID
        """
        try:
            deployment_id = f"deploy_{model_name}_{model_version}_{int(time.time())}"

            # Create deployment status
            deployment_status = DeploymentStatus(
                deployment_id=deployment_id,
                model_name=model_name,
                model_version=model_version,
                environment=config.environment,
                status="pending",
                created_at=datetime.now(),
                updated_at=datetime.now(),
                replicas_ready=0,
                replicas_desired=config.replicas,
                health_check_url=config.health_check_endpoint,
                deployment_type=deployment_type
            )

            self.active_deployments[deployment_id] = deployment_status

            # Start deployment process
            if deployment_type == "blue_green":
                self._deploy_blue_green(deployment_id, config)
            elif deployment_type == "rolling":
                self._deploy_rolling(deployment_id, config)
            elif deployment_type == "recreate":
                self._deploy_recreate(deployment_id, config)
            else:
                raise ValueError(f"Unknown deployment type: {deployment_type}")

            self.logger.info(f"Deployment started: {deployment_id}")
            return deployment_id

        except Exception as e:
            self.logger.error(f"Error starting deployment: {e}")
            if deployment_id in self.active_deployments:
                self.active_deployments[deployment_id].status = "failed"
                self.active_deployments[deployment_id].error_message = str(e)
            raise

    def _deploy_blue_green(self, deployment_id: str, config: DeploymentConfig):
        """Execute blue-green deployment strategy."""
        try:
            deployment = self.active_deployments[deployment_id]
            deployment.status = "deploying"
            deployment.updated_at = datetime.now()

            # Build and push Docker image
            image_name = self._build_model_image(config.model_name, config.model_version)

            # Create green environment (new version)
            green_service_name = f"{config.model_name}-green"
            self._create_kubernetes_deployment(
                service_name=green_service_name,
                image_name=image_name,
                config=config,
                is_blue_green=True
            )

            # Wait for green environment to be healthy
            if self._wait_for_healthy_deployment(green_service_name, config):
                # Switch traffic to green environment
                self._switch_traffic(config.model_name, green_service_name)

                # Clean up blue environment
                blue_service_name = f"{config.model_name}-blue"
                self._cleanup_deployment(blue_service_name)

                deployment.status = "running"
                deployment.replicas_ready = config.replicas
            else:
                deployment.status = "failed"
                deployment.error_message = "Green environment health check failed"
                # Cleanup failed green deployment
                self._cleanup_deployment(green_service_name)

        except Exception as e:
            self.logger.error(f"Blue-green deployment failed: {e}")
            deployment.status = "failed"
            deployment.error_message = str(e)

    def _deploy_rolling(self, deployment_id: str, config: DeploymentConfig):
        """Execute rolling deployment strategy."""
        try:
            deployment = self.active_deployments[deployment_id]
            deployment.status = "deploying"
            deployment.updated_at = datetime.now()

            # Build and push Docker image
            image_name = self._build_model_image(config.model_name, config.model_version)

            # Update existing deployment with rolling strategy
            self._update_kubernetes_deployment(
                service_name=config.model_name,
                image_name=image_name,
                config=config
            )

            # Monitor rolling update progress
            if self._wait_for_rollout_complete(config.model_name, config):
                deployment.status = "running"
                deployment.replicas_ready = config.replicas
            else:
                deployment.status = "failed"
                deployment.error_message = "Rolling update failed"

        except Exception as e:
            self.logger.error(f"Rolling deployment failed: {e}")
            deployment.status = "failed"
            deployment.error_message = str(e)

    def _deploy_recreate(self, deployment_id: str, config: DeploymentConfig):
        """Execute recreate deployment strategy."""
        try:
            deployment = self.active_deployments[deployment_id]
            deployment.status = "deploying"
            deployment.updated_at = datetime.now()

            # Build and push Docker image
            image_name = self._build_model_image(config.model_name, config.model_version)

            # Delete existing deployment
            self._cleanup_deployment(config.model_name)

            # Create new deployment
            self._create_kubernetes_deployment(
                service_name=config.model_name,
                image_name=image_name,
                config=config
            )

            # Wait for new deployment to be ready
            if self._wait_for_healthy_deployment(config.model_name, config):
                deployment.status = "running"
                deployment.replicas_ready = config.replicas
            else:
                deployment.status = "failed"
                deployment.error_message = "New deployment health check failed"

        except Exception as e:
            self.logger.error(f"Recreate deployment failed: {e}")
            deployment.status = "failed"
            deployment.error_message = str(e)

    def _build_model_image(self, model_name: str, model_version: str) -> str:
        """Build Docker image for the model."""
        try:
            if not self.docker_client:
                raise RuntimeError("Docker client not available")

            image_name = f"{self.docker_registry}/{model_name}:{model_version}"

            # Create Dockerfile
            dockerfile_content = self._generate_dockerfile(model_name, model_version)

            # Build context directory
            build_context = Path(f"./build_{model_name}_{model_version}")
            build_context.mkdir(exist_ok=True)

            # Write Dockerfile
            dockerfile_path = build_context / "Dockerfile"
            with open(dockerfile_path, 'w') as f:
                f.write(dockerfile_content)

            # Copy model files and dependencies
            self._prepare_build_context(build_context, model_name, model_version)

            # Build image
            self.logger.info(f"Building Docker image: {image_name}")
            image, build_logs = self.docker_client.images.build(
                path=str(build_context),
                tag=image_name,
                rm=True
            )

            # Push to registry
            self.logger.info(f"Pushing image to registry: {image_name}")
            self.docker_client.images.push(image_name)

            return image_name

        except Exception as e:
            self.logger.error(f"Error building Docker image: {e}")
            raise

    def _generate_dockerfile(self, model_name: str, model_version: str) -> str:
        """Generate Dockerfile for model serving."""
        return f"""
FROM python:3.9-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \\
    gcc \\
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy model files
COPY model/ ./model/
COPY serve.py .

# Expose port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \\
    CMD curl -f http://localhost:8080/health || exit 1

# Start serving
CMD ["python", "serve.py"]
"""

    def _prepare_build_context(self, build_context: Path, model_name: str, model_version: str):
        """Prepare Docker build context with model files."""
        try:
            # Create model serving script
            serve_script = build_context / "serve.py"
            with open(serve_script, 'w') as f:
                f.write(self._generate_serve_script())

            # Create requirements.txt
            requirements_file = build_context / "requirements.txt"
            with open(requirements_file, 'w') as f:
                f.write(self._generate_requirements())

            # Copy model files (this would load from model versioner)
            model_dir = build_context / "model"
            model_dir.mkdir(exist_ok=True)

            self.logger.info(f"Build context prepared: {build_context}")

        except Exception as e:
            self.logger.error(f"Error preparing build context: {e}")
            raise

    def _generate_serve_script(self) -> str:
        """Generate model serving script."""
        return """
import os
import joblib
import numpy as np
from flask import Flask, request, jsonify
import logging

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

# Load model on startup
model = None
model_metadata = None

def load_model():
    global model, model_metadata
    try:
        model_path = os.path.join('model', 'model.pkl')
        metadata_path = os.path.join('model', 'metadata.json')

        if os.path.exists(model_path):
            model = joblib.load(model_path)
            logging.info("Model loaded successfully")

        if os.path.exists(metadata_path):
            import json
            with open(metadata_path, 'r') as f:
                model_metadata = json.load(f)

    except Exception as e:
        logging.error(f"Error loading model: {e}")

@app.route('/health')
def health_check():
    if model is not None:
        return jsonify({'status': 'healthy', 'model_loaded': True})
    else:
        return jsonify({'status': 'unhealthy', 'model_loaded': False}), 500

@app.route('/predict', methods=['POST'])
def predict():
    try:
        if model is None:
            return jsonify({'error': 'Model not loaded'}), 500

        data = request.get_json()
        if 'features' not in data:
            return jsonify({'error': 'Missing features in request'}), 400

        features = np.array(data['features']).reshape(1, -1)
        prediction = model.predict(features)

        result = {
            'prediction': prediction.tolist(),
            'model_version': model_metadata.get('version', 'unknown') if model_metadata else 'unknown'
        }

        # Add prediction probabilities if available
        if hasattr(model, 'predict_proba'):
            probabilities = model.predict_proba(features)
            result['probabilities'] = probabilities.tolist()

        return jsonify(result)

    except Exception as e:
        logging.error(f"Prediction error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/info')
def model_info():
    if model_metadata:
        return jsonify(model_metadata)
    else:
        return jsonify({'error': 'Model metadata not available'}), 404

if __name__ == '__main__':
    load_model()
    app.run(host='0.0.0.0', port=8080)
"""

    def _generate_requirements(self) -> str:
        """Generate requirements.txt for model serving."""
        return """
flask==2.3.2
numpy==1.24.3
scikit-learn==1.3.0
joblib==1.3.1
pandas==2.0.3
"""

    def _create_kubernetes_deployment(self,
                                    service_name: str,
                                    image_name: str,
                                    config: DeploymentConfig,
                                    is_blue_green: bool = False):
        """Create Kubernetes deployment."""
        try:
            # Generate Kubernetes manifests
            deployment_yaml = self._generate_deployment_yaml(
                service_name, image_name, config
            )
            service_yaml = self._generate_service_yaml(service_name, config)

            # Apply manifests
            self._apply_kubernetes_manifest(deployment_yaml)
            self._apply_kubernetes_manifest(service_yaml)

            self.logger.info(f"Kubernetes deployment created: {service_name}")

        except Exception as e:
            self.logger.error(f"Error creating Kubernetes deployment: {e}")
            raise

    def _generate_deployment_yaml(self,
                                service_name: str,
                                image_name: str,
                                config: DeploymentConfig) -> str:
        """Generate Kubernetes deployment YAML."""
        deployment = {
            'apiVersion': 'apps/v1',
            'kind': 'Deployment',
            'metadata': {
                'name': service_name,
                'labels': {
                    'app': service_name,
                    'model': config.model_name,
                    'version': config.model_version,
                    'environment': config.environment
                }
            },
            'spec': {
                'replicas': config.replicas,
                'selector': {
                    'matchLabels': {
                        'app': service_name
                    }
                },
                'template': {
                    'metadata': {
                        'labels': {
                            'app': service_name,
                            'model': config.model_name,
                            'version': config.model_version
                        }
                    },
                    'spec': {
                        'containers': [
                            {
                                'name': 'model-server',
                                'image': image_name,
                                'ports': [
                                    {
                                        'containerPort': 8080
                                    }
                                ],
                                'resources': {
                                    'limits': config.resource_limits,
                                    'requests': {
                                        'cpu': '100m',
                                        'memory': '128Mi'
                                    }
                                },
                                'livenessProbe': {
                                    'httpGet': {
                                        'path': '/health',
                                        'port': 8080
                                    },
                                    'initialDelaySeconds': 30,
                                    'periodSeconds': 10
                                },
                                'readinessProbe': {
                                    'httpGet': {
                                        'path': '/health',
                                        'port': 8080
                                    },
                                    'initialDelaySeconds': 10,
                                    'periodSeconds': 5
                                }
                            }
                        ]
                    }
                }
            }
        }

        return yaml.dump(deployment)

    def _generate_service_yaml(self, service_name: str, config: DeploymentConfig) -> str:
        """Generate Kubernetes service YAML."""
        service = {
            'apiVersion': 'v1',
            'kind': 'Service',
            'metadata': {
                'name': service_name,
                'labels': {
                    'app': service_name
                }
            },
            'spec': {
                'selector': {
                    'app': service_name
                },
                'ports': [
                    {
                        'port': 80,
                        'targetPort': 8080,
                        'protocol': 'TCP'
                    }
                ],
                'type': 'ClusterIP'
            }
        }

        return yaml.dump(service)

    def _apply_kubernetes_manifest(self, manifest_yaml: str):
        """Apply Kubernetes manifest."""
        try:
            # Write manifest to temporary file
            import tempfile
            with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
                f.write(manifest_yaml)
                manifest_file = f.name

            # Apply using kubectl
            result = subprocess.run(
                ['kubectl', 'apply', '-f', manifest_file],
                capture_output=True,
                text=True,
                check=True
            )

            # Clean up temporary file
            os.unlink(manifest_file)

            self.logger.info(f"Kubernetes manifest applied successfully")

        except subprocess.CalledProcessError as e:
            self.logger.error(f"Error applying Kubernetes manifest: {e.stderr}")
            raise
        except Exception as e:
            self.logger.error(f"Error applying manifest: {e}")
            raise

    def _wait_for_healthy_deployment(self, service_name: str, config: DeploymentConfig) -> bool:
        """Wait for deployment to become healthy."""
        try:
            max_wait_time = 300  # 5 minutes
            check_interval = 10  # 10 seconds
            elapsed_time = 0

            while elapsed_time < max_wait_time:
                # Check deployment status
                if self._check_deployment_ready(service_name, config.replicas):
                    # Perform health check
                    health_result = self._perform_health_check(config.health_check_endpoint)
                    if health_result.is_healthy:
                        return True

                time.sleep(check_interval)
                elapsed_time += check_interval

            return False

        except Exception as e:
            self.logger.error(f"Error waiting for healthy deployment: {e}")
            return False

    def _check_deployment_ready(self, service_name: str, expected_replicas: int) -> bool:
        """Check if deployment has expected number of ready replicas."""
        try:
            result = subprocess.run(
                ['kubectl', 'get', 'deployment', service_name, '-o', 'json'],
                capture_output=True,
                text=True,
                check=True
            )

            deployment_info = json.loads(result.stdout)
            status = deployment_info.get('status', {})

            ready_replicas = status.get('readyReplicas', 0)
            return ready_replicas >= expected_replicas

        except Exception as e:
            self.logger.error(f"Error checking deployment readiness: {e}")
            return False

    def _perform_health_check(self, endpoint: str) -> HealthCheckResult:
        """Perform health check on deployment endpoint."""
        try:
            start_time = time.time()
            response = requests.get(endpoint, timeout=30)
            response_time = time.time() - start_time

            is_healthy = response.status_code == 200

            return HealthCheckResult(
                timestamp=datetime.now(),
                endpoint=endpoint,
                status_code=response.status_code,
                response_time=response_time,
                is_healthy=is_healthy,
                error_message=None if is_healthy else f"HTTP {response.status_code}"
            )

        except Exception as e:
            return HealthCheckResult(
                timestamp=datetime.now(),
                endpoint=endpoint,
                status_code=0,
                response_time=0.0,
                is_healthy=False,
                error_message=str(e)
            )

    def rollback_deployment(self, deployment_id: str) -> bool:
        """Rollback a deployment to previous version."""
        try:
            if deployment_id not in self.active_deployments:
                raise ValueError(f"Deployment {deployment_id} not found")

            deployment = self.active_deployments[deployment_id]

            # Perform Kubernetes rollback
            result = subprocess.run(
                ['kubectl', 'rollout', 'undo', f'deployment/{deployment.model_name}'],
                capture_output=True,
                text=True,
                check=True
            )

            deployment.status = "rolling_back"
            deployment.updated_at = datetime.now()

            # Wait for rollback to complete
            if self._wait_for_rollout_complete(deployment.model_name, None):
                deployment.status = "rolled_back"
                self.logger.info(f"Deployment rolled back successfully: {deployment_id}")
                return True
            else:
                deployment.status = "rollback_failed"
                return False

        except Exception as e:
            self.logger.error(f"Error rolling back deployment: {e}")
            return False

    def scale_deployment(self, deployment_id: str, replicas: int) -> bool:
        """Scale deployment to specified number of replicas."""
        try:
            if deployment_id not in self.active_deployments:
                raise ValueError(f"Deployment {deployment_id} not found")

            deployment = self.active_deployments[deployment_id]

            # Scale using kubectl
            result = subprocess.run(
                ['kubectl', 'scale', f'deployment/{deployment.model_name}', f'--replicas={replicas}'],
                capture_output=True,
                text=True,
                check=True
            )

            deployment.replicas_desired = replicas
            deployment.updated_at = datetime.now()

            self.logger.info(f"Deployment scaled to {replicas} replicas: {deployment_id}")
            return True

        except Exception as e:
            self.logger.error(f"Error scaling deployment: {e}")
            return False

    def get_deployment_status(self, deployment_id: str) -> Optional[DeploymentStatus]:
        """Get current deployment status."""
        return self.active_deployments.get(deployment_id)

    def list_deployments(self, environment: Optional[str] = None) -> List[DeploymentStatus]:
        """List all deployments, optionally filtered by environment."""
        deployments = list(self.active_deployments.values())

        if environment:
            deployments = [d for d in deployments if d.environment == environment]

        return sorted(deployments, key=lambda d: d.created_at, reverse=True)

    def _wait_for_rollout_complete(self, service_name: str, config: Optional[DeploymentConfig]) -> bool:
        """Wait for Kubernetes rollout to complete."""
        try:
            result = subprocess.run(
                ['kubectl', 'rollout', 'status', f'deployment/{service_name}', '--timeout=300s'],
                capture_output=True,
                text=True,
                check=True
            )
            return True

        except subprocess.CalledProcessError:
            return False

    def _switch_traffic(self, model_name: str, target_service: str):
        """Switch traffic to target service (for blue-green deployment)."""
        # This would update ingress or service selector to point to new deployment
        pass

    def _cleanup_deployment(self, service_name: str):
        """Clean up Kubernetes deployment and service."""
        try:
            # Delete deployment
            subprocess.run(
                ['kubectl', 'delete', 'deployment', service_name, '--ignore-not-found=true'],
                capture_output=True,
                text=True
            )

            # Delete service
            subprocess.run(
                ['kubectl', 'delete', 'service', service_name, '--ignore-not-found=true'],
                capture_output=True,
                text=True
            )

            self.logger.info(f"Cleaned up deployment: {service_name}")

        except Exception as e:
            self.logger.error(f"Error cleaning up deployment: {e}")

    def _update_kubernetes_deployment(self, service_name: str, image_name: str, config: DeploymentConfig):
        """Update existing Kubernetes deployment with new image."""
        try:
            # Update deployment image
            result = subprocess.run(
                ['kubectl', 'set', 'image', f'deployment/{service_name}', f'model-server={image_name}'],
                capture_output=True,
                text=True,
                check=True
            )

            self.logger.info(f"Deployment updated: {service_name} -> {image_name}")

        except subprocess.CalledProcessError as e:
            self.logger.error(f"Error updating deployment: {e.stderr}")
            raise

    def get_deployment_summary(self) -> Dict[str, Any]:
        """Get comprehensive deployment summary."""
        total_deployments = len(self.active_deployments)
        status_counts = {}

        for deployment in self.active_deployments.values():
            status = deployment.status
            status_counts[status] = status_counts.get(status, 0) + 1

        return {
            'total_deployments': total_deployments,
            'status_distribution': status_counts,
            'docker_registry': self.docker_registry,
            'monitoring_enabled': self.monitoring_enabled,
            'deployment_history_count': len(self.deployment_history)
        }