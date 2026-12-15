# Harness architecture decision records

这些 ADR 是教学决策记录，不是对官方框架真实历史的重建。每篇描述当时的需求、不变量、可行替代方案、证据、代价、适用边界。保留反例代码；后续 ADR 可以取代结论，但不删除历史。

| ADR | 决策 | 实验依据 |
|---|---|---|
| [ADR-000](ADR-000.md) | 单次直接调用 | V00 |
| [ADR-001](ADR-001.md) | 专用 bounded loop | V01 |
| [ADR-002](ADR-002.md) | 保留内联扩展直到新约束出现 | V02 |
| [ADR-003](ADR-003.md) | 分离物理调用边界及职责 | CE-001 / V03 |
| [ADR-004](ADR-004.md) | 观察型 Hooks | V04 / CE-003 |
| [ADR-005](ADR-005.md) | 可组合模型 Wrappers | CE-002–004 / V05 |
| [ADR-006](ADR-006.md) | 按能力约束 continuation 与授权 | CE-005–006 / V06 |

来源参考：[固定上游版本](../upstream_analysis/phase-07.md)。V07–V09 尚未实现或作出最终决策。实验轨迹是 fixture 执行证据；官方实现对照是后续单独的验收项。
