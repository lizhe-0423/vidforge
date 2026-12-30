"""关键帧生图融合引擎抽象与工厂注册表。

对应大厂三段式制片流中的「关键帧先行（Image-First）」层：
    先将主体参考图融合进每一镜的场景中生成高清静态首帧图，确认画质与构图后再进入视频模型，
    避免直接文生视频导致的画质飘移与成本浪费。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from vidforge.core.storage import MediaStorage
from vidforge.domain.schemas import AspectRatio, ImageProviderMeta


@dataclass
class KeyframeRequest:
    """关键首帧图生成标准入参。"""

    shot_id: str
    prompt: str
    aspect_ratio: AspectRatio = "9:16"
    reference_image_paths: list[Path] = field(default_factory=list)
    version: int = 1
    title: str = ""
    act: str = ""


@dataclass
class KeyframeResult:
    """关键首帧图生成产物。"""

    image_path: Path
    image_url: str
    provider_id: str
    cost_cny: float = 0.0


class ImageProvider(ABC):
    """可插拔关键帧生图引擎抽象基类。"""

    provider_id: str
    display_name: str
    vendor: str
    tagline: str
    badge: str = ""
    price_per_image_cny: float = 0.0

    def __init__(self, storage: MediaStorage, credentials: dict[str, Any]) -> None:
        self.storage = storage
        self.credentials = credentials

    def is_configured(self) -> bool:
        return True

    def metadata(self) -> ImageProviderMeta:
        return ImageProviderMeta(
            id=self.provider_id,
            name=self.display_name,
            vendor=self.vendor,
            tagline=self.tagline,
            badge=self.badge,
            price_per_image_cny=self.price_per_image_cny,
            configured=self.is_configured(),
        )

    @abstractmethod
    async def generate_keyframe(self, request: KeyframeRequest) -> KeyframeResult:
        """结合主体参考图生成单镜高清首帧 PNG 或 JPEG。"""


class ImageProviderRegistry:
    """关键帧生图引擎工厂与注册表。"""

    _providers: dict[str, type[ImageProvider]] = {}

    @classmethod
    def register(cls, provider_cls: type[ImageProvider]) -> type[ImageProvider]:
        cls._providers[provider_cls.provider_id] = provider_cls
        return provider_cls

    @classmethod
    def create(
        cls,
        provider_id: str,
        storage: MediaStorage,
        credentials: dict[str, Any],
    ) -> ImageProvider:
        provider_cls = cls._providers.get(provider_id)
        if provider_cls is None:
            raise ValueError(f"Unknown image provider: {provider_id}")
        return provider_cls(storage=storage, credentials=credentials)

    @classmethod
    def list_metadata(
        cls,
        storage: MediaStorage,
        credentials: dict[str, Any],
    ) -> list[ImageProviderMeta]:
        return [
            provider_cls(storage=storage, credentials=credentials).metadata()
            for provider_cls in cls._providers.values()
        ]
