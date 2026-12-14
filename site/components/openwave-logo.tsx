import Image from 'next/image';

/** Width to height of the supplied logo files (viewBox 0 0 345 64). */
const RATIO = 345 / 64;

/**
 * The OpenWave logo, used exactly as supplied in /public/brand: the black file on the
 * light theme, the white file on the dark theme. Never redraw or recolour it.
 */
export function OpenWaveLogo({ height, className = '' }: { height: number; className?: string }) {
  const width = Math.round(height * RATIO);
  return (
    <span className={`inline-flex shrink-0 ${className}`} style={{ width, height }}>
      <Image
        src="/brand/openwave-logo-black.svg"
        alt="OpenWave"
        width={width}
        height={height}
        unoptimized
        priority
        className="block dark:hidden"
      />
      <Image
        src="/brand/openwave-logo-white.svg"
        alt="OpenWave"
        width={width}
        height={height}
        unoptimized
        priority
        className="hidden dark:block"
      />
    </span>
  );
}
