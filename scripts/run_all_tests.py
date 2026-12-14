"""One entry point for the whole offline + parity verification surface."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(label, command, timeout=900, env=None):
    started = time.perf_counter()
    proc = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                          timeout=timeout, env={**os.environ, **(env or {})})
    duration = int((time.perf_counter() - started) * 1000)
    text = proc.stdout + proc.stderr
    ran = re.search(r"Ran (\d+) tests?", text)
    skipped = re.search(r"skipped=(\d+)", text)
    record = {
        "check": label,
        "command": " ".join(command),
        "exit_code": proc.returncode,
        "duration_ms": duration,
        "tests_ran": int(ran.group(1)) if ran else None,
        "tests_skipped": int(skipped.group(1)) if skipped else 0,
        "passed": proc.returncode == 0,
        "tail": "\n".join(text.strip().splitlines()[-4:]),
    }
    return record


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--parity", action="store_true", help="also run tests/parity and pip check")
    parser.add_argument("--out", default="")
    args = parser.parse_args(argv)
    python = sys.executable
    checks = [
        run("curriculum-structure", [python, "scripts/verify_curriculum.py"]),
        run("bytecode-compile", [python, "-m", "compileall", "-q", "mini_langchain"]),
        run("offline-unit-tests", [python, "-m", "unittest", "discover", "-s", "tests", "-v"]),
    ]
    if args.parity:
        checks.append(run("parity-unit-tests", [python, "-m", "unittest", "discover", "-s", "tests/parity", "-v"]))
        checks.append(run("dependency-health", [python, "-m", "pip", "check"]))
        checks.append(run("descriptor-closure", [python, "-m", "compileall", "-q", "s01_raw_llm", "s24_integrated"]))

    summary = {
        "python": sys.version.split()[0],
        "checks": checks,
        "failed": [c["check"] for c in checks if not c["passed"]],
        "total_tests_ran": sum(c["tests_ran"] or 0 for c in checks),
    }
    print(json.dumps(summary, indent=2))
    if args.out:
        path = Path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0 if not summary["failed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
