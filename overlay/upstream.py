#!/usr/bin/env python3
"""Reuse upstream's own build recipe, so a new RustDesk version brings its toolchain along.

  upstream.py env <workflow> NAME...        NAME=value lines, for $GITHUB_OUTPUT
  upstream.py matrix <workflow> NAME...     the same, from the matrix entry we build
  upstream.py run <workflow> "Step name"    run that step's script

Only ${{ env.X }} and ${{ matrix.job.X }} are understood. Anything else fails.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

WORKFLOWS = Path(".github/workflows")
# The matrix entry we build, per workflow.
JOBS = {
    "flutter-build.yml": ("build-for-windows-flutter", {"target": "x86_64-pc-windows-msvc"}),
    "bridge.yml": ("generate_bridge", {"artifact-name": "bridge-artifact"}),
}


def load(workflow: str):
    data = yaml.safe_load((WORKFLOWS / workflow).read_text(encoding="utf-8"))
    job_name, wanted = JOBS[workflow]
    job = data["jobs"][job_name]
    entries = [m for m in job["strategy"]["matrix"]["job"] if wanted.items() <= m.items()]
    if len(entries) != 1:
        raise SystemExit(f"{workflow}: {len(entries)} matrix entries match {wanted}")
    return data.get("env", {}), entries[0], job["steps"]


def resolve(text: str, env: dict, matrix: dict) -> str:
    def value(match: re.Match) -> str:
        scope, _, name = match[1].rpartition(".")
        source = {"env": env, "matrix.job": matrix}.get(scope, {})
        if name not in source:
            raise SystemExit(f"can't resolve {match[0]}")
        return str(source[name])

    return re.sub(r"\$\{\{\s*(.*?)\s*\}\}", value, text)


def shell_command(step: dict, script: str, folder: str) -> list:
    windows = sys.platform == "win32"
    shell = step.get("shell", "pwsh" if windows else "bash")
    if shell == "bash":
        path = Path(folder, "step.sh")
        path.write_text(script, encoding="utf-8", newline="\n")
        # Not a bare "bash": on Windows that can be WSL's.
        bash = r"C:\Program Files\Git\bin\bash.exe" if windows else "bash"
        return [bash, "--noprofile", "--norc", "-eo", "pipefail", str(path)]
    if shell in ("pwsh", "powershell"):
        path = Path(folder, "step.ps1")
        path.write_text(
            "$ErrorActionPreference = 'stop'\n" + script
            + "\nif (Test-Path variable:LASTEXITCODE) { exit $LASTEXITCODE }\n",
            encoding="utf-8-sig",
        )
        return [shell, "-NoProfile", "-File", str(path)]
    raise SystemExit(f"unknown shell {shell}")


def main() -> None:
    action, workflow, *names = sys.argv[1:]
    env, matrix, steps = load(workflow)
    if action in ("env", "matrix"):
        source = env if action == "env" else matrix
        for name in names:
            print(f"{name}={source[name]}")
        return
    if action != "run":
        raise SystemExit(__doc__)
    (name,) = names
    found = [s for s in steps if s.get("name") == name]
    if len(found) != 1:
        raise SystemExit(f"{workflow}: {len(found)} steps are named {name!r}")
    script = resolve(found[0]["run"], env, matrix)
    with tempfile.TemporaryDirectory() as folder:
        command = shell_command(found[0], script, folder)
        sys.exit(subprocess.run(command, cwd=found[0].get("working-directory", ".")).returncode)


if __name__ == "__main__":
    main()
