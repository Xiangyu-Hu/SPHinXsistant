# Operator continuation after final source review

Prepared source is complete for review. The previous local collector request and
annual/six-hour policy proposals are superseded by SUPERVISOR_REVIEW.md and
CONSTRAINT_REVIEW.md. Never treat a Setup snapshot as an Owner approval.

1. Verify the actual Owner APPROVED review on the exact final PR #8 head, no
   unresolved change request, and the existing required protections. Use the
   ordinary protected merge with merge_method=merge and sha=that approved head.
   Preserve the source branch. A normal merge retains Root revision cfe7fab as
   an ancestor; squashing/rebasing would break that existing binding. Verify
   actual main/tree, required review and ancestry; a test merge SHA is not main.
2. Recompute existing contracts in the exact protected checkout. They must match
   the manifest's native and five scientific pins. Serialize the external
   deployment JSON from binding-templates.json with the actual protected merge
   SHA. Source cannot embed its own eventual merge SHA. This is the only remaining
   external placeholder; no unknown Owner snapshot or policy dates remain.
3. Prepare one fresh existing provisioning plan for only the four missing authority
   Variables in binding-templates.json. Use configure_writer=false and
   writer_secret_required=false: no resource/Secret recreation or App preflight.
   Keep all four switches false. Provide the actual plan and SHA for exact-plan
   approval under provision.apply. The current user can approve it; another
   supervisor-only session is unnecessary. The SHA depends on the real merge.
4. After the reviewed binding prerequisites, temporarily set only
   PARENT_AUTHORITY_WRITER_PREPARATION_ENABLED=true. Keep three routine switches
   false. The supervisor performs the one web dispatch in SUPERVISOR_REVIEW.md.
   The workflow targets only ci-v2-automatic-writer, so no Audit approval occurs.
   Validate the actual authenticated run/head/attempt, narrow Secret-derived App
   capability and token revocation, not merely a green conclusion or Secret name.
   Return preparation=false after the run, including failure. No manual
   transition/archive/registration workflow is enabled.
5. Under the existing approved Writer, use only initialization-manifest.json's
   exact POST /git/trees, POST /git/commits parents=[] and POST /git/refs bodies
   for refs/heads/ci-v2-authority-audit/derived-parent-state-v2. First confirm that
   ref is absent. Stop on existing state or uncertain outcome; never force,
   delete, overwrite or blindly repeat writes. Read back the exact tree/blobs/
   parentless commit/ref and use existing consume() to verify generation=0,
   entries=[] and original selected Root. Never import old test G1/Audit state.
6. No initial R4/manual Audit Genesis is required. automatic_writer.protocol
   creates transaction Audit only for an actual admitted scheduled Candidate.
7. Once all required readbacks pass, enable only CONTINUOUS_CONSTRUCTION_ENABLED,
   CONTINUOUS_PUBLICATION_ENABLED and AUTOMATIC_LIFECYCLE_ENABLED. Read back all
   four switches and retain preparation=false. Existing user authorization and
   the combined initial review cover conditional activation; add no per-update
   gate. Observe the daily 06:17 UTC schedule (07:17 CET in December). Distinguish
   NO_UPDATE, scientific rejection, publication, Audit completion, advancement
   and subsequent reuse. No manual smoke run is part of this package.

Source policies now explicitly have no calendar expiry. Existing bounded history
and upstream-work limits remain, with Parent preserved if exceeded. Source/Policy
changes and genuinely uncertain writes remain exceptional protected operations.
Routine admission/publication/Audit/Parent reuse never select the manual
Environment. The application deployment adapter remains disabled. No remote
server operation, dependency installation, paid runner or provider call is part
of initialization. Provisioning, Apps and Root publication remain completed.
