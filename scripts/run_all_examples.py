"""Execute every curriculum example and record real, reproducible evidence.

The runner really executes each lesson module in a subprocess; it never infers
success from file presence. Default mode is offline and deterministic:

* provider API keys inherited from the shell are stripped from the child
  environment, so no lesson can accidentally reach a network provider;
* each run has an explicit timeout;
* stdout/stderr are captured and truncated to a safe size.

Usage:
    python scripts/run_all_examples.py --offline
    python scripts/run_all_examples.py --official
    python scripts/run_all_examples.py --session s08_tools
    python scripts/run_all_examples.py --live --live-sessions s01_raw_llm,s03_chat_model
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SESSION_RE = re.compile(r"^s\d\d_[a-z_]+$")

# Environment variables that can enable real provider calls. Stripped offline.
CREDENTIAL_ENV = (
    "DEEPSEEK_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "IAGENT_API_KEY",
    "LANGCHAIN_API_KEY",
    "LANGSMITH_API_KEY",
)

# Lessons whose code.py accepts --live and performs a real provider call.
LIVE_CAPABLE = {
    "s01_raw_llm",
    "s03_chat_model",
    "s09_agent_loop",
    "s12_retrieval",
    "s24_integrated",
}

# official.py entries that are explicit "not applicable" notes rather than a
# real upstream behaviour comparison.
OFFICIAL_NOTE_ONLY = {"s01_raw_llm"}

STDOUT_LIMIT = 4000


@dataclass
class RunResult:
    session: str
    entrypoint: str
    mode: str
    command: list[str]
    python: str
    started_at: str
    duration_ms: int
    exit_code: int | None
    timed_out: bool
    status: str
    stdout_tail: str
    stderr_tail: str
    markers: dict[str, bool] = field(default_factory=dict)
    notes: str = ""


def discover_sessions() -> list[str]:
    return sorted(p.name for p in ROOT.iterdir() if p.is_dir() and SESSION_RE.match(p.name))


def child_env(mode: str) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["PYTHONHASHSEED"] = "0"
    env.pop("PYTHONSTARTUP", None)
    if mode == "offline":
        for key in CREDENTIAL_ENV:
            env.pop(key, None)
        env["LLM_PROVIDER"] = "fake"
    return env


def has_official_dependencies() -> bool:
    try:
        import langchain_core  # noqa: F401
        import langgraph  # noqa: F401
    except Exception:
        return False
    return True


def tail(text: str, limit: int = STDOUT_LIMIT) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return "...[truncated]...\n" + text[-limit:]


def run_one(session: str, entry: str, mode: str, timeout: int, extra: list[str]) -> RunResult:
    module = f"{session}.{entry}"
    command = [sys.executable, "-m", module, *extra]
    started = time.time()
    started_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started))
    stdout = stderr = ""
    exit_code: int | None = None
    timed_out = False
    try:
        proc = subprocess.run(
            command,
            cwd=ROOT,
            env=child_env(mode),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        stdout, stderr = proc.stdout, proc.stderr
        exit_code = proc.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout = (exc.stdout or b"").decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = (exc.stderr or b"").decode() if isinstance(exc.stderr, bytes) else (exc.stderr or "")
    duration_ms = int((time.time() - started) * 1000)

    if timed_out:
        status = "fail"
    elif exit_code == 0:
        status = "pass"
    else:
        status = "fail"

    markers = {
        "traceback": "Traceback (most recent call last)" in stderr,
        "network_error": any(
            token in stderr.lower()
            for token in ("connectionrefused", "urlopen error", "network is unreachable", "nodename nor servname")
        ),
    }
    return RunResult(
        session=session,
        entrypoint=entry,
        mode=mode,
        command=command,
        python=sys.version.split()[0],
        started_at=started_at,
        duration_ms=duration_ms,
        exit_code=exit_code,
        timed_out=timed_out,
        status=status,
        stdout_tail=tail(stdout),
        stderr_tail=tail(stderr),
        markers=markers,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--offline", action="store_true", help="offline mode (default); keys stripped")
    parser.add_argument("--official", action="store_true", help="also run official.py parity demos")
    parser.add_argument("--live", action="store_true", help="opt-in live provider calls for capable lessons")
    parser.add_argument("--live-sessions", default="", help="comma separated subset of live-capable lessons")
    parser.add_argument("--session", action="append", default=[], help="restrict to a session name (repeatable)")
    parser.add_argument("--timeout", type=int, default=120, help="per-run timeout in seconds")
    parser.add_argument("--output-dir", default="experiments/framework_evaluation/results")
    parser.add_argument("--fail-fast", action="store_true")
    parser.add_argument("--continue-on-error", action="store_true", help="no-op; running continues by default")
    parser.add_argument("--json-out", default="", help="explicit results file path")
    args = parser.parse_args(argv)

    mode = "live" if args.live else "offline"
    sessions = discover_sessions()
    if args.session:
        requested = set(args.session)
        sessions = [s for s in sessions if s in requested or s[:3] in requested]
        if not sessions:
            print(f"no matching sessions for {sorted(requested)}", file=sys.stderr)
            return 2

    live_subset: set[str] = set()
    if args.live:
        if args.live_sessions:
            live_subset = {s.strip() for s in args.live_sessions.split(",") if s.strip()}
        else:
            live_subset = set(LIVE_CAPABLE)

    parity_ok = has_official_dependencies()
    results: list[RunResult] = []
    skipped: list[dict[str, str]] = []

    for session in sessions:
        entry = "code"
        extra = ["--live"] if args.live and session in live_subset else []
        if args.live and session in live_subset:
            print(f"[run] {session}.{entry} --live ({mode})", flush=True)
        else:
            print(f"[run] {session}.{entry} ({mode})", flush=True)
        results.append(run_one(session, entry, mode, args.timeout, extra))

        if args.official:
            if not parity_ok:
                skipped.append({"session": session, "entrypoint": "official", "reason": "parity dependencies not installed"})
            elif session in OFFICIAL_NOTE_ONLY:
                skipped.append(
                    {
                        "session": session,
                        "entrypoint": "official",
                        "reason": "official.py is an explicit not-applicable note (no framework exists at S01)",
                    }
                )
            else:
                print(f"[run] {session}.official", flush=True)
                results.append(run_one(session, "official", mode, args.timeout, []))

    failures = [r for r in results if r.status != "pass"]
    summary = {
        "mode": mode,
        "python": sys.version.split()[0],
        "sessions": sessions,
        "total_runs": len(results),
        "passed": len(results) - len(failures),
        "failed": len(failures),
        "skipped": skipped,
        "official_dependencies_available": parity_ok,
    }

    out_dir = Path(args.output_dir)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    json_path = Path(args.json_out) if args.json_out else out_dir / f"examples-{mode}-py{sys.version_info.major}{sys.version_info.minor}-{stamp}.json"
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps({"summary": summary, "runs": [asdict(r) for r in results]}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    print(f"results: {json_path}")

    if failures:
        print("\nfailures:", file=sys.stderr)
        for r in failures:
            print(f"  {r.session}.{r.entrypoint} exit={r.exit_code} timed_out={r.timed_out}", file=sys.stderr)
            if r.stderr_tail:
                print("    " + r.stderr_tail.splitlines()[-1], file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
