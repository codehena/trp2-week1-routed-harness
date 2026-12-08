# Interim admission log

Each scenario's result from Sim Hours (project card → Upload package (zip) → Check). The engine's
verdict counts; `scripts/interim_pack.py` runs the skill's offline `check.py` first.

## Attempt 1: 2026-12-08, about 22:45 UTC: did not compile (nothing kept)

Bundle: `interim/copperline-routing-bundle.zip` (world 1.0.0 + 4 scenarios), offline check.py clean on
copies without the domain prefix.

Engine output, verbatim:

```
world/software/henokhusen6-copperline-routing: does not compile
- id: schema.string_pattern_mismatch (String should match pattern '^[a-z0-9][a-z0-9._-]{0,99}$')
scenario/henokhusen6-cache-savings-mirage: does not compile
- world: world_compile (1 world issue(s))
scenario/henokhusen6-shared-quota-429: does not compile
- world: world_compile (1 world issue(s))
scenario/henokhusen6-step-down-thinks-high: does not compile
- world: world_compile (1 world issue(s))
scenario/henokhusen6-switch-kills-session: does not compile
- world: world_compile (1 world issue(s))
```

Cause: the world `id` was `software/copperline-routing`. The skill and guide (§10.1) describe ids as
`<domain>/<slug>`, but the v1 world schema's `id` field accepts only a slug. The engine adds the
project's domain and the author's handle itself (it showed `software/henokhusen6-...`). The scenario
failures were only this world issue.

Fix: world `id: copperline-routing`, and each scenario's `world: {id: copperline-routing, version: 1.0.0}`.
Re-packed; offline check clean for all four.

## Attempt 2: 2026-12-09, about 00:00 UTC: check failed (nothing kept)

Bundle: world `id: copperline-routing` (v1, built-in kinds only) + 4 scenarios.

Engine output, verbatim:

```
The check failed. world id 'henokhusen6-copperline-routing' puts it in domain 'data-platforms', but your
assignment grants 'software': set "domain": "software" and the id software/henokhusen6-copperline-routing,
and use at least one software component (component_palette with domain software; units may stay beside
it): a world of units only is a data-platforms (v1) world. A world's domain is the part of its id before
'/'; an id without one is in data-platforms.
```

Cause: a world in any domain other than data-platforms must be a world v2 (`domain`, components with
`use: <ref>@<version>`) with at least one composed component from that domain. The skill says so (SKILL.md,
"SwanScript components"); we had read it as optional. The v1 schema has no `domain` field, which is why
attempt 1's `software/` id failed as a v1 world.

Fix: convert the world to v2 (units `builtin/<kind>@1` for the existing components, plus at least one
published `software` component from the engine's component palette). Needs the palette, which the offline
skill does not ship.

## Attempt 3: pending

| Scenario | Compile | Schema + lints | Oracle 5× | No-op, no drift | Baselines fail | Browser = headless | No leak | Admitted |
|---|---|---|---|---|---|---|---|---|
| switch-kills-session | | | | | | | | |
| cache-savings-mirage | | | | | | | | |
| shared-quota-429 | | | | | | | | |
| step-down-thinks-high | | | | | | | | |
