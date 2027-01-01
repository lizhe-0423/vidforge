"""外部 ComfyUI 特种节点微服务适配器（严格遵守 GPL-3.0 协议 HTTP 隔离边界）。

架构说明：
    - **零直接导入**：本模块不导入任何 ComfyUI Python 代码，仅通过标准 HTTP REST 接口
      （``/system_stats``、``/upload/image``、``/prompt``、``/history/{id}``、``/view``）
      与独立部署的 ComfyUI Worker 进程通信，保持 ``vidforge`` 商业代码协议洁净。
    - 聚焦三大高价值特种视觉任务：
      1. ``remove_background`` — 商业商品高清透明底去背；
      2. ``depth_control_render`` — 深度/线稿结构锁定重绘；
      3. ``image_to_3d_turntable`` — 工业件/玩具单图多角度 3D 环绕图生成。
    - 当后台未部署 ComfyUI GPU Worker 时，提供透明标明的本地确定性降级实现（``local_fallback``），
      保证前后端与开放接口链路随时可验收联调。
"""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from typing import Any, Literal

import httpx
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from vidforge.core.storage import MediaStorage
from vidforge.domain.schemas import ComfyUiStatusResponse

ComfyWorkflowType = Literal["remove_background", "depth_control_render", "image_to_3d_turntable"]


def build_comfyui_workflow_graph(
    *,
    workflow_type: ComfyWorkflowType,
    uploaded_filename: str,
    prompt: str = "",
) -> dict[str, Any]:
    """为指定特种任务构造标准 ComfyUI Prompt API DAG JSON。"""

    if workflow_type == "remove_background":
        return {
            "1": {
                "class_type": "LoadImage",
                "inputs": {"image": uploaded_filename},
            },
            "2": {
                "class_type": "BRIA_RMBG_Zho",
                "inputs": {"image": ["1", 0]},
            },
            "3": {
                "class_type": "SaveImage",
                "inputs": {"images": ["2", 0], "filename_prefix": "vidforge_rmbg"},
            },
        }

    if workflow_type == "depth_control_render":
        return {
            "1": {
                "class_type": "LoadImage",
                "inputs": {"image": uploaded_filename},
            },
            "2": {
                "class_type": "DepthAnythingV2Preprocessor",
                "inputs": {"image": ["1", 0], "resolution": 1024},
            },
            "3": {
                "class_type": "SaveImage",
                "inputs": {
                    "images": ["2", 0],
                    "filename_prefix": f"vidforge_depth_{len(prompt)}",
                },
            },
        }

    # image_to_3d_turntable
    return {
        "1": {
            "class_type": "LoadImage",
            "inputs": {"image": uploaded_filename},
        },
        "2": {
            "class_type": "Hunyuan3Dv2Conditioning",
            "inputs": {"image": ["1", 0], "prompt": prompt or "studio 3d product turntable"},
        },
        "3": {
            "class_type": "SaveImage",
            "inputs": {"images": ["2", 0], "filename_prefix": "vidforge_3d"},
        },
    }


