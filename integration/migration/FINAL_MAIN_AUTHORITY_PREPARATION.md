# Final main-bound CI Authority preparation

PREPARATION ONLY. This document and preparation/final-main-inputs.json grant no
execution authority and are not loadable CI policies or provisioning intents.
Final production branch is main. No temporary full next-integration authority is
constructed. Core application, frozen CI source and historical approvals remain
unchanged. The preparation checkpoint is distinct from both the frozen CI and
the already imported application commit.

## Known inputs and dependencies

| Domain | Existing consumers inspected | Destination successor work and gate |
| --- | --- | --- |
| Repo/Owner/main | g2deploy/selector.py, g2deploy/cli.py; scripts/parent_authority_writer_gate.py; scripts/runtime_ruleset_observation.py | Bind Xiangyu-Hu/SPHinXsistant / 1375879845 / Owner 37415154, refs/heads/main and actual default main after cutover; no relaxed personal-repository check |
| CI execution identity | src/ci_v2_research.py; src/upstream_provenance.py; src/genuine_continuous_execution.py | Preserve frozen origin 90600b5f0e9809397d3a6c0d98eff180c2d16cfd; create/review a distinct exact clean successor execution revision; app commit d2b8a02353f52365264e8906daad1b9f2951973b is not that CI revision |
| Workflows | all ten historical .github/workflows files; scripts/verify_ci_v2_writer_credentials.py | Keep references inert. Review exact destination guards, Owner actor, main/default, workflow IDs/path/ref/SHA, checkout/action pins, first-attempt context and pre-secret gates together. Recompute contracts after approved workflow/source changes |
| Runtime/contracts | configs/ci_v2_runtime_lock.json; src/native_runtime_contract.py; src/automatic_lifecycle_policy.py; src/genuine_continuous_execution.py; src/hosted_parent_authority_transition.py | Retain CPython 3.12.3/aarch64, PYTHONHASHSEED=0, pinned parser/benchmark/component inputs. Derive successor continuous/native-v3/Parent-transition contracts with existing builders in an exact clean checkout; no frozen digest relabeling |
| Trusted Parent/root | src/trusted_snapshot.py; src/trusted_parent_selection.py; configs/ci_v2_schema2_trusted_baselines.json; src/derived_parent_registry.py | Preserve root identity, exact raw/canonical registry/reference hashes, parent rows, transport/checksum/notices and upstream pair. Actual destination or approved private companion storage identities remain unset |
| Public/private boundary | src/trusted_snapshot.py repository_identity and release-host allowlists; src/hosted_parent_authority_transition.py | The explicit public-research exception names the old repo; the public destination is not automatically eligible. Review a narrowly destination-bound successor and secure private Parent access with equivalent guards. Do not simply accept any public repository, remove private/host checks or publish the private original Parent |
| Corpus locators | src/trusted_snapshot.py; src/github_artifact_delivery.py; src/parent_authority_github_transport.py; src/candidate_release_archive.py; src/hosted_verification_archive.py | New immutable repo/release/tag/asset IDs, size, digest, permissions and license notices require actual observation. Old student-repository locators are historical provenance, not new authority. Minimal Writer installed only on destination cannot be assumed to read another private repo |
| Permanent Writer | scripts/verify_ci_v2_writer_credentials.py; scripts/parent_authority_writer_gate.py; scripts/parent_authority_writer_bootstrap.py | Actual private professor-owned App/slug/install IDs, exact two permissions, account/owner, one-repo full grant, usable scoped issuance and revocation; IDs remain null until observed |
| Protected resources | provision.py desired(); scripts/runtime_ruleset_observation.py; scripts/parent_authority_writer_gate.py | Actual Environment/ruleset IDs and complete bypass visibility; preserve reviewed shapes below. No fabricated IDs or normalization of invisible bypass fields |
| Governance | src/owner_managed_governance.py; scripts/runtime_ruleset_observation.py; credential verifier observation validator | Genuine Owner-admin observations, actual reviewer/bypass/source subjects, live projections, current validity and reviewed ancestry. Setup inspection is not an Owner declaration |
| Approvals/deployments | src/owner_manual_baseline_approval.py; src/hosted_registration.py; src/hosted_parent_authority_transition.py; build_intent.py | Bind exact new source/contracts/registry/reference/operation subjects and genuine Owner decisions; rebuild byte-exact deployment JSON/SHA-256 pairs, not global text substitutions |

