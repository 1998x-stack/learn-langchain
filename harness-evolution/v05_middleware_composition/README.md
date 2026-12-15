# V05 — Middleware Composition: 从观察到控制

新增需求：可组合的模型调用策略能够包围调用、捕获异常、重试、返回备用文本或短路，而不修改 Agent Loop。观察 Hooks 仍保留。

```python
def wrapper(next_call):
    try:
        return next_call()
    except TransientFailure:
        return {"content": "fallback"}
```

Wrapper 接收无参数 continuation，捕获当前逻辑调用的固定请求。首个注册项在最外层；以逆序构造调用链。None 使用默认一次重试策略，空 tuple 明确不使用重试。V05 允许模型 continuation 调用零次、一次或多次，实际调用必须进入 ModelBoundary.attempt，消耗共享物理预算。逻辑步数与物理次数仍独立。

```mermaid
flowchart TD
 L[Agent Loop / logical step] --> O[Logical start event]
 O --> W1[Outer wrapper]
 W1 --> W2[Inner wrapper]
 W2 --> B[ModelBoundary.attempt / budget gate]
 B --> M[Fixture model]
 M --> W2
 W2 --> W1
 W1 --> E[Logical end or error]
 E --> L
```

工具执行不进入可重入 wrapper；隐藏工具、参数和 ID 仍由原验证边界处理。wrapper 合成的 tool call 也受同一校验，但不证明模型曾提出该调用。短路与 fallback 的 completed 是返回有效文本的运行状态，并不等于业务任务成功或底层模型成功。

运行：`python harness-evolution/run.py v05 --scenario transient`；`python harness-evolution/experiments.py all`。

三个反例：[顺序](../../counterexamples/middleware_order/)、[异常传播](../../counterexamples/exception_propagation/)、[嵌套重试](../../counterexamples/retry_amplification/)。V05 是可信同步教学代码，不保证任意 wrapper 终止、不允许把物理预算当插件安全沙箱；continuation 可以逃逸或被重复调用，V06 将研究有效期、一次性工具 continuation 与模型重试策略的区别。不引入持久化、并发或通用请求改写。

[ADR-005](../../docs/decisions/ADR-005.md) · [成熟实现映射](../source-map-v04-v05.md)
