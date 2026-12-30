import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Clapperboard, Play, Sparkles } from 'lucide-react';
import { useState } from 'react';

import { api } from '../api/client';
import { ComposerBar } from '../components/ComposerBar';
import { ProjectWorkspace } from '../components/workspace/ProjectWorkspace';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type {
  AssetItem,
  ProviderMeta,
  TemplateMeta,
  VideoProject,
  VoiceMeta,
} from '../types/vidforge';

interface StudioPageProps {
  templates: TemplateMeta[];
  providers: ProviderMeta[];
  languages: string[];
  assets: AssetItem[];
  projects: VideoProject[];
  voices: VoiceMeta[];
}

interface VisualCaseItem {
  id: string;
  templateId: string;
  style: string;
  title: string;
  subtitle: string;
  durationSec: number;
  hookBadge: string;
  beatsPreview: string[];
  promptSeed: string;
  backdrop: string;
  accentDot: string;
}

const CURATED_CASES: VisualCaseItem[] = [
  {
    id: 'case_hook_fast',
    templateId: 'hook_mix',
    style: '视觉展示',
    title: '高光奇观快切展示',
    subtitle: '前 3 秒视觉冲击锁停留，紧接实拍细节近景完成种草',
    durationSec: 20,
    hookBadge: '强吸睛',
    beatsPreview: ['宏观奇观开场', '近景质感特写', '实景落地转化'],
    promptSeed:
      '开场用极具反差感的宏观光影奇观抓住视线，随后切回自然光实拍近景展示核心材质与细节质感，结尾清晰行动引导。',
    backdrop: 'linear-gradient(155deg, #1E1B4B 0%, #4338CA 48%, #F97316 100%)',
    accentDot: '#F97316',
  },
  {
    id: 'case_hud_inspect',
    templateId: 'interactive_shell',
    style: '交互拆解',
    title: '沉浸界面画中画拆解',
    subtitle: '固定交互外壳叠加实拍特写窗口，结构与步骤一目了然',
    durationSec: 30,
    hookBadge: '高稳定',
    beatsPreview: ['交互视图载入', '中心实拍特写', '分步要点演示'],
    promptSeed:
      '采用科技感交互界面外壳与中心画中画视窗，逐项展示主体内部结构、细节特写与关键步骤说明，全程画面稳定清晰。',
    backdrop: 'linear-gradient(155deg, #0F172A 0%, #115E59 52%, #0EA5E9 100%)',
    accentDot: '#2DD4BF',
  },
  {
    id: 'case_viral_beat',
    templateId: 'viral_remake',
    style: '热点复刻',
    title: '卡点反转节奏复刻',
    subtitle: '按爆款节奏切镜，前半制造悬念后半密集输出高光',
    durationSec: 30,
    hookBadge: '强节奏',
    beatsPreview: ['悬念反转钩子', '对比实拍验证', '高频卡点高潮'],
    promptSeed:
      '按高完播爆款节奏编排，开场三秒提出悬念反差，中段多角度快切对比效果差异，结尾自然触发点赞收藏。',
    backdrop: 'linear-gradient(155deg, #3B0764 0%, #9333EA 52%, #F43F5E 100%)',
    accentDot: '#F472B6',
  },
  {
    id: 'case_long_story',
    templateId: 'part_explainer',
    style: '多幕长片',
    title: '两分钟多幕深度叙事',
    subtitle: '起承转合分幕推进，支持尾帧无缝承接呈现电影级连贯感',
    durationSec: 120,
    hookBadge: '长片推荐',
    beatsPreview: ['世界观开场', '多幕递进展开', '高潮实景收口'],
    promptSeed:
      '制作两分钟多幕沉浸式短片，首幕建立宏大氛围与悬念，中段分幕展开核心故事与真实场景细节，尾幕顺滑回归现实并升华主题。',
    backdrop: 'linear-gradient(155deg, #0C4A6E 0%, #0369A1 48%, #F59E0B 100%)',
    accentDot: '#FBBF24',
  },
  {
    id: 'case_contrast_test',
    templateId: 'hook_mix',
    style: '对比测评',
    title: '直观对比实证演示',
    subtitle: '同屏前后对比加近景细节实测，用事实快速打消疑虑',
    durationSec: 30,
    hookBadge: '高转化',
    beatsPreview: ['痛点直击对比', '实拍极限演示', '信任收口引导'],
    promptSeed:
      '用直白的前后效果对比开场，紧接自然光近景实拍演示核心性能与真实体验反馈，节奏利落有说服力。',
    backdrop: 'linear-gradient(155deg, #18181B 0%, #3F3F46 48%, #EA580C 100%)',
    accentDot: '#FB923C',
  },
];

