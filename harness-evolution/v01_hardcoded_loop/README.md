# V01 — Hardcoded Agent Loop

新增需求：模型可以请求 lookup("alpha")，实际执行本地函数并把带关联 ID 的结果返回给模型。循环拥有消息、已见 ID 和逻辑步数。只支持单次响应中的一个工具调用；工具名与参数必须验证，最后一步不产生无法被下一轮消费的工具结果。

```sh
python harness-evolution/run.py v01
python harness-evolution/run.py v01 --scenario duplicate
python harness-evolution/run.py v01 --scenario malformed
python harness-evolution/run.py v01 --scenario transient
```

正常路径两次模型调用、一次工具执行；重复 ID 拒绝第二次执行；错误参数零工具执行；瞬态错误直接传播。固定业务和固定角色时，直接循环是一种合理设计，不需要 Middleware。

下一版新需求：可信角色控制可见工具、系统上下文、瞬态错误恢复及逻辑审计。

[ADR-001](../../docs/decisions/ADR-001.md)
