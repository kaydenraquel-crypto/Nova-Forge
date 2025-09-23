"""
AI-Powered Code Review Engine for Nova Forge

Enhanced code review engine with machine learning capabilities for intelligent
code analysis, pattern recognition, and automated remediation suggestions.
"""

import asyncio
import logging
import subprocess
import json
import os
import hashlib
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, Any, Union
from dataclasses import dataclass, asdict, field
from enum import Enum
from concurrent.futures import ThreadPoolExecutor
import pickle
import base64

import yaml
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.metrics.pairwise import cosine_similarity


class AIAnalysisType(Enum):
    """Types of AI analysis performed."""
    PATTERN_RECOGNITION = "pattern_recognition"
    COMPLEXITY_ANALYSIS = "complexity_analysis"
    VULNERABILITY_PREDICTION = "vulnerability_prediction"
    PERFORMANCE_IMPACT = "performance_impact"
    MAINTAINABILITY_SCORE = "maintainability_score"
    TECHNICAL_DEBT = "technical_debt"
    CODE_SMELL_DETECTION = "code_smell_detection"
    ANTI_PATTERN_DETECTION = "anti_pattern_detection"


@dataclass
class AIInsight:
    """AI-generated insight about code quality."""
    type: AIAnalysisType
    confidence: float
    description: str
    impact_score: float  # 0-1 scale
    suggested_action: Optional[str] = None
    learning_context: Optional[Dict[str, Any]] = None


@dataclass
class EnhancedReviewFinding:
    """Enhanced finding with AI analysis."""
    id: str
    file_path: str
    line_number: int
    column: Optional[int]
    severity: str
    category: str
    rule_id: str
    message: str
    description: str
    suggestion: Optional[str] = None
    confidence: float = 1.0
    tool: str = "ai_review_engine"
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    ai_insights: List[AIInsight] = field(default_factory=list)
    remediation_effort: Optional[str] = None
    business_impact: Optional[str] = None
    false_positive_likelihood: Optional[float] = None
    similar_issues: List[str] = field(default_factory=list)
    historical_context: Optional[Dict[str, Any]] = None

    def __post_init__(self):
        if not self.id:
            self.id = self._generate_id()

    def _generate_id(self) -> str:
        """Generate unique ID for finding."""
        content = f"{self.file_path}:{self.line_number}:{self.rule_id}:{self.message}"
        return hashlib.md5(content.encode()).hexdigest()[:12]


@dataclass
class AIReviewReport:
    """Enhanced review report with AI analysis."""
    id: str
    commit_hash: Optional[str]
    branch: Optional[str]
    author: Optional[str]
    timestamp: str
    files_analyzed: List[str]
    findings: List[EnhancedReviewFinding]
    metrics: Dict[str, Any]
    quality_score: float
    passed_gates: List[str]
    failed_gates: List[str]
    ai_insights: Dict[str, Any] = field(default_factory=dict)
    security_risk_score: Optional[float] = None
    performance_impact_score: Optional[float] = None
    maintainability_score: Optional[float] = None
    technical_debt_score: Optional[float] = None
    recommended_actions: List[str] = field(default_factory=list)
    trend_analysis: Optional[Dict[str, Any]] = None
    learning_summary: Optional[Dict[str, Any]] = None


