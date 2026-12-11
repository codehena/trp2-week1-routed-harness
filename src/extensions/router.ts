// copperline-route: the Pi plugin. Thin glue around the pure core in ../core (tested offline).
// Per LLM call: signals -> engine advice -> switch pricer -> policy (floors last) -> pi.setModel / setThinkingLevel
// for the NEXT call -> one JSONL decision record. Errors (413/429/503) go to the error router.
// Off switch: env ROUTER_OFF=1, "enabled": false in config/policy.json, or "/route off" at runtime.
// Writes no prompt text and no keys: only sizes, model names, key SLOT numbers and decisions.
import { appendFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { loadPrices, priceOf, referenceCostUsd, type PriceTable, type Usage } from "../core/prices.ts";
import { priceStayVsSwitch, type PricerResult } from "../core/pricer.ts";
import { adviseRules, type Effort, type Signals, type Thresholds, type Tier } from "../core/engine.ts";
import { applyPolicy, isGemini, type Policy } from "../core/policy.ts";
import { routeError } from "../core/errorRouter.ts";

type PolicyFile = Policy & Thresholds & { startTier: Tier };

export default function (pi: ExtensionAPI) {
  // Paths are read when Pi loads the plugin, so a wrapper (harbor_agent/) can set them first.
  const CONFIG = process.env.ROUTER_CONFIG_DIR ?? new URL("../../config/", import.meta.url).pathname;
  const OUT = process.env.ROUTER_TRACE_DIR ?? `${process.cwd()}/.trp2`;
  const TRACE = `${OUT}/route-decisions.jsonl`;
  const RECEIPT = `${OUT}/receipt.json`;
  const prices: PriceTable = loadPrices(`${CONFIG}/prices.json`);
  const policy: PolicyFile = JSON.parse(readFileSync(`${CONFIG}/policy.json`, "utf8"));
  let enabled = policy.enabled && process.env.ROUTER_OFF !== "1";

  // Session state
  let call = 0;
  let tier: Tier = policy.startTier;
  let model = policy.models[tier];
  let lastEndMs: number | null = null;
  let sentEffort: unknown = null;
  let sentModel: string | null = null;
  let lastStatus: number | null = null;
  let sameErrorRun = 0;
  const outputs: number[] = [];
  const toolFails: boolean[] = []; // newest last
  const editsPerFile = new Map<string, number>();
  let callsWithoutProgress = 0;
  let lastDecision: Record<string, unknown> | null = null;
  const totals = { calls: 0, switches: 0, refUsd: 0, refUsdIfAllStrong: 0, byModel: {} as Record<string, Usage & { calls: number }> };

  const write = (rec: Record<string, unknown>) => {
    mkdirSync(OUT, { recursive: true });
    appendFileSync(TRACE, JSON.stringify(rec) + "\n");
  };
  const tierOf = (m: string): Tier | null =>
    m === policy.models.strong ? "strong" : m === policy.models.cheap ? "cheap" : null;
  const setTo = async (target: string, ctx: any): Promise<boolean> => {
    const [provider, ...rest] = target.split("/");
    const found = ctx.modelRegistry.find(provider, rest.join("/"));
    return found ? Boolean(await pi.setModel(found)) : false;
  };

  pi.on("session_start", async (_e, ctx) => {
    if (!enabled) return;
    const cur = ctx.model ? `${ctx.model.provider}/${ctx.model.id}` : null;
    if (cur !== policy.models[policy.startTier]) await setTo(policy.models[policy.startTier], ctx);
    pi.setThinkingLevel(policy.effort[policy.startTier] as any);
    write({ kind: "session_start", t: new Date().toISOString(), policyVersion: policy.version, pricesVersion: prices.version, startModel: model, enabled });
  });

  pi.on("before_provider_request", (event, ctx) => {
    const p = event.payload as Record<string, any>;
    sentModel = ctx.model ? `${ctx.model.provider}/${ctx.model.id}` : null;
    sentEffort = p?.reasoning_effort ?? p?.reasoning ?? p?.config?.thinkingConfig ?? p?.generationConfig?.thinkingConfig ?? null;
    lastStatus = null;
  });

  pi.on("after_provider_response", (event) => {
    lastStatus = event.status;
  });

  pi.on("tool_call", (event: any) => {
    const path = event?.input?.path ?? event?.input?.file_path;
    if ((event?.toolName === "edit" || event?.toolName === "write") && typeof path === "string")
      editsPerFile.set(path, (editsPerFile.get(path) ?? 0) + 1);
  });

  pi.on("message_end", async (event, ctx) => {
    const m: any = event.message;
    if (m.role === "toolResult") {
      toolFails.push(Boolean(m.isError));
      if (!m.isError && (m.toolName === "edit" || m.toolName === "write")) callsWithoutProgress = 0;
      return;
    }
    if (m.role !== "assistant") return;

    call += 1;
    const now = Date.now();
    const ranModel = `${m.provider}/${m.model}`;
    const u: Usage = { uncachedInput: m.usage.input, cacheRead: m.usage.cacheRead, cacheWrite: m.usage.cacheWrite, output: m.usage.output };
    let refUsd: number | null = null;
    try {
      refUsd = referenceCostUsd(priceOf(prices, ranModel), u);
      totals.refUsd += refUsd;
      totals.refUsdIfAllStrong += referenceCostUsd(priceOf(prices, policy.models.strong), u); // estimate, same tokens
    } catch { /* model not in the price table: recorded as null, never guessed */ }
    const bm = (totals.byModel[ranModel] ??= { calls: 0, uncachedInput: 0, cacheRead: 0, cacheWrite: 0, output: 0 });
    bm.calls += 1; bm.uncachedInput += u.uncachedInput; bm.cacheRead += u.cacheRead; bm.cacheWrite += u.cacheWrite; bm.output += u.output;
    totals.calls += 1;

    const base = {
      kind: "call", t: new Date(now).toISOString(), call, ranModel, sentModel,
      decidedEffort: policy.effort[tier], sentEffort, thinkingLevel: m.thinkingLevel ?? null,
      stopReason: m.stopReason, httpStatus: lastStatus, latencyMs: now - m.timestamp,
      usage: u, actualUsd: 0, referenceUsd: refUsd,
    };
    const gapS = lastEndMs === null ? 0 : (m.timestamp - lastEndMs) / 1000;
    lastEndMs = now;

    // --- errors: 413 / 429 / 503 go to the error router ---
    if (m.stopReason === "error") {
      const status = lastStatus ?? Number(/\b(413|429|503)\b/.exec(String(m.errorMessage ?? ""))?.[1] ?? 0);
      sameErrorRun += 1;
      const other = tier === "strong" ? policy.models.cheap : policy.models.strong;
      const fallback = enabled && !(policy.floors.noMidSessionSwitchIntoGemini && isGemini(other)) ? other : null;
      const action = routeError({ status, model: ranModel, keySlot: 0, keySlots: 1, consecutiveFailures: sameErrorRun, fallbackModel: fallback });
      let applied = false;
      if (action.kind === "switch_provider") {
        applied = await setTo(action.toModel, ctx);
        if (applied) { tier = tierOf(action.toModel) ?? tier; model = action.toModel; totals.switches += 1; }
      }
      lastDecision = { ...base, errorStatus: status, routerAction: action, applied, error: String(m.errorMessage ?? "").slice(0, 200) };
      write(lastDecision);
      return;
    }
    sameErrorRun = 0;
    outputs.push(u.output);
    callsWithoutProgress += 1;

    // --- signals -> engine -> pricer -> policy ---
    const last5 = toolFails.slice(-5);
    const signals: Signals = {
      callIndex: call + 1, currentTier: tier,
      failedCommandsInLast5: last5.filter(Boolean).length,
      failuresInLast3Calls: toolFails.slice(-3).filter(Boolean).length,
      maxEditsToOneFile: Math.max(0, ...editsPerFile.values()),
      callsWithoutProgress,
    };
    const advice = adviseRules(signals, policy);
    let price: PricerResult | null = null;
    if (advice.tier !== tier) {
      const recent = outputs.slice(-5).sort((a, b) => a - b);
      price = priceStayVsSwitch({
        prefixTokens: u.uncachedInput + u.cacheRead + u.output, newTokens: 0,
        expectedOutputTokens: recent[Math.floor(recent.length / 2)] ?? 0, secondsSinceLastCall: gapS,
        current: priceOf(prices, model), candidate: priceOf(prices, policy.models[advice.tier]),
      });
    }
    const decision = applyPolicy(advice, { ...policy, enabled }, {
      callIndex: call + 1, currentTier: tier, taskReferenceSpendUsd: totals.refUsd, price,
    });
    let applied = !decision.switched;
    if (decision.switched) {
      applied = await setTo(decision.model, ctx);
      if (applied) { tier = decision.tier; model = decision.model; totals.switches += 1; }
    }
    if (enabled) pi.setThinkingLevel(decision.effort as any);

    lastDecision = {
      ...base, enabled, signals, advice, policyRule: decision.ruleFired,
      stayUsd: price?.stayUsd ?? null, switchUsd: price?.switchUsd ?? null, priceReason: price?.reason ?? null,
      nextModel: model, nextEffort: decision.effort as Effort, switched: decision.switched, applied,
    };
    write(lastDecision);
  });

  const receipt = () => ({
    kind: "receipt", policyVersion: policy.version, pricesVersion: prices.version, enabled,
    calls: totals.calls, switches: totals.switches, byModel: totals.byModel,
    actualSpendUsd: 0,
    referenceSpendUsd: Number(totals.refUsd.toFixed(6)),
    referenceSpendIfAllOnStrongUsd_estimate: Number(totals.refUsdIfAllStrong.toFixed(6)),
    note: "Reference spend = reported tokens x published prices (config/prices.json). The all-on-strong figure reuses the same tokens, so it is an estimate, not a measurement.",
  });

  pi.on("agent_settled", async () => {
    mkdirSync(OUT, { recursive: true });
    writeFileSync(RECEIPT, JSON.stringify(receipt(), null, 2));
    process.stderr.write(`[route] receipt: ${totals.calls} calls, ${totals.switches} switches, actual $0, reference $${totals.refUsd.toFixed(4)}\n`);
  });

  pi.registerCommand("route", {
    description: "Explain the last routing decision; '/route off' or '/route on' toggles routing",
    handler: async (args: string, ctx: any) => {
      const a = (args ?? "").trim();
      if (a === "off" || a === "on") {
        enabled = a === "on";
        write({ kind: "toggle", t: new Date().toISOString(), enabled });
        ctx.ui.notify(`routing ${enabled ? "on" : "off"}`, "info");
        return;
      }
      const d = lastDecision as any;
      const text = !d ? "no calls yet"
        : `call ${d.call}: ran ${d.ranModel}; ${d.policyRule ?? d.routerAction?.reason}; next ${d.nextModel ?? model}` +
          (d.stayUsd !== null && d.stayUsd !== undefined ? `; stay $${d.stayUsd.toFixed(5)} vs switch $${d.switchUsd.toFixed(5)}` : "") +
          `; task so far: actual $0, reference $${totals.refUsd.toFixed(4)}`;
      ctx.ui.notify(text, "info");
    },
  });
}
