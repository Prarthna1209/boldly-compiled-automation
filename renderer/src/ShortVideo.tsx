import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import { highlightCSharpLine } from './highlightCSharp';
import { Scene, TutorialManifest } from './types';

const FONT_SANS = '"Segoe UI", "Inter", "Liberation Sans", system-ui, -apple-system, sans-serif';
const FONT_MONO = '"Cascadia Code", "JetBrains Mono", "DejaVu Sans Mono", "Consolas", monospace';

const ShortCodeBox: React.FC<{
  label: string;
  code: string;
  accentColor: string;
  highlightLines?: number[];
}> = ({ label, code, accentColor, highlightLines = [] }) => {
  const lines = code.replace(/\r\n/g, '\n').split('\n');
  const hasHighlights = highlightLines.length > 0;

  return (
    <div
      style={{
        width: '100%',
        background: '#111625',
        borderRadius: 22,
        border: `2px solid ${accentColor}`,
        boxShadow: '0 20px 50px rgba(0,0,0,0.55)',
        overflow: 'hidden',
      }}
    >
      <div
        style={{
          padding: '14px 24px',
          background: `${accentColor}28`,
          borderBottom: `1px solid ${accentColor}55`,
          fontSize: 26,
          fontWeight: 800,
          color: '#F8FAFC',
          letterSpacing: 0.4,
        }}
      >
        {label}
      </div>
      <div style={{ padding: '24px 0', fontFamily: FONT_MONO, fontSize: 32, lineHeight: 1.5 }}>
        {lines.map((line, i) => {
          const lineNum = i + 1;
          const isHighlighted = highlightLines.includes(lineNum);
          const opacity = hasHighlights ? (isHighlighted ? 1 : 0.45) : 1;
          return (
            <div
              key={i}
              style={{
                padding: '3px 26px',
                background: isHighlighted ? `${accentColor}26` : 'transparent',
                borderLeft: isHighlighted ? `5px solid ${accentColor}` : '5px solid transparent',
                opacity,
                whiteSpace: 'pre-wrap',
                wordBreak: 'break-word',
              }}
            >
              {highlightCSharpLine(line)}
            </div>
          );
        })}
      </div>
    </div>
  );
};

