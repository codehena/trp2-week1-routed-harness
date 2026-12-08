// Experiment 1 (requirement 9): does a model or effort change made mid-run apply at the next LLM call,
// and what do cached / uncached tokens do across the change?
// Not the router. Configured by env vars so one file serves every run:
//   EXP_RUN          run label, used as the log file name (required)
//   EXP_SWITCH_AFTER switch after this many completed assistant replies (default: never)
//   EXP_SWITCH_TO    "provider/modelId" to switch to, e.g. "google/gemini-4-hydrogen"
//   EXP_EFFORT_TO    thinking level to set instead of / as well as the model, e.g. "high"
// Logs to /work/.trp2/exp/<EXP_RUN>.jsonl. Writes NO prompt text: only sizes and hashes.
import { appendFileSync, mkdirSync } from "node:fs";
import { createHash } from "node:crypto";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const RUN = process.env.EXP_RUN ?? "unnamed";
const SWITCH_AFTER = process.env.EXP_SWITCH_AFTER ? Number(process.env.EXP_SWITCH_AFTER) : undefined;
const SWITCH_TO = process.env.EXP_SWITCH_TO;
const EFFORT_TO = process.env.EXP_EFFORT_TO;
const DIR = "/work/.trp2/exp";
const FILE = `${DIR}/${RUN}.jsonl`;

function log(kind: string, data: Record<string, unknown>): void {
  mkdirSync(DIR, { recursive: true });
  appendFileSync(FILE, JSON.stringify({ run: RUN, kind, t: new Date().toISOString(), ...data }) + "\n");
}

const sha = (s: string) => createHash("sha256").update(s).digest("hex").slice(0, 12);

export default function (pi: ExtensionAPI) {
  let request = 0; // outgoing provider requests (includes retries)
  let reply = 0; // completed assistant replies
  let lastRawUsage: unknown = null;
  let switched = false;

  pi.on("session_start", async (_e, ctx) => {
    log("config", {
      startModel: ctx.model ? `${ctx.model.provider}/${ctx.model.id}` : null,
      startThinking: pi.getThinkingLevel(),
      switchAfter: SWITCH_AFTER ?? null,
      switchTo: SWITCH_TO ?? null,
      effortTo: EFFORT_TO ?? null,
    });
  });

  // Request side: which model/effort is actually about to be sent, and how big/stable the prefix is.
  pi.on("before_provider_request", (event, ctx) => {
    request += 1;
    const body = JSON.stringify(event.payload);
    const p = event.payload as Record<string, any>;
    log("request", {
      request,
      ctxModel: ctx.model ? `${ctx.model.provider}/${ctx.model.id}` : null,
      ctxThinking: pi.getThinkingLevel(),
      payloadModel: p?.model ?? null, // OpenAI-style APIs put the model in the body; Google puts it in the URL
      payloadEffort: p?.reasoning_effort ?? p?.config?.thinkingConfig ?? p?.generationConfig?.thinkingConfig ?? null,
      payloadBytes: body.length,
      prefixHash4k: sha(body.slice(0, 4000)), // same hash = same first 4,000 chars of the request
      payloadKeys: p ? Object.keys(p) : [],
    });
    lastRawUsage = null;
  });

  // Raw provider usage, before Pi normalises it (to check Pi's numbers against the provider's).
  pi.on("provider_stream_event", (event) => {
    const d = (event as any).data;
    const u = d?.usageMetadata ?? d?.usage ?? d?.x_groq?.usage;
    if (u) lastRawUsage = u;
  });

  pi.on("message_end", async (event, ctx) => {
    const m = event.message;
    if (m.role !== "assistant") return;
    reply += 1;
    log("reply", {
      reply,
      request,
      model: `${m.provider}/${m.model}`,
      thinkingLevel: m.thinkingLevel ?? null,
      providerThinkingLevel: m.providerThinkingLevel ?? null,
      stopReason: m.stopReason,
      latencyMs: Date.now() - m.timestamp,
      uncachedInput: m.usage.input,
      cacheRead: m.usage.cacheRead,
      cacheWrite: m.usage.cacheWrite,
      output: m.usage.output,
      reasoning: m.usage.reasoning ?? null,
      catalogCostUsd: m.usage.cost.total,
      rawUsage: lastRawUsage,
      error: m.errorMessage ? m.errorMessage.slice(0, 200) : null,
    });

    // Count only successful replies toward the switch point.
    const ok = m.stopReason !== "error" && m.stopReason !== "aborted";
    if (SWITCH_AFTER !== undefined && ok && reply >= SWITCH_AFTER && !switched) {
      switched = true;
      if (SWITCH_TO) {
        const [provider, ...rest] = SWITCH_TO.split("/");
        const target = ctx.modelRegistry.find(provider, rest.join("/"));
        const okSet = target ? await pi.setModel(target) : false;
        log("switch_model", { afterReply: reply, to: SWITCH_TO, found: Boolean(target), setModelReturned: okSet });
      }
      if (EFFORT_TO) {
        pi.setThinkingLevel(EFFORT_TO as any);
        log("switch_effort", { afterReply: reply, to: EFFORT_TO, nowReports: pi.getThinkingLevel() });
      }
    }
  });
}
