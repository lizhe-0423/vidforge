from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from vidforge.core.storage import MediaStorage
from vidforge.domain.schemas import AspectRatio, ShotSpec, VariantOutput


@dataclass
class RenderContext:
    project_id: str
    title: str
    aspect_ratio: AspectRatio
    shots: list[ShotSpec]
    storage: MediaStorage
    variant_count: int = 3
    burn_subtitles: bool = True
    enable_hud_shell: bool = False
    bgm_mood: str = "upbeat"
    use_tts_audio: bool = True


@dataclass
class RenderArtifact:
    master_path: Path
    master_url: str
    duration_sec: float
    variants: list[VariantOutput] = field(default_factory=list)


class VideoComposer(ABC):
    """Abstract video composer allowing Decorator post-processing layers."""

    @abstractmethod
    async def render(self, ctx: RenderContext) -> RenderArtifact:
        """Assemble shots into a playable video artifact."""
