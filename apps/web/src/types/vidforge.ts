export type AspectRatio = '9:16' | '16:9' | '1:1';
export type AssetKind = 'product_image' | 'real_clip' | 'reference_video';
export type ShotSourceType = 'ai_i2v' | 'real_clip' | 'template_shell' | 'code_cta';
export type ShotStatus = 'planned' | 'generating' | 'qa_checking' | 'ready' | 'failed';
export type KeyframeStatus = 'idle' | 'generating' | 'ready' | 'failed';
export type ProjectStatus =
  | 'draft'
  | 'planned'
  | 'keyframes_generating'
  | 'keyframes_ready'
  | 'generating'
  | 'ready'
  | 'composed'
  | 'failed';
export type NavPage = 'studio' | 'clone' | 'assets' | 'outputs';
export type WorkspaceStep = 'script' | 'storyboard' | 'produce' | 'timeline';

export interface VoiceMeta {
  id: string;
  name: string;
  language: string;
  gender: string;
  style: string;
}

export interface ScriptScene {
  index: number;
  act: string;
  heading: string;
  duration_sec: number;
  visual_summary: string;
  narration: string;
  subtitle_text: string;
  source_type: ShotSourceType;
  camera_shot: string;
  camera_motion: string;
  lighting_mood: string;
  chain_from_previous: boolean;
}

export interface ScriptDraft {
  title: string;
  logline: string;
  tone: string;
  hook_strategy: string;
  target_duration_sec: number;
  version: number;
  revision_notes: string[];
  scenes: ScriptScene[];
}

export interface AssetItem {
  id: string;
  group_name: string;
  tag_handle: string;
  title: string;
  kind: AssetKind;
  file_url: string;
  file_path: string;
  duration_sec: number;
  metadata: Record<string, string | number | boolean>;
  created_at: string;
}

export interface RecipeBeat {
  index: number;
  time_range: string;
  duration_sec: number;
  act: string;
  role: string;
  camera_shot: string;
  source_suggestion: ShotSourceType;
  visual_pattern: string;
  copy_formula: string;
  is_highlight: boolean;
}

export interface MoneyShot {
  timestamp: string;
  visual_moment: string;
  conversion_reason: string;
}

export interface ViralRecipe {
  id: string;
  title: string;
  source_url: string;
  source_video_url: string;
  style_tag: string;
  hook_type: string;
  hook_analysis: string;
  angle_summary: string;
  selling_angles: string[];
  script_formula: string;
  pacing_summary: string;
  emotion_curve: string;
  estimated_duration_sec: number;
  beats: RecipeBeat[];
  money_shots: MoneyShot[];
  created_at: string;
}

export interface QaResult {
  passed: boolean;
  score: number;
  notes: string;
  checked_frames: number;
}

export interface ShotSpec {
  id: string;
  index: number;
  act: string;
  title: string;
  role: string;
  source_type: ShotSourceType;
  strategy_id: string;
  duration_sec: number;
  prompt: string;
  narration: string;
  subtitle_text: string;
  reference_image_ids: string[];
  real_clip_asset_id: string | null;
  hud_config: Record<string, string>;
  camera_shot: string;
  camera_motion: string;
  lighting_mood: string;
  chain_from_previous: boolean;
  keyframe_status: KeyframeStatus;
  keyframe_version: number;
  keyframe_url: string | null;
  keyframe_path: string | null;
  audio_url: string | null;
  audio_path: string | null;
  voice_id: string | null;
  status: ShotStatus;
  version: number;
  video_url: string | null;
  video_path: string | null;
  provider_id: string | null;
  cost_cny: number;
  elapsed_sec: number;
  qa: QaResult | null;
  error_message: string | null;
}

export interface Storyboard {
  template_id: string;
  aspect_ratio: AspectRatio;
  language: string;
  target_duration_sec: number;
  total_duration_sec: number;
  shots: ShotSpec[];
}

export interface VariantOutput {
  variant_index: number;
  label: string;
  video_url: string;
  file_path: string;
  duration_sec: number;
  fingerprint_note: string;
}

export interface ComposeResult {
  master_video_url: string;
  master_file_path: string;
  duration_sec: number;
  compose_elapsed_sec: number;
  variants: VariantOutput[];
  export_manifest: Record<string, unknown>;
}

export interface VideoProject {
  id: string;
  title: string;
  brief: string;
  template_id: string;
  provider_id: string;
  image_provider_id: string;
  aspect_ratio: AspectRatio;
  language: string;
  voice_id: string;
  bgm_mood: string;
  target_duration_sec: number;
  variant_count: number;
  recipe_id: string | null;
  asset_ids: string[];
  status: ProjectStatus;
  script_draft: ScriptDraft | null;
  storyboard: Storyboard | null;
  compose_result: ComposeResult | null;
  total_cost_cny: number;
  total_elapsed_sec: number;
  redraw_count: number;
  approved: boolean;
  created_at: string;
  updated_at: string;
}

export interface TemplateMeta {
  id: string;
  name: string;
  category: string;
  tag: string;
  summary: string;
  rhythm_label: string;
  default_duration_sec: number;
  default_aspect_ratio: AspectRatio;
  estimated_cost_cny: number;
  accent_gradient: string;
  supports_hud_shell: boolean;
  enabled: boolean;
  system_prompt: string;
}

export interface ProviderMeta {
  id: string;
  name: string;
  vendor: string;
  tagline: string;
  badge: string;
  supports_reference_images: boolean;
  supports_first_last_frame: boolean;
  supports_native_audio: boolean;
  price_per_sec_cny: number;
  configured: boolean;
  enabled: boolean;
}

export interface ImageProviderMeta {
  id: string;
  name: string;
  vendor: string;
  tagline: string;
  badge: string;
  price_per_image_cny: number;
  configured: boolean;
  enabled: boolean;
}

export interface DictionaryConfig {
  asset_categories: string[];
  languages: string[];
}

export interface EnhancePromptResponse {
  enhanced_prompt: string;
  tips: string[];
}
