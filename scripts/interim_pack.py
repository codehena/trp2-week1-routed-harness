"""Check every interim scenario with the skill's check.py, then pack one bundle zip for
Sim Hours "Upload package (zip)": world.yaml + scenarios/<id>/{scenario,sealed,rubric}.yaml.

    .venv/Scripts/python scripts/interim_pack.py [--force]

Each scenario is checked next to the world in a temp folder (check.py wants them side by side).
World ids are plain slugs; the engine adds the project domain itself (interim/ADMISSION.md, attempt 1). The engine's Import & check is the verdict that counts.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORLD = ROOT / "interim" / "world"
CHECK = ROOT / "simhours-scenario-author" / "simhours-scenario-author" / "scripts" / "check.py"
PREFIX = "software/"
OUT = ROOT / "interim" / "copperline-routing-bundle.zip"
FILES = ("scenario.yaml", "sealed.yaml", "rubric.yaml")


def strip_prefix(text: str) -> str:
    return text.replace(f"id: {PREFIX}", "id: ")


def main() -> int:
    force = "--force" in sys.argv
    scenarios = sorted(p for p in (WORLD / "scenarios").iterdir() if p.is_dir())
    failed = []
    for sc in scenarios:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            (t / "world.yaml").write_text(strip_prefix((WORLD / "world.yaml").read_text(encoding="utf-8")), encoding="utf-8")
            for name in FILES:
                (t / name).write_text(strip_prefix((sc / name).read_text(encoding="utf-8")), encoding="utf-8")
            print(f"=== {sc.name}")
            rc = subprocess.run([sys.executable, str(CHECK), str(t)]).returncode
            if rc != 0:
                failed.append(sc.name)
    if failed and not force:
        print(f"\nNot packed: check.py failed for {failed} (--force packs anyway).")
        return 1
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(WORLD / "world.yaml", arcname="world.yaml")
        for sc in scenarios:
            for name in FILES:
                zf.write(sc / name, arcname=f"scenarios/{sc.name}/{name}")
    print(f"\nPacked {len(scenarios)} scenario(s) + world into:\n{OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
