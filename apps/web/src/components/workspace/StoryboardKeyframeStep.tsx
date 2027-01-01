import {
  ArrowRight,
  Camera,
  ChevronDown,
  Image as ImageIcon,
  Link2,
  Loader2,
  Plus,
  RotateCw,
  Sliders,
  Sparkles,
  Sun,
  Trash2,
  Video,
} from 'lucide-react';
import { useEffect, useState } from 'react';

import type { AssetItem, ShotSourceType, ShotSpec, VideoProject } from '../../types/vidforge';

interface StoryboardKeyframeStepProps {
  project: VideoProject;
  assets: AssetItem[];
  isGeneratingKeyframes: boolean;
  redrawingKeyframeId: string | null;
  isMutatingShot: boolean;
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
      camera_shot: string;
      camera_motion: string;
      lighting_mood: string;
      real_clip_asset_id: string;
      chain_from_previous: boolean;
      prompt?: string;
    }
  ) => void;
  onGenerateKeyframes: () => void;
  onRedrawKeyframe: (shotId: string) => void;
  onNextStep: () => void;
}

const CAMERA_SHOTS = ['特写', '近景', '中景', '全景', '航拍'];
const CAMERA_MOTIONS = ['固定机位', '缓慢推进', '平滑拉远', '环绕展示', '手持跟拍', '俯冲转场'];
const LIGHTING_MOODS = ['自然质感', '电影逆光', '暖调氛围', '棚拍高对比', '赛博霓虹'];

const SOURCE_LABELS: Record<ShotSourceType, { label: string; style: string }> = {
  ai_i2v: { label: '智能镜头', style: 'bg-[#FFF4ED] text-[#EA580C]' },
  real_clip: { label: '实拍片段', style: 'bg-[#EEF2FF] text-[#4338CA]' },
  template_shell: { label: '交互画中画', style: 'bg-[#ECFDF5] text-[#047857]' },
  code_cta: { label: '引导尾帧', style: 'bg-[#F3F4F6] text-[#374151]' },
};

