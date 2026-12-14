# 01 — Repository baseline

## Environment

| Item | Value |
|---|---|
| OS | macOS 27.3 (Darwin 27.3.0, arm64) |
| Python | 3.11.18 and 3.12.15 (separate virtualenvs) |
| Git | 2.56.1 |
| GitHub CLI | 2.104.0, authenticated as `1998x-stack` (scopes include `repo`, `workflow`) |
| Package manager | `uv` 0.12.2 available; `pip` used for the pinned parity install |
| Repository | `/Users/x/Desktop/codes/learn-langchain` |
| Remote | `git@github.com:1998x-stack/learn-langchain.git` |

## Baseline

| Item | Value |
|---|---|
| Baseline commit | `40a937a2e5d0694a166ca3f43e55a1c6aee784cb` |
| Baseline message | `Merge pull request #8 from 1998x-stack/phase-08-integrated-framework` |
| Baseline CI | run `49259944573`, `success`, branch `main` |
| Audit branch | `audit/live-experiment-framework-evaluation` |
| Audit run id | `audit-40a937a-20261214T101246Z` |
| Manifest version | `1.0.0`, `dependencies = []` |
| Official parity pins | `langchain==1.6.0`, `langchain-core==1.9.4`, `langgraph==1.3.2`, `numpy>=2,<3` |
| Phase branches at baseline | all eight present on `origin` (`phase-01-…` … `phase-08-…`) |

The working tree was clean at the start. Nothing was reset, cleaned or force-pushed
during the audit.

## Dependency installation actually used

```sh
python3.12 -m venv .venv312
python3.11 -m venv .venv311
.venv312/bin/python -m pip install -c constraints/parity-py312-linux.txt -e '.[parity]'
```

`pip check` reported `No broken requirements found.` The constraint file is a
Linux/Python 3.12 resolved-version list, not a hash lock; installing it on macOS
arm64 succeeded without silently dropping any pin. That is recorded as a
compatibility observation, not as evidence that the resolutions are identical on
another platform.

## Lesson inventory observed

- 24 lesson directories `s01_raw_llm` … `s24_integrated`, each with
  `README.md`, `README.zh.md`, `code.py`, `official.py`, `images/architecture.svg`, `__init__.py`.
- 8 `docs/architecture/phase-*.md` and 8 `docs/upstream_analysis/*.md` (phase 1 uses `baseline.md`).
- 38 `mini_langchain` modules, 2 854 lines including blanks.
- 10 test modules + 8 parity modules; 5 benchmark modules; 1 dataset directory.

`python scripts/verify_curriculum.py` → `{"phases": 8, "sessions": 24, "version": "1.0.0", "mini_runtime_dependencies": 0}`.
