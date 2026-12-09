# Final Integration B migration handoff

Historical pre-migration plan retained below. Completed operations and superseded
observations are not instructions to repeat work. Current authoritative status and
remaining steps: INITIALIZATION_REVIEW.md and initialization/SUPERVISOR_REVIEW.md.
The active proposal removes local Owner CLI/annual expiry requirements, uses
actual Setup configuration snapshots plus protected Owner review/web verification,
and preserves all completed provisioning/cutover/Root publication.

Status: local implementation accepted subject to the final validation records;
production migration is NOT authorized by this file. Strict first, Lite fallback.
The containing application commit and the separate Strict commit are recorded in
the delivery-level FINAL_REPORT.md and source inventories. Never push either
development repository's complete history into the public destination.

## Implemented source

The 13 accepted Q8 product files and configurable Selector timeout are integrated.
New delivery changes clean up cancellation markers (missing/retired IDs reject
late callbacks), support an explicitly selected separate submission checkout,
and add Controller `recover` plus a foreground saved-spec supervisor. Recovery
does not call Selector, renew a policy, change a Parent or authorize new corpus
bytes. Interrupted/uncertain transactions still require reconciliation.

`SPHINX_FEEDBACK_ROOT` optionally selects an absolute, non-symlink persistent
ordinary-feedback directory. It is captured when the app is built and in its
launch specification. Production origin isolation, feedback schemas and Expert
approval rules remain intact. Synthetic demonstration mode retains its isolated
demonstration storage. `SPHINX_SUBMISSION_CHECKOUT` selects a different authorized
Git checkout. Only explicit Submit copies one validated ordinary session; dry
run copies nothing, conflicting destination bytes are rejected, and no credentials
are embedded. Submission failure does not prevent answering or local feedback.
Do not configure the submission checkout to contain or overlap application code.

Local export remains available, independently of Git:

```bash
python -B scripts/export_user_testing_session_md.py --user-testing-root /absolute/feedback --all-sessions
python -B scripts/aggregate_user_testing_feedback.py --user-testing-root /absolute/feedback --only-unreviewed
```

Expert defaults to disabled. Do not provision synthetic QA as approved knowledge.
The old root config/example and historical migration documents retain their
original meaning; use `config.template.json` here for production preparation.

## Destination inputs and existing resources

`destination-manifest.json` is a preparation inventory, NOT a valid deployment or
an Owner decision. Nulls must remain unresolved until actually observed. The
Strict source's tracked `configs/production_resources.json` rejects execution
until actual resource IDs and explicit approval are supplied. Completing that
file is a reviewed configuration-source change before final contracts/Genesis.

Destination: Xiangyu-Hu/SPHinXsistant, repository 1375879845, Owner 37415154.
Fresh read-only observations are retained outside this source tree. Main remains
577d76a481222bac483e935ad2c9d0b1446daaa1; next-integration remains
d2b8a02353f52365264e8906daad1b9f2951973b. The four existing switches are false.
No environments, rulesets, workflows, repository Secret names or Releases were
returned. Actions policy reads returned 403; do not infer their settings.

Reuse Setup App 5923576 / installation 185841688: Contents write is now granted.
Production Writer 6026750 / installation 188308400 has Contents write and Metadata
read. Its registration owner is the student account 239840087, while its
installation account is the supervisor. The supervisor must accept that trust
arrangement or resolve ownership before activation. Complete selected-repository
membership and scoped token issuance/revocation are still future gated checks.

## Root transport: reuse, do not reconstruct or relabel

The existing qualified Root is
sha256-9519233d556d62ae8660d340a8f9792d3058c44ec6d975864f3b1a1619e23767,
11,637 records, corpus SHA-256
280c1577e2821584e72219324513a7e290b53b0022f913f71545a3d40d45fe83.
The original transport, evaluated rows, notices, P4.1 qualification and frozen
runtime passed offline inspection under the destination source. The original
locator context was used ONLY to inspect the original reference. This does not
establish that a destination workflow can retrieve it.

Required original assets (preserve exact bytes):

| Asset | Bytes | SHA-256 |
|---|---:|---|
| official-research-parent-9519233d.tar.gz | 30846205 | eccea7dbf5d51f4eff97c45e8fbe781a54ae7c4b6e582999e1a81c4c3a6e9b5c |
| official-parent-r2-results.json | 6650350 | eecd520a498e95299ce9a8287bbfc83afa1a2829331ec690eccd559ebfcea6c3 |
| official-parent-9519233d-license-notices-companion.proposed.zip | 13738 | d05bb4049c5baa7aab766478b4efd9c967319eeb599397ff5e45defbcf73cfdd |

The original source is Release 450526546 in the old test repository, assets
764908384/764908636/764908713. Root package metadata contains recorded internal
paths; mandatory notices and third-party/source rights must remain together.
The frozen benchmark and detailed research rows are separate scientific inputs;
do not include restricted inputs in a public import without specific approval.

The current authenticated locator enforces same workflow repository. An approved
same-destination immutable Release route is the supported path if public exposure
is approved. A private companion in a different repository is NOT supported by
that gate today. A fully private destination using the same-repository mechanism
would preserve the existing transport model but needs a separately approved
repository/visibility decision. Otherwise a narrowly scoped private companion
adapter needs separate approval; none is implemented here. No public asset route
or blanket private-artifact publication permission is assumed.

