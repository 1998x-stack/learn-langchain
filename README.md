# Learn LangChain — build LangChain & LangGraph from scratch

One mechanism at a time. Learn the framework by implementing its contracts, not by memorizing its APIs. Inspired by [learn-claude-code](https://github.com/shareAI-lab/learn-claude-code).

[中文](README.zh.md) · [Roadmap](ROADMAP.md) · [Source baseline](docs/upstream_analysis/baseline.md) · [Contributor rules](AGENTS.md) · [Engineering audit](docs/audit/README.md)

## Start here

Python 3.11+. The mini framework and offline tests use only the standard library.

```sh
git clone https://github.com/1998x-stack/learn-langchain
cd learn-langchain
python -m s01_raw_llm.code
python -m s02_messages.code
python -m s03_chat_model.code
python -m unittest discover -s tests -v
```

The default is deterministic **offline fixture/fake mode**, not a real inference run. Live mode explicitly opts in:
```sh
cp .env.example .env
# Edit .env with a real key, then export variables in your shell.
set -a; . ./.env; set +a
python -m s01_raw_llm.code --live
python -m s03_chat_model.code --live
```

Verified entry points (offline, no key, deterministic):

```sh
python scripts/run_all_tests.py            # curriculum gate + compile + unit tests
python scripts/run_all_examples.py --offline            # all 24 lessons, real subprocesses
python scripts/run_failure_injection.py                 # 7 real process-crash boundaries
python scripts/verify_release.py                        # full offline release gate
```

Optional upstream comparison:
```sh
python -m pip install -e '.[parity]'
python -m s02_messages.official
python -m s03_chat_model.official
python -m unittest discover -s tests/parity -v
```

## Curriculum

| Phase | Sessions | Artifact status |
|---|---|---|
| 01 Model abstraction | [S01](s01_raw_llm/) · [S02](s02_messages/) · [S03](s03_chat_model/) | Implemented; see CI for verification |
| 02 Runnable & LCEL | [S04](s04_runnable/) · [S05](s05_sequence/) · [S06](s06_parallel/) · [S07](s07_execution/) | Implemented; see CI for verification |
| 03 Tools & Agent Loop | [S08](s08_tools/) · [S09](s09_agent_loop/) | Implemented; see CI for verification |
| 04 Retrieval & RAG | [S10](s10_documents/) · [S11](s11_vectorstore/) · [S12](s12_retrieval/) | Implemented; see CI for verification |
| 05 Graph Runtime | [S13](s13_state_graph/) · [S14](s14_reducers/) · [S15](s15_routing/) · [S16](s16_pregel/) | Implemented; see CI for verification |
| 06 Persistence & Memory | [S17](s17_checkpoint/) · [S18](s18_short_memory/) · [S19](s19_long_memory/) | Implemented; see CI for verification |
| 07 Agent Harness | [S20](s20_agent_factory/) · [S21](s21_middleware/) · [S22](s22_interrupt/) | Implemented; see CI for verification |
| 08 Production Integration | [S23](s23_observability/) · [S24](s24_integrated/) | Implemented; see CI for verification |

Each lesson has narrative, runnable code, upstream comparison (where applicable) and tests. The accumulated package lives in mini_langchain/. Lessons deliberately omit production features; they are not drop-in replacements. No live benchmark results are claimed.

## Phase 1 architecture

```mermaid
flowchart LR
    A[Raw request] --> B[Message objects]
    B --> C[BaseChatModel]
    C --> D[OpenAI-compatible adapter]
    C --> E[Anthropic adapter]
    C --> F[Fake model]
```

Read [the phase acceptance contract](docs/architecture/phase-01.md). Later phases add runnable composition, tool calling, graph runtime and durability.

## Phase 2 architecture

```python
from mini_langchain.core.prompts import PromptTemplate
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.core.parsers import StrOutputParser
chain = PromptTemplate('Explain {topic}') | FakeChatModel(['scripted answer']) | StrOutputParser()
print(chain.invoke({'topic': 'LCEL'}))
```

Run `python -m s07_execution.code` for batch and stream examples. [Acceptance contract](docs/architecture/phase-02.md) · [Upstream mapping](docs/upstream_analysis/phase-02.md).

## Phase 3 architecture

```mermaid
flowchart TD
  A[Messages] --> B[Bound model]
  B --> C{Tool calls?}
  C -->|No| D[Final answer]
  C -->|Yes| E[ID and budget checks]
  E --> F[Registry + validated execution]
  F --> G[ToolMessage]
  G --> B
```

Run `python -m s08_tools.code` and `python -m s09_agent_loop.code`. Fake mode scripts the model, but executes local tools. Use `--live` for a configured DeepSeek/OpenAI model; DeepSeek tool mode explicitly disables thinking. [Acceptance](docs/architecture/phase-03.md) · [Source mapping](docs/upstream_analysis/phase-03.md).

## Phase 4 architecture

```mermaid
flowchart LR
    A[Source documents] --> B[Chunks + offsets]
    B --> C[Embeddings]
    C --> D[Cosine index]
    Q[Question] --> R[Retriever]
    D --> R
    R --> F[Fixed LCEL RAG]
    R --> G[Agent search tool]
    F --> E[Answer + evidence]
    G --> E
```

Run `python -m s12_retrieval.code` and `python -m benchmarks.retrieval_eval`. Local lexical hashing is not neural embeddings. Default model answers are scripted; retrieval metrics are computed from actual rankings. [Acceptance](docs/architecture/phase-04.md) · [Source mapping](docs/upstream_analysis/phase-04.md).

## Phase 5 architecture

```mermaid
flowchart LR
  B[StateGraph builder] --> C[Compile]
  C --> P[Plan tasks]
  P --> X[Execute on snapshot]
  X --> U[Merge writes at barrier]
  U --> P
  U --> F[Final state]
```

Run `python -m s16_pregel.code` and `python -m benchmarks.graph_eval` for actual committed superstep traces. S15 shows GraphAgent reusing Phase 3 tools. [Acceptance](docs/architecture/phase-05.md) · [Source mapping](docs/upstream_analysis/phase-05.md).

## Phase 6 architecture

```mermaid
flowchart LR
  F[Committed RunFrame] --> C[SQLite checkpoint]
  C --> R[Restart and resume]
  R --> F
  C --> H[Thread transcript]
  H --> T[Trimmed model context]
  S[Namespaced SQLite store] --> T
```

Run `python -m s17_checkpoint.code` for the actual crash/replay demo, `python -m s18_short_memory.code` for thread history, `python -m s19_long_memory.code` for shared memory, and `python -m benchmarks.persistence_eval` for three crash trials. Store and checkpoint DBs are separate. [Acceptance](docs/architecture/phase-06.md) · [Source mapping](docs/upstream_analysis/phase-06.md).

## Phase 7 architecture

```mermaid
flowchart TD
 A[create_agent] --> B[begin]
 B --> M[model + middleware]
 M --> R{review required?}
 R -->|yes| H[Committed approval barrier]
 H --> T[tools + middleware]
 R -->|no, tool calls| T
 T --> M
 R -->|final| F[finish + structured response]
```

Run `python -m s20_agent_factory.code`, `python -m s21_middleware.code`, `python -m s22_interrupt.code` and `python -m benchmarks.harness_eval`. [Acceptance](docs/architecture/phase-07.md) · [Source mapping](docs/upstream_analysis/phase-07.md).

## Phase 8 — v1.0 curriculum

```mermaid
flowchart TD
 Q[Research question] --> M[Graph-backed agent]
 M --> R[Parallel local retrieval]
 R --> M
 M --> A[Durable approval]
 A --> N[Scoped immutable note]
 N --> M
 M --> F[Validated report + source IDs]
 M --> T[Metadata-only trace]
```

```sh
python -m s23_observability.code
python -m s24_integrated.code
python -m benchmarks.integrated_eval --trace-dir local-traces
```

Optional real model: export a configured key and run `python -m s24_integrated.code --live --db-dir private-research-db`; use `--resume` for an interrupted run. Approvals are interactive; never commit private DB or trace files. [Final audit](docs/final-engineering-audit.md) · [Acceptance](docs/architecture/phase-08.md) · [Source mapping](docs/upstream_analysis/phase-08.md). v1.0 denotes completed teaching curriculum, not production readiness.

## Verified live provider

`LLM_PROVIDER=iagent` selects an OpenAI-compatible gateway whose capabilities were probed,
not assumed: chat completions, system and multi-turn messages, single/multiple function calls,
tool-result continuation, SSE streaming, `json_object`, strict `json_schema`, structured error
bodies and an embeddings endpoint. `seed` is only partially deterministic. The adapter reuses
the existing OpenAI-compatible implementation and resolves the key from `IAGENT_API_KEY`, or
from the Pi Agent variable `IAUTO_API_KEY` when that is unset. See
[the capability matrix](docs/audit/07-provider-capability-matrix.md).

```sh
export LLM_PROVIDER=iagent IAGENT_BASE_URL=https://iagent.iauto.com/v1 IAGENT_MODEL=iagent/standard
python scripts/discover_provider_capabilities.py
python scripts/run_live_smoke.py --live
python scripts/run_framework_evaluation.py --live
```

Live runners are opt-in, never run in CI, and never write credentials to artifacts.

## Retrieval abstention

Cosine similarity over hashed bag-of-words is not proof that a query and a chunk share a word:
distinct tokens collide in the same hashed dimension. `VectorStoreRetriever` therefore offers
an opt-in exact lexical-overlap gate. Measured across all nine chunking × k configurations it
changes `negative_empty_rate` from `0.0` to `1.0` with **identical recall and MRR**. See
[the retrieval evaluation](docs/audit/10-retrieval-evaluation.md).

```sh
python -m benchmarks.retrieval_eval --gate both
```

### Reproducible parity environment (Linux / Python 3.12)

```sh
python -m pip install -c constraints/parity-py312-linux.txt -e '.[parity]'
python -m pip check
python scripts/verify_curriculum.py
python -m unittest discover -s tests/parity -v
```

Constraints are taken from a passing CI environment; not a cross-platform hash lock.

## Evaluation Engine v3 and durable lifecycle

- `python scripts/run_framework_evaluation.py --fixture --frameworks mini --repetitions 1` runs the actual mini adapter with scripted wire responses, zero network calls.
- `python scripts/run_framework_evaluation.py --fixture --repetitions 1` also runs official adapters (parity extra).
- `python scripts/run_framework_evaluation.py --live --repetitions 2 --max-requests 120` explicitly uses the selected provider credential.
- `python scripts/run_framework_evaluation.py --replay <rows.jsonl>` re-scores private recorded observations using the matching manifest/dataset, no model calls.
- Failed durable steps are inspectable; retry needs the current `retry_event_id`, or explicitly abort. See [engineering design](docs/engineering/README.md).

## Harness architecture evolution lab

A separate research track, [V00–V06](harness-evolution/README.md), derives architecture from changing requirements, executable counterexamples and [ADRs](docs/decisions/README.md). Run `python counterexamples/retry_amplification/run.py` to observe logical versus physical model-call budgets. V07–V09 are planned; existing 24 lessons and runtime remain unchanged. Evidence is offline fixture only.

V04/V05: observe versus control, wrapper order, fallback and nested retries. Run `python harness-evolution/experiments.py all`.

V06: scoped continuations, authorization and response provenance. Run `python harness-evolution/execution_experiments.py all`.
