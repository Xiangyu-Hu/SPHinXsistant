# Isolated delivery and controlled cutover

## Stage 2A boundary

This is preparation only. Do not apply configuration, push, create remote
branches, upload assets, dispatch workflows, install Apps or access servers.
The private review packet holds current destination observations, immutable
candidate hashes, exact proposed commit/parent/tree and the expiring foundation
plan. Do not publish that packet. No private destination observations are copied
into this source tree.

## Source and history

Keep the existing `main` ref and its legacy application unchanged. Create
`next-integration` as a new child of the freshly inspected `main` HEAD, with its
entire tree replaced by the reviewed source candidate. This is a normal new
commit: existing ancestry remains reachable, without a merge, force push or
history rewrite. Destination-only legacy files are excluded from the new tree.
Existing history may contain legacy data; source-only describes the new tree,
not deletion or sanitization of destination history.

Before a separately authorized push, recheck repository/owner IDs, main HEAD,
default branch, exact branch absence, tree/archive/inventory hashes and current
rulesets. Stop on drift. Use the already authorized student's source-write
identity with repository Contents write; the temporary Setup App has Contents
read only and must never be used for a source push. Do not add permissions or
request a PAT. Check the actual student identity and effective push permission
read-only before the first push. GitHub rejects workflow-file updates without
appropriate workflow authority; this candidate contains no active workflows.
Create only the reviewed branch ref. An existing branch is a conflict, not
permission to update it. Do not merge to main or open an executable CI bootstrap.

After a separately authorized push, verify the exact commit, parent and Git
tree; compare all paths and bytes with the local inventory, main's unchanged
HEAD and the absence of executable workflow files. On uncertainty, stop writes.
The legacy service is the fallback. Branch deletion, revert or replacement is a
separately authorized recovery action; never reset main or force-push. For a
source defect prefer a reviewed follow-up commit on the isolated branch.

## Workflow and authority migration

Historical `.github/workflows/*` files are inert references under
`integration/ci-reference/workflows/`, with original paths and SHA-256 provenance.
The working source originals and all frozen CI guards remain unchanged. Do not
copy these references back into executable paths. No automatic CI is enabled.

A future reviewed CI successor must cover all of the following together:

- Push: narrow explicit branch/path filters; no legacy main execution and no
  default permissive fallback. Protect untrusted PR and fork events; avoid
  `pull_request_target` execution of untrusted code. Separate read/build and
  privileged writer jobs, minimal tokens, immutable action/source pins.
- Manual dispatch: the workflow must exist on the default branch for the initial
  dispatch/bootstrap. Selecting an arbitrary branch does not satisfy authority
  bindings. Never add a hidden bootstrap workflow to legacy main.
- Schedule: only default-branch workflows run. Keep schedules absent/disabled
  until separate acceptance and authorization; gate every candidate/preflight
  path as well as publication and writers.
- Identity: repository ID, owner ID, actual default/execution branch, workflow
  path/ref/SHA, CI execution source revision, deployment/policy digests, Writer
  App and Installation IDs, approval actor and immutable evidence must agree.
  Historical personal-repository approvals, IDs and locators are not reusable
  destination authority. No string substitution or relaxed checks.
- Environments: exact reviewed execution-branch policies for
  `ci-v2-audit-writer` and `ci-v2-automatic-writer`, professor reviewer,
  the existing self-review profile and administrator bypass true for exceptional recovery. Do not rely
  on `main`-bound templates for `next-integration`; prepare a coherent successor
  later. Current Setup implementation and CI V2 contracts remain preserved.
- Rulesets: inspect existing rules first; require the reviewed checks and review
  policy for the intended refs, control writer bypass explicitly, protect legacy
  main and avoid required-check deadlocks while workflows are absent. No ruleset
  or protection is created during source import.
- Corpus/Releases: separate immutable destination release/tag namespaces and
  asset locators from legacy and personal repositories. Use reviewed asset IDs,
  sizes, hashes, rows and mandatory notices; no mutable latest alias or overwrite.
  Keep private Parent transport private and immutable. Upload is not authorized.

