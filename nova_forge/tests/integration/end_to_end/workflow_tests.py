"""
Comprehensive Workflow Testing and User Journey Validation for Nova Forge.

This module provides end-to-end testing capabilities for complex workflows,
user journeys, and business processes with comprehensive validation
and reporting.
"""

import asyncio
import json
import logging
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Callable, Union, Tuple

import aiofiles
import aiohttp
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options


class StepType(Enum):
    """Types of workflow steps."""
    API_CALL = "api_call"
    UI_INTERACTION = "ui_interaction"
    DATABASE_OPERATION = "database_operation"
    FILE_OPERATION = "file_operation"
    VALIDATION = "validation"
    DELAY = "delay"
    CONDITION = "condition"
    LOOP = "loop"
    PARALLEL = "parallel"


class StepStatus(Enum):
    """Step execution status."""
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    TIMEOUT = "timeout"


class WorkflowStatus(Enum):
    """Workflow execution status."""
    NOT_STARTED = "not_started"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class ValidationResult:
    """Result of a validation check."""
    name: str
    passed: bool
    expected: Any
    actual: Any
    message: str
    timestamp: datetime
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'name': self.name,
            'passed': self.passed,
            'expected': self.expected,
            'actual': self.actual,
            'message': self.message,
            'timestamp': self.timestamp.isoformat(),
            'metadata': self.metadata
        }


@dataclass
class StepResult:
    """Result of a workflow step execution."""
    step_id: str
    step_name: str
    step_type: StepType
    status: StepStatus
    start_time: datetime
    end_time: Optional[datetime]
    duration: float
    output: Any = None
    error: Optional[str] = None
    validations: List[ValidationResult] = None
    artifacts: List[str] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.validations is None:
            self.validations = []
        if self.artifacts is None:
            self.artifacts = []
        if self.metadata is None:
            self.metadata = {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'step_id': self.step_id,
            'step_name': self.step_name,
            'step_type': self.step_type.value,
            'status': self.status.value,
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'duration': self.duration,
            'output': self.output,
            'error': self.error,
            'validations': [v.to_dict() for v in self.validations],
            'artifacts': self.artifacts,
            'metadata': self.metadata
        }


@dataclass
class WorkflowResult:
    """Result of a complete workflow execution."""
    workflow_id: str
    workflow_name: str
    status: WorkflowStatus
    start_time: datetime
    end_time: Optional[datetime]
    duration: float
    step_results: List[StepResult]
    summary: Dict[str, Any]
    artifacts: List[str] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.artifacts is None:
            self.artifacts = []
        if self.metadata is None:
            self.metadata = {}

    @property
    def passed(self) -> bool:
        """Check if workflow passed."""
        return self.status == WorkflowStatus.COMPLETED and all(
            step.status in (StepStatus.PASSED, StepStatus.SKIPPED) for step in self.step_results
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'workflow_id': self.workflow_id,
            'workflow_name': self.workflow_name,
            'status': self.status.value,
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'duration': self.duration,
            'step_results': [step.to_dict() for step in self.step_results],
            'summary': self.summary,
            'artifacts': self.artifacts,
            'metadata': self.metadata,
            'passed': self.passed
        }


class WorkflowStep(ABC):
    """Abstract base class for workflow steps."""

    def __init__(self, step_id: str, name: str, timeout: int = 30):
        self.step_id = step_id
        self.name = name
        self.timeout = timeout
        self.dependencies: List[str] = []
        self.conditions: List[Callable] = []
        self.validations: List[Callable] = []

    @abstractmethod
    async def execute(self, context: Dict[str, Any]) -> Tuple[Any, List[ValidationResult]]:
        """Execute the step and return result and validations."""
        pass

    def add_dependency(self, step_id: str):
        """Add step dependency."""
        self.dependencies.append(step_id)

    def add_condition(self, condition: Callable[[Dict[str, Any]], bool]):
        """Add execution condition."""
        self.conditions.append(condition)

    def add_validation(self, validation: Callable[[Any, Dict[str, Any]], ValidationResult]):
        """Add result validation."""
        self.validations.append(validation)

    def should_execute(self, context: Dict[str, Any]) -> bool:
        """Check if step should be executed based on conditions."""
        return all(condition(context) for condition in self.conditions)


