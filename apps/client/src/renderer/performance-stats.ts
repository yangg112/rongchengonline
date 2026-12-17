export interface PerformanceStats {
  fps: number;
  frameTimeMs: number;
  drawCalls: number;
}

export interface PerformanceSampler {
  record(frameTimeMs: number, drawCalls: number): PerformanceStats | null;
}

export function createPerformanceSampler(sampleIntervalMs = 500): PerformanceSampler {
  let elapsedMs = 0;
  let frameCount = 0;
  let totalFrameTimeMs = 0;
  let latestDrawCalls = 0;

  return {
    record(frameTimeMs, drawCalls) {
      if (!Number.isFinite(frameTimeMs) || frameTimeMs <= 0) {
        return null;
      }

      const safeFrameTimeMs = frameTimeMs;
      elapsedMs += safeFrameTimeMs;
      frameCount += 1;
      totalFrameTimeMs += safeFrameTimeMs;
      latestDrawCalls = drawCalls;

      if (elapsedMs < sampleIntervalMs || elapsedMs === 0) {
        return null;
      }

      const stats = {
        fps: Math.round((frameCount / elapsedMs) * 1000),
        frameTimeMs: totalFrameTimeMs / frameCount,
        drawCalls: latestDrawCalls,
      };

      elapsedMs = 0;
      frameCount = 0;
      totalFrameTimeMs = 0;
      return stats;
    },
  };
}
