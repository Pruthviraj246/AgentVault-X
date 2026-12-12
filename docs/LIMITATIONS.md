# Operating limits
AgentVault X targets a single administrator, a single backend worker and synthetic local records. SQLite stores unencrypted messages and audit history. Use filesystem controls and loopback HTTP. The process does not automatically expire audit evidence. Clearing session context preserves run metadata, stored task text and tool evidence.

Authorization constrains registered effects. A model can still hallucinate, misunderstand a task or answer without tools. Prompt-injection detection is not comprehensive. Token costs, rate limits, model availability, temperature support and tool behavior are provider-dependent. Credentials never enable automatic model calls on startup. The catalog indicates declared capabilities where supplied. A catalog success alone cannot verify a particular model.

Concurrent roots share one event loop and short local SQLite operations. The scheduler is in memory and startup reconciles interrupted work without replay. A crash during handler execution can leave a dispatched read with an uncertain completion record. An administrator's changes apply on the next authorization check. Stop/cancel cannot undo earlier reads. Session context uses bounded whole turns, with no semantic retrieval or autonomous training.

Offline demonstrations implement documented scripts. They measure governance, protocol and scheduling behavior on a synthetic fixture. They provide no estimate of a live model's intelligence. Small live trials do not establish causal superiority. Academic mapping follows the supplied slides; the five complete papers have not all been independently reviewed. See VERIFICATION_REPORT.md for execution-specific limitations.

OpenRouter inference for the configured free model was rate-limited during final acceptance. Real Groq E09 passed. Trace and numeric scoring operate on recorded evidence and a bounded rubric.
