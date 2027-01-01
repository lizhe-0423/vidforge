"""关键帧生图融合引擎抽象、画幅方向守卫（Orientation Guard）与工厂注册表。

对应大厂三段式制片流中的「关键帧先行（Image-First）」层：
    先将主体参考图融合进每一镜的场景中生成高清静态首帧图，自动执行画幅方向守卫校验，
    防止多模态模型静默翻转横竖比例，确认画质与构图后再进入视频模型。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from vidforge.core.storage import MediaStorage
from vidforge.domain.schemas import AspectRatio, ImageProviderMeta

TARGET_RATIO_VALUES: dict[AspectRatio, float] = {
    "16:9": 16.0 / 9.0,
    "9:16": 9.0 / 16.0,
    "1:1": 1.0,
}


class OrientationMismatchError(RuntimeError):
    """生成图像实际横竖方向与目标画幅不符，触发守卫告警。"""


def ensure_image_orientation(
    image_path: Path,
    aspect_ratio: AspectRatio,
    *,
    strict: bool = False,
) -> bool:
    """画幅方向守卫：检测生图模型是否静默翻转横竖比例，并在非严格模式下无损居中纠偏。

    Returns:
        ``True`` 表示原始图像方向正确无需纠偏；``False`` 表示已触发自动居中裁切纠偏。
    """

    if not image_path.exists():
        return True

    with Image.open(image_path) as img:
        width, height = img.size
        if width <= 0 or height <= 0:
            return True
        actual_ratio = width / height
        target_ratio = TARGET_RATIO_VALUES[aspect_ratio]

        mismatch = False
        if aspect_ratio == "16:9" and width < height:
            mismatch = True
        elif aspect_ratio == "9:16" and height < width:
            mismatch = True
        elif aspect_ratio == "1:1" and not (0.82 <= actual_ratio <= 1.22):
            mismatch = True
        elif abs(actual_ratio - target_ratio) / target_ratio > 0.25:
            mismatch = True

        if not mismatch:
            return True
        if strict:
            raise OrientationMismatchError(
                f"画幅方向校验未通过：期望 {aspect_ratio}，实际输出 {width}x{height}"
            )

        # 计算保持最大有效像素且偶数对齐的目标尺寸，居中 Lanczos 裁切纠偏
        if target_ratio >= 1.0:
            out_w = max(512, width)
            out_h = max(288, int(round(out_w / target_ratio)))
            if out_h > height and height >= 512:
                out_h = height
                out_w = int(round(out_h * target_ratio))
        else:
            out_h = max(512, height)
            out_w = max(288, int(round(out_h * target_ratio)))
            if out_w > width and width >= 512:
                out_w = width
                out_h = int(round(out_w / target_ratio))
        out_w = max(2, out_w - (out_w % 2))
        out_h = max(2, out_h - (out_h % 2))

        preserve_alpha = img.mode in ("RGBA", "LA")
        converted = img.convert("RGBA" if preserve_alpha else "RGB")
        fitted = ImageOps.fit(converted, (out_w, out_h), method=Image.Resampling.LANCZOS)
        fmt = "PNG" if preserve_alpha or image_path.suffix.lower() == ".png" else "JPEG"
        fitted.save(image_path, format=fmt)
        return False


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
    transparent_background: bool = False
    enforce_orientation: bool = True
    num_candidates: int = 1


@dataclass
class KeyframeResult:
    """关键首帧图生成产物。"""

    image_path: Path
    image_url: str
    provider_id: str
    cost_cny: float = 0.0
    orientation_adjusted: bool = False
    candidate_scores: list[float] = field(default_factory=list)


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
