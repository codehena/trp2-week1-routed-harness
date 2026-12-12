// Run: scripts/test.sh (node --test inside the pinned node image; Node 22 strips the types).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { loadPrices, priceOf, referenceCostUsd, type ModelPrice } from "./prices.ts";
import { priceStayVsSwitch } from "./pricer.ts";
import { routeError } from "./errorRouter.ts";
import { adviseRules, type Thresholds } from "./engine.ts";
import { applyPolicy, type Policy } from "./policy.ts";
import { paceWaitMs } from "./pace.ts";

const root = new URL("../../", import.meta.url);
const table = loadPrices(new URL("config/prices.json", root).pathname);
const H = priceOf(table, "google/gemini-4-hydrogen");
const N = priceOf(table, "openrouter/nvidia/nemotron-3-ultra-550b-a55b:free");
const close = (a: number, b: number) => assert.ok(Math.abs(a - b) < 1e-9, `${a} != ${b}`);

test("current pool (config/policy.json models): gap is >= 3x on input, cached input and output (tutor rule)", () => {
  const pol = JSON.parse(readFileSync(new URL("config/policy.json", root), "utf8"));
  const A = priceOf(table, pol.models.strong), B = priceOf(table, pol.models.cheap);
  assert.ok(A.input / B.input >= 3, `input ratio ${A.input / B.input}`);
  assert.ok(A.output / B.output >= 3, `output ratio ${A.output / B.output}`);
  assert.ok(A.cachedInput / B.cachedInput >= 3, `cached ratio ${A.cachedInput / B.cachedInput}`);
});

test("former pool (Hydrogen/Nemotron 3 Ultra): gap is >= 3x on input and output (tutor rule)", () => {
  assert.ok(H.input / N.input >= 3, `input ratio ${H.input / N.input}`);
  assert.ok(H.output / N.output >= 3, `output ratio ${H.output / N.output}`);
});

test("parity fixture: TS reference cost matches the hand-worked values (Python checks the same file)", () => {
  const fx = JSON.parse(readFileSync(new URL("tests/fixtures/parity.json", root), "utf8"));
  for (const c of fx.cases) close(referenceCostUsd(priceOf(table, c.model), c.usage), c.expectedUsd);
});

test("cost formula reproduces Pi's own catalogue cost on Experiment 1 r1 (Flash-Lite, incl. a cache hit)", () => {
  // Flash-Lite prices from notes/PROVIDERS.md (aistudio pricing, read 2026-12-08); not in the pool, used only here.
  const FL: ModelPrice = { input: 0.25, cachedInput: 0.025, cacheWrite: 0, output: 1.5, minCacheTokens: 4096, cacheTtlSeconds: 300 };
  const lines = readFileSync(new URL("experiments/exp1/logs/r1-flashlite-to-hydrogen.jsonl", root), "utf8")
    .trim().split("\n").map((l) => JSON.parse(l))
    .filter((r) => r.kind === "reply" && r.model === "google/gemini-3.1-flash-lite");
  assert.equal(lines.length, 3);
  for (const r of lines) close(referenceCostUsd(FL, r), r.catalogCostUsd);
});

test("pricer: warm 16k prefix, small output -> staying on Hydrogen beats a cold switch to Nemotron", () => {
  const r = priceStayVsSwitch({ prefixTokens: 16000, newTokens: 0, expectedOutputTokens: 0, secondsSinceLastCall: 10, current: H, candidate: N });
  assert.equal(r.cacheAssumedWarm, true);
  close(r.stayUsd, 0.0012);
  close(r.switchUsd, 0.0048);
  assert.ok(r.switchSavesUsd < 0);
});

test("pricer: with 1,000 output tokens the switch wins; a cold cache makes staying cost full price", () => {
  const warm = priceStayVsSwitch({ prefixTokens: 16000, newTokens: 0, expectedOutputTokens: 1000, secondsSinceLastCall: 10, current: H, candidate: N });
  close(warm.stayUsd, 0.0087);
  close(warm.switchUsd, 0.006);
  assert.ok(warm.switchSavesUsd > 0);
  const cold = priceStayVsSwitch({ prefixTokens: 16000, newTokens: 0, expectedOutputTokens: 0, secondsSinceLastCall: 9999, current: H, candidate: N });
  assert.equal(cold.cacheAssumedWarm, false);
  close(cold.stayUsd, 0.024);
});

