import React from 'react';
import { Composition, staticFile } from 'remotion';
import { ShortVideo } from './ShortVideo';
import { TutorialThumbnail } from './TutorialThumbnail';
import { TutorialVideo } from './TutorialVideo';
import { TutorialManifest } from './types';

const FALLBACK_MANIFEST: TutorialManifest = {
  topic_id: 'preview',
  format: 'long',
  channel_name: 'Boldly Compiled',
  series: '.NET Tutorials',
  video_title: 'Boldly Compiled Preview',
  seo_description: '',
  tags: [],
  thumbnail: {
    badge: '.NET 9 / C#',
    headline: 'BOLDLY COMPILED',
    subtext: 'Automated .NET Tutorials',
    accent_color: '#7C5CFF',
    code_peek: 'Console.WriteLine("Hello .NET");',
  },
  scenes: [
    {
      id: 'scene_01',
      chapter: 'Intro',
      visual_type: 'title_card',
      heading: 'Boldly Compiled',
      subheading: 'Run python main.py run --demo --skip-upload to generate manifest.json',
      narration: '',
      bullets: [],
      highlight_lines: [],
      diagram_nodes: [],
      duration_sec: 4,
      start_sec: 0,
    },
  ],
  fps: 30,
  total_duration_sec: 4,
};

async function loadManifest(): Promise<TutorialManifest> {
  try {
    const res = await fetch(staticFile('manifest.json'));
    if (!res.ok) return FALLBACK_MANIFEST;
    return (await res.json()) as TutorialManifest;
  } catch {
    return FALLBACK_MANIFEST;
  }
}

function calcTotalFrames(manifest: TutorialManifest): { fps: number; durationInFrames: number } {
  const fps = manifest.fps || 30;
  const totalFrames = manifest.scenes.reduce(
    (acc, s) => acc + Math.max(Math.round(s.duration_sec * fps), fps * 2),
    0
  );
  return { fps, durationInFrames: Math.max(totalFrames, fps * 2) };
}

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="TutorialVideo"
        component={TutorialVideo}
        width={1920}
        height={1080}
        fps={30}
        durationInFrames={120}
        defaultProps={{ manifest: FALLBACK_MANIFEST }}
        calculateMetadata={async () => {
          const manifest = await loadManifest();
          const { fps, durationInFrames } = calcTotalFrames(manifest);
          return { fps, durationInFrames, props: { manifest } };
        }}
      />

      <Composition
        id="ShortVideo"
        component={ShortVideo}
        width={1080}
        height={1920}
        fps={30}
        durationInFrames={120}
        defaultProps={{ manifest: FALLBACK_MANIFEST }}
        calculateMetadata={async () => {
          const manifest = await loadManifest();
          const { fps, durationInFrames } = calcTotalFrames(manifest);
          return { fps, durationInFrames, props: { manifest } };
        }}
      />

      <Composition
        id="TutorialThumbnail"
        component={TutorialThumbnail}
        width={1280}
        height={720}
        fps={30}
        durationInFrames={1}
        defaultProps={{ manifest: FALLBACK_MANIFEST }}
        calculateMetadata={async () => {
          const manifest = await loadManifest();
          return { props: { manifest } };
        }}
      />
    </>
  );
};
