import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Play, RefreshCw, Trash2 } from 'lucide-react';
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

const LEDGER_STATUS_MAP: Record<string, { label: string; cls: string }> = {
  submitting: { label: '提交中', cls: 'bg-amber-50 text-amber-700' },
  polling: { label: '轮询中', cls: 'bg-sky-50 text-sky-700' },
  completed: { label: '已完成', cls: 'bg-emerald-50 text-emerald-700' },
  suspended: { label: '可续查', cls: 'bg-orange-50 text-orange-700' },
  ambiguous: { label: '待核账', cls: 'bg-purple-50 text-purple-700' },
  failed: { label: '失败', cls: 'bg-red-50 text-red-700' },
};

export function TasksPage({ projects, onNotify }: TasksPageProps) {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<'projects' | 'ledger' | 'open'>('projects');
  const [preview, setPreview] = useState<VideoProject | null>(null);

  const ledgerQuery = useQuery({
    queryKey: ['admin-provider-jobs'],
    queryFn: adminApi.listProviderJobs,
    enabled: tab === 'ledger',
  });

  const openJobsQuery = useQuery({
    queryKey: ['admin-open-jobs'],
    queryFn: adminApi.listOpenApiJobs,
    enabled: tab === 'open',
  });

  const deleteMutation = useMutation({
    mutationFn: adminApi.deleteProject,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-projects'] });
      setPreview(null);
      onNotify('任务已删除');
    },
    onError: (err: Error) => onNotify(err.message),
  });

  const resumeMutation = useMutation({
    mutationFn: adminApi.resumeProviderJob,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-provider-jobs'] });
      queryClient.invalidateQueries({ queryKey: ['admin-projects'] });
      onNotify('远端任务已零成本续查恢复完成');
    },
    onError: (err: Error) => onNotify(err.message),
  });

  const providerJobs = ledgerQuery.data || [];
  const openJobs = openJobsQuery.data || [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-[18px] font-semibold text-[#1D1D1F]">任务与账本中心</h1>
        </div>

        <div className="inline-flex rounded-xl bg-white border border-black/[0.08] p-1 text-[12px]">
          {[
            { id: 'projects', label: '制片任务' },
            { id: 'ledger', label: '计费账本' },
            { id: 'open', label: '开放接口' },
          ].map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setTab(item.id as 'projects' | 'ledger' | 'open')}
              className={`px-3.5 py-1.5 rounded-lg font-medium transition-colors cursor-pointer ${
                tab === item.id ? 'bg-[#1D1D1F] text-white' : 'text-[#6E6E73] hover:text-[#1D1D1F]'
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {preview?.compose_result && tab === 'projects' && (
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

      {tab === 'projects' && (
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
                  const st = STATUS_MAP[p.status] || {
                    label: p.status,
                    cls: 'bg-gray-100 text-gray-600',
                  };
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
      )}

      {tab === 'ledger' && (
        <div className="rounded-[20px] bg-white border border-black/[0.06] overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[12px]">
              <thead className="bg-[#FAFAFC] border-b border-black/[0.06] text-[#6E6E73]">
                <tr>
                  <th className="py-3 px-4 font-medium">引擎</th>
                  <th className="py-3 px-4 font-medium">远端任务编号</th>
                  <th className="py-3 px-4 font-medium">指纹</th>
                  <th className="py-3 px-4 font-medium">时长</th>
                  <th className="py-3 px-4 font-medium">费用</th>
                  <th className="py-3 px-4 font-medium">状态</th>
                  <th className="py-3 px-4 font-medium">操作</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-black/[0.05]">
                {providerJobs.map((job) => {
                  const st = LEDGER_STATUS_MAP[job.status] || {
                    label: job.status,
                    cls: 'bg-gray-100 text-gray-600',
                  };
                  const canResume =
                    Boolean(job.external_job_id) &&
                    (job.status === 'suspended' || job.status === 'polling');
                  return (
                    <tr key={job.id} className="hover:bg-[#FAFAFC]">
                      <td className="py-3 px-4 font-medium text-[#1D1D1F]">{job.provider_id}</td>
                      <td className="py-3 px-4 font-mono text-[11px] text-[#4B5563] max-w-[180px] truncate">
                        {job.external_job_id || '本地任务'}
                      </td>
                      <td className="py-3 px-4 font-mono text-[11px] text-[#8E8E93]">
                        {job.input_hash.slice(0, 10)}
                      </td>
                      <td className="py-3 px-4 tabular-nums">{job.duration_sec}s</td>
                      <td className="py-3 px-4 tabular-nums">¥{job.cost_cny.toFixed(2)}</td>
                      <td className="py-3 px-4">
                        <span className={`px-2 py-0.5 rounded-full font-medium ${st.cls}`}>
                          {st.label}
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        {canResume ? (
                          <button
                            type="button"
                            disabled={resumeMutation.isPending}
                            onClick={() => resumeMutation.mutate(job.id)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#FFF4ED] text-[#EA580C] font-medium cursor-pointer disabled:opacity-50"
                          >
                            <RefreshCw className="w-3 h-3" />
                            <span>断点续查</span>
                          </button>
                        ) : (
                          <span className="text-[#9CA3AF]">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
                {providerJobs.length === 0 && (
                  <tr>
                    <td colSpan={7} className="py-10 text-center text-[#8E8E93]">
                      暂无计费账本记录
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'open' && (
        <div className="rounded-[20px] bg-white border border-black/[0.06] overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[12px]">
              <thead className="bg-[#FAFAFC] border-b border-black/[0.06] text-[#6E6E73]">
                <tr>
                  <th className="py-3 px-4 font-medium">任务编号</th>
                  <th className="py-3 px-4 font-medium">类型</th>
                  <th className="py-3 px-4 font-medium">执行状态</th>
                  <th className="py-3 px-4 font-medium">回调地址</th>
                  <th className="py-3 px-4 font-medium">回调状态</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-black/[0.05]">
                {openJobs.map((job) => (
                  <tr key={job.id} className="hover:bg-[#FAFAFC]">
                    <td className="py-3 px-4 font-mono text-[11px] text-[#1D1D1F]">{job.id}</td>
                    <td className="py-3 px-4 text-[#4B5563]">{job.job_type}</td>
                    <td className="py-3 px-4">{job.status}</td>
                    <td className="py-3 px-4 text-[#6E6E73] max-w-[240px] truncate">
                      {job.webhook_url || '同步调用'}
                    </td>
                    <td className="py-3 px-4">
                      {job.webhook_status}
                      {job.webhook_last_status_code ? ` · ${job.webhook_last_status_code}` : ''}
                    </td>
                  </tr>
                ))}
                {openJobs.length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-10 text-center text-[#8E8E93]">
                      暂无开放接口调用记录
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
