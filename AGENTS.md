# Repository engineering instructions

- Python 3.11+, type annotations, standard library when practical.
- Each phase is cumulative; do not rewrite previous lesson contracts silently.
- Each session needs README.md, README.zh.md, code.py, test coverage, source mapping and official comparison where meaningful.
- mini_langchain must not import langchain or langgraph. Official dependencies belong in parity tests and official.py only.
- Default execution is offline, deterministic, and requires no key. Live calls require --live; never expose keys or raw provider errors. Never commit .env, traces containing private data, or real credentials.
- Separate mock/fixture, replay, and live evidence. No invented latency, token usage, success rate or benchmark results.
- Keep explicit timeouts, bounded loops, validated tool arguments and side-effect boundaries.
- Preserve phase branches and existing history. Do not force-push. Verify CI before advancing main.
- Tests: python -m unittest discover -s tests -v. Optional parity: pip install -e '.[parity]'.
- Update README and roadmap status when a phase lands. Pin source links to commit hashes and state compatibility limitations.
