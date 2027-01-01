import {
  Clapperboard,
  CornerDownLeft,
  Film,
  FolderKanban,
  Image as ImageIcon,
  Layers,
  LayoutGrid,
  MessageSquare,
  Palette,
  Search,
  Sparkles,
  Wand2,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';

import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { BrandKitItem, CanvasBoardItem, VideoProject } from '../types/vidforge';

interface CommandPaletteProps {
  open: boolean;
  projects: VideoProject[];
  brandKits: BrandKitItem[];
  canvasBoards: CanvasBoardItem[];
  onClose: () => void;
}

interface PaletteEntry {
  id: string;
  group: string;
  label: string;
  hint: string;
  icon: typeof Clapperboard;
  run: () => void;
}

export function CommandPalette({
  open,
  projects,
  brandKits,
  canvasBoards,
  onClose,
}: CommandPaletteProps) {
  const { setActivePage, setStudioTab, setAssetsTab, setActiveProjectId } = useWorkspaceStore();
  const [query, setQuery] = useState('');
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const entries = useMemo<PaletteEntry[]>(() => {
    const base: PaletteEntry[] = [
      {
        id: 'nav-flow',
        group: '工作台导航',
        label: '对话创作',
        hint: '智能体交互',
        icon: MessageSquare,
        run: () => {
          setActivePage('flow');
          onClose();
        },
      },
      {
        id: 'nav-video',
        group: '工作台导航',
        label: '视频工坊',
        hint: '四步制片台',
        icon: Clapperboard,
        run: () => {
          setActiveProjectId(null);
          setActivePage('studio');
          setStudioTab('video');
          onClose();
        },
      },
      {
        id: 'nav-image',
        group: '工作台导航',
        label: '图片工坊',
        hint: '商业出图',
        icon: ImageIcon,
        run: () => {
          setActiveProjectId(null);
          setActivePage('studio');
          setStudioTab('image');
          onClose();
        },
      },
      {
        id: 'nav-carousel',
        group: '工作台导航',
        label: '图文工坊',
        hint: '多页轮播',
        icon: LayoutGrid,
        run: () => {
          setActiveProjectId(null);
          setActivePage('studio');
          setStudioTab('carousel');
          onClose();
        },
      },
      {
        id: 'nav-canvas',
        group: '工作台导航',
        label: '灵感画布',
        hint: '节点衍生编排',
        icon: Layers,
        run: () => {
          setActiveProjectId(null);
          setActivePage('studio');
          setStudioTab('canvas');
          onClose();
        },
      },
      {
        id: 'nav-clone',
        group: '工作台导航',
        label: '爆款复刻',
        hint: '参考结构拆解',
        icon: Wand2,
        run: () => {
          setActiveProjectId(null);
          setActivePage('studio');
          setStudioTab('clone');
          onClose();
        },
      },
      {
        id: 'nav-media',
        group: '资产管理',
        label: '媒体资产库',
        hint: '按项目归档',
        icon: FolderKanban,
        run: () => {
          setActivePage('assets');
          setAssetsTab('media');
          onClose();
        },
      },
      {
        id: 'nav-kits',
        group: '资产管理',
        label: '主体定妆风格卡',
        hint: '视觉锚点与卖点',
        icon: Palette,
        run: () => {
          setActivePage('assets');
          setAssetsTab('kits');
          onClose();
        },
      },
      {
        id: 'nav-outputs',
        group: '资产管理',
        label: '成片交付中心',
        hint: 'ZIP 打包与四平台文案',
        icon: Film,
        run: () => {
          setActivePage('assets');
          setAssetsTab('outputs');
          onClose();
        },
      },
    ];

    const projectEntries: PaletteEntry[] = projects.slice(0, 8).map((p) => ({
      id: `proj-${p.id}`,
      group: '制片项目',
      label: p.title,
      hint: `${p.aspect_ratio} · ${p.language}`,
      icon: Film,
      run: () => {
        setActiveProjectId(p.id);
        setActivePage('studio');
        setStudioTab('video');
        onClose();
      },
    }));

    const kitEntries: PaletteEntry[] = brandKits.slice(0, 6).map((k) => ({
      id: `kit-${k.id}`,
      group: '定妆风格卡',
      label: k.name,
      hint: k.default_aspect_ratio,
      icon: Sparkles,
      run: () => {
        setActivePage('assets');
        setAssetsTab('kits');
        onClose();
      },
    }));

    const boardEntries: PaletteEntry[] = canvasBoards.slice(0, 6).map((b) => ({
      id: `board-${b.id}`,
      group: '灵感画布',
      label: b.title,
      hint: `${b.nodes.length} 个节点`,
      icon: Layers,
      run: () => {
        setActiveProjectId(null);
        setActivePage('studio');
        setStudioTab('canvas');
        onClose();
      },
    }));

    return [...base, ...projectEntries, ...kitEntries, ...boardEntries];
  }, [
    projects,
    brandKits,
    canvasBoards,
    setActivePage,
    setStudioTab,
    setAssetsTab,
    setActiveProjectId,
    onClose,
  ]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return entries.slice(0, 12);
    return entries.filter(
      (item) =>
        item.label.toLowerCase().includes(q) ||
        item.hint.toLowerCase().includes(q) ||
        item.group.toLowerCase().includes(q)
    );
  }, [entries, query]);

  useEffect(() => {
    if (!open) return;
    setQuery('');
    setActiveIndex(0);
    setTimeout(() => inputRef.current?.focus(), 20);
  }, [open]);

  useEffect(() => {
    setActiveIndex(0);
  }, [query]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        setActiveIndex((idx) => (filtered.length > 0 ? (idx + 1) % filtered.length : 0));
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setActiveIndex((idx) =>
          filtered.length > 0 ? (idx - 1 + filtered.length) % filtered.length : 0
        );
      } else if (e.key === 'Enter' && filtered[activeIndex]) {
        e.preventDefault();
        filtered[activeIndex].run();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, filtered, activeIndex, onClose]);

  if (!open) return null;

  return (
    <div
      onClick={onClose}
      className="fixed inset-0 z-50 bg-black/45 backdrop-blur-[2px] flex items-start justify-center pt-[14vh] px-4"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-[560px] rounded-[22px] bg-white border border-black/[0.08] shadow-2xl overflow-hidden"
      >
        <div className="px-4 h-13 border-b border-black/[0.06] flex items-center gap-2.5">
          <Search className="w-4 h-4 text-[#F97316] shrink-0" />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="快速跳转工坊、制片项目、定妆卡或灵感画布"
            className="flex-1 bg-transparent text-[13px] text-[#1D1D1F] placeholder:text-[#9CA3AF] outline-none"
          />
          <span className="text-[10px] px-2 py-0.5 rounded-md bg-[#F6F5FC] text-[#8E8E93] font-medium">
            ESC
          </span>
        </div>

        <div className="max-h-[360px] overflow-y-auto p-2 space-y-0.5">
          {filtered.map((item, idx) => {
            const Icon = item.icon;
            const active = idx === activeIndex;
            return (
              <button
                key={item.id}
                type="button"
                onMouseEnter={() => setActiveIndex(idx)}
                onClick={item.run}
                className={`w-full px-3 py-2.5 rounded-xl flex items-center justify-between gap-3 text-left transition-colors cursor-pointer ${
                  active ? 'bg-[#FFF4ED] text-[#EA580C]' : 'text-[#1D1D1F] hover:bg-[#F6F5FC]'
                }`}
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <span
                    className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 ${
                      active ? 'bg-white text-[#EA580C]' : 'bg-[#F6F5FC] text-[#6B7280]'
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                  </span>
                  <div className="min-w-0">
                    <div className="text-[13px] font-medium truncate">{item.label}</div>
                    <div className="text-[11px] opacity-65 truncate">{item.group}</div>
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0 text-[11px] opacity-70">
                  <span>{item.hint}</span>
                  {active && <CornerDownLeft className="w-3.5 h-3.5" />}
                </div>
              </button>
            );
          })}

          {filtered.length === 0 && (
            <div className="py-10 text-center text-[12px] text-[#9CA3AF]">无匹配结果</div>
          )}
        </div>
      </div>
    </div>
  );
}
