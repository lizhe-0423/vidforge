"""Creation strategies managed via Strategy + Registry pattern."""

from vidforge.strategies.base import CreationStrategy, ShotExecutionContext, StrategyRegistry
from vidforge.strategies.builtin import (
    CodeCtaStrategy,
    FirstLastFrameStrategy,
    InteractiveShellStrategy,
    RealClipStrategy,
    ReferenceI2VStrategy,
)

__all__ = [
    "CodeCtaStrategy",
    "CreationStrategy",
    "FirstLastFrameStrategy",
    "InteractiveShellStrategy",
    "RealClipStrategy",
    "ReferenceI2VStrategy",
    "ShotExecutionContext",
    "StrategyRegistry",
]
