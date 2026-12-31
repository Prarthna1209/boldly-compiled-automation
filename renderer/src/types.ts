export type VideoFormat = 'long' | 'short';

export type VisualType =
  | 'title_card'
  | 'concept'
  | 'code'
  | 'code_diff'
  | 'terminal'
  | 'diagram'
  | 'outro';

export interface ThumbnailSpec {
  badge: string;
  headline: string;
  subtext: string;
  accent_color: string;
  code_peek: string;
}

export interface Scene {
  id: string;
  chapter: string;
  visual_type: VisualType;
  heading: string;
  subheading?: string | null;
  narration: string;
  bullets: string[];
  filename?: string | null;
  code?: string | null;
  highlight_lines: number[];
  before_label?: string | null;
  before_code?: string | null;
  after_label?: string | null;
  after_code?: string | null;
  terminal_command?: string | null;
  terminal_output?: string | null;
  diagram_nodes: string[];
  callout?: string | null;
  audio_file?: string | null;
  duration_sec: number;
  start_sec: number;
}

export interface TutorialManifest {
  topic_id: string;
  format?: VideoFormat;
  channel_name: string;
  series: string;
  video_title: string;
  seo_description: string;
  tags: string[];
  thumbnail: ThumbnailSpec;
  scenes: Scene[];
  fps: number;
  total_duration_sec: number;
}
