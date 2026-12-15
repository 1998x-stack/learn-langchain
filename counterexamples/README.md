# Architecture Counterexample Lab

反例必须由实际代码执行，并明确旧契约、新约束、输入、观测指标和替代方案；不要把旧设计在原有需求下的合理行为描述成缺陷。

| 实验 | 阶段 | 状态 |
|---|---|---|
| [逻辑预算 vs 物理请求预算](retry_amplification/) | V02–V03 | 可运行 |
| Middleware Order | V05 | 计划 |
| Exception Propagation | V04–V05 | 计划 |
| Nested Retry Amplification | V05–V06 | 计划；与当前单层重试实验不同 |
| Continuation Misuse | V06 | 计划 |
| Context Mutation | V07 | 计划 |
| Permission Expansion | V06–V07 | 计划 |
| Extension Conflict | V08 | 计划 |
| Abstraction Cost | V09 | 计划 |

每个实验的失败必须可观察；测试成功意味着反例被正确复现，不意味着被测试的旧架构完成任务。所有当前证据均是 offline_fixture。
