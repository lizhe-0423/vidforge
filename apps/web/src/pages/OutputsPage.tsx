import { Copy, Download, Play } from 'lucide-react';
import { useState } from 'react';

import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { VideoProject } from '../types/vidforge';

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
  const { setActiveProjectId, setActivePage, showToast } = useWorkspaceStore();
  const [previewProject, setPreviewProject] = useState<VideoProject | null>(null);

  const handleCopyManifest = (project: VideoProject) => {
    if (!project.compose_result) return;
    navigator.clipboard.writeText(
      JSON.stringify(project.compose_result.export_manifest, null, 2)
    );
    showToast('已复制成片接口协议 JSON');
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-[18px] font-semibold text-[#1D1D1F]">成片库</h1>
        <p className="text-[12px] text-[#6E6E73] mt-0.5">
          预览与下载历史生成的主成片、去重变体包及对外分发数据协议
        </p>
      </div>

      {previewProject?.compose_result && (
        <div className="rounded-[20px] bg-white border border-black/[0.08] p-5 space-y-4 shadow-sm">
          <div className="flex items-center justify-between">
            <div className="text-[14px] font-semibold text-[#1D1D1F]">{previewProject.title}</div>
            <button
              type="button"
              onClick={() => setPreviewProject(null)}
              className="text-[12px] text-[#6E6E73] hover:text-[#1D1D1F] cursor-pointer"
            >
              关闭预览
            </button>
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
            <div className="md:col-span-2 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-[13px] font-semibold text-[#1D1D1F]">去重变体包</span>
                <button
                  type="button"
                  onClick={() => handleCopyManifest(previewProject)}
                  className="h-8 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] text-[12px] font-medium text-[#1D1D1F] inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <Copy className="w-3.5 h-3.5" />
                  <span>复制成片协议</span>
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
                      <div className="text-[11px] text-[#6E6E73] truncate">{v.fingerprint_note}</div>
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
          </div>
        </div>
      )}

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
                <th className="py-3 px-4 font-medium">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-black/[0.05]">
              {projects.map((project) => {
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
                      <div className="flex items-center gap-2">
                        {project.compose_result ? (
                          <>
                            <button
                              type="button"
                              onClick={() => setPreviewProject(project)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#FFF4ED] text-[#EA580C] font-medium cursor-pointer"
                            >
                              <Play className="w-3 h-3" />
                              <span>预览</span>
                            </button>
                            <a
                              href={project.compose_result.master_video_url}
                              download
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#F8F8FB] border border-black/[0.08] text-[#1D1D1F] font-medium"
                            >
                              <Download className="w-3 h-3" />
                              <span>下载</span>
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
                      </div>
                    </td>
                  </tr>
                );
              })}

              {projects.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-[#8E8E93]">
                    暂无成片记录，在视频工坊完成合成后将自动展示于此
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
