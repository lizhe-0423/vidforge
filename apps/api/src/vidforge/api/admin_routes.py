"""后台管理端 REST 接口定义（/api/admin/v1）。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from vidforge.api.routes import FacadeDep
from vidforge.domain.schemas import (
    DictionaryConfig,
    ImageProviderMeta,
    ProviderMeta,
    ProviderTestResult,
    RuntimeModelConfig,
    RuntimeModelConfigUpdate,
    TemplateConfigOverride,
    TemplateMeta,
    VideoProject,
)

admin_router = APIRouter(prefix="/api/admin/v1", tags=["后台管理接口"])


@admin_router.get(
    "/models/config",
    response_model=RuntimeModelConfig,
    summary="获取模型引擎全局配置",
    description="返回脱敏后的各厂商密钥配置状态、默认路由引擎以及前台允许展示的引擎白名单。",
)
async def get_model_config(facade: FacadeDep) -> RuntimeModelConfig:
    """读取后台模型凭证与路由策略配置。"""

    return await facade.get_runtime_config()


@admin_router.put(
    "/models/config",
    response_model=RuntimeModelConfig,
    summary="更新模型凭证与路由策略",
    description="持久化更新各云端模型厂商密钥、推理接入点、默认引擎及前台上下架白名单，保存后立即对前台生效。",
)
async def update_model_config(
    payload: RuntimeModelConfigUpdate,
    facade: FacadeDep,
) -> RuntimeModelConfig:
    """保存模型引擎配置变更。"""

    return await facade.update_runtime_config(payload)


@admin_router.get(
    "/models/providers",
    response_model=list[ProviderMeta],
    summary="获取全部已注册视频引擎",
    description="返回后端注册表中全部视频生成引擎（包含已下架项）及其凭证就绪状态，供后台集中管理。",
)
async def list_all_providers(facade: FacadeDep) -> list[ProviderMeta]:
    """查询全量视频引擎列表。"""

    return await facade.list_providers(include_disabled=True)


@admin_router.get(
    "/models/image-providers",
    response_model=list[ImageProviderMeta],
    summary="获取全部已注册关键帧生图引擎",
    description="返回全部可插拔生图融合引擎及其配置与上架状态，供后台统一管理。",
)
async def list_all_image_providers(facade: FacadeDep) -> list[ImageProviderMeta]:
    """查询全量关键帧生图引擎列表。"""

    return await facade.list_image_providers(include_disabled=True)


@admin_router.post(
    "/models/providers/{provider_id}/test",
    response_model=ProviderTestResult,
    summary="检测指定引擎凭证状态",
    description="校验指定视频生成引擎是否已正确配置所需密钥或接入点。",
)
async def test_provider(
    provider_id: Annotated[str, Path(description="待检测的视频引擎唯一标识")],
    facade: FacadeDep,
) -> ProviderTestResult:
    """执行模型引擎配置有效性检测。"""

    try:
        return await facade.test_provider(provider_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@admin_router.get(
    "/templates",
    response_model=list[TemplateMeta],
    summary="获取全部母版列表",
    description="返回包含已下架项在内的全量母版元数据以及后台隐藏系统约束提示词。",
)
async def list_all_templates(facade: FacadeDep) -> list[TemplateMeta]:
    """查询全量母版配置。"""

    return await facade.list_templates(include_disabled=True)


@admin_router.put(
    "/templates/{template_id}",
    response_model=list[TemplateMeta],
    summary="更新母版上下架与约束规范",
    description="覆盖指定母版的上架开关、展示名称、分类、角标、节奏说明及隐藏系统约束提示词。",
)
async def update_template(
    template_id: Annotated[str, Path(description="待更新的母版唯一标识")],
    payload: TemplateConfigOverride,
    facade: FacadeDep,
) -> list[TemplateMeta]:
    """更新母版覆写配置并返回最新列表。"""

    try:
        return await facade.update_template_config(template_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@admin_router.get(
    "/dictionaries",
    response_model=DictionaryConfig,
    summary="获取后台动态分类字典",
    description="读取当前生效的素材分类标签列表与输出语种列表。",
)
async def get_admin_dictionaries(facade: FacadeDep) -> DictionaryConfig:
    """查询全局分类字典。"""

    return await facade.get_dictionaries()


@admin_router.put(
    "/dictionaries",
    response_model=DictionaryConfig,
    summary="保存动态分类字典",
    description="全量更新素材分类标签与语种配置，保存后实时同步至前台创作端。",
)
async def update_admin_dictionaries(
    payload: DictionaryConfig,
    facade: FacadeDep,
) -> DictionaryConfig:
    """持久化全局分类字典变更。"""

    return await facade.update_dictionaries(payload)


@admin_router.get(
    "/projects",
    response_model=list[VideoProject],
    summary="获取全局任务记录列表",
    description="按创建时间倒序查看前台发起的全部视频生产任务、调用引擎与产出状态。",
)
async def list_all_projects(facade: FacadeDep) -> list[VideoProject]:
    """查询系统全局任务记录。"""

    return await facade.list_projects()


@admin_router.delete(
    "/projects/{project_id}",
    summary="删除指定任务记录",
    description="从数据库中移除指定视频生产任务，用于后台清理无效或测试任务。",
)
async def delete_project(
    project_id: Annotated[str, Path(description="待删除的任务唯一标识")],
    facade: FacadeDep,
) -> dict[str, bool]:
    """删除任务记录。"""

    deleted = await facade.delete_project(project_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"deleted": True}
