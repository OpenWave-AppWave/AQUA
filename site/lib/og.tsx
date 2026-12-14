import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { ImageResponse } from 'next/og';

const fontDir = join(process.cwd(), 'node_modules/@fontsource/inter/files');

async function loadFonts() {
  const files = [
    ['latin', 400],
    ['latin-ext', 400],
    ['latin', 800],
    ['latin-ext', 800],
  ] as const;

  return Promise.all(
    files.map(async ([subset, weight]) => ({
      name: 'Inter',
      data: await readFile(join(fontDir, `inter-${subset}-${weight}-normal.woff`)),
      weight,
      style: 'normal' as const,
    })),
  );
}

// The AppWave wave, as a stroke: same shape as components/logo.tsx.
const wave =
  'M2 5.5c5.4 0 5.4 6 10.8 6s5.4-6 10.8-6 5.4 6 10.8 6 5.4-6 10.8-6 5.4 6 10.8 6 4.6-6 9.4-6';

export async function renderOgImage({
  title,
  description,
  section,
}: {
  title: string;
  description: string;
  section: string;
}) {
  const fonts = await loadFonts();

  return new ImageResponse(
    (
      <div
        style={{
          width: '100%',
          height: '100%',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          padding: '72px 80px',
          background: '#0b0b10',
          color: '#ffffff',
          fontFamily: 'Inter',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 20 }}>
          <div style={{ display: 'flex', flexDirection: 'column' }}>
            <span style={{ fontSize: 44, fontWeight: 800, letterSpacing: -2, lineHeight: 1 }}>
              aqua
            </span>
            <svg width="92" height="23" viewBox="0 0 64 16" style={{ marginLeft: 22, marginTop: -2 }}>
              <path d={wave} stroke="#ffffff" strokeWidth="3.4" strokeLinecap="round" fill="none" />
            </svg>
          </div>
          <span style={{ fontSize: 28, color: '#99a1af', marginLeft: 8 }}>{section}</span>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 24, maxWidth: 980 }}>
          <span style={{ fontSize: 72, fontWeight: 800, letterSpacing: -3, lineHeight: 1.04 }}>
            {title}
          </span>
          {description ? (
            <span style={{ fontSize: 30, color: '#cdd1d8', lineHeight: 1.35 }}>{description}</span>
          ) : null}
        </div>

        <svg width="1040" height="40" viewBox="0 0 260 10" preserveAspectRatio="none">
          <path
            d="M0 5c10.8 0 10.8 4 21.7 4s10.8-8 21.6-8 10.9 8 21.7 8 10.8-8 21.7-8 10.8 8 21.6 8 10.9-8 21.7-8 10.8 8 21.7 8 10.8-8 21.6-8 10.9 8 21.7 8 10.8-8 21.7-8 10.8 8 21.6 8 10.9-8 21.7-8"
            stroke="#26262d"
            strokeWidth="1.6"
            fill="none"
          />
        </svg>
      </div>
    ),
    { width: 1200, height: 630, fonts },
  );
}
