# Repository provisioning preparation

The initial preparation baseline used synthetic APIs and a public App identity
check. Later authorized installation authentication and destination read-only
inspection are recorded separately in private evidence, not published here.
Apply, source push and hosted acceptance remain unexecuted. Do not run remote
modes without the appropriate authorization. Preparation also consults official
GitHub documentation and authentic local artifacts.

For the later final-main preparation, see BRANCH_CUTOVER.md,
FINAL_MAIN_AUTHORITY_PREPARATION.md and PROFESSOR_SESSION.md. The documents and
preparation/ templates are not executable authority; no temporary full authority
binding is prepared for next-integration. Setup authentication now distinguishes
registration, installation grant, requested token and per-operation permissions.

For the current isolated-branch strategy, start with ISOLATED_BRANCH_MIGRATION.md
and KNOWN_AUDIT_FINDINGS.md. Historical workflows must remain inert references;
the current main-bound configuration tool is not a next-integration Writer plan.

Start with PROFESSOR.md, AUTHORIZATION.md, PERMISSIONS.md and AUTHORITY.md.
For the later permanent Writer, WRITER_PROFESSOR.md gives the no-terminal/no-PAT
browser checklist. WRITER_APP.md compares Manifest with manual registration and
separates supported ID APIs from the not-yet-deployed destination collector.
PUBLICATION.md records the user's publication confirmation. CHUNKER_LICENSE.md
records the focused exact-source/license review. MIGRATION.md provides the later
source/asset/hosted sequence. Existing local acceptance remains core/runtime/
functional NVIDIA PASS and citations PARTIAL (4/6); no new model request is needed.

## Supported operations

Run from the repository root with Python 3.12+, OpenSSL and gh.
No Python third-party dependency is needed by this configuration tool. Temporary Setup App authentication is the preferred initial path (SETUP_APP.md);
professor-local gh/PAT remains a fallback. Neither path reads existing Secret values. Output files should remain in
a private working directory, not in public source. Their default mode is 0600.

1. `python3 integration/migration/provision.py inspect --output /private/inspect.json`
   performs GET only and records repository/Owner/default branch/visibility,
   HEAD/root contents, required Variable hashes, Secret names/update metadata,
   Environments, branch policies, all visible Rulesets and effective main rules,
   Actions policy/default token settings, Release IDs/assets and App visibility.
   Pagination is bounded and explicit. 403/404/incomplete observations are errors,
   never fabricated absent configuration. A PAT cannot observe App-JWT-only
   installation metadata; optional App observation is explicitly separate.
2. `... provision.py plan --observation /private/inspect.json --intent integration/migration/intent.example.json --output /private/plan.json`
   performs no network access or writes. It generates machine JSON and human
   Markdown, binding identity, HEAD and relevant observed configuration. Required
   values, changes, permissions, conflicts and Owner actions are reviewable;
   existing Variable values are represented by hashes and no Secret values appear.
3. `... provision.py apply --plan /private/plan.json --approve-plan EXACT_SHA256 --authorize 'CONFIGURE Xiangyu-Hu/SPHinXsistant' --journal /private/journal.jsonl --output /private/result.json`
   re-inspects before each operation, refuses stale/expired/tampered/conflicting
   plans, applies only reviewed supported changes and verifies them. Repeating an
   unchanged plan is idempotent, including a partially created Environment.
   Unknown concurrent edits require a new inspection/plan, not an overwrite.
4. `... provision.py verify --plan /private/plan.json --output /private/verify.json`
   is read-only. It checks exact desired values/hashes/policies/IDs and reports
   remaining manual/unverified states. PASS is configuration-only. Secret name
   existence does not prove its key works; the original real writer credential
   workflow and genuine existing approvals remain required.

All plans expire after two hours. Re-review a fresh plan after expiry. Initial
switches are always false; this tool has no enable mode, source/Release upload,
workflow dispatch, repository-resource delete, App installation or global Actions
write capability. The separate uninstall-setup command removes only the verified
temporary Setup App installation after an exact explicit confirmation.
It preserves unrelated resources and refuses conflicting existing protections.
Default read workflow-token permissions are not automatically raised.

### Secure writer App observation and Secret creation

Only when an approved professor-controlled App exists, keep its existing key on
the professor's machine. Open its private file descriptor in that shell:

```bash
exec 3< /private/existing-writer-app-key.pem
export SPHINX_WRITER_KEY_FD=3
# Add these flags to inspect/apply/verify (use the actual reviewed App ID):
# --writer-app-id ACTUAL_APP_ID --writer-key-fd 3
```

The optional observer signs a five-minute App JWT using openssl and an inherited
pipe, calls GET /app and GET /repos/.../installation only, and discards signing
material. It issues no installation token and makes no remote mutation. It
verifies the actual App owner, target account, App/install IDs, suspension and
minimal contents:write/metadata:read permissions. A normal PAT observation cannot
replace this. Keys over the bounded 4096-byte signing input limit are explicitly
rejected; use a compatible existing key or a separately reviewed existing tool,
not an unbounded credential file fallback.

For a new required writer Secret, Apply passes the existing key to gh secret set
via stdin; gh performs client-side encryption. No plaintext/encrypted value is
written to plans, journals or evidence. Existing Secret values are never read,
backed up or silently rotated. If an existing name contains an incompatible key,
use a separately reviewed Owner-local rotation through gh stdin, then rerun the
existing credential verification workflow. Do not assume the name proves validity.
Close FD 3 and unset its environment selector after setup.

