import { Clapperboard, Film, FolderKanban, Play, Sparkles } from 'lucide-react';

import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { NavPage } from '../types/vidforge';

interface SidebarProps {
  projectCount: number;
  serviceOnline: boolean;
}

const PRIMARY_ITEMS: { id: NavPage; label: string; icon: typeof Clapperboard }[] = [
  { id: 'studio', label: '视频工坊', icon: Clapperboard },
  { id: 'clone', label: '爆款复刻', icon: Sparkles },
];

const DELIVERY_ITEMS: { id: NavPage; label: string; icon: typeof FolderKanban }[] = [
  { id: 'assets', label: '素材库', icon: FolderKanban },
  { id: 'outputs', label: '成片库', icon: Film },
];

export function Sidebar({ projectCount, serviceOnline }: SidebarProps) {
  const { activePage, setActivePage } = useWorkspaceStore();

  const renderItem = (item: { id: NavPage; label: string; icon: typeof Clapperboard }) => {
    const Icon = item.icon;
    const isActive = activePage === item.id;
    return (
      <button
        key={item.id}
        type="button"
        onClick={() => setActivePage(item.id)}
        className={`w-full flex items-center gap-2.5 px-2.5 py-2 rounded-[10px] text-[13px] font-medium transition-colors cursor-pointer ${
          isActive
            ? 'bg-[#FFF4ED] text-[#EA580C]'
            : 'text-[#4B5563] hover:bg-black/[0.035] hover:text-[#1D1D1F]'
        }`}
      >
        <Icon className="w-4 h-4 shrink-0" strokeWidth={1.9} />
        <span>{item.label}</span>
        {item.id === 'outputs' && projectCount > 0 && (
          <span className="ml-auto text-[11px] px-1.5 py-0.5 rounded-full bg-black/[0.05] text-[#52525B] tabular-nums">
            {projectCount}
          </span>
        )}
      </button>
    );
  };

  return (
    <aside className="hidden md:flex flex-col w-[208px] shrink-0 bg-white border-r border-black/[0.06] select-none">
      <div className="h-[52px] px-4 flex items-center justify-between border-b border-black/[0.05]">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-[9px] bg-[#1D1D1F] flex items-center justify-center shadow-xs">
            <Play className="w-3.5 h-3.5 text-[#F97316] fill-[#F97316]" />
          </div>
          <span className="font-semibold text-[15px] tracking-[-0.02em] text-[#1D1D1F]">
            vidforge
          </span>
        </div>
        <span className="text-[11px] font-medium px-1.5 py-0.5 rounded-md bg-[#FFF4ED] text-[#EA580C]">
          Studio
        </span>
      </div>

      <div className="flex-1 px-3 py-4 space-y-5 overflow-y-auto">
        <div>
          <div className="px-2.5 mb-2 text-[11px] font-medium text-[#8E8E93] tracking-wide">
            创作中心
          </div>
          <nav className="space-y-1">{PRIMARY_ITEMS.map(renderItem)}</nav>
        </div>

        <div>
          <div className="px-2.5 mb-2 text-[11px] font-medium text-[#8E8E93] tracking-wide">
            资产管理
          </div>
          <nav className="space-y-1">{DELIVERY_ITEMS.map(renderItem)}</nav>
        </div>
      </div>

      <div className="p-3 border-t border-black/[0.05]">
        <div className="rounded-[12px] bg-[#F8F8FB] border border-black/[0.05] px-3 py-2.5 flex items-center justify-between text-[12px]">
          <span className="font-medium text-[#4B5563]">创作服务</span>
          <span
            className={`inline-flex items-center gap-1.5 text-[11px] font-medium ${
              serviceOnline ? 'text-emerald-600' : 'text-amber-600'
            }`}
          >
            <span
              className={`w-1.5 h-1.5 rounded-full ${
                serviceOnline ? 'bg-emerald-500' : 'bg-amber-500'
              }`}
            />
            {serviceOnline ? '在线' : '连接中'}
          </span>
        </div>
      </div>
    </aside>
  );
}
