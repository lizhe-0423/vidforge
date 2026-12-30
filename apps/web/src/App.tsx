import { useQuery } from '@tanstack/react-query';

import { api } from './api/client';
import { Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { AssetsPage } from './pages/AssetsPage';
import { ClonePage } from './pages/ClonePage';
import { OutputsPage } from './pages/OutputsPage';
import { StudioPage } from './pages/StudioPage';
import { useWorkspaceStore } from './store/useWorkspaceStore';

export default function App() {
  const { activePage, activeProjectId, toastMessage } = useWorkspaceStore();

  const templatesQuery = useQuery({ queryKey: ['templates'], queryFn: api.listTemplates });
  const providersQuery = useQuery({ queryKey: ['providers'], queryFn: api.listProviders });
  const voicesQuery = useQuery({ queryKey: ['voices'], queryFn: api.listVoices });
  const dictQuery = useQuery({ queryKey: ['dictionaries'], queryFn: api.getDictionaries });
  const assetsQuery = useQuery({ queryKey: ['assets'], queryFn: api.listAssets });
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
  const voices = voicesQuery.data ?? [];
  const dictionaries = dictQuery.data ?? { asset_categories: [], languages: ['中文', 'English'] };
  const assets = assetsQuery.data ?? [];
  const recipes = recipesQuery.data ?? [];
  const projects = projectsQuery.data ?? [];
  const inWorkspace = activePage === 'studio' && Boolean(activeProjectId);

  return (
    <div className="flex min-h-screen w-full bg-[#F6F5FC] text-[#1D1D1F]">
      <Sidebar projectCount={projects.length} serviceOnline={!templatesQuery.isError} />

      <div className="flex-1 flex flex-col min-w-0">
        <TopBar />

        <main
          className={`flex-1 w-full mx-auto px-4 md:px-6 py-5 ${
            inWorkspace ? 'max-w-[1260px]' : 'max-w-[1060px]'
          }`}
        >
          {activePage === 'studio' && (
            <StudioPage
              templates={templates}
              providers={providers}
              languages={dictionaries.languages}
              assets={assets}
              projects={projects}
              voices={voices}
            />
          )}
          {activePage === 'clone' && (
            <ClonePage recipes={recipes} assets={assets} projects={projects} />
          )}
          {activePage === 'assets' && (
            <AssetsPage assets={assets} categories={dictionaries.asset_categories} />
          )}
          {activePage === 'outputs' && <OutputsPage projects={projects} />}
        </main>
      </div>

      {toastMessage && (
        <div className="fixed bottom-5 right-5 z-50 px-4 py-2.5 rounded-2xl bg-[#1D1D1F] text-white text-[12px] font-medium shadow-xl">
          {toastMessage}
        </div>
      )}
    </div>
  );
}
