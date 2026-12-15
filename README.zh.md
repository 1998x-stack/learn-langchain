# Learn LangChain：从零实现 LangChain 与 LangGraph

不是 API 使用教程，而是通过最小实现理解框架抽象。参考 learn-claude-code 的独立章节教学方式。

当前阶段：Phase 08，Observability → Integrated Research Agent（v1.0 教学课程）。后续阶段见 [ROADMAP](ROADMAP.md)。

```sh
python -m s01_raw_llm.code
python -m s02_messages.code
python -m s03_chat_model.code
python -m unittest discover -s tests -v
```

默认离线运行。真实调用须设置环境变量并显式添加 --live。配置示例中的 key 是占位符；不要提交真实凭据。官方框架仅在可选对照测试使用，最小实现不依赖它。

- [S01 原生 API](s01_raw_llm/README.zh.md)
- [S02 消息协议](s02_messages/README.zh.md)
- [S03 模型适配器](s03_chat_model/README.zh.md)
- [验收标准](docs/architecture/phase-01.md)
- [源码基线](docs/upstream_analysis/baseline.md)

- [S04 Runnable](s04_runnable/README.zh.md)
- [S05 Sequence](s05_sequence/README.zh.md)
- [S06 Parallel](s06_parallel/README.zh.md)
- [S07 Execution](s07_execution/README.zh.md)
- [Phase 2 验收](docs/architecture/phase-02.md)

- [S08 Tools](s08_tools/README.zh.md)
- [S09 Agent Loop](s09_agent_loop/README.zh.md)
- [Phase 3 验收](docs/architecture/phase-03.md)

- [S10 Documents](s10_documents/README.zh.md)
- [S11 VectorStore](s11_vectorstore/README.zh.md)
- [S12 Retrieval](s12_retrieval/README.zh.md)
- [Phase 4 验收](docs/architecture/phase-04.md)
- 运行 `python -m benchmarks.retrieval_eval` 获取真实检索排名指标（小型词法基线，不代表语义检索效果）。

- [S13 StateGraph](s13_state_graph/README.zh.md)
- [S14 Reducers](s14_reducers/README.zh.md)
- [S15 Routing](s15_routing/README.zh.md)
- [S16 Pregel](s16_pregel/README.zh.md)
- [Phase 5 验收](docs/architecture/phase-05.md)
- `python -m benchmarks.graph_eval` 输出真实的本地超步轨迹。

- [S17 Checkpoint](s17_checkpoint/README.zh.md)
- [S18 Short Memory](s18_short_memory/README.zh.md)
- [S19 Long Memory](s19_long_memory/README.zh.md)
- [Phase 6 验收](docs/architecture/phase-06.md)
- `python -m benchmarks.persistence_eval` 实际执行三次进程崩溃与恢复实验。

- [S20 Agent Factory](s20_agent_factory/README.zh.md)
- [S21 Middleware](s21_middleware/README.zh.md)
- [S22 Interrupt](s22_interrupt/README.zh.md)
- [Phase 7 验收](docs/architecture/phase-07.md)

- [S23 Observability](s23_observability/README.zh.md)
- [S24 Integrated Agent](s24_integrated/README.zh.md)
- [Phase 8 验收](docs/architecture/phase-08.md)
- [最终工程审查](docs/final-engineering-audit.md)
- `python -m benchmarks.integrated_eval --trace-dir local-traces` 实际运行本地集成实验，默认预设模型响应，不代表在线模型效果。

Linux / Python 3.12 官方对照环境：`python -m pip install -c constraints/parity-py312-linux.txt -e '.[parity]'`。约束版本来自已通过的 CI，而非跨平台哈希锁。`python scripts/verify_curriculum.py` 验证 24 章结构与自主框架依赖边界。

## 已验证的真实模型接入

`LLM_PROVIDER=iagent` 使用经过逐项探测（而非假设）的 OpenAI 兼容网关：普通补全、系统消息、
多轮对话、单个/多个工具调用、工具结果续写、SSE 流式、`json_object`、严格 `json_schema`、
结构化错误体以及 embedding 端点均可用；`seed` 仅部分确定。适配器复用现有 OpenAI 兼容实现，
密钥读取 `IAGENT_API_KEY`，未设置时回退到 Pi Agent 的 `IAUTO_API_KEY`。详见
[docs/audit/07-provider-capability-matrix.md](docs/audit/07-provider-capability-matrix.md)。

```sh
python scripts/discover_provider_capabilities.py
python scripts/run_live_smoke.py --live
python scripts/run_framework_evaluation.py --live
```

真实调用一律显式开启，CI 中永不执行，且不会把凭据写入任何产物。

## 工程演进：评估 v3 与持久化生命周期

- `python scripts/run_framework_evaluation.py --fixture --frameworks mini --repetitions 1`：真实 Mini 框架、预设协议响应、无网络。
- `python scripts/run_framework_evaluation.py --fixture --repetitions 1`：含官方对照，需 parity 环境。
- `python scripts/run_framework_evaluation.py --live --repetitions 2 --max-requests 120`：显式在线实验。
- `python scripts/run_framework_evaluation.py --replay <rows.jsonl>`：匹配数据集及 manifest 的离线重评分。
- Durable Agent 新增 inspect；已记录失败需显式 retry_event_id 或 abort。见 [工程设计](docs/engineering/README.md)。

## Agent Harness 架构演进研究线

新增独立的 [Harness Evolution Lab（V00–V06）](harness-evolution/README.md)，通过需求演进、[反例](counterexamples/README.md) 与 [ADR](docs/decisions/README.md) 推导架构。运行 `python counterexamples/retry_amplification/run.py` 观察逻辑步数与物理请求预算的差异。V07–V09 尚未实现，原有课程及成熟运行时保持不变。仅离线 fixture 证据。

V04/V05：观察 Hooks 与控制 Wrappers 的区别，执行 `python harness-evolution/experiments.py all` 复现顺序、异常与嵌套重试反例。

V06：continuation 作用域、工具单次入口、授权与响应来源，运行 `python harness-evolution/execution_experiments.py all`。