export function StoryboardKeyframeStep({
  project,
  assets,
  isGeneratingKeyframes,
  redrawingKeyframeId,
  isMutatingShot,
  onAddShot,
  onDeleteShot,
  onUpdateShot,
  onGenerateKeyframes,
  onRedrawKeyframe,
  onNextStep,
}: StoryboardKeyframeStepProps) {
  const shots = project.storyboard?.shots || [];
  const realClips = assets.filter((a) => a.kind !== 'product_image');
  const [selectedShotId, setSelectedShotId] = useState<string>(shots[0]?.id || '');
  const [showRawPrompt, setShowRawPrompt] = useState(false);

  const selectedShot: ShotSpec | null =
    shots.find((s) => s.id === selectedShotId) || shots[0] || null;

  const [act, setAct] = useState('');
  const [title, setTitle] = useState('');
  const [sourceType, setSourceType] = useState<ShotSourceType>('ai_i2v');
  const [duration, setDuration] = useState(5);
  const [cameraShot, setCameraShot] = useState('中景');
  const [cameraMotion, setCameraMotion] = useState('缓慢推进');
  const [lightingMood, setLightingMood] = useState('自然质感');
  const [narration, setNarration] = useState('');
  const [subtitle, setSubtitle] = useState('');
  const [clipId, setClipId] = useState('');
  const [chainPrev, setChainPrev] = useState(false);
  const [rawPrompt, setRawPrompt] = useState('');

  useEffect(() => {
    if (!selectedShot) return;
    setSelectedShotId(selectedShot.id);
    setAct(selectedShot.act || '展开');
    setTitle(selectedShot.title);
    setSourceType(selectedShot.source_type);
    setDuration(selectedShot.duration_sec);
    setCameraShot(selectedShot.camera_shot || '中景');
    setCameraMotion(selectedShot.camera_motion || '缓慢推进');
    setLightingMood(selectedShot.lighting_mood || '自然质感');
    setNarration(selectedShot.narration);
    setSubtitle(selectedShot.subtitle_text);
    setClipId(selectedShot.real_clip_asset_id || '');
    setChainPrev(selectedShot.chain_from_previous);
    setRawPrompt(selectedShot.prompt);
  }, [selectedShot?.id, selectedShot?.version, selectedShot?.keyframe_version]);

  const isRunning = project.status === 'keyframes_generating' || isGeneratingKeyframes;
  const readyKfCount = shots.filter((s) => s.keyframe_url).length;

  const handleSaveShot = () => {
    if (!selectedShot) return;
    onUpdateShot(selectedShot.id, {
      act: act.trim() || '展开',
      title: title.trim() || selectedShot.title,
      source_type: sourceType,
      duration_sec: duration,
      subtitle_text: subtitle.trim(),
      narration: narration.trim(),
      camera_shot: cameraShot,
      camera_motion: cameraMotion,
      lighting_mood: lightingMood,
      real_clip_asset_id: clipId,
      chain_from_previous: chainPrev,
      ...(showRawPrompt ? { prompt: rawPrompt.trim() } : {}),
    });
  };

  return (
    <div className="space-y-4">
      {/* 顶部控制条 */}
      <div className="rounded-[18px] bg-white border border-black/[0.06] px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[14px] font-semibold text-[#1D1D1F]">控镜分镜与高清首帧画板</span>
          <span className="text-[11px] px-2 py-0.5 rounded-md bg-[#F3F4F6] text-[#4B5563] tabular-nums">
            共 {shots.length} 镜 · {project.storyboard?.total_duration_sec ?? 0} 秒 · 首帧就绪{' '}
            {readyKfCount} 镜
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={isMutatingShot}
            onClick={onAddShot}
            className="h-9 px-3 rounded-xl bg-[#F8F8FB] hover:bg-gray-100 border border-black/[0.08] text-[12px] font-medium text-[#1D1D1F] inline-flex items-center gap-1 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>新增镜头</span>
          </button>

          <button
            type="button"
            disabled={isRunning}
            onClick={onGenerateKeyframes}
            className="h-9 px-4 rounded-xl bg-[#FFF4ED] hover:bg-[#FFEDD5] border border-[#FDBA74] text-[#EA580C] text-[12px] font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
          >
            {isRunning ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <ImageIcon className="w-3.5 h-3.5" />
            )}
            <span>{isRunning ? '首帧绘制中' : '一键并发生成全片首帧'}</span>
          </button>

          <button
            type="button"
            onClick={onNextStep}
            className="h-9 px-4 rounded-xl bg-[#F97316] hover:bg-[#EA580C] text-white text-[12px] font-semibold inline-flex items-center gap-1.5 shadow-[0_3px_10px_rgba(249,115,22,0.25)] cursor-pointer"
          >
            <span>定稿首帧，去生成视频与配音</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* 主体两栏：左 8 列首帧画板网格 + 右 4 列可视化导演控镜检视器 */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-8 grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3.5">
          {shots.map((shot) => {
            const badge = SOURCE_LABELS[shot.source_type];
            const isSelected = selectedShot?.id === shot.id;
            const isRedrawing =
              redrawingKeyframeId === shot.id || shot.keyframe_status === 'generating';
            return (
              <div
                key={shot.id}
                onClick={() => setSelectedShotId(shot.id)}
                className={`rounded-2xl bg-white border p-3 flex flex-col justify-between gap-2.5 transition-all cursor-pointer ${
                  isSelected
                    ? 'border-[#F97316] ring-2 ring-[#F97316]/20 shadow-sm'
                    : 'border-black/[0.06] hover:border-black/20'
                }`}
              >
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-1">
                    <div className="flex items-center gap-1.5 min-w-0">
                      <span
                        className={`text-[10px] font-semibold px-2 py-0.5 rounded-md truncate ${badge.style}`}
                      >
                        镜 {shot.index} · {shot.act}
                      </span>
                      {shot.camera_parent_shot_id ? (
                        <span className="text-[10px] px-1.5 py-0.5 rounded-md bg-emerald-50 text-emerald-700 shrink-0">
                          承接镜 {shots.find((p) => p.id === shot.camera_parent_shot_id)?.index ?? ''}
                        </span>
                      ) : shot.keyframe_url ? (
                        <span className="text-[10px] px-1.5 py-0.5 rounded-md bg-amber-50 text-amber-700 shrink-0">
                          主锚点
                        </span>
                      ) : null}
                      {shot.chain_from_previous && shot.index > 1 && (
                        <span
                          title="自动承接上一镜尾帧"
                          className="text-[10px] px-1.5 py-0.5 rounded-md bg-indigo-50 text-indigo-600 inline-flex items-center"
                        >
                          <Link2 className="w-2.5 h-2.5" />
                        </span>
                      )}
                    </div>
                    <span className="text-[11px] text-[#8E8E93] tabular-nums shrink-0">
                      {shot.duration_sec}s
                    </span>
                  </div>

                  {/* 首帧画板预览区 */}
                  <div className="relative rounded-xl overflow-hidden bg-[#18181B] aspect-[16/10] flex items-center justify-center">
                    {isRedrawing ? (
                      <div className="flex flex-col items-center gap-1.5 text-white/85 text-[11px]">
                        <Loader2 className="w-5 h-5 animate-spin text-[#F97316]" />
                        <span>首帧绘图中</span>
                      </div>
                    ) : shot.keyframe_url ? (
                      <>
                        <img
                          src={shot.keyframe_url}
                          alt={shot.title}
                          className="w-full h-full object-cover"
                        />
                        <span className="absolute bottom-1.5 right-1.5 text-[10px] px-1.5 py-0.5 rounded bg-black/65 text-white tabular-nums">
                          首帧 v{shot.keyframe_version}
                        </span>
                      </>
                    ) : (
                      <div className="text-center px-3 space-y-1">
                        <ImageIcon className="w-5 h-5 text-white/35 mx-auto" />
                        <div className="text-[11px] text-white/60">点击上方生成高清首帧</div>
                      </div>
                    )}
                  </div>

                  <div className="space-y-1">
                    <div className="text-[12px] font-semibold text-[#1D1D1F] truncate">
                      {shot.title}
                    </div>
                    <div className="flex flex-wrap items-center gap-1">
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#F8F8FB] text-[#4B5563]">
                        {shot.camera_shot || '中景'}
                      </span>
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#F8F8FB] text-[#4B5563]">
                        {shot.camera_motion || '缓慢推进'}
                      </span>
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#F8F8FB] text-[#4B5563]">
                        {shot.lighting_mood || '自然质感'}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-1.5 pt-2 border-t border-black/[0.05]">
                  {shot.source_type !== 'code_cta' && (
                    <button
                      type="button"
                      disabled={isRedrawing}
                      onClick={(e) => {
                        e.stopPropagation();
                        onRedrawKeyframe(shot.id);
                      }}
                      className="flex-1 h-7 rounded-lg bg-[#FFF4ED] hover:bg-[#FFEDD5] text-[11px] font-medium text-[#EA580C] inline-flex items-center justify-center gap-1 cursor-pointer disabled:opacity-45"
                    >
                      <RotateCw className="w-3 h-3" />
                      <span>重绘首帧</span>
                    </button>
                  )}

                  {shots.length > 1 && (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onDeleteShot(shot.id);
                      }}
                      className="w-7 h-7 rounded-lg bg-white hover:bg-red-50 border border-black/[0.08] text-[#9CA3AF] hover:text-red-600 inline-flex items-center justify-center cursor-pointer"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {/* 右侧：可视化导演控镜检视器 */}
        {selectedShot && (
          <div className="lg:col-span-4 rounded-[20px] bg-white border border-black/[0.08] p-4 space-y-4 sticky top-4 shadow-xs">
            <div className="flex items-center justify-between pb-2.5 border-b border-black/[0.05]">
              <div className="flex items-center gap-2">
                <Sliders className="w-4 h-4 text-[#F97316]" />
                <span className="text-[14px] font-semibold text-[#1D1D1F]">
                  第 {selectedShot.index} 镜 导演控镜
                </span>
              </div>
              <button
                type="button"
                disabled={isMutatingShot}
                onClick={handleSaveShot}
                className="h-7 px-3 rounded-lg bg-[#1D1D1F] hover:bg-black text-white text-[11px] font-medium cursor-pointer disabled:opacity-50"
              >
                {isMutatingShot ? '保存中' : '应用修改'}
              </button>
            </div>

            <div className="space-y-3 text-[12px]">
              <div className="grid grid-cols-3 gap-2">
                <label className="space-y-1">
                  <span className="text-[#6E6E73]">分幕</span>
                  <input
                    type="text"
                    value={act}
                    onChange={(e) => setAct(e.target.value)}
                    className="w-full h-8 px-2.5 rounded-xl bg-[#FAFAFC] border border-black/[0.08] outline-none focus:border-[#F97316]"
                  />
                </label>
                <label className="col-span-2 space-y-1">
                  <span className="text-[#6E6E73]">镜头名称</span>
                  <input
                    type="text"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    className="w-full h-8 px-2.5 rounded-xl bg-[#FAFAFC] border border-black/[0.08] outline-none focus:border-[#F97316]"
                  />
                </label>
              </div>

              {/* 景别胶囊 */}
              <div className="space-y-1.5">
                <div className="text-[#6E6E73] inline-flex items-center gap-1 font-medium">
                  <Camera className="w-3.5 h-3.5 text-[#F97316]" />
                  镜头景别
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {CAMERA_SHOTS.map((item) => (
                    <button
                      key={item}
                      type="button"
                      onClick={() => setCameraShot(item)}
                      className={`px-2.5 py-1 rounded-lg text-[11px] font-medium border cursor-pointer ${
                        cameraShot === item
                          ? 'bg-[#FFF4ED] border-[#F97316] text-[#EA580C]'
                          : 'bg-[#FAFAFC] border-black/[0.07] text-[#4B5563]'
                      }`}
                    >
                      {item}
                    </button>
                  ))}
                </div>
              </div>

              {/* 运镜胶囊 */}
              <div className="space-y-1.5">
                <div className="text-[#6E6E73] inline-flex items-center gap-1 font-medium">
                  <Video className="w-3.5 h-3.5 text-[#F97316]" />
                  运镜手法
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {CAMERA_MOTIONS.map((item) => (
                    <button
                      key={item}
                      type="button"
                      onClick={() => setCameraMotion(item)}
                      className={`px-2.5 py-1 rounded-lg text-[11px] font-medium border cursor-pointer ${
                        cameraMotion === item
                          ? 'bg-[#FFF4ED] border-[#F97316] text-[#EA580C]'
                          : 'bg-[#FAFAFC] border-black/[0.07] text-[#4B5563]'
                      }`}
                    >
                      {item}
                    </button>
                  ))}
                </div>
              </div>

              {/* 光影氛围胶囊 */}
              <div className="space-y-1.5">
                <div className="text-[#6E6E73] inline-flex items-center gap-1 font-medium">
                  <Sun className="w-3.5 h-3.5 text-[#F97316]" />
                  光影氛围
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {LIGHTING_MOODS.map((item) => (
                    <button
                      key={item}
                      type="button"
                      onClick={() => setLightingMood(item)}
                      className={`px-2.5 py-1 rounded-lg text-[11px] font-medium border cursor-pointer ${
                        lightingMood === item
                          ? 'bg-[#FFF4ED] border-[#F97316] text-[#EA580C]'
                          : 'bg-[#FAFAFC] border-black/[0.07] text-[#4B5563]'
                      }`}
                    >
                      {item}
                    </button>
                  ))}
                </div>
              </div>

              {/* 镜头来源与时长 */}
              <div className="grid grid-cols-2 gap-2.5">
                <label className="space-y-1">
                  <span className="text-[#6E6E73]">镜头来源</span>
                  <select
                    value={sourceType}
                    onChange={(e) => setSourceType(e.target.value as ShotSourceType)}
                    className="w-full h-8 px-2 rounded-xl bg-[#FAFAFC] border border-black/[0.08] outline-none"
                  >
                    <option value="ai_i2v">智能镜头</option>
                    <option value="real_clip">实拍片段</option>
                    <option value="template_shell">交互画中画</option>
                    <option value="code_cta">引导尾帧</option>
                  </select>
                </label>

                <label className="space-y-1">
                  <div className="flex justify-between text-[#6E6E73]">
                    <span>时长</span>
                    <span className="font-semibold text-[#EA580C] tabular-nums">{duration} 秒</span>
                  </div>
                  <input
                    type="range"
                    min={2}
                    max={15}
                    value={duration}
                    onChange={(e) => setDuration(Number(e.target.value))}
                    className="w-full accent-[#F97316] mt-1.5"
                  />
                </label>
              </div>

              {sourceType !== 'ai_i2v' && sourceType !== 'code_cta' && realClips.length > 0 && (
                <label className="block space-y-1">
                  <span className="text-[#6E6E73]">绑定实拍素材</span>
                  <select
                    value={clipId}
                    onChange={(e) => setClipId(e.target.value)}
                    className="w-full h-8 px-2 rounded-xl bg-[#FAFAFC] border border-black/[0.08] outline-none"
                  >
                    <option value="">自动匹配实拍素材</option>
                    {realClips.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.tag_handle} · {c.title}
                      </option>
                    ))}
                  </select>
                </label>
              )}

              {selectedShot.index > 1 && (
                <label className="flex items-center justify-between px-3 py-2 rounded-xl bg-[#F8F8FB] border border-black/[0.06] cursor-pointer">
                  <span className="font-medium text-[#1D1D1F] inline-flex items-center gap-1.5">
                    <Link2 className="w-3.5 h-3.5 text-[#6366F1]" />
                    承接上一镜尾帧实现连续画面
                  </span>
                  <input
                    type="checkbox"
                    checked={chainPrev}
                    onChange={(e) => setChainPrev(e.target.checked)}
                    className="accent-[#F97316]"
                  />
                </label>
              )}

              <label className="block space-y-1">
                <span className="text-[#6E6E73]">口播旁白</span>
                <textarea
                  rows={2}
                  value={narration}
                  onChange={(e) => setNarration(e.target.value)}
                  className="w-full p-2.5 rounded-xl bg-[#FAFAFC] border border-black/[0.08] outline-none focus:border-[#F97316] resize-none"
                />
              </label>

              <label className="block space-y-1">
                <span className="text-[#6E6E73]">叠加字幕文案</span>
                <input
                  type="text"
                  value={subtitle}
                  onChange={(e) => setSubtitle(e.target.value)}
                  className="w-full h-8 px-2.5 rounded-xl bg-[#FAFAFC] border border-black/[0.08] outline-none focus:border-[#F97316]"
                />
              </label>

              {/* 折叠高级底层指令，运营默认免看 */}
              <div className="pt-1 border-t border-black/[0.05]">
                <button
                  type="button"
                  onClick={() => setShowRawPrompt((v) => !v)}
                  className="text-[11px] text-[#8E8E93] hover:text-[#1D1D1F] inline-flex items-center gap-1 cursor-pointer"
                >
                  <Sparkles className="w-3 h-3" />
                  <span>高级底层画面指令</span>
                  <ChevronDown
                    className={`w-3 h-3 transition-transform ${showRawPrompt ? 'rotate-180' : ''}`}
                  />
                </button>
                {showRawPrompt && (
                  <textarea
                    rows={3}
                    value={rawPrompt}
                    onChange={(e) => setRawPrompt(e.target.value)}
                    className="mt-2 w-full p-2.5 rounded-xl bg-[#FAFAFC] border border-black/[0.08] text-[11px] outline-none focus:border-[#F97316] resize-none"
                  />
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
