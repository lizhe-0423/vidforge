import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, Check, Film, FileText, Image as ImageIcon, Scissors } from 'lucide-react';
import { useState } from 'react';

import { api } from '../../api/client';
import { useWorkspaceStore } from '../../store/useWorkspaceStore';
import type {
  AssetItem,
  AudioMixMode,
  HudTheme,
  ScriptScene,
  ShotSourceType,
  SubtitleStyle,
  VideoProject,
  VoiceMeta,
  WorkspaceStep,
} from '../../types/vidforge';
import { ProductionStep } from './ProductionStep';
import { ScriptStep } from './ScriptStep';
import { StoryboardKeyframeStep } from './StoryboardKeyframeStep';
import { TimelineStep } from './TimelineStep';

interface ProjectWorkspaceProps {
  project: VideoProject;
  assets: AssetItem[];
  voices: VoiceMeta[];
  onBackHome: () => void;
}

const STEPS: { id: WorkspaceStep; index: number; label: string; icon: typeof FileText }[] = [
  { id: 'script', index: 1, label: '剧本打磨', icon: FileText },
  { id: 'storyboard', index: 2, label: '控镜画板', icon: ImageIcon },
  { id: 'produce', index: 3, label: '镜头配音', icon: Film },
  { id: 'timeline', index: 4, label: '时间轴出片', icon: Scissors },
];

