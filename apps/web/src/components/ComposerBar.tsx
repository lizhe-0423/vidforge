import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  ArrowRight,
  AtSign,
  ChevronDown,
  Clock,
  Gamepad2,
  Layers,
  Loader2,
  Plus,
  Sliders,
  Sparkles,
  Wand2,
  Wrench,
  Zap,
} from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import { api } from '../api/client';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type {
  AspectRatio,
  AssetItem,
  ImageProviderMeta,
  ProviderMeta,
  TemplateMeta,
} from '../types/vidforge';
import { MediaPickerModal } from './flow/MediaPickerModal';

interface ComposerBarProps {
  templates: TemplateMeta[];
  providers: ProviderMeta[];
  imageProviders: ImageProviderMeta[];
  languages: string[];
  assets: AssetItem[];
  isSubmitting: boolean;
  onPlanStoryboard: (autoGenerate: boolean) => void;
}

const TEMPLATE_ICONS: Record<string, typeof Zap> = {
  hook_mix: Zap,
  interactive_shell: Gamepad2,
  viral_remake: Sparkles,
  part_explainer: Wrench,
};

const DURATION_PRESETS = [
  { label: '15秒', sec: 15 },
  { label: '30秒', sec: 30 },
  { label: '60秒', sec: 60 },
  { label: '2分钟', sec: 120 },
  { label: '3分钟', sec: 180 },
];

