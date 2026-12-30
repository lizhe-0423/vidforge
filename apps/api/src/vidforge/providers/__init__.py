"""可插拔模型适配层（工厂 + 注册表模式）：涵盖视频引擎与关键帧生图引擎。"""

from vidforge.providers.base import (
    DirectorProvider,
    ProviderRegistry,
    VideoGenerationRequest,
    VideoGenerationResult,
    VideoProvider,
)
from vidforge.providers.image_base import (
    ImageProvider,
    ImageProviderRegistry,
    KeyframeRequest,
    KeyframeResult,
)
from vidforge.providers.image_builtin import (
    LocalStudioImageProvider,
    NanoBananaImageProvider,
    SeedreamImageProvider,
)
from vidforge.providers.kling import KlingProvider
from vidforge.providers.local_studio import LocalStudioProvider
from vidforge.providers.seedance import SeedanceProvider
from vidforge.providers.tts_base import TtsProvider, TtsProviderRegistry, TtsRequest, TtsResult
from vidforge.providers.tts_builtin import EdgeTtsProvider
from vidforge.providers.veo31 import Veo31FastProvider, Veo31LiteProvider

__all__ = [
    "DirectorProvider",
    "EdgeTtsProvider",
    "ImageProvider",
    "ImageProviderRegistry",
    "KeyframeRequest",
    "KeyframeResult",
    "KlingProvider",
    "LocalStudioImageProvider",
    "LocalStudioProvider",
    "NanoBananaImageProvider",
    "ProviderRegistry",
    "SeedanceProvider",
    "SeedreamImageProvider",
    "TtsProvider",
    "TtsProviderRegistry",
    "TtsRequest",
    "TtsResult",
    "Veo31FastProvider",
    "Veo31LiteProvider",
    "VideoGenerationRequest",
    "VideoGenerationResult",
    "VideoProvider",
]
