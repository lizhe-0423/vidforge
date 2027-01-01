import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Download,
  FolderOpen,
  Image as ImageIcon,
  Loader2,
  Maximize2,
  MessageSquare,
  Plus,
  Sparkles,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';

import { api } from '../api/client';
import { MediaPickerModal } from '../components/flow/MediaPickerModal';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type {
  AspectRatio,
  AssetItem,
  ImageProviderMeta,
  StudioImageBatchResponse,
} from '../types/vidforge';

interface ImageStudioPageProps {
  assets: AssetItem[];
  imageProviders: ImageProviderMeta[];
}

interface ImageStylePreset {
  id: string;
  category: '主图' | '细节' | '结构' | '场景';
  name: string;
  promptSeed: string;
  previewBg: string;
  accent: string;
}

const STYLE_PRESETS: ImageStylePreset[] = [
  {
    id: 'pure_white',
    category: '主图',
    name: '纯白背景',
    promptSeed: '纯白无缝影棚主图，柔和平光突出主体轮廓与真实材质质感',
    previewBg: 'linear-gradient(150deg, #FFFFFF 0%, #F4F4F7 100%)',
    accent: '#1D1D1F',
  },
  {
    id: 'soft_shadow',
    category: '主图',
    name: '柔阴影',
    promptSeed: '极简浅灰台面与柔和建筑自然投影，高级商业摄影质感',
    previewBg: 'linear-gradient(150deg, #F3F4F6 0%, #E5E7EB 100%)',
    accent: '#374151',
  },
  {
    id: 'dark_luxury',
    category: '主图',
    name: '暗黑奢华',
    promptSeed: '深灰哑光影棚背景，金色轮廓逆光勾勒高级金属与材质反光',
    previewBg: 'linear-gradient(150deg, #18181B 0%, #27272A 60%, #44403C 100%)',
    accent: '#F59E0B',
  },
  {
    id: 'angle_45',
    category: '主图',
    name: '45度特写',
    promptSeed: '黄金 45 度立体商业视角，展示正面与侧面层次细节',
    previewBg: 'linear-gradient(150deg, #EEF2FF 0%, #E0E7FF 100%)',
    accent: '#4F46E5',
  },
  {
    id: 'macro_front',
    category: '细节',
    name: '正面微距',
    promptSeed: '超清微距正面特写，浅景深凸显表面工艺纹理与细节做工',
    previewBg: 'linear-gradient(150deg, #FFF7ED 0%, #FFEDD5 100%)',
    accent: '#EA580C',
  },
  {
    id: 'top_down',
    category: '细节',
    name: '俯视正面',
    promptSeed: '正上方对称俯拍构图，完整呈现顶面排布与整体比例',
    previewBg: 'linear-gradient(150deg, #F0FDF4 0%, #DCFCE7 100%)',
    accent: '#059669',
  },
  {
    id: 'exploded_view',
    category: '结构',
    name: '分解展示',
    promptSeed: '精密悬浮结构分解图，各核心组件与接口层次分明直观呈现',
    previewBg: 'linear-gradient(150deg, #0F172A 0%, #1E293B 65%, #334155 100%)',
    accent: '#38BDF8',
  },
  {
    id: 'multi_angle',
    category: '结构',
    name: '多角度展示',
    promptSeed: '正侧背多角度影棚组合视图，保持外形尺寸与材质高度统一',
    previewBg: 'linear-gradient(150deg, #FAF5FF 0%, #F3E8FF 100%)',
    accent: '#7C3AED',
  },
  {
    id: 'hand_held',
    category: '场景',
    name: '手持参考',
    promptSeed: '自然光真实手持比例实拍，直观呈现大小尺寸与握持手感',
    previewBg: 'linear-gradient(150deg, #FEF3C7 0%, #FDE68A 100%)',
    accent: '#B45309',
  },
  {
    id: 'lifestyle_scene',
    category: '场景',
    name: '使用场景',
    promptSeed: '真实自然光使用场景氛围图，柔和景深呈现落地体验质感',
    previewBg: 'linear-gradient(150deg, #ECFDF5 0%, #D1FAE5 100%)',
    accent: '#047857',
  },
];

const CATEGORIES = ['全部', '主图', '细节', '结构', '场景'] as const;

