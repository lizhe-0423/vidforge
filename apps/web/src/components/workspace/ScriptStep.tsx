import {
  ArrowRight,
  Check,
  Image as ImageIcon,
  Loader2,
  Mic,
  Music2,
  Plus,
  Sparkles,
  Trash2,
  Wand2,
} from 'lucide-react';
import { useEffect, useState } from 'react';

import type { AssetItem, ScriptScene, ShotSourceType, VideoProject, VoiceMeta } from '../../types/vidforge';

interface ScriptStepProps {
  project: VideoProject;
  assets: AssetItem[];
  voices: VoiceMeta[];
  isPolishing: boolean;
  isSaving: boolean;
  isCompiling: boolean;
  onPolish: (payload: { instruction?: string; quick_action?: string | null }) => void;
  onSaveScript: (payload: {
    logline: string;
    tone: string;
    hook_strategy: string;
    voice_id: string;
    bgm_mood: string;
    asset_ids: string[];
    scenes: ScriptScene[];
  }) => Promise<unknown>;
  onCompileAndNext: () => void;
  onGoAssets: () => void;
}

const QUICK_POLISH_ACTIONS = [
  { id: 'hook_stronger', label: '开头更有悬念' },
  { id: 'more_colloquial', label: '口播更口语网感' },
  { id: 'tighter_pacing', label: '节奏更紧凑' },
  { id: 'add_act', label: '新增细节实证幕' },
];

const BGM_OPTIONS = [
  { id: 'upbeat', label: '轻快节奏' },
  { id: 'cinematic', label: '电影氛围' },
  { id: 'tech', label: '科技现代' },
  { id: 'none', label: '无配乐' },
];

const SOURCE_OPTIONS: { id: ShotSourceType; label: string }[] = [
  { id: 'ai_i2v', label: '智能镜头' },
  { id: 'real_clip', label: '实拍片段' },
  { id: 'template_shell', label: '交互画中画' },
  { id: 'code_cta', label: '引导尾帧' },
];

