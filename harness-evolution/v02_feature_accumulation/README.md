# V02 — Feature Accumulation

新增需求：reader 可见 lookup，guest 不可见；每轮注入系统提示；仅对 TransientFailure 重试一次；记录逻辑模型和工具生命周期。角色来自可信调用方而非模型输出。原循环仍然承担全部职责。

```sh
python harness-evolution/run.py v02
python harness-evolution/run.py v02 --scenario hidden
python harness-evolution/run.py v02 --scenario transient --max-steps 2
```

模型可见工具与运行时权限同时检查，不能把提示词当权限控制。旧契约只限制逻辑步骤，允许两次逻辑步骤包含四次实际请求。新增“最多三次物理请求”时，不能再把两种预算混为一谈。

这里没有刻意制造错误：对只有一个固定重试策略的小型程序，inline try/except 是合理选择。也可以继续在循环中增加物理计数器；V03 选择提取边界是为了让物理请求预算和审计具有单一所有者，并为未来扩展提供稳定边界。

[ADR-002](../../docs/decisions/ADR-002.md) · [反例](../../counterexamples/retry_amplification/)
