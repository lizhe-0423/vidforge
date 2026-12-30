from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from fastapi import UploadFile

from vidforge.core.config import get_settings


class MediaStorage:
    """Local filesystem storage abstraction ready to swap with S3 or R2."""

    def __init__(self, base_dir: Path | None = None) -> None:
        settings = get_settings()
        self.base_dir = base_dir or settings.storage_path
        self.base_dir.mkdir(parents=True, exist_ok=True)
        for sub in ("uploads", "shots", "renders", "variants", "frames", "audio"):
            (self.base_dir / sub).mkdir(parents=True, exist_ok=True)

    def allocate_path(self, category: str, suffix: str, prefix: str = "") -> Path:
        folder = self.base_dir / category
        folder.mkdir(parents=True, exist_ok=True)
        clean_suffix = suffix if suffix.startswith(".") else f".{suffix}"
        stem = f"{prefix}_{uuid.uuid4().hex[:10]}" if prefix else uuid.uuid4().hex[:12]
        return folder / f"{stem}{clean_suffix}"

    async def save_upload(self, file: UploadFile, category: str = "uploads") -> tuple[Path, str]:
        original = file.filename or "asset.bin"
        suffix = Path(original).suffix or ".bin"
        target = self.allocate_path(category, suffix)
        with target.open("wb") as handle:
            shutil.copyfileobj(file.file, handle)
        return target, self.to_public_url(target)

    def to_public_url(self, file_path: Path) -> str:
        rel = file_path.resolve().relative_to(self.base_dir.resolve())
        return f"/storage/{rel.as_posix()}"

    def from_public_url(self, public_url: str) -> Path:
        rel = public_url.removeprefix("/storage/").lstrip("/")
        return (self.base_dir / rel).resolve()