export function ProjectWorkspace({
  project,
  assets,
  voices,
  onBackHome,
}: ProjectWorkspaceProps) {
  const queryClient = useQueryClient();
  const { providerId, setActivePage, setAssetsTab, showToast } = useWorkspaceStore();

  const initialStep: WorkspaceStep = project.compose_result
    ? 'timeline'
    : project.status === 'generating' || project.status === 'ready'
      ? 'produce'
      : 'script';

  const [step, setStep] = useState<WorkspaceStep>(initialStep);
  const [redrawingKeyframeId, setRedrawingKeyframeId] = useState<string | null>(null);
  const [redrawingShotId, setRedrawingShotId] = useState<string | null>(null);
  const [promotingShotId, setPromotingShotId] = useState<string | null>(null);
  const [extendingShotId, setExtendingShotId] = useState<string | null>(null);
  const [upscalingShotId, setUpscalingShotId] = useState<string | null>(null);
  const [synthesizingShotId, setSynthesizingShotId] = useState<string | null>(null);

  const refreshProjects = () => queryClient.invalidateQueries({ queryKey: ['projects'] });

  const polishScriptMutation = useMutation({
    mutationFn: (payload: { instruction?: string; quick_action?: string | null }) =>
      api.polishScript(project.id, payload),
    onSuccess: () => {
      refreshProjects();
      showToast('AI 编剧已完成本轮剧本打磨');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const saveScriptMutation = useMutation({
    mutationFn: (payload: {
      logline: string;
      tone: string;
      hook_strategy: string;
      voice_id: string;
      bgm_mood: string;
      asset_ids: string[];
      scenes: ScriptScene[];
    }) => api.updateScript(project.id, payload),
    onSuccess: () => {
      refreshProjects();
      showToast('剧本与定妆设定已保存');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const compileScriptMutation = useMutation({
    mutationFn: () => api.compileScript(project.id),
    onSuccess: () => {
      refreshProjects();
      setStep('storyboard');
      showToast('剧本已编译为多幕分镜，现在可调节控镜与首帧');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const addShotMutation = useMutation({
    mutationFn: () =>
      api.addShot(project.id, {
        act: '展开',
        title: '新增延续镜头',
        source_type: 'ai_i2v',
        duration_sec: 5,
        prompt: '',
        narration: '承接上一镜头画面顺滑展开后续内容。',
        subtitle_text: '延续镜头展开',
        chain_from_previous: true,
      }),
    onSuccess: () => {
      refreshProjects();
      showToast('已追加新镜头');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const deleteShotMutation = useMutation({
    mutationFn: (shotId: string) => api.deleteShot(project.id, shotId),
    onSuccess: () => {
      refreshProjects();
      showToast('已删除指定镜头');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const updateShotMutation = useMutation({
    mutationFn: ({
      shotId,
      payload,
    }: {
      shotId: string;
      payload: {
        act?: string;
        title?: string;
        source_type?: ShotSourceType;
        duration_sec?: number;
        subtitle_text?: string;
        narration?: string;
        camera_shot?: string;
        camera_motion?: string;
        lighting_mood?: string;
        real_clip_asset_id?: string;
        chain_from_previous?: boolean;
        prompt?: string;
      };
    }) => api.updateShot(project.id, shotId, payload),
    onSuccess: () => {
      refreshProjects();
      showToast('镜头控镜参数已更新');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const keyframesMutation = useMutation({
    mutationFn: () => api.generateKeyframes(project.id),
    onSuccess: () => {
      refreshProjects();
      showToast('已启动并发绘制全片高清首帧画板');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const redrawKeyframeMutation = useMutation({
    mutationFn: (shotId: string) => api.redrawKeyframe(project.id, shotId, {}),
    onSuccess: () => {
      setRedrawingKeyframeId(null);
      refreshProjects();
      showToast('单镜首帧重绘完成');
    },
    onError: (err: Error) => {
      setRedrawingKeyframeId(null);
      showToast(err.message);
    },
  });

  const generateVideosMutation = useMutation({
    mutationFn: () => api.generateProjectShots(project.id),
    onSuccess: () => {
      refreshProjects();
      showToast('已启动后台并发转视频与尾帧承接');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const redrawShotMutation = useMutation({
    mutationFn: (shotId: string) =>
      api.redrawShot(project.id, shotId, { provider_id: providerId }),
    onSuccess: () => {
      setRedrawingShotId(null);
      refreshProjects();
      showToast('单镜视频重抽完成');
    },
    onError: (err: Error) => {
      setRedrawingShotId(null);
      showToast(err.message);
    },
  });

  const promoteDraftMutation = useMutation({
    mutationFn: (shotId: string) => api.promoteDraftShot(project.id, shotId, '1080p'),
    onSuccess: () => {
      setPromotingShotId(null);
      refreshProjects();
      showToast('该镜头已升格为 1080p 高清成片');
    },
    onError: (err: Error) => {
      setPromotingShotId(null);
      showToast(err.message);
    },
  });

  const extendShotMutation = useMutation({
    mutationFn: (shotId: string) => api.extendShot(project.id, shotId, { extra_sec: 5 }),
    onSuccess: () => {
      setExtendingShotId(null);
      refreshProjects();
      showToast('已无缝续写延长 5 秒');
    },
    onError: (err: Error) => {
      setExtendingShotId(null);
      showToast(err.message);
    },
  });

  const upscaleShotMutation = useMutation({
    mutationFn: (shotId: string) => api.upscaleShot(project.id, shotId, { resolution: '1080p' }),
    onSuccess: () => {
      setUpscalingShotId(null);
      refreshProjects();
      showToast('已完成 1080p 高清超分增强');
    },
    onError: (err: Error) => {
      setUpscalingShotId(null);
      showToast(err.message);
    },
  });

  const ttsMutation = useMutation({
    mutationFn: (payload: { voice_id?: string; shot_id?: string | null }) =>
      api.generateTts(project.id, payload),
    onSuccess: () => {
      setSynthesizingShotId(null);
      refreshProjects();
      showToast('多语种真实配音音轨已生成');
    },
    onError: (err: Error) => {
      setSynthesizingShotId(null);
      showToast(err.message);
    },
  });

  const composeMutation = useMutation({
    mutationFn: (payload: {
      variant_count: number;
      burn_subtitles: boolean;
      enable_hud_shell: boolean;
      bgm_mood: string;
      use_tts_audio: boolean;
      audio_mix_mode: AudioMixMode;
      subtitle_style?: SubtitleStyle;
      hud_theme?: HudTheme;
    }) => api.composeProject(project.id, payload),
    onSuccess: () => {
      refreshProjects();
      showToast('主成片与矩阵去重变体合成完成');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const currentIdx = STEPS.findIndex((s) => s.id === step);

  return (
    <div className="space-y-5">
      {/* 顶部沉浸式四步制片进度栏 */}
      <div className="rounded-[20px] bg-white border border-black/[0.06] px-4 py-3 flex flex-wrap items-center justify-between gap-3 shadow-[0_1px_6px_rgba(0,0,0,0.03)]">
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={onBackHome}
            className="h-8 px-3 rounded-xl bg-[#F8F8FB] hover:bg-gray-100 border border-black/[0.07] text-[12px] font-medium text-[#1D1D1F] inline-flex items-center gap-1.5 shrink-0 cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>返回工坊</span>
          </button>
          <div className="min-w-0">
            <div className="text-[14px] font-semibold text-[#1D1D1F] truncate">{project.title}</div>
            <div className="text-[11px] text-[#8E8E93] tabular-nums">
              {project.aspect_ratio} · {project.language} · {project.target_duration_sec} 秒
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {STEPS.map((item, idx) => {
            const Icon = item.icon;
            const active = item.id === step;
            const passed = idx < currentIdx;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setStep(item.id)}
                className={`h-9 px-3.5 rounded-xl text-[12px] font-medium inline-flex items-center gap-1.5 transition-all cursor-pointer ${
                  active
                    ? 'bg-[#1D1D1F] text-white shadow-xs'
                    : passed
                      ? 'bg-[#FFF4ED] text-[#EA580C] border border-[#FED7AA]'
                      : 'bg-[#F8F8FB] text-[#6B7280] hover:text-[#1D1D1F]'
                }`}
              >
                {passed ? (
                  <Check className="w-3.5 h-3.5" />
                ) : (
                  <Icon className="w-3.5 h-3.5" />
                )}
                <span>
                  {item.index} {item.label}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* 四步主体内容切换 */}
      {step === 'script' && (
        <ScriptStep
          project={project}
          assets={assets}
          voices={voices}
          isPolishing={polishScriptMutation.isPending}
          isSaving={saveScriptMutation.isPending}
          isCompiling={compileScriptMutation.isPending}
          onPolish={(payload) => polishScriptMutation.mutate(payload)}
          onSaveScript={(payload) => saveScriptMutation.mutateAsync(payload)}
          onCompileAndNext={() => compileScriptMutation.mutate()}
          onGoAssets={() => {
            setActivePage('assets');
            setAssetsTab('media');
          }}
        />
      )}

      {step === 'storyboard' && (
        <StoryboardKeyframeStep
          project={project}
          assets={assets}
          isGeneratingKeyframes={keyframesMutation.isPending}
          redrawingKeyframeId={redrawingKeyframeId}
          isMutatingShot={
            addShotMutation.isPending ||
            deleteShotMutation.isPending ||
            updateShotMutation.isPending
          }
          onAddShot={() => addShotMutation.mutate()}
          onDeleteShot={(shotId) => deleteShotMutation.mutate(shotId)}
          onUpdateShot={(shotId, payload) => updateShotMutation.mutate({ shotId, payload })}
          onGenerateKeyframes={() => keyframesMutation.mutate()}
          onRedrawKeyframe={(shotId) => {
            setRedrawingKeyframeId(shotId);
            redrawKeyframeMutation.mutate(shotId);
          }}
          onNextStep={() => setStep('produce')}
        />
      )}

      {step === 'produce' && (
        <ProductionStep
          project={project}
          voices={voices}
          isGeneratingVideos={generateVideosMutation.isPending}
          isGeneratingTts={ttsMutation.isPending && synthesizingShotId === null}
          redrawingShotId={redrawingShotId}
          promotingShotId={promotingShotId}
          extendingShotId={extendingShotId}
          upscalingShotId={upscalingShotId}
          synthesizingShotId={synthesizingShotId}
          onGenerateAllVideos={() => generateVideosMutation.mutate()}
          onGenerateAllTts={(voiceId) => {
            setSynthesizingShotId(null);
            ttsMutation.mutate({ voice_id: voiceId, shot_id: null });
          }}
          onRedrawShot={(shotId) => {
            setRedrawingShotId(shotId);
            redrawShotMutation.mutate(shotId);
          }}
          onPromoteDraftShot={(shotId) => {
            setPromotingShotId(shotId);
            promoteDraftMutation.mutate(shotId);
          }}
          onExtendShot={(shotId) => {
            setExtendingShotId(shotId);
            extendShotMutation.mutate(shotId);
          }}
          onUpscaleShot={(shotId) => {
            setUpscalingShotId(shotId);
            upscaleShotMutation.mutate(shotId);
          }}
          onRedrawShotTts={(shotId, voiceId) => {
            setSynthesizingShotId(shotId);
            ttsMutation.mutate({ voice_id: voiceId, shot_id: shotId });
          }}
          onNextStep={() => setStep('timeline')}
        />
      )}

      {step === 'timeline' && (
        <TimelineStep
          project={project}
          isComposing={composeMutation.isPending}
          onAdjustDuration={(shotId, nextSec) =>
            updateShotMutation.mutate({ shotId, payload: { duration_sec: nextSec } })
          }
          onCompose={(payload) => composeMutation.mutate(payload)}
          onOpenOutputs={() => {
            setActivePage('assets');
            setAssetsTab('outputs');
          }}
          onCopyManifest={() => {
            if (!project.compose_result) return;
            navigator.clipboard.writeText(
              JSON.stringify(project.compose_result.export_manifest, null, 2)
            );
            showToast('已复制标准成片协议 JSON');
          }}
        />
      )}
    </div>
  );
}
