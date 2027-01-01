import { Clapperboard, FolderKanban, MessageSquare, Play, Search } from 'lucide-react';

import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { NavPage } from '../types/vidforge';

interface SidebarProps {
  assetCount: number;
  serviceOnline: boolean;
  onOpenCommandPalette?: () => void;
}

const NAV_ITEMS: { id: NavPage; label: string; icon: typeof Clapperboard }[] = [
  { id: 'flow', label: '对话创作', icon: MessageSquare },
  { id: 'studio', label: '创作工坊', icon: Clapperboard },
  { id: 'assets', label: '资产库', icon: FolderKanban },
];

export function Sidebar({ assetCount, serviceOnline, onOpenCommandPalette }: SidebarProps) {
  const { activePage, setActivePage } = useWorkspaceStore();

  return (
    <aside className="hidden md:flex flex-col w-[192px] shrink-0 bg-white border-r border-black/[0.06] select-none">
      <div className="h-[52px] px-4 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-[9px] bg-[#1D1D1F] flex items-center justify-center shadow-xs">
            <Play className="w-3.5 h-3.5 text-[#F97316] fill-[#F97316]" />
          </div>
          <span className="font-semibold text-[15px] tracking-[-0.02em] text-[#1D1D1F]">
            vidforge
          </span>
        </div>
        <span
          title={serviceOnline ? '在线' : '连接中'}
          className={`w-2 h-2 rounded-full ${serviceOnline ? 'bg-emerald-500' : 'bg-amber-400'}`}
        />
      </div>

      <div className="px-2.5 pt-2">
        <button
          type="button"
          onClick={onOpenCommandPalette}
          className="w-full h-8 px-2.5 rounded-xl bg-[#F6F5FC] hover:bg-black/[0.06] border border-black/[0.05] text-[12px] text-[#6B7280] flex items-center justify-between cursor-pointer"
        >
          <span className="inline-flex items-center gap-1.5">
            <Search className="w-3.5 h-3.5 text-[#8E8E93]" />
            <span>快捷跳转</span>
          </span>
          <span className="text-[10px] px-1.5 py-0.5 rounded bg-white border border-black/[0.07] text-[#8E8E93] font-medium">
            ⌘K
          </span>
        </button>
      </div>

      <nav className="flex-1 px-2.5 pt-2.5 space-y-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activePage === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setActivePage(item.id)}
              className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-[13px] font-medium transition-colors cursor-pointer ${
                isActive
                  ? 'bg-[#FFF4ED] text-[#EA580C]'
                  : 'text-[#52525B] hover:bg-black/[0.035] hover:text-[#1D1D1F]'
              }`}
            >
              <Icon className="w-4 h-4 shrink-0" strokeWidth={1.9} />
              <span>{item.label}</span>
              {item.id === 'assets' && assetCount > 0 && (
                <span className="ml-auto text-[11px] text-[#8E8E93] tabular-nums">
                  {assetCount}
                </span>
              )}
            </button>
          );
        })}
      </nav>
    </aside>
  );
}