class AICodeAnalyzer:
    """AI-powered code analyzer using machine learning models."""

    def __init__(self, model_path: Optional[str] = None):
        """Initialize AI analyzer with pre-trained models."""
        self.logger = logging.getLogger(__name__)
        self.model_path = model_path or "automation/models"
        self.models = {}
        self.vectorizers = {}
        self.training_data = []
        self._load_models()

    def _load_models(self):
        """Load or initialize ML models."""
        model_files = {
            "vulnerability_classifier": "vulnerability_model.pkl",
            "complexity_predictor": "complexity_model.pkl",
            "quality_predictor": "quality_model.pkl",
            "pattern_detector": "pattern_model.pkl",
            "anomaly_detector": "anomaly_model.pkl"
        }

        for model_name, filename in model_files.items():
            model_file = Path(self.model_path) / filename
            if model_file.exists():
                try:
                    with open(model_file, 'rb') as f:
                        self.models[model_name] = pickle.load(f)
                    self.logger.info(f"Loaded {model_name} model")
                except Exception as e:
                    self.logger.warning(f"Failed to load {model_name}: {e}")
                    self._initialize_default_model(model_name)
            else:
                self._initialize_default_model(model_name)

        # Load vectorizers
        vectorizer_file = Path(self.model_path) / "vectorizers.pkl"
        if vectorizer_file.exists():
            try:
                with open(vectorizer_file, 'rb') as f:
                    self.vectorizers = pickle.load(f)
            except Exception as e:
                self.logger.warning(f"Failed to load vectorizers: {e}")
                self._initialize_vectorizers()
        else:
            self._initialize_vectorizers()

    def _initialize_default_model(self, model_name: str):
        """Initialize default ML model."""
        if model_name == "vulnerability_classifier":
            self.models[model_name] = RandomForestClassifier(
                n_estimators=100, random_state=42
            )
        elif model_name == "complexity_predictor":
            self.models[model_name] = RandomForestClassifier(
                n_estimators=50, random_state=42
            )
        elif model_name == "quality_predictor":
            self.models[model_name] = RandomForestClassifier(
                n_estimators=75, random_state=42
            )
        elif model_name == "pattern_detector":
            self.models[model_name] = RandomForestClassifier(
                n_estimators=100, random_state=42
            )
        elif model_name == "anomaly_detector":
            self.models[model_name] = IsolationForest(
                contamination=0.1, random_state=42
            )

    def _initialize_vectorizers(self):
        """Initialize text vectorizers."""
        self.vectorizers = {
            "code_vectorizer": TfidfVectorizer(
                max_features=5000,
                ngram_range=(1, 3),
                stop_words=None
            ),
            "comment_vectorizer": TfidfVectorizer(
                max_features=1000,
                ngram_range=(1, 2)
            )
        }

    async def analyze_code_intelligence(
        self,
        code_content: str,
        file_path: str,
        context: Dict[str, Any]
    ) -> List[AIInsight]:
        """Perform AI-powered code analysis."""
        insights = []

        try:
            # Extract features from code
            features = await self._extract_code_features(code_content, file_path)

            # Run AI analyses
            insights.extend(await self._analyze_vulnerability_patterns(features, code_content))
            insights.extend(await self._analyze_complexity_patterns(features, code_content))
            insights.extend(await self._analyze_quality_patterns(features, code_content))
            insights.extend(await self._detect_code_smells(features, code_content))
            insights.extend(await self._detect_anti_patterns(features, code_content))
            insights.extend(await self._analyze_performance_impact(features, code_content))

        except Exception as e:
            self.logger.error(f"AI analysis failed for {file_path}: {e}")

        return insights

    async def _extract_code_features(
        self,
        code_content: str,
        file_path: str
    ) -> Dict[str, Any]:
        """Extract features from code for ML analysis."""
        features = {
            "file_path": file_path,
            "file_extension": Path(file_path).suffix,
            "line_count": len(code_content.split('\n')),
            "char_count": len(code_content),
            "complexity_metrics": {},
            "syntax_patterns": {},
            "import_patterns": {},
            "function_patterns": {},
            "class_patterns": {},
            "comment_patterns": {}
        }

        # Complexity metrics
        features["complexity_metrics"] = {
            "cyclomatic_complexity": self._calculate_cyclomatic_complexity(code_content),
            "nesting_depth": self._calculate_nesting_depth(code_content),
            "function_length_avg": self._calculate_avg_function_length(code_content),
            "class_count": len(re.findall(r'class\s+\w+', code_content)),
            "function_count": len(re.findall(r'def\s+\w+', code_content)),
        }

        # Syntax patterns
        features["syntax_patterns"] = {
            "string_literal_count": len(re.findall(r'["\'].*?["\']', code_content)),
            "numeric_literal_count": len(re.findall(r'\b\d+\.?\d*\b', code_content)),
            "operator_count": len(re.findall(r'[+\-*/=<>!&|^%]', code_content)),
            "keyword_density": self._calculate_keyword_density(code_content),
        }

        # Import patterns
        features["import_patterns"] = {
            "import_count": len(re.findall(r'^import\s+', code_content, re.MULTILINE)),
            "from_import_count": len(re.findall(r'^from\s+.*import', code_content, re.MULTILINE)),
            "stdlib_imports": len(re.findall(r'import\s+(os|sys|re|json|datetime)', code_content)),
            "third_party_imports": self._count_third_party_imports(code_content),
        }

        # Comment patterns
        features["comment_patterns"] = {
            "comment_count": len(re.findall(r'#.*$', code_content, re.MULTILINE)),
            "docstring_count": len(re.findall(r'""".*?"""', code_content, re.DOTALL)),
            "todo_count": len(re.findall(r'#.*(?:TODO|FIXME|HACK)', code_content, re.IGNORECASE)),
            "comment_density": self._calculate_comment_density(code_content),
        }

        return features

    def _calculate_cyclomatic_complexity(self, code: str) -> int:
        """Calculate cyclomatic complexity."""
        # Simplified cyclomatic complexity calculation
        decision_points = len(re.findall(
            r'\b(if|elif|else|for|while|except|and|or|try|with)\b',
            code
        ))
        return decision_points + 1

    def _calculate_nesting_depth(self, code: str) -> int:
        """Calculate maximum nesting depth."""
        max_depth = 0
        current_depth = 0

        for line in code.split('\n'):
            stripped = line.lstrip()
            if stripped and not stripped.startswith('#'):
                indent_level = (len(line) - len(stripped)) // 4
                max_depth = max(max_depth, indent_level)

        return max_depth

    def _calculate_avg_function_length(self, code: str) -> float:
        """Calculate average function length."""
        functions = re.findall(r'def\s+\w+.*?(?=\ndef|\nclass|\n\S|\Z)', code, re.DOTALL)
        if not functions:
            return 0

        total_lines = sum(len(func.split('\n')) for func in functions)
        return total_lines / len(functions)

    def _calculate_keyword_density(self, code: str) -> float:
        """Calculate density of Python keywords."""
        python_keywords = {
            'and', 'as', 'assert', 'break', 'class', 'continue', 'def', 'del',
            'elif', 'else', 'except', 'exec', 'finally', 'for', 'from', 'global',
            'if', 'import', 'in', 'is', 'lambda', 'not', 'or', 'pass', 'print',
            'raise', 'return', 'try', 'while', 'with', 'yield'
        }

        words = re.findall(r'\b\w+\b', code.lower())
        keyword_count = sum(1 for word in words if word in python_keywords)

        return keyword_count / len(words) if words else 0

    def _count_third_party_imports(self, code: str) -> int:
        """Count third-party library imports."""
        stdlib_modules = {
            'os', 'sys', 're', 'json', 'datetime', 'collections', 'itertools',
            'functools', 'operator', 'pathlib', 'typing', 'asyncio', 'logging',
            'unittest', 'sqlite3', 'urllib', 'http', 'email', 'html', 'xml'
        }

        imports = re.findall(r'(?:import|from)\s+(\w+)', code)
        return sum(1 for module in imports if module not in stdlib_modules)

    def _calculate_comment_density(self, code: str) -> float:
        """Calculate comment density ratio."""
        lines = code.split('\n')
        code_lines = [line for line in lines if line.strip() and not line.strip().startswith('#')]
        comment_lines = [line for line in lines if line.strip().startswith('#')]

        if not code_lines:
            return 0

        return len(comment_lines) / len(code_lines)

    async def _analyze_vulnerability_patterns(
        self,
        features: Dict[str, Any],
        code: str
    ) -> List[AIInsight]:
        """Analyze code for vulnerability patterns."""
        insights = []

        # Known vulnerability patterns
        vuln_patterns = {
            'sql_injection': r'execute\s*\(\s*["\'].*%.*["\']',
            'xss_risk': r'\.innerHTML\s*=|document\.write\s*\(',
            'hardcoded_secret': r'(password|secret|key|token)\s*=\s*["\'][^"\']+["\']',
            'eval_usage': r'\beval\s*\(',
            'shell_injection': r'os\.system\s*\(|subprocess\..*shell\s*=\s*True',
            'path_traversal': r'open\s*\(\s*.*\+.*["\']',
        }

        for vuln_type, pattern in vuln_patterns.items():
            matches = re.findall(pattern, code, re.IGNORECASE)
            if matches:
                confidence = min(1.0, len(matches) / 10)  # Scale confidence
                insights.append(AIInsight(
                    type=AIAnalysisType.VULNERABILITY_PREDICTION,
                    confidence=confidence,
                    description=f"Potential {vuln_type.replace('_', ' ')} vulnerability detected",
                    impact_score=0.8,
                    suggested_action=f"Review and sanitize {vuln_type.replace('_', ' ')} usage"
                ))

        return insights

    async def _analyze_complexity_patterns(
        self,
        features: Dict[str, Any],
        code: str
    ) -> List[AIInsight]:
        """Analyze code complexity patterns."""
        insights = []

        complexity = features["complexity_metrics"]["cyclomatic_complexity"]
        nesting = features["complexity_metrics"]["nesting_depth"]

        if complexity > 10:
            insights.append(AIInsight(
                type=AIAnalysisType.COMPLEXITY_ANALYSIS,
                confidence=0.9,
                description=f"High cyclomatic complexity detected ({complexity})",
                impact_score=min(1.0, complexity / 20),
                suggested_action="Consider breaking down into smaller functions"
            ))

        if nesting > 5:
            insights.append(AIInsight(
                type=AIAnalysisType.COMPLEXITY_ANALYSIS,
                confidence=0.8,
                description=f"Deep nesting detected ({nesting} levels)",
                impact_score=min(1.0, nesting / 10),
                suggested_action="Refactor to reduce nesting depth"
            ))

        return insights

    async def _analyze_quality_patterns(
        self,
        features: Dict[str, Any],
        code: str
    ) -> List[AIInsight]:
        """Analyze code quality patterns."""
        insights = []

        # Check comment density
        comment_density = features["comment_patterns"]["comment_density"]
        if comment_density < 0.1:
            insights.append(AIInsight(
                type=AIAnalysisType.MAINTAINABILITY_SCORE,
                confidence=0.7,
                description="Low comment density detected",
                impact_score=0.5,
                suggested_action="Add more comments to improve code documentation"
            ))

        # Check for TODOs
        todo_count = features["comment_patterns"]["todo_count"]
        if todo_count > 5:
            insights.append(AIInsight(
                type=AIAnalysisType.TECHNICAL_DEBT,
                confidence=0.8,
                description=f"High number of TODO comments ({todo_count})",
                impact_score=min(1.0, todo_count / 20),
                suggested_action="Address outstanding TODO items"
            ))

        return insights

    async def _detect_code_smells(
        self,
        features: Dict[str, Any],
        code: str
    ) -> List[AIInsight]:
        """Detect code smells using pattern recognition."""
        insights = []

        # Long function detection
        avg_func_length = features["complexity_metrics"]["function_length_avg"]
        if avg_func_length > 50:
            insights.append(AIInsight(
                type=AIAnalysisType.CODE_SMELL_DETECTION,
                confidence=0.8,
                description=f"Long functions detected (avg {avg_func_length:.1f} lines)",
                impact_score=min(1.0, avg_func_length / 100),
                suggested_action="Break down long functions into smaller, focused functions"
            ))

        # God class detection
        if features["complexity_metrics"]["function_count"] > 20:
            insights.append(AIInsight(
                type=AIAnalysisType.CODE_SMELL_DETECTION,
                confidence=0.7,
                description="Potential god class detected (too many methods)",
                impact_score=0.6,
                suggested_action="Consider splitting class responsibilities"
            ))

        return insights

    async def _detect_anti_patterns(
        self,
        features: Dict[str, Any],
        code: str
    ) -> List[AIInsight]:
        """Detect anti-patterns in code."""
        insights = []

        # Global variable usage
        global_vars = len(re.findall(r'\bglobal\s+\w+', code))
        if global_vars > 0:
            insights.append(AIInsight(
                type=AIAnalysisType.ANTI_PATTERN_DETECTION,
                confidence=0.9,
                description=f"Global variable usage detected ({global_vars} instances)",
                impact_score=min(1.0, global_vars / 5),
                suggested_action="Avoid global variables, use dependency injection or configuration"
            ))

        # Magic number detection
        magic_numbers = len(re.findall(r'\b(?<![\w.])\d{2,}\b(?![\w.])', code))
        if magic_numbers > 3:
            insights.append(AIInsight(
                type=AIAnalysisType.ANTI_PATTERN_DETECTION,
                confidence=0.7,
                description=f"Magic numbers detected ({magic_numbers} instances)",
                impact_score=0.4,
                suggested_action="Replace magic numbers with named constants"
            ))

        return insights

    async def _analyze_performance_impact(
        self,
        features: Dict[str, Any],
        code: str
    ) -> List[AIInsight]:
        """Analyze potential performance impacts."""
        insights = []

        # Nested loops detection
        nested_loops = len(re.findall(r'for\s+.*:\s*\n\s+.*for\s+', code, re.MULTILINE))
        if nested_loops > 0:
            insights.append(AIInsight(
                type=AIAnalysisType.PERFORMANCE_IMPACT,
                confidence=0.8,
                description=f"Nested loops detected ({nested_loops} instances)",
                impact_score=min(1.0, nested_loops / 3),
                suggested_action="Consider optimizing nested loop algorithms"
            ))

        # Large list comprehensions
        complex_comprehensions = len(re.findall(r'\[.*for.*for.*\]', code))
        if complex_comprehensions > 0:
            insights.append(AIInsight(
                type=AIAnalysisType.PERFORMANCE_IMPACT,
                confidence=0.6,
                description=f"Complex list comprehensions detected ({complex_comprehensions})",
                impact_score=0.3,
                suggested_action="Consider breaking down complex comprehensions"
            ))

        return insights

    def save_models(self):
        """Save trained models to disk."""
        os.makedirs(self.model_path, exist_ok=True)

        # Save models
        for name, model in self.models.items():
            model_file = Path(self.model_path) / f"{name}.pkl"
            with open(model_file, 'wb') as f:
                pickle.dump(model, f)

        # Save vectorizers
        vectorizer_file = Path(self.model_path) / "vectorizers.pkl"
        with open(vectorizer_file, 'wb') as f:
            pickle.dump(self.vectorizers, f)


