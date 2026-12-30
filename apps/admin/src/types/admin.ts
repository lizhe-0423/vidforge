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
  volc_seedream_endpoint: string;
  kling_access_key_set: boolean;
  enable_vlm_qa: boolean;
  max_qa_retries: number;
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
