import {
  Archive,
  CheckCircle2,
  Copy,
  Download,
  Film,
  Layers,
  Loader2,
  Mic,
  Minus,
  Music2,
  Plus,
  Subtitles,
} from 'lucide-react';
import { useState } from 'react';

import { api } from '../../api/client';
import type { AudioMixMode, HudTheme, SubtitleStyle, VideoProject } from '../../types/vidforge';

interface TimelineStepProps {
  project: VideoProject;
  isComposing: boolean;
  onAdjustDuration: (shotId: string, nextSec: number) => void;
  onCompose: (payload: {
    variant_count: number;
    burn_subtitles: boolean;
    enable_hud_shell: boolean;
    bgm_mood: string;
    use_tts_audio: boolean;
    audio_mix_mode: AudioMixMode;
    subtitle_style: SubtitleStyle;
    hud_theme: HudTheme;
  }) => void;
  onOpenOutputs: () => void;
  onCopyManifest: () => void;
}

const SUBTITLE_STYLES: { id: SubtitleStyle; label: string }[] = [
  { id: 'karaoke_ass', label: '字级高亮' },
  { id: 'pill', label: '胶囊样式' },
  { id: 'cinema_bar', label: '影院字幕' },
];

const HUD_THEMES: { id: HudTheme; label: string }[] = [
  { id: 'parts_shop', label: '零件商店' },
  { id: 'gta_radar', label: '游戏雷达' },
  { id: 'tech_spec', label: '工业标尺' },
];

const BGM_CHOICES = [
  { id: 'upbeat', label: '轻快节奏' },
  { id: 'cinematic', label: '电影氛围' },
  { id: 'tech', label: '科技现代' },
  { id: 'none', label: '无配乐' },
];

const AUDIO_MIX_CHOICES: { id: AudioMixMode; label: string }[] = [
  { id: 'mix', label: '原声与配音混音' },
  { id: 'native_only', label: '仅保留原声' },
  { id: 'tts_only', label: '仅保留配音' },
];

