# Observed production resources — 7 December 2026

Main/default is ef7f3c53803cb81b47a38767e2e28506b2609b99 after the approved cutover.
Old main is retained as legacy-backup; docker-release is unchanged.
Both existing Apps passed live operational preflight; the approved student-owned
Writer remains App 6026750 / installation 188308400, Contents write/Metadata read.

Actual Environment IDs: audit 29843114497; automatic 29843156580.
Actual ruleset IDs: history 28926773; Writer 28926808; source 28927013.
These IDs came from authenticated live reads, not local fixture values.
The review proposal now records provisioning_verified=true and the raw pin of
the actual Setup App configuration snapshot. It does not claim an Owner session,
Policy approval, hosted credential verification or Genesis creation.

The initial seven-operation plan was approved. Its environments were created with
supported fields and main-only branches, and all three rulesets were created.
Readback detected two platform representation/default differences:

1. REST omits the Writer update parameter. The existing fixed read-only GraphQL
   query verified update_allows_fetch_and_merge=false. Setup now reuses that
   exact query and rejects missing/malformed observations or actual true; it
   never recreates or normalizes a mismatched Writer rule.
2. Source PR protection also returned required_reviewers=[] and
   require_extra_approval_for_unattributed_changes=true. Preserve those existing
   defaults in the revised review target. The latter concerns Copilot source PRs
   opened without a human collaborator, not routine corpus updates. No ruleset
   rewrite is proposed. https://docs.github.com/en/rest/repos/rules

The revised four-operation plan was explicitly approved and its supported
operations completed. Immutable Releases are enabled and repository Secret
CI_V2_AUDIT_APP_PRIVATE_KEY exists; name existence is not Hosted credential
validation. No environment or ruleset was recreated or overwritten.
Administrator bypass true is explicitly accepted on both environments for
exceptional administrative recovery. No supervisor UI save is required. The
provisioner, credential verifier and both runtime gates now require true, while
preserving all other checks. Automatic Environment reviewers stay empty;
manual Audit review is not a routine publication/advancement dependency.

All four switches remain false; no Actions dispatch/rerun or server change.
Original Root Release 472176930 is published and immutable; all three asset
IDs/digests and full download checks are recorded in ROOT_TRANSPORT.md. Protected
Owner protected Policy approval, hosted verification and fresh production
Genesis remain pending. See initialization/SUPERVISOR_REVIEW.md; no CLI evidence
or initial manual Audit approval is required.
Configuration verification now passes under the accepted true bypass profile,
with zero planned operations and no conflicts. See ACCEPTED_ADMINISTRATOR_BYPASS.md.
This draft binds observed facts and compatibility fixes; it is not Hosted acceptance.

Setup tests: 109 pass, including true/missing/malformed GraphQL controls and
original-digest safe resumption without duplicate Writer creation. The 68 focused production gate/workflow tests and
173 focused resilience tests and original B scientific/application evidence are
retained. No scientific threshold or evaluator changed. The actual final runtime
contract must be recomputed after complete reviewed resource/authority bindings.

The supervisor maintains Expert at expert_knowledge/references.json; it remains
empty and disabled. Strict-first/Lite manual fallback and existing server handoff
remain unchanged. See AUTONOMOUS_MAINTENANCE.md for the actual scheduled call path.