class APIStep(WorkflowStep):
    """API call workflow step."""

    def __init__(self, step_id: str, name: str, method: str, url: str,
                 headers: Dict[str, str] = None, data: Any = None, timeout: int = 30):
        super().__init__(step_id, name, timeout)
        self.method = method.upper()
        self.url = url
        self.headers = headers or {}
        self.data = data

    async def execute(self, context: Dict[str, Any]) -> Tuple[Any, List[ValidationResult]]:
        """Execute API call."""
        # Substitute variables in URL and data
        url = self._substitute_variables(self.url, context)
        data = self._substitute_variables(self.data, context) if self.data else None

        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
            kwargs = {
                'url': url,
                'headers': self.headers
            }

            if data:
                if isinstance(data, dict):
                    kwargs['json'] = data
                else:
                    kwargs['data'] = data

            async with session.request(self.method, **kwargs) as response:
                response_data = {
                    'status_code': response.status,
                    'headers': dict(response.headers),
                    'body': await response.text()
                }

                # Try to parse JSON if possible
                try:
                    response_data['json'] = await response.json()
                except:
                    pass

                # Run validations
                validations = []
                for validation in self.validations:
                    validations.append(validation(response_data, context))

                return response_data, validations

    def _substitute_variables(self, value: Any, context: Dict[str, Any]) -> Any:
        """Substitute variables in value using context."""
        if isinstance(value, str):
            # Simple variable substitution: ${variable_name}
            import re
            pattern = r'\$\{([^}]+)\}'
            return re.sub(pattern, lambda m: str(context.get(m.group(1), m.group(0))), value)
        elif isinstance(value, dict):
            return {k: self._substitute_variables(v, context) for k, v in value.items()}
        elif isinstance(value, list):
            return [self._substitute_variables(item, context) for item in value]
        else:
            return value


class UIStep(WorkflowStep):
    """UI interaction workflow step."""

    def __init__(self, step_id: str, name: str, action: str, target: str,
                 value: str = None, timeout: int = 30):
        super().__init__(step_id, name, timeout)
        self.action = action  # click, type, wait, etc.
        self.target = target  # CSS selector, XPath, etc.
        self.value = value

    async def execute(self, context: Dict[str, Any]) -> Tuple[Any, List[ValidationResult]]:
        """Execute UI interaction."""
        driver = context.get('webdriver')
        if not driver:
            raise ValueError("WebDriver not found in context")

        wait = WebDriverWait(driver, self.timeout)

        if self.action == "click":
            element = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, self.target)))
            element.click()
            result = {"action": "click", "target": self.target}

        elif self.action == "type":
            element = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, self.target)))
            element.clear()
            element.send_keys(self.value)
            result = {"action": "type", "target": self.target, "value": self.value}

        elif self.action == "wait":
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, self.target)))
            result = {"action": "wait", "target": self.target}

        elif self.action == "get_text":
            element = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, self.target)))
            text = element.text
            result = {"action": "get_text", "target": self.target, "text": text}

        elif self.action == "screenshot":
            screenshot_path = context.get('artifacts_dir', Path('.')) / f"screenshot_{self.step_id}.png"
            driver.save_screenshot(str(screenshot_path))
            result = {"action": "screenshot", "path": str(screenshot_path)}

        else:
            raise ValueError(f"Unknown UI action: {self.action}")

        # Run validations
        validations = []
        for validation in self.validations:
            validations.append(validation(result, context))

        return result, validations


class ValidationStep(WorkflowStep):
    """Validation-only workflow step."""

    def __init__(self, step_id: str, name: str, validation_func: Callable, timeout: int = 30):
        super().__init__(step_id, name, timeout)
        self.validation_func = validation_func

    async def execute(self, context: Dict[str, Any]) -> Tuple[Any, List[ValidationResult]]:
        """Execute validation."""
        result = self.validation_func(context)
        validation = ValidationResult(
            name=self.name,
            passed=result.get('passed', False),
            expected=result.get('expected'),
            actual=result.get('actual'),
            message=result.get('message', ''),
            timestamp=datetime.now(timezone.utc)
        )
        return result, [validation]


class DelayStep(WorkflowStep):
    """Delay workflow step."""

    def __init__(self, step_id: str, name: str, delay_seconds: float):
        super().__init__(step_id, name, timeout=int(delay_seconds) + 10)
        self.delay_seconds = delay_seconds

    async def execute(self, context: Dict[str, Any]) -> Tuple[Any, List[ValidationResult]]:
        """Execute delay."""
        await asyncio.sleep(self.delay_seconds)
        result = {"delay_seconds": self.delay_seconds}
        return result, []


