export type AspectRatio = '9:16' | '16:9' | '1:1';
export type AudioMixMode = 'mix' | 'tts_only' | 'native_only';
export type SubtitleStyle = 'karaoke_ass' | 'pill' | 'cinema_bar';
export type HudTheme = 'parts_shop' | 'gta_radar' | 'tech_spec';
export type AssetKind =
  | 'product_image'
  | 'real_clip'
  | 'reference_video'
  | 'generated_image'
  | 'generated_video'
  | 'generated_audio';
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
export type NavPage = 'flow' | 'studio' | 'assets';
export type StudioSubTab = 'video' | 'image' | 'carousel' | 'canvas' | 'clone';
export type AssetsSubTab = 'media' | 'kits' | 'outputs';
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
  external_job_id?: string | null;
  is_draft?: boolean;
  camera_parent_shot_id?: string | null;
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

export type AgentToolName =
  | 'analyze_assets'
  | 'generate_images'
  | 'generate_video'
  | 'generate_voiceover'
  | 'promote_to_studio';

export interface FlowDefaultSettings {
  image_provider_id: string;
  image_aspect_ratio: AspectRatio;
  image_count: number;
  video_provider_id: string;
  video_aspect_ratio: AspectRatio;
  video_duration_sec: number;
  video_count: number;
  voice_id: string;
  deep_thinking: boolean;
  best_of_n?: boolean;
  brand_kit_id?: string | null;
}

export interface FlowProjectMemory {
  subject_name: string;
  visual_style: string;
  extracted_specs: string[];
  knowledge_notes: string;
}

export interface AgentExecutionStep {
  id: string;
  tool_name: AgentToolName;
  label: string;
  status: 'running' | 'completed' | 'failed';
  elapsed_sec: number;
  summary: string;
  output_assets: AssetItem[];
  error_message?: string | null;
}

export interface FlowChatMessage {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  attached_asset_ids: string[];
  thinking_summary: string;
  steps: AgentExecutionStep[];
  highlights: string[];
  follow_up_suggestions: string[];
  total_elapsed_sec: number;
  generated_image_count: number;
  generated_video_count: number;
  generated_audio_count: number;
  created_at: string;
}

export interface FlowSession {
  id: string;
  title: string;
  settings: FlowDefaultSettings;
  memory: FlowProjectMemory;
  linked_project_id: string | null;
  messages: FlowChatMessage[];
  asset_count: number;
  created_at: string;
  updated_at: string;
}

export interface FlowStreamEvent {
  type: 'step_started' | 'step_completed' | 'asset_created' | 'session_updated' | 'error';
  step?: Partial<AgentExecutionStep>;
  asset?: AssetItem;
  session?: FlowSession;
  message?: FlowChatMessage | string;
}

export interface StudioImageBatchResponse {
  style_preset: string;
  elapsed_sec: number;
  assets: AssetItem[];
}

export interface CarouselSlideOutput {
  index: number;
  role: string;
  headline: string;
  body: string;
  prompt: string;
  image_url: string;
  asset_id: string;
}

export interface CarouselDeckResponse {
  title: string;
  template_id: string;
  caption: string;
  hashtags: string[];
  elapsed_sec: number;
  slides: CarouselSlideOutput[];
}

export type ComfyWorkflowType = 'remove_background' | 'depth_control_render' | 'image_to_3d_turntable';

export interface ComfyUiTaskResult {
  workflow_type: ComfyWorkflowType;
  prompt_id: string;
  mode: 'comfyui_remote' | 'local_fallback';
  output_asset: AssetItem;
  note: string;
}

export interface BrandKitItem {
  id: string;
  name: string;
  visual_style: string;
  color_palette: string[];
  selling_points: string[];
  forbidden_words: string[];
  anchor_asset_ids: string[];
  default_aspect_ratio: AspectRatio;
  created_at: string;
  updated_at: string;
}

export interface EngineRecommendation {
  intent: string;
  image_provider_id: string;
  image_provider_name: string;
  video_provider_id: string;
  video_provider_name: string;
  reason: string;
}

export interface CanvasNodeItem {
  id: string;
  assetId: string;
  x: number;
  y: number;
  badge: string;
  parentNodeId?: string | null;
  edgeLabel?: string | null;
}

export interface CanvasBoardItem {
  id: string;
  title: string;
  nodes: CanvasNodeItem[];
  viewport: { x: number; y: number; zoom: number };
  created_at: string;
  updated_at: string;
}

export interface SocialCopyItem {
  platform: 'xiaohongshu' | 'tiktok' | 'instagram' | 'facebook';
  platform_label: string;
  headline: string;
  caption: string;
  hashtags: string[];
}

export interface SocialCopyBundle {
  project_id: string;
  items: SocialCopyItem[];
}
