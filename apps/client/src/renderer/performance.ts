export const MAX_RENDER_PIXEL_RATIO = 1.25;
export const TARGET_RENDER_FPS = 60;
// Browser frame timestamps can be rounded to tenths of a millisecond.
const FRAME_TIME_TOLERANCE_MS = 0.1;

export interface FramePacer {
  nextDelta(frameTimeMs: number): number | null;
  reset(): void;
}

export function createFramePacer(targetFps = TARGET_RENDER_FPS): FramePacer {
  const frameIntervalMs = 1000 / Math.max(1, targetFps);
  let lastRenderTimeMs: number | undefined;
  let nextRenderTimeMs = 0;

  return {
    nextDelta(frameTimeMs) {
      if (!Number.isFinite(frameTimeMs)) return null;
      if (lastRenderTimeMs === undefined) {
        lastRenderTimeMs = frameTimeMs;
        nextRenderTimeMs = frameTimeMs + frameIntervalMs;
        return 0;
      }

      if (frameTimeMs <= lastRenderTimeMs) return null;
      if (!frameIntervalMs) {
        const elapsedMs=frameTimeMs-lastRenderTimeMs;
        // Native desktop refresh up to 240 Hz. An upper bound also keeps
        // uncapped headless browsers from issuing GPU work on every tick.
        if (elapsedMs<4) return null;
        lastRenderTimeMs=frameTimeMs;
        return elapsedMs/1000;
      }
      const timePastDeadlineMs = frameTimeMs - nextRenderTimeMs + FRAME_TIME_TOLERANCE_MS;
      if (timePastDeadlineMs < 0) return null;

      // Advance past missed render opportunities without queuing catch-up frames.
      nextRenderTimeMs += (Math.floor(timePastDeadlineMs / frameIntervalMs) + 1) * frameIntervalMs;
      const elapsedMs = frameTimeMs - lastRenderTimeMs;
      lastRenderTimeMs = frameTimeMs;
      return elapsedMs / 1000;
    },
    reset() {
      lastRenderTimeMs = undefined;
      nextRenderTimeMs = 0;
    },
  };
}

export function clampRenderPixelRatio(devicePixelRatio: number): number {
  return Math.min(Math.max(devicePixelRatio, 1), MAX_RENDER_PIXEL_RATIO);
}
