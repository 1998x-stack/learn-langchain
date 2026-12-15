# CE-006 — Authority and response provenance

Run `python counterexamples/permission_expansion/run.py`.

The old V05 model wrapper can synthesize a visible lookup tool call, and the runtime executes it. V06's new policy requires an unchanged current model response for tool dispatch. A synthetic/edited tool call is rejected even if its tool name is visible. A guest selector attempting to add lookup is rejected before inference. A reader selector narrowing to no tools is valid, but a model call to lookup is then rejected before the effect.

Synthetic text still completes with origin synthetic and attempt null, not a provider success claim. Normal fixture execution has model origin at attempts 1 and 2, one actual tool call. These are observable differences under a new policy, not a universal judgment against synthetic tools.
