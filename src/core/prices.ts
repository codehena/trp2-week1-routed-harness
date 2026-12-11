// Shared price table (config/prices.json), read the same way by analysis/prices.py.
// Python analogue: a Pydantic model loaded from JSON. `interface` = typing.Protocol / TypedDict.
import { readFileSync } from "node:fs";

export interface ModelPrice {
  input: number; // USD per 1M uncached input tokens
  cachedInput: number; // USD per 1M cached (cache-read) input tokens
  cacheWrite: number; // USD per 1M tokens written to cache (0 for implicit caching)
  output: number; // USD per 1M output tokens (reasoning tokens are billed as output)
  minCacheTokens: number;
  cacheTtlSeconds: number;
}

export interface PriceTable {
  version: string;
  models: Record<string, ModelPrice>;
}

export interface Usage {
  uncachedInput: number;
  cacheRead: number;
  cacheWrite: number;
  output: number;
}

export function loadPrices(path: string): PriceTable {
  return JSON.parse(readFileSync(path, "utf8")) as PriceTable;
}

export function priceOf(table: PriceTable, model: string): ModelPrice {
  const p = table.models[model];
  if (!p) throw new Error(`no reference price for model ${model}`);
  return p;
}

// Reference cost of one call from the usage the provider reported. Actual spend is $0 (free tiers).
export function referenceCostUsd(p: ModelPrice, u: Usage): number {
  return (
    (u.uncachedInput * p.input + u.cacheRead * p.cachedInput + u.cacheWrite * p.cacheWrite + u.output * p.output) /
    1_000_000
  );
}
