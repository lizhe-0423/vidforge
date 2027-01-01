import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Archive,
  Check,
  Copy,
  CopyPlus,
  Download,
  Loader2,
  Play,
  Search,
  Sparkles,
} from 'lucide-react';
import { useMemo, useState } from 'react';

import { api } from '../api/client';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { SocialCopyBundle, VideoProject } from '../types/vidforge';

interface OutputsPageProps {
  projects: VideoProject[];
}

const STATUS_LABELS: Record<VideoProject['status'], { label: string; style: string }> = {
  draft: { label: '草稿', style: 'bg-gray-100 text-gray-600' },
  planned: { label: '待生成', style: 'bg-indigo-50 text-indigo-700' },
  keyframes_generating: { label: '生图中', style: 'bg-orange-50 text-orange-700' },
  keyframes_ready: { label: '首帧就绪', style: 'bg-violet-50 text-violet-700' },
  generating: { label: '生成中', style: 'bg-amber-50 text-amber-700' },
  ready: { label: '待合成', style: 'bg-sky-50 text-sky-700' },
  composed: { label: '已出片', style: 'bg-emerald-50 text-emerald-700' },
  failed: { label: '异常', style: 'bg-red-50 text-red-700' },
};

export function OutputsPage({ projects }: OutputsPageProps) {
  const queryClient = useQueryClient();
  const { setActiveProjectId, setActivePage, setStudioTab, showToast } = useWorkspaceStore();

  const [query, setQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'composed' | 'working'>('all');
  const [previewProject, setPreviewProject] = useState<VideoProject | null>(null);
  const [socialCopyMap, setSocialCopyMap] = useState<Record<string, SocialCopyBundle>>({});
  const [activePlatform, setActivePlatform] = useState<
    'xiaohongshu' | 'tiktok' | 'instagram' | 'facebook'
  >('xiaohongshu');
  const [copiedPlatform, setCopiedPlatform] = useState<string | null>(null);

  const duplicateMutation = useMutation({
    mutationFn: api.duplicateProject,
    onSuccess: (cloned) => {
      queryClient.invalidateQueries({ queryKey: ['projects'] });
      setActiveProjectId(cloned.id);
      setActivePage('studio');
      setStudioTab('video');
      showToast(`已复用为新项目「${cloned.title}」`);
    },
    onError: (err: Error) => showToast(err.message),
  });

  const socialCopyMutation = useMutation({
    mutationFn: api.generateSocialCopy,
    onSuccess: (bundle) => {
      setSocialCopyMap((prev) => ({ ...prev, [bundle.project_id]: bundle }));
      setActivePlatform(bundle.items[0]?.platform || 'xiaohongshu');
      showToast('已生成四平台本地化发布文案');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const filteredProjects = useMemo(() => {
    const q = query.trim().toLowerCase();
    return projects.filter((p) => {
      if (statusFilter === 'composed' && p.status !== 'composed') return false;
      if (statusFilter === 'working' && p.status === 'composed') return false;
      if (!q) return true;
      return (
        p.title.toLowerCase().includes(q) ||
        p.language.toLowerCase().includes(q) ||
        p.aspect_ratio.toLowerCase().includes(q)
      );
    });
  }, [projects, query, statusFilter]);

  const handleCopyManifest = (project: VideoProject) => {
    if (!project.compose_result) return;
    navigator.clipboard.writeText(
      JSON.stringify(project.compose_result.export_manifest, null, 2)
    );
    showToast('已复制成片接口协议 JSON');
  };

  const handleCopyPlatformText = (
    platform: string,
    headline: string,
    caption: string,
    hashtags: string[]
  ) => {
    const text = `${headline}\n\n${caption}\n\n${hashtags.join(' ')}`;
    navigator.clipboard.writeText(text);
    setCopiedPlatform(platform);
    showToast('已复制本平台发布文案与标签');
    setTimeout(() => setCopiedPlatform(null), 1800);
  };

  const activeBundle = previewProject ? socialCopyMap[previewProject.id] || null : null;
  const activeCopyItem =
    activeBundle?.items.find((item) => item.platform === activePlatform) ||
    activeBundle?.items[0] ||
    null;

  return (
    <div className="space-y-4">
      {/* 顶部检索与状态筛选条 */}
      <div className="rounded-[20px] bg-white border border-black/[0.06] px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="relative flex-1 min-w-[200px] max-w-[340px]">
          <Search className="w-4 h-4 text-[#9CA3AF] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="搜索成片任务名称或语种"
            className="w-full h-9 pl-9 pr-3 rounded-xl bg-[#F8F8FB] border border-black/[0.07] text-[12px] text-[#1D1D1F] placeholder:text-[#9CA3AF] outline-none focus:border-[#F97316]"
          />
        </div>

        <div className="flex items-center gap-1.5 text-[12px]">
          {(
            [
              { id: 'all', label: `全部 ${projects.length}` },
              {
                id: 'composed',
                label: `已出片 ${projects.filter((p) => p.status === 'composed').length}`,
              },
              {
                id: 'working',
                label: `制作中 ${projects.filter((p) => p.status !== 'composed').length}`,
              },
            ] as const
          ).map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setStatusFilter(item.id)}
              className={`h-8 px-3 rounded-full font-medium cursor-pointer transition-colors ${
                statusFilter === item.id
                  ? 'bg-[#1D1D1F] text-white'
                  : 'bg-[#F6F5FC] text-[#4B5563] hover:text-[#1D1D1F]'
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {/* 商业交付预览与四平台文案包面板 */}
      {previewProject?.compose_result && (
        <div className="rounded-[22px] bg-white border border-black/[0.08] p-5 space-y-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="text-[15px] font-semibold text-[#1D1D1F]">{previewProject.title}</div>
              <div className="text-[11px] text-[#8E8E93] tabular-nums">
                {previewProject.aspect_ratio} · {previewProject.language} ·{' '}
                {previewProject.compose_result.duration_sec} 秒 ·{' '}
                {previewProject.compose_result.variants.length} 份矩阵变体
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={socialCopyMutation.isPending}
                onClick={() => socialCopyMutation.mutate(previewProject.id)}
                className="h-8 px-3 rounded-xl bg-[#FFF4ED] hover:bg-[#FFEDD5] text-[#EA580C] text-[12px] font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
              >
                {socialCopyMutation.isPending ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Sparkles className="w-3.5 h-3.5" />
                )}
                <span>{activeBundle ? '刷新多平台文案' : '生成四平台文案'}</span>
              </button>

              <a
                href={api.getProjectExportZipUrl(previewProject.id)}
                download
                className="h-8 px-3.5 rounded-xl bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-semibold inline-flex items-center gap-1.5"
              >
                <Archive className="w-3.5 h-3.5 text-[#F97316]" />
                <span>打包下载 ZIP</span>
              </a>

              <button
                type="button"
                disabled={duplicateMutation.isPending}
                onClick={() => duplicateMutation.mutate(previewProject.id)}
                className="h-8 px-3 rounded-xl bg-[#F8F8FB] hover:bg-black/[0.06] border border-black/[0.08] text-[12px] font-medium text-[#1D1D1F] inline-flex items-center gap-1.5 cursor-pointer"
              >
                <CopyPlus className="w-3.5 h-3.5" />
                <span>复用项目</span>
              </button>

              <button
                type="button"
                onClick={() => setPreviewProject(null)}
                className="h-8 px-2.5 text-[12px] text-[#6E6E73] hover:text-[#1D1D1F] cursor-pointer"
              >
                关闭
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="rounded-xl overflow-hidden bg-[#18181B] aspect-video md:aspect-[9/14] max-h-[380px]">
              <video
                src={previewProject.compose_result.master_video_url}
                controls
                playsInline
                className="w-full h-full object-contain"
              />
            </div>

            <div className="md:col-span-2 space-y-4">
              <div className="space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-[13px] font-semibold text-[#1D1D1F]">矩阵去重变体包</span>
                  <button
                    type="button"
                    onClick={() => handleCopyManifest(previewProject)}
                    className="h-7 px-2.5 rounded-lg bg-[#F8F8FB] border border-black/[0.08] text-[11px] font-medium text-[#1D1D1F] inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Copy className="w-3 h-3" />
                    <span>复制协议 JSON</span>
                  </button>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {previewProject.compose_result.variants.map((v) => (
                    <div
                      key={v.variant_index}
                      className="rounded-xl bg-[#FAFAFC] border border-black/[0.06] p-3 flex items-center justify-between gap-2"
                    >
                      <div className="min-w-0">
                        <div className="text-[12px] font-semibold text-[#1D1D1F] truncate">
                          {v.label}
                        </div>
                        <div className="text-[11px] text-[#6E6E73] truncate">
                          {v.fingerprint_note}
                        </div>
                      </div>
                      <a
                        href={v.video_url}
                        download
                        className="shrink-0 h-7 px-2.5 rounded-lg bg-white border border-black/[0.08] text-[11px] font-medium text-[#1D1D1F] inline-flex items-center gap-1"
                      >
                        <Download className="w-3 h-3" />
                        <span>下载</span>
                      </a>
                    </div>
                  ))}
                </div>
              </div>

              {/* 四平台社媒发布文案包 */}
              {activeBundle && activeCopyItem && (
                <div className="rounded-2xl bg-[#FAFAFD] border border-black/[0.07] p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      {activeBundle.items.map((item) => (
                        <button
                          key={item.platform}
                          type="button"
                          onClick={() => setActivePlatform(item.platform)}
                          className={`h-7 px-3 rounded-full text-[11px] font-semibold cursor-pointer transition-colors ${
                            activeCopyItem.platform === item.platform
                              ? 'bg-[#1D1D1F] text-white'
                              : 'bg-white border border-black/[0.08] text-[#4B5563] hover:text-[#1D1D1F]'
                          }`}
                        >
                          {item.platform_label}
                        </button>
                      ))}
                    </div>

                    <button
                      type="button"
                      onClick={() =>
                        handleCopyPlatformText(
                          activeCopyItem.platform,
                          activeCopyItem.headline,
                          activeCopyItem.caption,
                          activeCopyItem.hashtags
                        )
                      }
                      className="h-7 px-3 rounded-full bg-[#FFF4ED] text-[#EA580C] text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer"
                    >
                      {copiedPlatform === activeCopyItem.platform ? (
                        <>
                          <Check className="w-3 h-3" />
                          <span>已复制</span>
                        </>
                      ) : (
                        <>
                          <Copy className="w-3 h-3" />
                          <span>复制本平台文案</span>
                        </>
                      )}
                    </button>
                  </div>

                  <div className="space-y-2 text-[12px]">
                    <div className="font-semibold text-[#1D1D1F]">{activeCopyItem.headline}</div>
                    <p className="text-[#4B5563] whitespace-pre-line leading-relaxed">
                      {activeCopyItem.caption}
                    </p>
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {activeCopyItem.hashtags.map((tag) => (
                        <span
                          key={tag}
                          className="px-2 py-0.5 rounded-md bg-white border border-black/[0.07] text-[11px] text-[#EA580C] font-medium"
                        >
                          {tag}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* 成片交付明细表 */}
      <div className="rounded-[20px] bg-white border border-black/[0.06] overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[12px]">
            <thead className="bg-[#FAFAFC] border-b border-black/[0.06] text-[#6E6E73]">
              <tr>
                <th className="py-3 px-4 font-medium">任务名称</th>
                <th className="py-3 px-4 font-medium">画幅</th>
                <th className="py-3 px-4 font-medium">语种</th>
                <th className="py-3 px-4 font-medium">变体数量</th>
                <th className="py-3 px-4 font-medium">状态</th>
                <th className="py-3 px-4 font-medium">交付操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-black/[0.05]">
              {filteredProjects.map((project) => {
                const st = STATUS_LABELS[project.status];
                return (
                  <tr key={project.id} className="hover:bg-[#FAFAFC]">
                    <td className="py-3 px-4 font-medium text-[#1D1D1F] max-w-[260px] truncate">
                      {project.title}
                    </td>
                    <td className="py-3 px-4 text-[#4B5563] tabular-nums">{project.aspect_ratio}</td>
                    <td className="py-3 px-4 text-[#4B5563]">{project.language}</td>
                    <td className="py-3 px-4 tabular-nums">
                      {project.compose_result?.variants.length ?? project.variant_count} 份
                    </td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-0.5 rounded-full font-medium ${st.style}`}>
                        {st.label}
                      </span>
                    </td>
                    <td className="py-3 px-4">
                      <div className="flex flex-wrap items-center gap-1.5">
                        {project.compose_result ? (
                          <>
                            <button
                              type="button"
                              onClick={() => setPreviewProject(project)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#FFF4ED] text-[#EA580C] font-medium cursor-pointer"
                            >
                              <Play className="w-3 h-3" />
                              <span>预览与文案</span>
                            </button>
                            <a
                              href={api.getProjectExportZipUrl(project.id)}
                              download
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#1D1D1F] text-white font-medium"
                            >
                              <Archive className="w-3 h-3 text-[#F97316]" />
                              <span>ZIP 包</span>
                            </a>
                            <a
                              href={project.compose_result.master_video_url}
                              download
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#F8F8FB] border border-black/[0.08] text-[#1D1D1F] font-medium"
                            >
                              <Download className="w-3 h-3" />
                              <span>主成片</span>
                            </a>
                          </>
                        ) : (
                          <button
                            type="button"
                            onClick={() => {
                              setActiveProjectId(project.id);
                              setActivePage('studio');
                            }}
                            className="px-2.5 py-1 rounded-lg bg-[#F8F8FB] border border-black/[0.08] text-[#1D1D1F] font-medium cursor-pointer"
                          >
                            继续制作
                          </button>
                        )}
                        <button
                          type="button"
                          disabled={duplicateMutation.isPending}
                          onClick={() => duplicateMutation.mutate(project.id)}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-white border border-black/[0.08] text-[#4B5563] hover:text-[#1D1D1F] font-medium cursor-pointer"
                        >
                          <CopyPlus className="w-3 h-3" />
                          <span>复用</span>
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}

              {filteredProjects.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-[#8E8E93]">
                    暂无匹配的成片任务
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