class WorkflowEngine:
    """Engine for executing workflows."""

    def __init__(self, artifacts_dir: Path = Path("workflow_artifacts")):
        self.artifacts_dir = artifacts_dir
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        self.webdriver_options = self._setup_webdriver_options()

    def _setup_webdriver_options(self) -> Options:
        """Setup Chrome WebDriver options."""
        options = Options()
        options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")
        return options

    async def execute_workflow(self, workflow_name: str, steps: List[WorkflowStep],
                              initial_context: Dict[str, Any] = None) -> WorkflowResult:
        """Execute a complete workflow."""
        workflow_id = str(uuid.uuid4())
        start_time = datetime.now(timezone.utc)

        context = initial_context.copy() if initial_context else {}
        context['workflow_id'] = workflow_id
        context['artifacts_dir'] = self.artifacts_dir

        step_results = []
        status = WorkflowStatus.RUNNING

        # Setup WebDriver if needed
        webdriver_needed = any(isinstance(step, UIStep) for step in steps)
        driver = None

        try:
            if webdriver_needed:
                driver = webdriver.Chrome(options=self.webdriver_options)
                context['webdriver'] = driver

            # Execute steps
            for step in steps:
                step_result = await self._execute_step(step, context)
                step_results.append(step_result)

                # Store step output in context
                if step_result.output:
                    context[f"step_{step.step_id}_output"] = step_result.output

                # Check if step failed
                if step_result.status == StepStatus.FAILED:
                    status = WorkflowStatus.FAILED
                    break

            # Mark as completed if no failures
            if status == WorkflowStatus.RUNNING:
                status = WorkflowStatus.COMPLETED

        except Exception as e:
            logging.error(f"Workflow execution error: {str(e)}")
            status = WorkflowStatus.FAILED
        finally:
            if driver:
                driver.quit()

        end_time = datetime.now(timezone.utc)
        duration = (end_time - start_time).total_seconds()

        # Generate summary
        summary = self._generate_workflow_summary(step_results)

        workflow_result = WorkflowResult(
            workflow_id=workflow_id,
            workflow_name=workflow_name,
            status=status,
            start_time=start_time,
            end_time=end_time,
            duration=duration,
            step_results=step_results,
            summary=summary
        )

        # Save workflow result
        await self._save_workflow_result(workflow_result)

        return workflow_result

    async def _execute_step(self, step: WorkflowStep, context: Dict[str, Any]) -> StepResult:
        """Execute a single workflow step."""
        start_time = datetime.now(timezone.utc)

        # Check if step should be executed
        if not step.should_execute(context):
            return StepResult(
                step_id=step.step_id,
                step_name=step.name,
                step_type=StepType.CONDITION,
                status=StepStatus.SKIPPED,
                start_time=start_time,
                end_time=start_time,
                duration=0.0,
                output={"reason": "Condition not met"}
            )

        try:
            # Execute step with timeout
            output, validations = await asyncio.wait_for(
                step.execute(context),
                timeout=step.timeout
            )

            end_time = datetime.now(timezone.utc)
            duration = (end_time - start_time).total_seconds()

            # Check validation results
            status = StepStatus.PASSED
            if validations and any(not v.passed for v in validations):
                status = StepStatus.FAILED

            return StepResult(
                step_id=step.step_id,
                step_name=step.name,
                step_type=self._get_step_type(step),
                status=status,
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                output=output,
                validations=validations
            )

        except asyncio.TimeoutError:
            end_time = datetime.now(timezone.utc)
            duration = (end_time - start_time).total_seconds()

            return StepResult(
                step_id=step.step_id,
                step_name=step.name,
                step_type=self._get_step_type(step),
                status=StepStatus.TIMEOUT,
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                error=f"Step timed out after {step.timeout} seconds"
            )

        except Exception as e:
            end_time = datetime.now(timezone.utc)
            duration = (end_time - start_time).total_seconds()

            return StepResult(
                step_id=step.step_id,
                step_name=step.name,
                step_type=self._get_step_type(step),
                status=StepStatus.FAILED,
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                error=str(e)
            )

    def _get_step_type(self, step: WorkflowStep) -> StepType:
        """Get step type from step instance."""
        if isinstance(step, APIStep):
            return StepType.API_CALL
        elif isinstance(step, UIStep):
            return StepType.UI_INTERACTION
        elif isinstance(step, ValidationStep):
            return StepType.VALIDATION
        elif isinstance(step, DelayStep):
            return StepType.DELAY
        else:
            return StepType.API_CALL  # Default

    def _generate_workflow_summary(self, step_results: List[StepResult]) -> Dict[str, Any]:
        """Generate workflow execution summary."""
        total_steps = len(step_results)
        passed_steps = len([s for s in step_results if s.status == StepStatus.PASSED])
        failed_steps = len([s for s in step_results if s.status == StepStatus.FAILED])
        skipped_steps = len([s for s in step_results if s.status == StepStatus.SKIPPED])
        timeout_steps = len([s for s in step_results if s.status == StepStatus.TIMEOUT])

        total_validations = sum(len(s.validations) for s in step_results)
        passed_validations = sum(len([v for v in s.validations if v.passed]) for s in step_results)

        return {
            'total_steps': total_steps,
            'passed_steps': passed_steps,
            'failed_steps': failed_steps,
            'skipped_steps': skipped_steps,
            'timeout_steps': timeout_steps,
            'success_rate': passed_steps / total_steps if total_steps > 0 else 0,
            'total_validations': total_validations,
            'passed_validations': passed_validations,
            'validation_success_rate': passed_validations / total_validations if total_validations > 0 else 1,
            'total_duration': sum(s.duration for s in step_results),
            'avg_step_duration': sum(s.duration for s in step_results) / total_steps if total_steps > 0 else 0
        }

    async def _save_workflow_result(self, result: WorkflowResult):
        """Save workflow result to file."""
        timestamp = result.start_time.strftime("%Y%m%d_%H%M%S")
        filename = f"workflow_{result.workflow_name}_{timestamp}.json"
        filepath = self.artifacts_dir / filename

        async with aiofiles.open(filepath, 'w') as f:
            await f.write(json.dumps(result.to_dict(), indent=2, default=str))

        result.artifacts.append(str(filepath))


