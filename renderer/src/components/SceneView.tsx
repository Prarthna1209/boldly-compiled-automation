import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { highlightCSharpLine } from '../highlightCSharp';
import { Scene } from '../types';

const FONT_SANS = '"Segoe UI", "Inter", "Liberation Sans", system-ui, -apple-system, sans-serif';
const FONT_MONO = '"Cascadia Code", "JetBrains Mono", "DejaVu Sans Mono", "Consolas", monospace';

interface SceneViewProps {
  scene: Scene;
  channelName: string;
  series: string;
}

const CodeWindow: React.FC<{
  title: string;
  code: string;
  highlightLines?: number[];
  accentColor?: string;
  fontSize?: number;
}> = ({ title, code, highlightLines = [], accentColor = '#7C5CFF', fontSize = 26 }) => {
  const lines = code.replace(/\r\n/g, '\n').split('\n');
  const hasHighlights = highlightLines.length > 0;

  return (
    <div
      style={{
        background: '#111625',
        borderRadius: 18,
        border: `1.5px solid ${accentColor}55`,
        boxShadow: '0 24px 60px rgba(0,0,0,0.5)',
        overflow: 'hidden',
        width: '100%',
      }}
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '14px 22px',
          background: '#171D30',
          borderBottom: '1px solid rgba(255,255,255,0.08)',
        }}
      >
        <div style={{ display: 'flex', gap: 10 }}>
          <span style={{ width: 13, height: 13, borderRadius: '50%', background: '#FF5F56' }} />
          <span style={{ width: 13, height: 13, borderRadius: '50%', background: '#FFBD2E' }} />
          <span style={{ width: 13, height: 13, borderRadius: '50%', background: '#27C93F' }} />
        </div>
        <div
          style={{
            fontFamily: FONT_MONO,
            fontSize: 18,
            color: '#CBD5E1',
            letterSpacing: 0.4,
          }}
        >
          {title}
        </div>
        <div style={{ width: 50 }} />
      </div>

      <div style={{ padding: '24px 0', fontFamily: FONT_MONO, fontSize, lineHeight: 1.55 }}>
        {lines.map((line, i) => {
          const lineNum = i + 1;
          const isHighlighted = highlightLines.includes(lineNum);
          const opacity = hasHighlights ? (isHighlighted ? 1 : 0.42) : 1;

          return (
            <div
              key={i}
              style={{
                display: 'flex',
                padding: '2px 26px',
                background: isHighlighted ? `${accentColor}26` : 'transparent',
                borderLeft: isHighlighted ? `4px solid ${accentColor}` : '4px solid transparent',
                opacity,
              }}
            >
              <span
                style={{
                  width: 48,
                  color: '#64748B',
                  userSelect: 'none',
                  textAlign: 'right',
                  marginRight: 24,
                  flexShrink: 0,
                }}
              >
                {lineNum}
              </span>
              <span style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>
                {highlightCSharpLine(line)}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export const SceneView: React.FC<SceneViewProps> = ({ scene, channelName, series }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const introSpring = spring({
    frame,
    fps,
    config: { damping: 16, stiffness: 120 },
  });
  const fadeIn = interpolate(frame, [0, 12], [0, 1], { extrapolateRight: 'clamp' });
  const slideY = interpolate(introSpring, [0, 1], [28, 0]);

  if (scene.visual_type === 'title_card') {
    return (
      <div
        style={{
          flex: 1,
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          alignItems: 'center',
          textAlign: 'center',
          padding: '0 120px',
          opacity: fadeIn,
          transform: `translateY(${slideY}px)`,
        }}
      >
        <div
          style={{
            padding: '10px 26px',
            borderRadius: 999,
            background: 'rgba(124, 92, 255, 0.18)',
            border: '1.5px solid rgba(124, 92, 255, 0.6)',
            color: '#C4B5FD',
            fontSize: 22,
            fontWeight: 700,
            letterSpacing: 1.5,
            textTransform: 'uppercase',
            marginBottom: 34,
          }}
        >
          {series} • {channelName}
        </div>
        <h1
          style={{
            fontSize: 78,
            fontWeight: 800,
            color: '#F8FAFC',
            lineHeight: 1.12,
            margin: 0,
            maxWidth: 1480,
            letterSpacing: -1.5,
          }}
        >
          {scene.heading}
        </h1>
        {scene.subheading && (
          <p
            style={{
              fontSize: 34,
              color: '#94A3B8',
              marginTop: 28,
              maxWidth: 1180,
              lineHeight: 1.4,
            }}
          >
            {scene.subheading}
          </p>
        )}
        {scene.callout && (
          <div
            style={{
              marginTop: 48,
              padding: '14px 30px',
              borderRadius: 12,
              background: 'rgba(14, 165, 233, 0.15)',
              border: '1px solid rgba(56, 189, 248, 0.45)',
              color: '#7DD3FC',
              fontSize: 24,
              fontFamily: FONT_MONO,
            }}
          >
            &gt;_ {scene.callout}
          </div>
        )}
      </div>
    );
  }

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        padding: '74px 96px 104px 96px',
        fontFamily: FONT_SANS,
        opacity: fadeIn,
      }}
    >
      {/* Header */}
      <div style={{ marginBottom: 34, transform: `translateY(${slideY * 0.6}px)` }}>
        <div
          style={{
            fontSize: 20,
            fontWeight: 700,
            color: '#A78BFA',
            letterSpacing: 1.4,
            textTransform: 'uppercase',
            marginBottom: 8,
          }}
        >
          {scene.chapter}
        </div>
        <h2
          style={{
            fontSize: 52,
            fontWeight: 800,
            color: '#F8FAFC',
            margin: 0,
            letterSpacing: -0.8,
          }}
        >
          {scene.heading}
        </h2>
        {scene.subheading && (
          <p style={{ fontSize: 26, color: '#94A3B8', margin: '10px 0 0 0' }}>
            {scene.subheading}
          </p>
        )}
      </div>

      {/* Main Content Body */}
      <div style={{ flex: 1, display: 'flex', alignItems: 'center', width: '100%' }}>
        {scene.visual_type === 'code' && scene.code && (
          <div style={{ width: '100%', transform: `translateY(${slideY}px)` }}>
            <CodeWindow
              title={scene.filename || 'Program.cs'}
              code={scene.code}
              highlightLines={scene.highlight_lines}
              fontSize={27}
            />
          </div>
        )}

        {scene.visual_type === 'code_diff' && (
          <div style={{ display: 'flex', gap: 36, width: '100%', alignItems: 'stretch' }}>
            <div style={{ flex: 1, transform: `translateY(${slideY}px)` }}>
              <div
                style={{
                  display: 'inline-block',
                  marginBottom: 14,
                  padding: '6px 18px',
                  borderRadius: 8,
                  background: 'rgba(239, 68, 68, 0.2)',
                  border: '1px solid rgba(239, 68, 68, 0.5)',
                  color: '#FCA5A5',
                  fontSize: 20,
                  fontWeight: 700,
                }}
              >
                ✕ {scene.before_label || 'Avoid'}
              </div>
              <CodeWindow
                title="Before.cs"
                code={scene.before_code || ''}
                accentColor="#EF4444"
                fontSize={23}
              />
            </div>

            <div
              style={{
                flex: 1,
                opacity: interpolate(frame, [10, 26], [0, 1], { extrapolateRight: 'clamp' }),
                transform: `translateY(${interpolate(frame, [10, 26], [24, 0], {
                  extrapolateRight: 'clamp',
                })}px)`,
              }}
            >
              <div
                style={{
                  display: 'inline-block',
                  marginBottom: 14,
                  padding: '6px 18px',
                  borderRadius: 8,
                  background: 'rgba(34, 197, 94, 0.2)',
                  border: '1px solid rgba(34, 197, 94, 0.5)',
                  color: '#86EFAC',
                  fontSize: 20,
                  fontWeight: 700,
                }}
              >
                ✓ {scene.after_label || 'Recommended'}
              </div>
              <CodeWindow
                title="After.cs"
                code={scene.after_code || ''}
                accentColor="#22C55E"
                fontSize={23}
              />
            </div>
          </div>
        )}

        {scene.visual_type === 'terminal' && (
          <div
            style={{
              width: '100%',
              background: '#090D16',
              borderRadius: 18,
              border: '1.5px solid rgba(56, 189, 248, 0.45)',
              padding: 36,
              fontFamily: FONT_MONO,
              boxShadow: '0 24px 60px rgba(0,0,0,0.55)',
            }}
          >
            <div style={{ color: '#38BDF8', fontSize: 28, marginBottom: 24 }}>
              PS D:\BoldlyCompiled&gt;{' '}
              <span style={{ color: '#F8FAFC' }}>
                {(scene.terminal_command || 'dotnet run').slice(
                  0,
                  Math.max(1, Math.floor(frame * 1.4))
                )}
              </span>
            </div>
            <pre
              style={{
                margin: 0,
                color: '#A7F3D0',
                fontSize: 24,
                lineHeight: 1.6,
                whiteSpace: 'pre-wrap',
                opacity: interpolate(frame, [20, 34], [0, 1], { extrapolateRight: 'clamp' }),
              }}
            >
              {scene.terminal_output || 'Build succeeded. 0 Warning(s), 0 Error(s).'}
            </pre>
          </div>
        )}

        {scene.visual_type === 'diagram' && (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 24,
              width: '100%',
              flexWrap: 'wrap',
            }}
          >
            {scene.diagram_nodes.map((node, idx) => {
              const delay = idx * 12;
              const nodeSpring = spring({
                frame: Math.max(0, frame - delay),
                fps,
                config: { damping: 14, stiffness: 120 },
              });
              return (
                <React.Fragment key={idx}>
                  <div
                    style={{
                      minWidth: 320,
                      maxWidth: 390,
                      padding: '30px 28px',
                      borderRadius: 18,
                      background:
                        idx === scene.diagram_nodes.length - 1
                          ? 'linear-gradient(135deg, rgba(124,92,255,0.32), rgba(56,189,248,0.22))'
                          : '#151B2E',
                      border:
                        idx === scene.diagram_nodes.length - 1
                          ? '2px solid #8B5CF6'
                          : '1.5px solid rgba(148,163,184,0.28)',
                      transform: `scale(${interpolate(nodeSpring, [0, 1], [0.88, 1])})`,
                      opacity: nodeSpring,
                      boxShadow: '0 16px 40px rgba(0,0,0,0.35)',
                    }}
                  >
                    <div
                      style={{
                        fontSize: 18,
                        fontWeight: 700,
                        color: '#A78BFA',
                        marginBottom: 10,
                        fontFamily: FONT_MONO,
                      }}
                    >
                      STEP 0{idx + 1}
                    </div>
                    <div
                      style={{
                        fontSize: 28,
                        fontWeight: 700,
                        color: '#F8FAFC',
                        lineHeight: 1.35,
                      }}
                    >
                      {node}
                    </div>
                  </div>
                  {idx < scene.diagram_nodes.length - 1 && (
                    <div
                      style={{
                        fontSize: 40,
                        color: '#7C5CFF',
                        fontWeight: 800,
                        opacity: nodeSpring,
                      }}
                    >
                      →
                    </div>
                  )}
                </React.Fragment>
              );
            })}
          </div>
        )}

        {(scene.visual_type === 'concept' || scene.visual_type === 'outro') && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 22, width: '100%' }}>
            {scene.bullets.map((bullet, idx) => {
              const delay = idx * 10;
              const s = spring({
                frame: Math.max(0, frame - delay),
                fps,
                config: { damping: 16, stiffness: 120 },
              });
              return (
                <div
                  key={idx}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 22,
                    padding: '24px 32px',
                    borderRadius: 16,
                    background: '#141A2C',
                    borderLeft: '6px solid #7C5CFF',
                    opacity: s,
                    transform: `translateX(${interpolate(s, [0, 1], [-28, 0])}px)`,
                  }}
                >
                  <div
                    style={{
                      width: 42,
                      height: 42,
                      borderRadius: 10,
                      background: 'rgba(124, 92, 255, 0.24)',
                      color: '#C4B5FD',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      fontSize: 22,
                      fontWeight: 800,
                      flexShrink: 0,
                    }}
                  >
                    {idx + 1}
                  </div>
                  <div style={{ fontSize: 32, color: '#F1F5F9', fontWeight: 600 }}>{bullet}</div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Optional Callout Bar */}
      {scene.callout && (
        <div
          style={{
            marginTop: 28,
            padding: '16px 26px',
            borderRadius: 12,
            background: 'rgba(124, 92, 255, 0.16)',
            border: '1px solid rgba(167, 139, 250, 0.45)',
            color: '#E9D5FF',
            fontSize: 24,
            fontWeight: 600,
          }}
        >
          💡 {scene.callout}
        </div>
      )}
    </div>
  );
};
