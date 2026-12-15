# CE-001 — Logical vs physical budget

执行：`python counterexamples/retry_amplification/run.py`。

固定两个逻辑步骤：第一次成功响应请求 lookup，第二次成功响应为最终答案。在物理请求 1、3 注入瞬态失败。模型由脚本控制，工具实际执行。

| 对照 | 新约束 | 预期观察（测试契约，不是预填实验结果） |
|---|---|---|
| V02 | 外部要求最多 3 次请求，但旧设计无此契约 | 4 次请求、任务完成、1 次工具执行 |
| V03 | 最多 3 次请求 | 3 次请求、BudgetExceeded、1 次工具执行 |
| V03 | 最多 4 次请求 | 4 次请求、任务完成、1 次工具执行 |

runner 读取真实请求计数、状态及结果并断言三组条件；输出 JSON，违反预期时 exit 1。用相同模型脚本和工具隔离架构差异。不能据此推断实际模型准确率、延迟或生产可靠性。后续 nested retry experiment 将研究多层重试导致的乘法增长；本实验仅是单层重试。

## CE-004 — Nested retry

Run `python counterexamples/retry_amplification/nested.py`. Same three initial transient failures, then success: one retry layer stops after two attempts, two layers reach four and return ok, two layers with shared budget 3 stop before attempt four. Each has one logical step, no tools. A physical bound caps transport attempts, not arbitrary wrapper execution. The original CE-001 entrypoint is unchanged.