The four repository automation Variables stay false:
`CONTINUOUS_CONSTRUCTION_ENABLED`, `CONTINUOUS_PUBLICATION_ENABLED`,
`AUTOMATIC_LIFECYCLE_ENABLED`, `PARENT_AUTHORITY_WRITER_PREPARATION_ENABLED`.
If absent, the renewed plan proposes creating the literal `false` values;
absence is not reported as an already provisioned false value. Never reuse an
expired plan, bypass exact-plan review or infer CI authority from these switches.

## Legacy service and independent runtime

Do not access or change the server in Stage 2A. Before any later default-branch
change, obtain separately authorized read-only evidence of the existing
checkout's remote, branch, commit and dirty state; systemd/container commands,
working directory and restart policy; cron/timers/webhooks/Actions deployment
hooks, git pull/reset commands and their branch selection; source/symlink paths,
ports/reverse proxy routes; Corpus/config/environment locations and update
mechanisms. Inspect secret names/locations, never values. Determine whether it
follows a pinned commit, explicit main, remote HEAD or the repository default
branch. Until established, default-branch changes and service cutover are blocked.

Plan the new deployment under `/srv/sphinxsistant-next/` with a distinct checkout,
venv, service name, localhost port allocated after conflict inspection, logs,
state, session storage, Corpus store and private configuration. No shared writable
Corpus or session directory, no legacy service restart, and no proxy change
before independent health/acceptance and explicit cutover approval. Adjust the
generic config example to these isolated paths only at that deployment stage.
Use the accepted app lock; frozen CI requires Python 3.12.3/aarch64 and exact
parser locks. Provision the verified private Parent and benchmark/CI companions,
Corpus rows and mandatory notices separately; no credentials or raw sessions in
Git. Resolve the retained Gradio marker issue before production deployment under
separate authorization.

## Sequence and default-branch constraint

1. Separately authorize the exact isolated source import and verify the result.
2. Re-inspect and review a fresh unexpired foundation plan; separately authorize
   only four disabled Variables. No secrets, Environments or rulesets in it.
3. Professor creates/installs the minimal permanent Writer App; provide its public
   App ID. Keep the private key professor-controlled, following WRITER_PROFESSOR.md.
   No App creation or secret provisioning occurs in Stage 2A/2B source import.
4. Prepare and review a coherent destination CI/authority successor. The existing
   main-bound provisioner is not a ready-to-apply next-integration Writer plan.
   Renew policy and Owner approvals with actual destination evidence; never extend
   expiry or reuse historical approvals. Store the Writer key only when trusted
   approved workflows and protections are ready. No new persistent auth service.
5. Hosted canonical verification requires a compatible default-branch context.
   While legacy main remains default and lacks workflows, full manual/scheduled
   verification cannot be promised. After read-only legacy auto-follow checks,
   separately approve an administrative default switch to next-integration if
   needed for hosted bootstrap, with old main contents and the old service pinned
   and unchanged. All switches remain false and schedules remain disabled. This
   prerequisite moves ahead of hosted acceptance; it is not service cutover.
   Alternatively defer hosted acceptance until the final approved default switch.
   Do not bypass default-branch guards to preserve an impossible sequence.
6. Perform genuine hosted CI/Owner verification only after the reviewed workflow,
   Writer, Environment/ruleset and destination policy bindings are in place.
7. Deploy the separate server, perform end-to-end acceptance, then approve proxy/
   service cutover and final branch naming. Any next-integration-to-main rename
   requires another complete identity/policy/Environment/workflow-ref review and
   final main-bound verification. Renaming alone completes no authority migration.
8. Keep legacy rollback available; cleanup requires separate authorization.

Professor actions are limited to permanent Writer registration/selected-repo
installation/key entry, genuine Owner approvals and any unsupported protection UI
saves at the appropriate later stage. Do not repeat working Setup authorization.

Official GitHub references (checked 2026-11-25):
- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows
- https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-branches-in-your-repository/changing-the-default-branch
- https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments
