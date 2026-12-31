import React from 'react';
import { AbsoluteFill } from 'remotion';
import { highlightCSharpLine } from './highlightCSharp';
import { TutorialManifest } from './types';

export const TutorialThumbnail: React.FC<{ manifest: TutorialManifest }> = ({ manifest }) => {
  const { thumbnail, channel_name } = manifest;
  const accent = thumbnail.accent_color || '#7C5CFF';
  const codeLines = (thumbnail.code_peek || 'var fast = orders.Any();').split('\n').slice(0, 4);

  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(circle at 80% 25%, ${accent}55 0%, #0D1224 48%, #060913 100%)`,
        padding: '58px 66px',
        fontFamily: '"Segoe UI", "Inter", system-ui, sans-serif',
        display: 'flex',
        flexDirection: 'row',
        alignItems: 'center',
        justifyContent: 'space-between',
      }}
    >
      {/* Left Headline Column */}
      <div style={{ width: '54%', display: 'flex', flexDirection: 'column', gap: 22 }}>
        <div
          style={{
            alignSelf: 'flex-start',
            padding: '10px 22px',
            borderRadius: 12,
            background: accent,
            color: '#FFFFFF',
            fontSize: 28,
            fontWeight: 900,
            letterSpacing: 1.2,
            textTransform: 'uppercase',
            boxShadow: `0 10px 30px ${accent}66`,
          }}
        >
          {thumbnail.badge}
        </div>

        <div
          style={{
            fontSize: 90,
            fontWeight: 900,
            color: '#FFFFFF',
            lineHeight: 1.03,
            letterSpacing: -2,
            textShadow: '0 8px 30px rgba(0,0,0,0.65)',
          }}
        >
          {thumbnail.headline}
        </div>

        {thumbnail.subtext && (
          <div
            style={{
              fontSize: 34,
              fontWeight: 700,
              color: '#CBD5E1',
            }}
          >
            {thumbnail.subtext}
          </div>
        )}

        <div
          style={{
            marginTop: 14,
            fontSize: 24,
            fontWeight: 700,
            color: '#94A3B8',
            letterSpacing: 1,
          }}
        >
          ● {channel_name.toUpperCase()}
        </div>
      </div>

      {/* Right Code Peek Card */}
      <div
        style={{
          width: '43%',
          transform: 'rotate(-2deg)',
          background: '#111827',
          borderRadius: 22,
          border: `3px solid ${accent}`,
          boxShadow: `0 25px 70px rgba(0,0,0,0.7), 0 0 40px ${accent}44`,
          overflow: 'hidden',
        }}
      >
        <div
          style={{
            display: 'flex',
            gap: 10,
            padding: '16px 22px',
            background: '#1E293B',
          }}
        >
          <span style={{ width: 14, height: 14, borderRadius: '50%', background: '#FF5F56' }} />
          <span style={{ width: 14, height: 14, borderRadius: '50%', background: '#FFBD2E' }} />
          <span style={{ width: 14, height: 14, borderRadius: '50%', background: '#27C93F' }} />
        </div>
        <div
          style={{
            padding: '26px 24px',
            fontFamily: '"Cascadia Code", "Consolas", monospace',
            fontSize: 23,
            lineHeight: 1.65,
          }}
        >
          {codeLines.map((line, i) => (
            <div key={i} style={{ whiteSpace: 'pre-wrap' }}>
              {highlightCSharpLine(line)}
            </div>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};
