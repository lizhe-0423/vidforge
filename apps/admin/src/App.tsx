import { useQuery } from '@tanstack/react-query';
import {
  ChevronRight,
  Cpu,
  ExternalLink,
  Layers,
  ListTodo,
  Shield,
  Tags,
} from 'lucide-react';
import { useState } from 'react';

import { adminApi } from './api/client';
import { DictionariesPage } from './pages/DictionariesPage';
import { ModelsPage } from './pages/ModelsPage';
import { TasksPage } from './pages/TasksPage';
import { TemplatesPage } from './pages/TemplatesPage';
import type { AdminPage } from './types/admin';

const NAV_ITEMS: { id: AdminPage; label: string; icon: typeof Cpu }[] = [
  { id: 'models', label: '模型引擎', icon: Cpu },
  { id: 'templates', label: '母版管理', icon: Layers },
  { id: 'dictionaries', label: '分类字典', icon: Tags },
  { id: 'tasks', label: '任务记录', icon: ListTodo },
];

export default function App() {
  const [page, setPage] = useState<AdminPage>('models');
  const [toast, setToast] = useState<string | null>(null);

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2600);
  };

  const configQuery = useQuery({ queryKey: ['admin-config'], queryFn: adminApi.getModelConfig });
  const providersQuery = useQuery({
    queryKey: ['admin-providers'],
    queryFn: adminApi.listProviders,
  });
  const imageProvidersQuery = useQuery({
    queryKey: ['admin-image-providers'],
    queryFn: adminApi.listImageProviders,
  });
  const templatesQuery = useQuery({
    queryKey: ['admin-templates'],
    queryFn: adminApi.listTemplates,
  });
  const dictQuery = useQuery({
    queryKey: ['admin-dictionaries'],
    queryFn: adminApi.getDictionaries,
  });
  const projectsQuery = useQuery({
    queryKey: ['admin-projects'],
    queryFn: adminApi.listProjects,
  });

  const activeNav = NAV_ITEMS.find((i) => i.id === page) || NAV_ITEMS[0];

  return (
    <div className="flex min-h-screen w-full bg-[#F6F5FC] text-[#1D1D1F]">
      <aside className="hidden md:flex flex-col w-[216px] shrink-0 bg-white border-r border-black/[0.06] select-none">
        <div className="h-[52px] px-4 flex items-center justify-between border-b border-black/[0.05]">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-[9px] bg-[#1D1D1F] flex items-center justify-center">
              <Shield className="w-3.5 h-3.5 text-[#F97316]" />
            </div>
            <span className="font-semibold text-[15px] tracking-[-0.02em] text-[#1D1D1F]">
              vidforge
            </span>
          </div>
          <span className="text-[11px] font-medium px-1.5 py-0.5 rounded-md bg-[#1D1D1F] text-white">
            Admin
          </span>
        </div>

        <div className="flex-1 px-3 py-4 space-y-1">
          <div className="px-2.5 mb-2 text-[11px] font-medium text-[#8E8E93]">系统控制台</div>
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = page === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setPage(item.id)}
                className={`w-full flex items-center gap-2.5 px-2.5 py-2 rounded-[10px] text-[13px] font-medium transition-colors cursor-pointer ${
                  isActive
                    ? 'bg-[#FFF4ED] text-[#EA580C]'
                    : 'text-[#4B5563] hover:bg-black/[0.035] hover:text-[#1D1D1F]'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" strokeWidth={1.9} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>

        <div className="p-3 border-t border-black/[0.05]">
          <a
            href="http://127.0.0.1:5173/"
            target="_blank"
            rel="noreferrer"
            className="w-full h-9 px-3 rounded-xl bg-[#F8F8FB] hover:bg-[#FFF4ED] border border-black/[0.06] text-[12px] font-medium text-[#374151] hover:text-[#EA580C] inline-flex items-center justify-between transition-colors"
          >
            <span>打开前台创作台</span>
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 h-[52px] px-4 md:px-6 flex items-center justify-between bg-[#F6F5FC]/85 backdrop-blur-md border-b border-black/[0.05]">
          <div className="flex items-center gap-1.5 text-[13px]">
            <span className="text-[#8E8E93]">管理后台</span>
            <ChevronRight className="w-3.5 h-3.5 text-[#C7C7CC]" />
            <span className="font-semibold text-[#1D1D1F]">{activeNav.label}</span>
          </div>
          <span className="text-[11px] px-2.5 py-1 rounded-full bg-white border border-black/[0.06] text-[#6E6E73]">
            全局配置实时同步前台
          </span>
        </header>

        <main className="flex-1 w-full max-w-[1040px] mx-auto px-4 md:px-6 py-6">
          {page === 'models' && (
            <ModelsPage
              config={configQuery.data}
              providers={providersQuery.data ?? []}
              imageProviders={imageProvidersQuery.data ?? []}
              onNotify={notify}
            />
          )}
          {page === 'templates' && (
            <TemplatesPage templates={templatesQuery.data ?? []} onNotify={notify} />
          )}
          {page === 'dictionaries' && (
            <DictionariesPage dictionaries={dictQuery.data} onNotify={notify} />
          )}
          {page === 'tasks' && (
            <TasksPage projects={projectsQuery.data ?? []} onNotify={notify} />
          )}
        </main>
      </div>

      {toast && (
        <div className="fixed bottom-5 right-5 z-50 px-4 py-2.5 rounded-2xl bg-[#1D1D1F] text-white text-[12px] font-medium shadow-xl">
          {toast}
        </div>
      )}
    </div>
  );
}
