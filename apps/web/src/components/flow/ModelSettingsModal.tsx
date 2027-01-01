import { Film, Image as ImageIcon, Save, X } from 'lucide-react';
import { useEffect, useState } from 'react';

import type {
  AspectRatio,
  FlowDefaultSettings,
  ImageProviderMeta,
  ProviderMeta,
} from '../../types/vidforge';

interface ModelSettingsModalProps {
  open: boolean;
  settings: FlowDefaultSettings;
  imageProviders: ImageProviderMeta[];
  videoProviders: ProviderMeta[];
  isSaving: boolean;
  onClose: () => void;
  onSave: (patch: Partial<FlowDefaultSettings>) => void;
}

const ASPECT_OPTIONS: AspectRatio[] = ['16:9', '9:16', '1:1'];
const IMAGE_COUNTS = [1, 2, 3, 4];
const VIDEO_DURATIONS = [5, 8, 10, 15];

export function ModelSettingsModal({
  open,
  settings,
  imageProviders,
  videoProviders,
  isSaving,
  onClose,
  onSave,
}: ModelSettingsModalProps) {
  const [imgProviderId, setImgProviderId] = useState(settings.image_provider_id);
  const [imgRatio, setImgRatio] = useState<AspectRatio>(settings.image_aspect_ratio);
  const [imgCount, setImgCount] = useState(settings.image_count);
  const [bestOfN, setBestOfN] = useState(Boolean(settings.best_of_n));

  const [vidProviderId, setVidProviderId] = useState(settings.video_provider_id);
  const [vidRatio, setVidRatio] = useState<AspectRatio>(settings.video_aspect_ratio);
  const [vidDuration, setVidDuration] = useState(settings.video_duration_sec);
  const [vidCount, setVidCount] = useState(settings.video_count);

  useEffect(() => {
    if (open) {
      setImgProviderId(settings.image_provider_id);
      setImgRatio(settings.image_aspect_ratio);
      setImgCount(settings.image_count);
      setBestOfN(Boolean(settings.best_of_n));
      setVidProviderId(settings.video_provider_id);
      setVidRatio(settings.video_aspect_ratio);
      setVidDuration(settings.video_duration_sec);
      setVidCount(settings.video_count);
    }
  }, [open, settings]);

  if (!open) return null;

  return (
    <div
      onClick={onClose}
      className="fixed inset-0 z-50 bg-[#0F172A]/30 backdrop-blur-[4px] flex items-center justify-center p-4"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-[520px] rounded-[24px] bg-white border border-black/[0.08] shadow-[0_24px_70px_rgba(15,23,42,0.16)] p-5 space-y-4"
      >
        <div className="flex items-center justify-between">
          <h2 className="text-[15px] font-semibold text-[#1D1D1F]">生成设置</h2>
          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-full hover:bg-black/[0.05] flex items-center justify-center text-[#6E6E73] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* 图片生成设置 */}
        <div className="rounded-2xl bg-[#FAFAFD] border border-black/[0.06] p-4 space-y-3.5">
          <div className="flex items-center gap-2 text-[13px] font-semibold text-[#1D1D1F]">
            <ImageIcon className="w-4 h-4 text-[#F97316]" />
            <span>图片生成</span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
            {imageProviders.map((p) => {
              const active = imgProviderId === p.id;
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setImgProviderId(p.id)}
                  className={`h-10 px-3 rounded-xl border text-[12px] font-medium truncate transition-all cursor-pointer ${
                    active
                      ? 'bg-[#FFF4ED] border-[#F97316] text-[#EA580C]'
                      : 'bg-white border-black/[0.08] text-[#1D1D1F] hover:border-black/20'
                  }`}
                >
                  {p.name}
                </button>
              );
            })}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <div className="text-[11px] font-medium text-[#8E8E93]">画幅</div>
              <div className="grid grid-cols-3 gap-1.5">
                {ASPECT_OPTIONS.map((r) => (
                  <button
                    key={r}
                    type="button"
                    onClick={() => setImgRatio(r)}
                    className={`h-8 rounded-lg text-[12px] font-medium border cursor-pointer ${
                      imgRatio === r
                        ? 'bg-[#1D1D1F] border-[#1D1D1F] text-white'
                        : 'bg-white border-black/[0.08] text-[#4B5563]'
                    }`}
                  >
                    {r}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-1.5">
              <div className="text-[11px] font-medium text-[#8E8E93]">输出张数</div>
              <div className="grid grid-cols-4 gap-1.5">
                {IMAGE_COUNTS.map((cnt) => (
                  <button
                    key={cnt}
                    type="button"
                    onClick={() => setImgCount(cnt)}
                    className={`h-8 rounded-lg text-[12px] font-medium border cursor-pointer ${
                      imgCount === cnt
                        ? 'bg-[#1D1D1F] border-[#1D1D1F] text-white'
                        : 'bg-white border-black/[0.08] text-[#4B5563]'
                    }`}
                  >
                    {cnt}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <label className="flex items-center justify-between px-3 py-2 rounded-xl bg-white border border-black/[0.07] text-[12px] cursor-pointer">
            <span className="font-medium text-[#1D1D1F]">智能选优</span>
            <input
              type="checkbox"
              checked={bestOfN}
              onChange={(e) => setBestOfN(e.target.checked)}
              className="accent-[#F97316]"
            />
          </label>
        </div>

        {/* 视频生成设置 */}
        <div className="rounded-2xl bg-[#FAFAFD] border border-black/[0.06] p-4 space-y-3.5">
          <div className="flex items-center gap-2 text-[13px] font-semibold text-[#1D1D1F]">
            <Film className="w-4 h-4 text-[#F97316]" />
            <span>视频生成</span>
          </div>

          <div className="grid grid-cols-2 gap-2">
            {videoProviders.map((p) => {
              const active = vidProviderId === p.id;
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setVidProviderId(p.id)}
                  className={`h-10 px-3 rounded-xl border text-[12px] font-medium truncate transition-all cursor-pointer ${
                    active
                      ? 'bg-[#FFF4ED] border-[#F97316] text-[#EA580C]'
                      : 'bg-white border-black/[0.08] text-[#1D1D1F] hover:border-black/20'
                  }`}
                >
                  {p.name}
                </button>
              );
            })}
          </div>

          <div className="grid grid-cols-3 gap-2.5">
            <div className="space-y-1.5">
              <div className="text-[11px] font-medium text-[#8E8E93]">画幅</div>
              <select
                value={vidRatio}
                onChange={(e) => setVidRatio(e.target.value as AspectRatio)}
                className="w-full h-8 px-2.5 rounded-lg bg-white border border-black/[0.08] text-[12px] outline-none"
              >
                {ASPECT_OPTIONS.map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <div className="text-[11px] font-medium text-[#8E8E93]">时长</div>
              <select
                value={vidDuration}
                onChange={(e) => setVidDuration(Number(e.target.value))}
                className="w-full h-8 px-2.5 rounded-lg bg-white border border-black/[0.08] text-[12px] outline-none"
              >
                {VIDEO_DURATIONS.map((sec) => (
                  <option key={sec} value={sec}>
                    {sec} 秒
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <div className="text-[11px] font-medium text-[#8E8E93]">输出数量</div>
              <select
                value={vidCount}
                onChange={(e) => setVidCount(Number(e.target.value))}
                className="w-full h-8 px-2.5 rounded-lg bg-white border border-black/[0.08] text-[12px] outline-none"
              >
                <option value={1}>1 个</option>
                <option value={2}>2 个</option>
              </select>
            </div>
          </div>
        </div>

        <div className="flex items-center justify-end gap-2 pt-1">
          <button
            type="button"
            onClick={onClose}
            className="h-9 px-4 rounded-full bg-[#F6F5FC] hover:bg-black/[0.06] text-[12px] font-medium text-[#4B5563] cursor-pointer"
          >
            取消
          </button>
          <button
            type="button"
            disabled={isSaving}
            onClick={() =>
              onSave({
                image_provider_id: imgProviderId,
                image_aspect_ratio: imgRatio,
                image_count: imgCount,
                best_of_n: bestOfN,
                video_provider_id: vidProviderId,
                video_aspect_ratio: vidRatio,
                video_duration_sec: vidDuration,
                video_count: vidCount,
              })
            }
            className="h-9 px-5 rounded-full bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
          >
            <Save className="w-3.5 h-3.5" />
            <span>{isSaving ? '保存中' : '保存'}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