The generated preparation/main-consumer-inventory.json records actual source
paths/hashes/line matches and declared contract file lists, without importing or
changing frozen source. Its historical hashes identify reviewed inputs, not
successful successor execution. Public source has no new scientific acceptance;
functional NVIDIA PASS and citations PARTIAL 4/6 remain unchanged.

## Configuration prepared offline now

- Fixed final repository/Owner/main expectations and the exact cutover subject.
- Minimal Writer registration/selected-repository installation settings.
- Environment and ruleset policy templates, with actual resource IDs null.
- Corpus/upstream/Parent/rows/notices digests; runtime and contract-builder map.
- Required deployment-pair names and dependency order; genuine approval/hosted
  fields explicitly null, execution authorization NOT_GRANTED.
- Source-consumer inventory, staged professor checklist and policy renewal steps.

Current remote main is still legacy until actual cutover. App registration upgrade
and installation approval are separate facts. New local auth code is not present
in the existing 346-file remote source candidate: refreshing/reviewing its export
and an authorized later source change are separate future tasks. Do not overwrite
the accepted candidate/archive or silently claim it already contains this work.

## Gates for inputs that cannot exist yet

| Gate | Inputs that become possible | Still not granted |
| --- | --- | --- |
| Actual Setup installation upgrade | Live Contents write grant; separately authorized rename capability | Cutover execution from approval alone |
| Successful branch cutover | Real main/default HEAD, retained legacy/docker refs, final workflow bootstrap branch context | CI source successor, Writer identity, Owner decisions |
| Professor Writer registration/install | Public App ID seed, actual ownership confirmation, selected-repo installation | Private key access by student, automatically trusted install ID |
| Reviewed protected configuration | Actual Environment/ruleset IDs and bypass observations; source protection | Runtime authority or permission to enable automation |
| Reviewed exact successor source | True CI revision, main workflow path/ref/ID/revision, source/runtime/quality contract digests | Genuine policy approval or hosted acceptance |
| Genuine Owner review | Bound observation/approval subjects and renewed validity windows | Hosted success from saved observations |
| Genuine hosted execution | Verified context, App/installation/full-scope/credentials, scientific/runtime/quality and lifecycle evidence | Blanket permission for all future modes; enable each route only under its genuine authorization |

No final authority JSON is generated from nulls. Old source/Owner approvals or
credential observations cannot be reused under destination identities.

## Exact existing protection profiles

- ci-v2-audit-writer: Owner user reviewer 37415154, prevent_self_review=false,
  wait_timer=0, custom branch policy exactly main, can_admins_bypass=true.
  The existing Owner-only mechanism permits this exact Owner sequence; do not
  substitute a new self-review rule that breaks its semantics.
- ci-v2-automatic-writer: branch_policy only, no per-update reviewer/wait rule,
  custom main only, can_admins_bypass=true. No key use without the other existing
  producer/source/authority guards. Both bypass settings require actual reads;
  the accepted true setting is retained for exceptional administrative recovery. No UI save is required.
