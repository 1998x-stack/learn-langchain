"""Release gate: run every offline surface and verify the documentation index.

Live inference is never part of this gate. It requires an explicit provider key
and is executed by scripts/run_live_smoke.py and
scripts/run_framework_evaluation.py.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{30,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
)
REQUIRED_DOCS = (
    "docs/audit/README.md",
    "docs/audit/00-executive-summary.md",
    "docs/audit/01-repository-baseline.md",
    "docs/audit/02-architecture-audit.md",
    "docs/audit/05-examples-execution-report.md",
    "docs/audit/06-test-coverage-analysis.md",
    "docs/audit/07-provider-capability-matrix.md",
    "docs/audit/08-live-inference-results.md",
    "docs/audit/09-framework-comparison.md",
    "docs/audit/10-retrieval-evaluation.md",
    "docs/audit/12-persistence-recovery-audit.md",
    "docs/audit/13-agent-harness-audit.md",
    "docs/audit/14-security-audit.md",
    "docs/audit/17-root-cause-analysis.md",
    "docs/audit/18-engineering-fixes.md",
    "docs/audit/19-reproducibility-guide.md",
    "docs/audit/20-final-acceptance.md",
    "docs/audit/issues.md",
    "docs/audit/issues.json",
)


def sh(args, timeout=1800):
    started = time.perf_counter()
    proc = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    return {
        "command": " ".join(args),
        "exit_code": proc.returncode,
        "duration_ms": int((time.perf_counter() - started) * 1000),
        "passed": proc.returncode == 0,
        "tail": "\n".join((proc.stdout + proc.stderr).strip().splitlines()[-3:]),
    }


def scan_secrets():
    findings = []
    skip = (".git", ".venv311", ".venv312", "experiments/framework_evaluation/results", "artifacts")
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part.rstrip("/") in str(path) for part in skip):
            continue
        if path.suffix in (".sqlite", ".pyc", ".svg", ".png", ".jpg"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                findings.append(str(path.relative_to(ROOT)))
                break
    return {"files_with_secret_like_values": sorted(findings), "passed": not findings}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-parity", action="store_true", help="skip official parity checks")
    parser.add_argument("--out", default="experiments/framework_evaluation/reports/release-gate.json")
    args = parser.parse_args(argv)
    python = sys.executable
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    trace_dir = f"experiments/framework_evaluation/results/traces-{stamp}"

    checks = {
        "curriculum": sh([python, "scripts/verify_curriculum.py"]),
        "examples_offline": sh([python, "scripts/run_all_examples.py", "--offline",
                                "--output-dir", "experiments/framework_evaluation/results"]),
        "unit_tests": sh([python, "-m", "unittest", "discover", "-s", "tests"]),
        "failure_injection": sh([python, "scripts/run_failure_injection.py"]),
        "benchmark_retrieval": sh([python, "-m", "benchmarks.retrieval_eval", "--gate", "both"]),
        "benchmark_graph": sh([python, "-m", "benchmarks.graph_eval"]),
        "benchmark_persistence": sh([python, "-m", "benchmarks.persistence_eval"]),
        "benchmark_harness": sh([python, "-m", "benchmarks.harness_eval"]),
        "benchmark_integrated": sh([python, "-m", "benchmarks.integrated_eval", "--trace-dir", trace_dir]),
        "git_diff_check": sh(["git", "diff", "--check"]),
    }
    if not args.no_parity:
        checks["official_examples"] = sh([python, "scripts/run_all_examples.py", "--offline", "--official",
                                          "--output-dir", "experiments/framework_evaluation/results"])
        checks["parity_tests"] = sh([python, "-m", "unittest", "discover", "-s", "tests/parity"])

    missing_docs = [d for d in REQUIRED_DOCS if not (ROOT / d).is_file()]
    session_docs = sorted((ROOT / "docs" / "audit" / "sessions").glob("s*.md")) \
        if (ROOT / "docs" / "audit" / "sessions").is_dir() else []
    docs = {
        "required_present": not missing_docs,
        "missing": missing_docs,
        "session_audit_docs": len(session_docs),
        "session_audit_docs_expected": 24,
        "passed": not missing_docs and len(session_docs) == 24,
    }
    secrets = scan_secrets()
    failed = [name for name, result in checks.items() if not result["passed"]]
    if not docs["passed"]:
        failed.append("documentation_index")
    if not secrets["passed"]:
        failed.append("secret_scan")

    summary = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "commit_sha": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                     capture_output=True, text=True).stdout.strip(),
        "python": sys.version.split()[0],
        "branch": subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=ROOT,
                                 capture_output=True, text=True).stdout.strip(),
        "checks": checks,
        "documentation": docs,
        "secret_scan": secrets,
        "failed": failed,
        "verdict": "PASS" if not failed else "FAIL",
    }
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("commit_sha", "branch", "failed", "verdict")}, indent=2))
    print(f"report: {out}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
