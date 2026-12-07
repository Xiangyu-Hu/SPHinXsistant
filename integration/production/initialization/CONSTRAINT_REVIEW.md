# Review of initialization and maintenance constraints

These findings distinguish platform requirements from project choices. Changes
are review proposals in protected source until final PR #8 approval and merge;
no production settings or authority have been silently changed.

| Previous constraint | Origin / necessity | Selected treatment |
| --- | --- | --- |
| Local authenticated Owner CLI observation | Project schema v1, not a GitHub requirement. The accepted Setup App already observed the actual administrator-visible configuration. | New schema v2 preserves that actual App principal and source evidence SHA. Owner authorization comes from the genuine protected CODEOWNER review; Owner dispatch is verified independently through GitHub's run API. No Owner identity is inferred from App installation approval or a student session. Optional historical collector/v1 schema remain compatible, not required. |
| Six-hour initial observation | Project v1 freshness limit, not a GitHub rule and not an installation-token lifetime. | Remove from the selected v2 snapshot. Exact tracked snapshot/policy pins, current protected revision, actual Owner run, live Environment and visible ruleset comparisons still apply before key access. Temporary token scope and revocation checks remain. No clock override or tolerance is introduced. |
| 365-day runtime policy expiry | Proposed research governance interval, not a GitHub authorization requirement. An annual renewal would cause artificial downtime despite unchanged safe configuration. | Explicit expires_at=null in the reviewed production proposal: valid until protected replacement/revocation. Source, scheduled, lifecycle and runtime evidence agree. Future start, finite-expiry legacy policies, disabled policies/switches, pin mismatches, live drift and token revocation continue to block. No automatic policy rewrite/renewal service. |
| 512 accepted generations | Project capacity guard, not a GitHub or scientific requirement. Current consume() traverses and authenticates history back to Genesis; GitState has 8192 requests and 8 MiB state bounds. Every generation adds state/history work. | Retain. NO_UPDATE/rejected Candidates do not consume a generation. Removing or raising this ceiling without capacity testing would risk time/API/memory failures. Any later capacity work is an exceptional implementation change, not a recurring approval for updates. No claim that every maximum-sized history is capacity-validated. |
| 4096 upstream commits | Project per-upstream work/proof bound, not a GitHub or scientific threshold. It bounds accepted source advancement, archived proof validation and construction effort. | Retain under the existing implementation and zero-spend constraint. Over-limit work is rejected with Parent preserved; no automatic supervisor approval request. A larger bound requires demonstrated capacity, not extra approval for ordinary changes. |

The two-environment credential matrix was another project choice. The existing
key is a repository Secret, and the scheduled writer uses only the automatic
Environment. Verify that actual route once; do not make manual Audit verification
an initialization prerequisite. Audit Environment settings/reviewer and optional
manual validators remain intact. No protection is bypassed or deleted.

The runtime retains the existing Owner-managed trust model, not independent
administrator monitoring. A Contents-only Writer may not see bypass_actors in
GitHub's response. Missing fields are explicitly UNVERIFIED, never assumed empty;
visible mismatches and public projection drift block. The Owner reviews and pins
the full observed rulesets, accepting CURRENT_BYPASS_CONFIGURATION_UNVERIFIABLE
and OWNER_CAN_CHANGE_RULES_AND_ROLL_BACK_BETWEEN_OBSERVATIONS. This does not claim
to detect an administrator's invisible change or rollback between observations.

Routine route remains candidate-refresh → continuous-candidate →
automatic-parent-writer, using ci-v2-automatic-writer with no reviewer. Actual
schedule identity, exact protected revision, scientific admission, publication,
Audit completion, advancement and subsequent reuse checks remain. Full Parity,
all five scientific component fingerprints, Practical C numerical rules and
PASS_WITH_WARNINGS eligibility are unchanged. Failure never fabricates admission
or asks for per-Candidate approval; uncertain writes retain reconciliation rules.

Primary references:

- [GitHub manual dispatch](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow): workflow_dispatch on the default branch and repository write access; no local Python or Owner CLI requirement.
- [Repository rules](https://docs.github.com/en/rest/repos/rules#get-a-repository-ruleset): bypass_actors visibility depends on ruleset write access; metadata visibility is not complete bypass observation.
- [Protected source rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets): actual required approvals/CODEOWNERS remain enforceable.
- [Environment review](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments): a job referencing a protected Environment uses its existing protections; no initial Audit job is needed for an automatic-only credential check.
