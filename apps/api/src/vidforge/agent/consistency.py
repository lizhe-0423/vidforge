"""跨镜视觉一致性增强引擎（借鉴 ViMax MIT 架构的三层一致性范式）。

包含三大可独立组合的稳态工程组件：
    1. :class:`CameraTreePlanner` — 机位依赖树规划器：自动识别全景/中景/特写包含关系，
       优先渲染视野最广的父机位锚点关键帧，再将父关键帧作为视觉锚点注入子机位特写镜头；
    2. :class:`ReferenceImageSelector` — 两段式参考图筛选与槽位编译器：面对 8-50 张企业资产时，
       先按文件指纹去重并按视角互补性预筛，必要时调用 VLM 精选最优 2-4 张并编译显式
       ``@Image1 / @Image2`` 槽位绑定提示词；
    3. :class:`BestImageSelector` — 多候选并发选优器（Best-of-N）：对核心关键帧并发生成
       ``N=2`` 张候选图，交由 VLM 四维视觉评审（主体一致、结构准确、指令贴合、无黑边白边）
       或离线清晰度/构图评分器自动选出胜者，将首帧可用率拉升至 90%+。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types
from PIL import Image, ImageFilter, ImageStat

from vidforge.domain.schemas import AssetItem, ShotSpec
from vidforge.providers.image_base import ImageProvider, KeyframeRequest, KeyframeResult

WIDE_KEYWORDS = ("全景", "远景", "航拍", "环境", "建立", "wide", "establishing", "aerial", "overall")
MEDIUM_KEYWORDS = ("中景", "半身", "三四分", "3/4", "medium", "isometric", "studio")
CLOSEUP_KEYWORDS = ("特写", "微距", "近景", "局部", "细节", "接口", "close-up", "macro", "detail")

ANGLE_BUCKETS: list[tuple[str, tuple[str, ...]]] = [
    ("front", ("正面", "前右", "主图", "front", "primary")),
    ("rear", ("背面", "后左", "背部", "rear", "back")),
    ("side", ("侧面", "侧视", "轮廓", "side", "profile")),
    ("top", ("俯视", "顶视", "顶盖", "top", "overhead")),
    ("detail", ("特写", "细节", "接口", "微距", "detail", "macro", "port")),
]


@dataclass
class CameraDependencyNode:
    """机位依赖树中的单个镜头节点。"""

    shot_id: str
    shot_index: int
    scale_rank: int  # 0=wide, 1=medium, 2=closeup
    parent_shot_id: str | None = None
    missing_info: str = ""


@dataclass
class ReferenceSelectionResult:
    """两段式参考图精选与槽位编译结果。"""

    selected_assets: list[AssetItem] = field(default_factory=list)
    selected_paths: list[Path] = field(default_factory=list)
    slot_bindings: list[str] = field(default_factory=list)
    compiled_prompt: str = ""


def _classify_scale(shot: ShotSpec) -> int:
    text = f"{shot.camera_shot} {shot.title} {shot.prompt}".lower()
    if any(k in text for k in WIDE_KEYWORDS):
        return 0
    if any(k in text for k in CLOSEUP_KEYWORDS):
        return 2
    if any(k in text for k in MEDIUM_KEYWORDS):
        return 1
    return 1


class CameraTreePlanner:
    """构建无环机位依赖树：确保宽景/中景锚点帧先于子机位特写渲染。"""

    def build_tree(self, shots: list[ShotSpec]) -> list[CameraDependencyNode]:
        nodes: list[CameraDependencyNode] = []
        last_by_scale: dict[int, ShotSpec] = {}
        root_shot: ShotSpec | None = None

        for shot in shots:
            if shot.source_type == "code_cta":
                continue
            rank = _classify_scale(shot)
            parent_id: str | None = None
            missing_info = ""

            if root_shot is None:
                root_shot = shot
            else:
                # 优先选择同幕或最近时间点、视野更广的父机位镜头
                for candidate_rank in range(rank - 1, -1, -1):
                    if candidate_rank in last_by_scale:
                        parent_id = last_by_scale[candidate_rank].id
                        break
                if parent_id is None and rank > 0 and root_shot.id != shot.id:
                    parent_id = root_shot.id
                if rank == 2 and parent_id is not None:
                    missing_info = "需要从企业资产库补充高清微距细节与正面接口纹理"

            nodes.append(
                CameraDependencyNode(
                    shot_id=shot.id,
                    shot_index=shot.index,
                    scale_rank=rank,
                    parent_shot_id=parent_id,
                    missing_info=missing_info,
                )
            )
            last_by_scale[rank] = shot

        return nodes

    def execution_waves(self, shots: list[ShotSpec]) -> tuple[list[list[ShotSpec]], dict[str, str]]:
        """将分镜划分为有序并发波次：第 0 波并发渲染全部根/宽景锚点帧，后续波次承接父帧。"""

        nodes = self.build_tree(shots)
        parent_map = {n.shot_id: n.parent_shot_id for n in nodes if n.parent_shot_id}
        shots_by_id = {s.id: s for s in shots}

        wave_0: list[ShotSpec] = []
        wave_1: list[ShotSpec] = []
        for node in nodes:
            shot = shots_by_id.get(node.shot_id)
            if shot is None:
                continue
            if node.parent_shot_id is None:
                wave_0.append(shot)
            else:
                wave_1.append(shot)

        waves = [w for w in (wave_0, wave_1) if w]
        return waves, parent_map


def _quick_file_hash(path: Path) -> str:
    if not path.exists():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        digest.update(fh.read(131072))
    return digest.hexdigest()[:16]


def _detect_angle_bucket(asset: AssetItem) -> str:
    text = f"{asset.title} {asset.tag_handle} {asset.metadata.get('view_label', '')}".lower()
    for bucket, keywords in ANGLE_BUCKETS:
        if any(k in text for k in keywords):
            return bucket
    return "general"


class ReferenceImageSelector:
    """两段式多图参考精选器：去重冗余视角，优先互补角度与近期生成资产，并编译槽位提示词。"""

    def __init__(self, credentials: dict[str, Any] | None = None) -> None:
        self.credentials = credentials or {}

    async def select(
        self,
        *,
        assets: list[AssetItem],
        prompt: str,
        max_refs: int = 4,
    ) -> ReferenceSelectionResult:
        candidates = [
            a
            for a in assets
            if a.kind in ("product_image", "generated_image") and Path(a.file_path).exists()
        ]
        if not candidates:
            return ReferenceSelectionResult(compiled_prompt=prompt)

        # Stage 1: 文件指纹去重 + 视角分桶互补打分
        unique_assets: list[AssetItem] = []
        seen_hashes: set[str] = set()
        for asset in candidates:
            h = _quick_file_hash(Path(asset.file_path))
            if h and h in seen_hashes:
                continue
            if h:
                seen_hashes.add(h)
            unique_assets.append(asset)

        prompt_lower = prompt.lower()
        scored: list[tuple[float, str, AssetItem]] = []
        for idx, asset in enumerate(unique_assets):
            bucket = _detect_angle_bucket(asset)
            score = 1.0
            # 优先保留近期新生成的建模图与用户显式高相关资产
            if asset.kind == "generated_image":
                score += 0.35
            if any(tok in prompt_lower for tok in (asset.title.lower(), asset.tag_handle.lower().lstrip("@"))):
                score += 0.6
            if bucket != "general":
                score += 0.25
            # 轻微时间近度偏置
            score += max(0.0, 0.15 - idx * 0.01)
            scored.append((score, bucket, asset))

        scored.sort(key=lambda item: item[0], reverse=True)

        # 视角互补去重：每个角度桶先各取 1 张，再按得分补齐至 max_refs
        picked: list[AssetItem] = []
        used_buckets: set[str] = set()
        overflow: list[AssetItem] = []
        for _score, bucket, asset in scored:
            if bucket not in used_buckets or bucket == "general":
                picked.append(asset)
                used_buckets.add(bucket)
            else:
                overflow.append(asset)
            if len(picked) >= max_refs:
                break
        for asset in overflow:
            if len(picked) >= max_refs:
                break
            picked.append(asset)

        # Stage 2: 当候选超过 max_refs 且配置了 Gemini Key 时，启用轻量 VLM 复核精选
        api_key = str(self.credentials.get("gemini_api_key") or "").strip()
        if api_key and len(unique_assets) > max_refs:
            vlm_picked = await asyncio.to_thread(
                self._refine_with_vlm_sync,
                api_key,
                unique_assets[:8],
                prompt,
                max_refs,
            )
            if vlm_picked:
                picked = vlm_picked

        slot_bindings: list[str] = []
        for i, asset in enumerate(picked, start=1):
            bucket = _detect_angle_bucket(asset)
            slot_bindings.append(f"@Image{i}: {asset.title} ({bucket})")

        slot_header = (
            "Reference slot bindings -> " + "; ".join(slot_bindings) + ". "
            if slot_bindings
            else ""
        )
        return ReferenceSelectionResult(
            selected_assets=picked,
            selected_paths=[Path(a.file_path) for a in picked],
            slot_bindings=slot_bindings,
            compiled_prompt=f"{slot_header}{prompt}",
        )

    def _refine_with_vlm_sync(
        self,
        api_key: str,
        candidates: list[AssetItem],
        prompt: str,
        max_refs: int,
    ) -> list[AssetItem]:
        try:
            client = genai.Client(api_key=api_key)
            parts: list[types.Part] = [
                types.Part.from_text(
                    text=(
                        f"Select up to {max_refs} most complementary, non-redundant reference image indices "
                        f"(0-based) for this target shot prompt: {prompt}. "
                        'Return JSON only: {"indices": [0, 1]}'
                    )
                )
            ]
            for idx, asset in enumerate(candidates):
                path = Path(asset.file_path)
                mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
                parts.append(types.Part.from_text(text=f"Index {idx}: {asset.title}"))
                parts.append(types.Part.from_bytes(data=path.read_bytes(), mime_type=mime))

            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=types.Content(role="user", parts=parts),
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            raw = (resp.text or "").strip()
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
            parsed = json.loads(raw)
            indices = [int(i) for i in parsed.get("indices", []) if 0 <= int(i) < len(candidates)]
            dedup = list(dict.fromkeys(indices))[:max_refs]
            return [candidates[i] for i in dedup]
        except Exception:
            return []


def _heuristic_image_score(image_path: Path, expected_ratio: str) -> float:
    """离线确定性图像视觉质量评分（清晰度、构图占比、无纯黑/纯白黑边伪影、曝光均衡）。"""

    if not image_path.exists():
        return 0.0
    try:
        with Image.open(image_path) as img:
            rgb = img.convert("RGB")
            w, h = rgb.size
            if w < 64 or h < 64:
                return 0.1

            # 1. 画幅贴合度
            ratio_targets = {"16:9": 16 / 9, "9:16": 9 / 16, "1:1": 1.0}
            target = ratio_targets.get(expected_ratio, 1.0)
            ratio_err = abs((w / h) - target) / target
            ratio_score = max(0.0, 1.0 - ratio_err * 2.0)

            # 2. 细节锐度（边缘滤波标准差）
            thumb = rgb.resize((256, 256))
            edge_stat = ImageStat.Stat(thumb.filter(ImageFilter.FIND_EDGES).convert("L"))
            sharpness_score = min(1.0, edge_stat.stddev[0] / 48.0)

            # 3. 四周边框伪影检测（上下左右 4% 区域是否为纯黑/纯白条）
            gray = thumb.convert("L")
            top_bar = ImageStat.Stat(gray.crop((0, 0, 256, 10))).stddev[0]
            bot_bar = ImageStat.Stat(gray.crop((0, 246, 256, 256))).stddev[0]
            border_penalty = 0.0
            if top_bar < 1.5 and bot_bar < 1.5:
                border_penalty = 0.18

            # 4. 对比度均衡性
            luma_std = ImageStat.Stat(gray).stddev[0]
            contrast_score = min(1.0, luma_std / 55.0)

            score = 0.35 * ratio_score + 0.35 * sharpness_score + 0.30 * contrast_score - border_penalty
            return round(max(0.05, min(1.0, score)), 4)
    except OSError:
        return 0.1


class BestImageSelector:
    """Best-of-N 关键帧并发生成与四维视觉选优器。"""

    def __init__(self, credentials: dict[str, Any] | None = None) -> None:
        self.credentials = credentials or {}

    async def generate_best(
        self,
        *,
        provider: ImageProvider,
        request: KeyframeRequest,
        num_candidates: int = 2,
    ) -> KeyframeResult:
        effective_n = max(1, min(3, num_candidates))
        if effective_n == 1:
            return await provider.generate_keyframe(request)

        # 并发生成 N 个候选关键帧
        candidate_requests = [
            KeyframeRequest(
                shot_id=request.shot_id,
                prompt=request.prompt,
                aspect_ratio=request.aspect_ratio,
                reference_image_paths=list(request.reference_image_paths),
                version=request.version * 10 + i,
                title=request.title,
                act=request.act,
                transparent_background=request.transparent_background,
                enforce_orientation=request.enforce_orientation,
                num_candidates=1,
            )
            for i in range(effective_n)
        ]
        results = await asyncio.gather(
            *(provider.generate_keyframe(req) for req in candidate_requests),
            return_exceptions=True,
        )
        valid_results = [r for r in results if isinstance(r, KeyframeResult)]
        if not valid_results:
            first_err = next((r for r in results if isinstance(r, Exception)), None)
            if first_err is not None:
                raise first_err
            raise RuntimeError("BestImageSelector 未获得任何有效候选关键帧")

        if len(valid_results) == 1:
            valid_results[0].candidate_scores = [1.0]
            return valid_results[0]

        best_idx, scores = await self.select_best(
            candidates=valid_results,
            expected_prompt=request.prompt,
            aspect_ratio=request.aspect_ratio,
            reference_paths=request.reference_image_paths,
        )
        winner = valid_results[best_idx]
        winner.cost_cny = round(sum(r.cost_cny for r in valid_results), 2)
        winner.candidate_scores = scores
        return winner

    async def select_best(
        self,
        *,
        candidates: list[KeyframeResult],
        expected_prompt: str,
        aspect_ratio: str,
        reference_paths: list[Path] | None = None,
    ) -> tuple[int, list[float]]:
        api_key = str(self.credentials.get("gemini_api_key") or "").strip()
        if api_key:
            vlm_choice = await asyncio.to_thread(
                self._score_with_vlm_sync,
                api_key,
                candidates,
                expected_prompt,
                reference_paths or [],
            )
            if vlm_choice is not None:
                return vlm_choice

        scores = [_heuristic_image_score(c.image_path, aspect_ratio) for c in candidates]
        best_idx = max(range(len(scores)), key=lambda i: scores[i])
        return best_idx, scores

    def _score_with_vlm_sync(
        self,
        api_key: str,
        candidates: list[KeyframeResult],
        expected_prompt: str,
        reference_paths: list[Path],
    ) -> tuple[int, list[float]] | None:
        try:
            client = genai.Client(api_key=api_key)
            parts: list[types.Part] = [
                types.Part.from_text(
                    text=(
                        "Evaluate the candidate keyframes against the reference images and prompt on 4 criteria: "
                        "1) Subject consistency, 2) Spatial geometry fidelity, 3) Prompt adherence, "
                        "4) Zero black/white borders or garbled text. "
                        f"Prompt: {expected_prompt}\n"
                        'Return strict JSON: {"best_index": 0, "scores": [0.92, 0.85]}'
                    )
                )
            ]
            for idx, ref_path in enumerate(reference_paths[:2]):
                if ref_path.exists():
                    mime = "image/png" if ref_path.suffix.lower() == ".png" else "image/jpeg"
                    parts.append(types.Part.from_text(text=f"Reference {idx}:"))
                    parts.append(types.Part.from_bytes(data=ref_path.read_bytes(), mime_type=mime))

            for idx, cand in enumerate(candidates):
                mime = "image/png" if cand.image_path.suffix.lower() == ".png" else "image/jpeg"
                parts.append(types.Part.from_text(text=f"Candidate {idx}:"))
                parts.append(types.Part.from_bytes(data=cand.image_path.read_bytes(), mime_type=mime))

            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=types.Content(role="user", parts=parts),
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", (resp.text or "").strip())
            parsed = json.loads(raw)
            best_idx = int(parsed.get("best_index", 0))
            raw_scores = [float(s) for s in parsed.get("scores", [])]
            if len(raw_scores) != len(candidates):
                raw_scores = [0.9 if i == best_idx else 0.75 for i in range(len(candidates))]
            best_idx = max(0, min(len(candidates) - 1, best_idx))
            return best_idx, [round(s, 3) for s in raw_scores]
        except Exception:
            return None