class UserJourneyBuilder:
    """Builder for creating user journey workflows."""

    def __init__(self, journey_name: str):
        self.journey_name = journey_name
        self.steps: List[WorkflowStep] = []
        self.initial_context: Dict[str, Any] = {}

    def add_context(self, key: str, value: Any) -> 'UserJourneyBuilder':
        """Add initial context value."""
        self.initial_context[key] = value
        return self

    def navigate_to(self, url: str, step_id: str = None) -> 'UserJourneyBuilder':
        """Add navigation step."""
        step_id = step_id or f"navigate_{len(self.steps)}"

        class NavigateStep(WorkflowStep):
            def __init__(self, step_id: str, url: str):
                super().__init__(step_id, f"Navigate to {url}")
                self.url = url

            async def execute(self, context: Dict[str, Any]) -> Tuple[Any, List[ValidationResult]]:
                driver = context['webdriver']
                driver.get(self.url)
                return {"url": self.url, "title": driver.title}, []

        self.steps.append(NavigateStep(step_id, url))
        return self

    def click(self, selector: str, step_id: str = None) -> 'UserJourneyBuilder':
        """Add click step."""
        step_id = step_id or f"click_{len(self.steps)}"
        self.steps.append(UIStep(step_id, f"Click {selector}", "click", selector))
        return self

    def type_text(self, selector: str, text: str, step_id: str = None) -> 'UserJourneyBuilder':
        """Add text input step."""
        step_id = step_id or f"type_{len(self.steps)}"
        self.steps.append(UIStep(step_id, f"Type in {selector}", "type", selector, text))
        return self

    def wait_for(self, selector: str, step_id: str = None) -> 'UserJourneyBuilder':
        """Add wait step."""
        step_id = step_id or f"wait_{len(self.steps)}"
        self.steps.append(UIStep(step_id, f"Wait for {selector}", "wait", selector))
        return self

    def api_call(self, method: str, url: str, data: Any = None, step_id: str = None) -> 'UserJourneyBuilder':
        """Add API call step."""
        step_id = step_id or f"api_{len(self.steps)}"
        self.steps.append(APIStep(step_id, f"{method} {url}", method, url, data=data))
        return self

    def validate(self, validation_func: Callable, name: str, step_id: str = None) -> 'UserJourneyBuilder':
        """Add validation step."""
        step_id = step_id or f"validate_{len(self.steps)}"
        self.steps.append(ValidationStep(step_id, name, validation_func))
        return self

    def delay(self, seconds: float, step_id: str = None) -> 'UserJourneyBuilder':
        """Add delay step."""
        step_id = step_id or f"delay_{len(self.steps)}"
        self.steps.append(DelayStep(step_id, f"Wait {seconds}s", seconds))
        return self

    def screenshot(self, step_id: str = None) -> 'UserJourneyBuilder':
        """Add screenshot step."""
        step_id = step_id or f"screenshot_{len(self.steps)}"
        self.steps.append(UIStep(step_id, "Take screenshot", "screenshot", "body"))
        return self

    def build(self) -> Tuple[str, List[WorkflowStep], Dict[str, Any]]:
        """Build the user journey."""
        return self.journey_name, self.steps, self.initial_context