export function ScriptStep({
  project,
  assets,
  voices,
  isPolishing,
  isSaving,
  isCompiling,
  onPolish,
  onSaveScript,
  onCompileAndNext,
  onGoAssets,
}: ScriptStepProps) {
  const draft = project.script_draft;
  const [logline, setLogline] = useState(draft?.logline || project.brief);
  const [tone, setTone] = useState(draft?.tone || '虚实反差强节奏');
  const [hookStrategy, setHookStrategy] = useState(draft?.hook_strategy || '');
  const [scenes, setScenes] = useState<ScriptScene[]>(draft?.scenes || []);
  const [voiceId, setVoiceId] = useState(project.voice_id || 'zh-CN-YunxiNeural');
  const [bgmMood, setBgmMood] = useState(project.bgm_mood || 'upbeat');
  const [boundAssetIds, setBoundAssetIds] = useState<string[]>(project.asset_ids || []);
  const [instruction, setInstruction] = useState('');

  useEffect(() => {
    if (project.script_draft) {
      setLogline(project.script_draft.logline);
      setTone(project.script_draft.tone);
      setHookStrategy(project.script_draft.hook_strategy);
      setScenes(project.script_draft.scenes);
    }
    setVoiceId(project.voice_id || 'zh-CN-YunxiNeural');
    setBgmMood(project.bgm_mood || 'upbeat');
    setBoundAssetIds(project.asset_ids || []);
  }, [project.id, project.script_draft?.version, project.voice_id, project.bgm_mood]);

  const totalSec = Math.round(scenes.reduce((acc, s) => acc + s.duration_sec, 0));

  const updateSceneField = <K extends keyof ScriptScene>(
    idx: number,
    key: K,
    value: ScriptScene[K]
  ) => {
    setScenes((prev) => prev.map((item, i) => (i === idx ? { ...item, [key]: value } : item)));
  };

  const handleAddScene = () => {
    const nextIdx = scenes.length + 1;
    setScenes((prev) => [
      ...prev,
      {
        index: nextIdx,
        act: '展开',
        heading: `新增分幕 ${nextIdx}`,
        duration_sec: 5,
        visual_summary: '延续上一幕光影与构图，补充展示核心看点细节。',
        narration: '接下来看这一处关键细节表现。',
        subtitle_text: '核心细节延展',
        source_type: 'ai_i2v',
        camera_shot: '近景',
        camera_motion: '缓慢推进',
        lighting_mood: '自然质感',
        chain_from_previous: true,
      },
    ]);
  };

  const handleRemoveScene = (idx: number) => {
    if (scenes.length <= 1) return;
    setScenes((prev) =>
      prev.filter((_, i) => i !== idx).map((s, i) => ({ ...s, index: i + 1 }))
    );
  };

  const toggleAsset = (id: string) => {
    setBoundAssetIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleSaveAndProceed = async () => {
    await onSaveScript({
      logline,
      tone,
      hook_strategy: hookStrategy,
      voice_id: voiceId,
      bgm_mood: bgmMood,
      asset_ids: boundAssetIds,
      scenes,
    });
    onCompileAndNext();
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      {/* 左侧主区：商业剧本概览 + 逐幕分场台词编辑 */}
      <div className="lg:col-span-8 space-y-4">
        <div className="rounded-[20px] bg-white border border-black/[0.06] p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="text-[15px] font-semibold text-[#1D1D1F]">商业剧本设定</span>
              <span className="text-[11px] px-2 py-0.5 rounded-md bg-[#FFF4ED] text-[#EA580C] font-medium tabular-nums">
                第 {draft?.version ?? 1} 版
              </span>
              <span className="text-[11px] px-2 py-0.5 rounded-md bg-[#F3F4F6] text-[#4B5563] tabular-nums">
                共 {scenes.length} 幕 · {totalSec} 秒
              </span>
            </div>

            <button
              type="button"
              disabled={isSaving}
              onClick={() =>
                onSaveScript({
                  logline,
                  tone,
                  hook_strategy: hookStrategy,
                  voice_id: voiceId,
                  bgm_mood: bgmMood,
                  asset_ids: boundAssetIds,
                  scenes,
                })
              }
              className="h-8 px-3 rounded-xl bg-[#F8F8FB] hover:bg-gray-100 border border-black/[0.08] text-[12px] font-medium text-[#1D1D1F] cursor-pointer"
            >
              {isSaving ? '保存中' : '暂存修改'}
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-[12px]">
            <label className="space-y-1">
              <span className="text-[#6E6E73] font-medium">核心看点与主线</span>
              <input
                type="text"
                value={logline}
                onChange={(e) => setLogline(e.target.value)}
                className="w-full h-9 px-3 rounded-xl bg-[#FAFAFC] border border-black/[0.08] focus:border-[#F97316] outline-none"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[#6E6E73] font-medium">叙事基调</span>
              <input
                type="text"
                value={tone}
                onChange={(e) => setTone(e.target.value)}
                className="w-full h-9 px-3 rounded-xl bg-[#FAFAFC] border border-black/[0.08] focus:border-[#F97316] outline-none"
              />
            </label>
          </div>

          <label className="block space-y-1 text-[12px]">
            <span className="text-[#6E6E73] font-medium">黄金三秒开头策略</span>
            <input
              type="text"
              value={hookStrategy}
              onChange={(e) => setHookStrategy(e.target.value)}
              className="w-full h-9 px-3 rounded-xl bg-[#FFFDFB] border border-[#FED7AA] focus:border-[#F97316] outline-none"
            />
          </label>
        </div>

        {/* 逐幕剧本编辑器 */}
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-[14px] font-semibold text-[#1D1D1F]">逐幕脚本与口播台词</h3>
            <button
              type="button"
              onClick={handleAddScene}
              className="h-8 px-3 rounded-xl bg-white hover:bg-[#FFF9F5] border border-black/[0.08] text-[12px] font-medium text-[#1D1D1F] inline-flex items-center gap-1 cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5 text-[#F97316]" />
              <span>新增一幕</span>
            </button>
          </div>

          {scenes.map((scene, idx) => (
            <div
              key={idx}
              className="rounded-[18px] bg-white border border-black/[0.06] p-4 space-y-3 hover:border-[#FDBA74]/70 transition-colors"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="px-2.5 py-0.5 rounded-lg bg-[#FFF4ED] text-[#EA580C] text-[11px] font-semibold">
                    第 {idx + 1} 幕
                  </span>
                  <input
                    type="text"
                    value={scene.act}
                    onChange={(e) => updateSceneField(idx, 'act', e.target.value)}
                    className="w-[68px] h-7 px-2 rounded-lg bg-[#F8F8FB] border border-black/[0.07] text-[12px] font-medium text-center outline-none focus:border-[#F97316]"
                  />
                  <input
                    type="text"
                    value={scene.heading}
                    onChange={(e) => updateSceneField(idx, 'heading', e.target.value)}
                    className="h-7 px-2.5 rounded-lg bg-[#F8F8FB] border border-black/[0.07] text-[12px] font-semibold text-[#1D1D1F] outline-none focus:border-[#F97316]"
                  />
                </div>

                <div className="flex items-center gap-2 text-[12px]">
                  <select
                    value={scene.source_type}
                    onChange={(e) =>
                      updateSceneField(idx, 'source_type', e.target.value as ShotSourceType)
                    }
                    className="h-7 px-2 rounded-lg bg-[#F8F8FB] border border-black/[0.07] text-[11px] outline-none"
                  >
                    {SOURCE_OPTIONS.map((opt) => (
                      <option key={opt.id} value={opt.id}>
                        {opt.label}
                      </option>
                    ))}
                  </select>

                  <div className="inline-flex items-center gap-1 px-2 h-7 rounded-lg bg-[#F8F8FB] border border-black/[0.07] tabular-nums">
                    <input
                      type="number"
                      min={2}
                      max={15}
                      value={scene.duration_sec}
                      onChange={(e) =>
                        updateSceneField(
                          idx,
                          'duration_sec',
                          Math.max(2, Math.min(15, Number(e.target.value) || 5))
                        )
                      }
                      className="w-8 bg-transparent text-center outline-none text-[11px] font-semibold"
                    />
                    <span className="text-[11px] text-[#8E8E93]">秒</span>
                  </div>

                  {scenes.length > 1 && (
                    <button
                      type="button"
                      onClick={() => handleRemoveScene(idx)}
                      className="w-7 h-7 rounded-lg hover:bg-red-50 text-[#9CA3AF] hover:text-red-600 inline-flex items-center justify-center cursor-pointer"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-[12px]">
                <label className="space-y-1">
                  <span className="text-[#6E6E73]">画面表现内容</span>
                  <textarea
                    rows={2}
                    value={scene.visual_summary}
                    onChange={(e) => updateSceneField(idx, 'visual_summary', e.target.value)}
                    className="w-full p-2.5 rounded-xl bg-[#FAFAFC] border border-black/[0.07] focus:border-[#F97316] outline-none resize-none leading-relaxed"
                  />
                </label>

                <label className="space-y-1">
                  <span className="text-[#6E6E73]">口播旁白台词</span>
                  <textarea
                    rows={2}
                    value={scene.narration}
                    onChange={(e) => updateSceneField(idx, 'narration', e.target.value)}
                    className="w-full p-2.5 rounded-xl bg-[#FAFAFC] border border-black/[0.07] focus:border-[#F97316] outline-none resize-none leading-relaxed"
                  />
                </label>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] pt-1 border-t border-black/[0.04]">
                <div className="flex items-center gap-2 flex-1 min-w-[200px]">
                  <span className="text-[#8E8E93] shrink-0">屏幕字幕</span>
                  <input
                    type="text"
                    value={scene.subtitle_text}
                    onChange={(e) => updateSceneField(idx, 'subtitle_text', e.target.value)}
                    className="flex-1 h-7 px-2.5 rounded-lg bg-[#FAFAFC] border border-black/[0.06] text-[11px] outline-none focus:border-[#F97316]"
                  />
                </div>
                <span className="text-[#6E6E73]">
                  默认控镜：{scene.camera_shot} · {scene.camera_motion} · {scene.lighting_mood}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 右侧固定面板：AI 编剧打磨 + 主体定妆 + 声音设定 + 推进按钮 */}
      <div className="lg:col-span-4 space-y-4">
        {/* AI 编剧多轮改稿 */}
        <div
          className="rounded-[20px] border border-[#FED7AA] p-4 space-y-3"
          style={{
            background:
              'linear-gradient(155deg, #FFFFFF 0%, rgba(255,247,237,0.85) 60%, rgba(255,237,213,0.45) 100%)',
          }}
        >
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-xl bg-[#F97316] text-white flex items-center justify-center">
              <Wand2 className="w-3.5 h-3.5" />
            </div>
            <div>
              <div className="text-[13px] font-semibold text-[#1D1D1F]">AI 编剧打磨助手</div>
              <div className="text-[11px] text-[#6E6E73]">点选风格或直接提改稿意见</div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-1.5">
            {QUICK_POLISH_ACTIONS.map((act) => (
              <button
                key={act.id}
                type="button"
                disabled={isPolishing}
                onClick={() => onPolish({ quick_action: act.id })}
                className="py-2 px-2.5 rounded-xl bg-white hover:bg-[#FFF4ED] border border-[#FED7AA]/80 text-[12px] font-medium text-[#9A3412] transition-colors cursor-pointer disabled:opacity-50"
              >
                {act.label}
              </button>
            ))}
          </div>

          <div className="space-y-2">
            <textarea
              rows={2}
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
              placeholder="输入改稿要求，例如把第二幕改成真实对比突出核心质感..."
              className="w-full p-2.5 rounded-xl bg-white border border-black/[0.08] text-[12px] outline-none focus:border-[#F97316] resize-none"
            />
            <button
              type="button"
              disabled={isPolishing || !instruction.trim()}
              onClick={() => {
                onPolish({ instruction: instruction.trim() });
                setInstruction('');
              }}
              className="w-full h-9 rounded-xl bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center justify-center gap-1.5 disabled:opacity-45 cursor-pointer"
            >
              {isPolishing ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Sparkles className="w-3.5 h-3.5" />
              )}
              <span>{isPolishing ? '编剧改稿中' : '按意见改写剧本'}</span>
            </button>
          </div>

          {draft?.revision_notes && draft.revision_notes.length > 0 && (
            <div className="space-y-1 pt-2 border-t border-[#FED7AA]/60">
              <div className="text-[11px] font-medium text-[#9A3412]">改稿记录</div>
              {draft.revision_notes.slice(-3).map((note, i) => (
                <div key={i} className="text-[11px] text-[#6E6E73] truncate">
                  · {note}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* 主体定妆素材绑定 */}
        <div className="rounded-[20px] bg-white border border-black/[0.06] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-[13px] font-semibold text-[#1D1D1F] inline-flex items-center gap-1.5">
              <ImageIcon className="w-4 h-4 text-[#F97316]" />
              主体定妆资产
            </span>
            <button
              type="button"
              onClick={onGoAssets}
              className="text-[11px] text-[#EA580C] hover:underline cursor-pointer"
            >
              上传新素材
            </button>
          </div>

          {assets.length > 0 ? (
            <div className="space-y-1.5 max-h-[160px] overflow-y-auto">
              {assets.map((asset) => {
                const checked = boundAssetIds.includes(asset.id);
                return (
                  <button
                    key={asset.id}
                    type="button"
                    onClick={() => toggleAsset(asset.id)}
                    className={`w-full px-3 py-2 rounded-xl border text-left flex items-center justify-between gap-2 transition-colors cursor-pointer ${
                      checked
                        ? 'bg-[#FFF4ED] border-[#FDBA74]'
                        : 'bg-[#FAFAFC] border-black/[0.06] hover:bg-gray-50'
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="text-[12px] font-medium text-[#1D1D1F] truncate">
                        {asset.tag_handle} · {asset.title}
                      </div>
                      <div className="text-[10px] text-[#8E8E93]">
                        {asset.kind === 'product_image' ? '主体参考图' : '实拍视频片段'}
                      </div>
                    </div>
                    {checked && <Check className="w-4 h-4 text-[#EA580C] shrink-0" />}
                  </button>
                );
              })}
            </div>
          ) : (
            <div className="text-[12px] text-[#8E8E93] bg-[#FAFAFC] rounded-xl p-3 text-center">
              暂未上传参考图或实拍片段，可先继续或去素材库补充
            </div>
          )}
        </div>

        {/* 配音音色与配乐基调 */}
        <div className="rounded-[20px] bg-white border border-black/[0.06] p-4 space-y-3">
          <div className="text-[13px] font-semibold text-[#1D1D1F] inline-flex items-center gap-1.5">
            <Mic className="w-4 h-4 text-[#F97316]" />
            口播音色与配乐
          </div>

          <select
            value={voiceId}
            onChange={(e) => setVoiceId(e.target.value)}
            className="w-full h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] text-[12px] outline-none focus:border-[#F97316]"
          >
            {voices.map((v) => (
              <option key={v.id} value={v.id}>
                {v.name} · {v.style}
              </option>
            ))}
          </select>

          <div className="space-y-1.5">
            <div className="text-[11px] text-[#6E6E73] inline-flex items-center gap-1">
              <Music2 className="w-3.5 h-3.5" />
              背景音乐氛围
            </div>
            <div className="grid grid-cols-2 gap-1.5">
              {BGM_OPTIONS.map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setBgmMood(opt.id)}
                  className={`py-1.5 rounded-xl text-[12px] font-medium border cursor-pointer ${
                    bgmMood === opt.id
                      ? 'bg-[#FFF4ED] border-[#FDBA74] text-[#EA580C]'
                      : 'bg-[#FAFAFC] border-black/[0.07] text-[#4B5563]'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* 主推进按钮 */}
        <button
          type="button"
          disabled={isSaving || isCompiling}
          onClick={handleSaveAndProceed}
          className="w-full h-12 rounded-2xl bg-[#F97316] hover:bg-[#EA580C] text-white text-[14px] font-semibold inline-flex items-center justify-center gap-2 shadow-[0_6px_18px_rgba(249,115,22,0.3)] transition-all disabled:opacity-50 cursor-pointer"
        >
          {isCompiling || isSaving ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <ArrowRight className="w-4 h-4" />
          )}
          <span>{isCompiling ? '正在编译分镜' : '定稿剧本，进入控镜画板'}</span>
        </button>
      </div>
    </div>
  );
}
