# Destination successor preparation (not executed)

Current final-main dependency map and explicit readiness gates are in
FINAL_MAIN_AUTHORITY_PREPARATION.md. preparation/final-main-inputs.json preserves
unknown actual IDs/approvals as null; its consumer inventory records frozen
source dependencies without executing or changing them. No temporary full
next-integration authority is prepared.

Frozen CI 90600b5f0e9809397d3a6c0d98eff180c2d16cfd, deployment origin b85afc67,
Expert origin f7c21cc2 and accepted application 3af7dd13 remain distinct. The
prepared public source retains frozen runtime/authority implementations exactly;
it does not impersonate 90600b5 or become a valid destination selector by upload.
A separate reviewed successor revision is required for main in the destination.
No new registry/governance/approval framework is introduced.

## Offline-known versus actual observations

Known expectations: destination repository/Owner IDs supplied in the request,
main/public, frozen CI/runtime identities, Corpus digest/upstream pair, immutable
Parent/notice bytes, exact existing consumer names and existing source contracts.
Their destination applicability remains subject to live revalidation.

Unknown now: actual destination HEAD/content/rules, workflow IDs/revisions,
App/install owner/IDs, Environment/ruleset IDs, complete current bypass visibility,
approved immutable Release IDs/locators, new source revision, valid policy renewal,
Owner approval subjects/decisions and hosted evidence. Templates contain no
invented substitutes. authority_inputs.py exports actual inspected identifiers
and marks every approval/governance/renewal/hosted field unset. A setup snapshot
is not an existing CI Owner-attested governance observation.

The identity map in evidence/authority-map.json lists actual source consumers.
Review these as a coherent successor:

1. g2deploy/selector.py and cli.py personal repository name/ID restrictions.
2. scripts/parent_authority_writer_gate.py and verify_ci_v2_writer_credentials.py
   fixed Owner/App/install/Environment/ruleset IDs, protected revision/default
   branch, API allowlists and exact observations.
3. scripts/runtime_ruleset_observation.py fixed repository/Owner/App constants,
   row validation and live bypass checks. It is an importable existing verifier,
   not a CLI that generates a new Owner declaration; do not invent a command or
   replace its checks with a provisioning-tool assertion.
4. Workflows' repository/actor/branch guards, App IDs, exact checkout and source
   contracts; required main CODEOWNERS ownership. The candidate proposes
   `* @Xiangyu-Hu`; reconcile existing destination content before import.
5. Existing config policy/registry/storage/quality/runtime component and observation
   pins, source/workflow contract digests, initial Parent root/ref/genesis and
   immutable source/license mapping. Preserve Corpus/upstream identity separately.

Do not global-replace old IDs/hashes. The student can prepare the successor
implementation/configuration diff from these real inputs; the professor reviews
one consolidated exact packet and does not manually edit implementation files.
The packet must pass the existing successor CI schema/source/runtime/approval
verifiers before its authority-bound Variables are configured. build_intent.py's
review marker and setup plan are not cryptographic/genuine Owner approval records;
the existing independent CI checks continue to enforce actual authority.

## Precise prepared protection profile

- ci-v2-audit-writer: required reviewer exactly the actual Owner user ID;
  prevent_self_review=false, no wait timer, main branch only, administrator bypass
  must be observed true for exceptional administrative recovery. Original gate permits Owner self-review for this exact
  Owner-controlled sequence; do not change it as a convenience/security redesign.
- ci-v2-automatic-writer: exactly branch_policy, no per-update reviewer/wait rule,
  main only, bypass observed true. Per-update reviewer addition would conflict
  with the existing automatic policy, not improve compatibility.
- Audit-history Ruleset: active branch target refs/heads/ci-v2-authority-audit/*,
  no bypass actors; deletion/non_fast_forward/required_linear_history rules.
- Audit-writer Ruleset: same target, exactly the approved App as Integration
  bypass always; creation/update restrictions, update_allows_fetch_and_merge=false.
- Source Ruleset: active main protection with no bypass, deletion/non_fast_forward,
  PR approval >=1, CODEOWNERS review, stale-review dismissal and thread resolution.
  Existing stronger rules remain unchanged; conflicts require review, never deletion.

These are the existing mechanism's required shapes adapted to a reviewed main
successor, not new authority. Actual server-returned defaults/IDs must be
re-inspected and validated; mocked API shape tests are not hosted proof.

## Expiry and dependency order

The original automatic policy expires 2026-12-09. The credential observation has
its own shorter historical window and must not be reused as current evidence.
Use src/automatic_lifecycle_policy.validate/load and the existing bounded Owner
observation validators for a separately reviewed renewal tied to the actual
successor. Do not automatically extend expires_at, pin old observations as new,
set controlled overrides or change system time.

Order: exact destination inspection -> reviewed supported configuration -> actual
IDs -> genuine source/governance/asset observations -> coherent successor source
and contract hashes -> existing independently reviewed policy/Owner subjects ->
exact JSON/file pins -> Variables -> real credential/hosted verification. The
mutual source/hash/approval dependencies require this staged packet; a preparatory
placeholder cannot truthfully be called executable authority. If these stages
cannot complete during the consolidated setup session, obtain the remaining
exact Owner approval later. Keep four automation switches false throughout.

## Existing contract builder execution

`destination-bindings.template.json` separates known frozen identities from null
actual destination/source/approval fields. It is not a loadable CI policy.
`contract_fingerprints.py --checkout /reviewed/exact-ci --expected-revision REVIEWED_CI_SHA --output /private/contract-inputs.json`
requires a clean exact Git execution checkout, then calls the existing genuine
continuous contract, profile-3 automatic/native contract and hosted Parent
transition builders plus their original canonical digest function. It writes
source evidence only, with no approval or renewal. This was executed locally on
the genuine frozen 90600b5 checkout; frozen-contract-inputs.json retains that
baseline derivation. Re-execute on the independently reviewed successor only
after its true source revision exists, not by relabeling the integrated app.
