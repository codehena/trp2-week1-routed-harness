// Step 1 diagnostic: one line per LLM call with model and token usage.
// Not the router. Written against Pi 1.8.0 docs/extensions.md (message_end event).
//
// Usage field meanings (checked in pi-ai 1.8.0 dist/api/google-generative-ai.js:174-176
// and openai-completions.js:1128): `input` is UNCACHED prompt tokens
// (promptTokenCount - cachedContentTokenCount for Google), `cacheRead` is cached prompt tokens.
import { appendFileSync, mkdirSync } from "node:fs";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const LOG_DIR = "/work/.trp2";
const LOG_FILE = `${LOG_DIR}/usage.jsonl`;

export default function (pi: ExtensionAPI) {
  let call = 0;
  let lastEndMs: number | undefined;

  pi.on("message_end", async (event) => {
    const m = event.message;
    if (m.role !== "assistant") return; // only LLM replies carry usage

    call += 1;
    const endMs = Date.now();
    const record = {
      call,
      provider: m.provider,
      model: m.model,
      thinkingLevel: m.thinkingLevel ?? null,
      stopReason: m.stopReason,
      startedAt: new Date(m.timestamp).toISOString(),
      latencyMs: endMs - m.timestamp,
      gapSinceLastCallMs: lastEndMs === undefined ? null : m.timestamp - lastEndMs,
      uncachedInput: m.usage.input,
      cacheRead: m.usage.cacheRead,
      cacheWrite: m.usage.cacheWrite,
      output: m.usage.output,
      reasoning: m.usage.reasoning ?? null,
      catalogCostUsd: m.usage.cost.total, // Pi's list-price estimate, not what we paid
      error: m.errorMessage ?? null,
    };
    lastEndMs = endMs;

    mkdirSync(LOG_DIR, { recursive: true });
    appendFileSync(LOG_FILE, JSON.stringify(record) + "\n");
    process.stderr.write(
      `[usage] #${call} ${m.provider}/${m.model} uncached=${record.uncachedInput} ` +
        `cacheRead=${record.cacheRead} out=${record.output} ${record.latencyMs}ms\n`,
    );
  });
}
