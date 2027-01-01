import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeft,
  Box,
  Check,
  Film,
  FolderOpen,
  Grid2x2,
  Image as ImageIcon,
  Loader2,
  MessageSquare,
  Mic,
  Pencil,
  Plus,
  Scissors,
  Search,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { useMemo, useRef, useState } from 'react';

import { api } from '../api/client';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { AssetItem, ComfyWorkflowType } from '../types/vidforge';

interface AssetsPageProps {
  assets: AssetItem[];
  categories: string[];
}

interface ProjectFolder {
  name: string;
  items: AssetItem[];
  imageCount: number;
  videoCount: number;
  audioCount: number;
  sessionId?: string;
}

type MediaFilter = 'all' | 'image' | 'video' | 'audio';

function isImageAsset(asset: AssetItem): boolean {
  return asset.kind === 'product_image' || asset.kind === 'generated_image';
}

function isVideoAsset(asset: AssetItem): boolean {
  return (
    asset.kind === 'generated_video' ||
    asset.kind === 'real_clip' ||
    asset.kind === 'reference_video'
  );
}

function kindLabel(kind: AssetItem['kind']): string {
  switch (kind) {
    case 'generated_image':
      return '生成图';
    case 'generated_video':
      return '生成视频';
    case 'generated_audio':
      return '语音';
    case 'real_clip':
      return '实拍';
    case 'reference_video':
      return '参考视频';
    default:
      return '参考图';
  }
}

