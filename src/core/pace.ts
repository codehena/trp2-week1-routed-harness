// Pacing: how long to wait before the next request to a provider so we stay under its free-tier
// requests-per-minute limit. Pure, no Pi imports. Used by src/extensions/pace.ts in ALL configs (A, B, Best).
// Why: Pi 1.8.0 never retries an error whose text contains "quota exceeded" (pi-ai/dist/utils/retry.js,
// NON_RETRYABLE_PROVIDER_LIMIT_ERROR_PATTERN), and Google's per-MINUTE free-tier 429 says exactly that,
// so one throttle ends the whole run (KNOWN_GAPS 35). Spacing requests avoids the 429 instead of retrying it.

/** Milliseconds to wait so that this request starts at least `intervalMs` after the previous one. */
export function paceWaitMs(lastSentMs: number | undefined, nowMs: number, intervalMs: number): number {
  if (lastSentMs === undefined || intervalMs <= 0) return 0;
  return Math.max(0, lastSentMs + intervalMs - nowMs);
}
