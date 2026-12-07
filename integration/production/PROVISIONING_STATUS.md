# Observed production resources — 7 December 2026

Main/default is ef7f3c53803cb81b47a38767e2e28506b2609b99 after the approved cutover.
Old main is retained as legacy-backup; docker-release is unchanged.
Both existing Apps passed live operational preflight; the approved student-owned
Writer remains App 6026750 / installation 188308400, Contents write/Metadata read.

Actual Environment IDs: audit 29843114497; automatic 29843156580.
Actual ruleset IDs: history 28926773; Writer 28926808; source 28927013.
These IDs came from authenticated live reads, not local fixture values.
The tracked manifest remains provisioning_verified=false and has no invented
Owner-observation pin. No execution/Policy/Genesis authority is granted here.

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

The revised four-operation plan needs its own exact approval before Apply.
Its remaining targets are Environment completion/verification, immutable Releases
and the existing Writer key as repository Secret CI_V2_AUDIT_APP_PRIVATE_KEY.
Actual administrator bypass was true on both environments; one-time supervisor
UI saves must be read back as false. Automatic Environment reviewers stay empty;
manual Audit review is not a routine publication/advancement dependency.

All four switches remain false; no Actions dispatch/rerun or server change.
Root assets are prepared unchanged, but publication, actual Root asset IDs,
protected Owner/policy observations and fresh production Genesis remain pending.
This draft binds observed facts and compatibility fixes; it is not acceptance.

Setup tests: 108 pass, including true/missing/malformed GraphQL controls and
original-digest safe resumption without duplicate Writer creation. The accepted
173 focused resilience tests and original B scientific/application evidence are
retained. No scientific threshold or evaluator changed. The actual final runtime
contract must be recomputed after complete reviewed resource/authority bindings.

The supervisor maintains Expert at expert_knowledge/references.json; it remains
empty and disabled. Strict-first/Lite manual fallback and existing server handoff
remain unchanged. See AUTONOMOUS_MAINTENANCE.md for the actual scheduled call path.
