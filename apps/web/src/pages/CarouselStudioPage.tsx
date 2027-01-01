import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  ChevronLeft,
  ChevronRight,
  Copy,
  Download,
  FolderOpen,
  Layers,
  Loader2,
  Plus,
  RotateCw,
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
  CarouselDeckResponse,
  ImageProviderMeta,
} from '../types/vidforge';

interface CarouselStudioPageProps {
  assets: AssetItem[];
  imageProviders: ImageProviderMeta[];
  languages: string[];
}

interface CarouselTemplateCard {
  id: string;
  name: string;
  defaultPages: number;
  accent: string;
  chips: string[];
}

const CAROUSEL_TEMPLATES: CarouselTemplateCard[] = [
  {
    id: 'pain_solution',
    name: '痛点拆解',
    defaultPages: 6,
    accent: 'from-[#FFF4ED] to-[#FFEDD5]',
    chips: ['钩子封面', '痛点', '方案', '收口'],
  },
  {
    id: 'step_checklist',
    name: '步骤清单',
    defaultPages: 5,
    accent: 'from-[#ECFDF5] to-[#D1FAE5]',
    chips: ['总览', '步骤1', '步骤2', '清单'],
  },
  {
    id: 'review_summary',
    name: '体验实测',
    defaultPages: 5,
    accent: 'from-[#EEF2FF] to-[#E0E7FF]',
    chips: ['结论', '细节', '场景', '评分'],
  },
  {
    id: 'spec_showcase',
    name: '卖点图鉴',
    defaultPages: 6,
    accent: 'from-[#FAF5FF] to-[#F3E8FF]',
    chips: ['主图', '结构', '比例', '全览'],
  },
];

