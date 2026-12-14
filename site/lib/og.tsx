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

/** The white OpenWave logo file, embedded as it is. */
async function loadLogo() {
  const svg = await readFile(join(process.cwd(), 'public/brand/openwave-logo-white.svg'));
  return `data:image/svg+xml;base64,${svg.toString('base64')}`;
}

export async function renderOgImage({
  title,
  description,
  section,
}: {
  title: string;
  description: string;
  section: string;
}) {
  const [fonts, logo] = await Promise.all([loadFonts(), loadLogo()]);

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
        <div style={{ display: 'flex', alignItems: 'center', gap: 24 }}>
          {/* eslint-disable-next-line @next/next/no-img-element -- next/og renders plain img only */}
          <img src={logo} width={194} height={36} alt="OpenWave" />
          <div style={{ width: 2, height: 36, background: '#26262d' }} />
          <span style={{ fontSize: 34, fontWeight: 800, letterSpacing: -1, lineHeight: 1 }}>AQUA</span>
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

        <span style={{ fontSize: 24, color: '#99a1af' }}>github.com/OpenWave-AppWave/AQUA</span>
      </div>
    ),
    { width: 1200, height: 630, fonts },
  );
}