export function AssetsPage({ assets }: AssetsPageProps) {
  const queryClient = useQueryClient();
  const {
    toggleAssetId,
    selectedAssetIds,
    setActivePage,
    setActiveFlowSessionId,
    showToast,
  } = useWorkspaceStore();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [viewMode, setViewMode] = useState<'folders' | 'all'>('folders');
  const [activeFolderName, setActiveFolderName] = useState<string | null>(null);
  const [customFolders, setCustomFolders] = useState<string[]>([]);
  const [creatingFolder, setCreatingFolder] = useState(false);
  const [newFolderName, setNewFolderName] = useState('');
  const [renamingFolder, setRenamingFolder] = useState<string | null>(null);
  const [renameDraft, setRenameDraft] = useState('');
  const [mediaFilter, setMediaFilter] = useState<MediaFilter>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [isUploading, setIsUploading] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [enhancingId, setEnhancingId] = useState<string | null>(null);

  const folders = useMemo<ProjectFolder[]>(() => {
    const map = new Map<string, AssetItem[]>();
    for (const custom of customFolders) {
      if (!map.has(custom)) map.set(custom, []);
    }
    for (const asset of assets) {
      const name = asset.group_name?.trim() || '未归类项目';
      const list = map.get(name) ?? [];
      list.push(asset);
      map.set(name, list);
    }

    const result: ProjectFolder[] = [];
    for (const [name, items] of map.entries()) {
      const sid = items.find((a) => typeof a.metadata?.session_id === 'string')?.metadata
        ?.session_id;
      result.push({
        name,
        items,
        imageCount: items.filter(isImageAsset).length,
        videoCount: items.filter(isVideoAsset).length,
        audioCount: items.filter((a) => a.kind === 'generated_audio').length,
        sessionId: typeof sid === 'string' ? sid : undefined,
      });
    }
    return result;
  }, [assets, customFolders]);

  const activeFolder = useMemo(
    () => (activeFolderName ? folders.find((f) => f.name === activeFolderName) || null : null),
    [folders, activeFolderName]
  );

  const deleteMutation = useMutation({
    mutationFn: api.deleteAsset,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      showToast('已删除');
    },
  });

  const enhanceMutation = useMutation({
    mutationFn: ({ asset, wf }: { asset: AssetItem; wf: ComfyWorkflowType }) =>
      api.runComfyUiTask({
        workflow_type: wf,
        source_asset_id: asset.id,
        project_group: asset.group_name,
      }),
    onSuccess: (res) => {
      setEnhancingId(null);
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      showToast(`已生成「${res.output_asset.title}」并归档`);
    },
    onError: (err: Error) => {
      setEnhancingId(null);
      showToast(err.message);
    },
  });

  const renameMutation = useMutation({
    mutationFn: api.renameAssetGroup,
    onSuccess: (_, vars) => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      setCustomFolders((prev) =>
        prev.map((f) => (f === vars.old_name ? vars.new_name : f))
      );
      if (activeFolderName === vars.old_name) {
        setActiveFolderName(vars.new_name);
      }
      setRenamingFolder(null);
      showToast('项目名称已更新');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const createFlowMutation = useMutation({
    mutationFn: api.createFlowSession,
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ['flow-sessions'] });
      setActiveFlowSessionId(created.id);
      setActivePage('flow');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const handleCreateFolder = () => {
    const clean = newFolderName.trim();
    if (!clean) return;
    if (!folders.some((f) => f.name === clean)) {
      setCustomFolders((prev) => [clean, ...prev]);
    }
    setActiveFolderName(clean);
    setViewMode('folders');
    setCreatingFolder(false);
    setNewFolderName('');
  };

  const handleRenameSubmit = (oldName: string) => {
    const clean = renameDraft.trim();
    if (!clean || clean === oldName) {
      setRenamingFolder(null);
      return;
    }
    const targetFolder = folders.find((f) => f.name === oldName);
    if (!targetFolder || targetFolder.items.length === 0) {
      setCustomFolders((prev) => prev.map((f) => (f === oldName ? clean : f)));
      if (activeFolderName === oldName) setActiveFolderName(clean);
      setRenamingFolder(null);
      return;
    }
    renameMutation.mutate({ old_name: oldName, new_name: clean });
  };

  const handleUploadFiles = async (files: File[], targetProjectName?: string) => {
    if (files.length === 0) return;
    const projectName = targetProjectName || activeFolderName || '默认项目';
    const existingSid = folders.find((f) => f.name === projectName)?.sessionId || '';
    setIsUploading(true);
    try {
      for (const file of files) {
        const isVideo = file.type.startsWith('video/');
        const baseName = file.name.replace(/\.[^.]+$/, '') || '素材';
        await api.uploadAsset({
          file,
          groupName: projectName,
          tagHandle: baseName.slice(0, 12),
          title: baseName,
          kind: isVideo ? 'real_clip' : 'product_image',
          category: '',
          sessionId: existingSid,
        });
      }
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      showToast(`已上传 ${files.length} 项到「${projectName}」`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : '上传失败');
    } finally {
      setIsUploading(false);
    }
  };

  const handleOpenInFlow = (folder: ProjectFolder) => {
    if (folder.sessionId) {
      setActiveFlowSessionId(folder.sessionId);
      setActivePage('flow');
      return;
    }
    createFlowMutation.mutate({ title: folder.name });
  };

  const visibleItems = useMemo(() => {
    const base = activeFolder ? activeFolder.items : assets;
    const byType = base.filter((a) => {
      if (mediaFilter === 'all') return true;
      if (mediaFilter === 'image') return isImageAsset(a);
      if (mediaFilter === 'video') return isVideoAsset(a);
      return a.kind === 'generated_audio';
    });
    const q = searchQuery.trim().toLowerCase();
    if (!q) return byType;
    return byType.filter(
      (a) =>
        a.title.toLowerCase().includes(q) ||
        a.tag_handle.toLowerCase().includes(q) ||
        a.group_name.toLowerCase().includes(q)
    );
  }, [activeFolder, assets, mediaFilter, searchQuery]);

  const filteredFolders = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return folders;
    return folders.filter(
      (f) =>
        f.name.toLowerCase().includes(q) ||
        f.items.some((a) => a.title.toLowerCase().includes(q))
    );
  }, [folders, searchQuery]);

  const renderAssetGrid = (items: AssetItem[]) => (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setIsDragging(true);
      }}
      onDragLeave={() => setIsDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setIsDragging(false);
        const files = Array.from(e.dataTransfer.files || []);
        if (files.length > 0) handleUploadFiles(files);
      }}
      className={`grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3.5 rounded-2xl transition-all ${
        isDragging ? 'ring-2 ring-[#F97316] ring-offset-4 ring-offset-[#F6F5FC]' : ''
      }`}
    >
      {items.map((asset) => {
        const picked = selectedAssetIds.includes(asset.id);
        return (
          <div
            key={asset.id}
            className="group rounded-[18px] bg-white border border-black/[0.06] overflow-hidden flex flex-col justify-between shadow-[0_1px_4px_rgba(0,0,0,0.03)]"
          >
            <div className="aspect-[16/11] bg-[#141519] relative overflow-hidden">
              {isImageAsset(asset) ? (
                <img
                  src={asset.file_url}
                  alt={asset.title}
                  className="w-full h-full object-cover"
                />
              ) : asset.kind === 'generated_audio' ? (
                <div className="w-full h-full flex flex-col items-center justify-center p-3 gap-2 text-white">
                  <Mic className="w-5 h-5 text-[#F97316]" />
                  <audio src={asset.file_url} controls className="w-full max-w-[200px] h-8" />
                </div>
              ) : (
                <video
                  src={asset.file_url}
                  controls
                  muted
                  playsInline
                  preload="metadata"
                  className="w-full h-full object-cover"
                />
              )}

              <span className="absolute top-2 left-2 text-[10px] px-2 py-0.5 rounded-full bg-black/55 backdrop-blur-sm text-white font-medium">
                {kindLabel(asset.kind)}
              </span>

              <button
                type="button"
                onClick={() => deleteMutation.mutate(asset.id)}
                className="opacity-0 group-hover:opacity-100 transition-opacity absolute top-2 right-2 w-7 h-7 rounded-full bg-black/55 hover:bg-red-600 text-white flex items-center justify-center cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>

              {isImageAsset(asset) && (
                <div className="opacity-0 group-hover:opacity-100 transition-opacity absolute bottom-2 inset-x-2 flex items-center justify-center gap-1.5">
                  <button
                    type="button"
                    disabled={enhancingId === asset.id}
                    onClick={() => {
                      setEnhancingId(asset.id);
                      enhanceMutation.mutate({ asset, wf: 'remove_background' });
                    }}
                    className="h-6 px-2 rounded-full bg-black/70 hover:bg-[#F97316] backdrop-blur-sm text-white text-[10px] font-medium inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
                  >
                    <Scissors className="w-2.5 h-2.5" />
                    <span>去背</span>
                  </button>
                  <button
                    type="button"
                    disabled={enhancingId === asset.id}
                    onClick={() => {
                      setEnhancingId(asset.id);
                      enhanceMutation.mutate({ asset, wf: 'image_to_3d_turntable' });
                    }}
                    className="h-6 px-2 rounded-full bg-black/70 hover:bg-[#6366F1] backdrop-blur-sm text-white text-[10px] font-medium inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
                  >
                    <Grid2x2 className="w-2.5 h-2.5" />
                    <span>多视角</span>
                  </button>
                  <button
                    type="button"
                    disabled={enhancingId === asset.id}
                    onClick={() => {
                      setEnhancingId(asset.id);
                      enhanceMutation.mutate({ asset, wf: 'depth_control_render' });
                    }}
                    className="h-6 px-2 rounded-full bg-black/70 hover:bg-emerald-600 backdrop-blur-sm text-white text-[10px] font-medium inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
                  >
                    <Box className="w-2.5 h-2.5" />
                    <span>重绘</span>
                  </button>
                </div>
              )}
            </div>

            <div className="p-2.5 flex items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="text-[12px] font-medium text-[#1D1D1F] truncate">{asset.title}</div>
                <div className="text-[10px] text-[#8E8E93] truncate">{asset.tag_handle}</div>
              </div>
              <button
                type="button"
                onClick={() => {
                  toggleAssetId(asset.id);
                  showToast(picked ? '已取消引用' : '已加入引用');
                }}
                className={`shrink-0 h-7 px-2.5 rounded-full text-[11px] font-medium transition-colors cursor-pointer ${
                  picked
                    ? 'bg-[#FFF4ED] text-[#EA580C]'
                    : 'bg-[#F6F5FC] hover:bg-black/[0.06] text-[#4B5563]'
                }`}
              >
                {picked ? '已选' : '引用'}
              </button>
            </div>
          </div>
        );
      })}

      {items.length === 0 && (
        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          className="col-span-full rounded-[22px] bg-white border border-dashed border-black/15 hover:border-[#F97316] p-12 flex flex-col items-center justify-center gap-2 text-[#8E8E93] hover:text-[#EA580C] transition-colors cursor-pointer"
        >
          <Upload className="w-5 h-5" />
          <span className="text-[13px] font-medium">上传素材</span>
        </button>
      )}
    </div>
  );

  return (
    <div className="space-y-5">
      <input
        ref={fileInputRef}
        type="file"
        multiple
        accept="image/*,video/*"
        onChange={(e) => {
          const files = Array.from(e.target.files || []);
          if (files.length > 0) {
            handleUploadFiles(files);
            e.target.value = '';
          }
        }}
        className="hidden"
      />

      {/* 项目内部视图 */}
      {activeFolder ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5 min-w-0">
              <button
                type="button"
                onClick={() => {
                  setActiveFolderName(null);
                  setMediaFilter('all');
                }}
                className="h-8 px-3 rounded-full bg-white hover:bg-gray-50 border border-black/[0.07] text-[12px] font-medium text-[#1D1D1F] inline-flex items-center gap-1 cursor-pointer"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                <span>全部项目</span>
              </button>

              {renamingFolder === activeFolder.name ? (
                <div className="flex items-center gap-1.5">
                  <input
                    type="text"
                    value={renameDraft}
                    autoFocus
                    onChange={(e) => setRenameDraft(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') handleRenameSubmit(activeFolder.name);
                      if (e.key === 'Escape') setRenamingFolder(null);
                    }}
                    className="h-8 px-3 rounded-xl bg-white border border-[#F97316] text-[13px] font-semibold text-[#1D1D1F] outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => handleRenameSubmit(activeFolder.name)}
                    className="w-8 h-8 rounded-full bg-[#1D1D1F] text-white flex items-center justify-center cursor-pointer"
                  >
                    <Check className="w-3.5 h-3.5" />
                  </button>
                </div>
              ) : (
                <div className="flex items-center gap-1.5 min-w-0">
                  <h2 className="text-[16px] font-semibold text-[#1D1D1F] truncate">
                    {activeFolder.name}
                  </h2>
                  <button
                    type="button"
                    onClick={() => {
                      setRenamingFolder(activeFolder.name);
                      setRenameDraft(activeFolder.name);
                    }}
                    className="w-7 h-7 rounded-full hover:bg-black/[0.05] text-[#8E8E93] hover:text-[#1D1D1F] flex items-center justify-center cursor-pointer"
                  >
                    <Pencil className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="inline-flex p-0.5 rounded-full bg-white border border-black/[0.06]">
                {(
                  [
                    ['all', '全部'],
                    ['image', '图片'],
                    ['video', '视频'],
                    ['audio', '语音'],
                  ] as [MediaFilter, string][]
                ).map(([id, label]) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => setMediaFilter(id)}
                    className={`px-3 py-1 rounded-full text-[12px] font-medium cursor-pointer ${
                      mediaFilter === id
                        ? 'bg-[#1D1D1F] text-white'
                        : 'text-[#6B7280] hover:text-[#1D1D1F]'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              <button
                type="button"
                onClick={() => handleOpenInFlow(activeFolder)}
                className="h-8 px-3.5 rounded-full bg-white hover:bg-[#FFF4ED] border border-black/[0.08] hover:border-[#FDBA74] text-[12px] font-medium text-[#1D1D1F] hover:text-[#EA580C] inline-flex items-center gap-1.5 cursor-pointer"
              >
                <MessageSquare className="w-3.5 h-3.5 text-[#F97316]" />
                <span>对话创作</span>
              </button>

              <button
                type="button"
                disabled={isUploading}
                onClick={() => fileInputRef.current?.click()}
                className="h-8 px-4 rounded-full bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
              >
                {isUploading ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Upload className="w-3.5 h-3.5" />
                )}
                <span>{isUploading ? '上传中' : '批量上传'}</span>
              </button>
            </div>
          </div>

          {renderAssetGrid(visibleItems)}
        </>
      ) : (
        /* 项目文件夹总览与全部平铺切换 */
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="inline-flex p-0.5 rounded-full bg-white border border-black/[0.06]">
                <button
                  type="button"
                  onClick={() => setViewMode('folders')}
                  className={`px-3.5 py-1 rounded-full text-[12px] font-medium cursor-pointer ${
                    viewMode === 'folders'
                      ? 'bg-[#1D1D1F] text-white'
                      : 'text-[#6B7280] hover:text-[#1D1D1F]'
                  }`}
                >
                  按项目 {folders.length}
                </button>
                <button
                  type="button"
                  onClick={() => setViewMode('all')}
                  className={`px-3.5 py-1 rounded-full text-[12px] font-medium cursor-pointer ${
                    viewMode === 'all'
                      ? 'bg-[#1D1D1F] text-white'
                      : 'text-[#6B7280] hover:text-[#1D1D1F]'
                  }`}
                >
                  全部 {assets.length}
                </button>
              </div>

              <div className="relative w-[200px] sm:w-[240px]">
                <Search className="w-3.5 h-3.5 text-[#9CA3AF] absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="搜索项目或素材"
                  className="w-full h-8 pl-8 pr-3 rounded-full bg-white border border-black/[0.07] focus:border-[#F97316] text-[12px] outline-none"
                />
              </div>
            </div>

            <div className="flex items-center gap-2">
              {creatingFolder ? (
                <div className="flex items-center gap-1.5">
                  <input
                    type="text"
                    value={newFolderName}
                    autoFocus
                    onChange={(e) => setNewFolderName(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') handleCreateFolder();
                      if (e.key === 'Escape') setCreatingFolder(false);
                    }}
                    placeholder="项目名称"
                    className="h-8 w-[160px] px-3 rounded-full bg-white border border-[#F97316] text-[12px] outline-none"
                  />
                  <button
                    type="button"
                    onClick={handleCreateFolder}
                    className="h-8 px-3 rounded-full bg-[#1D1D1F] text-white text-[12px] font-medium cursor-pointer"
                  >
                    确定
                  </button>
                  <button
                    type="button"
                    onClick={() => setCreatingFolder(false)}
                    className="w-8 h-8 rounded-full bg-white border border-black/[0.08] text-[#6E6E73] flex items-center justify-center cursor-pointer"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => setCreatingFolder(true)}
                  className="h-8 px-4 rounded-full bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>新建项目</span>
                </button>
              )}
            </div>
          </div>

          {viewMode === 'folders' ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {filteredFolders.map((folder) => {
                const previews = folder.items
                  .filter((a) => isImageAsset(a) || isVideoAsset(a))
                  .slice(0, 4);
                return (
                  <div
                    key={folder.name}
                    onClick={() => setActiveFolderName(folder.name)}
                    className="vf-card-hover group rounded-[22px] bg-white border border-black/[0.06] overflow-hidden cursor-pointer flex flex-col"
                  >
                    {/* 2x2 拼贴封面 */}
                    <div className="aspect-[16/10] bg-[#141519] overflow-hidden relative">
                      {previews.length >= 2 ? (
                        <div className="w-full h-full grid grid-cols-2 grid-rows-2 gap-0.5 bg-[#141519]">
                          {Array.from({ length: 4 }).map((_, idx) => {
                            const item = previews[idx];
                            if (!item) {
                              return <div key={idx} className="bg-[#1F2128]" />;
                            }
                            return (
                              <div key={item.id} className="overflow-hidden bg-[#1F2128]">
                                {isImageAsset(item) ? (
                                  <img
                                    src={item.file_url}
                                    alt={item.title}
                                    className="w-full h-full object-cover"
                                  />
                                ) : (
                                  <video
                                    src={item.file_url}
                                    muted
                                    playsInline
                                    preload="metadata"
                                    className="w-full h-full object-cover"
                                  />
                                )}
                              </div>
                            );
                          })}
                        </div>
                      ) : previews.length === 1 ? (
                        isImageAsset(previews[0]) ? (
                          <img
                            src={previews[0].file_url}
                            alt={previews[0].title}
                            className="w-full h-full object-cover"
                          />
                        ) : (
                          <video
                            src={previews[0].file_url}
                            muted
                            playsInline
                            preload="metadata"
                            className="w-full h-full object-cover"
                          />
                        )
                      ) : (
                        <div className="w-full h-full flex items-center justify-center bg-[#F3F2FA] text-[#A1A1AA]">
                          <FolderOpen className="w-8 h-8" />
                        </div>
                      )}

                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setRenamingFolder(folder.name);
                          setRenameDraft(folder.name);
                          setActiveFolderName(folder.name);
                        }}
                        className="opacity-0 group-hover:opacity-100 transition-opacity absolute top-2.5 right-2.5 w-7 h-7 rounded-full bg-black/55 hover:bg-black/80 text-white flex items-center justify-center cursor-pointer"
                      >
                        <Pencil className="w-3.5 h-3.5" />
                      </button>
                    </div>

                    <div className="px-4 py-3 flex items-center justify-between gap-2">
                      <div className="min-w-0">
                        <div className="text-[14px] font-semibold text-[#1D1D1F] truncate">
                          {folder.name}
                        </div>
                        <div className="flex items-center gap-2.5 text-[11px] text-[#8E8E93] mt-0.5 tabular-nums">
                          {folder.imageCount > 0 && (
                            <span className="inline-flex items-center gap-1">
                              <ImageIcon className="w-3 h-3" />
                              {folder.imageCount}
                            </span>
                          )}
                          {folder.videoCount > 0 && (
                            <span className="inline-flex items-center gap-1">
                              <Film className="w-3 h-3" />
                              {folder.videoCount}
                            </span>
                          )}
                          {folder.audioCount > 0 && (
                            <span className="inline-flex items-center gap-1">
                              <Mic className="w-3 h-3" />
                              {folder.audioCount}
                            </span>
                          )}
                          {folder.items.length === 0 && <span>0 项</span>}
                        </div>
                      </div>

                      <span className="text-[11px] px-2.5 py-1 rounded-full bg-[#F6F5FC] text-[#4B5563] font-medium tabular-nums shrink-0">
                        {folder.items.length} 项
                      </span>
                    </div>
                  </div>
                );
              })}

              {filteredFolders.length === 0 && (
                <div className="col-span-full rounded-[20px] bg-white border border-black/[0.06] p-12 text-center text-[13px] text-[#8E8E93]">
                  暂无项目
                </div>
              )}
            </div>
          ) : (
            renderAssetGrid(visibleItems)
          )}
        </>
      )}
    </div>
  );
}