def _local_fallback_transform(
    *,
    workflow_type: ComfyWorkflowType,
    source_path: Path,
    output_path: Path,
) -> None:
    """无外部 GPU ComfyUI Worker 时的本地确定性预处理降级实现。"""

    with Image.open(source_path) as src:
        rgba = src.convert("RGBA")
        w, h = rgba.size

        if workflow_type == "remove_background":
            # 采样四角背景均值，执行柔和边缘容差去背输出透明底 PNG
            raw_bytes = rgba.tobytes()

            def _pix(px_x: int, px_y: int) -> tuple[int, int, int, int]:
                offset = (px_y * w + px_x) * 4
                return raw_bytes[offset], raw_bytes[offset + 1], raw_bytes[offset + 2], raw_bytes[offset + 3]

            corners = [_pix(0, 0), _pix(w - 1, 0), _pix(0, h - 1), _pix(w - 1, h - 1)]
            bg_r = sum(c[0] for c in corners) // 4
            bg_g = sum(c[1] for c in corners) // 4
            bg_b = sum(c[2] for c in corners) // 4
            out_buf = bytearray(len(raw_bytes))
            for i in range(0, len(raw_bytes), 4):
                r, g, b, a = raw_bytes[i], raw_bytes[i + 1], raw_bytes[i + 2], raw_bytes[i + 3]
                dist = abs(r - bg_r) + abs(g - bg_g) + abs(b - bg_b)
                alpha = 0 if dist < 42 else (int((dist - 42) * 4) if dist < 105 else a)
                out_buf[i] = r
                out_buf[i + 1] = g
                out_buf[i + 2] = b
                out_buf[i + 3] = min(255, alpha)
            out = Image.frombytes("RGBA", (w, h), bytes(out_buf))
            out.save(output_path, format="PNG")
            return

        if workflow_type == "depth_control_render":
            # 边缘结构强化与影棚锐化预览
            edges = rgba.convert("L").filter(ImageFilter.FIND_EDGES)
            depth_rgb = ImageOps.colorize(edges, black="#0F172A", white="#F8FAFC")
            blended = Image.blend(rgba.convert("RGB"), depth_rgb, alpha=0.45)
            blended.save(output_path, format="PNG")
            return

        # image_to_3d_turntable: 生成 2x2 四视角预览图板
        tile_w, tile_h = 512, 512
        sheet = Image.new("RGB", (tile_w * 2, tile_h * 2), (24, 24, 30))
        base = ImageOps.fit(rgba.convert("RGB"), (tile_w - 16, tile_h - 16), method=Image.Resampling.LANCZOS)
        views = [
            base,
            ImageOps.mirror(base),
            base.rotate(6, expand=False, fillcolor=(24, 24, 30)),
            ImageOps.autocontrast(base),
        ]
        positions = [(8, 8), (tile_w + 8, 8), (8, tile_h + 8), (tile_w + 8, tile_h + 8)]
        for view, pos in zip(views, positions, strict=True):
            sheet.paste(view, pos)
        draw = ImageDraw.Draw(sheet)
        draw.line([(tile_w, 0), (tile_w, tile_h * 2)], fill=(255, 255, 255), width=2)
        draw.line([(0, tile_h), (tile_w * 2, tile_h)], fill=(255, 255, 255), width=2)
        sheet.save(output_path, format="PNG")


