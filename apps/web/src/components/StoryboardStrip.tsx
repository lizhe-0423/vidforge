import {
  CheckCircle2,
  Download,
  Film,
  Image as ImageIcon,
  Link2,
  Loader2,
  Pencil,
  Play,
  Plus,
  RotateCw,
  Trash2,
  X,
} from 'lucide-react';
import { useState } from 'react';

import type { AssetItem, ShotSourceType, ShotSpec, VideoProject } from '../types/vidforge';

interface StoryboardStripProps {
  project: VideoProject;
  assets: AssetItem[];
  isTriggeringKeyframes: boolean;
  isTriggeringVideos: boolean;
  redrawingKeyframeId: string | null;
  redrawingShotId: string | null;
  isMutatingShot: boolean;
  isComposing: boolean;
  onGenerateKeyframes: () => void;
  onRedrawKeyframe: (shotId: string) => void;
  onGenerateAllVideos: () => void;
  onAddShot: () => void;
  onDeleteShot: (shotId: string) => void;
  onUpdateShot: (
    shotId: string,
    payload: {
      act: string;
      title: string;
      source_type: ShotSourceType;
      duration_sec: number;
      subtitle_text: string;
      narration: string;
      prompt: string;
      real_clip_asset_id: string;
      chain_from_previous: boolean;
    }
  ) => void;
  onRedrawShot: (shotId: string) => void;
  onCompose: () => void;
  onOpenOutputs: () => void;
  onClose: () => void;
}

const SOURCE_BADGE: Record<ShotSpec['source_type'], { label: string; style: string }> = {
  ai_i2v: { label: '智能镜头', style: 'bg-[#FFF4ED] text-[#EA580C]' },
  real_clip: { label: '实拍片段', style: 'bg-[#EEF2FF] text-[#4338CA]' },
  template_shell: { label: '交互画中画', style: 'bg-[#ECFDF5] text-[#047857]' },
  code_cta: { label: '引导尾帧', style: 'bg-[#F3F4F6] text-[#374151]' },
};