export function ComposerBar({
  templates,
  providers,
  imageProviders,
  languages,
  assets,
  isSubmitting,
  onPlanStoryboard,
}: ComposerBarProps) {
  const queryClient = useQueryClient();
  const {
    templateId,
    providerId,
    imageProviderId,
    aspectRatio,
    language,
    targetDurationSec,
    variantCount,
    brief,
    selectedAssetIds,
    setTemplateId,
    setProviderId,
    setImageProviderId,
    setAspectRatio,
    setLanguage,
    setTargetDurationSec,
    setVariantCount,
    setBrief,
    toggleAssetId,
    showToast,
  } = useWorkspaceStore();

  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const [genMode, setGenMode] = useState<'storyboard' | 'quick'>('storyboard');
  const [openPopover, setOpenPopover] = useState<'model' | 'params' | null>(null);
  const [mediaModalOpen, setMediaModalOpen] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [promptTips, setPromptTips] = useState<string[]>([]);

  useEffect(() => {
    if (templates.length > 0 && !templates.some((t) => t.id === templateId)) {
      setTemplateId(templates[0].id);
    }
  }, [templates, templateId, setTemplateId]);

  useEffect(() => {
    if (providers.length > 0 && !providers.some((p) => p.id === providerId)) {
      setProviderId(providers[0].id);
    }
  }, [providers, providerId, setProviderId]);

  useEffect(() => {
    if (imageProviders.length > 0 && !imageProviders.some((p) => p.id === imageProviderId)) {
      setImageProviderId(imageProviders[0].id);
    }
  }, [imageProviders, imageProviderId, setImageProviderId]);

  const handleUploadFiles = async (files: File[]) => {
    if (files.length === 0) return;
    setIsUploading(true);
    try {
      for (const file of files) {
        const isVideo = file.type.startsWith('video/');
        const baseName = file.name.replace(/\.[^.]+$/, '') || '素材';
        const created = await api.uploadAsset({
          file,
          groupName: '视频工坊素材',
          tagHandle: baseName.slice(0, 12),
          title: baseName,
          kind: isVideo ? 'real_clip' : 'product_image',
          category: '',
        });
        if (!selectedAssetIds.includes(created.id)) {
          toggleAssetId(created.id);
        }
      }
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      showToast(`已上传 ${files.length} 项素材`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : '上传失败');
    } finally {
      setIsUploading(false);
    }
  };

  const activeTemplate = templates.find((t) => t.id === templateId) || templates[0];
  const activeProvider = providers.find((p) => p.id === providerId) || providers[0];
  const availableLanguages = languages.length > 0 ? languages : ['中文', 'English'];

  const selectedHandles = assets
    .filter((a) => selectedAssetIds.includes(a.id))
    .map((a) => a.tag_handle);

  const enhanceMutation = useMutation({
    mutationFn: api.enhancePrompt,
    onSuccess: (res) => {
      setBrief(res.enhanced_prompt);
      setPromptTips(res.tips || []);
      showToast('已为您润色为专业分镜指令');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const handleEnhanceClick = () => {
    const seed =
      brief.trim() || activeTemplate?.summary || '展示核心主体外观与多角度光影使用场景';
    enhanceMutation.mutate({
      raw_prompt: seed,
      template_id: templateId,
      aspect_ratio: aspectRatio,
      language,
      asset_handles: selectedHandles,
    });
  };

  const handleToggleAssetFromModal = (asset: AssetItem) => {
    toggleAssetId(asset.id);
    if (brief.endsWith('@')) {
      setBrief(brief.slice(0, -1));
    }
    textareaRef.current?.focus();
  };

  const durationText =
    targetDurationSec >= 60 && targetDurationSec % 60 === 0
      ? `${targetDurationSec / 60}分钟`
      : `${targetDurationSec}秒`;

  return (
    <div className="vf-composer rounded-[24px] p-4 md:p-5 relative">
      {/* 顶部母版快捷胶囊 + 右侧提示词助手 */}
      <div className="flex items-center justify-between gap-2 pb-3.5 border-b border-black/[0.05]">
        <div className="flex items-center gap-2 overflow-x-auto no-scrollbar py-0.5">
          {templates.map((tpl) => {
            const Icon = TEMPLATE_ICONS[tpl.id] || Layers;
            const active = tpl.id === templateId;
            return (
              <button
                key={tpl.id}
                type="button"
                onClick={() => setTemplateId(tpl.id)}
                className={`shrink-0 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-[12px] font-medium transition-all cursor-pointer ${
                  active
                    ? 'bg-[#FFF4ED] text-[#EA580C] border border-[#FDBA74]/70 shadow-[0_1px_4px_rgba(249,115,22,0.14)]'
                    : 'bg-[#F8F8FB] text-[#4B5563] border border-black/[0.05] hover:bg-black/[0.04]'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{tpl.name}</span>
              </button>
            );
          })}
        </div>

        <button
          type="button"
          disabled={enhanceMutation.isPending}
          onClick={handleEnhanceClick}
          className="shrink-0 inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-gradient-to-r from-[#FFF4ED] to-[#FFEDD5] hover:from-[#FFEDD5] hover:to-[#FED7AA] border border-[#FDBA74]/80 text-[#C2410C] text-[12px] font-semibold shadow-[0_1px_4px_rgba(249,115,22,0.12)] transition-all cursor-pointer disabled:opacity-50"
        >
          {enhanceMutation.isPending ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
          ) : (
            <Wand2 className="w-3.5 h-3.5" />
          )}
          <span>{enhanceMutation.isPending ? '润色中' : '提示词助手'}</span>
        </button>
      </div>

      {/* 中部：原地按项目选素材槽 + 输入区 */}
      <div className="flex flex-col sm:flex-row gap-3.5 pt-4 pb-3 relative">
        <button
          type="button"
          onClick={() => setMediaModalOpen(true)}
          className="group relative w-full sm:w-[92px] h-[72px] sm:h-[96px] shrink-0 rounded-2xl border border-dashed border-[#D4D4D8] hover:border-[#F97316] bg-[#FAFAFC] hover:bg-[#FFF9F5] transition-all flex sm:flex-col items-center justify-center gap-1.5 px-3 sm:px-1 cursor-pointer"
        >
          <div className="w-8 h-8 rounded-xl bg-white border border-black/[0.06] shadow-xs flex items-center justify-center text-[#F97316] group-hover:scale-105 transition-transform">
            <Plus className="w-4 h-4" />
          </div>
          <div className="text-left sm:text-center">
            <div className="text-[12px] font-medium text-[#374151]">
              {selectedAssetIds.length > 0 ? `已选 ${selectedAssetIds.length}` : '参考素材'}
            </div>
          </div>
        </button>

        <div className="flex-1 flex flex-col justify-between min-w-0 relative">
          {selectedAssetIds.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 mb-2">
              {assets
                .filter((a) => selectedAssetIds.includes(a.id))
                .map((asset) => (
                  <button
                    key={asset.id}
                    type="button"
                    onClick={() => toggleAssetId(asset.id)}
                    className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-lg text-[12px] font-medium border bg-[#FFF4ED] text-[#C2410C] border-[#FED7AA] cursor-pointer"
                  >
                    <span
                      className={`w-1.5 h-1.5 rounded-full ${
                        asset.kind === 'real_clip' ? 'bg-[#6366F1]' : 'bg-[#F97316]'
                      }`}
                    />
                    <span>{asset.tag_handle}</span>
                    <span className="text-[11px] opacity-75">{asset.title}</span>
                  </button>
                ))}
            </div>
          )}

          <textarea
            ref={textareaRef}
            value={brief}
            onChange={(e) => {
              const val = e.target.value;
              setBrief(val);
              if (val.endsWith('@')) {
                setMediaModalOpen(true);
              }
            }}
            rows={3}
            placeholder="描述画面创意，输入 @ 引用素材"
            className="w-full resize-none border-0 outline-none bg-transparent text-[14px] leading-relaxed text-[#1D1D1F] placeholder-[#9CA3AF]"
          />

          {promptTips.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 pt-1">
              {promptTips.map((tip, idx) => (
                <span
                  key={idx}
                  className="text-[11px] px-2 py-0.5 rounded-md bg-[#FFF9F5] border border-[#FED7AA]/60 text-[#9A3412]"
                >
                  {tip}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* 底部控制栏 */}
      <div className="flex flex-wrap items-center justify-between gap-2.5 pt-3 border-t border-black/[0.05]">
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex items-center p-0.5 rounded-full bg-[#F3F4F6] border border-black/[0.04]">
            <button
              type="button"
              onClick={() => setGenMode('storyboard')}
              className={`px-3 py-1 rounded-full text-[12px] font-medium transition-all cursor-pointer ${
                genMode === 'storyboard'
                  ? 'bg-white text-[#1D1D1F] shadow-xs'
                  : 'text-[#6B7280] hover:text-[#1D1D1F]'
              }`}
            >
              分镜可控
            </button>
            <button
              type="button"
              onClick={() => setGenMode('quick')}
              className={`px-3 py-1 rounded-full text-[12px] font-medium transition-all cursor-pointer ${
                genMode === 'quick'
                  ? 'bg-white text-[#1D1D1F] shadow-xs'
                  : 'text-[#6B7280] hover:text-[#1D1D1F]'
              }`}
            >
              一键直出
            </button>
          </div>

          <button
            type="button"
            onClick={() => setMediaModalOpen(true)}
            className="h-8 px-2.5 rounded-xl bg-white border border-black/[0.08] hover:border-black/20 text-[#4B5563] text-[12px] inline-flex items-center gap-1 transition-colors cursor-pointer"
          >
            <AtSign className="w-3.5 h-3.5 text-[#F97316]" />
            <span>引用素材</span>
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2 relative">
          {providers.length > 1 && (
            <div className="relative">
              <button
                type="button"
                onClick={() => setOpenPopover(openPopover === 'model' ? null : 'model')}
                className="h-[36px] px-3 rounded-xl bg-white border border-black/[0.09] hover:border-black/20 shadow-[0_1px_3px_rgba(0,0,0,0.03)] inline-flex items-center gap-2 text-[12px] font-medium text-[#1D1D1F] transition-all cursor-pointer"
              >
                <span className="w-2 h-2 rounded-full bg-[#F97316]" />
                <span>{activeProvider?.name || '选择引擎'}</span>
                <ChevronDown className="w-3.5 h-3.5 text-[#9CA3AF]" />
              </button>

              {openPopover === 'model' && (
                <div className="vf-popover absolute right-0 mt-2 w-[260px] rounded-2xl p-3 z-30 space-y-3">
                  <div className="space-y-1">
                    <div className="px-2 py-0.5 text-[11px] font-medium text-[#8E8E93]">
                      视频引擎
                    </div>
                    <div className="space-y-1">
                      {providers.map((prov) => (
                        <button
                          key={prov.id}
                          type="button"
                          onClick={() => setProviderId(prov.id)}
                          className={`w-full text-left px-2.5 py-2 rounded-xl text-[12px] font-medium transition-colors cursor-pointer ${
                            prov.id === providerId
                              ? 'bg-[#FFF4ED] text-[#EA580C]'
                              : 'text-[#1D1D1F] hover:bg-[#F8F8FB]'
                          }`}
                        >
                          {prov.name}
                        </button>
                      ))}
                    </div>
                  </div>

                  {imageProviders.length > 0 && (
                    <div className="space-y-1 pt-2 border-t border-black/[0.05]">
                      <div className="px-2 py-0.5 text-[11px] font-medium text-[#8E8E93]">
                        生图引擎
                      </div>
                      <div className="space-y-1">
                        {imageProviders.map((imgProv) => (
                          <button
                            key={imgProv.id}
                            type="button"
                            onClick={() => {
                              setImageProviderId(imgProv.id);
                              setOpenPopover(null);
                            }}
                            className={`w-full text-left px-2.5 py-2 rounded-xl text-[12px] font-medium transition-colors cursor-pointer ${
                              imgProv.id === imageProviderId
                                ? 'bg-[#FFF4ED] text-[#EA580C]'
                                : 'text-[#1D1D1F] hover:bg-[#F8F8FB]'
                            }`}
                          >
                            {imgProv.name}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {/* 自由时长与规格浮层 */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setOpenPopover(openPopover === 'params' ? null : 'params')}
              className="h-[36px] px-3 rounded-xl bg-white border border-black/[0.09] hover:border-black/20 shadow-[0_1px_3px_rgba(0,0,0,0.03)] inline-flex items-center gap-1.5 text-[12px] font-medium text-[#374151] transition-all cursor-pointer"
            >
              <Sliders className="w-3.5 h-3.5 text-[#F97316]" />
              <span className="tabular-nums">
                {aspectRatio} · {durationText} · {language} · {variantCount} 份
              </span>
            </button>

            {openPopover === 'params' && (
              <div className="vf-popover absolute right-0 mt-2 w-[340px] rounded-2xl p-4 z-30 space-y-4">
                <div className="flex items-center justify-between">
                  <span className="text-[12px] font-semibold text-[#1D1D1F]">输出规格与时长</span>
                </div>

                <div className="space-y-2">
                  <div className="flex items-center justify-between text-[12px]">
                    <span className="text-[#6E6E73] inline-flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5" />
                      目标总时长
                    </span>
                    <span className="font-semibold text-[#EA580C] tabular-nums">
                      {targetDurationSec} 秒
                    </span>
                  </div>
                  <div className="grid grid-cols-5 gap-1.5">
                    {DURATION_PRESETS.map((preset) => (
                      <button
                        key={preset.sec}
                        type="button"
                        onClick={() => setTargetDurationSec(preset.sec)}
                        className={`py-1.5 rounded-lg text-[11px] font-medium border cursor-pointer ${
                          targetDurationSec === preset.sec
                            ? 'border-[#F97316] bg-[#FFF4ED] text-[#EA580C]'
                            : 'border-black/[0.08] bg-[#F8F8FB] text-[#4B5563]'
                        }`}
                      >
                        {preset.label}
                      </button>
                    ))}
                  </div>
                  <input
                    type="range"
                    min={10}
                    max={240}
                    step={5}
                    value={Math.min(240, targetDurationSec)}
                    onChange={(e) => setTargetDurationSec(Number(e.target.value))}
                    className="w-full accent-[#F97316]"
                  />
                </div>

                <div className="space-y-1.5">
                  <div className="flex justify-between text-[12px]">
                    <span className="text-[#6E6E73]">画面比例</span>
                    <span className="font-medium text-[#EA580C]">{aspectRatio}</span>
                  </div>
                  <div className="grid grid-cols-3 gap-1.5">
                    {(['9:16', '16:9', '1:1'] as AspectRatio[]).map((ratio) => (
                      <button
                        key={ratio}
                        type="button"
                        onClick={() => setAspectRatio(ratio)}
                        className={`py-1.5 rounded-lg text-[12px] font-medium border cursor-pointer ${
                          aspectRatio === ratio
                            ? 'border-[#F97316] bg-[#FFF4ED] text-[#EA580C]'
                            : 'border-black/[0.08] bg-[#F8F8FB] text-[#4B5563]'
                        }`}
                      >
                        {ratio}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="space-y-1.5">
                  <div className="flex justify-between text-[12px]">
                    <span className="text-[#6E6E73]">配音与字幕语种</span>
                    <span className="font-medium text-[#1D1D1F]">{language}</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {availableLanguages.map((lang) => (
                      <button
                        key={lang}
                        type="button"
                        onClick={() => setLanguage(lang)}
                        className={`px-3 py-1.5 rounded-lg text-[12px] font-medium border cursor-pointer ${
                          language === lang
                            ? 'border-[#F97316] bg-[#FFF4ED] text-[#EA580C]'
                            : 'border-black/[0.08] bg-[#F8F8FB] text-[#4B5563]'
                        }`}
                      >
                        {lang}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="space-y-1.5">
                  <div className="flex justify-between text-[12px]">
                    <span className="text-[#6E6E73]">去重变体数量</span>
                    <span className="font-medium text-[#EA580C]">{variantCount} 份</span>
                  </div>
                  <input
                    type="range"
                    min={1}
                    max={10}
                    value={variantCount}
                    onChange={(e) => setVariantCount(Number(e.target.value))}
                    className="w-full accent-[#F97316]"
                  />
                </div>

                <div className="pt-2 border-t border-black/[0.05] flex justify-end">
                  <button
                    type="button"
                    onClick={() => setOpenPopover(null)}
                    className="px-3.5 py-1 rounded-lg bg-[#1D1D1F] text-white text-[12px] font-medium cursor-pointer"
                  >
                    完成
                  </button>
                </div>
              </div>
            )}
          </div>

          <button
            type="button"
            disabled={isSubmitting || !brief.trim()}
            onClick={() => {
              setOpenPopover(null);
              onPlanStoryboard(genMode === 'quick');
            }}
            className="h-[36px] px-4 rounded-full bg-[#F97316] hover:bg-[#EA580C] text-white text-[12px] font-medium inline-flex items-center gap-1.5 shadow-[0_2px_10px_rgba(249,115,22,0.28)] transition-colors disabled:opacity-50 cursor-pointer"
          >
            <span>
              {isSubmitting ? '生成中' : genMode === 'quick' ? '立即生成' : '生成剧本并创作'}
            </span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <MediaPickerModal
        open={mediaModalOpen}
        sessionId={null}
        sessionTitle="视频工坊"
        assets={assets}
        attachedAssetIds={selectedAssetIds}
        isUploading={isUploading}
        onClose={() => setMediaModalOpen(false)}
        onToggleAttach={handleToggleAssetFromModal}
        onUploadFiles={handleUploadFiles}
      />
    </div>
  );
}