export function CarouselStudioPage({
  assets,
  imageProviders,
  languages,
}: CarouselStudioPageProps) {
  const queryClient = useQueryClient();
  const { showToast } = useWorkspaceStore();

  const [templateId, setTemplateId] = useState<string>('pain_solution');
  const [topic, setTopic] = useState('');
  const [pageCount, setPageCount] = useState(5);
  const [aspectRatio, setAspectRatio] = useState<AspectRatio>('1:1');
  const [language, setLanguage] = useState(languages[0] || '中文');
  const [providerId, setProviderId] = useState(imageProviders[0]?.id || 'local_image');
  const [overlayText, setOverlayText] = useState(true);
  const [projectGroup, setProjectGroup] = useState('图文创作');
  const [refIds, setRefIds] = useState<string[]>([]);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [isUploading, setIsUploading] = useState(false);

  const [deck, setDeck] = useState<CarouselDeckResponse | null>(null);
  const [activeSlideIdx, setActiveSlideIdx] = useState(0);
  const [editHeadline, setEditHeadline] = useState('');
  const [editBody, setEditBody] = useState('');
  const [editPrompt, setEditPrompt] = useState('');

  useEffect(() => {
    if (imageProviders.length > 0 && !imageProviders.some((p) => p.id === providerId)) {
      setProviderId(imageProviders[0].id);
    }
  }, [imageProviders, providerId]);

  const activeSlide = deck?.slides[activeSlideIdx] || null;

  useEffect(() => {
    if (activeSlide) {
      setEditHeadline(activeSlide.headline);
      setEditBody(activeSlide.body);
      setEditPrompt(activeSlide.prompt);
    }
  }, [activeSlide?.asset_id, activeSlideIdx]);

  const existingGroups = useMemo(() => {
    const set = new Set<string>(['图文创作']);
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
    mutationFn: api.generateCarousel,
    onSuccess: (res) => {
      setDeck(res);
      setActiveSlideIdx(0);
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      showToast(`已生成 ${res.slides.length} 页图文并归档至「${projectGroup}」`);
    },
    onError: (err: Error) => showToast(err.message),
  });

  const redrawSlideMutation = useMutation({
    mutationFn: api.redrawCarouselSlide,
    onSuccess: (updatedSlide) => {
      setDeck((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          slides: prev.slides.map((s) => (s.index === updatedSlide.index ? updatedSlide : s)),
        };
      });
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      showToast(`第 ${updatedSlide.index} 页已重绘`);
    },
    onError: (err: Error) => showToast(err.message),
  });

  const handleUploadFiles = async (files: File[]) => {
    if (files.length === 0) return;
    setIsUploading(true);
    try {
      const uploaded: string[] = [];
      for (const file of files) {
        const base = file.name.replace(/\.[^.]+$/, '') || '商品图';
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

  const handleCopySocialPost = () => {
    if (!deck) return;
    const tags = deck.hashtags.map((t) => `#${t}`).join(' ');
    navigator.clipboard.writeText(`${deck.title}\n\n${deck.caption}\n\n${tags}`);
    showToast('已复制正文与标签');
  };

  const availableLanguages = languages.length > 0 ? languages : ['中文', 'English'];

  return (
    <div className="space-y-6">
      {/* 顶部多页图文创作卡 */}
      <div className="vf-composer rounded-[24px] p-4 md:p-5 space-y-4">
        {/* 多页结构模板选择条 */}
        <div className="flex items-center justify-between gap-2">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 flex-1">
            {CAROUSEL_TEMPLATES.map((tpl) => {
              const active = templateId === tpl.id;
              return (
                <button
                  key={tpl.id}
                  type="button"
                  onClick={() => {
                    setTemplateId(tpl.id);
                    setPageCount(tpl.defaultPages);
                  }}
                  className={`p-3 rounded-2xl border text-left transition-all cursor-pointer ${
                    active
                      ? 'bg-[#FFF4ED] border-[#F97316]'
                      : 'bg-[#FAFAFD] border-black/[0.06] hover:border-black/15'
                  }`}
                >
                  <div className="flex items-center justify-between gap-1">
                    <span className="text-[12px] font-semibold text-[#1D1D1F]">{tpl.name}</span>
                    <span className="text-[10px] text-[#8E8E93] tabular-nums">
                      {tpl.defaultPages} 页
                    </span>
                  </div>
                  <div className="flex items-center gap-1 mt-2 overflow-hidden">
                    {tpl.chips.map((c) => (
                      <span
                        key={c}
                        className={`text-[10px] px-1.5 py-0.5 rounded bg-gradient-to-br ${tpl.accent} text-[#374151] shrink-0`}
                      >
                        {c}
                      </span>
                    ))}
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* 参考产品图 + 主题输入 */}
        <div className="flex flex-col sm:flex-row gap-3.5">
          <button
            type="button"
            onClick={() => setPickerOpen(true)}
            className="w-full sm:w-[96px] h-[80px] sm:h-[92px] shrink-0 rounded-2xl border border-dashed border-black/15 hover:border-[#F97316] bg-[#FAFAFD] hover:bg-[#FFF9F5] transition-all flex sm:flex-col items-center justify-center gap-1.5 cursor-pointer"
          >
            <div className="w-8 h-8 rounded-xl bg-white border border-black/[0.06] flex items-center justify-center text-[#F97316]">
              <Plus className="w-4 h-4" />
            </div>
            <span className="text-[12px] font-medium text-[#374151]">
              {refIds.length > 0 ? `已选 ${refIds.length} 图` : '商品图'}
            </span>
          </button>

          <div className="flex-1 min-w-0 space-y-2">
            {refIds.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5">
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
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="输入图文主题与核心卖点"
              className="w-full bg-transparent text-[14px] leading-relaxed text-[#1D1D1F] placeholder:text-[#9CA3AF] outline-none resize-none"
            />
          </div>
        </div>

        {/* 底部参数与生成按钮 */}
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

            <select
              value={aspectRatio}
              onChange={(e) => setAspectRatio(e.target.value as AspectRatio)}
              className="h-9 px-2.5 rounded-xl bg-[#FAFAFD] border border-black/[0.08] text-[12px] text-[#374151] outline-none cursor-pointer"
            >
              <option value="1:1">1:1</option>
              <option value="9:16">9:16</option>
              <option value="16:9">16:9</option>
            </select>

            <select
              value={pageCount}
              onChange={(e) => setPageCount(Number(e.target.value))}
              className="h-9 px-2.5 rounded-xl bg-[#FAFAFD] border border-black/[0.08] text-[12px] text-[#374151] outline-none cursor-pointer"
            >
              {[3, 4, 5, 6, 7, 8, 9].map((n) => (
                <option key={n} value={n}>
                  {n} 页
                </option>
              ))}
            </select>

            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="h-9 px-2.5 rounded-xl bg-[#FAFAFD] border border-black/[0.08] text-[12px] text-[#374151] outline-none cursor-pointer"
            >
              {availableLanguages.map((lang) => (
                <option key={lang} value={lang}>
                  {lang}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => setOverlayText((v) => !v)}
              className={`h-9 px-3 rounded-xl text-[12px] font-medium border cursor-pointer ${
                overlayText
                  ? 'bg-[#FFF4ED] border-[#FDBA74] text-[#EA580C]'
                  : 'bg-[#FAFAFD] border-black/[0.08] text-[#6B7280]'
              }`}
            >
              排版标题
            </button>

            <div className="inline-flex items-center gap-1.5 h-9 px-2.5 rounded-xl bg-[#FAFAFD] border border-black/[0.08]">
              <FolderOpen className="w-3.5 h-3.5 text-[#F97316]" />
              <select
                value={projectGroup}
                onChange={(e) => setProjectGroup(e.target.value)}
                className="bg-transparent text-[12px] text-[#374151] outline-none cursor-pointer max-w-[120px]"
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
            disabled={generateMutation.isPending || !topic.trim()}
            onClick={() =>
              generateMutation.mutate({
                topic: topic.trim(),
                template_id: templateId,
                page_count: pageCount,
                aspect_ratio: aspectRatio,
                language,
                image_provider_id: providerId,
                reference_asset_ids: refIds,
                project_group: projectGroup,
                overlay_text: overlayText,
              })
            }
            className="h-9 px-5 rounded-full bg-[#F97316] hover:bg-[#EA580C] text-white text-[12px] font-semibold inline-flex items-center gap-1.5 shadow-[0_2px_10px_rgba(249,115,22,0.28)] cursor-pointer disabled:opacity-45"
          >
            {generateMutation.isPending ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Sparkles className="w-3.5 h-3.5" />
            )}
            <span>{generateMutation.isPending ? '生成中' : '生成图文'}</span>
          </button>
        </div>
      </div>

      {/* 生成后的多页轮播图文预览与单页微调区 */}
      {deck && activeSlide && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* 左侧：轮播主舞台 + 缩略图条 */}
          <div className="lg:col-span-7 space-y-3">
            <div className="relative rounded-[24px] bg-[#141519] overflow-hidden shadow-[0_12px_36px_rgba(15,23,42,0.12)] aspect-square max-h-[520px] mx-auto flex items-center justify-center">
              <img
                src={activeSlide.image_url}
                alt={activeSlide.headline}
                className="w-full h-full object-contain"
              />

              {activeSlideIdx > 0 && (
                <button
                  type="button"
                  onClick={() => setActiveSlideIdx((i) => Math.max(0, i - 1))}
                  className="absolute left-3 top-1/2 -translate-y-1/2 w-9 h-9 rounded-full bg-black/55 hover:bg-black/80 text-white flex items-center justify-center cursor-pointer"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
              )}

              {activeSlideIdx < deck.slides.length - 1 && (
                <button
                  type="button"
                  onClick={() =>
                    setActiveSlideIdx((i) => Math.min(deck.slides.length - 1, i + 1))
                  }
                  className="absolute right-3 top-1/2 -translate-y-1/2 w-9 h-9 rounded-full bg-black/55 hover:bg-black/80 text-white flex items-center justify-center cursor-pointer"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
              )}

              <a
                href={activeSlide.image_url}
                download
                className="absolute top-3 right-3 h-8 px-3 rounded-full bg-white/95 hover:bg-white text-[#1D1D1F] text-[11px] font-semibold inline-flex items-center gap-1 shadow-sm"
              >
                <Download className="w-3 h-3" />
                <span>下载此页</span>
              </a>
            </div>

            <div className="flex items-center gap-2 overflow-x-auto no-scrollbar pb-1">
              {deck.slides.map((s, idx) => (
                <button
                  key={s.asset_id}
                  type="button"
                  onClick={() => setActiveSlideIdx(idx)}
                  className={`relative w-16 h-16 rounded-xl overflow-hidden shrink-0 border-2 transition-all cursor-pointer ${
                    idx === activeSlideIdx
                      ? 'border-[#F97316] scale-105'
                      : 'border-transparent opacity-75 hover:opacity-100'
                  }`}
                >
                  <img src={s.image_url} alt={s.headline} className="w-full h-full object-cover" />
                  <span className="absolute bottom-0.5 right-0.5 px-1 rounded bg-black/65 text-[9px] text-white tabular-nums">
                    {s.index}
                  </span>
                </button>
              ))}
            </div>
          </div>

          {/* 右侧：单页文案重绘 + 配套社媒文案 */}
          <div className="lg:col-span-5 space-y-4">
            <div className="rounded-[22px] bg-white border border-black/[0.06] p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-[13px] font-semibold text-[#1D1D1F]">
                  第 {activeSlide.index} 页 · {activeSlide.role}
                </span>
                <button
                  type="button"
                  disabled={redrawSlideMutation.isPending}
                  onClick={() =>
                    redrawSlideMutation.mutate({
                      index: activeSlide.index,
                      total_pages: deck.slides.length,
                      role: activeSlide.role,
                      headline: editHeadline.trim() || activeSlide.headline,
                      body: editBody.trim(),
                      prompt: editPrompt.trim() || activeSlide.prompt,
                      aspect_ratio: aspectRatio,
                      image_provider_id: providerId,
                      reference_asset_ids: refIds,
                      project_group: projectGroup,
                      overlay_text: overlayText,
                    })
                  }
                  className="h-8 px-3.5 rounded-full bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  {redrawSlideMutation.isPending ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <RotateCw className="w-3.5 h-3.5" />
                  )}
                  <span>重绘此页</span>
                </button>
              </div>

              <div className="space-y-2 text-[12px]">
                <input
                  type="text"
                  value={editHeadline}
                  onChange={(e) => setEditHeadline(e.target.value)}
                  placeholder="主标题"
                  className="w-full h-9 px-3 rounded-xl bg-[#FAFAFD] border border-black/[0.08] focus:border-[#F97316] outline-none font-medium"
                />
                <input
                  type="text"
                  value={editBody}
                  onChange={(e) => setEditBody(e.target.value)}
                  placeholder="补充要点"
                  className="w-full h-9 px-3 rounded-xl bg-[#FAFAFD] border border-black/[0.08] focus:border-[#F97316] outline-none"
                />
                <textarea
                  rows={3}
                  value={editPrompt}
                  onChange={(e) => setEditPrompt(e.target.value)}
                  placeholder="画面描述"
                  className="w-full p-2.5 rounded-xl bg-[#FAFAFD] border border-black/[0.08] focus:border-[#F97316] outline-none resize-none text-[11px] text-[#4B5563]"
                />
              </div>
            </div>

            <div className="rounded-[22px] bg-white border border-black/[0.06] p-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-[13px] font-semibold text-[#1D1D1F]">配套发布文案</span>
                <button
                  type="button"
                  onClick={handleCopySocialPost}
                  className="h-7 px-3 rounded-full bg-[#F6F5FC] hover:bg-black/[0.06] text-[11px] font-medium text-[#1D1D1F] inline-flex items-center gap-1 cursor-pointer"
                >
                  <Copy className="w-3 h-3" />
                  <span>复制</span>
                </button>
              </div>
              <p className="text-[12px] text-[#374151] leading-relaxed">{deck.caption}</p>
              <div className="flex flex-wrap gap-1.5">
                {deck.hashtags.map((tag) => (
                  <span
                    key={tag}
                    className="text-[11px] px-2.5 py-0.5 rounded-full bg-[#FFF4ED] text-[#EA580C] font-medium"
                  >
                    #{tag}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {!deck && (
        <div className="rounded-[20px] bg-white border border-black/[0.06] p-10 text-center text-[#8E8E93]">
          <Layers className="w-6 h-6 mx-auto opacity-45" />
        </div>
      )}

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
    </div>
  );
}
