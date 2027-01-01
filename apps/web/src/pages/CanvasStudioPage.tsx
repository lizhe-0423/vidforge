import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Box,
  Check,
  Columns2,
  FolderOpen,
  Grid2x2,
  Layers,
  LayoutGrid,
  Loader2,
  Maximize2,
  MessageSquare,
  Minus,
  Pencil,
  Plus,
  Redo2,
  Scissors,
  Sparkles,
  Trash2,
  Undo2,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { api } from '../api/client';
import { MediaPickerModal } from '../components/flow/MediaPickerModal';
import { ImageCompareModal } from '../components/ImageCompareModal';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type {
  AssetItem,
  CanvasBoardItem,
  CanvasNodeItem,
  ComfyWorkflowType,
  ImageProviderMeta,
} from '../types/vidforge';

interface CanvasStudioPageProps {
  assets: AssetItem[];
  imageProviders: ImageProviderMeta[];
}

const NODE_W = 228;
const NODE_H = 220;

function findNonOverlappingSlot(
  anchor: CanvasNodeItem,
  existing: CanvasNodeItem[]
): { x: number; y: number } {
  const targetX = anchor.x + 310;
  let targetY = anchor.y;
  for (let guard = 0; guard < 12; guard += 1) {
    const collides = existing.some(
      (n) => Math.abs(n.x - targetX) < NODE_W + 24 && Math.abs(n.y - targetY) < NODE_H + 16
    );
    if (!collides) break;
    targetY += NODE_H + 36;
  }
  return { x: targetX, y: targetY };
}

function isImageAsset(asset: AssetItem): boolean {
  return asset.kind === 'product_image' || asset.kind === 'generated_image';
}

