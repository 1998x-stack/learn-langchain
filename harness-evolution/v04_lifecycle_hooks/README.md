# V04 — Lifecycle Hooks: 从审计到观察扩展

V03 每个边界直接写固定审计列表。如果又要指标、调试输出与独立观察器，固定 sink 或手写多路分发都可行；本阶段需求是调用方能够增加观察器而不修改边界源码。

```python
def observer(event):
    print(event.name, event.attempt)

# run(model, lookup, question, audit, hooks=(observer,))
```

Events.emit 先记录内置审计，再按注册顺序调用观察器。Event 是只含 name 和 attempt 的 frozen dataclass，不提供消息、权限、模型或工具句柄。返回值忽略；普通 Exception 记录 observer_error 后继续通知其余观察器，不吞掉原执行异常。并非安全沙箱，也不保证 BaseException、死循环、外部副作用或崩溃下观察完整。

| 层级 | 开始 | 成功 | 失败 |
|---|---|---|---|
| Run | run_start | run_end | run_error |
| 逻辑模型调用 | logical_model_start | logical_model_end | logical_model_error |
| 物理请求 | physical_model_start | physical_model_end | physical_model_error |
| 工具执行 | tool_start | tool_end | tool_error |

retry 是单独事件。预算拒绝发生在物理 start 之前；工具验证失败不产生 tool_start。默认重试及可见性约束保持 V03 行为。

运行：`python harness-evolution/run.py v04 --scenario transient`。

新需求：当模型调用失败时，希望某个扩展可以选择恢复为备用文本，或缓存命中时跳过底层调用。观察型 Hook 只能通知，无法通过返回值恢复控制流。可以扩展 Hook 契约为决策协议，但要明确新增的控制语义，进入 V05 比较。

[ADR-004](../../docs/decisions/ADR-004.md) · [CE-003](../../counterexamples/exception_propagation/) · [成熟实现映射](../source-map-v04-v05.md)
