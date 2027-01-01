export type AdminPage = 'models' | 'templates' | 'dictionaries' | 'tasks';

export interface ProviderMeta {
  id: string;
  name: string;
  vendor: string;
  tagline: string;
  badge: string;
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

export interface RuntimeModelConfig {
  default_provider_id: string;
  enabled_provider_ids: string[];
  default_image_provider_id: string;
  enabled_image_provider_ids: string[];
  gemini_api_key_set: boolean;
  volc_api_key_set: boolean;
  volc_seedance_endpoint: string;
  volc_seedance26_endpoint: string;
  volc_seedream_endpoint: string;
  volc_seedream55_endpoint: string;
  kling_access_key_set: boolean;
  openrouter_api_key_set: boolean;
  open_api_key_set: boolean;
  comfyui_base_url: string;
  enable_vlm_qa: boolean;
  max_qa_retries: number;
  enable_best_of_n_keyframes: boolean;
  enable_content_hash_cache: boolean;
}

export interface ProviderJobRecord {
  id: string;
  project_id: string;
  shot_id: string;
  provider_id: string;
  kind: 'video' | 'image';
  external_job_id: string;
  status: 'submitting' | 'polling' | 'completed' | 'failed' | 'suspended' | 'ambiguous';
  input_hash: string;
  output_url: string;
  duration_sec: number;
  cost_cny: number;
  is_draft: boolean;
  error_message: string;
  created_at: string;
  updated_at: string;
}

export interface OpenApiJobRecord {
  id: string;
  job_type: 'video' | 'images' | 'carousel';
  project_id: string | null;
  status: 'queued' | 'running' | 'completed' | 'failed';
  webhook_url: string;
  webhook_status: 'none' | 'pending' | 'delivered' | 'failed';
  webhook_attempts: number;
  webhook_last_status_code: number | null;
  error_message: string;
  created_at: string;
}

export interface ComfyUiStatusResponse {
  configured: boolean;
  reachable: boolean;
  base_url: string;
  supported_workflows: string[];
  detail: string;
}

export interface TemplateMeta {
  id: string;
  name: string;
  category: string;
  tag: string;
  summary: string;
  rhythm_label: string;
  default_duration_sec: number;
  supports_hud_shell: boolean;
  enabled: boolean;
  system_prompt: string;
}

export interface DictionaryConfig {
  asset_categories: string[];
  languages: string[];
}

export interface VideoProject {
  id: string;
  title: string;
  brief: string;
  template_id: string;
  provider_id: string;
  aspect_ratio: string;
  language: string;
  variant_count: number;
  status: string;
  total_elapsed_sec: number;
  redraw_count: number;
  created_at: string;
  compose_result: {
    master_video_url: string;
    duration_sec: number;
    variants: { variant_index: number; label: string; video_url: string }[];
  } | null;
}

export interface ProviderTestResult {
  provider_id: string;
  ok: boolean;
  message: string;
}