export function StoryboardStrip({
  project,
  assets,
  isTriggeringKeyframes,
  isTriggeringVideos,
  redrawingKeyframeId,
  redrawingShotId,
  isMutatingShot,
  isComposing,
  onGenerateKeyframes,
  onRedrawKeyframe,
  onGenerateAllVideos,
  onAddShot,
  onDeleteShot,
  onUpdateShot,
  onRedrawShot,
  onCompose,
  onOpenOutputs,
  onClose,
}: StoryboardStripProps) {
  const [editingShot, setEditingShot] = useState<ShotSpec | null>(null);
  const [editAct, setEditAct] = useState('展开');
  const [editTitle, setEditTitle] = useState('');
  const [editSourceType, setEditSourceType] = useState<ShotSourceType>('ai_i2v');
  const [editDuration, setEditDuration] = useState(5);
  const [editSubtitle, setEditSubtitle] = useState('');
  const [editNarration, setEditNarration] = useState('');
  const [editPrompt, setEditPrompt] = useState('');
  const [editClipId, setEditClipId] = useState('');
  const [editChain, setEditChain] = useState(false);
  const [previewModeByShot, setPreviewModeByShot] = useState<Record<string, 'video' | 'keyframe'>>(
    {}
  );

  if (!project.storyboard) return null;

  const shots = project.storyboard.shots;
  const realClips = assets.filter((a) => a.kind === 'real_clip');
  const isKeyframesRunning =
    project.status === 'keyframes_generating' || isTriggeringKeyframes;
  const isVideosRunning = project.status === 'generating' || isTriggeringVideos;
  const readyKeyframesCount = shots.filter((s) => s.keyframe_url).length;
  const readyVideosCount = shots.filter((s) => s.status === 'ready' && s.video_url).length;

  const openEditor = (shot: ShotSpec) => {
    setEditingShot(shot);
    setEditAct(shot.act || '展开');
    setEditTitle(shot.title);
    setEditSourceType(shot.source_type);
    setEditDuration(shot.duration_sec);
    setEditSubtitle(shot.subtitle_text);
    setEditNarration(shot.narration);
    setEditPrompt(shot.prompt);
    setEditClipId(shot.real_clip_asset_id || '');
    setEditChain(shot.chain_from_previous);
  };

  const handleSaveEdit = () => {
    if (!editingShot) return;
    onUpdateShot(editingShot.id, {
      act: editAct.trim() || '展开',
      title: editTitle.trim(),
      source_type: editSourceType,
      duration_sec: Math.max(2, Math.min(15, editDuration)),
      subtitle_text: editSubtitle.trim(),
      narration: editNarration.trim(),
      prompt: editPrompt.trim(),
      real_clip_asset_id: editClipId,
      chain_from_previous: editChain,
    });
    setEditingShot(null);
  };

  return (
    <div className="rounded-[20px] bg-white border border-black/[0.06] p-4 md:p-5 shadow-[0_1px_6px_rgba(0,0,0,0.03)] space-y-4">
      {/* 顶部三阶段制片流控制栏 */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`w-2 h-2 rounded-full ${
              project.status === 'composed'
                ? 'bg-emerald-500'
                : isKeyframesRunning || isVideosRunning
                  ? 'bg-[#F97316] animate-pulse'
                  : 'bg-[#6366F1]'
            }`}
          />
          <h2 className="text-[14px] font-semibold text-[#1D1D1F]">{project.title}</h2>
          <span className="text-[11px] px-2 py-0.5 rounded-md bg-[#F3F4F6] text-[#4B5563] tabular-nums">
            共 {shots.length} 镜 · {project.storyboard.total_duration_sec} 秒
          </span>
          {(isKeyframesRunning || isVideosRunning) && (
            <span className="inline-flex items-center gap-1.5 text-[11px] px-2.5 py-0.5 rounded-full bg-[#FFF4ED] text-[#EA580C] font-medium tabular-nums">
              <Loader2 className="w-3 h-3 animate-spin" />
              {isKeyframesRunning
                ? `首帧绘制中 已完成 ${readyKeyframesCount} 镜`
                : `并发转视频中 已完成 ${readyVideosCount} 镜`}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={isMutatingShot || isVideosRunning}
            onClick={onAddShot}
            className="h-8 px-3 rounded-xl bg-[#F8F8FB] hover:bg-[#F3F4F6] border border-black/[0.08] text-[12px] font-medium text-[#1D1D1F] inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>新增镜头</span>
          </button>

          <button
            type="button"
            disabled={isKeyframesRunning || isVideosRunning}
            onClick={onGenerateKeyframes}
            className="h-8 px-3.5 rounded-xl bg-[#FFF4ED] hover:bg-[#FFEDD5] border border-[#FED7AA] text-[#EA580C] text-[12px] font-medium inline-flex items-center gap-1.5 transition-colors disabled:opacity-50 cursor-pointer"
          >
            {isKeyframesRunning ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <ImageIcon className="w-3.5 h-3.5" />
            )}
            <span>1 生成首帧画板</span>
          </button>

          <button
            type="button"
            disabled={isVideosRunning || isKeyframesRunning}
            onClick={onGenerateAllVideos}
            className="h-8 px-3.5 rounded-xl bg-[#F97316] hover:bg-[#EA580C] text-white text-[12px] font-medium inline-flex items-center gap-1.5 transition-colors disabled:opacity-50 cursor-pointer"
          >
            {isVideosRunning ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Play className="w-3.5 h-3.5" />
            )}
            <span>2 并发转视频</span>
          </button>

          <button
            type="button"
            disabled={isComposing || isVideosRunning || isKeyframesRunning}
            onClick={onCompose}
            className="h-8 px-3.5 rounded-xl bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center gap-1.5 transition-colors disabled:opacity-50 cursor-pointer"
          >
            {isComposing ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Film className="w-3.5 h-3.5" />
            )}
            <span>{isComposing ? '合成中' : '3 合成成片'}</span>
          </button>

          <button
            type="button"
            title="收起画板"
            onClick={onClose}
            className="w-8 h-8 rounded-xl bg-[#F8F8FB] hover:bg-black/5 border border-black/[0.08] text-[#6E6E73] hover:text-[#1D1D1F] inline-flex items-center justify-center cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* 单镜编辑面板 */}
      {editingShot && (
        <div className="rounded-2xl bg-[#FAFAFC] border border-[#FED7AA] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-[13px] font-semibold text-[#1D1D1F]">
              编辑镜 {editingShot.index} 参数
            </span>
            <button
              type="button"
              onClick={() => setEditingShot(null)}
              className="w-7 h-7 rounded-lg hover:bg-black/[0.05] flex items-center justify-center text-[#6E6E73] cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 text-[12px]">
            <div className="space-y-1">
              <label className="text-[#6E6E73]">所属分幕</label>
              <input
                value={editAct}
                onChange={(e) => setEditAct(e.target.value)}
                className="w-full h-9 px-3 rounded-xl bg-white border border-black/[0.08] outline-none focus:border-[#F97316]"
              />
            </div>
            <div className="space-y-1">
              <label className="text-[#6E6E73]">镜头标题</label>
              <input
                value={editTitle}
                onChange={(e) => setEditTitle(e.target.value)}
                className="w-full h-9 px-3 rounded-xl bg-white border border-black/[0.08] outline-none focus:border-[#F97316]"
              />
            </div>
            <div className="space-y-1">
              <label className="text-[#6E6E73]">镜头类型</label>
              <select
                value={editSourceType}
                onChange={(e) => setEditSourceType(e.target.value as ShotSourceType)}
                className="w-full h-9 px-3 rounded-xl bg-white border border-black/[0.08] outline-none focus:border-[#F97316]"
              >
                <option value="ai_i2v">智能镜头</option>
                <option value="real_clip">实拍片段</option>
                <option value="template_shell">交互画中画</option>
                <option value="code_cta">引导尾帧</option>
              </select>
            </div>
            <div className="space-y-1">
              <label className="text-[#6E6E73]">镜头时长秒数</label>
              <input
                type="number"
                min={2}
                max={15}
                step={1}
                value={editDuration}
                onChange={(e) => setEditDuration(Number(e.target.value))}
                className="w-full h-9 px-3 rounded-xl bg-white border border-black/[0.08] outline-none focus:border-[#F97316]"
              />
            </div>
            <div className="sm:col-span-2 space-y-1">
              <label className="text-[#6E6E73]">叠加字幕</label>
              <input
                value={editSubtitle}
                onChange={(e) => setEditSubtitle(e.target.value)}
                className="w-full h-9 px-3 rounded-xl bg-white border border-black/[0.08] outline-none focus:border-[#F97316]"
              />
            </div>
            <div className="sm:col-span-2 space-y-1">
              <label className="text-[#6E6E73]">口播台词</label>
              <input
                value={editNarration}
                onChange={(e) => setEditNarration(e.target.value)}
                className="w-full h-9 px-3 rounded-xl bg-white border border-black/[0.08] outline-none focus:border-[#F97316]"
              />
            </div>
            {realClips.length > 0 && (
              <div className="sm:col-span-2 space-y-1">
                <label className="text-[#6E6E73]">绑定实拍素材</label>
                <select
                  value={editClipId}
                  onChange={(e) => setEditClipId(e.target.value)}
                  className="w-full h-9 px-3 rounded-xl bg-white border border-black/[0.08] outline-none focus:border-[#F97316]"
                >
                  <option value="">自动匹配</option>
                  {realClips.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.tag_handle} · {c.title}
                    </option>
                  ))}
                </select>
              </div>
            )}
            <div className="sm:col-span-4 space-y-1">
              <label className="text-[#6E6E73]">画面提示词描述</label>
              <textarea
                rows={2}
                value={editPrompt}
                onChange={(e) => setEditPrompt(e.target.value)}
                className="w-full p-2.5 rounded-xl bg-white border border-black/[0.08] outline-none focus:border-[#F97316] resize-none"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <label className="inline-flex items-center gap-2 text-[12px] text-[#374151] cursor-pointer">
              <input
                type="checkbox"
                checked={editChain}
                onChange={(e) => setEditChain(e.target.checked)}
                className="accent-[#F97316]"
              />
              <span>自动承接上一镜尾帧作为本镜首帧</span>
            </label>

            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setEditingShot(null)}
                className="h-8 px-3 rounded-xl bg-white border border-black/[0.08] text-[12px] text-[#4B5563] cursor-pointer"
              >
                取消
              </button>
              <button
                type="button"
                disabled={isMutatingShot}
                onClick={handleSaveEdit}
                className="h-8 px-4 rounded-xl bg-[#1D1D1F] text-white text-[12px] font-medium cursor-pointer"
              >
                保存修改
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 多幕分镜画板网格 */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {shots.map((shot) => {
          const badge = SOURCE_BADGE[shot.source_type];
          const isKfBusy =
            redrawingKeyframeId === shot.id || shot.keyframe_status === 'generating';
          const isVidBusy = redrawingShotId === shot.id || shot.status === 'generating';
          const mode = previewModeByShot[shot.id] || (shot.video_url ? 'video' : 'keyframe');

          return (
            <div
              key={shot.id}
              className={`rounded-2xl border p-3 flex flex-col justify-between space-y-2.5 ${
                shot.source_type === 'ai_i2v'
                  ? 'border-[#FDBA74]/60 bg-[#FFFDFB]'
                  : 'border-black/[0.07] bg-[#FAFAFC]'
              }`}
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-1">
                  <div className="flex items-center gap-1 min-w-0">
                    <span
                      className={`text-[11px] font-semibold px-2 py-0.5 rounded-md shrink-0 ${badge.style}`}
                    >
                      镜 {shot.index} · {shot.act}
                    </span>
                    {shot.chain_from_previous && (
                      <span
                        title="承接上一镜尾帧"
                        className="inline-flex items-center px-1.5 py-0.5 rounded-md bg-indigo-50 text-indigo-600 text-[10px] font-medium"
                      >
                        <Link2 className="w-2.5 h-2.5" />
                      </span>
                    )}
                  </div>
                  <span className="text-[11px] text-[#6E6E73] tabular-nums shrink-0">
                    {shot.duration_sec}s
                  </span>
                </div>

                {/* 双模态预览舞台：先高清首帧图，后切换视频播放器 */}
                <div className="relative aspect-[16/10] rounded-xl overflow-hidden bg-[#18181B] flex items-center justify-center">
                  {mode === 'video' && shot.video_url ? (
                    <video
                      key={`${shot.video_url}_v${shot.version}`}
                      src={shot.video_url}
                      controls
                      muted
                      playsInline
                      className="w-full h-full object-cover"
                    />
                  ) : shot.keyframe_url ? (
                    <img
                      key={`${shot.keyframe_url}_kf${shot.keyframe_version}`}
                      src={shot.keyframe_url}
                      alt={shot.title}
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <div className="text-center px-3 space-y-1">
                      {isKfBusy || isVidBusy ? (
                        <Loader2 className="w-5 h-5 text-[#F97316] animate-spin mx-auto" />
                      ) : (
                        <div className="text-[12px] font-medium text-white/90">{shot.title}</div>
                      )}
                      <div className="text-[11px] text-white/60">
                        {isKfBusy
                          ? '正在绘制首帧'
                          : isVidBusy
                            ? '正在生成动态视频'
                            : badge.label}
                      </div>
                    </div>
                  )}

                  {shot.video_url && shot.keyframe_url && (
                    <button
                      type="button"
                      onClick={() =>
                        setPreviewModeByShot((prev) => ({
                          ...prev,
                          [shot.id]: mode === 'video' ? 'keyframe' : 'video',
                        }))
                      }
                      className="absolute top-1.5 left-1.5 text-[10px] px-2 py-0.5 rounded-md bg-black/65 text-white hover:bg-black/80 cursor-pointer"
                    >
                      {mode === 'video' ? '看首帧' : '看视频'}
                    </button>
                  )}

                  {!shot.video_url && shot.keyframe_url && (
                    <span className="absolute top-1.5 left-1.5 text-[10px] px-1.5 py-0.5 rounded-md bg-[#F97316]/90 text-white font-medium">
                      首帧 v{shot.keyframe_version}
                    </span>
                  )}
                </div>

                <div className="space-y-0.5">
                  <div className="text-[12px] font-semibold text-[#1D1D1F] truncate">
                    {shot.title}
                  </div>
                  <p className="text-[11px] text-[#52525B] leading-snug line-clamp-2">
                    {shot.narration}
                  </p>
                </div>

                {shot.error_message && (
                  <div className="text-[11px] text-red-600 bg-red-50 rounded-lg px-2 py-1">
                    {shot.error_message}
                  </div>
                )}
              </div>

              <div className="pt-2 border-t border-black/[0.05] flex items-center justify-between gap-1">
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => openEditor(shot)}
                    className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-white hover:bg-gray-50 border border-black/[0.08] text-[11px] font-medium text-[#4B5563] cursor-pointer"
                  >
                    <Pencil className="w-3 h-3" />
                    <span>编辑</span>
                  </button>
                  {shots.length > 1 && (
                    <button
                      type="button"
                      onClick={() => onDeleteShot(shot.id)}
                      title="删除镜头"
                      className="w-6 h-6 rounded-lg hover:bg-red-50 text-[#9CA3AF] hover:text-red-600 inline-flex items-center justify-center cursor-pointer"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  )}
                </div>

                <div className="flex items-center gap-1">
                  {shot.source_type !== 'code_cta' && (
                    <button
                      type="button"
                      disabled={isKfBusy || isVidBusy}
                      onClick={() => onRedrawKeyframe(shot.id)}
                      className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-white hover:bg-[#FFF4ED] border border-black/[0.08] hover:border-[#F97316]/50 text-[11px] font-medium text-[#4B5563] hover:text-[#EA580C] disabled:opacity-50 cursor-pointer"
                    >
                      <ImageIcon className="w-3 h-3" />
                      <span>首帧</span>
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={isVidBusy || isKfBusy}
                    onClick={() => onRedrawShot(shot.id)}
                    className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-white hover:bg-[#FFF4ED] border border-black/[0.08] hover:border-[#F97316]/50 text-[11px] font-medium text-[#1D1D1F] hover:text-[#EA580C] disabled:opacity-50 cursor-pointer"
                  >
                    <RotateCw className={`w-3 h-3 ${isVidBusy ? 'animate-spin' : ''}`} />
                    <span>重抽</span>
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* 合成交付预览 */}
      {project.compose_result && (
        <div className="rounded-2xl bg-[#F8F8FB] border border-emerald-200 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-emerald-500 text-white flex items-center justify-center">
                <CheckCircle2 className="w-5 h-5" />
              </div>
              <div>
                <div className="text-[13px] font-semibold text-[#1D1D1F]">
                  成片与 {project.compose_result.variants.length} 份去重变体已合成
                </div>
                <div className="text-[12px] text-[#6E6E73] tabular-nums">
                  总时长 {project.compose_result.duration_sec} 秒 · 耗时 {project.total_elapsed_sec} 秒
                </div>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onOpenOutputs}
                className="h-8 px-3 rounded-xl bg-white border border-black/[0.08] text-[12px] font-medium text-[#1D1D1F] hover:bg-gray-50 cursor-pointer"
              >
                打开成片库
              </button>
              <a
                href={project.compose_result.master_video_url}
                download
                className="h-8 px-3 rounded-xl bg-[#F97316] hover:bg-[#EA580C] text-white text-[12px] font-medium inline-flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" />
                <span>下载主成片</span>
              </a>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-2">
            <div className="rounded-xl overflow-hidden bg-[#18181B] aspect-video md:aspect-[16/10]">
              <video
                src={project.compose_result.master_video_url}
                controls
                playsInline
                className="w-full h-full object-contain"
              />
            </div>

            <div className="md:col-span-2 grid grid-cols-1 sm:grid-cols-2 gap-2">
              {project.compose_result.variants.map((variant) => (
                <div
                  key={variant.variant_index}
                  className="rounded-xl bg-white border border-black/[0.06] p-3 flex items-center justify-between gap-2"
                >
                  <div className="min-w-0">
                    <div className="text-[12px] font-semibold text-[#1D1D1F] truncate">
                      {variant.label}
                    </div>
                    <div className="text-[11px] text-[#6E6E73] truncate">
                      {variant.fingerprint_note}
                    </div>
                  </div>
                  <a
                    href={variant.video_url}
                    download
                    className="shrink-0 h-7 px-2.5 rounded-lg bg-[#F8F8FB] hover:bg-[#FFF4ED] text-[11px] font-medium text-[#1D1D1F] hover:text-[#EA580C] inline-flex items-center gap-1 border border-black/[0.06]"
                  >
                    <Download className="w-3 h-3" />
                    <span>下载</span>
                  </a>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