test("pricer: prefix below the 4,096 minimum is never assumed cached", () => {
  const r = priceStayVsSwitch({ prefixTokens: 4000, newTokens: 0, expectedOutputTokens: 0, secondsSinceLastCall: 1, current: H, candidate: N });
  assert.equal(r.cacheAssumedWarm, false);
});

test("error router: 413 switches provider, 429 rotates keys, 503 retries then rotates", () => {
  const base = { model: "m", keySlot: 0, keySlots: 2, consecutiveFailures: 1, fallbackModel: "other" };
  assert.equal(routeError({ ...base, status: 413 }).kind, "switch_provider");
  assert.deepEqual(routeError({ ...base, status: 429 }), { kind: "next_key", slot: 1, backoffMs: 2000, reason: "429: next key" });
  assert.equal(routeError({ ...base, status: 429, keySlot: 1 }).kind, "switch_provider");
  assert.equal(routeError({ ...base, status: 503 }).kind, "retry");
  assert.equal(routeError({ ...base, status: 503, consecutiveFailures: 3 }).kind, "next_key");
  assert.equal(routeError({ ...base, status: 503, consecutiveFailures: 3, keySlot: 1 }).kind, "switch_provider");
  assert.equal(routeError({ ...base, status: 413, fallbackModel: null }).kind, "give_up");
  assert.equal(routeError({ ...base, status: 400 }).kind, "give_up");
  assert.equal(routeError({ ...base, status: 429, retryAfterMs: 7000 }).kind === "next_key", true);
});

const policyFile = JSON.parse(readFileSync(new URL("config/policy.json", root), "utf8"));
const P: Policy = policyFile;
const T: Thresholds = policyFile;
const sig = { callIndex: 5, currentTier: "strong" as const, failedCommandsInLast5: 0, failuresInLast3Calls: 0, maxEditsToOneFile: 0, callsWithoutProgress: 0 };

test("engine: steady progress on the strong model advises step-down; failures advise step-up", () => {
  assert.equal(adviseRules(sig, T).tier, "cheap");
  assert.equal(adviseRules({ ...sig, currentTier: "cheap", failedCommandsInLast5: 3 }, T).tier, "strong");
  assert.equal(adviseRules({ ...sig, callIndex: 2 }, T).rule, "stay: no signal");
});

test("policy floor: blocks a mid-session switch INTO Gemini, allows the switch OUT of it", () => {
  const up = applyPolicy({ tier: "strong", effort: "medium", confidence: "medium", rule: "x" }, P,
    { callIndex: 6, currentTier: "cheap", taskReferenceSpendUsd: 0, price: null });
  assert.equal(up.switched, false);
  assert.match(up.ruleFired, /floor: no mid-session switch into Gemini/);
  const down = applyPolicy({ tier: "cheap", effort: "medium", confidence: "medium", rule: "x" }, P,
    { callIndex: 6, currentTier: "strong", taskReferenceSpendUsd: 0, price: null });
  assert.equal(down.switched, true);
  assert.equal(down.model, P.models.cheap);
});

test("off switch: routing disabled keeps the current model whatever the engine says", () => {
  const d = applyPolicy({ tier: "cheap", effort: "low", confidence: "high", rule: "x" }, { ...P, enabled: false },
    { callIndex: 6, currentTier: "strong", taskReferenceSpendUsd: 0, price: null });
  assert.equal(d.switched, false);
  assert.equal(d.ruleFired, "off switch: routing disabled");
});

test("pricer veto: a step-down that costs more than staying is blocked", () => {
  const price = priceStayVsSwitch({ prefixTokens: 16000, newTokens: 0, expectedOutputTokens: 0, secondsSinceLastCall: 10, current: H, candidate: N });
  const d = applyPolicy({ tier: "cheap", effort: "medium", confidence: "medium", rule: "x" }, P,
    { callIndex: 6, currentTier: "strong", taskReferenceSpendUsd: 0, price });
  assert.equal(d.switched, false);
  assert.match(d.ruleFired, /^pricer/);
});

test("pace: first request never waits; the next waits out the rest of the interval; late requests do not wait", () => {
  assert.equal(paceWaitMs(undefined, 1_000, 13_000), 0);
  assert.equal(paceWaitMs(1_000, 5_000, 13_000), 9_000);
  assert.equal(paceWaitMs(1_000, 20_000, 13_000), 0);
  assert.equal(paceWaitMs(1_000, 2_000, 0), 0);
});
