import {
  Check,
  Film,
  FolderOpen,
  Image as ImageIcon,
  Layers,
  Loader2,
  Mic,
  Search,
  Upload,
  X,
} from 'lucide-react';
import { useMemo, useRef, useState } from 'react';

import type { AssetItem } from '../../types/vidforge';

interface MediaPickerModalProps {
  open: boolean;
  sessionId: string | null;
  sessionTitle: string;
  assets: AssetItem[];
  attachedAssetIds: string[];
  isUploading: boolean;
  onClose: () => void;
  onToggleAttach: (asset: AssetItem) => void;
  onUploadFiles: (files: File[]) => void;
}

type FilterTab = 'all' | 'generated_image' | 'generated_video' | 'generated_audio' | 'uploads';

const FILTER_TABS: { id: FilterTab; label: string; icon: typeof Layers }[] = [
  { id: 'all', label: '全部媒体', icon: Layers },
  { id: 'generated_image', label: '生成图片', icon: ImageIcon },
  { id: 'generated_video', label: '生成视频', icon: Film },
  { id: 'generated_audio', label: '解说语音', icon: Mic },
  { id: 'uploads', label: '上传内容', icon: FolderOpen },
];

function kindBadgeLabel(kind: AssetItem['kind']): string {
  switch (kind) {
    case 'generated_image':
      return '生成图片';
    case 'generated_video':
      return '生成视频';
    case 'generated_audio':
      return '解说语音';
    case 'real_clip':
      return '实拍片段';
    case 'reference_video':
      return '参考视频';
    default:
      return '上传图片';
  }
}

function isImageAsset(asset: AssetItem): boolean {
  return asset.kind === 'product_image' || asset.kind === 'generated_image';
}

function isVideoAsset(asset: AssetItem): boolean {
  return (
    asset.kind === 'generated_video' ||
    asset.kind === 'real_clip' ||
    asset.kind === 'reference_video'
  );
}

