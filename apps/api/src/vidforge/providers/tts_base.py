"""可插拔多语配音（TTS）引擎抽象与工厂注册表。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from vidforge.core.storage import MediaStorage
from vidforge.domain.schemas import VoiceMeta


@dataclass
class TtsRequest:
    """单镜头配音合成请求。"""

    shot_id: str
    text: str
    voice_id: str
    language: str = "中文"
    rate: str = "+0%"
    version: int = 1


@dataclass
class TtsResult:
    """单镜头配音合成结果。"""

    audio_path: Path
    audio_url: str
    voice_id: str
    provider_id: str
    duration_sec: float = 0.0


class TtsProvider(ABC):
    """多语种配音引擎抽象基类（支持横向扩展 Edge-TTS / MiniMax Speech / ElevenLabs）。"""

    provider_id: str
    display_name: str
    vendor: str

    def __init__(self, storage: MediaStorage, credentials: dict[str, Any]) -> None:
        self.storage = storage
        self.credentials = credentials

    def is_configured(self) -> bool:
        return True

    @abstractmethod
    def list_voices(self) -> list[VoiceMeta]:
        """返回该引擎支持的可选配音音色清单。"""

    @abstractmethod
    async def synthesize(self, request: TtsRequest) -> TtsResult:
        """将口播台词合成为音频文件并存入媒体存储。"""


class TtsProviderRegistry:
    """工厂 + 注册表：横向扩展多厂商配音引擎。"""

    _providers: dict[str, type[TtsProvider]] = {}

    @classmethod
    def register(cls, provider_cls: type[TtsProvider]) -> type[TtsProvider]:
        cls._providers[provider_cls.provider_id] = provider_cls
        return provider_cls

    @classmethod
    def create(
        cls,
        provider_id: str,
        *,
        storage: MediaStorage,
        credentials: dict[str, Any],
    ) -> TtsProvider:
        if provider_id not in cls._providers:
            raise ValueError(f"未知配音引擎: {provider_id}")
        return cls._providers[provider_id](storage=storage, credentials=credentials)

    @classmethod
    def list_all_voices(
        cls,
        *,
        storage: MediaStorage,
        credentials: dict[str, Any],
    ) -> list[VoiceMeta]:
        voices: list[VoiceMeta] = []
        for provider_cls in cls._providers.values():
            inst = provider_cls(storage=storage, credentials=credentials)
            voices.extend(inst.list_voices())
        return voices
