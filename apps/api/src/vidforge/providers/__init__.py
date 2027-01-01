"""可插拔模型适配层（工厂 + 注册表模式）：涵盖视频引擎、关键帧生图、OpenRouter 网关与配音引擎。"""

from vidforge.providers.base import (
    BillableSubmitAmbiguousError,
    DirectorProvider,
    ProviderJobRejectedError,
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
    OrientationMismatchError,
    ensure_image_orientation,
)
from vidforge.providers.image_builtin import (
    LocalStudioImageProvider,
    NanoBanana3ImageProvider,
    NanoBananaImageProvider,
    Seedream55ImageProvider,
    SeedreamImageProvider,
)
from vidforge.providers.kling import KlingProvider
from vidforge.providers.local_studio import LocalStudioProvider
from vidforge.providers.openrouter import (
    OpenRouterGptImage2Provider,
    OpenRouterHailuo3MaxProvider,
    OpenRouterHappyWanProvider,
    OpenRouterNanoBanana3Provider,
    OpenRouterOmni12Provider,
    OpenRouterSeedance20Provider,
    OpenRouterVeo31LiteProvider,
)
from vidforge.providers.seedance import Seedance26Provider, SeedanceProvider
from vidforge.providers.tts_base import TtsProvider, TtsProviderRegistry, TtsRequest, TtsResult
from vidforge.providers.tts_builtin import EdgeTtsProvider
from vidforge.providers.veo31 import (
    Omni12FlashProvider,
    Veo31FastProvider,
    Veo31LiteProvider,
)

__all__ = [
    "BillableSubmitAmbiguousError",
    "DirectorProvider",
    "EdgeTtsProvider",
    "ImageProvider",
    "ImageProviderRegistry",
    "KeyframeRequest",
    "KeyframeResult",
    "KlingProvider",
    "LocalStudioImageProvider",
    "LocalStudioProvider",
    "NanoBanana3ImageProvider",
    "NanoBananaImageProvider",
    "Omni12FlashProvider",
    "OpenRouterGptImage2Provider",
    "OpenRouterHailuo3MaxProvider",
    "OpenRouterHappyWanProvider",
    "OpenRouterNanoBanana3Provider",
    "OpenRouterOmni12Provider",
    "OpenRouterSeedance20Provider",
    "OpenRouterVeo31LiteProvider",
    "OrientationMismatchError",
    "ProviderJobRejectedError",
    "ProviderRegistry",
    "Seedance26Provider",
    "SeedanceProvider",
    "Seedream55ImageProvider",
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
    "ensure_image_orientation",
]
