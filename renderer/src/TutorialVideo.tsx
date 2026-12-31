import React from 'react';
import { AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { SceneView } from './components/SceneView';
import { TutorialManifest } from './types';

export const TutorialVideo: React.FC<{ manifest: TutorialManifest }> = ({ manifest }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const progressPct = Math.min(100, (frame / Math.max(1, durationInFrames)) * 100);

  let frameCursor = 0;
  const scheduledScenes = manifest.scenes.map((scene) => {
    const durationFrames = Math.max(Math.round(scene.duration_sec * fps), fps * 2);
    const from = frameCursor;
    frameCursor += durationFrames;
    return { scene, from, durationFrames };
  });

  const activeScene =
    scheduledScenes.find((s) => frame >= s.from && frame < s.from + s.durationFrames)?.scene ||
    manifest.scenes[0];

  return (
    <AbsoluteFill
      style={{
        background: 'radial-gradient(circle at 18% 15%, #1E1B4B 0%, #0B0F1A 55%, #070A12 100%)',
        color: '#F8FAFC',
        fontFamily: '"Segoe UI", "Inter", system-ui, sans-serif',
      }}
    >
      {/* Subtle Background Grid */}
      <AbsoluteFill
        style={{
          backgroundImage:
            'linear-gradient(rgba(148,163,184,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.04) 1px, transparent 1px)',
          backgroundSize: '64px 64px',
          pointerEvents: 'none',
        }}
      />

      {/* Top-Right Brand Pill */}
      <div
        style={{
          position: 'absolute',
          top: 28,
          right: 44,
          display: 'flex',
          alignItems: 'center',
          gap: 12,
          padding: '8px 18px',
          borderRadius: 999,
          background: 'rgba(15, 23, 42, 0.78)',
          border: '1px solid rgba(148, 163, 184, 0.22)',
          fontSize: 18,
          fontWeight: 700,
          color: '#CBD5E1',
          zIndex: 20,
        }}
      >
        <span
          style={{
            width: 10,
            height: 10,
            borderRadius: '50%',
            background: '#7C5CFF',
          }}
        />
        {manifest.channel_name}
      </div>

      {/* Render Each Scene + Synced Voiceover Audio */}
      {scheduledScenes.map(({ scene, from, durationFrames }) => (
        <Sequence key={scene.id} from={from} durationInFrames={durationFrames}>
          <AbsoluteFill>
            <SceneView
              scene={scene}
              channelName={manifest.channel_name}
              series={manifest.series}
            />
            {scene.audio_file && <Audio src={staticFile(scene.audio_file)} />}
          </AbsoluteFill>
        </Sequence>
      ))}

      {/* Bottom Progress Bar & Active Chapter HUD */}
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          bottom: 0,
          zIndex: 30,
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            padding: '10px 44px',
            fontSize: 18,
            color: '#94A3B8',
            background: 'linear-gradient(transparent, rgba(7,10,18,0.85))',
          }}
        >
          <span>{activeScene?.chapter}</span>
          <span>{manifest.series}</span>
        </div>
        <div style={{ height: 7, width: '100%', background: 'rgba(255,255,255,0.08)' }}>
          <div
            style={{
              height: '100%',
              width: `${progressPct}%`,
              background: 'linear-gradient(90deg, #7C5CFF 0%, #38BDF8 100%)',
            }}
          />
        </div>
      </div>
    </AbsoluteFill>
  );
};
