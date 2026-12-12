// pace: spaces LLM requests per provider (config/pace.json) so free-tier per-minute limits are not hit.
// Loaded in every config (A, B, Best) so the comparison stays fair. It does not change the request.
// Writes one line per request to $PACE_TRACE_DIR/pace.jsonl: provider and how long it waited.
import { appendFileSync, mkdirSync, readFileSync } from "node:fs";
import { paceWaitMs } from "../core/pace.ts";

export default function (pi: any) {
  const CONFIG = process.env.ROUTER_CONFIG_DIR ?? new URL("../../config/", import.meta.url).pathname;
  const OUT = process.env.PACE_TRACE_DIR;
  const cfg: { minIntervalMs: Record<string, number> } = JSON.parse(readFileSync(`${CONFIG}/pace.json`, "utf8"));
  const lastSent: Record<string, number> = {};

  pi.on("before_provider_request", async (_event: unknown, ctx: any) => {
    const provider: string = ctx.model?.provider ?? "unknown";
    const wait = paceWaitMs(lastSent[provider], Date.now(), cfg.minIntervalMs[provider] ?? 0);
    if (wait > 0) await new Promise((r) => setTimeout(r, wait));
    lastSent[provider] = Date.now();
    if (OUT) {
      mkdirSync(OUT, { recursive: true });
      appendFileSync(`${OUT}/pace.jsonl`, JSON.stringify({ t: new Date().toISOString(), provider, waitedMs: wait }) + "\n");
    }
  });
}
