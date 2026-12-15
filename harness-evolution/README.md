# Agent Harness Evolution Lab / 架构演进实验室

目标：从问题出发推导抽象，而不是缩小版复制官方框架。此实验线独立于既有 S01–S24 和 mini_langchain，不替换成熟 Harness。历史版本不可通过导入未来版本来“修复”。

## 当前可运行：V00–V06

从仓库根目录执行（Python 3.11+，无需依赖或凭据）：

```sh
python harness-evolution/run.py v00
python harness-evolution/run.py v01
python harness-evolution/run.py v02 --scenario transient --max-steps 2
python harness-evolution/run.py v03 --scenario transient --max-steps 2 --max-attempts 3
python counterexamples/retry_amplification/run.py
python harness-evolution/run.py v04
python harness-evolution/run.py v05
python harness-evolution/experiments.py all
python harness-evolution/run.py v06
python harness-evolution/execution_experiments.py all
python -m unittest discover -s tests -p 'test_harness_evolution*.py' -v
```

run.py 输出真实执行得到的 JSON：请求、调用次数、工具执行次数、审计事件、结果或失败类型。失败场景是可观察的实验结果；单个 demo 返回 JSON 不代表任务成功，反例 runner 和 unittest 才是验收门禁。fixture 是简化的自定义消息协议，绝非真实 provider API 或真实模型推理。工具 lookup 是实际执行的本地只读函数。

| 版本 | 新需求与设计 | 验收 | 状态 |
|---|---|---|---|
| [V00](v00_raw_llm/) | 单次文本请求 | 一次请求、无工具 | 已实现，CI 验证 |
| [V01](v01_hardcoded_loop/) | 一次工具结果可反馈到下一轮 | 关联 ID、有限循环、无非法调用 | 已实现，CI 验证 |
| [V02](v02_feature_accumulation/) | 可信角色、上下文、一次瞬态重试、逻辑审计 | 隐藏工具拒绝，逻辑次数与物理次数可区分 | 已实现，CI 验证 |
| [V03](v03_responsibility_extraction/) | 每次物理调用必须受预算约束 | 预算检查先于调用；正常请求与 V02 相同 | 已实现，CI 验证 |
| [V04](v04_lifecycle_hooks/) | 可插拔的生命周期观察；避免每次修改编排器 | 注册、顺序、异常行为 | 已实现，CI 验证 |
| [V05](v05_middleware_composition/) | 围绕调用的控制行为；观察 Hooks 与 Wrappers 对照 | 顺序、短路、异常、重试 | 已实现，CI 验证 |
| [V06](v06_execution_control/) | continuation 与授权边界 | 作用域、单次工具入口、来源、权限 | 已实现，CI 验证 |
| V07 | 上下文与状态所有权 | 隔离、变更传播、并发反例 | 未实现 |
| V08 | 扩展系统与组合约束 | 冲突、依赖、注册顺序 | 未实现 |
| V09 | 集成 Harness | 与现有实现及固定上游源码对照，回顾代价 | 未实现 |

后续版本的设计不是既定结论：必须先定义新需求并构造反例，比较不引入新抽象的合理方案。不要以代码行数或插件数作为设计优劣指标。

## 三个互补的资产

- 演进代码：每版独立的 code.py，仅复用实验装置，不复用后续架构。
- [反例实验](../counterexamples/README.md)：相同输入、故障计划与观察指标；保留旧设计及其适用条件。
- [决策记录](../docs/decisions/README.md)：约束、替代方案、证据、代价和重新考虑条件。

## 阅读方式

每版先读 README 中的需求与不变量，再不看下一版代码尝试自己设计。运行反例，比较实际轨迹，然后读 ADR。V02 → V03 的关键问题：**谁拥有模型调用预算？逻辑步骤与物理请求是否由同一层管理？** V03 不解决持久化、并发、工具事务或 middleware；单个进程的可信 Python 扩展不等于安全沙箱。后续阶段不会把这些限制伪装成已实现功能。

[既有 Harness 源码映射](../docs/upstream_analysis/phase-07.md) 提供成熟实现的固定版本参考。此批次不宣称官方 API parity，也不声称是 LangChain 的历史演进过程；这些是教学用的替代设计。

V04–V05 重点：观察与控制是两种契约；参见 [源码映射](source-map-v04-v05.md)。V06 已研究 continuation 有效期与工具副作用。下一步 V07 研究 context/state 所有权。
