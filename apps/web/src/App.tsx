import { useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';

import { api } from './api/client';
import { CommandPalette } from './components/CommandPalette';
import { ErrorBoundary } from './components/ErrorBoundary';
import { Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { AssetsPage } from './pages/AssetsPage';
import { BrandKitsPage } from './pages/BrandKitsPage';
import { CanvasStudioPage } from './pages/CanvasStudioPage';
import { CarouselStudioPage } from './pages/CarouselStudioPage';
import { ClonePage } from './pages/ClonePage';
import { FlowPage } from './pages/FlowPage';
import { ImageStudioPage } from './pages/ImageStudioPage';
import { OutputsPage } from './pages/OutputsPage';
import { StudioPage } from './pages/StudioPage';
import { useWorkspaceStore } from './store/useWorkspaceStore';

export default function App() {
  const { activePage, studioTab, assetsTab, activeProjectId, toastMessage } = useWorkspaceStore();
  const [paletteOpen, setPaletteOpen] = useState(false);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const templatesQuery = useQuery({ queryKey: ['templates'], queryFn: api.listTemplates });
  const providersQuery = useQuery({ queryKey: ['providers'], queryFn: api.listProviders });
  const imageProvidersQuery = useQuery({
    queryKey: ['image-providers'],
    queryFn: api.listImageProviders,
  });
  const voicesQuery = useQuery({ queryKey: ['voices'], queryFn: api.listVoices });
  const dictQuery = useQuery({ queryKey: ['dictionaries'], queryFn: api.getDictionaries });
  const assetsQuery = useQuery({ queryKey: ['assets'], queryFn: () => api.listAssets() });
  const brandKitsQuery = useQuery({ queryKey: ['brand-kits'], queryFn: api.listBrandKits });
  const canvasBoardsQuery = useQuery({
    queryKey: ['canvas-boards'],
    queryFn: api.listCanvasBoards,
  });
  const recipesQuery = useQuery({ queryKey: ['recipes'], queryFn: api.listRecipes });
  const projectsQuery = useQuery({
    queryKey: ['projects'],
    queryFn: api.listProjects,
    refetchInterval: (query) => {
      const list = query.state.data ?? [];
      const hasRunning = list.some(
        (p) => p.status === 'keyframes_generating' || p.status === 'generating'
      );
      return hasRunning ? 1500 : false;
    },
  });

  const templates = templatesQuery.data ?? [];
  const providers = providersQuery.data ?? [];
  const imageProviders = imageProvidersQuery.data ?? [];
  const voices = voicesQuery.data ?? [];
  const dictionaries = dictQuery.data ?? { asset_categories: [], languages: ['中文', 'English'] };
  const assets = assetsQuery.data ?? [];
  const brandKits = brandKitsQuery.data ?? [];
  const canvasBoards = canvasBoardsQuery.data ?? [];
  const recipes = recipesQuery.data ?? [];
  const projects = projectsQuery.data ?? [];
  const inProjectWorkspace = activePage === 'studio' && Boolean(activeProjectId);

  return (
    <ErrorBoundary>
    <div className="flex min-h-screen w-full bg-[#F6F5FC] text-[#1D1D1F]">
      <Sidebar
        assetCount={assets.length}
        serviceOnline={!templatesQuery.isError}
        onOpenCommandPalette={() => setPaletteOpen(true)}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <TopBar />

        <main
          className={
            activePage === 'flow'
              ? 'flex-1 w-full min-w-0'
              : `flex-1 w-full mx-auto px-4 md:px-6 py-5 ${
                  inProjectWorkspace || studioTab === 'canvas' ? 'max-w-[1280px]' : 'max-w-[1060px]'
                }`
          }
        >
          {activePage === 'flow' && (
            <FlowPage
              assets={assets}
              providers={providers}
              imageProviders={imageProviders}
              voices={voices}
              brandKits={brandKits}
            />
          )}

          {activePage === 'studio' &&
            (inProjectWorkspace || studioTab === 'video' ? (
              <StudioPage
                templates={templates}
                providers={providers}
                imageProviders={imageProviders}
                languages={dictionaries.languages}
                assets={assets}
                projects={projects}
                voices={voices}
              />
            ) : studioTab === 'image' ? (
              <ImageStudioPage
                assets={assets}
                imageProviders={imageProviders}
                brandKits={brandKits}
              />
            ) : studioTab === 'carousel' ? (
              <CarouselStudioPage
                assets={assets}
                imageProviders={imageProviders}
                languages={dictionaries.languages}
              />
            ) : studioTab === 'canvas' ? (
              <CanvasStudioPage assets={assets} imageProviders={imageProviders} />
            ) : (
              <ClonePage recipes={recipes} assets={assets} projects={projects} />
            ))}

          {activePage === 'assets' &&
            (assetsTab === 'media' ? (
              <AssetsPage assets={assets} categories={dictionaries.asset_categories} />
            ) : assetsTab === 'kits' ? (
              <BrandKitsPage kits={brandKits} assets={assets} />
            ) : (
              <OutputsPage projects={projects} />
            ))}
        </main>
      </div>

      <CommandPalette
        open={paletteOpen}
        projects={projects}
        brandKits={brandKits}
        canvasBoards={canvasBoards}
        onClose={() => setPaletteOpen(false)}
      />

      {toastMessage && (
        <div className="fixed bottom-5 right-5 z-50 px-4 py-2.5 rounded-2xl bg-[#1D1D1F] text-white text-[12px] font-medium shadow-xl">
          {toastMessage}
        </div>
      )}
    </div>
    </ErrorBoundary>
  );
}
