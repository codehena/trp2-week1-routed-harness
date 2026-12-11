// Switch pricer: what the NEXT call costs if we stay on the current model vs switch to another.
// Pure function, no Pi imports. All costs are reference USD (we pay $0 on free tiers).
//
// Model of a call: the request = prefix (everything already sent before) + new tokens.
// Staying: the prefix may be a cache hit if the cache is warm (gap < TTL) and big enough (>= min tokens).
// Switching: the new model has never seen this prefix, so it is all uncached input, plus any cache-write premium.
// Output is priced too: a cheaper model can win on output even when it loses the cache (DESIGN.md).
import type { ModelPrice } from "./prices.ts";

export interface PricerInput {
  prefixTokens: number; // tokens of the conversation already sent on the current model
  newTokens: number; // tokens added since the last call (tool results, user turn)
  expectedOutputTokens: number; // estimate, e.g. median of the last calls' output
  secondsSinceLastCall: number;
  current: ModelPrice;
  candidate: ModelPrice;
}

export interface PricerResult {
  stayUsd: number;
  switchUsd: number;
  switchSavesUsd: number; // > 0 means switching is cheaper for the next call
  cacheAssumedWarm: boolean;
  reason: string;
}

const perM = (tokens: number, usdPerM: number) => (tokens * usdPerM) / 1_000_000;

export function cacheWarm(prefixTokens: number, secondsSinceLastCall: number, p: ModelPrice): boolean {
  return prefixTokens >= p.minCacheTokens && secondsSinceLastCall < p.cacheTtlSeconds;
}

export function priceStayVsSwitch(x: PricerInput): PricerResult {
  const warm = cacheWarm(x.prefixTokens, x.secondsSinceLastCall, x.current);
  const stayInput = warm
    ? perM(x.prefixTokens, x.current.cachedInput) + perM(x.newTokens, x.current.input)
    : perM(x.prefixTokens + x.newTokens, x.current.input);
  const stayUsd = stayInput + perM(x.expectedOutputTokens, x.current.output);

  const all = x.prefixTokens + x.newTokens;
  const switchUsd =
    perM(all, x.candidate.input) + perM(all, x.candidate.cacheWrite) + perM(x.expectedOutputTokens, x.candidate.output);

  const switchSavesUsd = stayUsd - switchUsd;
  const reason =
    `stay ${warm ? "warm" : "cold"} $${stayUsd.toFixed(5)} vs switch cold $${switchUsd.toFixed(5)} ` +
    `(prefix ${x.prefixTokens}, new ${x.newTokens}, out~${x.expectedOutputTokens})`;
  return { stayUsd, switchUsd, switchSavesUsd, cacheAssumedWarm: warm, reason };
}
