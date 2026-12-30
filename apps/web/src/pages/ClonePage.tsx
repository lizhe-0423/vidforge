import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  ArrowRight,
  ChevronDown,
  Clock,
  Compass,
  Film,
  Flame,
  FolderOpen,
  GitBranch,
  Loader2,
  Play,
  Sparkles,
  Trash2,
  Upload,
  X,
  Zap,
} from 'lucide-react';
import { useRef, useState } from 'react';

import { api } from '../api/client';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { AssetItem, VideoProject, ViralRecipe } from '../types/vidforge';

interface ClonePageProps {
  recipes: ViralRecipe[];
  assets: AssetItem[];
  projects: VideoProject[];
}

export function ClonePage({ recipes, assets, projects }: ClonePageProps) {
  const queryClient = useQueryClient();
  const {
    setActivePage,
    setTemplateId,
    setActiveRecipeId,
    setTargetDurationSec,
    setBrief,
    showToast,
  } = useWorkspaceStore();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [showLibraryModal, setShowLibraryModal] = useState(false);
  const [showQuickForm, setShowQuickForm] = useState(false);
  const [title, setTitle] = useState('');
  const [sourceUrl, setSourceUrl] = useState('');
  const [durationHint, setDurationHint] = useState(60);
  const [activeTab, setActiveTab] = useState<'cases' | 'details'>('cases');
  const [activeDim, setActiveDim] = useState<'timeline' | 'angles' | 'money'>('timeline');
  const [selectedRecipeId, setSelectedRecipeId] = useState<string | null>(null);

  const videoAssets = assets.filter((a) => a.kind !== 'product_image');
  const composedRemakes = projects.filter((p) => p.compose_result);

  const analyzeMutation = useMutation({
    mutationFn: api.analyzeReference,
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ['recipes'] });
      setTitle('');
      setSourceUrl('');
      setShowLibraryModal(false);
      setShowQuickForm(false);
      setSelectedRecipeId(created.id);
      setActiveTab('details');
      showToast(`拆解完成，共识别 ${created.beats.length} 个节奏镜头`);
    },
    onError: (err: Error) => showToast(err.message),
  });

  const deleteMutation = useMutation({
    mutationFn: api.deleteRecipe,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['recipes'] });
      showToast('配方已删除');
    },
  });

  const handleApplyRecipe = (recipe: ViralRecipe) => {
    setTemplateId('viral_remake');
    setActiveRecipeId(recipe.id);
    setTargetDurationSec(recipe.estimated_duration_sec);
    setBrief(`套用配方：${recipe.title}，${recipe.hook_type}，${recipe.script_formula}`);
    setActivePage('studio');
    showToast(`已按 ${recipe.estimated_duration_sec} 秒完整结构带入工坊`);
  };

  const handleLocalFilePicked = (file: File | null) => {
    if (!file) return;
    const baseName = file.name.replace(/\.[^/.]+$/, '');
    analyzeMutation.mutate({
      title: baseName || '本地上传参考视频',
      targetDurationHint: 60,
      file,
    });
  };

  const handleAssetPicked = (asset: AssetItem) => {
    analyzeMutation.mutate({
      title: asset.title,
      assetId: asset.id,
      targetDurationHint: asset.duration_sec ? Math.round(asset.duration_sec) : 30,
    });
  };

  const displayedRecipes = selectedRecipeId
    ? [
        ...recipes.filter((r) => r.id === selectedRecipeId),
        ...recipes.filter((r) => r.id !== selectedRecipeId),
      ]
    : recipes;

  return (
    <div className="space-y-6">
      {/* 出海匠同款极简居中 Hero 导入区 */}
      <div className="text-center space-y-1.5 pt-1">
        <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-[#1D1D1F]">爆款复刻</h1>
        <p className="text-[13px] text-[#6E6E73]">
          导入参考视频，自动拆解镜头、脚本和节奏，不限时长逐段复刻
        </p>
      </div>

      <div
        className="rounded-[24px] border border-[#FED7AA] p-6 md:p-7 space-y-4 shadow-[0_2px_12px_rgba(249,115,22,0.06)]"
        style={{
          background:
            'linear-gradient(135deg, #FFFFFF 0%, rgba(255,247,237,0.82) 55%, rgba(255,237,213,0.52) 100%)',
        }}
      >
        <div className="max-w-[560px] mx-auto text-center space-y-4">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-white/85 border border-[#FED7AA] text-[12px] text-[#9A3412]">
            <span className="font-semibold text-[#EA580C]">长视频复刻升级</span>
            <span>自动拆解镜头、脚本和节奏，逐段复刻更可控</span>
          </div>

          <input
            ref={fileInputRef}
            type="file"
            accept="video/*"
            onChange={(e) => {
              handleLocalFilePicked(e.target.files?.[0] || null);
              e.target.value = '';
            }}
            className="hidden"
          />

          <div className="flex flex-wrap items-center justify-center gap-3">
            <button
              type="button"
              disabled={analyzeMutation.isPending}
              onClick={() => setShowLibraryModal(true)}
              className="h-11 px-6 rounded-2xl bg-[#F97316] hover:bg-[#EA580C] text-white text-[13px] font-semibold inline-flex items-center gap-2 shadow-[0_4px_14px_rgba(249,115,22,0.28)] transition-all disabled:opacity-50 cursor-pointer"
            >
              <FolderOpen className="w-4 h-4" />
              <span>从素材库选择</span>
            </button>

            <button
              type="button"
              disabled={analyzeMutation.isPending}
              onClick={() => fileInputRef.current?.click()}
              className="h-11 px-6 rounded-2xl bg-white hover:bg-[#FFF9F5] border border-black/[0.1] text-[#1D1D1F] text-[13px] font-semibold inline-flex items-center gap-2 transition-all disabled:opacity-50 cursor-pointer"
            >
              {analyzeMutation.isPending ? (
                <Loader2 className="w-4 h-4 animate-spin text-[#F97316]" />
              ) : (
                <Upload className="w-4 h-4 text-[#F97316]" />
              )}
              <span>{analyzeMutation.isPending ? '正在深度拆解' : '本地上传'}</span>
            </button>
          </div>

          {/* 折叠式链接与结构演练入口 */}
          <div>
            <button
              type="button"
              onClick={() => setShowQuickForm((v) => !v)}
              className="inline-flex items-center gap-1 text-[12px] text-[#8E8E93] hover:text-[#EA580C] cursor-pointer"
            >
              <span>或输入参考链接与时长快速拆解结构</span>
              <ChevronDown
                className={`w-3.5 h-3.5 transition-transform ${showQuickForm ? 'rotate-180' : ''}`}
              />
            </button>

            {showQuickForm && (
              <div className="mt-3 p-3.5 rounded-2xl bg-white border border-black/[0.07] grid grid-cols-1 sm:grid-cols-4 gap-2 text-left">
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="参考标题"
                  className="h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] text-[12px] outline-none focus:border-[#F97316]"
                />
                <input
                  type="text"
                  value={sourceUrl}
                  onChange={(e) => setSourceUrl(e.target.value)}
                  placeholder="参考视频链接选填"
                  className="h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] text-[12px] outline-none focus:border-[#F97316]"
                />
                <select
                  value={durationHint}
                  onChange={(e) => setDurationHint(Number(e.target.value))}
                  className="h-9 px-2.5 rounded-xl bg-[#F8F8FB] border border-black/[0.08] text-[12px] outline-none focus:border-[#F97316]"
                >
                  <option value={20}>短片 20 秒</option>
                  <option value={60}>中长片 60 秒</option>
                  <option value={120}>深度长片 2 分钟</option>
                </select>
                <button
                  type="button"
                  disabled={analyzeMutation.isPending}
                  onClick={() =>
                    analyzeMutation.mutate({
                      title: title.trim() || '热点拆解配方',
                      sourceUrl: sourceUrl.trim(),
                      targetDurationHint: durationHint,
                    })
                  }
                  className="h-9 px-3 rounded-xl bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center justify-center gap-1 cursor-pointer disabled:opacity-50"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>开始拆解</span>
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 从素材库选择视频弹窗 */}
      {showLibraryModal && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-[2px] flex items-center justify-center p-4">
          <div className="w-full max-w-[560px] rounded-[24px] bg-white p-5 space-y-4 shadow-2xl">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-[15px] font-semibold text-[#1D1D1F]">从素材库选择参考视频</h3>
                <p className="text-[12px] text-[#6E6E73] mt-0.5">
                  选中任意已上传视频，自动探测真实时长并完成四维结构拆解
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShowLibraryModal(false)}
                className="w-8 h-8 rounded-full hover:bg-black/5 flex items-center justify-center text-[#6E6E73] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {videoAssets.length > 0 ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-h-[340px] overflow-y-auto">
                {videoAssets.map((asset) => (
                  <button
                    key={asset.id}
                    type="button"
                    onClick={() => handleAssetPicked(asset)}
                    className="text-left rounded-2xl border border-black/[0.08] hover:border-[#F97316] p-3 flex items-center gap-3 transition-colors cursor-pointer"
                  >
                    <div className="w-16 h-16 rounded-xl bg-[#18181B] overflow-hidden shrink-0">
                      <video
                        src={asset.file_url}
                        muted
                        playsInline
                        preload="metadata"
                        className="w-full h-full object-cover"
                      />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="text-[13px] font-semibold text-[#1D1D1F] truncate">
                        {asset.title}
                      </div>
                      <div className="text-[11px] text-[#EA580C] mt-0.5">{asset.tag_handle}</div>
                      <div className="text-[11px] text-[#8E8E93] mt-0.5">点击立即拆解结构</div>
                    </div>
                  </button>
                ))}
              </div>
            ) : (
              <div className="rounded-2xl bg-[#FAFAFC] border border-dashed border-black/[0.1] p-8 text-center space-y-3">
                <Film className="w-8 h-8 text-[#9CA3AF] mx-auto" />
                <div className="text-[13px] text-[#6E6E73]">素材库暂未上传视频文件</div>
                <div className="flex items-center justify-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setShowLibraryModal(false);
                      fileInputRef.current?.click();
                    }}
                    className="h-9 px-4 rounded-xl bg-[#F97316] text-white text-[12px] font-medium cursor-pointer"
                  >
                    直接本地上传
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowLibraryModal(false);
                      setActivePage('assets');
                    }}
                    className="h-9 px-4 rounded-xl bg-white border border-black/[0.1] text-[#1D1D1F] text-[12px] font-medium cursor-pointer"
                  >
                    前往素材库
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* 下方双视角导航：出海匠风格 9:16 复刻案例流 vs 深度拆解配方详情 */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-4 border-b border-black/[0.06] pb-1">
          <button
            type="button"
            onClick={() => setActiveTab('cases')}
            className={`pb-2 text-[14px] font-semibold transition-colors relative cursor-pointer ${
              activeTab === 'cases' ? 'text-[#1D1D1F]' : 'text-[#8E8E93] hover:text-[#1D1D1F]'
            }`}
          >
            复刻案例
            {activeTab === 'cases' && (
              <span className="absolute left-0 right-0 bottom-[-1px] h-[2px] rounded-full bg-[#1D1D1F]" />
            )}
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('details')}
            className={`pb-2 text-[14px] font-semibold transition-colors relative cursor-pointer ${
              activeTab === 'details' ? 'text-[#1D1D1F]' : 'text-[#8E8E93] hover:text-[#1D1D1F]'
            }`}
          >
            四维拆解明细 {recipes.length > 0 ? recipes.length : ''}
            {activeTab === 'details' && (
              <span className="absolute left-0 right-0 bottom-[-1px] h-[2px] rounded-full bg-[#1D1D1F]" />
            )}
          </button>
        </div>

        <span className="text-[12px] text-[#8E8E93]">看看参考视频如何拆解并复刻成片</span>
      </div>

      {/* Tab 1：出海匠同款 9:16 复刻案例视觉流 */}
      {activeTab === 'cases' && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3.5">
          {recipes.map((recipe, idx) => {
            const matchedProject = composedRemakes.find((p) => p.recipe_id === recipe.id);
            const gradients = [
              'linear-gradient(155deg, #1E1B4B 0%, #4F46E5 55%, #F97316 100%)',
              'linear-gradient(155deg, #0F172A 0%, #0F766E 55%, #14B8A6 100%)',
              'linear-gradient(155deg, #3B0764 0%, #9333EA 55%, #EC4899 100%)',
              'linear-gradient(155deg, #0C4A6E 0%, #0284C7 55%, #F59E0B 100%)',
            ];
            return (
              <div
                key={recipe.id}
                onClick={() => {
                  setSelectedRecipeId(recipe.id);
                  setActiveTab('details');
                }}
                className="vf-card-hover group rounded-2xl bg-white border border-black/[0.06] overflow-hidden cursor-pointer flex flex-col"
              >
                <div
                  style={{ background: gradients[idx % gradients.length] }}
                  className="relative aspect-[9/14] p-3 flex flex-col justify-between overflow-hidden"
                >
                  {matchedProject?.compose_result?.master_video_url ? (
                    <video
                      src={matchedProject.compose_result.master_video_url}
                      muted
                      playsInline
                      preload="metadata"
                      className="absolute inset-0 w-full h-full object-cover"
                    />
                  ) : recipe.source_video_url ? (
                    <video
                      src={recipe.source_video_url}
                      muted
                      playsInline
                      preload="metadata"
                      className="absolute inset-0 w-full h-full object-cover"
                    />
                  ) : null}

                  <div className="relative z-10 flex items-center justify-between">
                    <span className="text-[10px] px-2 py-0.5 rounded-md bg-[#F97316] text-white font-semibold shadow-xs">
                      {matchedProject ? '复刻成片' : '热点配方'}
                    </span>
                    <span className="text-[10px] px-1.5 py-0.5 rounded-md bg-black/50 text-white tabular-nums">
                      {recipe.estimated_duration_sec}秒
                    </span>
                  </div>

                  <div className="relative z-10 w-10 h-10 rounded-full bg-white/85 mx-auto flex items-center justify-center text-[#F97316] shadow-md group-hover:scale-110 transition-transform">
                    <Play className="w-4 h-4 fill-[#F97316] ml-0.5" />
                  </div>

                  {/* 底部参考原片 -> 复刻成片对照条 */}
                  <div className="relative z-10 space-y-1.5">
                    <div className="text-[12px] font-semibold text-white drop-shadow-sm line-clamp-2 leading-snug">
                      {recipe.title}
                    </div>
                    <div className="flex items-center justify-between gap-1 px-2 py-1 rounded-lg bg-black/55 backdrop-blur-sm text-[10px] text-white">
                      <span className="truncate">参考原片</span>
                      <ArrowRight className="w-3 h-3 shrink-0 text-[#FDBA74]" />
                      <span className="truncate text-[#FDBA74] font-medium">
                        {recipe.beats.length} 镜复刻
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            );
          })}

          {recipes.length === 0 && (
            <div className="col-span-full rounded-[20px] bg-white border border-black/[0.06] p-10 text-center space-y-2">
              <div className="text-[14px] font-medium text-[#1D1D1F]">暂无复刻案例</div>
              <div className="text-[12px] text-[#8E8E93]">
                点击上方「本地上传」或「从素材库选择」导入任意参考视频，即可自动生成复刻配方
              </div>
            </div>
          )}
        </div>
      )}

      {/* Tab 2：四维深度拆解明细 + 参考原片对照视口 */}
      {activeTab === 'details' && (
        <div className="space-y-4">
          {displayedRecipes.length > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="inline-flex p-1 rounded-full bg-white border border-black/[0.06]">
                <button
                  type="button"
                  onClick={() => setActiveDim('timeline')}
                  className={`px-3.5 py-1 rounded-full text-[12px] font-medium cursor-pointer ${
                    activeDim === 'timeline' ? 'bg-[#1D1D1F] text-white' : 'text-[#6B7280]'
                  }`}
                >
                  逐镜时间轴与公式
                </button>
                <button
                  type="button"
                  onClick={() => setActiveDim('angles')}
                  className={`px-3.5 py-1 rounded-full text-[12px] font-medium cursor-pointer ${
                    activeDim === 'angles' ? 'bg-[#1D1D1F] text-white' : 'text-[#6B7280]'
                  }`}
                >
                  开头钩子与切入角度
                </button>
                <button
                  type="button"
                  onClick={() => setActiveDim('money')}
                  className={`px-3.5 py-1 rounded-full text-[12px] font-medium cursor-pointer ${
                    activeDim === 'money' ? 'bg-[#1D1D1F] text-white' : 'text-[#6B7280]'
                  }`}
                >
                  关键转化高光瞬间
                </button>
              </div>
              <span className="text-[12px] text-[#8E8E93]">
                已沉淀 {displayedRecipes.length} 套可复用热点配方
              </span>
            </div>
          )}

          {displayedRecipes.map((recipe) => (
            <div
              key={recipe.id}
              className="rounded-[20px] bg-white border border-black/[0.06] p-5 space-y-4 shadow-xs"
            >
              <div className="flex flex-wrap items-start justify-between gap-3 pb-3 border-b border-black/[0.05]">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-[15px] font-semibold text-[#1D1D1F]">{recipe.title}</span>
                    <span className="text-[11px] px-2 py-0.5 rounded-md bg-[#FFF4ED] text-[#EA580C] font-medium">
                      {recipe.style_tag}
                    </span>
                    <span className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded-md bg-[#F3F4F6] text-[#4B5563] tabular-nums">
                      <Clock className="w-3 h-3" />
                      {recipe.estimated_duration_sec} 秒 · {recipe.beats.length} 镜
                    </span>
                  </div>
                  <div className="text-[12px] text-[#6E6E73]">
                    {recipe.hook_type} · {recipe.pacing_summary}
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => deleteMutation.mutate(recipe.id)}
                    className="w-9 h-9 rounded-xl hover:bg-red-50 text-[#9CA3AF] hover:text-red-600 inline-flex items-center justify-center cursor-pointer"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleApplyRecipe(recipe)}
                    className="h-9 px-4 rounded-xl bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center gap-1.5 cursor-pointer"
                  >
                    <span>一键套用去工坊重拍</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>

              {/* 参考原片对照播放区 */}
              <div
                className={
                  recipe.source_video_url ? 'grid grid-cols-1 lg:grid-cols-12 gap-4' : 'space-y-4'
                }
              >
                {recipe.source_video_url && (
                  <div className="lg:col-span-3 space-y-1.5">
                    <div className="text-[11px] font-semibold text-[#6E6E73]">参考原片对照</div>
                    <div className="rounded-2xl overflow-hidden bg-[#18181B] aspect-[9/14] max-h-[300px]">
                      <video
                        src={recipe.source_video_url}
                        controls
                        playsInline
                        className="w-full h-full object-contain"
                      />
                    </div>
                  </div>
                )}

                <div className={recipe.source_video_url ? 'lg:col-span-9 space-y-3' : 'space-y-3'}>
                  {recipe.script_formula && (
                    <div className="rounded-xl bg-[#F8F8FB] border border-black/[0.05] px-3.5 py-2.5 text-[12px] text-[#374151] flex items-center gap-2">
                      <GitBranch className="w-4 h-4 text-[#F97316] shrink-0" />
                      <span className="font-medium text-[#1D1D1F] shrink-0">脚本公式</span>
                      <span className="truncate">{recipe.script_formula}</span>
                    </div>
                  )}

                  {activeDim === 'timeline' && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-[12px]">
                      {recipe.beats.map((beat) => (
                        <div
                          key={beat.index}
                          className={`p-3 rounded-xl border space-y-1.5 ${
                            beat.is_highlight
                              ? 'bg-[#FFFDFB] border-[#FDBA74]/70'
                              : 'bg-[#FAFAFC] border-black/[0.06]'
                          }`}
                        >
                          <div className="flex items-center justify-between gap-1">
                            <span className="font-semibold text-[#EA580C] inline-flex items-center gap-1">
                              {beat.is_highlight && <Flame className="w-3 h-3" />}
                              {beat.act} · {beat.role}
                            </span>
                            <span className="text-[11px] text-[#8E8E93] tabular-nums">
                              {beat.time_range}
                            </span>
                          </div>
                          <div className="text-[11px] text-[#6366F1] font-medium">
                            {beat.camera_shot}
                          </div>
                          <div className="text-[#374151] leading-snug">{beat.visual_pattern}</div>
                          <div className="text-[11px] text-[#6E6E73]">{beat.copy_formula}</div>
                        </div>
                      ))}
                    </div>
                  )}

                  {activeDim === 'angles' && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-[12px]">
                      <div className="p-4 rounded-xl bg-[#FFFDFB] border border-[#FED7AA]/70 space-y-2">
                        <div className="font-semibold text-[#EA580C] inline-flex items-center gap-1.5">
                          <Zap className="w-3.5 h-3.5" />
                          黄金开头钩子解析
                        </div>
                        <div className="font-medium text-[#1D1D1F]">{recipe.hook_type}</div>
                        <p className="text-[#4B5563] leading-relaxed">
                          {recipe.hook_analysis || recipe.emotion_curve}
                        </p>
                      </div>
                      <div className="p-4 rounded-xl bg-[#FAFAFC] border border-black/[0.06] space-y-2">
                        <div className="font-semibold text-[#1D1D1F] inline-flex items-center gap-1.5">
                          <Compass className="w-3.5 h-3.5 text-[#6366F1]" />
                          核心切入角度
                        </div>
                        <p className="text-[#4B5563] leading-relaxed">{recipe.angle_summary}</p>
                        <div className="flex flex-wrap gap-1.5 pt-1">
                          {recipe.selling_angles.map((angle) => (
                            <span
                              key={angle}
                              className="px-2.5 py-1 rounded-lg bg-white border border-black/[0.08] text-[11px] font-medium text-[#1D1D1F]"
                            >
                              {angle}
                            </span>
                          ))}
                        </div>
                      </div>
                    </div>
                  )}

                  {activeDim === 'money' && (
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-[12px]">
                      {recipe.money_shots.map((ms, i) => (
                        <div
                          key={i}
                          className="p-3.5 rounded-xl bg-[#FAFAFC] border border-black/[0.06] space-y-1.5"
                        >
                          <span className="inline-block px-2 py-0.5 rounded-md bg-[#1D1D1F] text-white text-[11px] font-medium tabular-nums">
                            {ms.timestamp}
                          </span>
                          <div className="font-semibold text-[#1D1D1F]">{ms.visual_moment}</div>
                          <div className="text-[#6E6E73] leading-snug">{ms.conversion_reason}</div>
                        </div>
                      ))}
                      {recipe.money_shots.length === 0 && (
                        <div className="md:col-span-3 text-[#8E8E93]">暂无单独标注的高光瞬间</div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            </div>
          ))}

          {displayedRecipes.length === 0 && (
            <div className="rounded-[20px] bg-white border border-black/[0.06] p-10 text-center text-[13px] text-[#8E8E93]">
              暂无拆解记录，上传参考视频或点击上方入口即可生成第一份四维热点配方
            </div>
          )}
        </div>
      )}
    </div>
  );
}
