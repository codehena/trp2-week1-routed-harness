// Error router: what to do after a failed provider call. Pure function, no Pi imports.
// Rules from the tutors' 11 Dec guide:
//   429 rate/daily limit -> back off, then the next key of the same provider (if any), else the other provider
//   503 overloaded       -> retry with backoff; after `max503Retries` in a row, the other key, then the other provider
//   413 too large        -> retrying won't help: switch provider at once
//   anything else (400, 401, ...) -> give up; we do not hide errors we do not understand
// Keys are never seen here: only a slot number per provider, so logs can name the slot, never the key.

export type RouteAction =
  | { kind: "retry"; backoffMs: number; reason: string }
  | { kind: "next_key"; slot: number; backoffMs: number; reason: string }
  | { kind: "switch_provider"; toModel: string; reason: string }
  | { kind: "give_up"; reason: string };

export interface ErrorState {
  status: number;
  model: string; // model that failed
  keySlot: number; // 0-based slot in use
  keySlots: number; // how many key slots this provider has
  consecutiveFailures: number; // same status, same model, in a row, INCLUDING this one
  fallbackModel: string | null; // the other provider's model, or null if none is allowed (policy floor)
  retryAfterMs?: number; // from a Retry-After header, if any
}

export const ROUTER_DEFAULTS = { baseBackoffMs: 2000, maxBackoffMs: 60000, max503Retries: 2 };

export function backoffMs(attempt: number, retryAfterMs?: number, d = ROUTER_DEFAULTS): number {
  if (retryAfterMs !== undefined && retryAfterMs >= 0) return Math.min(retryAfterMs, d.maxBackoffMs);
  return Math.min(d.baseBackoffMs * 2 ** Math.max(0, attempt - 1), d.maxBackoffMs);
}

function otherProvider(s: ErrorState, why: string): RouteAction {
  return s.fallbackModel
    ? { kind: "switch_provider", toModel: s.fallbackModel, reason: why }
    : { kind: "give_up", reason: `${why}; no fallback model allowed` };
}

export function routeError(s: ErrorState, d = ROUTER_DEFAULTS): RouteAction {
  const nextSlot = s.keySlot + 1 < s.keySlots ? s.keySlot + 1 : null;
  switch (s.status) {
    case 413:
      return otherProvider(s, "413 request too large: retry will not help");
    case 429:
      if (nextSlot !== null)
        return { kind: "next_key", slot: nextSlot, backoffMs: backoffMs(1, s.retryAfterMs, d), reason: "429: next key" };
      return otherProvider(s, "429 and no unused key slot");
    case 503:
      if (s.consecutiveFailures <= d.max503Retries)
        return { kind: "retry", backoffMs: backoffMs(s.consecutiveFailures, s.retryAfterMs, d), reason: "503: retry" };
      if (nextSlot !== null)
        return { kind: "next_key", slot: nextSlot, backoffMs: backoffMs(1, s.retryAfterMs, d), reason: "repeated 503: other key" };
      return otherProvider(s, "repeated 503 on every key");
    default:
      return { kind: "give_up", reason: `${s.status}: not a routable error` };
  }
}
