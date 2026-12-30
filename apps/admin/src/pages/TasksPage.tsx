import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Play, Trash2 } from 'lucide-react';
import { useState } from 'react';

import { adminApi } from '../api/client';
import type { VideoProject } from '../types/admin';

interface TasksPageProps {
  projects: VideoProject[];
  onNotify: (msg: string) => void;
}

const STATUS_MAP: Record<string, { label: string; cls: string }> = {
  draft: { label: '草稿', cls: 'bg-gray-100 text-gray-600' },
  planned: { label: '待生成', cls: 'bg-indigo-50 text-indigo-700' },
  keyframes_generating: { label: '生图中', cls: 'bg-orange-50 text-orange-700' },
  keyframes_ready: { label: '首帧就绪', cls: 'bg-violet-50 text-violet-700' },
  generating: { label: '生成中', cls: 'bg-amber-50 text-amber-700' },
  ready: { label: '待合成', cls: 'bg-sky-50 text-sky-700' },
  composed: { label: '已出片', cls: 'bg-emerald-50 text-emerald-700' },
  failed: { label: '异常', cls: 'bg-red-50 text-red-700' },
};

export function TasksPage({ projects, onNotify }: TasksPageProps) {
  const queryClient = useQueryClient();
  const [preview, setPreview] = useState<VideoProject | null>(null);

  const deleteMutation = useMutation({
    mutationFn: adminApi.deleteProject,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-projects'] });
      setPreview(null);
      onNotify('任务已删除');
    },
    onError: (err: Error) => onNotify(err.message),
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-[18px] font-semibold text-[#1D1D1F]">任务记录</h1>
        <p className="text-[12px] text-[#6E6E73] mt-0.5">
          查看前台发起的全部视频生产任务、调用引擎与成片结果
        </p>
      </div>

      {preview?.compose_result && (
        <div className="rounded-[20px] bg-white border border-black/[0.08] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-[14px] font-semibold text-[#1D1D1F]">{preview.title}</span>
            <button
              type="button"
              onClick={() => setPreview(null)}
              className="text-[12px] text-[#6E6E73] hover:text-[#1D1D1F] cursor-pointer"
            >
              关闭
            </button>
          </div>
          <div className="rounded-xl overflow-hidden bg-[#18181B] max-w-[320px] aspect-[9/14]">
            <video
              src={preview.compose_result.master_video_url}
              controls
              playsInline
              className="w-full h-full object-contain"
            />
          </div>
        </div>
      )}

      <div className="rounded-[20px] bg-white border border-black/[0.06] overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[12px]">
            <thead className="bg-[#FAFAFC] border-b border-black/[0.06] text-[#6E6E73]">
              <tr>
                <th className="py-3 px-4 font-medium">任务名称</th>
                <th className="py-3 px-4 font-medium">母版</th>
                <th className="py-3 px-4 font-medium">引擎</th>
                <th className="py-3 px-4 font-medium">重抽次数</th>
                <th className="py-3 px-4 font-medium">耗时</th>
                <th className="py-3 px-4 font-medium">状态</th>
                <th className="py-3 px-4 font-medium">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-black/[0.05]">
              {projects.map((p) => {
                const st = STATUS_MAP[p.status] || { label: p.status, cls: 'bg-gray-100 text-gray-600' };
                return (
                  <tr key={p.id} className="hover:bg-[#FAFAFC]">
                    <td className="py-3 px-4 font-medium text-[#1D1D1F] max-w-[240px] truncate">
                      {p.title}
                    </td>
                    <td className="py-3 px-4 text-[#4B5563]">{p.template_id}</td>
                    <td className="py-3 px-4 text-[#4B5563]">{p.provider_id}</td>
                    <td className="py-3 px-4 tabular-nums">{p.redraw_count}</td>
                    <td className="py-3 px-4 tabular-nums">{p.total_elapsed_sec}s</td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-0.5 rounded-full font-medium ${st.cls}`}>
                        {st.label}
                      </span>
                    </td>
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-2">
                        {p.compose_result && (
                          <button
                            type="button"
                            onClick={() => setPreview(p)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#FFF4ED] text-[#EA580C] font-medium cursor-pointer"
                          >
                            <Play className="w-3 h-3" />
                            <span>预览</span>
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => deleteMutation.mutate(p.id)}
                          className="w-7 h-7 rounded-lg hover:bg-red-50 text-[#9CA3AF] hover:text-red-600 inline-flex items-center justify-center cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
              {projects.length === 0 && (
                <tr>
                  <td colSpan={7} className="py-10 text-center text-[#8E8E93]">
                    暂无任务记录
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
