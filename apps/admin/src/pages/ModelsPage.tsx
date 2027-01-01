import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Check, PlugZap, Save } from 'lucide-react';
import { useEffect, useState } from 'react';

import { adminApi } from '../api/client';
import type { ImageProviderMeta, ProviderMeta, RuntimeModelConfig } from '../types/admin';

interface ModelsPageProps {
  config?: RuntimeModelConfig;
  providers: ProviderMeta[];
  imageProviders: ImageProviderMeta[];
  onNotify: (msg: string) => void;
}

export function ModelsPage({ config, providers, imageProviders, onNotify }: ModelsPageProps) {
  const queryClient = useQueryClient();

  const [geminiKey, setGeminiKey] = useState('');
  const [volcKey, setVolcKey] = useState('');
  const [volcEndpoint, setVolcEndpoint] = useState('');
  const [volcSeedance26Endpoint, setVolcSeedance26Endpoint] = useState('');
  const [volcSeedreamEndpoint, setVolcSeedreamEndpoint] = useState('');
  const [volcSeedream55Endpoint, setVolcSeedream55Endpoint] = useState('');
  const [klingKey, setKlingKey] = useState('');
  const [openrouterKey, setOpenrouterKey] = useState('');
  const [openApiKey, setOpenApiKey] = useState('');
  const [comfyuiBaseUrl, setComfyuiBaseUrl] = useState('');
  const [enableBestOfN, setEnableBestOfN] = useState(false);
  const [enableHashCache, setEnableHashCache] = useState(true);
  const [defaultProvider, setDefaultProvider] = useState('local_studio');
  const [enabledIds, setEnabledIds] = useState<string[]>(['local_studio']);
  const [defaultImageProvider, setDefaultImageProvider] = useState('local_image');
  const [enabledImageIds, setEnabledImageIds] = useState<string[]>([
    'local_image',
    'nano_banana_3',
    'seedream_55',
    'seedream_45',
  ]);

  useEffect(() => {
    if (config) {
      setVolcEndpoint(config.volc_seedance_endpoint || '');
      setVolcSeedance26Endpoint(config.volc_seedance26_endpoint || '');
      setVolcSeedreamEndpoint(config.volc_seedream_endpoint || '');
      setVolcSeedream55Endpoint(config.volc_seedream55_endpoint || '');
      setComfyuiBaseUrl(config.comfyui_base_url || '');
      setEnableBestOfN(Boolean(config.enable_best_of_n_keyframes));
      setEnableHashCache(config.enable_content_hash_cache ?? true);
      setDefaultProvider(config.default_provider_id || 'local_studio');
      setEnabledIds(config.enabled_provider_ids || ['local_studio']);
      setDefaultImageProvider(config.default_image_provider_id || 'local_image');
      setEnabledImageIds(config.enabled_image_provider_ids || ['local_image']);
    }
  }, [config]);

  const saveMutation = useMutation({
    mutationFn: adminApi.updateModelConfig,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-config'] });
      queryClient.invalidateQueries({ queryKey: ['admin-providers'] });
      queryClient.invalidateQueries({ queryKey: ['admin-image-providers'] });
      setGeminiKey('');
      setVolcKey('');
      setKlingKey('');
      setOpenrouterKey('');
      setOpenApiKey('');
      onNotify('模型配置已保存并同步至前台');
    },
    onError: (err: Error) => onNotify(err.message),
  });

  const comfyTestMutation = useMutation({
    mutationFn: adminApi.getComfyUiStatus,
    onSuccess: (res) => onNotify(`ComfyUI：${res.detail}`),
    onError: (err: Error) => onNotify(err.message),
  });

  const testMutation = useMutation({
    mutationFn: adminApi.testProvider,
    onSuccess: (res) => onNotify(`${res.provider_id}：${res.message}`),
    onError: (err: Error) => onNotify(err.message),
  });

  const toggleImageEnabled = (id: string) => {
    const next = enabledImageIds.includes(id)
      ? enabledImageIds.filter((x) => x !== id)
      : [...enabledImageIds, id];
    if (next.length === 0) {
      onNotify('至少保留一个可用生图引擎');
      return;
    }
    setEnabledImageIds(next);
    saveMutation.mutate({
      enabled_image_provider_ids: next,
      default_image_provider_id: next.includes(defaultImageProvider)
        ? defaultImageProvider
        : next[0],
    });
  };

  const toggleEnabled = (id: string) => {
    const next = enabledIds.includes(id)
      ? enabledIds.filter((x) => x !== id)
      : [...enabledIds, id];
    if (next.length === 0) {
      onNotify('至少保留一个可用引擎');
      return;
    }
    setEnabledIds(next);
    saveMutation.mutate({
      enabled_provider_ids: next,
      default_provider_id: next.includes(defaultProvider) ? defaultProvider : next[0],
    });
  };

  const handleSaveCredentials = () => {
    const payload: Record<string, unknown> = {
      default_provider_id: defaultProvider,
      enabled_provider_ids: enabledIds,
      default_image_provider_id: defaultImageProvider,
      enabled_image_provider_ids: enabledImageIds,
      volc_seedance_endpoint: volcEndpoint.trim(),
      volc_seedance26_endpoint: volcSeedance26Endpoint.trim(),
      volc_seedream_endpoint: volcSeedreamEndpoint.trim(),
      volc_seedream55_endpoint: volcSeedream55Endpoint.trim(),
      comfyui_base_url: comfyuiBaseUrl.trim(),
      enable_best_of_n_keyframes: enableBestOfN,
      enable_content_hash_cache: enableHashCache,
    };
    if (geminiKey.trim()) payload.gemini_api_key = geminiKey.trim();
    if (volcKey.trim()) payload.volc_api_key = volcKey.trim();
    if (klingKey.trim()) payload.kling_access_key = klingKey.trim();
    if (openrouterKey.trim()) payload.openrouter_api_key = openrouterKey.trim();
    if (openApiKey.trim()) payload.open_api_key = openApiKey.trim();
    saveMutation.mutate(payload);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-[18px] font-semibold text-[#1D1D1F]">模型引擎与密钥管理</h1>
        <p className="text-[12px] text-[#6E6E73] mt-0.5">
          统一配置各厂商接入凭证并控制哪些引擎向前台创作端开放
        </p>
      </div>

      {/* 凭证配置卡 */}
      <div className="rounded-[20px] bg-white border border-black/[0.06] p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-[14px] font-semibold text-[#1D1D1F]">厂商接入凭证</h2>
          <button
            type="button"
            disabled={saveMutation.isPending}
            onClick={handleSaveCredentials}
            className="h-9 px-4 rounded-xl bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
          >
            <Save className="w-3.5 h-3.5" />
            <span>{saveMutation.isPending ? '保存中' : '保存凭证'}</span>
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-[12px]">
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="font-medium text-[#1D1D1F]">Google Gemini 与多模态视频密钥</label>
              {config?.gemini_api_key_set && (
                <span className="inline-flex items-center gap-1 text-[11px] text-emerald-600 font-medium">
                  <Check className="w-3 h-3" /> 已配置
                </span>
              )}
            </div>
            <input
              type="password"
              value={geminiKey}
              onChange={(e) => setGeminiKey(e.target.value)}
              placeholder="输入 Gemini API Key 留空保持不变"
              className="w-full h-10 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] focus:border-[#F97316] outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="font-medium text-[#1D1D1F]">可灵访问凭证</label>
              {config?.kling_access_key_set && (
                <span className="inline-flex items-center gap-1 text-[11px] text-emerald-600 font-medium">
                  <Check className="w-3 h-3" /> 已配置
                </span>
              )}
            </div>
            <input
              type="password"
              value={klingKey}
              onChange={(e) => setKlingKey(e.target.value)}
              placeholder="输入可灵 API Token 留空保持不变"
              className="w-full h-10 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] focus:border-[#F97316] outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="font-medium text-[#1D1D1F]">火山引擎密钥</label>
              {config?.volc_api_key_set && (
                <span className="inline-flex items-center gap-1 text-[11px] text-emerald-600 font-medium">
                  <Check className="w-3 h-3" /> 已配置
                </span>
              )}
            </div>
            <input
              type="password"
              value={volcKey}
              onChange={(e) => setVolcKey(e.target.value)}
              placeholder="输入 Volcengine Ark API Key"
              className="w-full h-10 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] focus:border-[#F97316] outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <label className="font-medium text-[#1D1D1F]">火山 Seedance 2.5 接入点</label>
            <input
              type="text"
              value={volcEndpoint}
              onChange={(e) => setVolcEndpoint(e.target.value)}
              placeholder="输入 Seedance 2.5 模型 ID 或接入点"
              className="w-full h-10 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] focus:border-[#F97316] outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <label className="font-medium text-[#1D1D1F]">火山 Seedance 2.6 长镜头接入点</label>
            <input
              type="text"
              value={volcSeedance26Endpoint}
              onChange={(e) => setVolcSeedance26Endpoint(e.target.value)}
              placeholder="输入 dreamina-seedance-2-6 接入点"
              className="w-full h-10 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] focus:border-[#F97316] outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <label className="font-medium text-[#1D1D1F]">火山 Seedream 4.5 生图接入点</label>
            <input
              type="text"
              value={volcSeedreamEndpoint}
              onChange={(e) => setVolcSeedreamEndpoint(e.target.value)}
              placeholder="输入 Seedream 4.5 模型 ID"
              className="w-full h-10 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] focus:border-[#F97316] outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <label className="font-medium text-[#1D1D1F]">火山 Seedream 5.5 透明底接入点</label>
            <input
              type="text"
              value={volcSeedream55Endpoint}
              onChange={(e) => setVolcSeedream55Endpoint(e.target.value)}
              placeholder="输入 seedream-5-5 接入点"
              className="w-full h-10 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] focus:border-[#F97316] outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="font-medium text-[#1D1D1F]">OpenRouter 统一路由密钥</label>
              {config?.openrouter_api_key_set && (
                <span className="inline-flex items-center gap-1 text-[11px] text-emerald-600 font-medium">
                  <Check className="w-3 h-3" /> 已配置
                </span>
              )}
            </div>
            <input
              type="password"
              value={openrouterKey}
              onChange={(e) => setOpenrouterKey(e.target.value)}
              placeholder="一把密钥调用 Nano Banana 3、Omni、Veo、Hailuo 与 HappyWan"
              className="w-full h-10 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] focus:border-[#F97316] outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="font-medium text-[#1D1D1F]">企业开放接口鉴权密钥</label>
              {config?.open_api_key_set && (
                <span className="inline-flex items-center gap-1 text-[11px] text-emerald-600 font-medium">
                  <Check className="w-3 h-3" /> 已启用鉴权
                </span>
              )}
            </div>
            <input
              type="password"
              value={openApiKey}
              onChange={(e) => setOpenApiKey(e.target.value)}
              placeholder="供外部知识库与获客矩阵携带 X-VidForge-API-Key 调用"
              className="w-full h-10 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] focus:border-[#F97316] outline-none"
            />
          </div>

          <div className="space-y-1.5 md:col-span-2">
            <div className="flex items-center justify-between">
              <label className="font-medium text-[#1D1D1F]">外部 ComfyUI 特种节点服务地址</label>
              <button
                type="button"
                onClick={() => comfyTestMutation.mutate()}
                className="text-[11px] text-[#EA580C] hover:underline cursor-pointer"
              >
                检测连通性
              </button>
            </div>
            <input
              type="text"
              value={comfyuiBaseUrl}
              onChange={(e) => setComfyuiBaseUrl(e.target.value)}
              placeholder="例如 http://127.0.0.1:8188，留空则自动本地降级"
              className="w-full h-10 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] focus:border-[#F97316] outline-none"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-black/[0.05] text-[12px]">
          <label className="flex items-center justify-between px-3.5 py-2.5 rounded-xl bg-[#FAFAFC] border border-black/[0.06] cursor-pointer">
            <span className="font-medium text-[#1D1D1F]">关键帧双候选 VLM 智能选优</span>
            <input
              type="checkbox"
              checked={enableBestOfN}
              onChange={(e) => setEnableBestOfN(e.target.checked)}
              className="accent-[#F97316]"
            />
          </label>
          <label className="flex items-center justify-between px-3.5 py-2.5 rounded-xl bg-[#FAFAFC] border border-black/[0.06] cursor-pointer">
            <span className="font-medium text-[#1D1D1F]">镜头内容指纹增量缓存</span>
            <input
              type="checkbox"
              checked={enableHashCache}
              onChange={(e) => setEnableHashCache(e.target.checked)}
              className="accent-[#F97316]"
            />
          </label>
        </div>
      </div>

      {/* 关键帧生图引擎 */}
      <div className="rounded-[20px] bg-white border border-black/[0.06] overflow-hidden">
        <div className="px-5 py-4 border-b border-black/[0.05] flex items-center justify-between">
          <h2 className="text-[14px] font-semibold text-[#1D1D1F]">关键帧生图引擎</h2>
          <span className="text-[12px] text-[#8E8E93]">用于首帧先行画板与主体融合生成</span>
        </div>

        <div className="divide-y divide-black/[0.05]">
          {imageProviders.map((prov) => {
            const isEnabled = enabledImageIds.includes(prov.id);
            const isDefault = defaultImageProvider === prov.id;
            return (
              <div
                key={prov.id}
                className="px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 hover:bg-[#FAFAFC]"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-[13px] font-semibold text-[#1D1D1F]">{prov.name}</span>
                    <span className="text-[11px] px-2 py-0.5 rounded-md bg-[#F3F4F6] text-[#4B5563]">
                      {prov.vendor}
                    </span>
                    <span
                      className={`text-[11px] px-2 py-0.5 rounded-md font-medium ${
                        prov.configured
                          ? 'bg-emerald-50 text-emerald-700'
                          : 'bg-amber-50 text-amber-700'
                      }`}
                    >
                      {prov.configured ? '凭证就绪' : '待配凭证'}
                    </span>
                  </div>
                  <div className="text-[12px] text-[#6E6E73] mt-0.5">{prov.tagline}</div>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => testMutation.mutate(prov.id)}
                    className="h-8 px-3 rounded-xl bg-[#F8F8FB] hover:bg-gray-100 border border-black/[0.08] text-[12px] text-[#374151] inline-flex items-center gap-1 cursor-pointer"
                  >
                    <PlugZap className="w-3.5 h-3.5 text-[#F97316]" />
                    <span>检测</span>
                  </button>

                  <button
                    type="button"
                    disabled={!isEnabled || isDefault}
                    onClick={() => {
                      setDefaultImageProvider(prov.id);
                      saveMutation.mutate({ default_image_provider_id: prov.id });
                    }}
                    className={`h-8 px-3 rounded-xl text-[12px] font-medium border cursor-pointer ${
                      isDefault
                        ? 'bg-[#FFF4ED] border-[#FED7AA] text-[#EA580C]'
                        : 'bg-white border-black/[0.08] text-[#4B5563] hover:bg-gray-50 disabled:opacity-40'
                    }`}
                  >
                    {isDefault ? '当前默认' : '设为默认'}
                  </button>

                  <button
                    type="button"
                    onClick={() => toggleImageEnabled(prov.id)}
                    className={`h-8 px-3.5 rounded-xl text-[12px] font-medium transition-colors cursor-pointer ${
                      isEnabled
                        ? 'bg-[#1D1D1F] text-white'
                        : 'bg-[#F3F4F6] text-[#6B7280] hover:bg-gray-200'
                    }`}
                  >
                    {isEnabled ? '已上架' : '已下架'}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* 视频引擎上下架列表 */}
      <div className="rounded-[20px] bg-white border border-black/[0.06] overflow-hidden">
        <div className="px-5 py-4 border-b border-black/[0.05] flex items-center justify-between">
          <h2 className="text-[14px] font-semibold text-[#1D1D1F]">视频引擎上架与默认路由</h2>
          <span className="text-[12px] text-[#8E8E93]">关闭后前台将自动隐藏对应引擎</span>
        </div>

        <div className="divide-y divide-black/[0.05]">
          {providers.map((prov) => {
            const isEnabled = enabledIds.includes(prov.id);
            const isDefault = defaultProvider === prov.id;
            return (
              <div
                key={prov.id}
                className="px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 hover:bg-[#FAFAFC]"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-[13px] font-semibold text-[#1D1D1F]">{prov.name}</span>
                    <span className="text-[11px] px-2 py-0.5 rounded-md bg-[#F3F4F6] text-[#4B5563]">
                      {prov.vendor}
                    </span>
                    <span
                      className={`text-[11px] px-2 py-0.5 rounded-md font-medium ${
                        prov.configured
                          ? 'bg-emerald-50 text-emerald-700'
                          : 'bg-amber-50 text-amber-700'
                      }`}
                    >
                      {prov.configured ? '凭证就绪' : '待配凭证'}
                    </span>
                  </div>
                  <div className="text-[12px] text-[#6E6E73] mt-0.5">{prov.tagline}</div>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => testMutation.mutate(prov.id)}
                    className="h-8 px-3 rounded-xl bg-[#F8F8FB] hover:bg-gray-100 border border-black/[0.08] text-[12px] text-[#374151] inline-flex items-center gap-1 cursor-pointer"
                  >
                    <PlugZap className="w-3.5 h-3.5 text-[#F97316]" />
                    <span>检测</span>
                  </button>

                  <button
                    type="button"
                    disabled={!isEnabled || isDefault}
                    onClick={() => {
                      setDefaultProvider(prov.id);
                      saveMutation.mutate({ default_provider_id: prov.id });
                    }}
                    className={`h-8 px-3 rounded-xl text-[12px] font-medium border cursor-pointer ${
                      isDefault
                        ? 'bg-[#FFF4ED] border-[#FED7AA] text-[#EA580C]'
                        : 'bg-white border-black/[0.08] text-[#4B5563] hover:bg-gray-50 disabled:opacity-40'
                    }`}
                  >
                    {isDefault ? '当前默认' : '设为默认'}
                  </button>

                  <button
                    type="button"
                    onClick={() => toggleEnabled(prov.id)}
                    className={`h-8 px-3.5 rounded-xl text-[12px] font-medium transition-colors cursor-pointer ${
                      isEnabled
                        ? 'bg-[#1D1D1F] text-white'
                        : 'bg-[#F3F4F6] text-[#6B7280] hover:bg-gray-200'
                    }`}
                  >
                    {isEnabled ? '已上架' : '已下架'}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
