# S08 — Tool Abstraction

将普通函数变成模型可选择的工具：类型签名 → JSON Schema → 参数验证 → Registry → ToolMessage。仅支持标量参数，禁止隐式类型转换。

![机制图](images/architecture.svg)

运行 `python -m s08_tools.code`；官方对照 `python -m s08_tools.official`（需可选依赖）。[固定源码](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/tools/base.py) · [验收](../docs/architecture/phase-03.md)
