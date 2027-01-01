import type {
  AspectRatio,
  AssetItem,
  AssetKind,
  AudioMixMode,
  BrandKitItem,
  CanvasBoardItem,
  CanvasNodeItem,
  CarouselDeckResponse,
  CarouselSlideOutput,
  ComfyUiTaskResult,
  ComfyWorkflowType,
  DictionaryConfig,
  EngineRecommendation,
  EnhancePromptResponse,
  FlowDefaultSettings,
  FlowSession,
  FlowStreamEvent,
  HudTheme,
  ImageProviderMeta,
  ProviderMeta,
  ScriptScene,
  ShotSourceType,
  SocialCopyBundle,
  StudioImageBatchResponse,
  SubtitleStyle,
  TemplateMeta,
  VideoProject,
  ViralRecipe,
  VoiceMeta,
} from '../types/vidforge';

const API_BASE = '/api/v1';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...init?.headers,
    },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail || `请求失败 ${res.status}`);
  }
  return res.json() as Promise<T>;
}

/**
 * 前台创作工作台 API 客户端（/api/v1）。
 * 覆盖四闸门制片流：素材资产、动态多幕分镜、关键帧先行画板、并发视频生成与热点四维拆解。
 */
export const api = {
  /** 查询后台已上架母版列表 */
  listTemplates: () => request<TemplateMeta[]>('/templates'),
  /** 查询后台已启用视频引擎 */
  listProviders: () => request<ProviderMeta[]>('/providers'),
  /** 查询后台已启用关键帧生图引擎 */
  listImageProviders: () => request<ImageProviderMeta[]>('/image-providers'),
  /** 查询可用多语种神经网络配音音色 */
  listVoices: () => request<VoiceMeta[]>('/voices'),
  /** 读取后台动态分类与语种字典 */
  getDictionaries: () => request<DictionaryConfig>('/dictionaries'),
  /** 获取全部已入库素材，支持按对话项目 ID 过滤 */
  listAssets: (sessionId?: string) =>
    request<AssetItem[]>(sessionId ? `/assets?session_id=${encodeURIComponent(sessionId)}` : '/assets'),
  /** 获取历史四维拆解热点配方 */
  listRecipes: () => request<ViralRecipe[]>('/recipes'),
  /** 获取全部视频任务 */
  listProjects: () => request<VideoProject[]>('/projects'),

  /** 上传并入库新素材 */
  uploadAsset: (params: {
    file: File;
    groupName: string;
    tagHandle: string;
    title: string;
    kind: AssetKind;
    category: string;
    sessionId?: string;
  }) => {
    const form = new FormData();
    form.append('file', params.file);
    form.append('group_name', params.groupName);
    form.append('tag_handle', params.tagHandle);
    form.append('title', params.title);
    form.append('kind', params.kind);
    form.append('category', params.category);
    if (params.sessionId) {
      form.append('session_id', params.sessionId);
    }
    return request<AssetItem>('/assets/upload', { method: 'POST', body: form });
  },

  /** 删除指定素材 */
  deleteAsset: (assetId: string) =>
    request<{ deleted: boolean }>(`/assets/${assetId}`, { method: 'DELETE' }),

  /** 重命名资产项目分组 */
  renameAssetGroup: (payload: { old_name: string; new_name: string }) =>
    request<{ updated: number }>('/assets/groups/rename', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  /** 提示词润色扩写助手 */
  enhancePrompt: (payload: {
    raw_prompt: string;
    template_id: string;
    aspect_ratio: AspectRatio;
    language: string;
    asset_handles: string[];
  }) =>
    request<EnhancePromptResponse>('/prompt/enhance', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 四维深度拆解参考视频 */
  analyzeReference: (params: {
    title: string;
    sourceUrl?: string;
    assetId?: string;
    targetDurationHint?: number;
    file?: File | null;
  }) => {
    const form = new FormData();
    form.append('title', params.title);
    form.append('source_url', params.sourceUrl || '');
    form.append('asset_id', params.assetId || '');
    form.append('target_duration_hint', String(params.targetDurationHint || 30));
    if (params.file) {
      form.append('file', params.file);
    }
    return request<ViralRecipe>('/recipes/analyze', { method: 'POST', body: form });
  },

  /** 删除指定拆解配方 */
  deleteRecipe: (recipeId: string) =>
    request<{ deleted: boolean }>(`/recipes/${recipeId}`, { method: 'DELETE' }),

  /** 创建任务并按自由目标时长规划多幕分镜 */
  createProject: (payload: {
    title?: string;
    brief: string;
    template_id: string;
    provider_id: string;
    image_provider_id?: string;
    aspect_ratio: AspectRatio;
    language: string;
    target_duration_sec: number;
    variant_count: number;
    asset_ids: string[];
    recipe_id?: string | null;
    auto_generate?: boolean;
  }) =>
    request<VideoProject>('/projects', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 追加新分镜镜头 */
  addShot: (
    projectId: string,
    payload: {
      act: string;
      title: string;
      source_type: ShotSourceType;
      duration_sec: number;
      prompt: string;
      narration: string;
      subtitle_text: string;
      chain_from_previous: boolean;
    }
  ) =>
    request<VideoProject>(`/projects/${projectId}/shots`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 删除指定分镜镜头 */
  deleteShot: (projectId: string, shotId: string) =>
    request<VideoProject>(`/projects/${projectId}/shots/${shotId}`, {
      method: 'DELETE',
    }),

  /** AI 编剧多轮打磨剧本 */
  polishScript: (
    projectId: string,
    payload: { instruction?: string; quick_action?: string | null }
  ) =>
    request<VideoProject>(`/projects/${projectId}/script/polish`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 保存手动编辑后的商业剧本与定妆配置 */
  updateScript: (
    projectId: string,
    payload: {
      title?: string;
      logline?: string;
      tone?: string;
      hook_strategy?: string;
      voice_id?: string;
      bgm_mood?: string;
      asset_ids?: string[];
      scenes?: ScriptScene[];
    }
  ) =>
    request<VideoProject>(`/projects/${projectId}/script`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  /** 定稿剧本并编译为结构化多幕分镜 */
  compileScript: (projectId: string) =>
    request<VideoProject>(`/projects/${projectId}/script/compile`, {
      method: 'POST',
    }),

  /** 并发合成全片或单镜真实多语配音 */
  generateTts: (projectId: string, payload: { voice_id?: string; shot_id?: string | null }) =>
    request<VideoProject>(`/projects/${projectId}/tts`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 编辑单镜参数与文案 */
  updateShot: (
    projectId: string,
    shotId: string,
    payload: {
      act?: string;
      title?: string;
      source_type?: ShotSourceType;
      duration_sec?: number;
      prompt?: string;
      narration?: string;
      subtitle_text?: string;
      camera_shot?: string;
      camera_motion?: string;
      lighting_mood?: string;
      real_clip_asset_id?: string;
      chain_from_previous?: boolean;
    }
  ) =>
    request<VideoProject>(`/projects/${projectId}/shots/${shotId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  /** 并发批量生成高清首帧画板 */
  generateKeyframes: (projectId: string) =>
    request<VideoProject>(`/projects/${projectId}/keyframes?background=true`, {
      method: 'POST',
    }),

  /** 单独重画某一镜高清首帧图 */
  redrawKeyframe: (projectId: string, shotId: string, payload: { prompt?: string }) =>
    request<VideoProject>(`/projects/${projectId}/shots/${shotId}/keyframe`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 后台并发扇出生成全部镜头视频 */
  generateProjectShots: (projectId: string) =>
    request<VideoProject>(`/projects/${projectId}/generate?background=true`, {
      method: 'POST',
    }),

  /** 单独重抽某一镜视频片段 */
  redrawShot: (
    projectId: string,
    shotId: string,
    payload: { prompt?: string; provider_id?: string; real_clip_asset_id?: string }
  ) =>
    request<VideoProject>(`/projects/${projectId}/shots/${shotId}/redraw`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 合成主成片并输出去重变体包 */
  composeProject: (
    projectId: string,
    payload: {
      variant_count?: number;
      burn_subtitles?: boolean;
      enable_hud_shell?: boolean;
      bgm_mood?: string;
      use_tts_audio?: boolean;
      audio_mix_mode?: AudioMixMode;
      subtitle_style?: SubtitleStyle;
      hud_theme?: HudTheme;
    }
  ) =>
    request<VideoProject>(`/projects/${projectId}/compose`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 获取全部 Flow 对话制片项目 */
  listFlowSessions: () => request<FlowSession[]>('/flow/sessions'),

  /** 新建 Flow 对话制片项目 */
  createFlowSession: (payload: {
    title?: string;
    knowledge_notes?: string;
    settings?: Partial<FlowDefaultSettings>;
  }) =>
    request<FlowSession>('/flow/sessions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 更新对话项目默认模型与输出设置 */
  updateFlowSettings: (
    sessionId: string,
    payload: Partial<FlowDefaultSettings> & { title?: string; knowledge_notes?: string }
  ) =>
    request<FlowSession>(`/flow/sessions/${sessionId}/settings`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  /** 删除对话项目 */
  deleteFlowSession: (sessionId: string) =>
    request<{ deleted: boolean }>(`/flow/sessions/${sessionId}`, { method: 'DELETE' }),

  /** 流式发送对话消息并实时接收工具步骤与中间产物 */
  streamFlowMessage: async (
    sessionId: string,
    payload: { text: string; attached_asset_ids: string[]; deep_thinking?: boolean },
    onEvent: (evt: FlowStreamEvent) => void
  ): Promise<FlowSession | null> => {
    const res = await fetch(`${API_BASE}/flow/sessions/${sessionId}/messages/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok || !res.body) {
      const body = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(body.detail || `对话执行失败 ${res.status}`);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';
    let latestSession: FlowSession | null = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const chunks = buffer.split('\n\n');
      buffer = chunks.pop() || '';
      for (const chunk of chunks) {
        const line = chunk
          .split('\n')
          .find((l) => l.startsWith('data: '));
        if (!line) continue;
        try {
          const evt = JSON.parse(line.slice(6)) as FlowStreamEvent;
          onEvent(evt);
          if (evt.type === 'session_updated' && evt.session) {
            latestSession = evt.session;
          }
          if (evt.type === 'error' && typeof evt.message === 'string') {
            throw new Error(evt.message);
          }
        } catch (err) {
          if (err instanceof Error && err.message && !err.message.includes('JSON')) {
            throw err;
          }
        }
      }
    }
    return latestSession;
  },

  /** 将对话沉淀的资产一键推送至四步制片台 */
  promoteFlowSession: (
    sessionId: string,
    payload: { title?: string; language?: string; variant_count?: number }
  ) =>
    request<VideoProject>(`/flow/sessions/${sessionId}/promote`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 图片工坊批量生成商业图片 */
  generateStudioImages: (payload: {
    prompt: string;
    style_preset?: string;
    image_provider_id: string;
    aspect_ratio: AspectRatio;
    count: number;
    reference_asset_ids: string[];
    project_group: string;
    transparent_background?: boolean;
    best_of_n?: boolean;
    brand_kit_id?: string | null;
  }) =>
    request<StudioImageBatchResponse>('/studio/images', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 升格 480p 预演镜头为 1080p 或 4K 高清成片 */
  promoteDraftShot: (projectId: string, shotId: string, resolution: '1080p' | '4k' = '1080p') =>
    request<VideoProject>(`/projects/${projectId}/shots/${shotId}/promote-draft`, {
      method: 'POST',
      body: JSON.stringify({ resolution }),
    }),

  /** 运行特种图像增强任务：透明去背、结构重绘、多视角图板 */
  runComfyUiTask: (payload: {
    workflow_type: ComfyWorkflowType;
    source_asset_id: string;
    prompt?: string;
    project_group?: string;
  }) =>
    request<ComfyUiTaskResult>('/extensions/comfyui/run', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 获取主体定妆与品牌风格卡列表 */
  listBrandKits: () => request<BrandKitItem[]>('/brand-kits'),

  /** 新建主体定妆与品牌风格卡 */
  createBrandKit: (payload: {
    name: string;
    visual_style: string;
    color_palette: string[];
    selling_points: string[];
    forbidden_words: string[];
    anchor_asset_ids: string[];
    default_aspect_ratio: AspectRatio;
  }) =>
    request<BrandKitItem>('/brand-kits', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 更新主体定妆风格卡 */
  updateBrandKit: (
    kitId: string,
    payload: Partial<{
      name: string;
      visual_style: string;
      color_palette: string[];
      selling_points: string[];
      forbidden_words: string[];
      anchor_asset_ids: string[];
      default_aspect_ratio: AspectRatio;
    }>
  ) =>
    request<BrandKitItem>(`/brand-kits/${kitId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  /** 删除主体定妆风格卡 */
  deleteBrandKit: (kitId: string) =>
    request<{ deleted: boolean }>(`/brand-kits/${kitId}`, { method: 'DELETE' }),

  /** 按场景意图智能推荐图像与视频引擎组合 */
  recommendEngines: (intent: string) =>
    request<EngineRecommendation>(`/providers/recommend?intent=${encodeURIComponent(intent)}`),

  /** 图文工坊一键生成多页轮播图文 */
  generateCarousel: (payload: {
    topic: string;
    template_id: string;
    page_count: number;
    aspect_ratio: AspectRatio;
    language: string;
    image_provider_id: string;
    reference_asset_ids: string[];
    project_group: string;
    overlay_text: boolean;
  }) =>
    request<CarouselDeckResponse>('/studio/carousel', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 重绘或修改多页图文中的单页 */
  redrawCarouselSlide: (payload: {
    index: number;
    total_pages: number;
    role: string;
    headline: string;
    body: string;
    prompt: string;
    aspect_ratio: AspectRatio;
    image_provider_id: string;
    reference_asset_ids: string[];
    project_group: string;
    overlay_text: boolean;
  }) =>
    request<CarouselSlideOutput>('/studio/carousel/redraw-slide', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 获取持久化灵感画布列表 */
  listCanvasBoards: () => request<CanvasBoardItem[]>('/canvas/boards'),

  /** 新建持久化灵感画布 */
  createCanvasBoard: (payload: {
    title?: string;
    nodes?: CanvasNodeItem[];
    viewport?: { x: number; y: number; zoom: number };
  }) =>
    request<CanvasBoardItem>('/canvas/boards', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 更新画布标题、节点布局或视口状态 */
  updateCanvasBoard: (
    boardId: string,
    payload: {
      title?: string;
      nodes?: CanvasNodeItem[];
      viewport?: { x: number; y: number; zoom: number };
    }
  ) =>
    request<CanvasBoardItem>(`/canvas/boards/${boardId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  /** 删除指定灵感画布 */
  deleteCanvasBoard: (boardId: string) =>
    request<{ deleted: boolean }>(`/canvas/boards/${boardId}`, { method: 'DELETE' }),

  /** 一键复用项目为新草稿 */
  duplicateProject: (projectId: string) =>
    request<VideoProject>(`/projects/${projectId}/duplicate`, { method: 'POST' }),

  /** 一键生成四平台社媒发布文案与话题标签 */
  generateSocialCopy: (projectId: string) =>
    request<SocialCopyBundle>(`/projects/${projectId}/social-copy`, { method: 'POST' }),

  /** 获取完整商业交付包 ZIP 下载链接 */
  getProjectExportZipUrl: (projectId: string) => `${API_BASE}/projects/${projectId}/export.zip`,

  /** 镜头无缝续写延长 */
  extendShot: (
    projectId: string,
    shotId: string,
    payload: { extra_sec?: number; prompt?: string }
  ) =>
    request<VideoProject>(`/projects/${projectId}/shots/${shotId}/extend`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 镜头高清超分放大 */
  upscaleShot: (
    projectId: string,
    shotId: string,
    payload: { resolution?: '1080p' | '4k' }
  ) =>
    request<VideoProject>(`/projects/${projectId}/shots/${shotId}/upscale`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
};