export function CanvasStudioPage({ assets, imageProviders }: CanvasStudioPageProps) {
  const queryClient = useQueryClient();
  const { setActivePage, setActiveFlowSessionId, showToast } = useWorkspaceStore();

  const boardsQuery = useQuery({
    queryKey: ['canvas-boards'],
    queryFn: api.listCanvasBoards,
  });
  const boards = boardsQuery.data ?? [];

  const [activeBoardId, setActiveBoardId] = useState<string | null>(null);
  const [nodes, setNodes] = useState<CanvasNodeItem[]>([]);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 32, y: 28 });
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [busyNodeId, setBusyNodeId] = useState<string | null>(null);
  const [renaming, setRenaming] = useState(false);
  const [renameDraft, setRenameDraft] = useState('');
  const [saveState, setSaveState] = useState<'saved' | 'saving'>('saved');
  const [compareState, setCompareState] = useState<{
    beforeUrl: string;
    afterUrl: string;
    beforeLabel: string;
    afterLabel: string;
  } | null>(null);

  // 撤销与重做栈
  const [undoStack, setUndoStack] = useState<CanvasNodeItem[][]>([]);
  const [redoStack, setRedoStack] = useState<CanvasNodeItem[][]>([]);

  const hydratedBoardRef = useRef<string | null>(null);
  const bootstrapCreatedRef = useRef(false);
  const saveTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const dragSnapshotRef = useRef<CanvasNodeItem[] | null>(null);

  const dragState = useRef<{
    type: 'pan' | 'node';
    nodeId?: string;
    startClientX: number;
    startClientY: number;
    origX: number;
    origY: number;
    moved: boolean;
  } | null>(null);

  const assetsById = useMemo(
    () => Object.fromEntries(assets.map((a) => [a.id, a])),
    [assets]
  );

  const projectGroups = useMemo(() => {
    const map = new Map<string, AssetItem[]>();
    for (const a of assets) {
      if (!isImageAsset(a)) continue;
      const g = a.group_name?.trim() || '未归类项目';
      const arr = map.get(g) ?? [];
      arr.push(a);
      map.set(g, arr);
    }
    return Array.from(map.entries());
  }, [assets]);

  const activeBoard: CanvasBoardItem | null = useMemo(
    () => boards.find((b) => b.id === activeBoardId) || boards[0] || null,
    [boards, activeBoardId]
  );

  const createBoardMutation = useMutation({
    mutationFn: api.createCanvasBoard,
    onSuccess: (created) => {
      queryClient.setQueryData<CanvasBoardItem[]>(['canvas-boards'], (old) => [
        created,
        ...(old ?? []),
      ]);
      setActiveBoardId(created.id);
      hydratedBoardRef.current = created.id;
      setNodes(created.nodes);
      setPan({ x: created.viewport?.x ?? 32, y: created.viewport?.y ?? 28 });
      setZoom(created.viewport?.zoom ?? 1);
      setUndoStack([]);
      setRedoStack([]);
      setSelectedNodeId(null);
    },
    onError: (err: Error) => showToast(err.message),
  });

  const deleteBoardMutation = useMutation({
    mutationFn: api.deleteCanvasBoard,
    onSuccess: (_, deletedId) => {
      queryClient.invalidateQueries({ queryKey: ['canvas-boards'] });
      if (activeBoardId === deletedId) {
        setActiveBoardId(null);
        hydratedBoardRef.current = null;
      }
      showToast('已删除画布');
    },
    onError: (err: Error) => showToast(err.message),
  });

  // 首次访问时如果数据库暂无画布，自动初始化默认画布并载入前 4 张图片素材
  useEffect(() => {
    if (!boardsQuery.isFetched || boards.length > 0 || bootstrapCreatedRef.current) return;
    bootstrapCreatedRef.current = true;
    const initialImages = assets.filter(isImageAsset).slice(0, 4);
    const seedNodes: CanvasNodeItem[] = initialImages.map((a, idx) => ({
      id: `node_${a.id}`,
      assetId: a.id,
      x: 40 + (idx % 2) * 280,
      y: 36 + Math.floor(idx / 2) * 260,
      badge: a.kind === 'generated_image' ? '生成图' : '参考图',
    }));
    createBoardMutation.mutate({
      title: '默认灵感画布',
      nodes: seedNodes,
      viewport: { x: 32, y: 28, zoom: 1 },
    });
  }, [boardsQuery.isFetched, boards.length, assets]);

  // 切换画布时同步本地节点和视口
  useEffect(() => {
    if (!activeBoard) return;
    if (activeBoardId !== activeBoard.id) {
      setActiveBoardId(activeBoard.id);
    }
    if (hydratedBoardRef.current !== activeBoard.id) {
      hydratedBoardRef.current = activeBoard.id;
      setNodes(activeBoard.nodes || []);
      setPan({
        x: activeBoard.viewport?.x ?? 32,
        y: activeBoard.viewport?.y ?? 28,
      });
      setZoom(activeBoard.viewport?.zoom ?? 1);
      setUndoStack([]);
      setRedoStack([]);
      setSelectedNodeId(null);
      setSaveState('saved');
    }
  }, [activeBoard, activeBoardId]);

  const schedulePersist = useCallback(
    (
      nextNodes: CanvasNodeItem[],
      nextViewport: { x: number; y: number; zoom: number },
      boardId?: string | null
    ) => {
      const targetId = boardId ?? hydratedBoardRef.current;
      if (!targetId) return;
      setSaveState('saving');
      if (saveTimerRef.current) clearTimeout(saveTimerRef.current);
      saveTimerRef.current = setTimeout(async () => {
        try {
          const updated = await api.updateCanvasBoard(targetId, {
            nodes: nextNodes,
            viewport: nextViewport,
          });
          queryClient.setQueryData<CanvasBoardItem[]>(['canvas-boards'], (old) =>
            (old ?? []).map((b) => (b.id === updated.id ? updated : b))
          );
          setSaveState('saved');
        } catch {
          setSaveState('saved');
        }
      }, 600);
    },
    [queryClient]
  );

  const commitNodes = useCallback(
    (
      updater: CanvasNodeItem[] | ((prev: CanvasNodeItem[]) => CanvasNodeItem[]),
      recordUndo = true
    ) => {
      setNodes((prev) => {
        const next = typeof updater === 'function' ? updater(prev) : updater;
        if (recordUndo) {
          setUndoStack((stack) => [...stack.slice(-24), prev]);
          setRedoStack([]);
        }
        schedulePersist(next, { x: pan.x, y: pan.y, zoom });
        return next;
      });
    },
    [pan.x, pan.y, zoom, schedulePersist]
  );

  const handleUndo = useCallback(() => {
    setUndoStack((stack) => {
      if (stack.length === 0) return stack;
      const previous = stack[stack.length - 1];
      setNodes((current) => {
        setRedoStack((r) => [...r.slice(-24), current]);
        schedulePersist(previous, { x: pan.x, y: pan.y, zoom });
        return previous;
      });
      return stack.slice(0, -1);
    });
  }, [pan.x, pan.y, zoom, schedulePersist]);

  const handleRedo = useCallback(() => {
    setRedoStack((stack) => {
      if (stack.length === 0) return stack;
      const next = stack[stack.length - 1];
      setNodes((current) => {
        setUndoStack((u) => [...u.slice(-24), current]);
        schedulePersist(next, { x: pan.x, y: pan.y, zoom });
        return next;
      });
      return stack.slice(0, -1);
    });
  }, [pan.x, pan.y, zoom, schedulePersist]);

  // 键盘快捷键：Cmd+Z 撤销 / Cmd+Shift+Z 重做
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA')) return;
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        if (e.shiftKey) {
          handleRedo();
        } else {
          handleUndo();
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [handleUndo, handleRedo]);

  const comfyMutation = useMutation({
    mutationFn: ({
      sourceNode,
      workflowType,
      edgeLabel,
      projectGroup,
    }: {
      sourceNode: CanvasNodeItem;
      workflowType: ComfyWorkflowType;
      edgeLabel: string;
      projectGroup: string;
    }) =>
      api
        .runComfyUiTask({
          workflow_type: workflowType,
          source_asset_id: sourceNode.assetId,
          project_group: projectGroup,
        })
        .then((res) => ({ res, sourceNode, edgeLabel })),
    onSuccess: ({ res, sourceNode, edgeLabel }) => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      commitNodes((prev) => {
        const slot = findNonOverlappingSlot(sourceNode, prev);
        const newNode: CanvasNodeItem = {
          id: `node_${res.output_asset.id}_${Date.now()}`,
          assetId: res.output_asset.id,
          x: slot.x,
          y: slot.y,
          badge: edgeLabel,
          parentNodeId: sourceNode.id,
          edgeLabel,
        };
        setSelectedNodeId(newNode.id);
        return [...prev, newNode];
      });
      setBusyNodeId(null);
      showToast(`已生成「${edgeLabel}」节点并自动保存`);
    },
    onError: (err: Error) => {
      setBusyNodeId(null);
      showToast(err.message);
    },
  });

  const variantMutation = useMutation({
    mutationFn: ({ sourceNode, asset }: { sourceNode: CanvasNodeItem; asset: AssetItem }) =>
      api
        .generateStudioImages({
          prompt: `${asset.title} 商业影棚新角度变体展示`,
          style_preset: 'angle_45',
          image_provider_id:
            imageProviders.find((p) => p.configured)?.id || imageProviders[0]?.id || 'local_image',
          aspect_ratio: '1:1',
          count: 1,
          reference_asset_ids: [asset.id],
          project_group: asset.group_name || '灵感画布',
          best_of_n: false,
        })
        .then((res) => ({ res, sourceNode })),
    onSuccess: ({ res, sourceNode }) => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      const created = res.assets[0];
      if (created) {
        commitNodes((prev) => {
          const slot = findNonOverlappingSlot(sourceNode, prev);
          const newNode: CanvasNodeItem = {
            id: `node_${created.id}_${Date.now()}`,
            assetId: created.id,
            x: slot.x,
            y: slot.y,
            badge: '变体图',
            parentNodeId: sourceNode.id,
            edgeLabel: '变体出图',
          };
          setSelectedNodeId(newNode.id);
          return [...prev, newNode];
        });
      }
      setBusyNodeId(null);
      showToast('已生成衍生变体节点');
    },
    onError: (err: Error) => {
      setBusyNodeId(null);
      showToast(err.message);
    },
  });

  const loadFolderOntoCanvas = (groupName: string) => {
    const found = projectGroups.find(([g]) => g === groupName);
    if (!found) return;
    const items = found[1].slice(0, 8);
    const nextNodes: CanvasNodeItem[] = items.map((a, idx) => ({
      id: `node_${a.id}_${idx}`,
      assetId: a.id,
      x: 40 + (idx % 3) * 280,
      y: 36 + Math.floor(idx / 3) * 260,
      badge: a.kind === 'generated_image' ? '生成图' : '参考图',
    }));
    commitNodes(nextNodes);
    setPan({ x: 32, y: 28 });
    setZoom(1);
    setSelectedNodeId(null);
    showToast(`已载入「${groupName}」${items.length} 张素材`);
  };

  const handleAutoArrange = () => {
    const roots = nodes.filter((n) => !n.parentNodeId);
    const childrenByParent = new Map<string, CanvasNodeItem[]>();
    for (const n of nodes) {
      if (n.parentNodeId) {
        const list = childrenByParent.get(n.parentNodeId) ?? [];
        list.push(n);
        childrenByParent.set(n.parentNodeId, list);
      }
    }
    const arranged: CanvasNodeItem[] = [];
    let rowY = 36;
    for (const root of roots) {
      arranged.push({ ...root, x: 48, y: rowY });
      const kids = childrenByParent.get(root.id) ?? [];
      kids.forEach((kid, i) => {
        arranged.push({ ...kid, x: 368 + i * 280, y: rowY });
      });
      rowY += 260;
    }
    const covered = new Set(arranged.map((n) => n.id));
    for (const rest of nodes) {
      if (!covered.has(rest.id)) {
        arranged.push({ ...rest, x: 48, y: rowY });
        rowY += 260;
      }
    }
    commitNodes(arranged);
    setPan({ x: 24, y: 24 });
    setZoom(1);
  };

  const handleSaveBoardTitle = async () => {
    if (!activeBoard || !renameDraft.trim()) {
      setRenaming(false);
      return;
    }
    try {
      const updated = await api.updateCanvasBoard(activeBoard.id, {
        title: renameDraft.trim(),
      });
      queryClient.setQueryData<CanvasBoardItem[]>(['canvas-boards'], (old) =>
        (old ?? []).map((b) => (b.id === updated.id ? updated : b))
      );
      showToast('画布名称已更新');
    } catch (err) {
      showToast(err instanceof Error ? err.message : '重命名失败');
    } finally {
      setRenaming(false);
    }
  };

  const handleCanvasPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if ((e.target as HTMLElement).closest('[data-canvas-node]')) return;
    setSelectedNodeId(null);
    dragState.current = {
      type: 'pan',
      startClientX: e.clientX,
      startClientY: e.clientY,
      origX: pan.x,
      origY: pan.y,
      moved: false,
    };
  };

  const handleNodePointerDown = (e: React.PointerEvent<HTMLDivElement>, node: CanvasNodeItem) => {
    e.stopPropagation();
    setSelectedNodeId(node.id);
    dragSnapshotRef.current = nodes;
    dragState.current = {
      type: 'node',
      nodeId: node.id,
      startClientX: e.clientX,
      startClientY: e.clientY,
      origX: node.x,
      origY: node.y,
      moved: false,
    };
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const d = dragState.current;
    if (!d) return;
    const dx = e.clientX - d.startClientX;
    const dy = e.clientY - d.startClientY;
    if (Math.abs(dx) > 2 || Math.abs(dy) > 2) d.moved = true;
    if (d.type === 'pan') {
      setPan({ x: d.origX + dx, y: d.origY + dy });
    } else if (d.type === 'node' && d.nodeId) {
      setNodes((prev) =>
        prev.map((n) =>
          n.id === d.nodeId ? { ...n, x: d.origX + dx / zoom, y: d.origY + dy / zoom } : n
        )
      );
    }
  };

  const handlePointerUp = () => {
    const d = dragState.current;
    dragState.current = null;
    if (!d || !d.moved) {
      dragSnapshotRef.current = null;
      return;
    }
    if (d.type === 'node' && dragSnapshotRef.current) {
      setUndoStack((stack) => [...stack.slice(-24), dragSnapshotRef.current!]);
      setRedoStack([]);
      dragSnapshotRef.current = null;
    }
    schedulePersist(nodes, { x: pan.x, y: pan.y, zoom });
  };

  const handleWheel = (e: React.WheelEvent<HTMLDivElement>) => {
    if (!e.ctrlKey && !e.metaKey) return;
    e.preventDefault();
    const delta = e.deltaY > 0 ? -0.08 : 0.08;
    const nextZoom = Math.max(0.5, Math.min(1.6, Number((zoom + delta).toFixed(2))));
    setZoom(nextZoom);
    schedulePersist(nodes, { x: pan.x, y: pan.y, zoom: nextZoom });
  };

  const handleUploadFiles = async (files: File[]) => {
    if (files.length === 0) return;
    setIsUploading(true);
    try {
      const addedNodes: CanvasNodeItem[] = [];
      for (const [idx, file] of files.entries()) {
        const base = file.name.replace(/\.[^.]+$/, '') || '画布素材';
        const created = await api.uploadAsset({
          file,
          groupName: activeBoard?.title || '灵感画布',
          tagHandle: base.slice(0, 12),
          title: base,
          kind: 'product_image',
          category: '',
        });
        addedNodes.push({
          id: `node_${created.id}_${Date.now()}_${idx}`,
          assetId: created.id,
          x: 60 + ((nodes.length + idx) % 3) * 280,
          y: 40 + Math.floor((nodes.length + idx) / 3) * 250,
          badge: '上传图',
        });
      }
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      commitNodes((prev) => [...prev, ...addedNodes]);
    } catch (err) {
      showToast(err instanceof Error ? err.message : '上传失败');
    } finally {
      setIsUploading(false);
    }
  };

  const handleSendToFlow = async (asset: AssetItem) => {
    try {
      const created = await api.createFlowSession({ title: asset.group_name || asset.title });
      queryClient.invalidateQueries({ queryKey: ['flow-sessions'] });
      setActiveFlowSessionId(created.id);
      setActivePage('flow');
      showToast('已进入对话创作，可直接引用画布成图生成视频');
    } catch (err) {
      showToast(err instanceof Error ? err.message : '跳转失败');
    }
  };

  const selectedNode = nodes.find((n) => n.id === selectedNodeId) || null;
  const selectedAsset = selectedNode ? assetsById[selectedNode.assetId] || null : null;
  const selectedParentNode = selectedNode?.parentNodeId
    ? nodes.find((n) => n.id === selectedNode.parentNodeId) || null
    : null;
  const selectedParentAsset = selectedParentNode ? assetsById[selectedParentNode.assetId] || null : null;

  return (
    <div className="space-y-3.5">
      {/* 顶部多画布与控制栏 */}
      <div className="rounded-[20px] bg-white border border-black/[0.06] px-4 py-2.5 flex flex-wrap items-center justify-between gap-2.5 shadow-[0_1px_6px_rgba(15,23,42,0.03)]">
        <div className="flex flex-wrap items-center gap-2">
          {/* 多画布切换与重命名 */}
          <div className="inline-flex items-center gap-1 h-8 px-2.5 rounded-full bg-[#FFF4ED] border border-[#FED7AA]">
            {renaming ? (
              <input
                autoFocus
                value={renameDraft}
                onChange={(e) => setRenameDraft(e.target.value)}
                onBlur={handleSaveBoardTitle}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') handleSaveBoardTitle();
                  if (e.key === 'Escape') setRenaming(false);
                }}
                className="w-[128px] bg-white px-2 py-0.5 rounded-full text-[12px] font-medium text-[#1D1D1F] outline-none"
              />
            ) : (
              <>
                <select
                  value={activeBoard?.id || ''}
                  onChange={(e) => {
                    setActiveBoardId(e.target.value);
                  }}
                  className="bg-transparent text-[12px] font-semibold text-[#EA580C] outline-none cursor-pointer max-w-[150px]"
                >
                  {boards.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.title}
                    </option>
                  ))}
                </select>
                {activeBoard && (
                  <button
                    type="button"
                    title="重命名画布"
                    onClick={() => {
                      setRenameDraft(activeBoard.title);
                      setRenaming(true);
                    }}
                    className="w-5 h-5 rounded-full hover:bg-white/70 text-[#EA580C] flex items-center justify-center cursor-pointer"
                  >
                    <Pencil className="w-3 h-3" />
                  </button>
                )}
              </>
            )}
          </div>

          <button
            type="button"
            disabled={createBoardMutation.isPending}
            onClick={() =>
              createBoardMutation.mutate({
                title: `灵感画布 ${boards.length + 1}`,
                nodes: [],
                viewport: { x: 32, y: 28, zoom: 1 },
              })
            }
            className="h-8 px-3 rounded-full bg-[#F6F5FC] hover:bg-black/[0.06] text-[12px] font-medium text-[#374151] inline-flex items-center gap-1 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>新建画布</span>
          </button>

          {boards.length > 1 && activeBoard && (
            <button
              type="button"
              title="删除当前画布"
              onClick={() => deleteBoardMutation.mutate(activeBoard.id)}
              className="w-8 h-8 rounded-full bg-[#F6F5FC] hover:bg-red-50 text-[#6B7280] hover:text-red-600 flex items-center justify-center cursor-pointer"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          )}

          <div className="inline-flex items-center gap-1.5 h-8 px-2.5 rounded-full bg-[#FAFAFD] border border-black/[0.08]">
            <FolderOpen className="w-3.5 h-3.5 text-[#F97316]" />
            <select
              defaultValue=""
              onChange={(e) => {
                if (e.target.value) loadFolderOntoCanvas(e.target.value);
                e.target.value = '';
              }}
              className="bg-transparent text-[12px] font-medium text-[#1D1D1F] outline-none cursor-pointer"
            >
              <option value="">载入项目素材</option>
              {projectGroups.map(([g, items]) => (
                <option key={g} value={g}>
                  {g} · {items.length} 图
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            onClick={() => setPickerOpen(true)}
            className="h-8 px-3.5 rounded-full bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center gap-1 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>添加素材</span>
          </button>

          <button
            type="button"
            onClick={handleAutoArrange}
            className="h-8 px-3 rounded-full bg-[#F6F5FC] hover:bg-black/[0.06] text-[12px] font-medium text-[#374151] inline-flex items-center gap-1 cursor-pointer"
          >
            <LayoutGrid className="w-3.5 h-3.5" />
            <span>自动整理</span>
          </button>
        </div>

        <div className="flex items-center gap-1.5">
          <span className="text-[11px] text-[#6E6E73] inline-flex items-center gap-1 mr-1">
            {saveState === 'saving' ? (
              <>
                <Loader2 className="w-3 h-3 animate-spin text-[#F97316]" />
                <span>保存中</span>
              </>
            ) : (
              <>
                <Check className="w-3 h-3 text-emerald-600" />
                <span>已保存</span>
              </>
            )}
          </span>

          <button
            type="button"
            title="撤销"
            disabled={undoStack.length === 0}
            onClick={handleUndo}
            className="w-8 h-8 rounded-full bg-[#F6F5FC] hover:bg-black/[0.06] flex items-center justify-center text-[#374151] cursor-pointer disabled:opacity-35"
          >
            <Undo2 className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            title="重做"
            disabled={redoStack.length === 0}
            onClick={handleRedo}
            className="w-8 h-8 rounded-full bg-[#F6F5FC] hover:bg-black/[0.06] flex items-center justify-center text-[#374151] cursor-pointer disabled:opacity-35"
          >
            <Redo2 className="w-3.5 h-3.5" />
          </button>

          <button
            type="button"
            onClick={() => {
              const next = Math.max(0.5, Number((zoom - 0.15).toFixed(2)));
              setZoom(next);
              schedulePersist(nodes, { x: pan.x, y: pan.y, zoom: next });
            }}
            className="w-8 h-8 rounded-full bg-[#F6F5FC] hover:bg-black/[0.06] flex items-center justify-center text-[#374151] cursor-pointer"
          >
            <Minus className="w-3.5 h-3.5" />
          </button>
          <span className="text-[12px] font-medium text-[#4B5563] tabular-nums min-w-[44px] text-center">
            {Math.round(zoom * 100)}%
          </span>
          <button
            type="button"
            onClick={() => {
              const next = Math.min(1.5, Number((zoom + 0.15).toFixed(2)));
              setZoom(next);
              schedulePersist(nodes, { x: pan.x, y: pan.y, zoom: next });
            }}
            className="w-8 h-8 rounded-full bg-[#F6F5FC] hover:bg-black/[0.06] flex items-center justify-center text-[#374151] cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            title="重置画布视图"
            onClick={() => {
              setZoom(1);
              setPan({ x: 32, y: 28 });
              schedulePersist(nodes, { x: 32, y: 28, zoom: 1 });
            }}
            className="w-8 h-8 rounded-full bg-[#F6F5FC] hover:bg-black/[0.06] flex items-center justify-center text-[#374151] cursor-pointer"
          >
            <Maximize2 className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* 选中节点衍生动作条 */}
      {selectedNode && selectedAsset && (
        <div className="rounded-[18px] bg-white border border-[#F97316]/35 px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 shadow-[0_4px_18px_rgba(249,115,22,0.08)]">
          <div className="flex items-center gap-2 min-w-0">
            <img
              src={selectedAsset.file_url}
              alt={selectedAsset.title}
              className="w-7 h-7 rounded-lg object-cover border border-black/[0.08]"
            />
            <span className="text-[12px] font-semibold text-[#1D1D1F] truncate max-w-[180px]">
              {selectedAsset.title}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-1.5 text-[12px]">
            {selectedParentAsset && (
              <button
                type="button"
                onClick={() =>
                  setCompareState({
                    beforeUrl: selectedParentAsset.file_url,
                    afterUrl: selectedAsset.file_url,
                    beforeLabel: selectedParentAsset.title,
                    afterLabel: `${selectedNode.badge} · ${selectedAsset.title}`,
                  })
                }
                className="h-8 px-3 rounded-full bg-[#1D1D1F] hover:bg-black text-white font-medium inline-flex items-center gap-1 cursor-pointer"
              >
                <Columns2 className="w-3.5 h-3.5 text-[#F97316]" />
                <span>对比原图</span>
              </button>
            )}

            <button
              type="button"
              disabled={busyNodeId !== null}
              onClick={() => {
                setBusyNodeId(selectedNode.id);
                comfyMutation.mutate({
                  sourceNode: selectedNode,
                  workflowType: 'remove_background',
                  edgeLabel: '透明去背',
                  projectGroup: selectedAsset.group_name || '灵感画布',
                });
              }}
              className="h-8 px-3 rounded-full bg-[#FFF4ED] hover:bg-[#FFEDD5] text-[#EA580C] font-medium inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
            >
              <Scissors className="w-3.5 h-3.5" />
              <span>一键去背</span>
            </button>

            <button
              type="button"
              disabled={busyNodeId !== null}
              onClick={() => {
                setBusyNodeId(selectedNode.id);
                comfyMutation.mutate({
                  sourceNode: selectedNode,
                  workflowType: 'image_to_3d_turntable',
                  edgeLabel: '多视角图板',
                  projectGroup: selectedAsset.group_name || '灵感画布',
                });
              }}
              className="h-8 px-3 rounded-full bg-[#EEF2FF] hover:bg-[#E0E7FF] text-[#4F46E5] font-medium inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
            >
              <Grid2x2 className="w-3.5 h-3.5" />
              <span>多视角图板</span>
            </button>

            <button
              type="button"
              disabled={busyNodeId !== null}
              onClick={() => {
                setBusyNodeId(selectedNode.id);
                comfyMutation.mutate({
                  sourceNode: selectedNode,
                  workflowType: 'depth_control_render',
                  edgeLabel: '结构重绘',
                  projectGroup: selectedAsset.group_name || '灵感画布',
                });
              }}
              className="h-8 px-3 rounded-full bg-[#ECFDF5] hover:bg-[#D1FAE5] text-[#047857] font-medium inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
            >
              <Box className="w-3.5 h-3.5" />
              <span>结构重绘</span>
            </button>

            <button
              type="button"
              disabled={busyNodeId !== null}
              onClick={() => {
                setBusyNodeId(selectedNode.id);
                variantMutation.mutate({ sourceNode: selectedNode, asset: selectedAsset });
              }}
              className="h-8 px-3 rounded-full bg-[#F6F5FC] hover:bg-black/[0.07] text-[#1D1D1F] font-medium inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
            >
              <Sparkles className="w-3.5 h-3.5 text-[#F97316]" />
              <span>变体出图</span>
            </button>

            <button
              type="button"
              onClick={() => handleSendToFlow(selectedAsset)}
              className="h-8 px-3 rounded-full bg-[#1D1D1F] hover:bg-black text-white font-medium inline-flex items-center gap-1 cursor-pointer"
            >
              <MessageSquare className="w-3.5 h-3.5" />
              <span>转视频</span>
            </button>

            <button
              type="button"
              onClick={() => {
                commitNodes((prev) => prev.filter((n) => n.id !== selectedNode.id));
                setSelectedNodeId(null);
              }}
              className="w-8 h-8 rounded-full hover:bg-red-50 text-[#9CA3AF] hover:text-red-600 flex items-center justify-center cursor-pointer"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* 无限感交互画布区域 */}
      <div
        onPointerDown={handleCanvasPointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerLeave={handlePointerUp}
        onWheel={handleWheel}
        style={{
          backgroundImage: 'radial-gradient(rgba(15,23,42,0.11) 1px, transparent 1px)',
          backgroundSize: `${22 * zoom}px ${22 * zoom}px`,
          backgroundPosition: `${pan.x}px ${pan.y}px`,
        }}
        className="relative w-full h-[580px] rounded-[24px] bg-[#F4F3FA] border border-black/[0.07] overflow-hidden cursor-grab active:cursor-grabbing select-none"
      >
        <div
          style={{
            transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
            transformOrigin: '0 0',
          }}
          className="absolute inset-0"
        >
          {/* SVG 衍生关系贝塞尔连线层 */}
          <svg className="absolute inset-0 w-[3200px] h-[2400px] pointer-events-none overflow-visible">
            <defs>
              <marker
                id="canvas-arrow"
                viewBox="0 0 10 10"
                refX="8"
                refY="5"
                markerWidth="6"
                markerHeight="6"
                orient="auto"
              >
                <path d="M 0 1 L 9 5 L 0 9 z" fill="#F97316" />
              </marker>
            </defs>
            {nodes.map((node) => {
              if (!node.parentNodeId) return null;
              const parent = nodes.find((n) => n.id === node.parentNodeId);
              if (!parent) return null;
              const x1 = parent.x + NODE_W;
              const y1 = parent.y + NODE_H / 2;
              const x2 = node.x;
              const y2 = node.y + NODE_H / 2;
              const cx = (x1 + x2) / 2;
              return (
                <g key={`edge_${node.id}`}>
                  <path
                    d={`M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2 - 4} ${y2}`}
                    fill="none"
                    stroke="#F97316"
                    strokeWidth="2"
                    markerEnd="url(#canvas-arrow)"
                  />
                  {node.edgeLabel && (
                    <text
                      x={cx}
                      y={(y1 + y2) / 2 - 8}
                      textAnchor="middle"
                      fontSize="11"
                      fontWeight="600"
                      fill="#EA580C"
                    >
                      {node.edgeLabel}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>

          {/* 可拖拽媒体节点卡片 */}
          {nodes.map((node) => {
            const asset = assetsById[node.assetId];
            if (!asset) return null;
            const isSelected = selectedNodeId === node.id;
            const isBusy = busyNodeId === node.id;
            return (
              <div
                key={node.id}
                data-canvas-node="true"
                onPointerDown={(e) => handleNodePointerDown(e, node)}
                style={{ left: node.x, top: node.y, width: NODE_W }}
                className={`absolute rounded-[18px] bg-white border overflow-hidden shadow-[0_8px_24px_rgba(15,23,42,0.08)] cursor-move transition-shadow ${
                  isSelected
                    ? 'border-[#F97316] ring-2 ring-[#F97316]/25 shadow-[0_12px_30px_rgba(249,115,22,0.16)]'
                    : 'border-black/[0.08] hover:border-black/20'
                }`}
              >
                <div className="relative h-[160px] bg-[#141519]">
                  <img
                    src={asset.file_url}
                    alt={asset.title}
                    draggable={false}
                    className="w-full h-full object-cover pointer-events-none"
                  />
                  <span className="absolute top-2 left-2 text-[10px] px-2 py-0.5 rounded-full bg-black/60 backdrop-blur-sm text-white font-medium">
                    {node.badge}
                  </span>
                  {isBusy && (
                    <div className="absolute inset-0 bg-black/50 flex items-center justify-center">
                      <Loader2 className="w-6 h-6 text-[#F97316] animate-spin" />
                    </div>
                  )}
                </div>
                <div className="px-3 py-2 flex items-center justify-between gap-2">
                  <span className="text-[12px] font-medium text-[#1D1D1F] truncate">
                    {asset.title}
                  </span>
                  <span className="text-[10px] text-[#8E8E93] shrink-0">
                    {asset.group_name.slice(0, 6)}
                  </span>
                </div>
              </div>
            );
          })}
        </div>

        {nodes.length === 0 && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 text-center">
            <div className="w-12 h-12 rounded-2xl bg-white border border-black/[0.06] flex items-center justify-center text-[#F97316] shadow-xs">
              <Layers className="w-5 h-5" />
            </div>
            <div className="text-[14px] font-semibold text-[#1D1D1F]">添加素材开始画布创作</div>
            <button
              type="button"
              onClick={() => setPickerOpen(true)}
              className="h-9 px-4 rounded-full bg-[#1D1D1F] text-white text-[12px] font-medium cursor-pointer"
            >
              从资产库添加
            </button>
          </div>
        )}
      </div>

      <MediaPickerModal
        open={pickerOpen}
        sessionId={null}
        sessionTitle={activeBoard?.title || '灵感画布'}
        assets={assets}
        attachedAssetIds={nodes.map((n) => n.assetId)}
        isUploading={isUploading}
        onClose={() => setPickerOpen(false)}
        onUploadFiles={handleUploadFiles}
        onToggleAttach={(asset) => {
          commitNodes((prev) => {
            if (prev.some((n) => n.assetId === asset.id)) {
              return prev.filter((n) => n.assetId !== asset.id);
            }
            return [
              ...prev,
              {
                id: `node_${asset.id}_${Date.now()}`,
                assetId: asset.id,
                x: 60 + (prev.length % 3) * 280,
                y: 40 + Math.floor(prev.length / 3) * 260,
                badge: asset.kind === 'generated_image' ? '生成图' : '参考图',
              },
            ];
          });
        }}
      />

      <ImageCompareModal
        open={Boolean(compareState)}
        beforeUrl={compareState?.beforeUrl || ''}
        afterUrl={compareState?.afterUrl || ''}
        beforeLabel={compareState?.beforeLabel}
        afterLabel={compareState?.afterLabel}
        onClose={() => setCompareState(null)}
      />
    </div>
  );
}