export function StudioPage({
  templates,
  providers,
  languages,
  assets,
  projects,
  voices,
}: StudioPageProps) {
  const queryClient = useQueryClient();
  const {
    activeProjectId,
    templateId,
    providerId,
    imageProviderId,
    aspectRatio,
    language,
    targetDurationSec,
    variantCount,
    brief,
    selectedAssetIds,
    activeRecipeId,
    setActiveProjectId,
    setTemplateId,
    setTargetDurationSec,
    setBrief,
    showToast,
  } = useWorkspaceStore();

  const [galleryTab, setGalleryTab] = useState<'cases' | 'works'>('cases');
  const [styleFilter, setStyleFilter] = useState('全部风格');

  const activeProject = activeProjectId
    ? projects.find((p) => p.id === activeProjectId) || null
    : null;

  const createMutation = useMutation({
    mutationFn: api.createProject,
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ['projects'] });
      setActiveProjectId(created.id);
      showToast(
        created.status === 'generating'
          ? '已进入制片工作台并启动并发生成'
          : '商业剧本已生成，欢迎在制片工作台打磨细节'
      );
    },
    onError: (err: Error) => showToast(err.message),
  });

  // 选中或新建项目后，切入全屏沉浸式 4 步一体化制片工作台
  if (activeProject) {
    return (
      <ProjectWorkspace
        project={activeProject}
        assets={assets}
        voices={voices}
        onBackHome={() => setActiveProjectId(null)}
      />
    );
  }

  const enabledTemplateIds = new Set(templates.map((t) => t.id));
  const visibleCases = CURATED_CASES.filter(
    (c) => enabledTemplateIds.size === 0 || enabledTemplateIds.has(c.templateId)
  );
  const styleOptions = ['全部风格', ...Array.from(new Set(visibleCases.map((c) => c.style)))];
  const filteredCases =
    styleFilter === '全部风格'
      ? visibleCases
      : visibleCases.filter((c) => c.style === styleFilter);

  const handleUseCase = (item: VisualCaseItem) => {
    setTemplateId(item.templateId);
    setTargetDurationSec(item.durationSec);
    setBrief(item.promptSeed);
    window.scrollTo({ top: 0, behavior: 'smooth' });
    showToast(`已套用「${item.title}」结构，点击右侧按钮立即生成剧本`);
  };

  return (
    <div className="space-y-7">
      <ComposerBar
        templates={templates}
        providers={providers}
        languages={languages}
        assets={assets}
        isSubmitting={createMutation.isPending}
        onPlanStoryboard={(autoGenerate) => {
          createMutation.mutate({
            brief,
            template_id: templateId,
            provider_id: providerId,
            image_provider_id: imageProviderId,
            aspect_ratio: aspectRatio,
            language,
            target_duration_sec: targetDurationSec,
            variant_count: variantCount,
            asset_ids: selectedAssetIds,
            recipe_id: activeRecipeId,
            auto_generate: autoGenerate,
          });
        }}
      />

      {/* 极简高级 9:16 视觉案例画廊 */}
      <div className="space-y-3.5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-[15px] font-semibold text-[#1D1D1F]">视频案例</h2>

            <div className="inline-flex p-0.5 rounded-full bg-white border border-black/[0.06]">
              <button
                type="button"
                onClick={() => setGalleryTab('cases')}
                className={`px-3 py-1 rounded-full text-[12px] font-medium transition-colors cursor-pointer ${
                  galleryTab === 'cases'
                    ? 'bg-[#1D1D1F] text-white'
                    : 'text-[#6B7280] hover:text-[#1D1D1F]'
                }`}
              >
                精选案例
              </button>
              <button
                type="button"
                onClick={() => setGalleryTab('works')}
                className={`px-3 py-1 rounded-full text-[12px] font-medium transition-colors cursor-pointer ${
                  galleryTab === 'works'
                    ? 'bg-[#1D1D1F] text-white'
                    : 'text-[#6B7280] hover:text-[#1D1D1F]'
                }`}
              >
                我的项目 {projects.length > 0 ? projects.length : ''}
              </button>
            </div>

            {galleryTab === 'cases' && (
              <div className="flex flex-wrap items-center gap-1.5">
                {styleOptions.map((st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => setStyleFilter(st)}
                    className={`px-2.5 py-1 rounded-full text-[12px] font-medium transition-colors cursor-pointer ${
                      styleFilter === st
                        ? 'bg-[#FFF4ED] text-[#EA580C]'
                        : 'text-[#6E6E73] hover:text-[#1D1D1F]'
                    }`}
                  >
                    {st}
                  </button>
                ))}
              </div>
            )}
          </div>

          <span className="text-[12px] text-[#8E8E93]">
            首页极简发起，创建后自动进入剧本打磨与四步制片台
          </span>
        </div>

        {galleryTab === 'cases' ? (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3.5">
            {filteredCases.map((item) => (
              <div
                key={item.id}
                onClick={() => handleUseCase(item)}
                className="vf-card-hover group rounded-2xl bg-white border border-black/[0.06] overflow-hidden cursor-pointer flex flex-col"
              >
                <div
                  style={{ background: item.backdrop }}
                  className="relative aspect-[9/14] p-3 flex flex-col justify-between overflow-hidden"
                >
                  <div className="flex items-center justify-between gap-1 z-10">
                    <span className="text-[10px] px-2 py-0.5 rounded-md bg-black/45 backdrop-blur-sm text-white font-medium">
                      {item.style}
                    </span>
                    <span className="text-[10px] px-1.5 py-0.5 rounded-md bg-white/20 backdrop-blur-sm text-white tabular-nums">
                      {item.durationSec >= 60
                        ? `${item.durationSec / 60}分钟`
                        : `${item.durationSec}秒`}
                    </span>
                  </div>

                  <div className="my-auto space-y-1.5 z-10">
                    <div className="w-10 h-10 rounded-full bg-white/20 backdrop-blur-md border border-white/30 mx-auto flex items-center justify-center text-white shadow-sm group-hover:scale-110 transition-transform">
                      <Play className="w-4 h-4 fill-white ml-0.5" />
                    </div>
                    <div className="space-y-1 pt-2">
                      {item.beatsPreview.map((beat, idx) => (
                        <div
                          key={beat}
                          className="flex items-center gap-1.5 px-2 py-1 rounded-lg bg-black/30 backdrop-blur-sm border border-white/10 text-[10px] text-white/95"
                        >
                          <span
                            className="w-1.5 h-1.5 rounded-full shrink-0"
                            style={{ backgroundColor: item.accentDot }}
                          />
                          <span className="truncate">
                            {idx + 1}. {beat}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="flex items-center justify-between text-[10px] text-white/85 z-10">
                    <span className="inline-flex items-center gap-1">
                      <Clapperboard className="w-3 h-3" />
                      {item.hookBadge}
                    </span>
                    <span className="opacity-80">剧本可控</span>
                  </div>

                  <div className="opacity-0 group-hover:opacity-100 transition-opacity absolute inset-0 bg-black/40 backdrop-blur-[2px] flex items-center justify-center z-20">
                    <span className="px-4 py-1.5 rounded-full bg-[#F97316] text-white text-[12px] font-semibold shadow-lg inline-flex items-center gap-1">
                      <Sparkles className="w-3.5 h-3.5" />
                      做同款
                    </span>
                  </div>
                </div>

                <div className="p-2.5 space-y-0.5">
                  <div className="text-[12px] font-semibold text-[#1D1D1F] truncate">
                    {item.title}
                  </div>
                  <div className="text-[11px] text-[#6E6E73] line-clamp-2 leading-snug">
                    {item.subtitle}
                  </div>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3.5">
            {projects.map((proj) => (
              <div
                key={proj.id}
                onClick={() => setActiveProjectId(proj.id)}
                className="vf-card-hover group rounded-2xl bg-white border border-black/[0.06] overflow-hidden cursor-pointer flex flex-col"
              >
                <div className="relative aspect-[9/14] bg-[#18181B] overflow-hidden flex items-center justify-center">
                  {proj.compose_result?.master_video_url ? (
                    <video
                      src={proj.compose_result.master_video_url}
                      muted
                      playsInline
                      preload="metadata"
                      className="w-full h-full object-cover"
                    />
                  ) : proj.storyboard?.shots[0]?.keyframe_url ? (
                    <img
                      src={proj.storyboard.shots[0].keyframe_url}
                      alt={proj.title}
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <div className="px-3 text-center text-[11px] text-white/70">
                      {proj.script_draft?.scenes.length ?? proj.storyboard?.shots.length ?? 0} 幕剧本
                    </div>
                  )}
                  <span className="absolute top-2 left-2 text-[10px] px-2 py-0.5 rounded-md bg-[#F97316] text-white font-medium">
                    {proj.compose_result ? '已出片' : '制作中'}
                  </span>
                  <span className="absolute top-2 right-2 text-[10px] px-1.5 py-0.5 rounded-md bg-black/60 text-white tabular-nums">
                    {proj.target_duration_sec}s
                  </span>
                  <div className="opacity-0 group-hover:opacity-100 transition-opacity absolute inset-0 bg-black/35 flex items-center justify-center">
                    <span className="px-3.5 py-1.5 rounded-full bg-white text-[#1D1D1F] text-[12px] font-semibold">
                      进入制片台
                    </span>
                  </div>
                </div>
                <div className="p-2.5 space-y-0.5">
                  <div className="text-[12px] font-semibold text-[#1D1D1F] truncate">
                    {proj.title}
                  </div>
                  <div className="text-[11px] text-[#6E6E73] truncate">
                    {proj.aspect_ratio} · {proj.language}
                  </div>
                </div>
              </div>
            ))}

            {projects.length === 0 && (
              <div className="col-span-full rounded-2xl bg-white border border-black/[0.06] p-8 text-center text-[13px] text-[#8E8E93]">
                暂无历史项目，在上方输入创意即可生成剧本并进入四步制片台
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
