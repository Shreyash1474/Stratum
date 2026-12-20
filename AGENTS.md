# Stratum engineering requirements

- Use the name Stratum, not Stratum AI.
- Treat the product as a substantial enterprise knowledge intelligence platform.
- Read batch requirements and inspect the current implementation before changes.
- Prefer working, justified components and accurate business answers to feature counts, test counts or impressive metrics.
- Use named model versions, source provenance, authorization and explicit data-processing policies. Never relax grounding merely to make a test pass.
- Preserve existing behavior; investigate root causes and spend time on failure-prone interfaces.
- Verify every major feature using focused, real acceptance scenarios before moving on. Distinguish local tests from live integration and document limitations honestly.
- Keep changes scoped and repository history clean. Document architecture decisions and verified model behavior. Do not commit secrets, generated private data, caches or virtual environments.
- Avoid expensive redundant regression runs. Run the small set that verifies the actual change and critical boundaries.
- Notify Shreyash when a full batch is complete and wait for the next batch prompt.
- Keep visual polish separate from functional acceptance; fix functionality blockers immediately.
- Never claim error-free or production-ready behavior without supporting evidence.
