import type {
  ComfyUiStatusResponse,
  DictionaryConfig,
  ImageProviderMeta,
  OpenApiJobRecord,
  ProviderJobRecord,
  ProviderMeta,
  ProviderTestResult,
  RuntimeModelConfig,
  TemplateMeta,
  VideoProject,
} from '../types/admin';

const ADMIN_BASE = '/api/admin/v1';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${ADMIN_BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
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
 * 独立后台管理站 API 客户端（/api/admin/v1）。
 * 集中管理模型凭证、母版上下架规范、全局动态分类字典以及系统任务记录。
 */
export const adminApi = {
  /** 获取脱敏后的模型引擎凭证与路由策略 */
  getModelConfig: () => request<RuntimeModelConfig>('/models/config'),
  /** 更新模型凭证、默认路由及前台上架白名单 */
  updateModelConfig: (payload: Record<string, unknown>) =>
    request<RuntimeModelConfig>('/models/config', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  /** 查询全部已注册视频引擎 */
  listProviders: () => request<ProviderMeta[]>('/models/providers'),
  /** 查询全部已注册关键帧生图引擎 */
  listImageProviders: () => request<ImageProviderMeta[]>('/models/image-providers'),
  /** 检测指定模型引擎的凭证配置状态 */
  testProvider: (providerId: string) =>
    request<ProviderTestResult>(`/models/providers/${providerId}/test`, {
      method: 'POST',
    }),
  /** 查询全部母版元数据与隐藏系统提示词 */
  listTemplates: () => request<TemplateMeta[]>('/templates'),
  /** 覆盖母版上下架开关、文案或系统约束提示词 */
  updateTemplate: (templateId: string, payload: Record<string, unknown>) =>
    request<TemplateMeta[]>(`/templates/${templateId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  /** 读取全局动态分类字典 */
  getDictionaries: () => request<DictionaryConfig>('/dictionaries'),
  /** 保存动态分类字典并实时同步前台 */
  updateDictionaries: (payload: DictionaryConfig) =>
    request<DictionaryConfig>('/dictionaries', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  /** 查询系统全局视频生成任务 */
  listProjects: () => request<VideoProject[]>('/projects'),
  /** 删除指定任务记录 */
  deleteProject: (projectId: string) =>
    request<{ deleted: boolean }>(`/projects/${projectId}`, { method: 'DELETE' }),
  /** 查询计费模型外部任务账本 */
  listProviderJobs: () => request<ProviderJobRecord[]>('/jobs'),
  /** 断点续查远端计费任务 */
  resumeProviderJob: (jobId: string) =>
    request<ProviderJobRecord>(`/jobs/${jobId}/resume`, { method: 'POST' }),
  /** 查询企业开放接口任务与 Webhook 日志 */
  listOpenApiJobs: () => request<OpenApiJobRecord[]>('/open-jobs'),
  /** 检测外部 ComfyUI 微服务连通性 */
  getComfyUiStatus: () => request<ComfyUiStatusResponse>('/extensions/comfyui/status'),
};
