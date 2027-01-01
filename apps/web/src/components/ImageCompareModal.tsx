import { MoveHorizontal, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

interface ImageCompareModalProps {
  open: boolean;
  beforeUrl: string;
  afterUrl: string;
  beforeLabel?: string;
  afterLabel?: string;
  title?: string;
  onClose: () => void;
}

export function ImageCompareModal({
  open,
  beforeUrl,
  afterUrl,
  beforeLabel = '原图',
  afterLabel = '生成结果',
  title = '双图细节对比',
  onClose,
}: ImageCompareModalProps) {
  const [percent, setPercent] = useState(50);
  const draggingRef = useRef(false);
  const stageRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return;
    setPercent(50);
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const updateFromClientX = (clientX: number) => {
    const rect = stageRef.current?.getBoundingClientRect();
    if (!rect || rect.width <= 0) return;
    const ratio = ((clientX - rect.left) / rect.width) * 100;
    setPercent(Math.max(4, Math.min(96, ratio)));
  };

  return (
    <div
      onClick={onClose}
      className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4 md:p-8"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-[920px] rounded-[24px] bg-white border border-black/[0.08] overflow-hidden shadow-2xl"
      >
        <div className="h-13 px-5 border-b border-black/[0.06] flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span className="text-[14px] font-semibold text-[#1D1D1F]">{title}</span>
            <span className="text-[11px] px-2 py-0.5 rounded-full bg-[#FFF4ED] text-[#EA580C] font-medium tabular-nums">
              {Math.round(percent)}%
            </span>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-full hover:bg-[#F6F5FC] text-[#6B7280] hover:text-[#1D1D1F] flex items-center justify-center cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-4 bg-[#121316]">
          <div
            ref={stageRef}
            onPointerDown={(e) => {
              draggingRef.current = true;
              e.currentTarget.setPointerCapture(e.pointerId);
              updateFromClientX(e.clientX);
            }}
            onPointerMove={(e) => {
              if (!draggingRef.current) return;
              updateFromClientX(e.clientX);
            }}
            onPointerUp={() => {
              draggingRef.current = false;
            }}
            className="relative w-full aspect-[16/10] max-h-[68vh] rounded-2xl overflow-hidden select-none cursor-ew-resize bg-[#1A1B20]"
          >
            {/* 底层：生成后图 */}
            <img
              src={afterUrl}
              alt={afterLabel}
              draggable={false}
              className="absolute inset-0 w-full h-full object-contain pointer-events-none"
            />

            {/* 顶层裁剪：原图 */}
            <div
              style={{ clipPath: `inset(0 ${100 - percent}% 0 0)` }}
              className="absolute inset-0"
            >
              <img
                src={beforeUrl}
                alt={beforeLabel}
                draggable={false}
                className="w-full h-full object-contain pointer-events-none"
              />
            </div>

            {/* 竖向分割线与拖拽圆钮 */}
            <div
              style={{ left: `${percent}%` }}
              className="absolute inset-y-0 -translate-x-1/2 w-[2px] bg-white shadow-[0_0_12px_rgba(0,0,0,0.45)] pointer-events-none"
            >
              <div className="absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-9 h-9 rounded-full bg-white text-[#1D1D1F] shadow-lg flex items-center justify-center border border-black/10">
                <MoveHorizontal className="w-4 h-4 text-[#F97316]" />
              </div>
            </div>

            <span className="absolute top-3 left-3 px-2.5 py-1 rounded-full bg-black/65 backdrop-blur-sm text-[11px] font-medium text-white pointer-events-none">
              {beforeLabel}
            </span>
            <span className="absolute top-3 right-3 px-2.5 py-1 rounded-full bg-[#F97316]/90 backdrop-blur-sm text-[11px] font-medium text-white pointer-events-none">
              {afterLabel}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
