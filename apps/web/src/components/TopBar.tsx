import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { NavPage, StudioSubTab } from '../types/vidforge';

const STUDIO_TABS: { id: StudioSubTab; label: string }[] = [
  { id: 'video', label: '视频生成' },
  { id: 'image', label: '图片生成' },
  { id: 'carousel', label: '图文创作' },
  { id: 'canvas', label: '灵感画布' },
  { id: 'clone', label: '爆款复刻' },
];

export function TopBar() {
  const {
    activePage,
    studioTab,
    assetsTab,
    activeProjectId,
    setActivePage,
    setStudioTab,
    setAssetsTab,
  } = useWorkspaceStore();

  const showStudioTabs = activePage === 'studio' && !activeProjectId;
  const showAssetsTabs = activePage === 'assets';

  if (!showStudioTabs && !showAssetsTabs) {
    return (
      <header className="md:hidden sticky top-0 z-20 h-[48px] px-4 flex items-center justify-between bg-[#F6F5FC]/90 backdrop-blur-md border-b border-black/[0.05]">
        <span className="font-semibold text-[14px] text-[#1D1D1F]">vidforge</span>
        <select
          value={activePage}
          onChange={(e) => setActivePage(e.target.value as NavPage)}
          className="bg-white border border-black/[0.08] rounded-lg px-2.5 py-1 text-[12px] font-medium text-[#1D1D1F]"
        >
          <option value="flow">对话创作</option>
          <option value="studio">创作工坊</option>
          <option value="assets">资产库</option>
        </select>
      </header>
    );
  }

  return (
    <header className="sticky top-0 z-20 h-[52px] px-4 md:px-6 flex items-center justify-between bg-[#F6F5FC]/85 backdrop-blur-md border-b border-black/[0.05]">
      <div className="flex items-center gap-3 overflow-x-auto no-scrollbar">
        <select
          value={activePage}
          onChange={(e) => setActivePage(e.target.value as NavPage)}
          className="md:hidden bg-white border border-black/[0.08] rounded-lg px-2 py-1 text-[12px] font-medium text-[#1D1D1F] shrink-0"
        >
          <option value="flow">对话创作</option>
          <option value="studio">创作工坊</option>
          <option value="assets">资产库</option>
        </select>

        {showStudioTabs && (
          <div className="inline-flex p-0.5 rounded-full bg-white border border-black/[0.06] shadow-[0_1px_3px_rgba(0,0,0,0.03)] shrink-0">
            {STUDIO_TABS.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setStudioTab(item.id)}
                className={`px-4 py-1 rounded-full text-[12px] font-medium transition-colors cursor-pointer ${
                  studioTab === item.id
                    ? 'bg-[#1D1D1F] text-white'
                    : 'text-[#6B7280] hover:text-[#1D1D1F]'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        )}

        {showAssetsTabs && (
          <div className="inline-flex p-0.5 rounded-full bg-white border border-black/[0.06] shadow-[0_1px_3px_rgba(0,0,0,0.03)] shrink-0">
            <button
              type="button"
              onClick={() => setAssetsTab('media')}
              className={`px-4 py-1 rounded-full text-[12px] font-medium transition-colors cursor-pointer ${
                assetsTab === 'media'
                  ? 'bg-[#1D1D1F] text-white'
                  : 'text-[#6B7280] hover:text-[#1D1D1F]'
              }`}
            >
              媒体素材
            </button>
            <button
              type="button"
              onClick={() => setAssetsTab('kits')}
              className={`px-4 py-1 rounded-full text-[12px] font-medium transition-colors cursor-pointer ${
                assetsTab === 'kits'
                  ? 'bg-[#1D1D1F] text-white'
                  : 'text-[#6B7280] hover:text-[#1D1D1F]'
              }`}
            >
              定妆风格
            </button>
            <button
              type="button"
              onClick={() => setAssetsTab('outputs')}
              className={`px-4 py-1 rounded-full text-[12px] font-medium transition-colors cursor-pointer ${
                assetsTab === 'outputs'
                  ? 'bg-[#1D1D1F] text-white'
                  : 'text-[#6B7280] hover:text-[#1D1D1F]'
              }`}
            >
              成片交付
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