export function TimelineStep({
  project,
  isComposing,
  onAdjustDuration,
  onCompose,
  onOpenOutputs,
  onCopyManifest,
}: TimelineStepProps) {
  const shots = project.storyboard?.shots || [];
  const totalSec = Math.max(1, project.storyboard?.total_duration_sec || 30);

  const [previewShotId, setPreviewShotId] = useState<string | null>(null);
  const [burnSubtitles, setBurnSubtitles] = useState(true);
  const [subtitleStyle, setSubtitleStyle] = useState<SubtitleStyle>('karaoke_ass');
  const [enableHudShell, setEnableHudShell] = useState(project.template_id === 'interactive_shell');
  const [hudTheme, setHudTheme] = useState<HudTheme>('parts_shop');
  const [audioMixMode, setAudioMixMode] = useState<AudioMixMode>('mix');
  const [bgmMood, setBgmMood] = useState(project.bgm_mood || 'upbeat');
  const [variantCount, setVariantCount] = useState(project.variant_count || 3);

  const activePreviewShot = previewShotId
    ? shots.find((s) => s.id === previewShotId) || null
    : null;
  const masterUrl = project.compose_result?.master_video_url || null;
  const stageVideoUrl = activePreviewShot?.video_url || masterUrl || shots[0]?.video_url || null;
  const stageLabel = activePreviewShot
    ? `预览镜 ${activePreviewShot.index} · ${activePreviewShot.title}`
    : masterUrl
      ? '主成片完整预览'
      : '点击下方任意时间轴片段预览';

  const previewCaption =
    activePreviewShot?.subtitle_text ||
    shots[0]?.subtitle_text ||
    project.title ||
    '实时字幕样式预览';

  const rulerMarks = [0, 0.25, 0.5, 0.75, 1].map((r) => Math.round(totalSec * r));

  return (
    <div className="space-y-5">
      {/* 上方大舞台：左预览监视器 + 右包装与合成控制台 */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 rounded-[20px] bg-[#18181B] p-4 flex flex-col justify-between min-h-[340px]">
          <div className="flex items-center justify-between pb-2.5 text-[12px] text-white/80">
            <span className="font-medium truncate">{stageLabel}</span>
            <div className="flex items-center gap-2">
              {(burnSubtitles || enableHudShell) && (
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-[#F97316]/25 text-[#FDBA74] font-medium">
                  实时所见即所得预览
                </span>
              )}
              {masterUrl && activePreviewShot && (
                <button
                  type="button"
                  onClick={() => setPreviewShotId(null)}
                  className="text-[11px] px-2.5 py-1 rounded-lg bg-white/15 hover:bg-white/25 text-white cursor-pointer"
                >
                  切回完整主成片
                </button>
              )}
            </div>
          </div>

          <div className="relative flex-1 flex items-center justify-center rounded-xl overflow-hidden bg-black/50 max-h-[340px]">
            {stageVideoUrl ? (
              <video
                key={stageVideoUrl}
                src={stageVideoUrl}
                controls
                playsInline
                className="w-full h-full max-h-[340px] object-contain"
              />
            ) : (
              <div className="text-center text-white/50 text-[13px] space-y-1.5">
                <Film className="w-8 h-8 mx-auto opacity-60" />
                <div>尚未生成镜头视频，点击右侧合成将自动补全并出片</div>
              </div>
            )}

            {/* 实时 HUD 外壳预览覆盖层 */}
            {enableHudShell && (
              <div className="pointer-events-none absolute inset-0 p-3 flex flex-col justify-between">
                {hudTheme === 'parts_shop' && (
                  <>
                    <div className="flex items-center justify-between">
                      <span className="px-2.5 py-1 rounded-md bg-black/70 border border-white/20 text-[10px] font-semibold text-white tracking-wider inline-flex items-center gap-1.5">
                        <span className="w-2 h-2 rounded-full bg-red-500 animate-pulse" />
                        REC · 零件商店检视
                      </span>
                      <span className="px-2 py-0.5 rounded bg-amber-500/85 text-[10px] font-bold text-black">
                        LIVE SPEC
                      </span>
                    </div>
                    <div className="self-start mb-10 px-2.5 py-1.5 rounded-lg bg-black/70 border border-[#F97316]/60 text-[10px] text-white/90">
                      交互画中画窗口已锁定
                    </div>
                  </>
                )}

                {hudTheme === 'gta_radar' && (
                  <>
                    <div className="flex items-center justify-between">
                      <span className="px-2.5 py-1 rounded bg-black/65 text-[10px] font-bold text-emerald-400 tracking-wider">
                        MISSION ACTIVE
                      </span>
                      <span className="text-amber-400 text-[12px] tracking-widest">★★★</span>
                    </div>
                    <div className="self-start mb-10 w-14 h-14 rounded-full border-2 border-emerald-400/80 bg-black/65 flex items-center justify-center text-[9px] font-bold text-emerald-300">
                      RADAR
                    </div>
                  </>
                )}

                {hudTheme === 'tech_spec' && (
                  <>
                    <div className="flex items-center justify-between border-b border-cyan-400/40 pb-1 text-[10px] font-mono text-cyan-300">
                      <span>TELEMETRY · {project.aspect_ratio}</span>
                      <span>{totalSec}S LOCK</span>
                    </div>
                    <div className="self-end mb-10 px-2 py-1 border border-cyan-400/50 bg-black/65 text-[9px] font-mono text-cyan-200">
                      GRID CALIBRATED
                    </div>
                  </>
                )}
              </div>
            )}

            {/* 实时字幕风格预览覆盖层 */}
            {burnSubtitles && (
              <div className="pointer-events-none absolute inset-x-4 bottom-11 flex justify-center">
                {subtitleStyle === 'karaoke_ass' && (
                  <div className="px-3 py-1 rounded-lg bg-black/45 backdrop-blur-[2px] text-center max-w-[90%]">
                    <span className="text-[14px] font-extrabold text-[#F97316] drop-shadow-[0_1px_4px_rgba(0,0,0,0.9)]">
                      {previewCaption.slice(0, Math.ceil(previewCaption.length * 0.45))}
                    </span>
                    <span className="text-[14px] font-extrabold text-white drop-shadow-[0_1px_4px_rgba(0,0,0,0.9)]">
                      {previewCaption.slice(Math.ceil(previewCaption.length * 0.45))}
                    </span>
                  </div>
                )}

                {subtitleStyle === 'pill' && (
                  <div className="px-3.5 py-1.5 rounded-full bg-black/78 border border-white/15 text-[12px] font-semibold text-white shadow-lg max-w-[90%] truncate">
                    {previewCaption}
                  </div>
                )}

                {subtitleStyle === 'cinema_bar' && (
                  <div className="w-full py-1.5 px-4 bg-black/82 text-center text-[12px] font-medium tracking-wide text-white/95 rounded-md">
                    {previewCaption}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* 右侧包装与矩阵导出设置 */}
        <div className="lg:col-span-5 rounded-[20px] bg-white border border-black/[0.06] p-5 flex flex-col justify-between space-y-4">
          <div className="space-y-4">
            <div>
              <h2 className="text-[15px] font-semibold text-[#1D1D1F]">包装与导出</h2>
            </div>

            <div className="space-y-2.5 text-[12px]">
              <label className="flex items-center justify-between px-3 py-2.5 rounded-xl bg-[#FAFAFC] border border-black/[0.06] cursor-pointer">
                <span className="font-medium text-[#1D1D1F] inline-flex items-center gap-2">
                  <Subtitles className="w-4 h-4 text-[#F97316]" />
                  叠加程序化高清时间轴字幕
                </span>
                <input
                  type="checkbox"
                  checked={burnSubtitles}
                  onChange={(e) => setBurnSubtitles(e.target.checked)}
                  className="accent-[#F97316]"
                />
              </label>

              {burnSubtitles && (
                <div className="grid grid-cols-3 gap-1.5">
                  {SUBTITLE_STYLES.map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => setSubtitleStyle(opt.id)}
                      className={`py-1.5 rounded-xl text-[11px] font-medium border cursor-pointer ${
                        subtitleStyle === opt.id
                          ? 'bg-[#FFF4ED] border-[#F97316] text-[#EA580C]'
                          : 'bg-[#FAFAFC] border-black/[0.07] text-[#4B5563]'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              )}

              <div className="space-y-1.5 pt-0.5">
                <div className="text-[#6E6E73] font-medium inline-flex items-center gap-1.5">
                  <Mic className="w-3.5 h-3.5 text-emerald-600" />
                  人声与原声混音策略
                </div>
                <div className="grid grid-cols-3 gap-1.5">
                  {AUDIO_MIX_CHOICES.map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => setAudioMixMode(opt.id)}
                      className={`py-1.5 px-1.5 rounded-xl text-[11px] font-medium border cursor-pointer ${
                        audioMixMode === opt.id
                          ? 'bg-[#ECFDF5] border-emerald-500 text-emerald-700'
                          : 'bg-[#FAFAFC] border-black/[0.07] text-[#4B5563]'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>

              <label className="flex items-center justify-between px-3 py-2.5 rounded-xl bg-[#FAFAFC] border border-black/[0.06] cursor-pointer">
                <span className="font-medium text-[#1D1D1F] inline-flex items-center gap-2">
                  <Layers className="w-4 h-4 text-[#6366F1]" />
                  叠加交互界面画中画外壳
                </span>
                <input
                  type="checkbox"
                  checked={enableHudShell}
                  onChange={(e) => setEnableHudShell(e.target.checked)}
                  className="accent-[#F97316]"
                />
              </label>

              {enableHudShell && (
                <div className="grid grid-cols-3 gap-1.5">
                  {HUD_THEMES.map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => setHudTheme(opt.id)}
                      className={`py-1.5 rounded-xl text-[11px] font-medium border cursor-pointer ${
                        hudTheme === opt.id
                          ? 'bg-[#EEF2FF] border-[#6366F1] text-[#4F46E5]'
                          : 'bg-[#FAFAFC] border-black/[0.07] text-[#4B5563]'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              )}

              <div className="space-y-1.5 pt-1">
                <div className="text-[#6E6E73] font-medium inline-flex items-center gap-1.5">
                  <Music2 className="w-3.5 h-3.5 text-[#F97316]" />
                  背景配乐氛围
                </div>
                <div className="grid grid-cols-4 gap-1.5">
                  {BGM_CHOICES.map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => setBgmMood(opt.id)}
                      className={`py-1.5 rounded-xl text-[11px] font-medium border cursor-pointer ${
                        bgmMood === opt.id
                          ? 'bg-[#FFF4ED] border-[#F97316] text-[#EA580C]'
                          : 'bg-[#FAFAFC] border-black/[0.07] text-[#4B5563]'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="space-y-1.5 pt-1">
                <div className="flex justify-between">
                  <span className="text-[#6E6E73] font-medium">同步输出矩阵去重变体</span>
                  <span className="font-semibold text-[#EA580C] tabular-nums">
                    {variantCount} 份
                  </span>
                </div>
                <input
                  type="range"
                  min={1}
                  max={10}
                  value={variantCount}
                  onChange={(e) => setVariantCount(Number(e.target.value))}
                  className="w-full accent-[#F97316]"
                />
              </div>
            </div>
          </div>

          <button
            type="button"
            disabled={isComposing}
            onClick={() =>
              onCompose({
                variant_count: variantCount,
                burn_subtitles: burnSubtitles,
                enable_hud_shell: enableHudShell,
                bgm_mood: bgmMood,
                use_tts_audio: audioMixMode !== 'native_only',
                audio_mix_mode: audioMixMode,
                subtitle_style: subtitleStyle,
                hud_theme: hudTheme,
              })
            }
            className="w-full h-12 rounded-2xl bg-[#1D1D1F] hover:bg-black text-white text-[14px] font-semibold inline-flex items-center justify-center gap-2 shadow-md transition-all disabled:opacity-50 cursor-pointer"
          >
            {isComposing ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Film className="w-4 h-4" />
            )}
            <span>{isComposing ? '正在混音合成成片与变体' : '立即合成主成片与去重变体'}</span>
          </button>
        </div>
      </div>

      {/* 下方可视化多轨轻剪辑时间轴 */}
      <div className="rounded-[20px] bg-white border border-black/[0.06] p-4 space-y-3">
        <div className="flex items-center justify-between text-[12px]">
          <span className="font-semibold text-[#1D1D1F]">多轨时间轴</span>
          <span className="text-[#8E8E93] tabular-nums">
            {shots.length} 段 · {totalSec} 秒
          </span>
        </div>

        {/* 时间刻度尺 */}
        <div className="pl-[68px] flex justify-between text-[10px] text-[#8E8E93] tabular-nums border-b border-black/[0.05] pb-1">
          {rulerMarks.map((sec, idx) => (
            <span key={idx}>{sec}s</span>
          ))}
        </div>

        <div className="space-y-2 overflow-x-auto pb-1">
          {/* 画面轨 V1 */}
          <div className="flex items-center gap-2 min-w-[640px]">
            <span className="w-[60px] shrink-0 text-[11px] font-semibold text-[#4B5563]">
              画面 V1
            </span>
            <div className="flex-1 flex gap-1.5">
              {shots.map((shot) => {
                const widthPct = Math.max(8, (shot.duration_sec / totalSec) * 100);
                const selected = previewShotId === shot.id;
                return (
                  <div
                    key={shot.id}
                    style={{ width: `${widthPct}%` }}
                    onClick={() => setPreviewShotId(shot.id)}
                    className={`rounded-xl border px-2 py-1.5 flex items-center justify-between gap-1 cursor-pointer transition-all min-w-[92px] ${
                      selected
                        ? 'bg-[#FFF4ED] border-[#F97316]'
                        : 'bg-[#F8F8FB] border-black/[0.08] hover:border-[#FDBA74]'
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="text-[11px] font-semibold text-[#1D1D1F] truncate">
                        镜{shot.index} {shot.title}
                      </div>
                      <div className="text-[10px] text-[#6E6E73] tabular-nums">
                        {shot.duration_sec}s
                      </div>
                    </div>
                    <div className="flex items-center gap-0.5 shrink-0">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          if (shot.duration_sec > 2) {
                            onAdjustDuration(shot.id, Math.max(2, shot.duration_sec - 1));
                          }
                        }}
                        className="w-5 h-5 rounded bg-white border border-black/[0.08] flex items-center justify-center text-[#4B5563] hover:text-[#1D1D1F] cursor-pointer"
                      >
                        <Minus className="w-2.5 h-2.5" />
                      </button>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          if (shot.duration_sec < 15) {
                            onAdjustDuration(shot.id, Math.min(15, shot.duration_sec + 1));
                          }
                        }}
                        className="w-5 h-5 rounded bg-white border border-black/[0.08] flex items-center justify-center text-[#4B5563] hover:text-[#1D1D1F] cursor-pointer"
                      >
                        <Plus className="w-2.5 h-2.5" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* 配音轨 A1 */}
          <div className="flex items-center gap-2 min-w-[640px]">
            <span className="w-[60px] shrink-0 text-[11px] font-semibold text-[#047857]">
              配音 A1
            </span>
            <div className="flex-1 flex gap-1.5">
              {shots.map((shot) => {
                const widthPct = Math.max(8, (shot.duration_sec / totalSec) * 100);
                return (
                  <div
                    key={shot.id}
                    style={{ width: `${widthPct}%` }}
                    className={`h-7 rounded-lg px-2 flex items-center text-[10px] truncate min-w-[92px] ${
                      shot.audio_url
                        ? 'bg-[#ECFDF5] border border-[#A7F3D0] text-[#047857] font-medium'
                        : 'bg-[#FAFAFC] border border-dashed border-black/[0.1] text-[#9CA3AF]'
                    }`}
                  >
                    {shot.audio_url ? '人声配音已就绪' : '原声占位'}
                  </div>
                );
              })}
            </div>
          </div>

          {/* 字幕轨 T1 */}
          <div className="flex items-center gap-2 min-w-[640px]">
            <span className="w-[60px] shrink-0 text-[11px] font-semibold text-[#EA580C]">
              字幕 T1
            </span>
            <div className="flex-1 flex gap-1.5">
              {shots.map((shot) => {
                const widthPct = Math.max(8, (shot.duration_sec / totalSec) * 100);
                return (
                  <div
                    key={shot.id}
                    style={{ width: `${widthPct}%` }}
                    className="h-7 rounded-lg bg-[#FFF7ED] border border-[#FED7AA] px-2 flex items-center text-[10px] text-[#9A3412] truncate min-w-[92px]"
                  >
                    {shot.subtitle_text || shot.title}
                  </div>
                );
              })}
            </div>
          </div>

          {/* 配乐轨 M1 */}
          <div className="flex items-center gap-2 min-w-[640px]">
            <span className="w-[60px] shrink-0 text-[11px] font-semibold text-[#4338CA]">
              配乐 M1
            </span>
            <div className="flex-1 h-7 rounded-lg bg-[#EEF2FF] border border-[#C7D2FE] px-3 flex items-center justify-between text-[10px] text-[#4338CA] font-medium">
              <span>
                {bgmMood === 'none'
                  ? '已关闭背景配乐'
                  : `背景音乐氛围 · ${BGM_CHOICES.find((b) => b.id === bgmMood)?.label || bgmMood}`}
              </span>
              <span>人声自动避让配乐 · 响度均衡</span>
            </div>
          </div>
        </div>
      </div>

      {/* 合成交付结果区 */}
      {project.compose_result && (
        <div className="rounded-[20px] bg-[#F4FBF7] border border-emerald-200 p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-full bg-emerald-500 text-white flex items-center justify-center">
                <CheckCircle2 className="w-4 h-4" />
              </div>
              <div>
                <div className="text-[14px] font-semibold text-[#1D1D1F]">
                  成片与 {project.compose_result.variants.length} 份去重变体已生成
                </div>
                <div className="text-[12px] text-[#4B5563]">
                  总时长 {project.compose_result.duration_sec} 秒 · 合成耗时{' '}
                  {project.compose_result.compose_elapsed_sec} 秒
                  {(() => {
                    const qa = project.compose_result.export_manifest?.render_qa as
                      | { passed?: boolean; resolution?: string; file_size_mb?: number }
                      | undefined;
                    if (!qa?.resolution) return null;
                    return ` · 自检${qa.passed ? '通过' : '异常'} ${qa.resolution} · ${qa.file_size_mb ?? 0}MB`;
                  })()}
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={onCopyManifest}
                className="h-8 px-3 rounded-xl bg-white border border-black/[0.1] text-[12px] font-medium text-[#1D1D1F] inline-flex items-center gap-1 cursor-pointer"
              >
                <Copy className="w-3.5 h-3.5" />
                <span>复制成片协议</span>
              </button>
              <button
                type="button"
                onClick={onOpenOutputs}
                className="h-8 px-3 rounded-xl bg-white border border-black/[0.1] text-[12px] font-medium text-[#1D1D1F] cursor-pointer"
              >
                打开成片库
              </button>
              <a
                href={api.getProjectExportZipUrl(project.id)}
                download
                className="h-8 px-3.5 rounded-xl bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center gap-1.5"
              >
                <Archive className="w-3.5 h-3.5 text-[#F97316]" />
                <span>打包下载 ZIP</span>
              </a>
              <a
                href={project.compose_result.master_video_url}
                download
                className="h-8 px-3.5 rounded-xl bg-[#F97316] hover:bg-[#EA580C] text-white text-[12px] font-medium inline-flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" />
                <span>下载主成片</span>
              </a>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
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
                  className="shrink-0 h-7 px-2.5 rounded-lg bg-[#F8F8FB] hover:bg-black/5 border border-black/[0.08] text-[11px] font-medium text-[#1D1D1F] inline-flex items-center gap-1"
                >
                  <Download className="w-3 h-3" />
                  <span>下载</span>
                </a>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