class EnhancedReviewEngine:
    """Enhanced review engine with AI capabilities."""

    def __init__(self, config_path: Optional[str] = None):
        """Initialize enhanced review engine."""
        self.logger = logging.getLogger(__name__)
        self.config = self._load_config(config_path)
        self.ai_analyzer = AICodeAnalyzer()
        self.analyzers = {}
        self._initialize_analyzers()

    def _load_config(self, config_path: Optional[str]) -> Dict[str, Any]:
        """Load enhanced configuration."""
        default_config = {
            "enabled_analyzers": [
                "bandit", "flake8", "mypy", "pylint", "safety",
                "ai_analyzer"  # New AI analyzer
            ],
            "ai_config": {
                "enabled": True,
                "confidence_threshold": 0.6,
                "max_insights_per_file": 10,
                "learning_mode": True,
                "model_update_frequency": "weekly"
            },
            "file_patterns": {
                "python": ["*.py"],
                "javascript": ["*.js", "*.jsx", "*.ts", "*.tsx"],
                "yaml": ["*.yml", "*.yaml"],
                "json": ["*.json"],
            },
            "quality_gates": {
                "max_critical_findings": 0,
                "max_high_findings": 5,
                "min_quality_score": 0.8,
                "max_technical_debt_score": 0.3,
                "min_maintainability_score": 0.7,
                "max_security_risk_score": 0.2
            },
            "adaptive_thresholds": {
                "enabled": True,
                "project_maturity_factor": 1.0,
                "team_velocity_factor": 1.0,
                "historical_quality_factor": 1.0
            }
        }

        if config_path and os.path.exists(config_path):
            with open(config_path, 'r') as f:
                user_config = yaml.safe_load(f)
                default_config.update(user_config)

        return default_config

    def _initialize_analyzers(self):
        """Initialize all analyzers including AI."""
        # Initialize existing analyzers
        from .quality_analyzer import QualityAnalyzer
        from .pattern_detector import PatternDetector

        self.analyzers = {
            "quality": QualityAnalyzer(self.config),
            "patterns": PatternDetector(self.config),
            "ai": self.ai_analyzer  # Add AI analyzer
        }

    async def enhanced_review(
        self,
        target_path: str,
        commit_hash: Optional[str] = None,
        changed_files: Optional[List[str]] = None
    ) -> AIReviewReport:
        """Perform enhanced AI-powered code review."""
        review_id = f"ai_review_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        self.logger.info(f"Starting enhanced AI review {review_id}")

        try:
            # Determine files to analyze
            if changed_files:
                files_to_analyze = [
                    os.path.join(target_path, f) for f in changed_files
                    if os.path.exists(os.path.join(target_path, f))
                ]
            else:
                files_to_analyze = self._discover_files(target_path)

            files_to_analyze = self._filter_files(files_to_analyze)

            self.logger.info(f"Enhanced analysis of {len(files_to_analyze)} files")

            # Run traditional analysis
            all_findings = []
            metrics = {}

            for analyzer_name, analyzer in self.analyzers.items():
                if analyzer_name == "ai":
                    continue  # Handle AI separately

                self.logger.info(f"Running {analyzer_name} analyzer")
                findings, analyzer_metrics = await analyzer.analyze(
                    files_to_analyze, target_path
                )
                all_findings.extend(findings)
                metrics[analyzer_name] = analyzer_metrics

            # Enhanced AI analysis
            enhanced_findings = []
            ai_insights = {}

            if self.config["ai_config"]["enabled"]:
                self.logger.info("Running AI-powered analysis")

                for file_path in files_to_analyze:
                    if file_path.endswith('.py'):  # Focus on Python files for now
                        try:
                            with open(file_path, 'r', encoding='utf-8') as f:
                                code_content = f.read()

                            # AI analysis
                            insights = await self.ai_analyzer.analyze_code_intelligence(
                                code_content, file_path, {"commit_hash": commit_hash}
                            )

                            # Convert traditional findings to enhanced findings
                            file_findings = [f for f in all_findings if f.file_path == file_path]

                            for finding in file_findings:
                                enhanced_finding = EnhancedReviewFinding(
                                    id=finding.id,
                                    file_path=finding.file_path,
                                    line_number=finding.line_number,
                                    column=finding.column,
                                    severity=finding.severity.value if hasattr(finding.severity, 'value') else str(finding.severity),
                                    category=finding.category.value if hasattr(finding.category, 'value') else str(finding.category),
                                    rule_id=finding.rule_id,
                                    message=finding.message,
                                    description=finding.description,
                                    suggestion=finding.suggestion,
                                    confidence=finding.confidence,
                                    tool=finding.tool,
                                    ai_insights=insights
                                )
                                enhanced_findings.append(enhanced_finding)

                            ai_insights[file_path] = [asdict(insight) for insight in insights]

                        except Exception as e:
                            self.logger.error(f"AI analysis failed for {file_path}: {e}")

            # Calculate enhanced metrics
            enhanced_metrics = self._calculate_enhanced_metrics(
                enhanced_findings, ai_insights, files_to_analyze
            )
            metrics.update(enhanced_metrics)

            # Calculate AI-enhanced scores
            quality_score = self._calculate_ai_quality_score(enhanced_findings, metrics)
            security_risk_score = self._calculate_security_risk_score(enhanced_findings)
            performance_impact_score = self._calculate_performance_impact_score(enhanced_findings)
            maintainability_score = self._calculate_maintainability_score(enhanced_findings)
            technical_debt_score = self._calculate_technical_debt_score(enhanced_findings)

            # Apply adaptive quality gates
            passed_gates, failed_gates = self._apply_adaptive_quality_gates(
                enhanced_findings, metrics, quality_score
            )

            # Generate AI recommendations
            recommended_actions = self._generate_ai_recommendations(enhanced_findings, metrics)

            # Get git information
            git_info = self._get_git_info(target_path, commit_hash)

            # Create enhanced report
            report = AIReviewReport(
                id=review_id,
                commit_hash=git_info.get("commit_hash"),
                branch=git_info.get("branch"),
                author=git_info.get("author"),
                timestamp=datetime.utcnow().isoformat(),
                files_analyzed=files_to_analyze,
                findings=enhanced_findings,
                metrics=metrics,
                quality_score=quality_score,
                passed_gates=passed_gates,
                failed_gates=failed_gates,
                ai_insights=ai_insights,
                security_risk_score=security_risk_score,
                performance_impact_score=performance_impact_score,
                maintainability_score=maintainability_score,
                technical_debt_score=technical_debt_score,
                recommended_actions=recommended_actions
            )

            self.logger.info(
                f"Enhanced review {review_id} completed: {len(enhanced_findings)} findings, "
                f"quality score: {quality_score:.2f}, security risk: {security_risk_score:.2f}"
            )

            return report

        except Exception as e:
            self.logger.error(f"Enhanced review failed: {e}")
            raise

    def _discover_files(self, target_path: str) -> List[str]:
        """Discover files for analysis."""
        files = []
        target_path = Path(target_path)

        for pattern_type, patterns in self.config["file_patterns"].items():
            for pattern in patterns:
                files.extend(target_path.rglob(pattern))

        return [str(f) for f in files if f.is_file()]

    def _filter_files(self, files: List[str]) -> List[str]:
        """Filter files based on ignore patterns."""
        ignore_patterns = self.config.get("ignore_patterns", [])
        filtered_files = []

        for file_path in files:
            should_ignore = False
            for pattern in ignore_patterns:
                if self._matches_pattern(file_path, pattern):
                    should_ignore = True
                    break

            if not should_ignore:
                filtered_files.append(file_path)

        return filtered_files

    def _matches_pattern(self, file_path: str, pattern: str) -> bool:
        """Check if file matches pattern."""
        import fnmatch
        file_path = file_path.replace(os.sep, '/')
        pattern = pattern.replace(os.sep, '/')
        return fnmatch.fnmatch(file_path, pattern)

    def _calculate_enhanced_metrics(
        self,
        findings: List[EnhancedReviewFinding],
        ai_insights: Dict[str, Any],
        files: List[str]
    ) -> Dict[str, Any]:
        """Calculate enhanced metrics including AI insights."""
        if not findings:
            return {
                "ai_analysis": {
                    "total_insights": 0,
                    "high_confidence_insights": 0,
                    "vulnerability_predictions": 0,
                    "performance_impacts": 0,
                    "maintainability_issues": 0
                }
            }

        # Aggregate AI insights
        total_insights = sum(len(insights) for insights in ai_insights.values())
        high_confidence = sum(
            len([i for i in insights if i.get('confidence', 0) > 0.8])
            for insights in ai_insights.values()
        )

        vulnerability_predictions = sum(
            len([i for i in insights if i.get('type') == 'vulnerability_prediction'])
            for insights in ai_insights.values()
        )

        performance_impacts = sum(
            len([i for i in insights if i.get('type') == 'performance_impact'])
            for insights in ai_insights.values()
        )

        return {
            "ai_analysis": {
                "total_insights": total_insights,
                "high_confidence_insights": high_confidence,
                "vulnerability_predictions": vulnerability_predictions,
                "performance_impacts": performance_impacts,
                "files_with_insights": len([f for f in ai_insights.values() if f])
            }
        }

    def _calculate_ai_quality_score(
        self,
        findings: List[EnhancedReviewFinding],
        metrics: Dict[str, Any]
    ) -> float:
        """Calculate AI-enhanced quality score."""
        if not findings:
            return 1.0

        # Base quality score
        severity_weights = {"critical": 1.0, "high": 0.8, "medium": 0.5, "low": 0.3, "info": 0.1}

        total_weight = sum(
            severity_weights.get(finding.severity, 0.5) for finding in findings
        )

        base_score = max(0.0, 1.0 - (total_weight / 10))

        # AI confidence adjustment
        ai_confidence_avg = np.mean([
            np.mean([insight.confidence for insight in finding.ai_insights])
            for finding in findings if finding.ai_insights
        ]) if any(finding.ai_insights for finding in findings) else 0.5

        # Adjust score based on AI confidence
        adjusted_score = base_score * (0.5 + 0.5 * ai_confidence_avg)

        return round(adjusted_score, 3)

    def _calculate_security_risk_score(self, findings: List[EnhancedReviewFinding]) -> float:
        """Calculate security risk score based on findings."""
        security_findings = [
            f for f in findings
            if f.category == "security" or any(
                insight.type == AIAnalysisType.VULNERABILITY_PREDICTION
                for insight in f.ai_insights
            )
        ]

        if not security_findings:
            return 0.0

        # Weight by severity and AI confidence
        risk_score = 0.0
        for finding in security_findings:
            severity_weight = {"critical": 1.0, "high": 0.8, "medium": 0.5, "low": 0.2}.get(finding.severity, 0.3)
            ai_confidence = np.mean([insight.confidence for insight in finding.ai_insights]) if finding.ai_insights else 0.5
            risk_score += severity_weight * ai_confidence

        return min(1.0, risk_score / len(security_findings))

    def _calculate_performance_impact_score(self, findings: List[EnhancedReviewFinding]) -> float:
        """Calculate performance impact score."""
        performance_findings = [
            f for f in findings
            if f.category == "performance" or any(
                insight.type == AIAnalysisType.PERFORMANCE_IMPACT
                for insight in f.ai_insights
            )
        ]

        if not performance_findings:
            return 0.0

        impact_score = np.mean([
            np.mean([insight.impact_score for insight in finding.ai_insights])
            for finding in performance_findings if finding.ai_insights
        ]) if performance_findings else 0.0

        return round(impact_score, 3)

    def _calculate_maintainability_score(self, findings: List[EnhancedReviewFinding]) -> float:
        """Calculate maintainability score."""
        maintainability_findings = [
            f for f in findings
            if f.category == "maintainability" or any(
                insight.type == AIAnalysisType.MAINTAINABILITY_SCORE
                for insight in f.ai_insights
            )
        ]

        # Higher is better for maintainability
        if not maintainability_findings:
            return 1.0

        penalty = len(maintainability_findings) / 20  # Penalty for maintenance issues
        return max(0.0, 1.0 - penalty)

    def _calculate_technical_debt_score(self, findings: List[EnhancedReviewFinding]) -> float:
        """Calculate technical debt score."""
        debt_findings = [
            f for f in findings
            if any(
                insight.type == AIAnalysisType.TECHNICAL_DEBT
                for insight in f.ai_insights
            )
        ]

        if not debt_findings:
            return 0.0

        debt_score = np.mean([
            np.mean([insight.impact_score for insight in finding.ai_insights])
            for finding in debt_findings if finding.ai_insights
        ]) if debt_findings else 0.0

        return round(debt_score, 3)

    def _apply_adaptive_quality_gates(
        self,
        findings: List[EnhancedReviewFinding],
        metrics: Dict[str, Any],
        quality_score: float
    ) -> Tuple[List[str], List[str]]:
        """Apply adaptive quality gates that adjust based on project context."""
        gates = self.config.get("quality_gates", {})
        adaptive_config = self.config.get("adaptive_thresholds", {})

        passed_gates = []
        failed_gates = []

        if adaptive_config.get("enabled", True):
            # Adjust thresholds based on project maturity and other factors
            maturity_factor = adaptive_config.get("project_maturity_factor", 1.0)
            velocity_factor = adaptive_config.get("team_velocity_factor", 1.0)

            # Adjust gates based on factors
            adjusted_gates = {}
            for gate, threshold in gates.items():
                if "max_" in gate:
                    adjusted_gates[gate] = int(threshold * maturity_factor)
                elif "min_" in gate:
                    adjusted_gates[gate] = threshold / maturity_factor
                else:
                    adjusted_gates[gate] = threshold
        else:
            adjusted_gates = gates

        # Apply gates
        severity_counts = {}
        for finding in findings:
            severity_counts[finding.severity] = severity_counts.get(finding.severity, 0) + 1

        # Critical findings gate
        critical_count = severity_counts.get("critical", 0)
        max_critical = adjusted_gates.get("max_critical_findings", 0)
        gate_name = f"max_critical_findings_<={max_critical}"
        if critical_count <= max_critical:
            passed_gates.append(gate_name)
        else:
            failed_gates.append(gate_name)

        # Quality score gate
        min_quality = adjusted_gates.get("min_quality_score", 0.8)
        gate_name = f"min_quality_score_>={min_quality}"
        if quality_score >= min_quality:
            passed_gates.append(gate_name)
        else:
            failed_gates.append(gate_name)

        return passed_gates, failed_gates

    def _generate_ai_recommendations(
        self,
        findings: List[EnhancedReviewFinding],
        metrics: Dict[str, Any]
    ) -> List[str]:
        """Generate AI-powered recommendations."""
        recommendations = []

        # Analyze patterns in findings
        if findings:
            # Security recommendations
            security_count = len([f for f in findings if f.category == "security"])
            if security_count > 0:
                recommendations.append(
                    f"Address {security_count} security findings immediately to reduce risk"
                )

            # Performance recommendations
            perf_insights = [
                insight for finding in findings
                for insight in finding.ai_insights
                if insight.type == AIAnalysisType.PERFORMANCE_IMPACT
            ]
            if perf_insights:
                recommendations.append(
                    "Optimize performance bottlenecks identified by AI analysis"
                )

            # Maintainability recommendations
            maint_insights = [
                insight for finding in findings
                for insight in finding.ai_insights
                if insight.type == AIAnalysisType.MAINTAINABILITY_SCORE
            ]
            if maint_insights:
                recommendations.append(
                    "Improve code maintainability by addressing complexity issues"
                )

        # AI-specific recommendations
        ai_metrics = metrics.get("ai_analysis", {})
        if ai_metrics.get("high_confidence_insights", 0) > 5:
            recommendations.append(
                "Review high-confidence AI insights for critical improvement opportunities"
            )

        return recommendations

    def _get_git_info(self, target_path: str, commit_hash: Optional[str]) -> Dict[str, str]:
        """Get git repository information."""
        git_info = {}

        try:
            original_cwd = os.getcwd()
            os.chdir(target_path)

            if not commit_hash:
                result = subprocess.run(
                    ["git", "rev-parse", "HEAD"],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                if result.returncode == 0:
                    git_info["commit_hash"] = result.stdout.strip()
            else:
                git_info["commit_hash"] = commit_hash

            result = subprocess.run(
                ["git", "branch", "--show-current"],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0:
                git_info["branch"] = result.stdout.strip()

            if git_info.get("commit_hash"):
                result = subprocess.run(
                    ["git", "show", "-s", "--format=%an <%ae>", git_info["commit_hash"]],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                if result.returncode == 0:
                    git_info["author"] = result.stdout.strip()

        except Exception as e:
            self.logger.debug(f"Could not extract git info: {e}")
        finally:
            os.chdir(original_cwd)

        return git_info