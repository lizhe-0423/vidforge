"""Golden video templates managed via Factory + Registry pattern."""

from vidforge.templates.base import TemplateRegistry, VideoTemplate
from vidforge.templates.builtin import (
    HookMixTemplate,
    InteractiveShellTemplate,
    PartExplainerTemplate,
    ViralRemakeTemplate,
)

__all__ = [
    "HookMixTemplate",
    "InteractiveShellTemplate",
    "PartExplainerTemplate",
    "TemplateRegistry",
    "VideoTemplate",
    "ViralRemakeTemplate",
]
