"""多厂商模型适配层抽象、防重复扣费异常体系与工厂注册表。

横向扩展指南：
    新增视频模型厂商时，继承 :class:`VideoProvider` 实现异步 ``generate`` 方法
    （可选实现 ``resume`` 支持外部任务断点续查），并添加 ``@ProviderRegistry.register``，
    系统将自动接入后台管理配置、账本记录与装饰器增强链。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from vidforge.core.storage import MediaStorage
from vidforge.domain.schemas import AspectRatio, ProviderMeta, QaResult, Storyboard, ViralRecipe

SubmitCallback = Callable[[str], Awaitable[None]]


class ProviderJobRejectedError(RuntimeError):
    """远端模型明确拒绝（4xx 参数/风控错误或任务终态失败），禁止盲目重试。"""


class BillableSubmitAmbiguousError(RuntimeError):
    """计费创建请求（POST）在网络层超时或断连，任务可能已在远端扣费创建，严禁自动重提。"""


@dataclass
class VideoGenerationRequest:
    """标准化视频生成入参，屏蔽不同厂商底层接口字段差异。"""

    shot_id: str
    prompt: str
    duration_sec: float
    aspect_ratio: AspectRatio = "9:16"
    language: str = "English"
    reference_image_paths: list[Path] = field(default_factory=list)
    first_frame_path: Path | None = None
    last_frame_path: Path | None = None
    version: int = 1
    title: str = ""
    subtitle_hint: str = ""
    resolution: str = "720p"
    draft_mode: bool = False
    draft_task_id: str | None = None
    project_id: str = ""
    on_submit: SubmitCallback | None = None


@dataclass
class VideoGenerationResult:
    video_path: Path
    video_url: str
    provider_id: str
    duration_sec: float
    cost_cny: float = 0.0
    elapsed_sec: float = 0.0
    qa: QaResult | None = None
    external_job_id: str = ""
    is_draft: bool = False
    cache_hit: bool = False


class VideoProvider(ABC):
    """Abstract video generation provider supporting horizontal vendor expansion."""

    provider_id: str
    display_name: str
    vendor: str
    tagline: str
    badge: str = ""
    supports_reference_images: bool = True
    supports_first_last_frame: bool = False
    supports_native_audio: bool = False
    supports_draft_to_final: bool = False
    supports_resume: bool = False
    price_per_sec_cny: float = 0.0

    def __init__(self, storage: MediaStorage, credentials: dict[str, Any]) -> None:
        self.storage = storage
        self.credentials = credentials

    def is_configured(self) -> bool:
        return True

    def metadata(self) -> ProviderMeta:
        return ProviderMeta(
            id=self.provider_id,
            name=self.display_name,
            vendor=self.vendor,
            tagline=self.tagline,
            badge=self.badge,
            supports_reference_images=self.supports_reference_images,
            supports_first_last_frame=self.supports_first_last_frame,
            supports_native_audio=self.supports_native_audio,
            price_per_sec_cny=self.price_per_sec_cny,
            configured=self.is_configured(),
        )

    @abstractmethod
    async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
        """Generate a single video shot and persist it to MediaStorage."""

    async def resume(
        self,
        external_job_id: str,
        request: VideoGenerationRequest,
    ) -> VideoGenerationResult:
        """零重复扣费断点续查：使用已持久化的远端任务 ID 继续轮询并下载成片。"""

        raise NotImplementedError(f"{self.display_name} 暂不支持远端任务断点续查: {external_job_id}")


class DirectorProvider(ABC):
    """Multimodal director responsible for viral recipe extraction, storyboarding, and VLM QA."""

    @abstractmethod
    async def analyze_reference_video(
        self,
        title: str,
        video_path: Path | None,
        source_url: str = "",
    ) -> ViralRecipe:
        """Deconstruct a reference viral video into a reusable ViralRecipe."""

    @abstractmethod
    async def refine_storyboard(
        self,
        brief: str,
        base_storyboard: Storyboard,
        recipe: ViralRecipe | None = None,
    ) -> Storyboard:
        """Fill structured copy and visual directions without breaking template constraints."""

    @abstractmethod
    async def evaluate_shot_frames(
        self,
        frame_paths: list[Path],
        expected_prompt: str,
    ) -> QaResult:
        """Run VLM visual inspection on sampled frames of a generated shot."""


class ProviderRegistry:
    """Factory + Registry for pluggable video providers."""

    _providers: dict[str, type[VideoProvider]] = {}

    @classmethod
    def register(cls, provider_cls: type[VideoProvider]) -> type[VideoProvider]:
        cls._providers[provider_cls.provider_id] = provider_cls
        return provider_cls

    @classmethod
    def create(
        cls,
        provider_id: str,
        storage: MediaStorage,
        credentials: dict[str, Any],
    ) -> VideoProvider:
        provider_cls = cls._providers.get(provider_id)
        if provider_cls is None:
            raise ValueError(f"Unknown video provider: {provider_id}")
        return provider_cls(storage=storage, credentials=credentials)

    @classmethod
    def list_metadata(
        cls,
        storage: MediaStorage,
        credentials: dict[str, Any],
    ) -> list[ProviderMeta]:
        items: list[ProviderMeta] = []
        for provider_cls in cls._providers.values():
            instance = provider_cls(storage=storage, credentials=credentials)
            items.append(instance.metadata())
        return items

    @classmethod
    def register_custom(cls, provider_id: str) -> Callable[[type[VideoProvider]], type[VideoProvider]]:
        def _decorator(provider_cls: type[VideoProvider]) -> type[VideoProvider]:
            provider_cls.provider_id = provider_id
            cls._providers[provider_id] = provider_cls
            return provider_cls

        return _decorator
