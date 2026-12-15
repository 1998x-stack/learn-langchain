# CE-002 — Middleware order

Run `python counterexamples/middleware_order/run.py`. The same model fails once then returns ok. Both orders use two physical calls. Expected actual event sequences:

- trace(retry(model)): enter, retry, success, exit.
- retry(trace(model)): enter, error, exit, retry, enter, success, exit.

The former observes the logical operation; the latter observes individual attempts. Neither order is universally correct. A trace that counts spans as physical requests is wrong in the first order. The experiment asserts both exact event sequences and identical requests. It is not a performance benchmark.
