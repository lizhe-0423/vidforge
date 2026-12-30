"""前台创作端 REST 与 SSE 接口定义（/api/v1）。"""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Path, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from vidforge.core.events import event_bus
from vidforge.core.storage import MediaStorage
from vidforge.db.session import get_db_session
from vidforge.domain.schemas import (
    AddShotRequest,
    AssetItem,
    ComposeProjectRequest,
    CreateProjectRequest,
    DictionaryConfig,
    EnhancePromptRequest,
    EnhancePromptResponse,
    GenerateTtsRequest,
    ImageProviderMeta,
    PolishScriptRequest,
    ProviderMeta,
    RedrawKeyframeRequest,
    RedrawShotRequest,
    StrategyMeta,
    TemplateMeta,
    UpdateApprovalRequest,
    UpdateScriptRequest,
    UpdateShotRequest,
    VideoProject,
    ViralRecipe,
    VoiceMeta,
)
from vidforge.facade.video_forge import VideoForgeFacade

router = APIRouter(prefix="/api/v1", tags=["前台创作接口"])


def get_facade(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> VideoForgeFacade:
    """依赖注入：为每次请求构建独立的业务门面实例。"""

    return VideoForgeFacade(session=session, storage=MediaStorage())


FacadeDep = Annotated[VideoForgeFacade, Depends(get_facade)]


@router.get(
    "/health",
    summary="服务健康检查",
    description="检测后端 API 进程是否正常运行。",
)
async def health() -> dict[str, str]:
    """返回服务存活状态。"""

    return {"status": "ok"}


@router.get(
    "/templates",
    response_model=list[TemplateMeta],
    summary="获取已上架母版列表",
    description="仅返回后台已上架的通用视频母版，支持自由调整目标总时长。",
)
async def list_templates(facade: FacadeDep) -> list[TemplateMeta]:
    """查询前台可见母版集合。"""

    return await facade.list_templates(include_disabled=False)


@router.get(
    "/strategies",
    response_model=list[StrategyMeta],
    summary="获取创作手法策略列表",
    description="返回全部已注册的镜头生成策略元数据。",
)
async def list_strategies(facade: FacadeDep) -> list[StrategyMeta]:
    """查询创作策略。"""

    return await facade.list_strategies()


@router.get(
    "/providers",
    response_model=list[ProviderMeta],
    summary="获取已启用视频引擎列表",
    description="仅返回后台向前台开放的视频生成引擎。",
)
async def list_providers(facade: FacadeDep) -> list[ProviderMeta]:
    """查询前台可见视频引擎。"""

    return await facade.list_providers(include_disabled=False)


@router.get(
    "/image-providers",
    response_model=list[ImageProviderMeta],
    summary="获取已启用关键帧生图引擎列表",
    description="仅返回后台开放的关键帧首帧融合生图引擎。",
)
async def list_image_providers(facade: FacadeDep) -> list[ImageProviderMeta]:
    """查询前台可见生图引擎。"""

    return await facade.list_image_providers(include_disabled=False)


@router.get(
    "/voices",
    response_model=list[VoiceMeta],
    summary="获取多语种配音音色列表",
    description="返回全部可用神经网络配音音色，供前置剧本与分镜配音选择。",
)
async def list_voices(facade: FacadeDep) -> list[VoiceMeta]:
    """查询多语种配音音色。"""

    return await facade.list_voices()


@router.get(
    "/dictionaries",
    response_model=DictionaryConfig,
    summary="获取全局动态分类字典",
    description="读取后台维护的素材分类标签与语种配置。",
)
async def get_dictionaries(facade: FacadeDep) -> DictionaryConfig:
    """读取前台只读字典配置。"""

    return await facade.get_dictionaries()


@router.get(
    "/assets",
    response_model=list[AssetItem],
    summary="获取素材库列表",
    description="按上传时间倒序返回全部参考图、实拍片段及参考视频资产。",
)
async def list_assets(facade: FacadeDep) -> list[AssetItem]:
    """查询全部已入库素材。"""

    return await facade.list_assets()


@router.post(
    "/assets/upload",
    response_model=AssetItem,
    summary="上传并入库新素材",
    description="接收本地图片或视频文件并登记素材元数据。",
)
async def upload_asset(
    facade: FacadeDep,
    file: Annotated[UploadFile, File(description="待上传的图片或视频文件")],
    group_name: Annotated[str, Form(description="素材所属分组名称")],
    tag_handle: Annotated[str, Form(description="工坊内引用标识")],
    title: Annotated[str, Form(description="素材展示标题")],
    kind: Annotated[str, Form(description="素材类型")] = "product_image",
    category: Annotated[str, Form(description="可选分类标签")] = "",
) -> AssetItem:
    """保存上传文件并入库。"""

    if kind not in ("product_image", "real_clip", "reference_video"):
        raise HTTPException(status_code=400, detail="不支持的素材类型")
    saved_path, public_url = await facade.storage.save_upload(file, category="uploads")
    return await facade.register_asset(
        group_name=group_name,
        tag_handle=tag_handle,
        title=title,
        kind=kind,
        file_path=saved_path,
        file_url=public_url,
        category=category,
    )


@router.delete(
    "/assets/{asset_id}",
    summary="删除指定素材",
    description="根据素材 ID 移除素材记录。",
)
async def delete_asset(
    asset_id: Annotated[str, Path(description="素材唯一标识")],
    facade: FacadeDep,
) -> dict[str, bool]:
    """删除素材。"""

    deleted = await facade.delete_asset(asset_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="素材不存在")
    return {"deleted": True}


@router.post(
    "/prompt/enhance",
    response_model=EnhancePromptResponse,
    summary="提示词智能润色扩写",
    description="将运营输入的口语化创意润色扩写为画面感、运镜与节奏清晰的商业分镜指令，并附带拍摄建议。",
)
async def enhance_prompt(
    req: EnhancePromptRequest,
    facade: FacadeDep,
) -> EnhancePromptResponse:
    """智能扩写并润色工坊创意提示词。"""

    return await facade.enhance_prompt(req)


@router.get(
    "/recipes",
    response_model=list[ViralRecipe],
    summary="获取热点视频四维拆解配方列表",
    description="返回全部已沉淀的热点结构配方，包含开头钩子、切入角度、逐镜时间轴与高光转化瞬间。",
)
async def list_recipes(facade: FacadeDep) -> list[ViralRecipe]:
    """查询历史拆解配方。"""

    return await facade.list_recipes()


@router.post(
    "/recipes/analyze",
    response_model=ViralRecipe,
    summary="四维深度拆解参考热点视频",
    description="支持本地上传 MP4 视频、从素材库直接选取视频或输入参考链接，自动识别真实时长并提取黄金开头钩子、切入角度、逐镜时间轴与关键高光瞬间。",
)
async def analyze_reference(
    facade: FacadeDep,
    title: Annotated[str, Form(description="配方名称")] = "热点参考结构",
    source_url: Annotated[str, Form(description="可选参考视频链接")] = "",
    asset_id: Annotated[str, Form(description="可选直接引用素材库中已上传的视频素材 ID")] = "",
    target_duration_hint: Annotated[int, Form(description="未上传视频时的预期拆解时长参考，单位秒")] = 30,
    file: Annotated[UploadFile | None, File(description="可选本地参考视频文件")] = None,
) -> ViralRecipe:
    """执行四维深度拆解并持久化配方。"""

    saved_path = None
    source_video_url = ""
    if file is not None and file.filename:
        saved_path, source_video_url = await facade.storage.save_upload(file, category="uploads")
    return await facade.analyze_reference_video(
        title=title,
        video_path=saved_path,
        source_url=source_url,
        source_video_url=source_video_url,
        target_duration_hint=target_duration_hint,
        asset_id=asset_id,
    )


@router.delete(
    "/recipes/{recipe_id}",
    summary="删除指定热点配方",
    description="移除不再需要的历史参考拆解配方。",
)
async def delete_recipe(
    recipe_id: Annotated[str, Path(description="配方唯一标识")],
    facade: FacadeDep,
) -> dict[str, bool]:
    """删除拆解配方。"""

    deleted = await facade.delete_recipe(recipe_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="配方不存在")
    return {"deleted": True}


@router.get(
    "/projects",
    response_model=list[VideoProject],
    summary="获取视频任务列表",
    description="按创建时间倒序返回全部创作任务、分镜画板与合成结果。",
)
async def list_projects(facade: FacadeDep) -> list[VideoProject]:
    """查询创作任务历史。"""

    return await facade.list_projects()


@router.post(
    "/projects",
    response_model=VideoProject,
    summary="创建任务并按自由时长规划多幕分镜",
    description="按目标总时长（支持 8 秒至 300 秒）动态生成多幕强类型分镜蓝图。",
)
async def create_project(
    payload: CreateProjectRequest,
    facade: FacadeDep,
) -> VideoProject:
    """创建视频任务并规划多幕分镜。"""

    try:
        return await facade.create_and_plan_project(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/projects/{project_id}",
    response_model=VideoProject,
    summary="获取单个任务实时详情",
    description="查询任务最新状态、前置剧本、每镜关键帧图与已生成的视频片段。",
)
async def get_project(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
    facade: FacadeDep,
) -> VideoProject:
    """查询单条任务详情。"""

    project = await facade.get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return project


@router.post(
    "/projects/{project_id}/script/polish",
    response_model=VideoProject,
    summary="AI 编剧多轮交互打磨剧本",
    description="支持快捷润色胶囊或自然语言修改指令，实时改写商业分幕剧本并递增剧本版本。",
)
async def polish_project_script(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
    payload: PolishScriptRequest,
    facade: FacadeDep,
) -> VideoProject:
    """执行 AI 编剧剧本打磨。"""

    try:
        return await facade.polish_project_script(project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch(
    "/projects/{project_id}/script",
    response_model=VideoProject,
    summary="保存编辑后的商业剧本与定妆设定",
    description="持久化手动修改后的剧本各幕台词、时长、配音音色、配乐氛围与定妆素材绑定。",
)
async def update_project_script(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
    payload: UpdateScriptRequest,
    facade: FacadeDep,
) -> VideoProject:
    """保存手动编辑的剧本与定妆配置。"""

    try:
        return await facade.update_project_script(project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/script/compile",
    response_model=VideoProject,
    summary="定稿剧本并编译为结构化分镜",
    description="将打磨完成的分幕剧本一键编译为多幕分镜蓝图，并自动按景别运镜与光影生成底层画面指令。",
)
async def compile_project_script(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
    facade: FacadeDep,
) -> VideoProject:
    """将定稿剧本编译同步至分镜画板。"""

    try:
        return await facade.compile_script_to_storyboard(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/tts",
    response_model=VideoProject,
    summary="并发合成全片或单镜多语配音",
    description="根据分镜口播台词与所选音色生成真实配音音轨，支持全片并发生成或指定单镜重配。",
)
async def generate_project_tts(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
    payload: GenerateTtsRequest,
    facade: FacadeDep,
) -> VideoProject:
    """执行多语种配音合成。"""

    try:
        return await facade.generate_project_tts(project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/shots",
    response_model=VideoProject,
    summary="向分镜蓝图新增镜头",
    description="在分镜末尾追加自定义镜头并自动重新计算整片总时长。",
)
async def add_shot(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
    payload: AddShotRequest,
    facade: FacadeDep,
) -> VideoProject:
    """新增分镜镜头。"""

    try:
        return await facade.add_shot(project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete(
    "/projects/{project_id}/shots/{shot_id}",
    response_model=VideoProject,
    summary="删除分镜蓝图中的指定镜头",
    description="移除指定镜头并重新编号与计算总时长。",
)
async def delete_shot(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
    shot_id: Annotated[str, Path(description="待删除的镜头唯一标识")],
    facade: FacadeDep,
) -> VideoProject:
    """删除分镜镜头。"""

    try:
        return await facade.delete_shot(project_id, shot_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch(
    "/projects/{project_id}/shots/{shot_id}",
    response_model=VideoProject,
    summary="编辑单个分镜参数与文案",
    description="修改镜头分幕、时长、来源类型、画面描述、字幕台词、实拍绑定或上一镜尾帧接力开关。",
)
async def update_shot(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
    shot_id: Annotated[str, Path(description="待编辑的镜头唯一标识")],
    payload: UpdateShotRequest,
    facade: FacadeDep,
) -> VideoProject:
    """更新单镜结构化参数。"""

    try:
        return await facade.update_single_shot(project_id, shot_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/keyframes",
    response_model=VideoProject,
    summary="批量并发生成全部分镜高清首帧画板",
    description="落实关键帧先行策略：并发为所有镜头生成高清静态首帧图供定稿预览，默认后台非阻塞执行。",
)
async def generate_keyframes(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
    facade: FacadeDep,
    background: Annotated[bool, Query(description="是否后台异步并发执行，避免长片阻塞")] = True,
) -> VideoProject:
    """批量生成全部分镜高清首帧。"""

    try:
        return await facade.trigger_all_keyframes(project_id, background=background)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/shots/{shot_id}/keyframe",
    response_model=VideoProject,
    summary="单独重画某一镜的高清首帧图",
    description="低成本重画单镜静态首帧图，确认画质与构图满意后再进入视频渲染。",
)
async def redraw_keyframe(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
    shot_id: Annotated[str, Path(description="待重画首帧的镜头唯一标识")],
    payload: RedrawKeyframeRequest,
    facade: FacadeDep,
) -> VideoProject:
    """定向重画单镜关键帧。"""

    try:
        return await facade.redraw_single_keyframe(project_id, shot_id, payload)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/generate",
    response_model=VideoProject,
    summary="并发扇出生成全部分镜视频片段",
    description="后台并发扇出执行全部独立镜头，并对勾选尾帧接力的镜头按序抽取上一镜末帧接力渲染。",
)
async def generate_project_shots(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
    facade: FacadeDep,
    background: Annotated[bool, Query(description="是否后台异步并发执行，长片推荐开启")] = True,
) -> VideoProject:
    """触发全镜视频并发生成。"""

    try:
        return await facade.trigger_all_shots_generation(project_id, background=background)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/shots/{shot_id}/redraw",
    response_model=VideoProject,
    summary="单独重抽某一镜视频片段",
    description="基于当前锁定首帧或上一镜末帧单独重抽指定镜头视频，不浪费其余镜头。",
)
async def redraw_shot(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
    shot_id: Annotated[str, Path(description="待重抽的镜头唯一标识")],
    payload: RedrawShotRequest,
    facade: FacadeDep,
) -> VideoProject:
    """单镜定向重抽视频。"""

    try:
        return await facade.redraw_single_shot(project_id, shot_id, payload)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/compose",
    response_model=VideoProject,
    summary="合成主成片并输出去重变体包",
    description="将全部就绪镜头统一编码拼接、叠加程序化字幕或交互壳并输出多份去重变体。",
)
async def compose_project(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
    payload: ComposeProjectRequest,
    facade: FacadeDep,
) -> VideoProject:
    """合成主成片与去重变体。"""

    try:
        return await facade.compose_project(project_id, payload)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch(
    "/projects/{project_id}/approval",
    response_model=VideoProject,
    summary="更新成片复核状态",
    description="人工标记成片是否可直接交付使用。",
)
async def update_project_approval(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
    payload: UpdateApprovalRequest,
    facade: FacadeDep,
) -> VideoProject:
    """更新成片复核状态。"""

    try:
        return await facade.update_approval(project_id, payload.approved)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get(
    "/projects/{project_id}/events",
    summary="订阅任务实时进度流",
    description="基于 SSE 实时广播首帧就绪、逐镜生成完成及成片合成事件。",
)
async def stream_project_events(
    project_id: Annotated[str, Path(description="视频任务唯一标识")],
) -> StreamingResponse:
    """建立 SSE 进度订阅流。"""

    async def event_generator():
        async for event in event_bus.subscribe(project_id):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
