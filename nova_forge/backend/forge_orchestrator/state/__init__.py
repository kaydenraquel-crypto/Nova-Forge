"""
Nova Forge Workflow State Management Module

Provides advanced workflow state management with distributed persistence,
automatic checkpointing, and crash recovery capabilities.
"""

from .state_machine import StateMachine, WorkflowState, StateTransition, StateTransitionResult
from .checkpoint_manager import CheckpointManager, Checkpoint, CheckpointStrategy, CheckpointMetadata
from .recovery_engine import RecoveryEngine, RecoveryStrategy, RecoveryResult, RecoveryPlan
from .state_serializer import StateSerializer, SerializationFormat, SerializationResult

__all__ = [
    'StateMachine',
    'WorkflowState',
    'StateTransition',
    'StateTransitionResult',
    'CheckpointManager',
    'Checkpoint',
    'CheckpointStrategy',
    'CheckpointMetadata',
    'RecoveryEngine',
    'RecoveryStrategy',
    'RecoveryResult',
    'RecoveryPlan',
    'StateSerializer',
    'SerializationFormat',
    'SerializationResult'
]