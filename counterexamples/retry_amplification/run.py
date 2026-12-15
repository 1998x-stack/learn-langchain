"""The first amplification experiment: logical versus physical attempts.

This is not yet the nested-middleware experiment; that belongs to V05+.
"""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def run() -> dict:
    def execute(version: str, *args: str) -> dict:
        output = subprocess.check_output([sys.executable, str(ROOT / "harness-evolution/run.py"),
                                         version, "--scenario", "transient", "--max-steps", "2", *args],
                                         text=True, timeout=10)
        return json.loads(output)

    legacy = execute("v02")
    constrained = execute("v03", "--max-attempts", "3")
    sufficient = execute("v03", "--max-attempts", "4")
    # New requirement: at most 3 physical requests. Do not label V02 broken
    # under its old contract, and do not confuse a failed bounded run with success.
    passed = (
        legacy["status"] == "completed" and legacy["answer"] == "7"
        and legacy["logical_model_starts"] == 2 and legacy["physical_model_attempts"] == 4
        and constrained["status"] == "failed" and constrained["error"] == "BudgetExceeded"
        and constrained["answer"] is None and constrained["physical_model_attempts"] == 3
        and sufficient["status"] == "completed" and sufficient["answer"] == "7"
        and sufficient["physical_model_attempts"] == 4
        and all(row["tool_executions"] == 1 for row in (legacy, constrained, sufficient))
    )
    return {"experiment": "logical_vs_physical_budget", "evidence_mode": "offline_fixture",
            "new_physical_limit": 3, "passed": passed,
            "v02": legacy, "v03_limit_3": constrained, "v03_limit_4": sufficient}


if __name__ == "__main__":
    report = run()
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    sys.exit(0 if report["passed"] else 1)
