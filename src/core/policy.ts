// Policy: applied AFTER the engine's advice, so no advice can break a floor. Pure function, no Pi imports.
// Order: off switch -> allowed models -> cost ceiling -> no-switch-into-Gemini floor -> switch pricer check.
import type { Advice, Effort, Tier } from "./engine.ts";
import type { PricerResult } from "./pricer.ts";

export interface Policy {
  version: string;
  enabled: boolean;
  models: Record<Tier, string>;
  floors: { noMidSessionSwitchIntoGemini: boolean; minStepDownSavingUsd: number };
  costCeilingPerTaskUsd: number;
}

export interface PolicyContext {
  callIndex: number; // 1-based; call 1 has no previous model, so there is no "mid-session switch"
  currentTier: Tier;
  taskReferenceSpendUsd: number; // reference spend so far in this task
  price: PricerResult | null; // stay-vs-switch estimate for the advised model, if it differs
}

export interface Decision {
  tier: Tier;
  model: string;
  effort: Effort;
  switched: boolean;
  ruleFired: string; // the policy rule that decided, or "engine" if the advice passed unchanged
}

export const isGemini = (model: string) => /(^|\/)gemini-/i.test(model);

export function applyPolicy(a: Advice, p: Policy, c: PolicyContext): Decision {
  const keep = (rule: string): Decision => ({
    tier: c.currentTier,
    model: p.models[c.currentTier],
    effort: a.effort,
    switched: false,
    ruleFired: rule,
  });

  if (!p.enabled) return keep("off switch: routing disabled");
  if (a.tier === c.currentTier) return { ...keep("engine"), effort: a.effort };

  const target = p.models[a.tier];
  if (!target) return keep(`allowed models: no model for tier ${a.tier}`);

  if (a.tier === "strong" && c.taskReferenceSpendUsd >= p.costCeilingPerTaskUsd)
    return keep("cost ceiling: no step-up once the task's reference spend reaches the ceiling");

  if (p.floors.noMidSessionSwitchIntoGemini && c.callIndex > 1 && isGemini(target))
    return keep("floor: no mid-session switch into Gemini (r1 400, PREDICTIONS s1)");

  if (a.tier === "cheap" && c.price && c.price.switchSavesUsd < p.floors.minStepDownSavingUsd)
    return keep("pricer: step-down would cost more than staying on the warm cache");

  return { tier: a.tier, model: target, effort: a.effort, switched: true, ruleFired: `engine: ${a.rule}` };
}
