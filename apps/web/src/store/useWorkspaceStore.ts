import { create } from 'zustand';

import type { AspectRatio, AssetsSubTab, NavPage, StudioSubTab } from '../types/vidforge';

export interface PersistedCanvasNode {
  id: string;
  assetId: string;
  x: number;
  y: number;
  badge: string;
  parentNodeId?: string;
  edgeLabel?: string;
}

interface WorkspaceState {
  activePage: NavPage;
  studioTab: StudioSubTab;
  assetsTab: AssetsSubTab;
  activeFlowSessionId: string | null;
  activeProjectId: string | null;
  templateId: string;
  providerId: string;
  imageProviderId: string;
  aspectRatio: AspectRatio;
  language: string;
  targetDurationSec: number;
  variantCount: number;
  brief: string;
  selectedAssetIds: string[];
  activeRecipeId: string | null;
  canvasNodes: PersistedCanvasNode[];
  canvasInitialized: boolean;
  toastMessage: string | null;

  setActivePage: (page: NavPage) => void;
  setStudioTab: (tab: StudioSubTab) => void;
  setAssetsTab: (tab: AssetsSubTab) => void;
  setActiveFlowSessionId: (id: string | null) => void;
  setActiveProjectId: (id: string | null) => void;
  setTemplateId: (id: string) => void;
  setProviderId: (id: string) => void;
  setImageProviderId: (id: string) => void;
  setAspectRatio: (ratio: AspectRatio) => void;
  setLanguage: (lang: string) => void;
  setTargetDurationSec: (sec: number) => void;
  setVariantCount: (count: number) => void;
  setBrief: (brief: string) => void;
  toggleAssetId: (id: string) => void;
  setActiveRecipeId: (id: string | null) => void;
  setCanvasNodes: (
    updater: PersistedCanvasNode[] | ((prev: PersistedCanvasNode[]) => PersistedCanvasNode[])
  ) => void;
  setCanvasInitialized: (val: boolean) => void;
  showToast: (msg: string) => void;
}

let toastTimeout: ReturnType<typeof setTimeout> | undefined;

export const useWorkspaceStore = create<WorkspaceState>((set) => ({
  activePage: 'flow',
  studioTab: 'video',
  assetsTab: 'media',
  activeFlowSessionId: null,
  activeProjectId: null,
  templateId: 'hook_mix',
  providerId: 'local_studio',
  imageProviderId: 'local_image',
  aspectRatio: '9:16',
  language: '中文',
  targetDurationSec: 30,
  variantCount: 3,
  brief: '',
  selectedAssetIds: [],
  activeRecipeId: null,
  canvasNodes: [],
  canvasInitialized: false,
  toastMessage: null,

  setActivePage: (activePage) => set({ activePage }),
  setStudioTab: (studioTab) => set({ studioTab }),
  setAssetsTab: (assetsTab) => set({ assetsTab }),
  setActiveFlowSessionId: (activeFlowSessionId) => set({ activeFlowSessionId }),
  setActiveProjectId: (activeProjectId) => set({ activeProjectId }),
  setTemplateId: (templateId) => set({ templateId }),
  setProviderId: (providerId) => set({ providerId }),
  setImageProviderId: (imageProviderId) => set({ imageProviderId }),
  setAspectRatio: (aspectRatio) => set({ aspectRatio }),
  setLanguage: (language) => set({ language }),
  setTargetDurationSec: (targetDurationSec) => set({ targetDurationSec }),
  setVariantCount: (variantCount) => set({ variantCount }),
  setBrief: (brief) => set({ brief }),
  toggleAssetId: (id) =>
    set((state) => ({
      selectedAssetIds: state.selectedAssetIds.includes(id)
        ? state.selectedAssetIds.filter((item) => item !== id)
        : [...state.selectedAssetIds, id],
    })),
  setActiveRecipeId: (activeRecipeId) => set({ activeRecipeId }),
  setCanvasNodes: (updater) =>
    set((state) => ({
      canvasNodes: typeof updater === 'function' ? updater(state.canvasNodes) : updater,
    })),
  setCanvasInitialized: (canvasInitialized) => set({ canvasInitialized }),
  showToast: (msg) => {
    if (toastTimeout) clearTimeout(toastTimeout);
    set({ toastMessage: msg });
    toastTimeout = setTimeout(() => set({ toastMessage: null }), 2600);
  },
}));
