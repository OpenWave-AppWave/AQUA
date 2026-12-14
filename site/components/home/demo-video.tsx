"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Pause, Play } from "lucide-react";

/**
 * A real Claude Code session, recorded with VHS and edited frame by frame. Nothing loads until
 * the reader gets near it; it plays muted while in view and stops when it leaves. Readers who
 * prefer less motion get the poster and a play button. The transcript carries the same text.
 * `base` is the folder of one language's files, such as /demo/en, since the captions are burned in.
 */
export function DemoVideo({
  base,
  caption,
  transcriptLabel,
  transcript,
  play,
  pause,
}: {
  base: string;
  caption: string;
  transcriptLabel: string;
  transcript: string;
  play: string;
  pause: string;
}) {
  const video = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  const chosen = useRef<boolean | null>(null); // the reader's own play or pause wins over scrolling
  const id = useId();

  useEffect(() => {
    const el = video.current;
    if (!el) return;
    const reduce = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting && !reduce && chosen.current !== false) {
          el.play().catch(() => {});
        } else if (!entry.isIntersecting) {
          el.pause();
        }
      },
      { threshold: 0.5 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  function toggle() {
    const el = video.current;
    if (!el) return;
    if (el.paused) {
      chosen.current = true;
      el.play().catch(() => {});
    } else {
      chosen.current = false;
      el.pause();
    }
  }

  return (
    <figure className="w-full">
      <div>
        <div className="relative overflow-hidden rounded-2xl bg-[#0b0b10] shadow-[0_0_0_1px_var(--aq-line),0_24px_64px_-32px_rgb(0_0_0/0.5)]">
          <video
            ref={video}
            className="block aspect-video w-full"
            width={1280}
            height={720}
            muted
            loop
            playsInline
            preload="none"
            poster={`${base}/aqua-demo-poster.webp`}
            aria-describedby={`${id}-transcript`}
            onPlay={() => setPlaying(true)}
            onPause={() => setPlaying(false)}
          >
            <source
              src={`${base}/aqua-demo-1080p.webm`}
              type="video/webm"
              media="(min-width: 1024px)"
            />
            <source
              src={`${base}/aqua-demo-1080p.mp4`}
              type="video/mp4"
              media="(min-width: 1024px)"
            />
            <source src={`${base}/aqua-demo-720p.webm`} type="video/webm" />
            <source src={`${base}/aqua-demo-720p.mp4`} type="video/mp4" />
          </video>
          <button
            type="button"
            onClick={toggle}
            aria-label={playing ? pause : play}
            className="absolute bottom-3 right-3 grid size-10 place-items-center rounded-full border border-white/15 bg-black/60 text-white backdrop-blur transition-colors hover:bg-black/80"
          >
            {playing ? (
              <Pause className="size-4" aria-hidden="true" />
            ) : (
              <Play className="size-4" aria-hidden="true" />
            )}
          </button>
        </div>
      </div>
      <figcaption className="mt-3 flex flex-col gap-1 text-[0.8125rem] text-aq-muted sm:flex-row sm:items-baseline sm:justify-between">
        <span>{caption}</span>
        <details className="group sm:text-right">
          <summary className="inline-flex min-h-10 cursor-pointer list-none items-center underline decoration-aq-line underline-offset-4 hover:text-aq-strong [&::-webkit-details-marker]:hidden">
            {transcriptLabel}
          </summary>
          <pre
            id={`${id}-transcript`}
            className="aq-surface mt-2 max-h-80 overflow-auto whitespace-pre-wrap p-4 text-left font-mono text-[0.75rem] leading-5 text-aq-body"
          >
            {transcript}
          </pre>
        </details>
      </figcaption>
    </figure>
  );
}
