// Print a compact table of one Experiment 1 log. Usage (inside the Pi image): node exp1_summary.js <file.jsonl>
const fs = require("fs");
for (const line of fs.readFileSync(process.argv[2], "utf8").trim().split("\n")) {
  const r = JSON.parse(line);
  if (r.kind === "request") {
    console.log(`  req#${r.request} ${r.ctxModel} think=${r.ctxThinking} bytes=${r.payloadBytes} ` +
      `prefix=${r.prefixHash4k} effort=${JSON.stringify(r.payloadEffort)}`);
  } else if (r.kind === "reply") {
    console.log(`  reply#${r.reply} ${r.model} ${r.stopReason} uncached=${r.uncachedInput} cacheRead=${r.cacheRead} ` +
      `out=${r.output} reasoning=${r.reasoning} ${r.latencyMs}ms${r.error ? " ERR " + r.error.slice(0, 120) : ""}`);
  } else {
    const { run, kind, t, ...rest } = r;
    console.log(`  ${kind} ${JSON.stringify(rest)}`);
  }
}