export function MediaPickerModal({
  open,
  sessionId,
  sessionTitle,
  assets,
  attachedAssetIds,
  isUploading,
  onClose,
  onToggleAttach,
  onUploadFiles,
}: MediaPickerModalProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [scope, setScope] = useState<string>('session');
  const [tab, setTab] = useState<FilterTab>('all');
  const [query, setQuery] = useState('');
  const [sortBy, setSortBy] = useState<'recent' | 'name'>('recent');
  const [activeId, setActiveId] = useState<string | null>(null);

  const projectGroups = useMemo(() => {
    const counts = new Map<string, number>();
    for (const a of assets) {
      const name = a.group_name?.trim() || '未归类项目';
      counts.set(name, (counts.get(name) || 0) + 1);
    }
    return Array.from(counts.entries()).map(([name, count]) => ({ name, count }));
  }, [assets]);

  const scopedAssets = useMemo(() => {
    let pool: AssetItem[];
    if (scope === 'all') {
      pool = assets;
    } else if (scope === 'session') {
      const bySession = sessionId
        ? assets.filter((a) => a.metadata?.session_id === sessionId)
        : [];
      pool = bySession.length > 0 ? bySession : assets;
    } else {
      pool = assets.filter((a) => (a.group_name?.trim() || '未归类项目') === scope);
    }

    const byTab = pool.filter((asset) => {
      if (tab === 'all') return true;
      if (tab === 'uploads') {
        return (
          asset.kind === 'product_image' ||
          asset.kind === 'real_clip' ||
          asset.kind === 'reference_video'
        );
      }
      return asset.kind === tab;
    });

    const q = query.trim().toLowerCase();
    const byQuery = q
      ? byTab.filter(
          (a) =>
            a.title.toLowerCase().includes(q) ||
            a.tag_handle.toLowerCase().includes(q) ||
            a.group_name.toLowerCase().includes(q)
        )
      : byTab;

    if (sortBy === 'name') {
      return [...byQuery].sort((a, b) => a.title.localeCompare(b.title, 'zh-CN'));
    }
    return byQuery;
  }, [assets, scope, sessionId, tab, query, sortBy]);

  if (!open) return null;

  const selectedAsset =
    scopedAssets.find((a) => a.id === activeId) || scopedAssets[0] || null;
  const isAttached = selectedAsset ? attachedAssetIds.includes(selectedAsset.id) : false;

  const sessionCount = sessionId
    ? assets.filter((a) => a.metadata?.session_id === sessionId).length
    : 0;

  return (
    <div
      onClick={onClose}
      className="fixed inset-0 z-50 bg-[#0F172A]/30 backdrop-blur-[6px] flex items-center justify-center p-4"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-[900px] h-[580px] max-h-[85vh] rounded-[26px] bg-white border border-black/[0.08] shadow-[0_24px_80px_rgba(15,23,42,0.18)] flex flex-col overflow-hidden"
      >
        {/* 顶部轻量检索栏 */}
        <div className="px-4 py-3 border-b border-black/[0.06] flex flex-wrap items-center gap-2.5 bg-[#FAFAFD]">
          <select
            value={scope}
            onChange={(e) => setScope(e.target.value)}
            className="h-9 px-3 rounded-xl bg-white border border-black/[0.08] text-[12px] font-medium text-[#1D1D1F] outline-none cursor-pointer max-w-[240px]"
          >
            <option value="session">
              当前对话 · {sessionTitle} · {sessionCount}
            </option>
            <option value="all">全部项目 · {assets.length}</option>
            {projectGroups.map((g) => (
              <option key={g.name} value={g.name}>
                项目 · {g.name} · {g.count}
              </option>
            ))}
          </select>

          <div className="flex-1 min-w-[180px] relative">
            <Search className="w-3.5 h-3.5 text-[#9CA3AF] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="搜索媒体名称或引用标识"
              className="w-full h-9 pl-9 pr-3 rounded-xl bg-white border border-black/[0.08] focus:border-[#F97316] text-[12px] text-[#1D1D1F] placeholder:text-[#9CA3AF] outline-none"
            />
          </div>

          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as 'recent' | 'name')}
            className="h-9 px-3 rounded-xl bg-white border border-black/[0.08] text-[12px] text-[#4B5563] outline-none cursor-pointer"
          >
            <option value="recent">最近生成</option>
            <option value="name">按名称</option>
          </select>

          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-full hover:bg-black/[0.05] flex items-center justify-center text-[#6E6E73] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* 主体三栏：浅色分类 + 列表 + 右侧纯净暗幕预览 */}
        <div className="flex-1 min-h-0 grid grid-cols-12 overflow-hidden">
          <div className="col-span-3 sm:col-span-2 min-h-0 border-r border-black/[0.06] p-2.5 flex flex-col justify-between bg-[#F9F8FD] overflow-y-auto">
            <div className="space-y-1">
              {FILTER_TABS.map((item) => {
                const Icon = item.icon;
                const active = tab === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setTab(item.id)}
                    className={`w-full flex items-center gap-2 px-2.5 py-2 rounded-xl text-[12px] font-medium transition-colors cursor-pointer ${
                      active
                        ? 'bg-white text-[#EA580C] shadow-[0_1px_4px_rgba(0,0,0,0.06)]'
                        : 'text-[#6B7280] hover:bg-black/[0.03] hover:text-[#1D1D1F]'
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5 shrink-0" />
                    <span className="truncate">{item.label}</span>
                  </button>
                );
              })}
            </div>

            <div>
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept="image/*,video/*"
                onChange={(e) => {
                  const files = Array.from(e.target.files || []);
                  if (files.length > 0) {
                    onUploadFiles(files);
                    e.target.value = '';
                  }
                }}
                className="hidden"
              />
              <button
                type="button"
                disabled={isUploading}
                onClick={() => fileInputRef.current?.click()}
                className="w-full h-9 px-2.5 rounded-xl bg-white hover:bg-[#FFF4ED] border border-black/[0.08] hover:border-[#FDBA74] text-[12px] font-medium text-[#1D1D1F] inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50"
              >
                {isUploading ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin text-[#F97316]" />
                ) : (
                  <Upload className="w-3.5 h-3.5 text-[#F97316]" />
                )}
                <span className="truncate">{isUploading ? '上传中' : '上传媒体'}</span>
              </button>
            </div>
          </div>

          <div className="col-span-4 min-h-0 border-r border-black/[0.06] overflow-y-auto p-2 space-y-1 bg-white">
            {scopedAssets.map((asset) => {
              const active = selectedAsset?.id === asset.id;
              const picked = attachedAssetIds.includes(asset.id);
              return (
                <button
                  key={asset.id}
                  type="button"
                  onClick={() => setActiveId(asset.id)}
                  onDoubleClick={() => onToggleAttach(asset)}
                  className={`w-full flex items-center gap-2.5 p-2 rounded-xl text-left transition-colors cursor-pointer ${
                    active ? 'bg-[#F6F5FC]' : 'hover:bg-[#FAFAFD]'
                  }`}
                >
                  <div className="w-11 h-11 rounded-xl bg-[#18181B] overflow-hidden shrink-0 flex items-center justify-center relative">
                    {isImageAsset(asset) ? (
                      <img
                        src={asset.file_url}
                        alt={asset.title}
                        className="w-full h-full object-cover"
                      />
                    ) : isVideoAsset(asset) ? (
                      <video
                        src={asset.file_url}
                        muted
                        playsInline
                        preload="metadata"
                        className="w-full h-full object-cover"
                      />
                    ) : (
                      <Mic className="w-4 h-4 text-[#F97316]" />
                    )}
                    {picked && (
                      <span className="absolute top-0.5 right-0.5 w-4 h-4 rounded-full bg-[#F97316] text-white flex items-center justify-center shadow-xs">
                        <Check className="w-2.5 h-2.5" />
                      </span>
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="text-[12px] font-medium text-[#1D1D1F] truncate">
                      {asset.title}
                    </div>
                    <div className="text-[11px] text-[#8E8E93] truncate mt-0.5">
                      {kindBadgeLabel(asset.kind)} · {asset.tag_handle}
                    </div>
                  </div>
                </button>
              );
            })}

            {scopedAssets.length === 0 && (
              <div className="h-full flex flex-col items-center justify-center text-center px-4 text-[#9CA3AF] text-[12px] space-y-2">
                <Layers className="w-5 h-5 opacity-50" />
                <div>暂无媒体</div>
              </div>
            )}
          </div>

          <div className="col-span-5 sm:col-span-6 min-h-0 p-5 flex flex-col justify-between bg-[#FAFAFD] overflow-hidden">
            {selectedAsset ? (
              <>
                <div className="flex-1 min-h-0 flex items-center justify-center rounded-2xl bg-[#141519] overflow-hidden p-2 shadow-inner">
                  {isImageAsset(selectedAsset) ? (
                    <img
                      src={selectedAsset.file_url}
                      alt={selectedAsset.title}
                      className="max-w-full max-h-full w-auto h-auto object-contain rounded-xl"
                    />
                  ) : isVideoAsset(selectedAsset) ? (
                    <video
                      key={selectedAsset.id}
                      src={selectedAsset.file_url}
                      controls
                      playsInline
                      className="max-w-full max-h-full w-auto h-auto rounded-xl"
                    />
                  ) : (
                    <div className="w-full max-w-[300px] p-5 rounded-2xl bg-white/[0.08] space-y-3 text-center">
                      <Mic className="w-7 h-7 text-[#F97316] mx-auto" />
                      <div className="text-[13px] font-medium text-white">
                        {selectedAsset.title}
                      </div>
                      <audio
                        key={selectedAsset.id}
                        src={selectedAsset.file_url}
                        controls
                        className="w-full"
                      />
                    </div>
                  )}
                </div>

                <div className="pt-4 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="text-[13px] font-semibold text-[#1D1D1F] truncate">
                      {selectedAsset.title}
                    </div>
                    <div className="text-[11px] text-[#8E8E93] truncate mt-0.5">
                      {kindBadgeLabel(selectedAsset.kind)} · {selectedAsset.tag_handle}
                      {selectedAsset.duration_sec > 0 ? ` · ${selectedAsset.duration_sec} 秒` : ''}
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => onToggleAttach(selectedAsset)}
                    className={`h-10 px-5 rounded-full text-[12px] font-semibold shrink-0 transition-colors cursor-pointer ${
                      isAttached
                        ? 'bg-[#FFF4ED] text-[#EA580C] border border-[#FDBA74]'
                        : 'bg-[#1D1D1F] hover:bg-black text-white'
                    }`}
                  >
                    {isAttached ? '已添加 · 点击移除' : '添加到提示'}
                  </button>
                </div>
              </>
            ) : (
              <div className="flex-1 flex items-center justify-center text-[13px] text-[#9CA3AF]">
                选择媒体预览
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
