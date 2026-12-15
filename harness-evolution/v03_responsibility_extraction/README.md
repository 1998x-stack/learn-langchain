# V03 — Responsibility Extraction

新增硬约束：每次物理模型请求，包括重试，都必须先消耗独立预算；超过预算时不能再调用模型。提取三个职责：

| 职责 | 所有权 |
|---|---|
| build_request | 基于可信 role 构造隔离的消息快照与工具集合 |
| ModelBoundary | 物理调用次数、一次重试、请求审计 |
| ToolBoundary | 验证调用信封、工具可见性、实际执行 |
| run | transcript、已见 ID、逻辑循环、决策和最终结果 |

```mermaid
flowchart LR
  L[Loop / transcript] --> C[Build request]
  C --> M[Model boundary / physical budget]
  M --> L
  L --> T[Tool boundary]
  T --> L
```

```sh
python harness-evolution/run.py v03
python harness-evolution/run.py v03 --scenario transient --max-steps 2 --max-attempts 3
python harness-evolution/run.py v03 --scenario transient --max-steps 2 --max-attempts 4
```

相同故障计划：预算 3 时第三次请求失败，不发第四次，任务失败；预算 4 时正常完成。两者均已经执行一次只读工具；不回滚历史，也不主张 exactly-once。默认 4 是教学配置，不是生产建议。ToolBoundary.execute 是内部方法，依赖编排器先验证；没有公开的安全沙箱。重试仅适用于本地 fixture 的明确瞬态异常，真实 provider 需要独立策略。

下一步不是立即造 Middleware：先增加独立观察需求，研究为何直接调用审计函数不再适合，才进入 V04。

[ADR-003](../../docs/decisions/ADR-003.md)
