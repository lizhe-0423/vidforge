import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  ArrowRight,
  ArrowUp,
  AtSign,
  Brain,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clapperboard,
  Columns2,
  Download,
  Film,
  Image as ImageIcon,
  Layers,
  Loader2,
  Maximize2,
  Mic,
  Palette,
  PanelRightClose,
  PanelRightOpen,
  Pencil,
  Plus,
  RotateCw,
  SlidersHorizontal,
  Trash2,
  Video,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';

import { api } from '../api/client';
import { MediaPickerModal } from '../components/flow/MediaPickerModal';
import { ModelSettingsModal } from '../components/flow/ModelSettingsModal';
import { ImageCompareModal } from '../components/ImageCompareModal';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type {
  AgentExecutionStep,
  AssetItem,
  BrandKitItem,
  FlowSession,
  ImageProviderMeta,
  ProviderMeta,
  VoiceMeta,
} from '../types/vidforge';

interface FlowPageProps {
  assets: AssetItem[];
  providers: ProviderMeta[];
  imageProviders: ImageProviderMeta[];
  voices: VoiceMeta[];
  brandKits: BrandKitItem[];
}

const QUICK_STARTERS = [
  {
    icon: Layers,
    tint: 'bg-[#FFF4ED] text-[#EA580C]',
    label: '多视角 3D 建模与环绕视频',
    prompt:
      '提取上传图片中的全部结构细节，先帮我生成 2 张正反互补视角的影棚写实 3D 建模图，再自动基于建模图制作 10 秒 360° 全景匀速旋转展示视频。',
  },
  {
    icon: ImageIcon,
    tint: 'bg-[#EEF2FF] text-[#4F46E5]',
    label: '延伸多角度高清概念图',
    prompt:
      '保持参考图中的主体结构与质感完全一致，帮我生成前右 3/4 视角与细节特写两张高清商业概念图。',
  },
  {
    icon: Video,
    tint: 'bg-[#ECFDF5] text-[#059669]',
    label: '制作沉浸短片与解说配音',
    prompt:
      '围绕上传的参考素材打造一条电影级沉浸质感展示视频，强调材质光泽与近景细节，并配一段简洁专业的中文讲解配音。',
  },
];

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