const ShortSceneView: React.FC<{ scene: Scene; channelName: string; series: string }> = ({
  scene,
  channelName,
  series,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 150 } });
  const fade = interpolate(frame, [0, 8], [0, 1], { extrapolateRight: 'clamp' });
  const slideY = interpolate(pop, [0, 1], [34, 0]);

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
        // Safe zone: clear top status bar, right-side Shorts action buttons, and bottom caption UI
        padding: '150px 96px 310px 64px',
        fontFamily: FONT_SANS,
        opacity: fade,
      }}
    >
      {/* Top Series Tag */}
      <div
        style={{
          alignSelf: 'flex-start',
          padding: '10px 24px',
          borderRadius: 999,
          background: 'rgba(124, 92, 255, 0.24)',
          border: '1.5px solid rgba(167, 139, 250, 0.65)',
          color: '#DDD6FE',
          fontSize: 26,
          fontWeight: 800,
          letterSpacing: 1.2,
          textTransform: 'uppercase',
          marginBottom: 28,
        }}
      >
        {series}
      </div>

      {/* Main Heading */}
      <h1
        style={{
          fontSize: scene.visual_type === 'title_card' ? 88 : 66,
          fontWeight: 900,
          color: '#FFFFFF',
          lineHeight: 1.08,
          margin: 0,
          letterSpacing: -1.5,
          transform: `translateY(${slideY * 0.6}px)`,
        }}
      >
        {scene.heading}
      </h1>

      {scene.subheading && (
        <p
          style={{
            fontSize: 36,
            color: '#94A3B8',
            margin: '20px 0 0 0',
            lineHeight: 1.35,
          }}
        >
          {scene.subheading}
        </p>
      )}

      {/* Scene Body */}
      <div style={{ marginTop: 46, display: 'flex', flexDirection: 'column', gap: 28 }}>
        {scene.visual_type === 'code' && scene.code && (
          <div style={{ transform: `translateY(${slideY}px)` }}>
            <ShortCodeBox
              label={scene.filename || 'Program.cs'}
              code={scene.code}
              accentColor="#7C5CFF"
              highlightLines={scene.highlight_lines}
            />
          </div>
        )}

        {scene.visual_type === 'code_diff' && (
          <>
            <div style={{ transform: `translateY(${slideY}px)` }}>
              <ShortCodeBox
                label={`✕ ${scene.before_label || 'Avoid'}`}
                code={scene.before_code || ''}
                accentColor="#EF4444"
              />
            </div>
            <div
              style={{
                opacity: interpolate(frame, [10, 22], [0, 1], { extrapolateRight: 'clamp' }),
                transform: `translateY(${interpolate(frame, [10, 22], [28, 0], {
                  extrapolateRight: 'clamp',
                })}px)`,
              }}
            >
              <ShortCodeBox
                label={`✓ ${scene.after_label || 'Clean Fix'}`}
                code={scene.after_code || ''}
                accentColor="#22C55E"
              />
            </div>
          </>
        )}

        {scene.visual_type === 'diagram' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
            {scene.diagram_nodes.map((node, idx) => {
              const s = spring({
                frame: Math.max(0, frame - idx * 9),
                fps,
                config: { damping: 14, stiffness: 140 },
              });
              return (
                <React.Fragment key={idx}>
                  <div
                    style={{
                      padding: '28px 30px',
                      borderRadius: 20,
                      background:
                        idx === scene.diagram_nodes.length - 1
                          ? 'linear-gradient(135deg, rgba(124,92,255,0.36), rgba(56,189,248,0.26))'
                          : '#151B2E',
                      border:
                        idx === scene.diagram_nodes.length - 1
                          ? '2px solid #8B5CF6'
                          : '1.5px solid rgba(148,163,184,0.3)',
                      opacity: s,
                      transform: `scale(${interpolate(s, [0, 1], [0.9, 1])})`,
                    }}
                  >
                    <div
                      style={{
                        fontSize: 22,
                        fontWeight: 800,
                        color: '#A78BFA',
                        fontFamily: FONT_MONO,
                        marginBottom: 8,
                      }}
                    >
                      0{idx + 1}
                    </div>
                    <div style={{ fontSize: 38, fontWeight: 800, color: '#F8FAFC' }}>{node}</div>
                  </div>
                  {idx < scene.diagram_nodes.length - 1 && (
                    <div
                      style={{
                        textAlign: 'center',
                        fontSize: 38,
                        color: '#7C5CFF',
                        fontWeight: 900,
                        lineHeight: 0.9,
                        opacity: s,
                      }}
                    >
                      ↓
                    </div>
                  )}
                </React.Fragment>
              );
            })}
          </div>
        )}

        {(scene.visual_type === 'concept' || scene.visual_type === 'outro') && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
            {scene.bullets.map((bullet, idx) => {
              const s = spring({
                frame: Math.max(0, frame - idx * 8),
                fps,
                config: { damping: 15, stiffness: 140 },
              });
              return (
                <div
                  key={idx}
                  style={{
                    padding: '28px 30px',
                    borderRadius: 20,
                    background: '#141A2C',
                    borderLeft: '8px solid #7C5CFF',
                    fontSize: 38,
                    fontWeight: 700,
                    color: '#F1F5F9',
                    opacity: s,
                    transform: `translateX(${interpolate(s, [0, 1], [-24, 0])}px)`,
                  }}
                >
                  {bullet}
                </div>
              );
            })}
            {scene.visual_type === 'outro' && (
              <div
                style={{
                  marginTop: 18,
                  padding: '22px 28px',
                  borderRadius: 18,
                  background: 'linear-gradient(90deg, #7C5CFF, #0EA5E9)',
                  color: '#FFFFFF',
                  fontSize: 34,
                  fontWeight: 900,
                  textAlign: 'center',
                }}
              >
                Follow {channelName} for More .NET Tips
              </div>
            )}
          </div>
        )}

        {scene.visual_type === 'terminal' && (
          <div
            style={{
              background: '#090D16',
              borderRadius: 20,
              border: '2px solid #38BDF8',
              padding: 30,
              fontFamily: FONT_MONO,
            }}
          >
            <div style={{ color: '#38BDF8', fontSize: 30, marginBottom: 18 }}>
              &gt; {scene.terminal_command || 'dotnet run'}
            </div>
            <pre
              style={{
                margin: 0,
                color: '#A7F3D0',
                fontSize: 28,
                whiteSpace: 'pre-wrap',
                lineHeight: 1.5,
              }}
            >
              {scene.terminal_output || 'Build succeeded.'}
            </pre>
          </div>
        )}
      </div>

      {/* Punchy Callout Pill */}
      {scene.callout && (
        <div
          style={{
            marginTop: 42,
            padding: '20px 28px',
            borderRadius: 16,
            background: 'rgba(14, 165, 233, 0.2)',
            border: '1.5px solid rgba(56, 189, 248, 0.55)',
            color: '#BAE6FD',
            fontSize: 32,
            fontWeight: 800,
          }}
        >
          ⚡ {scene.callout}
        </div>
      )}
    </div>
  );
};

export const ShortVideo: React.FC<{ manifest: TutorialManifest }> = ({ manifest }) => {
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

  return (
    <AbsoluteFill
      style={{
        background: 'radial-gradient(circle at 50% 18%, #2E1065 0%, #0B0F1A 52%, #050811 100%)',
        color: '#F8FAFC',
        fontFamily: FONT_SANS,
      }}
    >
      {/* Subtle Grid */}
      <AbsoluteFill
        style={{
          backgroundImage:
            'linear-gradient(rgba(148,163,184,0.05) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.05) 1px, transparent 1px)',
          backgroundSize: '56px 56px',
          pointerEvents: 'none',
        }}
      />

      {/* Top Progress Bar */}
      <div
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          height: 10,
          background: 'rgba(255,255,255,0.1)',
          zIndex: 30,
        }}
      >
        <div
          style={{
            height: '100%',
            width: `${progressPct}%`,
            background: 'linear-gradient(90deg, #7C5CFF 0%, #38BDF8 100%)',
          }}
        />
      </div>

      {/* Top Brand Header */}
      <div
        style={{
          position: 'absolute',
          top: 48,
          left: 64,
          display: 'flex',
          alignItems: 'center',
          gap: 14,
          fontSize: 28,
          fontWeight: 800,
          color: '#CBD5E1',
          zIndex: 20,
        }}
      >
        <span style={{ width: 14, height: 14, borderRadius: '50%', background: '#7C5CFF' }} />
        {manifest.channel_name}
      </div>

      {/* Scenes + Audio */}
      {scheduledScenes.map(({ scene, from, durationFrames }) => (
        <Sequence key={scene.id} from={from} durationInFrames={durationFrames}>
          <AbsoluteFill>
            <ShortSceneView
              scene={scene}
              channelName={manifest.channel_name}
              series={manifest.series}
            />
            {scene.audio_file && <Audio src={staticFile(scene.audio_file)} />}
          </AbsoluteFill>
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
