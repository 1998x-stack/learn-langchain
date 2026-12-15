"""Execute the selected historical implementation; emit observed fixture evidence."""
import argparse
import importlib
import json
from fixture import BudgetExceeded, Fixture, ProtocolError, TransientFailure

VERSIONS = {
    "v00": "v00_raw_llm",
    "v01": "v01_hardcoded_loop",
    "v02": "v02_feature_accumulation",
    "v03": "v03_responsibility_extraction",
    "v04": "v04_lifecycle_hooks",
    "v05": "v05_middleware_composition",
    "v06": "v06_execution_control",
}


def experiment(version: str, scenario: str, max_steps: int = 3,
               max_attempts: int | None = None) -> dict:
    if version == "v00" and scenario != "direct":
        raise ValueError("v00 only supports the direct fixture")
    if version == "v01" and scenario == "hidden":
        raise ValueError("role routing starts in v02")
    if version not in ("v03", "v04", "v05", "v06") and max_attempts is not None:
        raise ValueError("physical attempt limit starts in v03")
    fixture = Fixture(scenario)
    module = importlib.import_module(VERSIONS[version] + ".code")
    audit: list[str] = []
    answer = error = None
    evidence = []
    try:
        if version == "v00":
            answer = module.run(fixture.model, "lookup alpha")
        elif version == "v01":
            answer = module.run(fixture.model, fixture.lookup, "lookup alpha", max_steps=max_steps)
        else:
            options = {"max_steps": max_steps, "role": "guest" if scenario == "hidden" else "reader"}
            if max_attempts is not None:
                options["max_attempts"] = max_attempts
            if version == "v06":
                options["evidence"] = evidence
            answer = module.run(fixture.model, fixture.lookup, "lookup alpha", audit, **options)
    except (BudgetExceeded, ProtocolError, TransientFailure) as exc:
        error = type(exc).__name__
    return {"version": version, "scenario": scenario, "evidence_mode": "offline_fixture",
            "status": "failed" if error else "completed", "error": error, "answer": answer,
            "physical_model_attempts": len(fixture.requests), "logical_model_starts": audit.count("logical_model_start") if version in ("v02", "v03", "v04", "v05", "v06") else None,
            "tool_executions": len(fixture.effects), "requests": fixture.requests, "audit": audit, **({"response_evidence": evidence} if version == "v06" else {})}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=VERSIONS)
    parser.add_argument("--scenario", choices=("direct", "normal", "transient", "hidden", "duplicate", "malformed"))
    parser.add_argument("--max-steps", type=int, default=3)
    parser.add_argument("--max-attempts", type=int)
    args = parser.parse_args()
    print(json.dumps(experiment(args.version, args.scenario or ("direct" if args.version == "v00" else "normal"),
                                args.max_steps, args.max_attempts), ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
