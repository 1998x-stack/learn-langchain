# Architecture Counterexample Lab

反例必须由实际代码执行，并明确旧契约、新约束、输入、观测指标和替代方案；不要把旧设计在原有需求下的合理行为描述成缺陷。

| 实验 | 阶段 | 状态 |
|---|---|---|
| [逻辑预算 vs 物理请求预算](retry_amplification/) | V02–V03 | 可运行 |
| [CE-002 Middleware Order](middleware_order/) | V05 | 可运行 |
| [CE-003 Exception Propagation](exception_propagation/) | V04–V05 | 可运行 |
| [CE-004 Nested Retry Amplification](retry_amplification/) | V05 | 可运行；不同于 CE-001 |
| [CE-005 Continuation Misuse](continuation_misuse/) | V06 | 可运行 |
| Context Mutation | V07 | 计划 |
| [CE-006 Permission Expansion](permission_expansion/) | V06 | 可运行 |
| Extension Conflict | V08 | 计划 |
| Abstraction Cost | V09 | 计划 |

每个实验的失败必须可观察；测试成功意味着反例被正确复现，不意味着被测试的旧架构完成任务。所有当前证据均是 offline_fixture。
