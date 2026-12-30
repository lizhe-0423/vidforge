"""核心领域模型与接口契约定义（基于 Pydantic v2 强类型校验）。"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

AspectRatio = Literal["9:16", "16:9", "1:1"]
AssetKind = Literal["product_image", "real_clip", "reference_video"]
ShotSourceType = Literal["ai_i2v", "real_clip", "template_shell", "code_cta"]
ShotStatus = Literal["planned", "generating", "qa_checking", "ready", "failed"]
KeyframeStatus = Literal["idle", "generating", "ready", "failed"]
ProjectStatus = Literal[
    "draft",
    "planned",
    "keyframes_generating",
    "keyframes_ready",
    "generating",
    "ready",
    "composed",
    "failed",
]


class AssetItem(BaseModel):
    """素材库单条资产对象，用于主体锁定、实拍混剪或参考拆解。"""

    id: str = Field(description="素材唯一标识")
    group_name: str = Field(description="所属素材分组名称")
    tag_handle: str = Field(description="工坊内引用标识，以 @ 开头")
    title: str = Field(description="素材展示标题")
    kind: AssetKind = Field(
        description="素材类型：product_image 参考图、real_clip 实拍片段、reference_video 参考视频"
    )
    file_url: str = Field(description="可访问的静态资源路径")
    file_path: str = Field(description="服务端存储绝对路径")
    duration_sec: float = Field(default=0.0, description="视频类素材时长，单位秒")
    metadata: dict[str, str | int | float | bool] = Field(
        default_factory=dict,
        description="扩展元信息，例如后台动态配置的分类标签",
    )
    created_at: datetime = Field(description="创建时间")


class RecipeBeat(BaseModel):
    """参考爆款视频拆解后的单个时间轴节奏拍点。"""

    index: int = Field(description="拍点序号，从 1 开始")
    time_range: str = Field(description="时间区间，例如 0:00-0:05")
    duration_sec: float = Field(default=5.0, ge=2.0, le=15.0, description="该拍点时长，单位秒")
    act: str = Field(default="展开", description="所属叙事分幕，例如 开场、展开、高潮、收口")
    role: str = Field(description="该拍点在视频中的叙事作用")
    camera_shot: str = Field(default="中景推进", description="景别与运镜手法")
    source_suggestion: ShotSourceType = Field(description="推荐的镜头来源策略")
    visual_pattern: str = Field(description="画面构图与动作特征描述")
    copy_formula: str = Field(description="口播文案结构公式")
    is_highlight: bool = Field(default=False, description="是否为核心转化高光瞬间")


class MoneyShot(BaseModel):
    """视频中决定停留与转化的关键高光瞬间。"""

    timestamp: str = Field(description="触发时间戳，例如 0:18")
    visual_moment: str = Field(description="画面动作与视觉呈现要点")
    conversion_reason: str = Field(description="该镜头提升停留或转化的心理机制")


class ViralRecipe(BaseModel):
    """参考视频四维深度拆解配方，不限原片时长，可直接套用重拍。"""

    id: str = Field(description="配方唯一标识")
    title: str = Field(description="配方名称")
    source_url: str = Field(default="", description="原始参考视频来源链接")
    source_video_url: str = Field(default="", description="已上传或引用的参考原片静态访问路径")
    style_tag: str = Field(default="综合叙事", description="视频风格标签")
    hook_type: str = Field(description="开头黄金三秒钩子类型")
    hook_analysis: str = Field(default="", description="开头钩子的视觉与心理机制解析")
    angle_summary: str = Field(default="", description="核心卖点与内容切入角度概述")
    selling_angles: list[str] = Field(default_factory=list, description="提炼出的可复用切入角度列表")
    script_formula: str = Field(default="", description="抽象后的逐段脚本箭头公式")
    pacing_summary: str = Field(description="整体切镜节拍概述")
    emotion_curve: str = Field(description="情绪推进曲线")
    estimated_duration_sec: int = Field(default=30, description="参考成片总时长，单位秒")
    beats: list[RecipeBeat] = Field(default_factory=list, description="逐镜时间轴节奏拍点明细")
    money_shots: list[MoneyShot] = Field(default_factory=list, description="关键高光转化瞬间列表")
    created_at: datetime = Field(description="拆解时间")


class QaResult(BaseModel):
    """VLM 自动抽帧质检结果。"""

    passed: bool = Field(default=True, description="是否通过质检门禁")
    score: float = Field(default=0.92, description="综合质量评分，区间 0 至 1")
    notes: str = Field(default="主体一致，画面清晰", description="质检结论说明")
    checked_frames: int = Field(default=3, description="抽样检查的关键帧数量")


class ShotSpec(BaseModel):
    """分镜蓝图中的单个镜头定义，支持关键帧先行、尾帧续接与单镜重抽。"""

    id: str = Field(description="镜头唯一标识")
    index: int = Field(description="镜头顺序编号，从 1 开始")
    act: str = Field(default="展开", description="所属分幕标签，长片按幕清晰归组")
    title: str = Field(description="镜头标题")
    role: str = Field(description="镜头叙事角色")
    source_type: ShotSourceType = Field(description="镜头来源类型")
    strategy_id: str = Field(description="对应的创作手法策略标识")
    duration_sec: float = Field(ge=2.0, le=15.0, description="单镜头时长，单位秒，范围 2 至 15 秒")
    prompt: str = Field(description="供生图与视频模型执行的画面提示词")
    narration: str = Field(description="对应镜头的口播台词")
    subtitle_text: str = Field(description="程序化叠加渲染的精简字幕文本")
    reference_image_ids: list[str] = Field(default_factory=list, description="绑定的主体参考图素材 ID 列表")
    real_clip_asset_id: str | None = Field(default=None, description="绑定的实拍素材 ID")
    hud_config: dict[str, str] = Field(default_factory=dict, description="交互画中画界面叠层配置")
    camera_shot: str = Field(default="中景", description="导演景别选择，例如 特写、近景、中景、全景、航拍")
    camera_motion: str = Field(
        default="缓慢推进", description="导演运镜方式，例如 固定机位、缓慢推进、环绕展示、手持跟拍"
    )
    lighting_mood: str = Field(
        default="自然质感", description="画面光影氛围，例如 自然质感、电影逆光、暖调氛围、棚拍高对比"
    )
    chain_from_previous: bool = Field(
        default=False,
        description="是否自动抽取上一镜尾帧作为本镜首帧，用于长片连续运镜衔接",
    )
    keyframe_status: KeyframeStatus = Field(default="idle", description="关键首帧图生成状态")
    keyframe_version: int = Field(default=0, description="关键首帧图版本号，每次重画递增")
    keyframe_url: str | None = Field(default=None, description="已锁定高清首帧图的访问路径")
    keyframe_path: str | None = Field(default=None, description="已锁定高清首帧图的本地存储路径")
    audio_url: str | None = Field(default=None, description="单镜真实配音音频访问路径")
    audio_path: str | None = Field(default=None, description="单镜真实配音音频本地存储路径")
    voice_id: str | None = Field(default=None, description="生成该镜配音使用的音色 ID")
    status: ShotStatus = Field(default="planned", description="镜头视频当前执行状态")
    version: int = Field(default=1, description="镜头视频生成版本号，每次重抽递增")
    video_url: str | None = Field(default=None, description="已生成镜头视频的访问路径")
    video_path: str | None = Field(default=None, description="已生成镜头视频的本地存储路径")
    provider_id: str | None = Field(default=None, description="实际执行生成的视频引擎标识")
    cost_cny: float = Field(default=0.0, description="该镜头累计生成成本，单位元")
    elapsed_sec: float = Field(default=0.0, description="最近一次生成耗时，单位秒")
    qa: QaResult | None = Field(default=None, description="自动质检结果")
    error_message: str | None = Field(default=None, description="生成失败时的错误信息")


class Storyboard(BaseModel):
    """强类型多幕分镜蓝图，支持 15 秒短片到 5 分钟长片的任意镜头编排。"""

    template_id: str = Field(description="所选母版标识")
    aspect_ratio: AspectRatio = Field(default="9:16", description="输出画面比例")
    language: str = Field(default="中文", description="口播与字幕语种")
    target_duration_sec: int = Field(default=30, ge=8, le=300, description="目标总时长，单位秒")
    total_duration_sec: float = Field(default=30.0, description="当前所有镜头累加总时长，单位秒")
    shots: list[ShotSpec] = Field(default_factory=list, description="按播放顺序排列的镜头列表")


class VariantOutput(BaseModel):
    """矩阵去重裂变后的单个变体成片信息。"""

    variant_index: int = Field(description="变体序号，从 1 开始")
    label: str = Field(description="变体展示标签")
    video_url: str = Field(description="变体视频访问路径")
    file_path: str = Field(description="变体视频本地存储路径")
    duration_sec: float = Field(description="变体视频时长，单位秒")
    fingerprint_note: str = Field(description="去重处理策略说明")


class ComposeResult(BaseModel):
    """主成片与去重变体包的合成交付结果。"""

    master_video_url: str = Field(description="主成片访问路径")
    master_file_path: str = Field(description="主成片本地存储路径")
    duration_sec: float = Field(description="主成片总时长，单位秒")
    compose_elapsed_sec: float = Field(description="合成阶段耗时，单位秒")
    variants: list[VariantOutput] = Field(default_factory=list, description="去重变体视频列表")
    export_manifest: dict[str, object] = Field(
        default_factory=dict,
        description="标准对外交付协议 JSON，便于下游分发系统接入",
    )


class VoiceMeta(BaseModel):
    """多语种配音音色元数据。"""

    id: str = Field(description="音色唯一标识")
    name: str = Field(description="音色展示名称")
    language: str = Field(description="适用语种")
    gender: str = Field(description="声线性别标签")
    style: str = Field(description="配音风格定位")


class ScriptScene(BaseModel):
    """一体化前置剧本中的单个分幕场景条目。"""

    index: int = Field(description="分幕序号，从 1 开始")
    act: str = Field(default="展开", description="起承转合分幕标签")
    heading: str = Field(description="该幕核心标题")
    duration_sec: float = Field(default=5.0, ge=2.0, le=15.0, description="预计时长，单位秒")
    visual_summary: str = Field(description="通俗中文画面梗概，面向非技术运营编辑")
    narration: str = Field(description="完整自然口播台词")
    subtitle_text: str = Field(description="提炼后的屏幕花字或核心字幕")
    source_type: ShotSourceType = Field(default="ai_i2v", description="建议镜头来源")
    camera_shot: str = Field(default="中景", description="建议景别")
    camera_motion: str = Field(default="缓慢推进", description="建议运镜手法")
    lighting_mood: str = Field(default="自然质感", description="建议光影氛围")
    chain_from_previous: bool = Field(default=False, description="是否承接上一幕尾帧")


class ScriptDraft(BaseModel):
    """一体化前置商业剧本草稿，支持多轮对话打磨后一键编译为结构化分镜。"""

    title: str = Field(description="剧本标题")
    logline: str = Field(description="一句话核心看点与故事梗概")
    tone: str = Field(default="强反差吸睛", description="整体情绪基调与叙事风格")
    hook_strategy: str = Field(description="前三秒黄金钩子设计思路")
    target_duration_sec: int = Field(default=30, description="剧本目标总时长，单位秒")
    version: int = Field(default=1, description="剧本迭代版本号")
    revision_notes: list[str] = Field(default_factory=list, description="历次 AI 编剧改稿摘要")
    scenes: list[ScriptScene] = Field(default_factory=list, description="逐幕分场剧本明细")


class VideoProject(BaseModel):
    """短视频与长片生成任务主实体，记录完整生命周期与产物。"""

    id: str = Field(description="任务唯一标识")
    title: str = Field(description="任务标题")
    brief: str = Field(description="用户输入的创作目标与创意简报")
    template_id: str = Field(description="使用的母版标识")
    provider_id: str = Field(description="选用的视频生成引擎标识")
    image_provider_id: str = Field(default="local_image", description="选用的关键帧生图引擎标识")
    aspect_ratio: AspectRatio = Field(default="9:16", description="目标画面比例")
    language: str = Field(default="中文", description="目标语种")
    voice_id: str = Field(default="zh-CN-YunxiNeural", description="选用的多语配音音色 ID")
    bgm_mood: str = Field(default="upbeat", description="背景音乐氛围，支持 none upbeat cinematic tech")
    target_duration_sec: int = Field(default=30, ge=8, le=300, description="目标成片总时长，单位秒")
    variant_count: int = Field(default=3, ge=1, le=10, description="需要裂变的去重变体份数")
    recipe_id: str | None = Field(default=None, description="关联的参考视频配方 ID")
    asset_ids: list[str] = Field(default_factory=list, description="关联引用的素材 ID 列表")
    status: ProjectStatus = Field(default="draft", description="任务当前状态")
    script_draft: ScriptDraft | None = Field(default=None, description="前置一体化商业剧本草稿")
    storyboard: Storyboard | None = Field(default=None, description="结构化多幕分镜蓝图")
    compose_result: ComposeResult | None = Field(default=None, description="合成交付结果")
    total_cost_cny: float = Field(default=0.0, description="任务累计生成成本，单位元")
    total_elapsed_sec: float = Field(default=0.0, description="任务累计执行耗时，单位秒")
    redraw_count: int = Field(default=0, description="累计单镜重抽次数")
    approved: bool = Field(default=True, description="人工复核是否可用")
    created_at: datetime = Field(description="任务创建时间")
    updated_at: datetime = Field(description="任务最后更新时间")


class TemplateMeta(BaseModel):
    """母版元数据定义，支持后台动态覆盖展示文案与上架状态。"""

    id: str = Field(description="母版唯一标识")
    name: str = Field(description="母版展示名称")
    category: str = Field(description="母版形态分类")
    tag: str = Field(description="卡片角标文案")
    summary: str = Field(description="母版适用场景简介")
    rhythm_label: str = Field(description="镜头节奏结构说明")
    default_duration_sec: int = Field(description="建议默认时长，单位秒，实际可自由调整")
    default_aspect_ratio: AspectRatio = Field(description="默认画面比例")
    estimated_cost_cny: float = Field(description="参考预估成本，单位元")
    accent_gradient: str = Field(description="卡片视觉渐变预设")
    supports_hud_shell: bool = Field(default=False, description="是否默认启用交互画中画界面叠层")
    enabled: bool = Field(default=True, description="是否向前台创作端上架开放")
    system_prompt: str = Field(default="", description="后台隐藏系统约束提示词，前台不可见")


class ProviderMeta(BaseModel):
    """视频生成引擎元数据定义。"""

    id: str = Field(description="引擎唯一标识")
    name: str = Field(description="引擎展示名称")
    vendor: str = Field(description="所属厂商名称")
    tagline: str = Field(description="能力特性一句话说明")
    badge: str = Field(default="", description="推荐标签")
    supports_reference_images: bool = Field(default=True, description="是否支持多参考图主体锁定")
    supports_first_last_frame: bool = Field(default=False, description="是否支持首尾帧过渡控制")
    supports_native_audio: bool = Field(default=False, description="是否支持原生音画同步")
    price_per_sec_cny: float = Field(description="每秒参考计费单价，单位元")
    configured: bool = Field(default=True, description="后台是否已配置有效凭证")
    enabled: bool = Field(default=True, description="是否已向前台开放上架")


class ImageProviderMeta(BaseModel):
    """关键帧生图融合引擎元数据定义。"""

    id: str = Field(description="生图引擎唯一标识")
    name: str = Field(description="生图引擎展示名称")
    vendor: str = Field(description="所属厂商名称")
    tagline: str = Field(description="生图能力说明")
    badge: str = Field(default="", description="推荐标签")
    price_per_image_cny: float = Field(default=0.0, description="单张参考生成成本，单位元")
    configured: bool = Field(default=True, description="后台是否已配置有效凭证")
    enabled: bool = Field(default=True, description="是否已向前台启用")


class StrategyMeta(BaseModel):
    """镜头创作手法策略元数据。"""

    id: str = Field(description="策略唯一标识")
    name: str = Field(description="策略名称")
    source_type: ShotSourceType = Field(description="对应的镜头来源类型")
    summary: str = Field(description="策略行为说明")


class RuntimeModelConfig(BaseModel):
    """后台脱敏后的视频与生图模型全局配置。"""

    default_provider_id: str = Field(default="local_studio", description="全局默认视频生成引擎 ID")
    enabled_provider_ids: list[str] = Field(
        default_factory=lambda: ["local_studio"],
        description="允许在前台展示与调用的视频引擎 ID 列表",
    )
    default_image_provider_id: str = Field(default="local_image", description="全局默认关键帧生图引擎 ID")
    enabled_image_provider_ids: list[str] = Field(
        default_factory=lambda: ["local_image", "nano_banana", "seedream_45"],
        description="允许启用的关键帧生图引擎 ID 列表",
    )
    gemini_api_key_set: bool = Field(default=False, description="是否已配置 Google Gemini 与 Veo 密钥")
    volc_api_key_set: bool = Field(default=False, description="是否已配置火山引擎密钥")
    volc_seedance_endpoint: str = Field(default="", description="火山引擎 Seedance 视频接入点 ID")
    volc_seedream_endpoint: str = Field(default="", description="火山引擎 Seedream 生图接入点 ID")
    kling_access_key_set: bool = Field(default=False, description="是否已配置可灵访问凭证")
    enable_vlm_qa: bool = Field(default=True, description="是否开启 VLM 自动抽帧质检门禁")
    max_qa_retries: int = Field(default=1, description="质检未通过时单镜最大自动重试次数")


class RuntimeModelConfigUpdate(BaseModel):
    """后台更新模型凭证与路由配置的请求体，未传字段保持原值。"""

    default_provider_id: str | None = Field(default=None, description="新的默认视频引擎 ID")
    enabled_provider_ids: list[str] | None = Field(default=None, description="前台上架的视频引擎 ID 列表")
    default_image_provider_id: str | None = Field(default=None, description="新的默认生图引擎 ID")
    enabled_image_provider_ids: list[str] | None = Field(
        default=None, description="启用的关键帧生图引擎 ID 列表"
    )
    gemini_api_key: str | None = Field(default=None, description="Google Gemini API Key")
    volc_api_key: str | None = Field(default=None, description="火山引擎 Ark API Key")
    volc_seedance_endpoint: str | None = Field(default=None, description="火山引擎 Seedance 视频接入点 ID")
    volc_seedream_endpoint: str | None = Field(default=None, description="火山引擎 Seedream 生图接入点 ID")
    kling_access_key: str | None = Field(default=None, description="可灵 API 访问令牌")
    kling_secret_key: str | None = Field(default=None, description="可灵 API 签名密钥")
    enable_vlm_qa: bool | None = Field(default=None, description="是否开启自动抽帧质检")
    max_qa_retries: int | None = Field(default=None, ge=0, le=3, description="质检最大重试次数")


class TemplateConfigOverride(BaseModel):
    """后台覆盖母版配置与上下架状态的请求体。"""

    enabled: bool | None = Field(default=None, description="是否上架至前台")
    name: str | None = Field(default=None, description="自定义展示名称")
    category: str | None = Field(default=None, description="自定义分类名称")
    tag: str | None = Field(default=None, description="自定义角标")
    summary: str | None = Field(default=None, description="自定义母版简介")
    rhythm_label: str | None = Field(default=None, description="自定义节奏说明")
    system_prompt: str | None = Field(default=None, description="后台隐藏系统约束提示词")


class DictionaryConfig(BaseModel):
    """后台维护的全局动态分类字典。"""

    asset_categories: list[str] = Field(
        default_factory=list,
        description="素材分类可选标签列表，为空时前台展示自由输入框",
    )
    languages: list[str] = Field(
        default_factory=lambda: ["中文", "English", "Español"],
        description="前台支持选择的输出语种列表",
    )


class AddShotRequest(BaseModel):
    """向现有分镜蓝图追加新镜头的请求体。"""

    act: str = Field(default="展开", description="所属分幕名称")
    title: str = Field(default="新增镜头", description="镜头标题")
    source_type: ShotSourceType = Field(default="ai_i2v", description="镜头来源类型")
    duration_sec: float = Field(default=5.0, ge=2.0, le=15.0, description="镜头时长，单位秒")
    prompt: str = Field(default="", description="画面描述提示词")
    narration: str = Field(default="", description="口播台词")
    subtitle_text: str = Field(default="", description="叠加字幕文案")
    chain_from_previous: bool = Field(default=True, description="是否承接上一镜尾帧实现连续画面")


class UpdateShotRequest(BaseModel):
    """单镜内容、导演控镜参数、时长与尾帧衔接微调请求体。"""

    act: str | None = Field(default=None, description="所属分幕标签")
    title: str | None = Field(default=None, description="新的镜头标题")
    source_type: ShotSourceType | None = Field(default=None, description="切换镜头来源类型")
    duration_sec: float | None = Field(default=None, ge=2.0, le=15.0, description="调整镜头时长，单位秒")
    prompt: str | None = Field(default=None, description="新的画面提示词")
    narration: str | None = Field(default=None, description="新的口播台词")
    subtitle_text: str | None = Field(default=None, description="新的叠加字幕文本")
    camera_shot: str | None = Field(default=None, description="导演景别设置")
    camera_motion: str | None = Field(default=None, description="导演运镜设置")
    lighting_mood: str | None = Field(default=None, description="画面光影氛围设置")
    real_clip_asset_id: str | None = Field(
        default=None, description="重新绑定的实拍素材 ID，空串表示自动匹配"
    )
    chain_from_previous: bool | None = Field(default=None, description="是否承接上一镜尾帧")


class UpdateApprovalRequest(BaseModel):
    """更新成片人工复核可用状态的请求体。"""

    approved: bool = Field(description="标记该成片是否可直接交付使用")


class ProviderTestResult(BaseModel):
    """模型引擎凭证与连通性检测结果。"""

    provider_id: str = Field(description="被检测的引擎 ID")
    ok: bool = Field(description="检测是否通过")
    message: str = Field(description="检测结果说明")


class CreateProjectRequest(BaseModel):
    """创建视频生成任务并按目标总时长规划分镜蓝图的请求体。"""

    title: str | None = Field(default=None, description="可选任务标题，不传则根据母版与简报自动生成")
    brief: str = Field(min_length=1, description="创作简报或核心画面目标")
    template_id: str = Field(default="hook_mix", description="目标母版标识")
    provider_id: str = Field(default="local_studio", description="目标视频生成引擎标识")
    image_provider_id: str | None = Field(default=None, description="可选关键帧生图引擎标识")
    aspect_ratio: AspectRatio = Field(default="9:16", description="输出画幅比例")
    language: str = Field(default="中文", description="口播与字幕语种")
    voice_id: str | None = Field(default=None, description="可选默认配音音色 ID")
    bgm_mood: str = Field(default="upbeat", description="背景音乐氛围标识")
    target_duration_sec: int = Field(
        default=30,
        ge=8,
        le=300,
        description="目标成片总时长，单位秒，支持 8 秒至 300 秒自由规划",
    )
    variant_count: int = Field(default=3, ge=1, le=10, description="需输出的去重变体份数")
    asset_ids: list[str] = Field(default_factory=list, description="本次创作引用的素材 ID 列表")
    recipe_id: str | None = Field(default=None, description="可选关联的参考爆款配方 ID")
    auto_generate: bool = Field(default=False, description="是否在规划分镜后立即进入异步全链生成")


class RedrawShotRequest(BaseModel):
    """单镜重抽请求体。"""

    prompt: str | None = Field(default=None, description="可选覆盖的新画面提示词")
    provider_id: str | None = Field(default=None, description="可选切换的视频生成引擎 ID")
    real_clip_asset_id: str | None = Field(default=None, description="可选切换绑定的实拍素材 ID")


class RedrawKeyframeRequest(BaseModel):
    """单镜重画高清首帧图的请求体。"""

    prompt: str | None = Field(default=None, description="可选覆盖的新首帧画面描述")
    image_provider_id: str | None = Field(default=None, description="可选切换的关键帧生图引擎 ID")


class ComposeProjectRequest(BaseModel):
    """合成主成片与去重变体包的请求体。"""

    variant_count: int | None = Field(default=None, ge=1, le=10, description="本次合成输出的变体数量")
    burn_subtitles: bool = Field(default=True, description="是否通过程序化图层叠加时间轴字幕")
    enable_hud_shell: bool | None = Field(
        default=None, description="是否强制启用交互画中画外壳，不传则沿用母版默认配置"
    )
    bgm_mood: str | None = Field(default=None, description="可选覆盖背景音乐氛围：none upbeat cinematic tech")
    use_tts_audio: bool = Field(default=True, description="是否在合成时优先混入真实配音音轨")


class PolishScriptRequest(BaseModel):
    """AI 编剧多轮对话与快捷润色打磨剧本请求体。"""

    instruction: str = Field(default="", description="用户的自然语言改稿要求")
    quick_action: str | None = Field(
        default=None,
        description="快捷润色指令：hook_stronger more_colloquial tighter_pacing add_act",
    )


class UpdateScriptRequest(BaseModel):
    """手动微调剧本结构、配音音色与定妆资产绑定请求体。"""

    title: str | None = Field(default=None, description="剧本标题")
    logline: str | None = Field(default=None, description="一句话核心看点")
    tone: str | None = Field(default=None, description="整体基调")
    hook_strategy: str | None = Field(default=None, description="开头钩子策略")
    voice_id: str | None = Field(default=None, description="选用的配音音色 ID")
    bgm_mood: str | None = Field(default=None, description="背景音乐氛围")
    asset_ids: list[str] | None = Field(default=None, description="更新本次定妆锁定的素材 ID 列表")
    scenes: list[ScriptScene] | None = Field(default=None, description="编辑后的完整分幕剧本列表")


class GenerateTtsRequest(BaseModel):
    """批量或单镜生成多语真实配音请求体。"""

    voice_id: str | None = Field(default=None, description="可选覆盖配音音色 ID")
    shot_id: str | None = Field(default=None, description="仅重配某一镜时传入该镜头 ID，留空则全片并发配音")


class MetricsOverview(BaseModel):
    """全局任务生产指标概览。"""

    total_projects: int = Field(description="总任务数")
    composed_projects: int = Field(description="已完成合成的成片数")
    usable_rate_pct: float = Field(description="人工复核可用率百分比")
    avg_cost_cny: float = Field(description="已成片单条平均成本，单位元")
    avg_elapsed_sec: float = Field(description="已成片平均生成耗时，单位秒")
    total_redraws: int = Field(description="累计单镜重抽次数")


class EnhancePromptRequest(BaseModel):
    """前台提示词润色助手请求体。"""

    raw_prompt: str = Field(min_length=1, description="用户输入的原始口语化创意描述")
    template_id: str = Field(default="hook_mix", description="当前选中的母版标识")
    aspect_ratio: AspectRatio = Field(default="9:16", description="目标画幅比例")
    language: str = Field(default="中文", description="目标语种")
    asset_handles: list[str] = Field(default_factory=list, description="已勾选或通过 @ 引用的素材标识")


class EnhancePromptResponse(BaseModel):
    """前台提示词润色助手返回体。"""

    enhanced_prompt: str = Field(description="润色扩写后的专业分镜创意指令")
    tips: list[str] = Field(default_factory=list, description="拍摄与镜头节奏建议要点")
