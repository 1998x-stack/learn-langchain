# V06 — Execution Control / 约束控制权

V05 的模型 wrapper 能短路、重试、修改返回值，但 continuation 没有生命周期约束。新需求：工具也需要扩展控制，同时禁止重复副作用、过期 handler、权限扩大及冒充模型的工具请求。

```sh
python harness-evolution/run.py v06
python harness-evolution/run.py v06 --scenario transient
python harness-evolution/execution_experiments.py all
```

## 控制契约

| 能力 | Model continuation | Tool continuation |
|---|---|---|
| 调用次数 | 当前作用域内顺序重复，物理请求受共享预算 | 每层最多一次，底层 effect 入口最多一次 |
| 有效期 | 所属 wrapper 和逻辑调用均活跃 | 同左 |
| 调用线程 | 创建作用域的线程 | 同左 |
| 参数 | 无参数 handler，绑定固定请求 | 无参数 handler，绑定已验证的不可变 ToolCall |
| 返回值 | 原样模型响应或合成文本；合成工具请求拒绝 | 必须返回本次实际执行产生的 receipt |

Scope 在调用前检查 owner、active、layer active、busy 和（工具）used。finally 关闭 scope/layer；发生在活跃 scope 内的违规会留下 violation，即使 wrapper 捕获异常并返回值，边界也拒绝成功。已关闭 scope 的违规调用只抛异常，不重开已完成运行。工具许可在调用实际工具之前消耗，失败也不恢复许可。

```mermaid
flowchart LR
 R[Trusted role] --> S[Select subset]
 S --> M[Scoped model chain]
 M --> P[Current response provenance]
 P --> A[Validate tool call]
 A --> T[Scoped single-use tool chain]
 T --> E[Effect / local function]
 E --> C[Actual receipt]
 C --> L[Agent loop]
```

权限由 runtime role 决定，selector 只能缩小 tuple；选择集合不是对实际工具的授权替代，调用仍要验证名称和 ID。已验证 call 通过 frozen ToolCall 固定参数；工具函数负责业务参数约束（fixture 只接受 alpha）。没有给 wrapper 可改写请求的 handler。当前模型调用的真实返回对象及其值快照共同建立 provenance；只有身份与内容均匹配才标记 model，否则标记 synthetic。复制但内容相同、旧逻辑轮次返回对象和修改后的响应均保守归类 synthetic；文本允许，工具请求不允许。证据条目表示分类事实，不表示授权通过或任务成功。

## 反例及边界

- [CE-005](../../counterexamples/continuation_misuse/)：V05 真实逃逸模型 handler；将 V05 compose 用于工具的假设性扩展会重复修改本地计数器。V06 拒绝第二次与延迟调用。旧 V05 未包装工具，不能称为其已有工具漏洞。
- [CE-006](../../counterexamples/permission_expansion/)：synthetic tool、修改模型调用、guest 扩权、reader 缩权后调用；对照合成文本和正常路径。

本阶段仅是可信同步 Python API 的控制契约；不是恶意插件隔离、安全沙箱、不可篡改证据或持久化 exactly-once。直接访问外部函数、无限循环、跨进程重启、多个不同 ID 的业务重复动作不受此约束。工具已产生副作用但 wrapper 随后失败，不回滚；本次最多调用一次不等于全局最多一次。证据模式为 offline_fixture。V07 将研究 runtime context 的所有权和隔离。

[ADR-006](../../docs/decisions/ADR-006.md) · [固定源码映射](../source-map-v06.md)
