# Pinned source mapping — Phase 08

- [callbacks/base.py](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/callbacks/base.py): lifecycle callbacks; mini observes model/tool spans through middleware, not full callback API.
- [callbacks/manager.py](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/callbacks/manager.py): run and parent identity, local explicit parent IDs in mini.
- [runnables/retry.py](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/runnables/retry.py): narrow retry scope; mini retries selected transport statuses only.
- [runnables/base.py](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/runnables/base.py): parallel composition reuses Phase 2.
- Research agent integrates prior independent teaching contracts, not a copy of an upstream application. Official package versions remain fixed for direct dependencies.