class ComfyUIWorkerClient:
    """GPL-3.0 隔离的外部 ComfyUI HTTP 微服务客户端。"""

    def __init__(self, base_url: str, storage: MediaStorage) -> None:
        self.base_url = base_url.strip().rstrip("/")
        self.storage = storage

    async def check_health(self) -> ComfyUiStatusResponse:
        if not self.base_url:
            return ComfyUiStatusResponse(
                configured=False,
                reachable=False,
                base_url="",
                detail="未配置外部 ComfyUI 服务地址，调用特种能力时将自动使用本地降级处理",
            )
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.get(f"{self.base_url}/system_stats")
                if resp.status_code == 200:
                    data = resp.json()
                    devices = data.get("devices") or []
                    gpu_name = devices[0].get("name", "GPU Worker") if devices else "ComfyUI Worker"
                    return ComfyUiStatusResponse(
                        configured=True,
                        reachable=True,
                        base_url=self.base_url,
                        detail=f"外部 ComfyUI 节点在线 ({gpu_name})",
                    )
                return ComfyUiStatusResponse(
                    configured=True,
                    reachable=False,
                    base_url=self.base_url,
                    detail=f"服务返回状态码 HTTP {resp.status_code}",
                )
        except Exception as exc:
            return ComfyUiStatusResponse(
                configured=True,
                reachable=False,
                base_url=self.base_url,
                detail=f"暂不可达: {exc}",
            )

    async def run_workflow(
        self,
        *,
        workflow_type: ComfyWorkflowType,
        source_path: Path,
        prompt: str = "",
    ) -> tuple[Path, str, Literal["comfyui_remote", "local_fallback"], str]:
        """执行指定特种工作流；若外部 ComfyUI 在线走远端 HTTP 队列，否则安全降级本地处理。"""

        out_path = self.storage.allocate_path("frames", ".png", prefix=f"comfy_{workflow_type}")
        if self.base_url:
            try:
                prompt_id, img_bytes = await self._execute_remote(
                    workflow_type=workflow_type,
                    source_path=source_path,
                    prompt=prompt,
                )
                out_path.write_bytes(img_bytes)
                return out_path, prompt_id, "comfyui_remote", "已由外部 ComfyUI 微服务完成渲染"
            except Exception as exc:
                await asyncio.to_thread(
                    _local_fallback_transform,
                    workflow_type=workflow_type,
                    source_path=source_path,
                    output_path=out_path,
                )
                return (
                    out_path,
                    "",
                    "local_fallback",
                    f"外部 ComfyUI 暂不可用，已切换本地降级处理 ({exc})",
                )

        await asyncio.to_thread(
            _local_fallback_transform,
            workflow_type=workflow_type,
            source_path=source_path,
            output_path=out_path,
        )
        return out_path, "", "local_fallback", "未配置远端 ComfyUI 地址，已完成本地确定性预处理"

    async def _execute_remote(
        self,
        *,
        workflow_type: ComfyWorkflowType,
        source_path: Path,
        prompt: str,
    ) -> tuple[str, bytes]:
        client_id = f"vidforge_{uuid.uuid4().hex[:8]}"
        async with httpx.AsyncClient(timeout=120.0) as client:
            # 1. 上传源素材至外部 ComfyUI
            upload_resp = await client.post(
                f"{self.base_url}/upload/image",
                files={"image": (source_path.name, source_path.read_bytes(), "image/png")},
                data={"overwrite": "true"},
            )
            upload_resp.raise_for_status()
            uploaded_name = str(upload_resp.json().get("name") or source_path.name)

            # 2. 提交 DAG JSON 至 /prompt 队列
            graph = build_comfyui_workflow_graph(
                workflow_type=workflow_type,
                uploaded_filename=uploaded_name,
                prompt=prompt,
            )
            submit_resp = await client.post(
                f"{self.base_url}/prompt",
                json={"prompt": graph, "client_id": client_id},
            )
            submit_resp.raise_for_status()
            prompt_id = str(submit_resp.json().get("prompt_id") or "")
            if not prompt_id:
                raise RuntimeError("ComfyUI 未返回有效 prompt_id")

            # 3. 轮询 /history/{prompt_id} 并拉取输出图像
            filename = ""
            subfolder = ""
            img_type = "output"
            for _ in range(60):
                await asyncio.sleep(2)
                hist_resp = await client.get(f"{self.base_url}/history/{prompt_id}")
                hist_resp.raise_for_status()
                entry = hist_resp.json().get(prompt_id)
                if not entry:
                    continue
                outputs = entry.get("outputs") or {}
                for node_out in outputs.values():
                    imgs = node_out.get("images") or []
                    if imgs:
                        filename = str(imgs[0].get("filename") or "")
                        subfolder = str(imgs[0].get("subfolder") or "")
                        img_type = str(imgs[0].get("type") or "output")
                        break
                if filename:
                    break

            if not filename:
                raise RuntimeError(f"ComfyUI 任务 {prompt_id} 轮询超时或无图像输出")

            view_resp = await client.get(
                f"{self.base_url}/view",
                params={"filename": filename, "subfolder": subfolder, "type": img_type},
            )
            view_resp.raise_for_status()
            return prompt_id, view_resp.content


def dump_workflow_template_json(workflow_type: ComfyWorkflowType) -> str:
    """导出工作流 JSON 供运维部署外部 ComfyUI 节点核验。"""

    return json.dumps(
        build_comfyui_workflow_graph(
            workflow_type=workflow_type,
            uploaded_filename="input.png",
            prompt="studio product shot",
        ),
        ensure_ascii=False,
        indent=2,
    )
