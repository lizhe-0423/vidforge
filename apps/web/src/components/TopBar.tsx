import { ChevronRight } from 'lucide-react';

import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { NavPage } from '../types/vidforge';

const PAGE_LABELS: Record<NavPage, string> = {
  studio: '视频工坊',
  clone: '爆款复刻',
  assets: '素材库',
  outputs: '成片库',
};

export function TopBar() {
  const { activePage, setActivePage } = useWorkspaceStore();

  return (
    <header className="sticky top-0 z-20 h-[52px] px-4 md:px-6 flex items-center justify-between bg-[#F6F5FC]/85 backdrop-blur-md border-b border-black/[0.05]">
      <div className="flex items-center gap-1.5 text-[13px]">
        <select
          value={activePage}
          onChange={(e) => setActivePage(e.target.value as NavPage)}
          className="md:hidden bg-white border border-black/[0.08] rounded-lg px-2 py-1 text-[12px] font-medium text-[#1D1D1F]"
        >
          <option value="studio">视频工坊</option>
          <option value="clone">爆款复刻</option>
          <option value="assets">素材库</option>
          <option value="outputs">成片库</option>
        </select>

        <span className="hidden md:inline text-[#8E8E93]">vidforge</span>
        <ChevronRight className="hidden md:inline w-3.5 h-3.5 text-[#C7C7CC]" />
        <span className="font-semibold text-[#1D1D1F]">{PAGE_LABELS[activePage]}</span>
      </div>
    </header>
  );
}
