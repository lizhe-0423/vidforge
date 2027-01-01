import {
  ArrowRight,
  ArrowUpRight,
  FastForward,
  Film,
  Image as ImageIcon,
  Link2,
  Loader2,
  Mic,
  Play,
  RotateCw,
  Sparkles,
  Volume2,
} from 'lucide-react';
import { useState } from 'react';

import type { VideoProject, VoiceMeta } from '../../types/vidforge';

interface ProductionStepProps {
  project: VideoProject;
  voices: VoiceMeta[];
  isGeneratingVideos: boolean;
  isGeneratingTts: boolean;
  redrawingShotId: string | null;
  synthesizingShotId: string | null;
  promotingShotId?: string | null;
  extendingShotId?: string | null;
  upscalingShotId?: string | null;
  onGenerateAllVideos: () => void;
  onGenerateAllTts: (voiceId: string) => void;
  onRedrawShot: (shotId: string) => void;
  onPromoteDraftShot?: (shotId: string) => void;
  onExtendShot?: (shotId: string) => void;
  onUpscaleShot?: (shotId: string) => void;
  onRedrawShotTts: (shotId: string, voiceId: string) => void;
  onNextStep: () => void;
}

export function ProductionStep({
  project,
  voices,
  isGeneratingVideos,
  isGeneratingTts,
  redrawingShotId,
  synthesizingShotId,
  promotingShotId = null,
  extendingShotId = null,
  upscalingShotId = null,
  onGenerateAllVideos,
  onGenerateAllTts,
  onRedrawShot,
  onPromoteDraftShot,
  onExtendShot,
  onUpscaleShot,
  onRedrawShotTts,
  onNextStep,
}: ProductionStepProps) {
  const shots = project.storyboard?.shots || [];
  const [selectedVoice, setSelectedVoice] = useState(project.voice_id || 'zh-CN-YunxiNeural');
  const [viewMode, setViewMode] = useState<Record<string, 'video' | 'keyframe'>>({});

  const videosRunning = project.status === 'generating' || isGeneratingVideos;
  const readyVideos = shots.filter((s) => s.status === 'ready' && s.video_url).length;
  const readyAudio = shots.filter((s) => s.audio_url).length;

  return (
    <div className="space-y-4">
      {/* 顶部双轨生产控制条 */}
      <div className="rounded-[18px] bg-white border border-black/[0.06] px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[14px] font-semibold text-[#1D1D1F]">动态镜头与真实配音生产</span>
          <span className="text-[11px] px-2 py-0.5 rounded-md bg-[#F3F4F6] text-[#4B5563] tabular-nums">
            视频就绪 {readyVideos} 镜 · 配音就绪 {readyAudio} 镜
          </span>
          {videosRunning && (
            <span className="inline-flex items-center gap-1.5 text-[11px] px-2.5 py-0.5 rounded-full bg-[#FFF4ED] text-[#EA580C] font-medium">
              <Loader2 className="w-3 h-3 animate-spin" />
              后台并发生成中
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedVoice}
            onChange={(e) => setSelectedVoice(e.target.value)}
            className="h-9 px-2.5 rounded-xl bg-[#F8F8FB] border border-black/[0.08] text-[12px] outline-none focus:border-[#F97316]"
          >
            {voices.map((v) => (
              <option key={v.id} value={v.id}>
                {v.name}
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={isGeneratingTts}
            onClick={() => onGenerateAllTts(selectedVoice)}
            className="h-9 px-3.5 rounded-xl bg-[#ECFDF5] hover:bg-[#D1FAE5] border border-[#A7F3D0] text-[#047857] text-[12px] font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
          >
            {isGeneratingTts ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Mic className="w-3.5 h-3.5" />
            )}
            <span>{isGeneratingTts ? '配音合成中' : '批量生成真实配音'}</span>
          </button>

          <button
            type="button"
            disabled={videosRunning}
            onClick={onGenerateAllVideos}
            className="h-9 px-4 rounded-xl bg-[#F97316] hover:bg-[#EA580C] text-white text-[12px] font-semibold inline-flex items-center gap-1.5 shadow-[0_3px_10px_rgba(249,115,22,0.25)] cursor-pointer disabled:opacity-50"
          >
            {videosRunning ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Play className="w-3.5 h-3.5" />
            )}
            <span>{videosRunning ? '并发转视频中' : '并发生成全部视频'}</span>
          </button>

          <button
            type="button"
            onClick={onNextStep}
            className="h-9 px-4 rounded-xl bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-semibold inline-flex items-center gap-1.5 cursor-pointer"
          >
            <span>进入时间轴出片</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* 镜头与配音生产网格 */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3.5">
        {shots.map((shot) => {
          const isShotRedrawing = redrawingShotId === shot.id || shot.status === 'generating';
          const isTtsRunning = synthesizingShotId === shot.id;
          const showKeyframe = viewMode[shot.id] === 'keyframe' && Boolean(shot.keyframe_url);

          return (
            <div
              key={shot.id}
              className="rounded-2xl bg-white border border-black/[0.06] p-3 flex flex-col justify-between gap-2.5"
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-1">
                  <div className="flex items-center gap-1.5 min-w-0">
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded-md bg-[#FFF4ED] text-[#EA580C] truncate">
                      镜 {shot.index} · {shot.act}
                    </span>
                    {shot.chain_from_previous && shot.index > 1 && (
                      <span
                        title="已启用上一镜尾帧接力"
                        className="text-[10px] px-1.5 py-0.5 rounded-md bg-indigo-50 text-indigo-600 inline-flex items-center"
                      >
                        <Link2 className="w-2.5 h-2.5" />
                      </span>
                    )}
                  </div>
                  <span className="text-[11px] text-[#8E8E93] tabular-nums inline-flex items-center gap-1.5">
                    {shot.qa && (
                      <span
                        className={`text-[10px] px-1.5 py-0.5 rounded font-medium ${
                          shot.qa.passed
                            ? 'bg-emerald-50 text-emerald-700'
                            : 'bg-amber-50 text-amber-700'
                        }`}
                      >
                        质检 {Math.round(shot.qa.score * 100)}
                      </span>
                    )}
                    <span>
                      {shot.duration_sec}s · v{shot.version}
                    </span>
                  </span>
                </div>

                {/* 视频或首帧视口 */}
                <div className="relative rounded-xl overflow-hidden bg-[#18181B] aspect-[16/10] flex items-center justify-center">
                  {isShotRedrawing ? (
                    <div className="flex flex-col items-center gap-1.5 text-white/85 text-[11px]">
                      <Loader2 className="w-5 h-5 animate-spin text-[#F97316]" />
                      <span>镜头渲染中</span>
                    </div>
                  ) : showKeyframe && shot.keyframe_url ? (
                    <img
                      src={shot.keyframe_url}
                      alt={shot.title}
                      className="w-full h-full object-cover"
                    />
                  ) : shot.video_url ? (
                    <video
                      key={`${shot.id}_${shot.version}`}
                      src={shot.video_url}
                      controls
                      muted
                      playsInline
                      className="w-full h-full object-cover"
                    />
                  ) : shot.keyframe_url ? (
                    <img
                      src={shot.keyframe_url}
                      alt={shot.title}
                      className="w-full h-full object-cover opacity-85"
                    />
                  ) : (
                    <div className="text-[11px] text-white/55">待生成动态视频</div>
                  )}

                  {shot.video_url && shot.keyframe_url && !isShotRedrawing && (
                    <button
                      type="button"
                      onClick={() =>
                        setViewMode((prev) => ({
                          ...prev,
                          [shot.id]: prev[shot.id] === 'keyframe' ? 'video' : 'keyframe',
                        }))
                      }
                      className="absolute top-1.5 left-1.5 px-2 py-0.5 rounded-md bg-black/65 hover:bg-black/80 text-white text-[10px] inline-flex items-center gap-1 cursor-pointer"
                    >
                      {showKeyframe ? (
                        <>
                          <Film className="w-2.5 h-2.5" />
                          <span>看视频</span>
                        </>
                      ) : (
                        <>
                          <ImageIcon className="w-2.5 h-2.5" />
                          <span>看首帧</span>
                        </>
                      )}
                    </button>
                  )}
                </div>

                <div>
                  <div className="text-[12px] font-semibold text-[#1D1D1F] truncate">
                    {shot.title}
                  </div>
                  <div className="text-[11px] text-[#6E6E73] line-clamp-2 mt-0.5 leading-snug">
                    {shot.narration}
                  </div>
                </div>

                {/* 独立真实配音音轨试听条 */}
                <div className="rounded-xl bg-[#FAFAFC] border border-black/[0.06] p-2 space-y-1.5">
                  <div className="flex items-center justify-between text-[10px]">
                    <span className="font-medium text-[#374151] inline-flex items-center gap-1">
                      <Volume2 className="w-3 h-3 text-emerald-600" />
                      {shot.audio_url ? '配音音轨就绪' : '待生成口播配音'}
                    </span>
                    <button
                      type="button"
                      disabled={isTtsRunning}
                      onClick={() => onRedrawShotTts(shot.id, selectedVoice)}
                      className="text-[#047857] hover:underline font-medium cursor-pointer disabled:opacity-45"
                    >
                      {isTtsRunning ? '合成中' : shot.audio_url ? '重配声音' : '生成配音'}
                    </button>
                  </div>
                  {shot.audio_url && (
                    <audio
                      key={shot.audio_url}
                      src={shot.audio_url}
                      controls
                      className="w-full h-7"
                    />
                  )}
                </div>
              </div>

              <div className="pt-2 border-t border-black/[0.05] flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  disabled={isShotRedrawing}
                  onClick={() => onRedrawShot(shot.id)}
                  className="flex-1 min-w-[96px] h-7 rounded-lg bg-[#FAFAFC] hover:bg-[#FFF4ED] border border-black/[0.08] text-[11px] font-medium text-[#1D1D1F] hover:text-[#EA580C] inline-flex items-center justify-center gap-1 cursor-pointer disabled:opacity-45"
                >
                  <RotateCw className="w-3 h-3" />
                  <span>{shot.video_url ? '重抽视频' : '单独生成'}</span>
                </button>
                {shot.video_url && onExtendShot && (
                  <button
                    type="button"
                    disabled={extendingShotId === shot.id}
                    onClick={() => onExtendShot(shot.id)}
                    className="h-7 px-2 rounded-lg bg-[#EEF2FF] hover:bg-[#E0E7FF] text-[11px] font-medium text-[#4F46E5] inline-flex items-center gap-1 cursor-pointer disabled:opacity-45 shrink-0"
                  >
                    {extendingShotId === shot.id ? (
                      <Loader2 className="w-3 h-3 animate-spin" />
                    ) : (
                      <FastForward className="w-3 h-3" />
                    )}
                    <span>续写 5 秒</span>
                  </button>
                )}
                {shot.video_url && onUpscaleShot && (
                  <button
                    type="button"
                    disabled={upscalingShotId === shot.id}
                    onClick={() => onUpscaleShot(shot.id)}
                    className="h-7 px-2 rounded-lg bg-[#ECFDF5] hover:bg-[#D1FAE5] text-[11px] font-medium text-[#047857] inline-flex items-center gap-1 cursor-pointer disabled:opacity-45 shrink-0"
                  >
                    {upscalingShotId === shot.id ? (
                      <Loader2 className="w-3 h-3 animate-spin" />
                    ) : (
                      <ArrowUpRight className="w-3 h-3" />
                    )}
                    <span>超分 1080p</span>
                  </button>
                )}
                {shot.is_draft && shot.external_job_id && onPromoteDraftShot && (
                  <button
                    type="button"
                    disabled={promotingShotId === shot.id}
                    onClick={() => onPromoteDraftShot(shot.id)}
                    className="h-7 px-2.5 rounded-lg bg-[#FFF4ED] hover:bg-[#FFEDD5] border border-[#FDBA74] text-[11px] font-semibold text-[#EA580C] inline-flex items-center gap-1 cursor-pointer disabled:opacity-45 shrink-0"
                  >
                    {promotingShotId === shot.id ? (
                      <Loader2 className="w-3 h-3 animate-spin" />
                    ) : (
                      <Sparkles className="w-3 h-3" />
                    )}
                    <span>升格高清</span>
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
