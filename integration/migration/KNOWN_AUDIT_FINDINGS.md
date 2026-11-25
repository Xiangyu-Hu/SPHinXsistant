# Preserved Stage 1.5 audit findings

Stage 2A defers cleanup and refactoring. These findings were obtained by a
read-only local audit; no new runtime acceptance is implied. Real-provider
functional acceptance remains PASS and retrieved-path citation verification
remains PARTIAL (4/6). No NVIDIA requests were repeated.

| Priority | Finding | Delivery treatment |
| --- | --- | --- |
| P0 | `upstream_refresh.yml` schedules candidate build/preflight paths without all four automation switches. Publication/writer paths have additional guards. | All ten historical workflows are preserved byte-for-byte outside `.github/workflows/`; none is executable in this candidate. A reviewed CI successor is required before activation. |
| P1 | `tests/test_agent_evaluation_step_1_8c.py` imports the deliberately excluded private-session evaluator. | Known standalone collection limitation; do not restore private inputs or claim that the entire public test suite passes. |
| P1 | `scripts/verify_expert_preservation.py` depends on historical sibling workspaces, development metadata and an old Git revision; it writes development evidence. | Retained historical maintenance utility, not a standalone public acceptance command. |
| P1 | `apps/gradio_app_v1.py` retains cancellation-marker entries per request without cleanup. | Retained unchanged. Resolve and validate separately before production deployment. |
| P2 | Gradio cancellation/service integration depends on callback names and closure structure; the UI builder is large. | Preserve the accepted dependency versions and implementation; review maintenance separately. |
| P2 | `scripts/prepare_expert_demo.py` writes its QA fixture twice. | Preserve current behavior; cleanup deferred. |

Similar research evaluators and separate authority signers are not approved for
consolidation. No production module was established as safely removable.
Frozen CI, retrieval, chunking, prompts and Expert Skill remain unchanged.
The private benchmark companion is still required for genuine frozen CI checks.
