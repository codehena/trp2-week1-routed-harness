// Engine 1: rules, no LLM. Reads signals from the session and ADVISES a tier and effort.
// It does not decide: the policy (policy.ts) applies floors after it. Pure function, no Pi imports.

export type Tier = "strong" | "cheap";
export type Effort = "off" | "minimal" | "low" | "medium" | "high" | "xhigh" | "max";

export interface Signals {
  callIndex: number; // 1-based index of the call about to be made
  currentTier: Tier;
  failedCommandsInLast5: number; // bash tool results with non-zero exit, last 5 tool results
  failuresInLast3Calls: number; // failed tool results over the last 3 calls
  maxEditsToOneFile: number; // edits to the most-edited file so far
  callsWithoutProgress: number; // calls since the last successful edit or passing test
}

export interface Thresholds {
  stepDown: { afterCalls: number; requireNoFailuresInLast: number };
  stepUp: { failedCommandsInLast5: number; repeatedEditsSameFile: number; callsWithoutProgress: number };
  effort: Record<Tier, Effort>;
}

export interface Advice {
  tier: Tier;
  effort: Effort;
  confidence: "low" | "medium" | "high";
  rule: string; // which rule produced this advice
}

export function adviseRules(s: Signals, t: Thresholds): Advice {
  const up = t.stepUp;
  if (s.failedCommandsInLast5 >= up.failedCommandsInLast5)
    return { tier: "strong", effort: t.effort.strong, confidence: "medium", rule: "step-up: failed commands" };
  if (s.maxEditsToOneFile >= up.repeatedEditsSameFile && s.callsWithoutProgress > 0)
    return { tier: "strong", effort: t.effort.strong, confidence: "medium", rule: "step-up: repeated edits" };
  if (s.callsWithoutProgress >= up.callsWithoutProgress)
    return { tier: "strong", effort: t.effort.strong, confidence: "low", rule: "step-up: no progress" };

  if (s.currentTier === "strong" && s.callIndex > t.stepDown.afterCalls && s.failuresInLast3Calls === 0)
    return { tier: "cheap", effort: t.effort.cheap, confidence: "medium", rule: "step-down: steady progress" };

  return { tier: s.currentTier, effort: t.effort[s.currentTier], confidence: "high", rule: "stay: no signal" };
}