export function ImageStudioPage({ assets, imageProviders }: ImageStudioPageProps) {
  const queryClient = useQueryClient();
  const { setActivePage, setActiveFlowSessionId, showToast } = useWorkspaceStore();

  const [prompt, setPrompt] = useState('');
  const [selectedStyle, setSelectedStyle] = useState<string>('pure_white');
  const [categoryFilter, setCategoryFilter] = useState<(typeof CATEGORIES)[number]>('全部');
  const [providerId, setProviderId] = useState(imageProviders[0]?.id || 'local_image');
  const [aspectRatio, setAspectRatio] = useState<AspectRatio>('1:1');
  const [count, setCount] = useState(2);
  const [projectGroup, setProjectGroup] = useState('图片创作');
  const [refIds, setRefIds] = useState<string[]>([]);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [latestBatch, setLatestBatch] = useState<StudioImageBatchResponse | null>(null);
  const [lightboxUrl, setLightboxUrl] = useState<string | null>(null);

  useEffect(() => {
    if (imageProviders.length > 0 && !imageProviders.some((p) => p.id === providerId)) {
      setProviderId(imageProviders[0].id);
    }
  }, [imageProviders, providerId]);

  const existingGroups = useMemo(() => {
    const set = new Set<string>(['图片创作']);
    for (const a of assets) {
      if (a.group_name?.trim()) set.add(a.group_name.trim());
    }
    return Array.from(set);
  }, [assets]);

  const assetsById = useMemo(
    () => Object.fromEntries(assets.map((a) => [a.id, a])),
    [assets]
  );

  const generateMutation = useMutation({
    mutationFn: api.generateStudioImages,
    onSuccess: (res) => {
      setLatestBatch(res);
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      showToast(`已生成 ${res.assets.length} 张图片并归档至「${projectGroup}」`);
    },
    onError: (err: Error) => showToast(err.message),
  });

  const handleUploadFiles = async (files: File[]) => {
    if (files.length === 0) return;
    setIsUploading(true);
    try {
      const uploaded: string[] = [];
      for (const file of files) {
        const base = file.name.replace(/\.[^.]+$/, '') || '参考图';
        const created = await api.uploadAsset({
          file,
          groupName: projectGroup,
          tagHandle: base.slice(0, 12),
          title: base,
          kind: 'product_image',
          category: '',
        });
        uploaded.push(created.id);
      }
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      setRefIds((prev) => Array.from(new Set([...prev, ...uploaded])));
      showToast(`已上传 ${uploaded.length} 张参考图`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : '上传失败');
    } finally {
      setIsUploading(false);
    }
  };

  const handleSendToFlow = async (asset: AssetItem) => {
    try {
      const created = await api.createFlowSession({ title: asset.group_name || asset.title });
      queryClient.invalidateQueries({ queryKey: ['flow-sessions'] });
      setActiveFlowSessionId(created.id);
      setActivePage('flow');
      showToast('已打开对话创作，可从所有媒体直接引用该图生成视频');
    } catch (err) {
      showToast(err instanceof Error ? err.message : '跳转失败');
    }
  };

  const activePreset = STYLE_PRESETS.find((s) => s.id === selectedStyle) || null;
  const visiblePresets =
    categoryFilter === '全部'
      ? STYLE_PRESETS
      : STYLE_PRESETS.filter((s) => s.category === categoryFilter);

  return (
    <div className="space-y-7">
      {/* 顶部图片创作输入卡 */}
      <div className="vf-composer rounded-[24px] p-4 md:p-5 space-y-4">
        <div className="flex flex-col sm:flex-row gap-3.5">
          <button
            type="button"
            onClick={() => setPickerOpen(true)}
            className="w-full sm:w-[96px] h-[84px] sm:h-[96px] shrink-0 rounded-2xl border border-dashed border-black/15 hover:border-[#F97316] bg-[#FAFAFD] hover:bg-[#FFF9F5] transition-all flex sm:flex-col items-center justify-center gap-1.5 cursor-pointer"
          >
            <div className="w-8 h-8 rounded-xl bg-white border border-black/[0.06] flex items-center justify-center text-[#F97316]">
              <Plus className="w-4 h-4" />
            </div>
            <span className="text-[12px] font-medium text-[#374151]">
              {refIds.length > 0 ? `已选 ${refIds.length} 图` : '参考图'}
            </span>
          </button>

          <div className="flex-1 min-w-0 space-y-2">
            {(refIds.length > 0 || activePreset) && (
              <div className="flex flex-wrap items-center gap-1.5">
                {activePreset && (
                  <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#FFF4ED] text-[#EA580C] text-[11px] font-medium">
                    <Sparkles className="w-3 h-3" />
                    <span>{activePreset.name}</span>
                    <button
                      type="button"
                      onClick={() => setSelectedStyle('')}
                      className="hover:opacity-70 cursor-pointer"
                    >
                      <X className="w-3 h-3" />
                    </button>
                  </span>
                )}
                {refIds.map((id) => {
                  const a = assetsById[id];
                  if (!a) return null;
                  return (
                    <span
                      key={id}
                      className="inline-flex items-center gap-1.5 pl-1 pr-2 py-0.5 rounded-full bg-[#F6F5FC] border border-black/[0.06] text-[11px] text-[#1D1D1F]"
                    >
                      <img
                        src={a.file_url}
                        alt={a.title}
                        className="w-4 h-4 rounded-full object-cover"
                      />
                      <span className="max-w-[90px] truncate">{a.title}</span>
                      <button
                        type="button"
                        onClick={() => setRefIds((prev) => prev.filter((x) => x !== id))}
                        className="text-[#9CA3AF] hover:text-[#1D1D1F] cursor-pointer"
                      >
                        <X className="w-3 h-3" />
                      </button>
                    </span>
                  );
                })}
              </div>
            )}

            <textarea
              rows={3}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="描述主体画面与拍摄角度，或点选下方风格配方一键生成"
              className="w-full bg-transparent text-[14px] leading-relaxed text-[#1D1D1F] placeholder:text-[#9CA3AF] outline-none resize-none"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2.5 pt-3 border-t border-black/[0.05]">
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={providerId}
              onChange={(e) => setProviderId(e.target.value)}
              className="h-9 px-3 rounded-xl bg-[#FAFAFD] border border-black/[0.08] text-[12px] font-medium text-[#1D1D1F] outline-none cursor-pointer"
            >
              {imageProviders.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>

            <div className="inline-flex p-0.5 rounded-xl bg-[#F6F5FC] border border-black/[0.05]">
              {(['1:1', '9:16', '16:9'] as AspectRatio[]).map((r) => (
                <button
                  key={r}
                  type="button"
                  onClick={() => setAspectRatio(r)}
                  className={`px-2.5 py-1 rounded-lg text-[12px] font-medium cursor-pointer ${
                    aspectRatio === r ? 'bg-white text-[#1D1D1F] shadow-2xs' : 'text-[#6B7280]'
                  }`}
                >
                  {r}
                </button>
              ))}
            </div>

            <select
              value={count}
              onChange={(e) => setCount(Number(e.target.value))}
              className="h-9 px-2.5 rounded-xl bg-[#FAFAFD] border border-black/[0.08] text-[12px] text-[#374151] outline-none cursor-pointer"
            >
              {[1, 2, 3, 4].map((n) => (
                <option key={n} value={n}>
                  {n} 张
                </option>
              ))}
            </select>

            <div className="inline-flex items-center gap-1.5 h-9 px-2.5 rounded-xl bg-[#FAFAFD] border border-black/[0.08]">
              <FolderOpen className="w-3.5 h-3.5 text-[#F97316]" />
              <select
                value={projectGroup}
                onChange={(e) => setProjectGroup(e.target.value)}
                className="bg-transparent text-[12px] text-[#374151] outline-none cursor-pointer max-w-[130px]"
              >
                {existingGroups.map((g) => (
                  <option key={g} value={g}>
                    {g}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <button
            type="button"
            disabled={generateMutation.isPending || (!prompt.trim() && !activePreset)}
            onClick={() =>
              generateMutation.mutate({
                prompt: prompt.trim() || activePreset?.promptSeed || '商业产品主图',
                style_preset: selectedStyle,
                image_provider_id: providerId,
                aspect_ratio: aspectRatio,
                count,
                reference_asset_ids: refIds,
                project_group: projectGroup,
              })
            }
            className="h-9 px-5 rounded-full bg-[#F97316] hover:bg-[#EA580C] text-white text-[12px] font-semibold inline-flex items-center gap-1.5 shadow-[0_2px_10px_rgba(249,115,22,0.28)] cursor-pointer disabled:opacity-45"
          >
            {generateMutation.isPending ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <ImageIcon className="w-3.5 h-3.5" />
            )}
            <span>{generateMutation.isPending ? '生成中' : '生成图片'}</span>
          </button>
        </div>
      </div>

      {/* 本次生成结果展示 */}
      {latestBatch && latestBatch.assets.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-[14px] font-semibold text-[#1D1D1F]">生成结果</h3>
            <span className="text-[11px] text-[#8E8E93] tabular-nums">
              {latestBatch.assets.length} 张 · {latestBatch.elapsed_sec} 秒
            </span>
          </div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3.5">
            {latestBatch.assets.map((asset) => (
              <div
                key={asset.id}
                className="group relative rounded-[20px] overflow-hidden bg-[#141519] shadow-[0_8px_24px_rgba(15,23,42,0.08)] aspect-square"
              >
                <img
                  src={asset.file_url}
                  alt={asset.title}
                  onClick={() => setLightboxUrl(asset.file_url)}
                  className="w-full h-full object-cover cursor-zoom-in"
                />
                <div className="opacity-0 group-hover:opacity-100 transition-opacity absolute bottom-2.5 inset-x-2.5 flex items-center justify-between gap-1.5">
                  <button
                    type="button"
                    onClick={() => handleSendToFlow(asset)}
                    className="h-7 px-2.5 rounded-full bg-black/65 hover:bg-black/85 backdrop-blur-md text-white text-[11px] font-medium inline-flex items-center gap-1 cursor-pointer"
                  >
                    <MessageSquare className="w-3 h-3" />
                    <span>转视频</span>
                  </button>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => setLightboxUrl(asset.file_url)}
                      className="w-7 h-7 rounded-full bg-black/65 hover:bg-black/85 text-white flex items-center justify-center cursor-pointer"
                    >
                      <Maximize2 className="w-3 h-3" />
                    </button>
                    <a
                      href={asset.file_url}
                      download
                      className="w-7 h-7 rounded-full bg-white text-[#1D1D1F] flex items-center justify-center shadow-sm"
                    >
                      <Download className="w-3 h-3" />
                    </a>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 商业图片风格配方矩阵 */}
      <div className="space-y-3.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <h2 className="text-[15px] font-semibold text-[#1D1D1F]">图片风格</h2>
          <div className="flex flex-wrap items-center gap-1">
            {CATEGORIES.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategoryFilter(cat)}
                className={`px-3 py-1 rounded-full text-[12px] font-medium transition-colors cursor-pointer ${
                  categoryFilter === cat
                    ? 'bg-[#1D1D1F] text-white'
                    : 'text-[#6E6E73] hover:text-[#1D1D1F]'
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-3.5">
          {visiblePresets.map((preset) => {
            const active = selectedStyle === preset.id;
            const isDark = preset.id === 'dark_luxury' || preset.id === 'exploded_view';
            return (
              <button
                key={preset.id}
                type="button"
                onClick={() => {
                  setSelectedStyle(preset.id);
                  if (!prompt.trim()) setPrompt(preset.promptSeed);
                  window.scrollTo({ top: 0, behavior: 'smooth' });
                }}
                className={`vf-card-hover group rounded-[20px] bg-white border overflow-hidden text-left cursor-pointer ${
                  active ? 'border-[#F97316] ring-2 ring-[#F97316]/20' : 'border-black/[0.06]'
                }`}
              >
                <div
                  style={{ background: preset.previewBg }}
                  className="aspect-square p-4 flex flex-col justify-between relative"
                >
                  <span
                    className={`self-start text-[10px] px-2 py-0.5 rounded-full font-medium ${
                      isDark ? 'bg-white/15 text-white' : 'bg-black/[0.06] text-[#4B5563]'
                    }`}
                  >
                    {preset.category}
                  </span>

                  {/* 极简几何影棚构图示意 */}
                  <div className="my-auto flex items-center justify-center">
                    <div
                      className="w-12 h-14 rounded-2xl shadow-lg transition-transform group-hover:scale-105"
                      style={{
                        backgroundColor: preset.accent,
                        opacity: isDark ? 0.9 : 0.85,
                      }}
                    />
                  </div>

                  <div
                    className={`text-[12px] font-semibold ${
                      isDark ? 'text-white' : 'text-[#1D1D1F]'
                    }`}
                  >
                    {preset.name}
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      <MediaPickerModal
        open={pickerOpen}
        sessionId={null}
        sessionTitle={projectGroup}
        assets={assets}
        attachedAssetIds={refIds}
        isUploading={isUploading}
        onClose={() => setPickerOpen(false)}
        onToggleAttach={(asset) =>
          setRefIds((prev) =>
            prev.includes(asset.id) ? prev.filter((x) => x !== asset.id) : [...prev, asset.id]
          )
        }
        onUploadFiles={handleUploadFiles}
      />

      {lightboxUrl && (
        <div
          onClick={() => setLightboxUrl(null)}
          className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-6 cursor-zoom-out"
        >
          <img
            src={lightboxUrl}
            alt="高清大图"
            className="max-w-full max-h-full rounded-2xl shadow-2xl"
          />
        </div>
      )}
    </div>
  );
}