### Authority-bound values

The example intent safely configures only four false switches. Actual writer
configuration uses `configure_writer=true`, observed App/install IDs and an
Owner-control confirmation. The professor's App observation must match; missing
IDs are never invented. Environments/rulesets allocate actual IDs on Apply and
are exported in verification, not predicted in a template.

`build_intent.py --packet /private/reviewed-packet.json --output /private/intent.json`
automates the existing deployment JSON/file byte hashes, with an exact reviewed
successor-source/authority packet reference. A packet maps each selected existing
DEPLOYMENT prefix to its original reviewed JSON file; lifecycle_policy carries
source_file and tracked_path. Its observation names the genuine inspect JSON.
No independently reviewed marker is itself an existing CI approval; existing
complete source/policy/runtime validators and Owner approval remain mandatory.

`authority_inputs.py --observation /private/verified-inspect.json --intent /private/intent.json --output /private/successor-inputs.json`
collects actual bindings while leaving source/approval/renewal/hosted inputs unset.
The destination-bindings template and existing-builder contract_fingerprints.py
provide a concrete field map and original canonical contract derivation; see
AUTHORITY.md.
It neither renews the old 2026-12-09 policy nor writes fabricated observations.

## Conflict and partial-failure recovery

GitHub configuration is not an atomic transaction and its APIs provide no
repository-wide compare-and-swap. The tool revalidates immediately before/after
individual operations, but cannot promise to prevent every race between them.
Failures/interruption yield a private per-operation journal, not a claim of
rollback. Inspect actual state; reconcile it against the exact reviewed plan.
Completed desired effects are recognized without repeat writes. Administrator
bypass true on both Environments is accepted for exceptional administrative
recovery. Retain it and verify actual readback; no Owner UI save is required.

Do not delete newly created protected resources automatically. Do not restore an
old value over someone else's later change or export Secret values as a backup.
For an unrelated/conflicting edit, obtain a new observation and exact-plan review.
If an API write timed out, do not assume it failed; inspect before retrying.
Journals contain operation IDs/results and sanitized failure classes only.
Installation/policy/credential failures are genuine blockers until observed and
resolved under existing authority; no self-attestation shortcut is provided.

## Local verification

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s integration/migration/tests -v`
uses a controlled in-memory API. It tests behavior and safety properties, not
actual destination permissions, GitHub payload acceptance, real key validity or
hosted CI readiness. No remote test repository/App is created. Original app,
retrieval and NVIDIA campaigns are not repeated.

## Reproducible source preparation

From the accepted local workspace, run `license_review.py` against the exact
independent chunker/wheels and immutable baseline companions, then
`python3 integration/migration/prepare_public_source.py --isolate-workflows --output integration/runtime/public-delivery-NEW`.
Use a new output directory; the script refuses to overwrite an existing candidate.
The build produces a source-only tar, an exact per-file inventory with exclusion
reasons and notice/companion hashes. It reads no credential files or raw sessions.
The original frozen benchmark and Parent remain unchanged outside public source;
the Parent's private-path finding is not solved by editing or repacking it.
Authoring/export helpers are local preparation tools, not runtime dependencies
of the public application. All actual public output is confined to the final
workspace and must be reviewed against the inventory before later source import.

## Temporary Setup App authentication

App 5923576 is distinct from the permanent CI Writer. See SETUP_APP.md for the
verified installation link, complete grant checks, scoped token renewal/disposal
and explicit cleanup. The professor initially authorizes in the GitHub browser
only; no PAT, token generation or terminal command is required. Installation is
not approval of a configuration plan, source migration or CI execution.

- `app-check --setup-key-path /private/setup.pem --output /private/app.json`
  contacts GET /app and an unauthenticated GET /apps/{verified_slug} only. It does
  not discover an installation, mint installation credentials or access a repo.
- After separately authorized installation use, add `--setup-key-path
  /private/setup.pem --authorize-installation 'USE SETUP INSTALLATION
  Xiangyu-Hu/SPHinXsistant'` to Inspect/Apply/Verify. The confirmation is one
  continuous argument; SETUP_APP.md contains copyable commands. Alternatively
  use an inherited `--setup-key-fd 3` (0600 regular file or private pipe).
- Plan remains offline and accepts the resulting verified installation snapshot.
  Apply/Verify pin its installation ID and revalidate actual state, identity,
  full grant, expiry and suspension. Existing exact-plan confirmation, two-hour
  expiry, conflicts, safe defaults, partial journals and Owner approvals remain.
- Installation tokens cannot GET /user. The snapshot records the actual Setup
  installation principal instead of claiming that the student/App is the Owner.
  A separate Writer JWT observer is still required when configuring the Writer.

The initial preparation recorded 70 passing local tests (38 existing plus 32
authentication tests); Stage 2A does not rerun that campaign. The published
evidence/setup-app-identity.json and evidence/setup-auth-verification.json describe
that historical baseline, not live destination state. Later installation
credential checks are private. Configuration Apply, uninstall, Writer creation
and hosted acceptance remain unexecuted. No NVIDIA requests were repeated.
