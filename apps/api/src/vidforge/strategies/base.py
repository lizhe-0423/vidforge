"""镜头创作手法策略抽象与注册表。

横向扩展指南：
    新增生成手法（如数字人口播、局部重绘等）时，实现 :class:`CreationStrategy`
    并标注 ``@StrategyRegistry.register``，即可在任意母版分镜中通过 ``strategy_id`` 引用。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from vidforge.core.storage import MediaStorage
from vidforge.domain.schemas import AspectRatio, AssetItem, ShotSourceType, ShotSpec, StrategyMeta
from vidforge.providers.base import VideoGenerationResult, VideoProvider


@dataclass
class ShotExecutionContext:
    """单个镜头执行时所需的上下文依赖集合。"""

    shot: ShotSpec
    aspect_ratio: AspectRatio
    language: str
    storage: MediaStorage
    provider: VideoProvider
    assets_by_id: dict[str, AssetItem]
    first_frame_override: Path | None = None
    project_id: str = ""
    draft_mode: bool = False
    draft_task_id: str | None = None
    resolution: str = "720p"

    def resolve_first_frame(self) -> Path | None:
        """优先使用尾帧接力帧，其次使用本镜锁定的高清首帧关键图。"""

        if self.first_frame_override and self.first_frame_override.exists():
            return self.first_frame_override
        if self.shot.keyframe_path:
            kf = Path(self.shot.keyframe_path)
            if kf.exists():
                return kf
        return None

    def resolve_reference_images(self) -> list[Path]:
        paths: list[Path] = []
        for aid in self.shot.reference_image_ids:
            asset = self.assets_by_id.get(aid)
            if asset and asset.kind == "product_image":
                p = Path(asset.file_path)
                if p.exists():
                    paths.append(p)
        if not paths:
            for asset in self.assets_by_id.values():
                if asset.kind == "product_image":
                    p = Path(asset.file_path)
                    if p.exists():
                        paths.append(p)
        return paths[:3]

    def resolve_real_clip(self) -> Path | None:
        if self.shot.real_clip_asset_id:
            asset = self.assets_by_id.get(self.shot.real_clip_asset_id)
            if asset and Path(asset.file_path).exists():
                return Path(asset.file_path)
        for asset in self.assets_by_id.values():
            if asset.kind == "real_clip" and Path(asset.file_path).exists():
                return Path(asset.file_path)
        return None


class CreationStrategy(ABC):
    """Strategy interface for distinct shot creation methods."""

    strategy_id: str
    display_name: str
    source_type: ShotSourceType
    summary: str

    def metadata(self) -> StrategyMeta:
        return StrategyMeta(
            id=self.strategy_id,
            name=self.display_name,
            source_type=self.source_type,
            summary=self.summary,
        )

    @abstractmethod
    async def execute(self, ctx: ShotExecutionContext) -> VideoGenerationResult:
        """Produce a concrete shot clip according to this creation strategy."""


class StrategyRegistry:
    """Registry + Factory for horizontally extensible creation strategies."""

    _strategies: dict[str, type[CreationStrategy]] = {}

    @classmethod
    def register(cls, strategy_cls: type[CreationStrategy]) -> type[CreationStrategy]:
        cls._strategies[strategy_cls.strategy_id] = strategy_cls
        return strategy_cls

    @classmethod
    def create(cls, strategy_id: str) -> CreationStrategy:
        strategy_cls = cls._strategies.get(strategy_id)
        if strategy_cls is None:
            raise ValueError(f"Unknown creation strategy: {strategy_id}")
        return strategy_cls()

    @classmethod
    def list_metadata(cls) -> list[StrategyMeta]:
        return [strategy_cls().metadata() for strategy_cls in cls._strategies.values()]