# Validation helper functions
def validate_status_code(expected_code: int):
    """Create status code validation."""
    def validation(response_data: Dict[str, Any], context: Dict[str, Any]) -> ValidationResult:
        actual_code = response_data.get('status_code')
        return ValidationResult(
            name="status_code",
            passed=actual_code == expected_code,
            expected=expected_code,
            actual=actual_code,
            message=f"Expected status code {expected_code}, got {actual_code}",
            timestamp=datetime.now(timezone.utc)
        )
    return validation


def validate_contains_text(expected_text: str):
    """Create text containment validation."""
    def validation(response_data: Dict[str, Any], context: Dict[str, Any]) -> ValidationResult:
        body = response_data.get('body', '')
        contains = expected_text in body
        return ValidationResult(
            name="contains_text",
            passed=contains,
            expected=expected_text,
            actual=body[:200] + "..." if len(body) > 200 else body,
            message=f"Expected text '{expected_text}' {'found' if contains else 'not found'} in response",
            timestamp=datetime.now(timezone.utc)
        )
    return validation


def validate_json_field(field_path: str, expected_value: Any):
    """Create JSON field validation."""
    def validation(response_data: Dict[str, Any], context: Dict[str, Any]) -> ValidationResult:
        json_data = response_data.get('json', {})

        # Navigate field path (e.g., "user.profile.name")
        current = json_data
        for field in field_path.split('.'):
            if isinstance(current, dict) and field in current:
                current = current[field]
            else:
                current = None
                break

        passed = current == expected_value
        return ValidationResult(
            name=f"json_field_{field_path}",
            passed=passed,
            expected=expected_value,
            actual=current,
            message=f"Field {field_path}: expected {expected_value}, got {current}",
            timestamp=datetime.now(timezone.utc)
        )
    return validation


# Factory functions for common user journeys
def create_login_journey(base_url: str, username: str, password: str) -> Tuple[str, List[WorkflowStep], Dict[str, Any]]:
    """Create a login user journey."""
    return (
        UserJourneyBuilder("User Login Journey")
        .add_context("base_url", base_url)
        .add_context("username", username)
        .add_context("password", password)
        .navigate_to(f"{base_url}/login")
        .wait_for("input[name='username']")
        .type_text("input[name='username']", "${username}")
        .type_text("input[name='password']", "${password}")
        .click("button[type='submit']")
        .wait_for(".dashboard, .profile, .home")
        .screenshot()
        .validate(
            lambda ctx: {
                "passed": "dashboard" in ctx['webdriver'].current_url or "profile" in ctx['webdriver'].current_url,
                "expected": "successful login redirect",
                "actual": ctx['webdriver'].current_url,
                "message": "User should be redirected after login"
            },
            "Login Success Validation"
        )
        .build()
    )


def create_api_health_check_journey(api_base_url: str) -> Tuple[str, List[WorkflowStep], Dict[str, Any]]:
    """Create API health check journey."""
    return (
        UserJourneyBuilder("API Health Check Journey")
        .add_context("api_base_url", api_base_url)
        .api_call("GET", f"{api_base_url}/health")
        .api_call("GET", f"{api_base_url}/status")
        .api_call("GET", f"{api_base_url}/version")
        .build()
    )


# Pytest integration
class WorkflowTest:
    """Pytest-compatible workflow test wrapper."""

    def __init__(self, workflow_name: str, steps: List[WorkflowStep], initial_context: Dict[str, Any] = None):
        self.workflow_name = workflow_name
        self.steps = steps
        self.initial_context = initial_context or {}
        self.engine = WorkflowEngine()

    async def run(self) -> WorkflowResult:
        """Run the workflow test."""
        return await self.engine.execute_workflow(self.workflow_name, self.steps, self.initial_context)

    def pytest_wrapper(self):
        """Create pytest-compatible test function."""
        async def test_workflow():
            result = await self.run()
            assert result.passed, f"Workflow failed: {result.summary}"

            # Check individual step failures
            failed_steps = [s for s in result.step_results if s.status == StepStatus.FAILED]
            if failed_steps:
                failure_details = "\n".join([f"Step {s.step_name}: {s.error}" for s in failed_steps])
                pytest.fail(f"Workflow steps failed:\n{failure_details}")

        return test_workflow