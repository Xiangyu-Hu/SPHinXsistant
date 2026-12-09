# Scheduled maintenance without per-update supervision

Routine workflow: `.github/workflows/upstream_refresh.yml` (destination ID
443995324). Job path: candidate-refresh → continuous-candidate →
automatic-parent-writer. continuous-schedule-preflight is an independent
read-only context check. No routine job selects ci-v2-audit-writer. The writer
uses ci-v2-automatic-writer with main-only branch policy and no required reviewer.

Routine entry points are scripts/automatic_lifecycle.py context, build,
pre-token and advance. automatic_writer.observe enforces the automatic environment
and actual scheduled producer. Its shared gate.verify_token checks only exact
installation/repository membership; it never invokes gate.verify, the separate
manual Owner dispatch/Environment approval path. Importing shared identity
constants grants no manual approval dependency.

An admitted Candidate is independently checked before key access, then
publish_and_advance publishes the immutable Release, constructs its policy-bound
Audit transaction, initializes/appends/completes Audit using the same routine
Writer, and advances the derived Parent once. No external manual Audit workflow
or per-Candidate Owner approval is requested. Subsequent selection verifies the
completed transaction and admitted package before Parent reuse. Policy loading
requires writer_environment=ci-v2-automatic-writer.

NO_UPDATE creates no Candidate and skips the writer. Valid PASS_WITH_WARNINGS
remains publishable under Practical C. QUALITY_REJECTED sets writer_ready=false
before key access and performs no publication/advancement. Serious integrity or
construction failure leaves the last accepted Parent selected and retains
sanitized evidence. A failed Candidate does not open an approval request, disable
automation switches or cancel a later schedule. Existing bounded read retries
handle selected transient failures; a later schedule can safely retry read-only
or pre-write work. Uncertain remote writes remain reconciliation cases: no blind
mutation replay, rollback, forced registry reset or fabricated completion.

Step 98.9 scoped witnesses/relocations, inherited limitations, bounded noncritical
ranking warnings, Step 98.12 authoritative Run timestamp/receipts and exact aware
API normalization remain unchanged. No general semantic equivalence, arbitrary
time tolerance or numerical threshold adjustment is introduced.

ci-v2-audit-writer is reserved for exceptional authorization. Its reviewer is not
a routine updater; automatic-only initial credential verification does not use it. Initial
protected source/Policy review, actual resource/credential verification, immutable
Root and fresh Genesis remain required before enabling three routine switches.
The preparation switch remains false outside a specifically authorized bootstrap
operation. No Actions dispatch forms part of repository provisioning.

Production source/scheduled/lifecycle policies and configuration snapshots use
explicit expires_at=null, valid until protected replacement/revocation. No
calendar renewal or local Owner CLI is required. Existing history/work capacity
bounds remain; see initialization/CONSTRAINT_REVIEW.md. Policy changes and unresolved
uncertain-state recovery are exceptional manual operations. Ordinary application
restart/recovery preserves already verified state without renewing CI authority.

Static route review and existing focused synthetic tests are separate from
actual destination Hosted acceptance. Four repository switches stay false until
initialization is verified; a future genuine schedule must establish actual
publication, Audit completion, advancement and subsequent reuse or NO_UPDATE.