export function FlowPage({
  assets,
  providers,
  imageProviders,
  voices,
  brandKits,
}: FlowPageProps) {
  const queryClient = useQueryClient();
  const {
    activeFlowSessionId,
    setActiveFlowSessionId,
    setActiveProjectId,
    setActivePage,
    showToast,
  } = useWorkspaceStore();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const feedEndRef = useRef<HTMLDivElement | null>(null);

  const [inputText, setInputText] = useState('');
  const [attachedAssetIds, setAttachedAssetIds] = useState<string[]>([]);
  const [mediaModalOpen, setMediaModalOpen] = useState(false);
  const [settingsModalOpen, setSettingsModalOpen] = useState(false);
  const [sessionMenuOpen, setSessionMenuOpen] = useState(false);
  const [renamingSession, setRenamingSession] = useState(false);
  const [renameTitle, setRenameTitle] = useState('');
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [drawerFilter, setDrawerFilter] = useState<'all' | 'image' | 'video'>('all');
  const [compareState, setCompareState] = useState<{
    beforeUrl: string;
    afterUrl: string;
    beforeLabel: string;
    afterLabel: string;
  } | null>(null);
  const [lightboxUrl, setLightboxUrl] = useState<string | null>(null);
  const [expandedTraces, setExpandedTraces] = useState<Record<string, boolean>>({});
  const [isDragging, setIsDragging] = useState(false);

  // 实时流式执行状态
  const [isStreaming, setIsStreaming] = useState(false);
  const [pendingUserText, setPendingUserText] = useState<string | null>(null);
  const [pendingUserAssets, setPendingUserAssets] = useState<string[]>([]);
  const [liveSteps, setLiveSteps] = useState<AgentExecutionStep[]>([]);
  const [liveElapsedSec, setLiveElapsedSec] = useState(0);
  const [isUploadingFiles, setIsUploadingFiles] = useState(false);

  const sessionsQuery = useQuery({
    queryKey: ['flow-sessions'],
    queryFn: api.listFlowSessions,
  });

  const sessions = sessionsQuery.data ?? [];

  useEffect(() => {
    if (!activeFlowSessionId && sessions.length > 0) {
      setActiveFlowSessionId(sessions[0].id);
    }
  }, [activeFlowSessionId, sessions, setActiveFlowSessionId]);

  const activeSession: FlowSession | null = useMemo(
    () => sessions.find((s) => s.id === activeFlowSessionId) || sessions[0] || null,
    [sessions, activeFlowSessionId]
  );

  useEffect(() => {
    if (!isStreaming) {
      setLiveElapsedSec(0);
      return;
    }
    const started = Date.now();
    const timer = setInterval(() => {
      setLiveElapsedSec(Math.max(1, Math.round((Date.now() - started) / 1000)));
    }, 500);
    return () => clearInterval(timer);
  }, [isStreaming]);

  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [activeSession?.messages.length, liveSteps.length, isStreaming]);

  const createSessionMutation = useMutation({
    mutationFn: api.createFlowSession,
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ['flow-sessions'] });
      setActiveFlowSessionId(created.id);
      setAttachedAssetIds([]);
      setInputText('');
      setSessionMenuOpen(false);
      showToast('已新建对话空间');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const deleteSessionMutation = useMutation({
    mutationFn: api.deleteFlowSession,
    onSuccess: (_, deletedId) => {
      queryClient.invalidateQueries({ queryKey: ['flow-sessions'] });
      if (activeFlowSessionId === deletedId) {
        setActiveFlowSessionId(null);
      }
      showToast('已移除对话');
    },
  });

  const updateSettingsMutation = useMutation({
    mutationFn: ({
      sessionId,
      patch,
    }: {
      sessionId: string;
      patch: Parameters<typeof api.updateFlowSettings>[1];
    }) => api.updateFlowSettings(sessionId, patch),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['flow-sessions'] });
      setSettingsModalOpen(false);
      showToast('默认生成设置已保存');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const promoteMutation = useMutation({
    mutationFn: (sessionId: string) =>
      api.promoteFlowSession(sessionId, { language: '中文', variant_count: 3 }),
    onSuccess: (proj) => {
      queryClient.invalidateQueries({ queryKey: ['projects'] });
      queryClient.invalidateQueries({ queryKey: ['flow-sessions'] });
      setActiveProjectId(proj.id);
      setActivePage('studio');
      showToast('已进入四步制片台，可继续加字幕与导出多变体');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const ensureSessionId = async (): Promise<string> => {
    if (activeSession) return activeSession.id;
    const created = await api.createFlowSession({});
    queryClient.invalidateQueries({ queryKey: ['flow-sessions'] });
    setActiveFlowSessionId(created.id);
    return created.id;
  };

  const handleUploadFiles = async (files: File[]) => {
    if (files.length === 0) return;
    setIsUploadingFiles(true);
    try {
      const sid = await ensureSessionId();
      const uploadedIds: string[] = [];
      for (const file of files) {
        const isVideo = file.type.startsWith('video/');
        const baseName = file.name.replace(/\.[^.]+$/, '') || '参考素材';
        const created = await api.uploadAsset({
          file,
          groupName: activeSession?.title || '对话创作素材',
          tagHandle: baseName.slice(0, 12),
          title: file.name,
          kind: isVideo ? 'real_clip' : 'product_image',
          category: '',
          sessionId: sid,
        });
        uploadedIds.push(created.id);
      }
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['flow-sessions'] });
      setAttachedAssetIds((prev) => Array.from(new Set([...prev, ...uploadedIds])));
      showToast(`已添加 ${uploadedIds.length} 项参考媒体`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : '素材上传失败');
    } finally {
      setIsUploadingFiles(false);
    }
  };

  const handleSend = async (overrideText?: string) => {
    const textToSend = (overrideText ?? inputText).trim();
    if (!textToSend || isStreaming) return;

    const currentAttached = [...attachedAssetIds];
    setInputText('');
    setPendingUserText(textToSend);
    setPendingUserAssets(currentAttached);
    setLiveSteps([]);
    setIsStreaming(true);

    try {
      const sid = await ensureSessionId();
      await api.streamFlowMessage(
        sid,
        {
          text: textToSend,
          attached_asset_ids: currentAttached,
          deep_thinking: activeSession?.settings.deep_thinking ?? true,
        },
        (evt) => {
          if (evt.type === 'step_started' && evt.step) {
            const incoming = evt.step;
            setLiveSteps((prev) => [
              ...prev,
              {
                id: incoming.id || `tmp_${Date.now()}`,
                tool_name: incoming.tool_name || 'analyze_assets',
                label: incoming.label || '正在执行',
                status: 'running',
                elapsed_sec: 0,
                summary: '',
                output_assets: [],
              },
            ]);
          } else if (evt.type === 'asset_created') {
            queryClient.invalidateQueries({ queryKey: ['assets'] });
          } else if (evt.type === 'step_completed' && evt.step) {
            const finished = evt.step as AgentExecutionStep;
            setLiveSteps((prev) => {
              const idx = prev.findIndex((s) => s.id === finished.id);
              if (idx === -1) return [...prev, finished];
              const next = [...prev];
              next[idx] = finished;
              return next;
            });
          } else if (evt.type === 'session_updated' && evt.session) {
            const updatedSession = evt.session;
            queryClient.setQueryData<FlowSession[]>(['flow-sessions'], (old) => {
              const list = old ?? [];
              const exists = list.some((s) => s.id === updatedSession.id);
              return exists
                ? list.map((s) => (s.id === updatedSession.id ? updatedSession : s))
                : [updatedSession, ...list];
            });
            queryClient.invalidateQueries({ queryKey: ['flow-sessions'] });
            queryClient.invalidateQueries({ queryKey: ['assets'] });
          }
        }
      );
      setAttachedAssetIds([]);
    } catch (err) {
      showToast(err instanceof Error ? err.message : '执行失败');
    } finally {
      setIsStreaming(false);
      setPendingUserText(null);
      setPendingUserAssets([]);
      setLiveSteps([]);
    }
  };

  const assetsById = useMemo(
    () => Object.fromEntries(assets.map((a) => [a.id, a])),
    [assets]
  );

  const sessionAssets = useMemo(() => {
    if (!activeSession) return [];
    const bySession = assets.filter((a) => a.metadata?.session_id === activeSession.id);
    const referencedIds = new Set<string>();
    for (const m of activeSession.messages) {
      for (const aid of m.attached_asset_ids) referencedIds.add(aid);
      for (const step of m.steps) {
        for (const out of step.output_assets) referencedIds.add(out.id);
      }
    }
    const mergedMap = new Map<string, AssetItem>();
    for (const a of bySession) mergedMap.set(a.id, a);
    for (const aid of referencedIds) {
      if (assetsById[aid]) mergedMap.set(aid, assetsById[aid]);
    }
    return Array.from(mergedMap.values());
  }, [assets, activeSession, assetsById]);

  const sessionAssetsCount = sessionAssets.length || activeSession?.asset_count || 0;

  const drawerAssets = useMemo(() => {
    const source = sessionAssets.length > 0 ? sessionAssets : assets.slice(0, 12);
    if (drawerFilter === 'image') return source.filter(isImageAsset);
    if (drawerFilter === 'video') return source.filter(isVideoAsset);
    return source;
  }, [sessionAssets, assets, drawerFilter]);

  const handleSaveSessionRename = () => {
    if (!activeSession || !renameTitle.trim()) {
      setRenamingSession(false);
      return;
    }
    updateSettingsMutation.mutate({
      sessionId: activeSession.id,
      patch: { title: renameTitle.trim() },
    });
    setRenamingSession(false);
  };

  const handleCompareImage = (target: AssetItem) => {
    const images = (sessionAssets.length > 0 ? sessionAssets : assets).filter(isImageAsset);
    const reference =
      images.find((img) => img.id !== target.id && img.kind === 'product_image') ||
      images.find((img) => img.id !== target.id);
    if (!reference) {
      setLightboxUrl(target.file_url);
      return;
    }
    setCompareState({
      beforeUrl: reference.file_url,
      afterUrl: target.file_url,
      beforeLabel: reference.title,
      afterLabel: target.title,
    });
  };

  const currentSettings = activeSession?.settings ?? {
    image_provider_id: imageProviders[0]?.id || 'local_image',
    image_aspect_ratio: '16:9' as const,
    image_count: 2,
    video_provider_id: providers[0]?.id || 'local_studio',
    video_aspect_ratio: '16:9' as const,
    video_duration_sec: 10,
    video_count: 1,
    voice_id: voices[0]?.id || 'zh-CN-YunxiNeural',
    deep_thinking: true,
    brand_kit_id: null,
  };

  const currentImgName =
    imageProviders.find((p) => p.id === currentSettings.image_provider_id)?.name || '默认生图';
  const currentVidName =
    providers.find((p) => p.id === currentSettings.video_provider_id)?.name || '默认视频';

  const toggleAttachAsset = (asset: AssetItem) => {
    setAttachedAssetIds((prev) =>
      prev.includes(asset.id) ? prev.filter((id) => id !== asset.id) : [...prev, asset.id]
    );
  };

  const handleQuoteAsset = (asset: AssetItem) => {
    setAttachedAssetIds((prev) => (prev.includes(asset.id) ? prev : [...prev, asset.id]));
    showToast(`已引用「${asset.title}」`);
  };

  const hasConversation = Boolean(activeSession && activeSession.messages.length > 0) || isStreaming;

  const renderStepMedia = (step: AgentExecutionStep) => {
    const imageOutputs = step.output_assets.filter(isImageAsset);
    const videoOutputs = step.output_assets.filter(isVideoAsset);
    const audioOutputs = step.output_assets.filter((a) => a.kind === 'generated_audio');

    if (step.status === 'failed' && step.error_message) {
      return (
        <div
          key={step.id}
          className="rounded-2xl bg-red-50/80 border border-red-200/80 px-4 py-3 text-[12px] text-red-700"
        >
          {step.label}：{step.error_message}
        </div>
      );
    }

    if (
      step.status === 'running' &&
      imageOutputs.length === 0 &&
      videoOutputs.length === 0 &&
      audioOutputs.length === 0
    ) {
      return (
        <div
          key={step.id}
          className="inline-flex items-center gap-2 text-[12px] text-[#6E6E73] py-1"
        >
          <Loader2 className="w-3.5 h-3.5 text-[#F97316] animate-spin" />
          <span>
            {step.label} · {liveElapsedSec} 秒
          </span>
        </div>
      );
    }

    return (
      <div key={step.id} className="space-y-3">
        {step.tool_name === 'analyze_assets' && step.summary && (
          <p className="text-[14px] leading-[1.75] text-[#27272A]">{step.summary}</p>
        )}

        {/* 无框线画廊级双栏图片 */}
        {imageOutputs.length > 0 && (
          <div
            className={`grid gap-3.5 ${
              imageOutputs.length === 1 ? 'grid-cols-1 max-w-[480px]' : 'grid-cols-1 sm:grid-cols-2'
            }`}
          >
            {imageOutputs.map((img) => {
              const viewTag =
                typeof img.metadata?.view_label === 'string' ? img.metadata.view_label : img.title;
              return (
                <div
                  key={img.id}
                  className="group relative rounded-[20px] overflow-hidden bg-[#141519] shadow-[0_10px_28px_rgba(15,23,42,0.09)] aspect-video"
                >
                  <img
                    src={img.file_url}
                    alt={img.title}
                    onClick={() => setLightboxUrl(img.file_url)}
                    className="w-full h-full object-cover cursor-zoom-in transition-transform duration-300 group-hover:scale-[1.02]"
                  />
                  <span className="opacity-0 group-hover:opacity-100 transition-opacity absolute top-3 left-3 px-2.5 py-1 rounded-full bg-black/55 backdrop-blur-md text-[11px] font-medium text-white">
                    {viewTag}
                  </span>
                  <div className="opacity-0 group-hover:opacity-100 transition-opacity absolute bottom-3 right-3 flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => setLightboxUrl(img.file_url)}
                      className="w-8 h-8 rounded-full bg-black/55 hover:bg-black/75 backdrop-blur-md text-white flex items-center justify-center cursor-pointer"
                      title="查看大图"
                    >
                      <Maximize2 className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleQuoteAsset(img)}
                      className="h-8 px-3 rounded-full bg-white/95 hover:bg-white text-[#1D1D1F] text-[11px] font-semibold shadow-sm cursor-pointer"
                    >
                      引用
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* 无框线影院级视频预览 */}
        {videoOutputs.length > 0 && (
          <div className="space-y-3">
            {videoOutputs.map((vid) => (
              <div
                key={vid.id}
                className="group relative rounded-[22px] overflow-hidden bg-[#101114] shadow-[0_14px_38px_rgba(15,23,42,0.12)]"
              >
                <video
                  src={vid.file_url}
                  controls
                  playsInline
                  className="w-full max-h-[420px] object-contain bg-black block"
                />
                <div className="opacity-0 group-hover:opacity-100 transition-opacity absolute top-3 right-3 flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => handleQuoteAsset(vid)}
                    className="h-8 px-3 rounded-full bg-black/60 hover:bg-black/80 backdrop-blur-md text-white text-[11px] font-medium cursor-pointer"
                  >
                    引用
                  </button>
                  <a
                    href={vid.file_url}
                    download
                    className="h-8 px-3 rounded-full bg-white/95 hover:bg-white text-[#1D1D1F] text-[11px] font-semibold inline-flex items-center gap-1 shadow-sm"
                  >
                    <Download className="w-3 h-3" />
                    <span>下载</span>
                  </a>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* 轻量悬浮语音条 */}
        {audioOutputs.length > 0 && (
          <div className="space-y-2">
            {audioOutputs.map((aud) => (
              <div
                key={aud.id}
                className="inline-flex flex-wrap items-center gap-3 rounded-full bg-white border border-black/[0.06] pl-3.5 pr-2 py-1.5 shadow-[0_2px_10px_rgba(15,23,42,0.04)]"
              >
                <span className="inline-flex items-center gap-1.5 text-[12px] font-medium text-[#1D1D1F]">
                  <Mic className="w-3.5 h-3.5 text-emerald-600" />
                  {aud.title}
                </span>
                <audio src={aud.file_url} controls className="h-8 w-[240px]" />
              </div>
            ))}
          </div>
        )}
      </div>
    );
  };

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setIsDragging(true);
      }}
      onDragLeave={() => setIsDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setIsDragging(false);
        const dropped = Array.from(e.dataTransfer.files || []);
        if (dropped.length > 0) handleUploadFiles(dropped);
      }}
      className="relative flex flex-col h-[calc(100vh-48px)] md:h-screen w-full overflow-hidden"
    >
      {/* 顶部极简单行控制条 */}
      <div className="shrink-0 h-14 px-4 md:px-8 flex items-center justify-between gap-3 z-20">
        <div className="relative flex items-center gap-1.5 min-w-0">
          {renamingSession && activeSession ? (
            <input
              autoFocus
              value={renameTitle}
              onChange={(e) => setRenameTitle(e.target.value)}
              onBlur={handleSaveSessionRename}
              onKeyDown={(e) => {
                if (e.key === 'Enter') handleSaveSessionRename();
                if (e.key === 'Escape') setRenamingSession(false);
              }}
              className="h-8 px-3 rounded-full bg-white border border-[#F97316] text-[12px] font-medium text-[#1D1D1F] outline-none w-[200px]"
            />
          ) : (
            <>
              <button
                type="button"
                onClick={() => setSessionMenuOpen((v) => !v)}
                className="h-8 px-3 rounded-full bg-white/85 hover:bg-white border border-black/[0.06] text-[12px] font-medium text-[#1D1D1F] inline-flex items-center gap-1.5 max-w-[220px] shadow-[0_1px_3px_rgba(0,0,0,0.03)] cursor-pointer"
              >
                <span className="truncate">{activeSession?.title || '新建对话'}</span>
                <ChevronDown className="w-3.5 h-3.5 text-[#8E8E93] shrink-0" />
              </button>

              {activeSession && (
                <button
                  type="button"
                  title="重命名对话"
                  onClick={() => {
                    setRenameTitle(activeSession.title);
                    setRenamingSession(true);
                  }}
                  className="w-8 h-8 rounded-full bg-white/80 hover:bg-white border border-black/[0.06] text-[#6B7280] hover:text-[#1D1D1F] flex items-center justify-center shadow-[0_1px_3px_rgba(0,0,0,0.03)] cursor-pointer"
                >
                  <Pencil className="w-3 h-3" />
                </button>
              )}
            </>
          )}

          <button
            type="button"
            disabled={createSessionMutation.isPending}
            onClick={() => createSessionMutation.mutate({})}
            title="新建对话"
            className="w-8 h-8 rounded-full bg-white/80 hover:bg-white border border-black/[0.06] text-[#4B5563] hover:text-[#1D1D1F] flex items-center justify-center shadow-[0_1px_3px_rgba(0,0,0,0.03)] cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
          </button>

          {sessionMenuOpen && (
            <>
              <div
                className="fixed inset-0 z-20"
                onClick={() => setSessionMenuOpen(false)}
              />
              <div className="vf-popover absolute left-0 top-10 z-30 w-[270px] rounded-2xl p-2 space-y-1">
                <div className="px-2.5 py-1 text-[11px] font-medium text-[#8E8E93]">
                  历史创作空间
                </div>
                <div className="max-h-[260px] overflow-y-auto space-y-0.5">
                  {sessions.map((s) => {
                    const active = activeSession?.id === s.id;
                    return (
                      <div
                        key={s.id}
                        onClick={() => {
                          setActiveFlowSessionId(s.id);
                          setSessionMenuOpen(false);
                        }}
                        className={`group px-2.5 py-2 rounded-xl flex items-center justify-between gap-2 cursor-pointer ${
                          active
                            ? 'bg-[#FFF4ED] text-[#EA580C]'
                            : 'text-[#374151] hover:bg-[#F6F5FC]'
                        }`}
                      >
                        <div className="min-w-0">
                          <div className="text-[12px] font-medium truncate">{s.title}</div>
                          <div className="text-[10px] opacity-65 tabular-nums">
                            {Math.floor(s.messages.length / 2)} 轮 · {s.asset_count} 项媒体
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            deleteSessionMutation.mutate(s.id);
                          }}
                          className="opacity-0 group-hover:opacity-100 w-6 h-6 rounded-lg hover:bg-red-50 text-[#9CA3AF] hover:text-red-600 flex items-center justify-center cursor-pointer"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      </div>
                    );
                  })}
                  {sessions.length === 0 && (
                    <div className="px-2.5 py-3 text-[11px] text-[#9CA3AF]">暂无历史对话</div>
                  )}
                </div>
              </div>
            </>
          )}
        </div>

        <div className="relative flex items-center gap-2">
          {brandKits.length > 0 && (
            <div className="hidden sm:inline-flex items-center gap-1.5 h-8 px-2.5 rounded-full bg-white/85 border border-black/[0.06] shadow-[0_1px_3px_rgba(0,0,0,0.03)]">
              <Palette className="w-3.5 h-3.5 text-[#F97316] shrink-0" />
              <select
                value={currentSettings.brand_kit_id || ''}
                onChange={async (e) => {
                  const sid = await ensureSessionId();
                  updateSettingsMutation.mutate({
                    sessionId: sid,
                    patch: { brand_kit_id: e.target.value },
                  });
                }}
                className="bg-transparent text-[12px] font-medium text-[#1D1D1F] outline-none cursor-pointer max-w-[132px]"
              >
                <option value="">不绑定定妆卡</option>
                {brandKits.map((kit) => (
                  <option key={kit.id} value={kit.id}>
                    {kit.name}
                  </option>
                ))}
              </select>
            </div>
          )}

          <button
            type="button"
            onClick={() => setMediaModalOpen(true)}
            className="h-8 px-3 rounded-full bg-white/85 hover:bg-white border border-black/[0.06] text-[12px] font-medium text-[#374151] inline-flex items-center gap-1.5 shadow-[0_1px_3px_rgba(0,0,0,0.03)] cursor-pointer"
          >
            <Layers className="w-3.5 h-3.5 text-[#F97316]" />
            <span>所有媒体</span>
            {sessionAssetsCount > 0 && (
              <span className="text-[11px] text-[#8E8E93] tabular-nums">{sessionAssetsCount}</span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setDrawerOpen((v) => !v)}
            className={`h-8 px-3 rounded-full border text-[12px] font-medium inline-flex items-center gap-1.5 shadow-[0_1px_3px_rgba(0,0,0,0.03)] cursor-pointer ${
              drawerOpen
                ? 'bg-[#FFF4ED] border-[#FDBA74] text-[#EA580C]'
                : 'bg-white/85 hover:bg-white border-black/[0.06] text-[#374151]'
            }`}
          >
            {drawerOpen ? (
              <PanelRightClose className="w-3.5 h-3.5" />
            ) : (
              <PanelRightOpen className="w-3.5 h-3.5" />
            )}
            <span className="hidden md:inline">产物抽屉</span>
          </button>

          {activeSession && activeSession.messages.length > 0 && (
            <button
              type="button"
              disabled={promoteMutation.isPending}
              onClick={() => promoteMutation.mutate(activeSession.id)}
              className="h-8 px-3.5 rounded-full bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center gap-1.5 shadow-xs cursor-pointer disabled:opacity-50"
            >
              {promoteMutation.isPending ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Clapperboard className="w-3.5 h-3.5 text-[#F97316]" />
              )}
              <span>精剪出片</span>
            </button>
          )}
        </div>
      </div>

      {/* 主体区：左侧对话列（含底部悬浮输入栏）+ 右侧可折叠产物抽屉 */}
      <div className="flex-1 flex min-h-0 overflow-hidden">
        <div className="relative flex-1 flex flex-col min-w-0 min-h-0">
          {/* 中央纯净留白画布 */}
          <div className="flex-1 overflow-y-auto px-4 md:px-8 pb-44 min-w-0">
        {!hasConversation ? (
          <div className="min-h-full max-w-[640px] mx-auto flex flex-col items-center justify-center py-10 space-y-7">
            <h1 className="text-[28px] md:text-[32px] font-semibold tracking-[-0.03em] text-[#1D1D1F] text-center">
              开始制作视频
            </h1>

            <div className="w-full max-w-[380px] space-y-2">
              {QUICK_STARTERS.map((item) => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.label}
                    type="button"
                    onClick={() => setInputText(item.prompt)}
                    className="vf-card-hover w-full px-3.5 py-2.5 rounded-2xl bg-white/90 hover:bg-white border border-black/[0.05] flex items-center gap-3 text-left cursor-pointer"
                  >
                    <span
                      className={`w-8 h-8 rounded-xl ${item.tint} flex items-center justify-center shrink-0`}
                    >
                      <Icon className="w-4 h-4" />
                    </span>
                    <span className="text-[13px] font-medium text-[#27272A] flex-1 truncate">
                      {item.label}
                    </span>
                    <ArrowRight className="w-3.5 h-3.5 text-[#C7C7CC] shrink-0" />
                  </button>
                );
              })}
            </div>
          </div>
        ) : (
          <div className="max-w-[760px] mx-auto pt-4 space-y-9">
            {(activeSession?.messages || []).map((msg, msgIndex) => {
              if (msg.role === 'user') {
                const thumbs = msg.attached_asset_ids
                  .map((id) => assetsById[id])
                  .filter(Boolean);
                return (
                  <div key={msg.id} className="flex justify-end">
                    <div className="max-w-[78%] rounded-[22px] rounded-tr-[6px] bg-white border border-black/[0.06] shadow-[0_2px_12px_rgba(15,23,42,0.04)] px-4 py-3 space-y-2.5">
                      {thumbs.length > 0 && (
                        <div className="flex items-center -space-x-2">
                          {thumbs.slice(0, 4).map((a) => (
                            <div
                              key={a.id}
                              className="w-10 h-10 rounded-xl overflow-hidden bg-[#18181B] ring-2 ring-white shrink-0 flex items-center justify-center"
                            >
                              {isImageAsset(a) ? (
                                <img
                                  src={a.file_url}
                                  alt={a.title}
                                  className="w-full h-full object-cover"
                                />
                              ) : (
                                <Film className="w-4 h-4 text-white/80" />
                              )}
                            </div>
                          ))}
                          {thumbs.length > 4 && (
                            <span className="h-10 px-2.5 rounded-xl bg-[#F6F5FC] ring-2 ring-white text-[11px] font-semibold text-[#4B5563] flex items-center">
                              +{thumbs.length - 4}
                            </span>
                          )}
                        </div>
                      )}
                      <div className="text-[14px] leading-[1.65] text-[#1D1D1F] whitespace-pre-wrap">
                        {msg.text}
                      </div>
                    </div>
                  </div>
                );
              }

              const traceOpen = Boolean(expandedTraces[msg.id]);

              return (
                <div key={msg.id} className="space-y-4">
                  {/* 顶部极简折叠耗时行（参考 Flow 运行时长交互） */}
                  <div className="space-y-2">
                    <button
                      type="button"
                      onClick={() =>
                        setExpandedTraces((prev) => ({ ...prev, [msg.id]: !prev[msg.id] }))
                      }
                      className="inline-flex items-center gap-1.5 text-[12px] text-[#8E8E93] hover:text-[#1D1D1F] transition-colors cursor-pointer"
                    >
                      <span>运行时长 {msg.total_elapsed_sec} 秒</span>
                      {traceOpen ? (
                        <ChevronUp className="w-3.5 h-3.5" />
                      ) : (
                        <ChevronDown className="w-3.5 h-3.5" />
                      )}
                    </button>

                    {traceOpen && (
                      <div className="rounded-2xl bg-white/75 border border-black/[0.05] px-3.5 py-2.5 space-y-1.5 text-[12px] text-[#4B5563]">
                        {msg.steps.map((s) => (
                          <div key={s.id} className="flex items-center justify-between gap-2">
                            <span className="inline-flex items-center gap-1.5 truncate">
                              <CheckCircle2
                                className={`w-3.5 h-3.5 shrink-0 ${
                                  s.status === 'failed' ? 'text-red-500' : 'text-emerald-500'
                                }`}
                              />
                              <span className="truncate">{s.label}</span>
                            </span>
                            <span className="text-[11px] text-[#8E8E93] tabular-nums shrink-0">
                              {s.elapsed_sec} 秒
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* 无框线直铺的文字与画廊级图视产物 */}
                  {msg.steps.map(renderStepMedia)}

                  {/* 简洁交付摘要与一键追问 */}
                  <div className="pt-1 space-y-2.5">
                    {msg.highlights.length > 0 && (
                      <ul className="space-y-1 text-[13px] leading-relaxed text-[#52525B] list-disc pl-4">
                        {msg.highlights.slice(0, 3).map((item, idx) => (
                          <li key={idx}>{item}</li>
                        ))}
                      </ul>
                    )}

                    <div className="flex flex-wrap items-center gap-2 pt-0.5 text-[11px] text-[#8E8E93] tabular-nums">
                      <span className="inline-flex items-center gap-1 text-emerald-600 font-medium">
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        已完成
                      </span>
                      <span>·</span>
                      <span>
                        {[
                          msg.generated_image_count > 0
                            ? `${msg.generated_image_count} 张图片`
                            : null,
                          msg.generated_video_count > 0
                            ? `${msg.generated_video_count} 个视频`
                            : null,
                          msg.generated_audio_count > 0
                            ? `${msg.generated_audio_count} 段配音`
                            : null,
                          `${msg.total_elapsed_sec} 秒`,
                        ]
                          .filter(Boolean)
                          .join(' · ')}
                      </span>
                      {(() => {
                        const prevUser = activeSession?.messages[msgIndex - 1];
                        if (!prevUser || prevUser.role !== 'user') return null;
                        return (
                          <button
                            type="button"
                            disabled={isStreaming}
                            onClick={() => handleSend(prevUser.text)}
                            className="ml-1 inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-white hover:bg-[#FFF4ED] border border-black/[0.07] text-[#4B5563] hover:text-[#EA580C] cursor-pointer disabled:opacity-40"
                          >
                            <RotateCw className="w-3 h-3" />
                            <span>重新生成</span>
                          </button>
                        );
                      })()}
                    </div>

                    {msg.follow_up_suggestions.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                        {msg.follow_up_suggestions.map((sug) => (
                          <button
                            key={sug}
                            type="button"
                            onClick={() => handleSend(sug)}
                            className="px-3 py-1.5 rounded-full bg-white/85 hover:bg-white border border-black/[0.06] hover:border-[#FDBA74] text-[12px] text-[#4B5563] hover:text-[#EA580C] transition-all cursor-pointer"
                          >
                            {sug}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}

            {/* 实时流式运行态 */}
            {isStreaming && pendingUserText && (
              <div className="space-y-4">
                <div className="flex justify-end">
                  <div className="max-w-[78%] rounded-[22px] rounded-tr-[6px] bg-white border border-black/[0.06] px-4 py-3 space-y-2 shadow-[0_2px_12px_rgba(15,23,42,0.04)]">
                    {pendingUserAssets.length > 0 && (
                      <div className="flex items-center -space-x-2">
                        {pendingUserAssets.slice(0, 4).map((aid) => {
                          const a = assetsById[aid];
                          if (!a) return null;
                          return (
                            <div
                              key={aid}
                              className="w-9 h-9 rounded-xl overflow-hidden bg-[#18181B] ring-2 ring-white"
                            >
                              {isImageAsset(a) ? (
                                <img
                                  src={a.file_url}
                                  alt={a.title}
                                  className="w-full h-full object-cover"
                                />
                              ) : (
                                <Film className="w-4 h-4 m-2.5 text-white/80" />
                              )}
                            </div>
                          );
                        })}
                      </div>
                    )}
                    <div className="text-[14px] leading-[1.65] text-[#1D1D1F]">
                      {pendingUserText}
                    </div>
                  </div>
                </div>

                {liveSteps.length > 0 ? (
                  <div className="space-y-4">{liveSteps.map(renderStepMedia)}</div>
                ) : (
                  <div className="inline-flex items-center gap-2 text-[12px] text-[#6E6E73]">
                    <Loader2 className="w-3.5 h-3.5 text-[#F97316] animate-spin" />
                    <span>正在分析素材并编排工具 · {liveElapsedSec} 秒</span>
                  </div>
                )}
              </div>
            )}

            <div ref={feedEndRef} />
          </div>
        )}
          </div>

          {/* 底部渐隐悬浮胶囊输入栏：零通栏硬分割线，且随右侧抽屉自动让位 */}
          <div className="pointer-events-none absolute inset-x-0 bottom-0 px-4 md:px-8 pt-8 pb-5 bg-gradient-to-t from-[#F6F5FC] via-[#F6F5FC]/95 to-transparent">
            <div
              className={`pointer-events-auto vf-composer max-w-[760px] mx-auto rounded-[28px] px-4 pt-3 pb-2.5 space-y-2 ${
                isDragging ? 'ring-2 ring-[#F97316]' : ''
              }`}
            >
              {/* 紧凑方形缩略图条（参考 Flow 输入框顶部缩略图预览） */}
              {attachedAssetIds.length > 0 && (
                <div className="flex items-center gap-2 overflow-x-auto no-scrollbar pb-1">
                  {attachedAssetIds.map((aid) => {
                    const asset = assetsById[aid];
                    if (!asset) return null;
                    return (
                      <div
                        key={aid}
                        title={asset.title}
                        className="group relative w-12 h-12 rounded-xl overflow-hidden bg-[#18181B] border border-black/[0.08] shrink-0 flex items-center justify-center"
                      >
                        {isImageAsset(asset) ? (
                          <img
                            src={asset.file_url}
                            alt={asset.title}
                            className="w-full h-full object-cover"
                          />
                        ) : isVideoAsset(asset) ? (
                          <Film className="w-4 h-4 text-white/85" />
                        ) : (
                          <Mic className="w-4 h-4 text-[#F97316]" />
                        )}
                        <button
                          type="button"
                          onClick={() =>
                            setAttachedAssetIds((prev) => prev.filter((id) => id !== aid))
                          }
                          className="absolute top-0.5 right-0.5 w-4 h-4 rounded-full bg-black/70 hover:bg-black text-white flex items-center justify-center cursor-pointer"
                        >
                          <X className="w-2.5 h-2.5" />
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}

              <textarea
                rows={2}
                value={inputText}
                onChange={(e) => {
                  const val = e.target.value;
                  setInputText(val);
                  if (val.endsWith('@')) {
                    setMediaModalOpen(true);
                  }
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    handleSend();
                  }
                }}
                placeholder="输入创意，或键入 @ 引用媒体"
                className="w-full bg-transparent text-[14px] text-[#1D1D1F] placeholder:text-[#9CA3AF] outline-none resize-none leading-relaxed"
              />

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

              <div className="flex items-center justify-between gap-2 pt-0.5">
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    disabled={isUploadingFiles}
                    onClick={() => fileInputRef.current?.click()}
                    title="上传参考图片或视频"
                    className="w-8 h-8 rounded-full hover:bg-[#F6F5FC] text-[#4B5563] hover:text-[#1D1D1F] flex items-center justify-center transition-colors cursor-pointer disabled:opacity-50"
                  >
                    {isUploadingFiles ? (
                      <Loader2 className="w-4 h-4 animate-spin text-[#F97316]" />
                    ) : (
                      <Plus className="w-4 h-4" />
                    )}
                  </button>

                  <button
                    type="button"
                    onClick={() => setMediaModalOpen(true)}
                    className="h-8 px-2.5 rounded-full hover:bg-[#F6F5FC] text-[12px] font-medium text-[#4B5563] hover:text-[#1D1D1F] inline-flex items-center gap-1 transition-colors cursor-pointer"
                  >
                    <AtSign className="w-3.5 h-3.5 text-[#F97316]" />
                    <span>媒体</span>
                  </button>
                </div>

                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={async () => {
                      const sid = await ensureSessionId();
                      updateSettingsMutation.mutate({
                        sessionId: sid,
                        patch: { deep_thinking: !currentSettings.deep_thinking },
                      });
                    }}
                    className={`h-8 px-2.5 rounded-full text-[12px] font-medium inline-flex items-center gap-1 transition-colors cursor-pointer ${
                      currentSettings.deep_thinking
                        ? 'bg-[#FFF4ED] text-[#EA580C]'
                        : 'text-[#8E8E93] hover:bg-[#F6F5FC] hover:text-[#1D1D1F]'
                    }`}
                  >
                    <Brain className="w-3.5 h-3.5" />
                    <span>深度思考</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setSettingsModalOpen(true)}
                    className="h-8 px-2.5 rounded-full hover:bg-[#F6F5FC] text-[12px] font-medium text-[#6B7280] hover:text-[#1D1D1F] inline-flex items-center gap-1.5 transition-colors cursor-pointer"
                  >
                    <span className="hidden sm:inline max-w-[145px] truncate">
                      {currentImgName} · {currentVidName}
                    </span>
                    <SlidersHorizontal className="w-3.5 h-3.5" />
                  </button>

                  <button
                    type="button"
                    disabled={!inputText.trim() || isStreaming}
                    onClick={() => handleSend()}
                    className="w-9 h-9 rounded-full bg-[#1D1D1F] hover:bg-black text-white flex items-center justify-center transition-colors disabled:opacity-25 cursor-pointer"
                  >
                    {isStreaming ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <ArrowUp className="w-4 h-4" />
                    )}
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* 右侧可折叠产物抽屉 */}
        {drawerOpen && (
          <aside className="hidden lg:flex flex-col w-[288px] shrink-0 bg-white/90 backdrop-blur-md border-l border-black/[0.06] z-10">
            <div className="px-4 py-3 border-b border-black/[0.06] flex items-center justify-between">
              <span className="text-[13px] font-semibold text-[#1D1D1F]">本空间产物</span>
              <div className="flex items-center gap-1 text-[11px]">
                {(
                  [
                    { id: 'all', label: '全部' },
                    { id: 'image', label: '图片' },
                    { id: 'video', label: '视频' },
                  ] as const
                ).map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setDrawerFilter(tab.id)}
                    className={`px-2 py-0.5 rounded-full font-medium cursor-pointer ${
                      drawerFilter === tab.id
                        ? 'bg-[#1D1D1F] text-white'
                        : 'text-[#6B7280] hover:bg-black/[0.05]'
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-3 space-y-2.5 pb-6">
              {drawerAssets.map((item) => (
                <div
                  key={item.id}
                  className="rounded-2xl bg-[#FAFAFD] border border-black/[0.06] overflow-hidden"
                >
                  <div className="relative aspect-video bg-[#141519]">
                    {isImageAsset(item) ? (
                      <img
                        src={item.file_url}
                        alt={item.title}
                        onClick={() => setLightboxUrl(item.file_url)}
                        className="w-full h-full object-cover cursor-zoom-in"
                      />
                    ) : isVideoAsset(item) ? (
                      <video
                        src={item.file_url}
                        controls
                        muted
                        playsInline
                        className="w-full h-full object-cover"
                      />
                    ) : (
                      <div className="w-full h-full flex items-center justify-center">
                        <Mic className="w-5 h-5 text-[#F97316]" />
                      </div>
                    )}
                  </div>
                  <div className="p-2.5 flex items-center justify-between gap-2">
                    <span className="text-[11px] font-medium text-[#1D1D1F] truncate">
                      {item.title}
                    </span>
                    <div className="flex items-center gap-1 shrink-0">
                      {isImageAsset(item) && (
                        <button
                          type="button"
                          title="对比参考图"
                          onClick={() => handleCompareImage(item)}
                          className="h-6 px-2 rounded-lg bg-white border border-black/[0.08] text-[10px] font-medium text-[#4B5563] hover:text-[#1D1D1F] inline-flex items-center gap-0.5 cursor-pointer"
                        >
                          <Columns2 className="w-3 h-3" />
                          <span>对比</span>
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleQuoteAsset(item)}
                        className="h-6 px-2 rounded-lg bg-[#FFF4ED] text-[10px] font-semibold text-[#EA580C] cursor-pointer"
                      >
                        引用
                      </button>
                    </div>
                  </div>
                </div>
              ))}
              {drawerAssets.length === 0 && (
                <div className="py-12 text-center text-[12px] text-[#9CA3AF]">
                  暂无媒体产物
                </div>
              )}
            </div>
          </aside>
        )}
      </div>

      {/* 项目统一媒体空间选择弹窗 */}
      <MediaPickerModal
        open={mediaModalOpen}
        sessionId={activeSession?.id || null}
        sessionTitle={activeSession?.title || '新建对话'}
        assets={assets}
        attachedAssetIds={attachedAssetIds}
        isUploading={isUploadingFiles}
        onClose={() => setMediaModalOpen(false)}
        onToggleAttach={(asset) => {
          toggleAttachAsset(asset);
          setInputText((prev) => (prev.endsWith('@') ? prev.slice(0, -1) : prev));
        }}
        onUploadFiles={handleUploadFiles}
      />

      {/* 默认引擎设置弹窗 */}
      <ModelSettingsModal
        open={settingsModalOpen}
        settings={currentSettings}
        imageProviders={imageProviders}
        videoProviders={providers}
        isSaving={updateSettingsMutation.isPending}
        onClose={() => setSettingsModalOpen(false)}
        onSave={async (patch) => {
          const sid = await ensureSessionId();
          updateSettingsMutation.mutate({ sessionId: sid, patch });
        }}
      />

      {/* 双图拖拽细节对比 */}
      <ImageCompareModal
        open={Boolean(compareState)}
        beforeUrl={compareState?.beforeUrl || ''}
        afterUrl={compareState?.afterUrl || ''}
        beforeLabel={compareState?.beforeLabel}
        afterLabel={compareState?.afterLabel}
        onClose={() => setCompareState(null)}
      />

      {/* 图片大图灯箱 */}
      {lightboxUrl && (
        <div
          onClick={() => setLightboxUrl(null)}
          className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-6 cursor-zoom-out"
        >
          <img
            src={lightboxUrl}
            alt="高清大图预览"
            className="max-w-full max-h-full rounded-2xl shadow-2xl"
          />
        </div>
      )}
    </div>
  );
}
