export type PlatformType = "youtube" | "facebook" | "instagram";
export type ContentSubtype = "video" | "short" | "reel";
export type AudioFormatType = "mp3" | "m4a" | "wav" | "aac";
export type AudioBitrateType = 64 | 128 | 192 | 256 | 320;
export type JobStage =
  | "queued"
  | "fetching"
  | "merging"
  | "converting"
  | "ready"
  | "failed"
  | "cancelled";

export interface ApiErrorDetail {
  code: string;
  title: string;
  message: string;
  hint?: string | null;
}

export interface VideoFormatOption {
  option_id: string;
  format_id: string;
  resolution_tier: number;
  resolution_label: string;
  dimensions?: string | null;
  container: string;
  video_codec?: string | null;
  fps?: number | null;
  filesize_bytes?: number | null;
  is_estimated_size: boolean;
  includes_audio: boolean;
  needs_audio_merge: boolean;
  is_best_quality: boolean;
}

export interface SourceAudioSummary {
  has_audio: boolean;
  codec?: string | null;
  container?: string | null;
  bitrate_kbps?: number | null;
  sample_rate_hz?: number | null;
  description: string;
}

export interface AudioFormatOption {
  option_id: string;
  source_format_id: string;
  output_format: AudioFormatType;
  output_format_label: string;
  bitrate_kbps?: number | null;
  quality_label: string;
  is_original_stream: boolean;
  exceeds_source_bitrate: boolean;
  quality_notice: string;
  filesize_bytes?: number | null;
  is_estimated_size: boolean;
}

export interface AnalyzeResponse {
  url: string;
  canonical_url: string;
  video_id: string;
  platform: PlatformType;
  platform_label: string;
  content_type: ContentSubtype;
  title: string;
  creator: string;
  duration_seconds?: number | null;
  thumbnail_url?: string | null;
  proxied_thumbnail_url?: string | null;
  license_info?: string | null;
  video_options: VideoFormatOption[];
  source_audio: SourceAudioSummary;
  audio_options: AudioFormatOption[];
  platform_notice?: string | null;
}

export interface JobCreatePayload {
  url: string;
  media_kind: "video" | "audio";
  format_id: string;
  container: string;
  needs_audio_merge: boolean;
  audio_bitrate_kbps?: AudioBitrateType | null;
  is_original_stream: boolean;
  title?: string;
  resolution_label?: string;
}

export interface JobStatusResponse {
  job_id: string;
  stage: JobStage;
  progress_percent: number;
  status_text: string;
  speed_text?: string | null;
  eta_text?: string | null;
  filename?: string | null;
  filesize_bytes?: number | null;
  mime_type?: string | null;
  download_url?: string | null;
  expires_at?: number | null;
  error?: ApiErrorDetail | null;
}

export interface ContactPayload {
  name: string;
  email: string;
  category: "general" | "bug_report" | "copyright_dmca" | "platform_feedback";
  message: string;
}

export interface ContactResponse {
  ticket_id: string;
  received_at: string;
  message: string;
}
