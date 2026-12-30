import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Pencil, Save, X } from 'lucide-react';
import { useState } from 'react';

import { adminApi } from '../api/client';
import type { TemplateMeta } from '../types/admin';

interface TemplatesPageProps {
  templates: TemplateMeta[];
  onNotify: (msg: string) => void;
}

export function TemplatesPage({ templates, onNotify }: TemplatesPageProps) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState<TemplateMeta | null>(null);
  const [name, setName] = useState('');
  const [category, setCategory] = useState('');
  const [tag, setTag] = useState('');
  const [rhythmLabel, setRhythmLabel] = useState('');
  const [summary, setSummary] = useState('');
  const [systemPrompt, setSystemPrompt] = useState('');

  const updateMutation = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Record<string, unknown> }) =>
      adminApi.updateTemplate(id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-templates'] });
      setEditing(null);
      onNotify('母版配置已更新');
    },
    onError: (err: Error) => onNotify(err.message),
  });

  const openEditor = (tpl: TemplateMeta) => {
    setEditing(tpl);
    setName(tpl.name);
    setCategory(tpl.category);
    setTag(tpl.tag);
    setRhythmLabel(tpl.rhythm_label);
    setSummary(tpl.summary);
    setSystemPrompt(tpl.system_prompt || '');
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-[18px] font-semibold text-[#1D1D1F]">母版管理</h1>
        <p className="text-[12px] text-[#6E6E73] mt-0.5">
          控制前台可见的通用母版、展示分类与底层生成约束规范
        </p>
      </div>

      {editing && (
        <div className="rounded-[20px] bg-white border border-[#FED7AA] p-5 space-y-4 shadow-xs">
          <div className="flex items-center justify-between">
            <h2 className="text-[14px] font-semibold text-[#1D1D1F]">编辑母版 · {editing.id}</h2>
            <button
              type="button"
              onClick={() => setEditing(null)}
              className="w-7 h-7 rounded-lg hover:bg-black/[0.05] flex items-center justify-center text-[#6E6E73] cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-[12px]">
            <div className="space-y-1">
              <label className="text-[#6E6E73]">母版名称</label>
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] outline-none focus:border-[#F97316]"
              />
            </div>
            <div className="space-y-1">
              <label className="text-[#6E6E73]">母版分类</label>
              <input
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] outline-none focus:border-[#F97316]"
              />
            </div>
            <div className="space-y-1">
              <label className="text-[#6E6E73]">角标词</label>
              <input
                value={tag}
                onChange={(e) => setTag(e.target.value)}
                className="w-full h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] outline-none focus:border-[#F97316]"
              />
            </div>
            <div className="space-y-1">
              <label className="text-[#6E6E73]">节奏标签</label>
              <input
                value={rhythmLabel}
                onChange={(e) => setRhythmLabel(e.target.value)}
                className="w-full h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] outline-none focus:border-[#F97316]"
              />
            </div>
            <div className="sm:col-span-2 space-y-1">
              <label className="text-[#6E6E73]">简介说明</label>
              <input
                value={summary}
                onChange={(e) => setSummary(e.target.value)}
                className="w-full h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] outline-none focus:border-[#F97316]"
              />
            </div>
            <div className="sm:col-span-2 space-y-1">
              <label className="text-[#6E6E73]">后台系统约束提示词</label>
              <textarea
                rows={3}
                value={systemPrompt}
                onChange={(e) => setSystemPrompt(e.target.value)}
                placeholder="填写对导演模型生效的隐藏风格约束或禁用规则，前台用户无感知"
                className="w-full p-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] outline-none focus:border-[#F97316] resize-none"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setEditing(null)}
              className="h-9 px-4 rounded-xl bg-white border border-black/[0.08] text-[12px] text-[#4B5563] cursor-pointer"
            >
              取消
            </button>
            <button
              type="button"
              disabled={updateMutation.isPending}
              onClick={() =>
                updateMutation.mutate({
                  id: editing.id,
                  payload: {
                    name: name.trim(),
                    category: category.trim(),
                    tag: tag.trim(),
                    rhythm_label: rhythmLabel.trim(),
                    summary: summary.trim(),
                    system_prompt: systemPrompt.trim(),
                  },
                })
              }
              className="h-9 px-4 rounded-xl bg-[#1D1D1F] text-white text-[12px] font-medium inline-flex items-center gap-1.5 cursor-pointer"
            >
              <Save className="w-3.5 h-3.5" />
              <span>保存变更</span>
            </button>
          </div>
        </div>
      )}

      <div className="rounded-[20px] bg-white border border-black/[0.06] overflow-hidden divide-y divide-black/[0.05]">
        {templates.map((tpl) => (
          <div
            key={tpl.id}
            className="px-5 py-4 flex flex-wrap items-center justify-between gap-3 hover:bg-[#FAFAFC]"
          >
            <div className="space-y-1 min-w-0">
              <div className="flex items-center gap-2">
                <span className="text-[14px] font-semibold text-[#1D1D1F]">{tpl.name}</span>
                <span className="text-[11px] px-2 py-0.5 rounded-md bg-[#F3F4F6] text-[#4B5563]">
                  {tpl.category}
                </span>
                <span className="text-[11px] px-2 py-0.5 rounded-md bg-[#FFF4ED] text-[#EA580C]">
                  {tpl.tag}
                </span>
                <span className="text-[11px] text-[#8E8E93] tabular-nums">
                  {tpl.default_duration_sec}s
                </span>
              </div>
              <div className="text-[12px] text-[#6E6E73]">{tpl.summary}</div>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => openEditor(tpl)}
                className="h-8 px-3 rounded-xl bg-[#F8F8FB] hover:bg-gray-100 border border-black/[0.08] text-[12px] text-[#1D1D1F] inline-flex items-center gap-1 cursor-pointer"
              >
                <Pencil className="w-3.5 h-3.5" />
                <span>编辑</span>
              </button>

              <button
                type="button"
                onClick={() =>
                  updateMutation.mutate({
                    id: tpl.id,
                    payload: { enabled: !tpl.enabled },
                  })
                }
                className={`h-8 px-3.5 rounded-xl text-[12px] font-medium cursor-pointer ${
                  tpl.enabled
                    ? 'bg-[#1D1D1F] text-white'
                    : 'bg-[#F3F4F6] text-[#6B7280] hover:bg-gray-200'
                }`}
              >
                {tpl.enabled ? '已上架' : '已下架'}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