- History ruleset: active branch target refs/heads/ci-v2-authority-audit/*,
  no bypass, deletion/non_fast_forward/required_linear_history.
- Writer ruleset: same audit target, creation/update restrictions,
  update_allows_fetch_and_merge=false, exactly the actual Writer Integration
  bypass always. Actor ID null until observed. Never give Writer main bypass.
- Source ruleset: active main target, no bypass, deletion/non_fast_forward,
  PR approval >=1, CODEOWNERS review, dismiss stale reviews and resolve threads.
  Preserve existing stronger controls; resolve conflicts without deletion.

CODEOWNERS must name the professor for reviewed authority source. Required-check
policies must avoid deadlock before trusted workflows exist. Existing source
review/approval cannot be replaced by a preparatory review-marker string.

## Credential/ID verification without an unprotected bootstrap

The frozen credential verifier and workflow are inspected, not executed. They
pin historical App 5855475, Installation 184185108, Owner 239840087, old repository,
branch, Environment/ruleset IDs, slug, API paths and observation SHA. A coherent
reviewed successor must bind all of them together; do not run frozen originals
with the professor's Secret or merely replace two IDs.

Before any key access, the existing mechanism checks Owner-dispatched first
attempt, github-hosted runner, exact repository/ID, protected main HEAD,
GITHUB_SHA=GITHUB_WORKFLOW_SHA, exact workflow ref, live run actor and triggering
actor, Environment ID/reviewer/accepted-admin-bypass/main policy and genuine bounded
Owner ruleset observation. Retain these gates in the successor. Check out the
exact protected revision, persist-credentials=false, existing isolated Python
flags and immutable action pins. The key is supplied only to the post-preflight
verification step. Do not add an unprotected discovery workflow.

One public App ID seed is required for JWT issuer. A later separately reviewed
bounded discovery stage behind those same pre-secret protections can GET /app
and the fixed repository installation with Writer JWT, verify professor ownership,
exact Contents write/Metadata read, no Setup App identity, active selected scope,
then cross-check GET /app/installations/{actual_id}. It can observe the complete
single-repo grant with the existing read-only audit credential and verify an
explicit repository-scoped Writer token, revoking both. It must emit sanitized
IDs only, without repository-data writes or authority claims. This safe successor
collector is NOT IMPLEMENTED/DEPLOYED in this preparation; final pinned credential
verification follows actual ID observation. A professor-shared installation URL/ID
can be an unverified hint, not a substitute for the live checks. No professor key
is requested by the student and no persistent authentication service is introduced.

The existing verifier labels write permission ISSUANCE_VERIFIED_NO_DATA_WRITE_TEST;
retain that distinction. Secret-name existence is not credential validation, and
credential verification does not authorize registry/lifecycle writes.

## Contract and deployment dependency sequence

1. Complete authorized cutover and inspect actual destination; obtain actual Writer
   seed and later supported protected resource IDs with separately reviewed plans.
2. Review a coherent destination successor source diff, including all historical
   identity restrictions and unsafe premature workflow paths. Frozen originals
   stay unchanged. Commit exact successor source, inspect its actual workflow ID,
   source revision and ancestry. Avoid embedding a self-referential commit hash
   in the same source commit; use the existing staged deployment/subject packet.
3. In the exact clean reviewed execution checkout run the existing
   contract_fingerprints.py with its real expected revision. It invokes genuine
   continuous contract, automatic/native profile 3 and hosted Parent transition
   builders plus original canonical digests. Components include construction,
   retrieval, benchmark, evaluation, admission and lifecycle. Do not run it on the
   inert public bundle and remove missing workflow/benchmark checks to make it pass.
4. Bind actual immutable Parent/Corpus/rows/notices locators and complete licenses;
   retain the private original Parent, private benchmark/CI companion and exact
   runtime. Resolve private/public access boundaries before hosted use.
5. Produce real Owner governance and approval subjects for the exact source,
   contracts, registry/reference, operation, target and policy validity. The existing
   credential observation has a <=6-hour window and reviewed-ancestor requirement;
   runtime/automatic observations use their own validators. Do not synthesize them.
6. Serialize separately reviewed JSON and file bytes with build_intent.py and a
   private packet, producing existing pairs:
   CONTINUOUS_BUILD_DEPLOYMENT_JSON/_SHA256,
   OWNER_REGISTRATION_DEPLOYMENT_JSON/_SHA256,
   HISTORICAL_ARCHIVE_DEPLOYMENT_JSON/_SHA256,
   PARENT_AUTHORITY_TRANSITION_DEPLOYMENT_JSON/_SHA256;
   and AUTOMATIC_LIFECYCLE_POLICY_PATH/_SHA256. The build helper preserves input
   byte hashes; its INDEPENDENTLY_REVIEWED marker is not Owner authorization.
7. Inspect/review a fresh bounded exact configuration plan with real IDs and
   observations; Apply only after separate approval. Then perform protected hosted
   credential verification, actual CI/runtime/quality/Owner admission and full
   lifecycle acceptance. Four automation switches remain false throughout this
   preparation and until each genuine execution route is independently accepted.

## Existing policy renewal, no artificial extension

Current policy expiry is 2026-12-09T00:00:00Z. Do not edit that frozen policy,
change the clock, set an override, reuse historical approvals or extend validity
from an inspection timestamp. Prepare a successor policy with exact final-main
repository/Owner, real source/contracts, root registry/ref/genesis, Writer and
protected resource IDs, governance digest and bounded scope. Owner explicitly
reviews new valid_from/expires_at and all affected subjects. Re-run the original
continuous/automatic policy and observation validators using actual current time;
recompute raw/canonical hashes and deployment pairs; obtain genuine new approvals
and hosted evidence. Leave renewal fields null until these steps are completed.

Writer private visibility additionally needs the professor's actual settings
confirmation (Only on this account); no ambiguous 404 is evidence of privacy.
The actual owner, privacy and selected-installation confirmations remain unset
in the preparation packet until observed. The cutover subject is also available
as preparation/cutover-review.json, explicitly NOT_GRANTED and outside all live
policy/configuration schemas.