Do not register the December 5 automatic v5 package or a Lite package as a
schema-2 Root. Do not import/reset the old derived G1 Registry. The qualified
Root is reusable without a full corpus rebuild once its transport is authorized.

## Executable migration order after authorization

1. Recheck destination refs against the values above. Inspect legacy server
   auto-follow/default-branch/deployment hooks read-only. Preserve existing legacy
   main/docker-release and their service before any cutover.
2. Review the clean source-only import candidate and exact file/hash inventory.
   It combines the selected application with repaired Strict operational source,
   retaining Q8 overrides for shared answering/logging files. Exclude source Git
   history, private evidence, sessions, environments, Root transport and restricted
   scientific inputs. Hydrate any required private runtime input using a separately
   approved pinned companion; do not weaken source/runtime hash checks.
3. With source-write approval, normally push only the reviewed new source commit
   to next-integration (expected old head d2b8a...). No force, unrelated refs or
   automatic merge. The default/main cutover requires separate supervisor approval
   after the legacy auto-follow inspection. Keep every automation switch false.
4. Supervisor accepts Writer ownership, approved asset exposure and policy scope.
   Reuse existing provisioning Inspect/Plan/Apply/Verify with a fresh exact plan;
   provision the specified environments, audit/source rules and actual IDs.
   Retain administrator bypass true on both Environments for exceptional recovery;
   no UI save is required. Preserve reviewer/branch policies and the existing
   approved repository Secret CI_V2_AUDIT_APP_PRIVATE_KEY. Never use Setup as the permanent Writer or expose its key.
5. Observe actual workflow IDs, protected merge/revision, asset identities and
   scoped Writer capability. Complete production_resources.json from observations.
   Review/commit the destination Root reference/registry and Owner observations.
   Runtime policy, source scope, construction scope and lifecycle validity must
   agree. Use an explicitly approved bounded validity interval, not a time override.
6. In the exact final execution checkout run the EXISTING builder:

   ```bash
   PYTHONHASHSEED=0 python -B integration/migration/contract_fingerprints.py \
     --checkout /absolute/final-ci --expected-revision ACTUAL_PROTECTED_SHA \
     --output /private/review/actual-contracts.json
   ```

   Local freeze hashes are source evidence only. Recompute after observed
   configuration-source completion and the actual protected merge. Do not pretend
   that a local development commit or the old deployed bec15b8... is the merge.
7. Prepare a NEW destination root registry and parentless Genesis with the
   existing `derived_parent_registry.genesis(root_registry, policy)` and canonical
   `serialize()`. Review exact Git tree/blob bytes and the policy scope; Genesis
   excludes its own SHA when deriving scope, as in the existing mechanism.
   Under the approved Writer, the exact data operations are POST
   `/repos/Xiangyu-Hu/SPHinXsistant/git/trees` (registry.json and lineage.json),
   POST `/git/commits` (that tree, parents=[]), then POST `/git/refs` for the fresh
   reviewed derived ref. Read back tree/blobs/commit/ref and verify generation 0.
   A separate initial R4/manual Audit Genesis is not required for the selected
   native route. automatic_writer.protocol initializes its own transaction Audit
   when an actual admitted Candidate requires one. Use the existing manual
   bootstrap only for a separately authorized real manual transaction; never
   copy an old completed transaction or audit head.
   Actual new SHAs and API bodies remain unresolved until their reviewed inputs
   exist; no executable activation packet is invented from nulls.
8. Re-serialize the approved lifecycle policy with actual Genesis, exact raw and
   canonical hashes, Root and six component pins. Assemble deployment JSON/pin
   pairs using existing build_intent.py and a separately reviewed private packet.
   Bind the true final source/workflow/Owner subjects; use protected merge/readback
   checks. Required initial pairs are CONTINUOUS_BUILD_DEPLOYMENT_JSON/_SHA256
   and AUTOMATIC_LIFECYCLE_POLICY_PATH/_SHA256. Provision manual registration or
   Parent-transition pairs only if that actual route is used.
9. After separate execution approval, apply/read back the exact packet. Enable
   construction, publication and automatic lifecycle only after complete
   compatibility verification. The local successor retains the cron but gates
   EVERY job against destination identity and disabled-by-default switches;
   unrelated historical jobs remain explicitly false. No schedule/dispatch was
   enabled or run in Final Integration B.
10. Deploy and verify the service using SERVER.md. Observe a genuine scheduled
    execution, publication/Parent advancement where an update exists, subsequent
    reuse/NO_UPDATE, and application activation before claiming production
    maintenance acceptance. Use ACCEPTANCE_AND_FALLBACK.md for outcome criteria.

Steps 1-3 preparation and local packet assembly can proceed continuously. Remote
source/configuration/default-branch/asset writes need the user's authorization;
Writer trust, Secret entry, exact Owner approvals and administrative/protection
decisions need the supervisor. Real server deployment and future scheduled
execution remain distinct acceptance stages, not more architecture planning.
