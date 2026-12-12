"""Harbor agents: KeyedPi (configs A, B) and CopperlinePi (config Best = KeyedPi + router plugin).
All three load the same pacing extension (src/extensions/pace.ts, KNOWN_GAPS 35) so the comparison stays fair.

Use: harbor run --agent harbor_agent.copperline_pi:CopperlinePi -m google/gemini-4-hydrogen --ak version=1.8.0 -n 1 ...
Harbor's Pi agent (harbor/agents/installed/pi.py, 0.28.0) loads only its own extensions (KNOWN_GAPS 29), so before
Pi starts we upload src/ and config/ into the task container and drop a loader into ~/.pi/agent/extensions/,
which Pi auto-discovers (Pi docs, extensions.md "Extension Locations").

Keys: OPENROUTER_API_KEY is read from the host environment (Harbor's --env-file .env) into extra_env, which
Harbor passes to the container and redacts in its logs. This file never reads or prints a key's value.
"""

from __future__ import annotations

import os
import shlex
from pathlib import Path
from typing import Any, override

from harbor.agents.installed.pi import Pi
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext

REPO = Path(__file__).resolve().parent.parent
REMOTE = "/opt/copperline"
PASS_THROUGH_KEYS = ("OPENROUTER_API_KEY", "GEMINI_API_KEY")


def loader_source(trace_dir: str) -> str:
    """The tiny extension Pi discovers: set paths, then hand over to the real router."""
    return (
        f'import router from "{REMOTE}/src/extensions/router.ts";\n'
        "export default function (pi: any) {\n"
        f'  process.env.ROUTER_CONFIG_DIR ??= "{REMOTE}/config";\n'
        f'  process.env.ROUTER_TRACE_DIR ??= "{trace_dir}";\n'
        "  return router(pi);\n"
        "}\n"
    )


def pace_loader_source(pace_dir: str) -> str:
    """Loader for the pacing extension (every config)."""
    return (
        f'import pace from "{REMOTE}/src/extensions/pace.ts";\n'
        "export default function (pi: any) {\n"
        f'  process.env.ROUTER_CONFIG_DIR ??= "{REMOTE}/config";\n'
        f'  process.env.PACE_TRACE_DIR ??= "{pace_dir}";\n'
        "  return pace(pi);\n"
        "}\n"
    )


class KeyedPi(Pi):
    """Configs A and B: Harbor's Pi plus our two keys and the pacing extension (no router plugin)."""

    def __init__(self, *args: Any, extra_env: dict[str, str] | None = None, **kwargs: Any):
        env = dict(extra_env or {})
        for name in PASS_THROUGH_KEYS:
            if name not in env and os.environ.get(name):
                env[name] = os.environ[name]
        super().__init__(*args, extra_env=env, **kwargs)

    async def install_extension(self, environment: BaseEnvironment, name: str, source: str, mkdir: str) -> None:
        """Upload src/ and config/ (once) and drop a loader Pi auto-discovers in ~/.pi/agent/extensions/."""
        if not getattr(self, "_uploaded", False):
            await self.exec_as_root(environment, command=f"mkdir -p {REMOTE} && chmod 755 {REMOTE}")
            await environment.upload_dir(REPO / "src", f"{REMOTE}/src")
            await environment.upload_dir(REPO / "config", f"{REMOTE}/config")
            await self.exec_as_root(environment, command=f"chmod -R a+rX {REMOTE}")
            self._uploaded = True
        await self.exec_as_agent(
            environment,
            command=(
                f"mkdir -p ~/.pi/agent/extensions {shlex.quote(mkdir)} && "
                f"printf '%s' {shlex.quote(source)} > ~/.pi/agent/extensions/{name}.ts"
            ),
        )

    @override
    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        pace_dir = f"{self.environment_logs_dir}/pace"
        await self.install_extension(environment, "copperline-pace", pace_loader_source(pace_dir), pace_dir)
        await super().run(instruction, environment, context)


class CopperlinePi(KeyedPi):
    """Config Best: KeyedPi (keys + pacing) plus the router plugin."""

    @override
    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        trace_dir = f"{self.environment_logs_dir}/route"
        await self.install_extension(environment, "copperline-route", loader_source(trace_dir), trace_dir)
        await super().run(instruction, environment, context)
