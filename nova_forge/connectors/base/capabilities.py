"""
Connector Capabilities Management for Nova Forge

Defines and manages capabilities for different agent types,
enabling dynamic feature discovery and capability matching.
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Set, Optional, Any, Callable
from enum import Enum, auto
import json

logger = logging.getLogger(__name__)


class CapabilityType(Enum):
    """Types of capabilities"""
    LANGUAGE = "language"           # Programming languages
    FRAMEWORK = "framework"         # Frameworks and libraries
    TOOL = "tool"                  # Development tools
    OPERATION = "operation"        # Operations (read, write, execute, etc.)
    DOMAIN = "domain"              # Domain expertise
    FEATURE = "feature"            # Special features
    PROTOCOL = "protocol"          # Communication protocols


class CapabilityLevel(Enum):
    """Capability proficiency levels"""
    BASIC = 1
    INTERMEDIATE = 2
    ADVANCED = 3
    EXPERT = 4


@dataclass
class Capability:
    """Individual capability definition"""
    name: str
    type: CapabilityType
    level: CapabilityLevel = CapabilityLevel.INTERMEDIATE
    version: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    validators: List[Callable] = field(default_factory=list)

    def matches(self, requirement: 'Capability') -> bool:
        """
        Check if this capability matches a requirement.

        Args:
            requirement: Required capability

        Returns:
            True if capability matches requirement
        """
        # Name and type must match
        if self.name != requirement.name or self.type != requirement.type:
            return False

        # Level must be equal or higher
        if self.level.value < requirement.level.value:
            return False

        # Version check if specified
        if requirement.version and self.version != requirement.version:
            return False

        # Metadata checks
        for key, value in requirement.metadata.items():
            if key not in self.metadata or self.metadata[key] != value:
                return False

        return True

    def to_dict(self) -> Dict[str, Any]:
        """Convert capability to dictionary"""
        return {
            "name": self.name,
            "type": self.type.value,
            "level": self.level.value,
            "version": self.version,
            "metadata": self.metadata
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Capability':
        """Create capability from dictionary"""
        return cls(
            name=data["name"],
            type=CapabilityType(data["type"]),
            level=CapabilityLevel(data.get("level", 2)),
            version=data.get("version"),
            metadata=data.get("metadata", {})
        )


@dataclass
class CapabilitySet:
    """Collection of capabilities for an agent"""
    agent_type: str
    capabilities: List[Capability] = field(default_factory=list)
    requirements: List[Capability] = field(default_factory=list)

    # Indexes for fast lookup
    _by_type: Dict[CapabilityType, List[Capability]] = field(default_factory=dict)
    _by_name: Dict[str, Capability] = field(default_factory=dict)

    def __post_init__(self):
        """Build indexes after initialization"""
        self._rebuild_indexes()

    def _rebuild_indexes(self) -> None:
        """Rebuild capability indexes"""
        self._by_type.clear()
        self._by_name.clear()

        for cap in self.capabilities:
            # Type index
            if cap.type not in self._by_type:
                self._by_type[cap.type] = []
            self._by_type[cap.type].append(cap)

            # Name index
            self._by_name[cap.name] = cap

    def add_capability(self, capability: Capability) -> None:
        """Add a capability to the set"""
        self.capabilities.append(capability)

        # Update indexes
        if capability.type not in self._by_type:
            self._by_type[capability.type] = []
        self._by_type[capability.type].append(capability)
        self._by_name[capability.name] = capability

    def remove_capability(self, name: str) -> None:
        """Remove a capability by name"""
        if name in self._by_name:
            cap = self._by_name[name]
            self.capabilities.remove(cap)
            self._by_type[cap.type].remove(cap)
            del self._by_name[name]

    def has_capability(self, name: str) -> bool:
        """Check if capability exists"""
        return name in self._by_name

    def get_capability(self, name: str) -> Optional[Capability]:
        """Get capability by name"""
        return self._by_name.get(name)

    def get_by_type(self, cap_type: CapabilityType) -> List[Capability]:
        """Get all capabilities of a specific type"""
        return self._by_type.get(cap_type, [])

    def matches_requirements(self, requirements: List[Capability]) -> bool:
        """
        Check if this capability set meets requirements.

        Args:
            requirements: List of required capabilities

        Returns:
            True if all requirements are met
        """
        for req in requirements:
            # Find matching capability
            cap = self._by_name.get(req.name)
            if not cap or not cap.matches(req):
                return False
        return True

    def get_missing_requirements(self, requirements: List[Capability]) -> List[Capability]:
        """
        Get list of unmet requirements.

        Args:
            requirements: List of required capabilities

        Returns:
            List of missing capabilities
        """
        missing = []
        for req in requirements:
            cap = self._by_name.get(req.name)
            if not cap or not cap.matches(req):
                missing.append(req)
        return missing

    def to_dict(self) -> Dict[str, Any]:
        """Convert capability set to dictionary"""
        return {
            "agent_type": self.agent_type,
            "capabilities": [cap.to_dict() for cap in self.capabilities],
            "requirements": [req.to_dict() for req in self.requirements]
        }


class CapabilityMatcher:
    """Matches capabilities between agents and requirements"""

    @staticmethod
    def find_best_match(
        required: List[Capability],
        available_sets: List[CapabilitySet]
    ) -> Optional[CapabilitySet]:
        """
        Find the best matching capability set for requirements.

        Args:
            required: List of required capabilities
            available_sets: List of available capability sets

        Returns:
            Best matching capability set or None
        """
        matches = []

        for cap_set in available_sets:
            if cap_set.matches_requirements(required):
                # Calculate match score
                score = CapabilityMatcher._calculate_match_score(required, cap_set)
                matches.append((score, cap_set))

        if not matches:
            return None

        # Return highest scoring match
        matches.sort(key=lambda x: x[0], reverse=True)
        return matches[0][1]

    @staticmethod
    def _calculate_match_score(
        required: List[Capability],
        cap_set: CapabilitySet
    ) -> float:
        """
        Calculate match score for a capability set.

        Higher scores indicate better matches.

        Args:
            required: Required capabilities
            cap_set: Capability set to score

        Returns:
            Match score
        """
        score = 0.0

        for req in required:
            cap = cap_set.get_capability(req.name)
            if cap:
                # Base score for having the capability
                score += 1.0

                # Bonus for higher level
                level_diff = cap.level.value - req.level.value
                score += level_diff * 0.25

                # Bonus for exact version match
                if req.version and cap.version == req.version:
                    score += 0.5

        # Bonus for having additional capabilities
        extra_caps = len(cap_set.capabilities) - len(required)
        score += extra_caps * 0.1

        return score


# Predefined capability sets for different agent types

def get_claude_capabilities() -> CapabilitySet:
    """Get Claude agent capabilities"""
    cap_set = CapabilitySet(agent_type="claude")

    # Language capabilities
    languages = [
        ("python", CapabilityLevel.EXPERT),
        ("javascript", CapabilityLevel.EXPERT),
        ("typescript", CapabilityLevel.EXPERT),
        ("java", CapabilityLevel.ADVANCED),
        ("go", CapabilityLevel.ADVANCED),
        ("rust", CapabilityLevel.INTERMEDIATE),
        ("sql", CapabilityLevel.EXPERT),
    ]

    for lang, level in languages:
        cap_set.add_capability(Capability(
            name=lang,
            type=CapabilityType.LANGUAGE,
            level=level
        ))

    # Framework capabilities
    frameworks = [
        ("fastapi", CapabilityLevel.EXPERT),
        ("django", CapabilityLevel.ADVANCED),
        ("react", CapabilityLevel.ADVANCED),
        ("kubernetes", CapabilityLevel.EXPERT),
        ("docker", CapabilityLevel.EXPERT),
    ]

    for framework, level in frameworks:
        cap_set.add_capability(Capability(
            name=framework,
            type=CapabilityType.FRAMEWORK,
            level=level
        ))

    # Operation capabilities
    operations = [
        ("architecture_design", CapabilityLevel.EXPERT),
        ("api_design", CapabilityLevel.EXPERT),
        ("system_design", CapabilityLevel.EXPERT),
        ("code_review", CapabilityLevel.EXPERT),
        ("documentation", CapabilityLevel.EXPERT),
    ]

    for op, level in operations:
        cap_set.add_capability(Capability(
            name=op,
            type=CapabilityType.OPERATION,
            level=level
        ))

    # Special features
    cap_set.add_capability(Capability(
        name="complex_reasoning",
        type=CapabilityType.FEATURE,
        level=CapabilityLevel.EXPERT
    ))

    cap_set.add_capability(Capability(
        name="long_context",
        type=CapabilityType.FEATURE,
        level=CapabilityLevel.EXPERT,
        metadata={"context_window": 200000}
    ))

    return cap_set


def get_codex_capabilities() -> CapabilitySet:
    """Get Codex agent capabilities"""
    cap_set = CapabilitySet(agent_type="codex")

    # Language capabilities
    languages = [
        ("python", CapabilityLevel.EXPERT),
        ("javascript", CapabilityLevel.EXPERT),
        ("typescript", CapabilityLevel.EXPERT),
        ("go", CapabilityLevel.EXPERT),
        ("rust", CapabilityLevel.ADVANCED),
        ("c++", CapabilityLevel.ADVANCED),
    ]

    for lang, level in languages:
        cap_set.add_capability(Capability(
            name=lang,
            type=CapabilityType.LANGUAGE,
            level=level
        ))

    # Operation capabilities
    operations = [
        ("code_generation", CapabilityLevel.EXPERT),
        ("code_completion", CapabilityLevel.EXPERT),
        ("refactoring", CapabilityLevel.EXPERT),
        ("optimization", CapabilityLevel.EXPERT),
        ("debugging", CapabilityLevel.ADVANCED),
    ]

    for op, level in operations:
        cap_set.add_capability(Capability(
            name=op,
            type=CapabilityType.OPERATION,
            level=level
        ))

    # Special features
    cap_set.add_capability(Capability(
        name="fast_generation",
        type=CapabilityType.FEATURE,
        level=CapabilityLevel.EXPERT
    ))

    cap_set.add_capability(Capability(
        name="multi_file_context",
        type=CapabilityType.FEATURE,
        level=CapabilityLevel.EXPERT
    ))

    return cap_set


def get_gemini_capabilities() -> CapabilitySet:
    """Get Gemini agent capabilities"""
    cap_set = CapabilitySet(agent_type="gemini")

    # Language capabilities
    languages = [
        ("python", CapabilityLevel.ADVANCED),
        ("javascript", CapabilityLevel.ADVANCED),
        ("java", CapabilityLevel.EXPERT),
        ("kotlin", CapabilityLevel.ADVANCED),
    ]

    for lang, level in languages:
        cap_set.add_capability(Capability(
            name=lang,
            type=CapabilityType.LANGUAGE,
            level=level
        ))

    # Operation capabilities
    operations = [
        ("testing", CapabilityLevel.EXPERT),
        ("security_audit", CapabilityLevel.EXPERT),
        ("documentation", CapabilityLevel.ADVANCED),
        ("analysis", CapabilityLevel.EXPERT),
        ("quality_assurance", CapabilityLevel.EXPERT),
    ]

    for op, level in operations:
        cap_set.add_capability(Capability(
            name=op,
            type=CapabilityType.OPERATION,
            level=level
        ))

    # Special features
    cap_set.add_capability(Capability(
        name="multimodal",
        type=CapabilityType.FEATURE,
        level=CapabilityLevel.EXPERT
    ))

    cap_set.add_capability(Capability(
        name="long_context",
        type=CapabilityType.FEATURE,
        level=CapabilityLevel.ADVANCED,
        metadata={"context_window": 1000000}
    ))

    return cap_set


def get_cursor_capabilities() -> CapabilitySet:
    """Get Cursor agent capabilities"""
    cap_set = CapabilitySet(agent_type="cursor")

    # Language capabilities
    languages = [
        ("javascript", CapabilityLevel.EXPERT),
        ("typescript", CapabilityLevel.EXPERT),
        ("html", CapabilityLevel.EXPERT),
        ("css", CapabilityLevel.EXPERT),
        ("react", CapabilityLevel.EXPERT),
    ]

    for lang, level in languages:
        cap_set.add_capability(Capability(
            name=lang,
            type=CapabilityType.LANGUAGE,
            level=level
        ))

    # Operation capabilities
    operations = [
        ("ui_development", CapabilityLevel.EXPERT),
        ("frontend_development", CapabilityLevel.EXPERT),
        ("component_design", CapabilityLevel.EXPERT),
    ]

    for op, level in operations:
        cap_set.add_capability(Capability(
            name=op,
            type=CapabilityType.OPERATION,
            level=level
        ))

    # Special features
    cap_set.add_capability(Capability(
        name="ide_integration",
        type=CapabilityType.FEATURE,
        level=CapabilityLevel.EXPERT
    ))

    return cap_set


def get_aider_capabilities() -> CapabilitySet:
    """Get Aider agent capabilities"""
    cap_set = CapabilitySet(agent_type="aider")

    # Operation capabilities
    operations = [
        ("git_operations", CapabilityLevel.EXPERT),
        ("file_management", CapabilityLevel.EXPERT),
        ("refactoring", CapabilityLevel.EXPERT),
        ("migration", CapabilityLevel.EXPERT),
        ("code_modification", CapabilityLevel.EXPERT),
    ]

    for op, level in operations:
        cap_set.add_capability(Capability(
            name=op,
            type=CapabilityType.OPERATION,
            level=level
        ))

    # Tool capabilities
    cap_set.add_capability(Capability(
        name="git",
        type=CapabilityType.TOOL,
        level=CapabilityLevel.EXPERT
    ))

    # Special features
    cap_set.add_capability(Capability(
        name="local_execution",
        type=CapabilityType.FEATURE,
        level=CapabilityLevel.EXPERT
    ))

    return cap_set


# Capability registry
AGENT_CAPABILITIES = {
    "claude": get_claude_capabilities,
    "codex": get_codex_capabilities,
    "gemini": get_gemini_capabilities,
    "cursor": get_cursor_capabilities,
    "aider": get_aider_capabilities,
}


def get_agent_capabilities(agent_type: str) -> Optional[CapabilitySet]:
    """
    Get predefined capabilities for an agent type.

    Args:
        agent_type: Type of agent

    Returns:
        CapabilitySet or None if not found
    """
    if agent_type in AGENT_CAPABILITIES:
        return AGENT_CAPABILITIES[agent_type]()
    return None