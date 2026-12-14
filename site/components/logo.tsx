import type { SVGProps } from 'react';

/**
 * The wave from the AppWave logo, redrawn as a stroke so it scales cleanly.
 * Three crests, the same proportions as the brand mark.
 */
export function WaveMark(props: SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 64 16" fill="none" aria-hidden="true" {...props}>
      <path
        d="M2 5.5c5.4 0 5.4 6 10.8 6s5.4-6 10.8-6 5.4 6 10.8 6 5.4-6 10.8-6 5.4 6 10.8 6 4.6-6 9.4-6"
        stroke="currentColor"
        strokeWidth="3.4"
        strokeLinecap="round"
      />
    </svg>
  );
}

/** Wordmark: "aqua" set heavy and tight, the wave under it, as in the AppWave logo. */
export function AquaLogo({ className }: { className?: string }) {
  return (
    <span className={`inline-flex flex-col items-start leading-none ${className ?? ''}`}>
      <span className="text-[1.15rem] font-extrabold tracking-[-0.04em]">aqua</span>
      <WaveMark className="-mt-[1px] h-[6px] w-[42px] translate-x-[10px]" />
    </span>
  );
}
