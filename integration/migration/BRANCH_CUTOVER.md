# Final-main branch cutover review

PREPARATION ONLY. No branch rename, default change or repository write is
authorized by this document. A later explicit cutover instruction and fresh
preflight are required even if the professor has approved the permission update.
Do not construct temporary next-integration CI authority.

## Permission and identity gate

Verify App 5923576 (student-owned temporary Setup), Installation 185841688,
repository Xiangyu-Hu/SPHinXsistant / 1375879845 and Owner 37415154 with the existing
SetupSession. Registration Contents write is not proof of installation approval.
The exact registered and granted profiles may differ only by the reviewed
Contents read -> write transition; reject unknown permissions or any extra repo.

After actual grant approval, request the branch_cutover token profile only under
an exact later authorization. The helper requires:

`CUTOVER main TO legacy-backup AND next-integration TO main IN Xiangyu-Hu/SPHinXsistant`

Required token permissions are Administration write, Contents write and Metadata
read, with repository_ids=[1375879845]. Recheck the live grant even before reuse
of a cached cutover token. Existing provision.py deliberately has no branch or
default-branch write mode; its allowlist and exact Apply safeguards remain intact.
A later reviewed executor may use the existing session/transport with these exact
operations. No new executor was run or deployed during preparation.

## Fresh preflight

1. Verify actual App/installation identity, permission maps, suspension and full
   selected-repository membership. Distinguish missing/inaccessible resources.
2. Enumerate all refs/tags and record symbolic HEAD. Require default main and:
   main=577d76a481222bac483e935ad2c9d0b1446daaa1,
   next-integration=d2b8a02353f52365264e8906daad1b9f2951973b,
   docker-release=a4266c58f5ad950ca6b36b67eb95dfe02b96409d.
   legacy-backup must be absent from the actual ref map (not inferred from a
   redirect or an ambiguous 404).
3. Inspect classic branch protection patterns, inherited/repository rulesets and
   their bypass fields, all four literal false Variables, Actions settings, no
   workflows/runs, and no unexpected Secrets/Environments/releases/config drift.
4. Read the integration commit and its canonical tree, not a commit-addressed
   tree response sha. Verify tree 1f5a84424f2bc8a2324d2a4f1eda97e251893b24,
   parent 577d76a481222bac483e935ad2c9d0b1446daaa1, all 346 files/modes/blob hashes,
   archive SHA-256 04966d7dd9e6549658910209385698f1df902dc5c000187562403d467564b938
   and inventory SHA-256 2d508ab7613a6b76a57af6623d2a42b3daa3b09012b7965f758b385aaaced4a2.
5. Preserve the original full history. Historical workflow bytes remain inert
   references; no executable .github/workflows path is introduced. Record the
   recovery subject before the first write. Any conflict or restriction blocks.

## Exact sequential writes after separate authorization

| Step | REST operation beneath /repos/Xiangyu-Hu/SPHinXsistant | Body | Required verification before proceeding |
| --- | --- | --- | --- |
| 1 | POST /branches/main/rename | {"new_name":"legacy-backup"} | legacy-backup retains old main SHA; main actual ref absent; next-integration and docker-release unchanged; inspect actual default |
| 2 | POST /branches/next-integration/rename | {"new_name":"main"} | main retains exact integration SHA/tree; next-integration actual ref absent; legacy-backup and docker-release unchanged |
| 3, only if needed | PATCH repository root | {"default_branch":"main"} | Actual default main, exact final ref map and configuration |

Renaming a default branch normally moves its default identity to the new name.
Do not assume that the second rename automatically makes main default: read
repository.default_branch and symbolic HEAD after each operation. Skip step 3 if
already main. Rename completion can be asynchronous; use bounded read-only
observations to establish completion. A failed or uncertain write means inspect
actual state and STOP; never blindly retry or automatically roll back.

The rename endpoint is supported for Installation Access Tokens and requires
Contents write; default renames additionally require Administration write.
Repository PATCH default_branch requires Administration write. Registration
changes must first be approved by the installation owner. No automatic permission
request or elevation is part of this procedure.

## Exact recovery, separately authorized

At initial state no recovery is necessary. After step 1 only, if recovery is
separately approved: verify old main SHA at legacy-backup, main absent and other
refs unchanged; rename legacy-backup -> main; read back and restore default main
only if needed and authorized. Never overwrite an occupied name.

After step 2/3, first inspect actual refs/default. Separately approved recovery
requires main at integration SHA, legacy-backup at old main SHA and
next-integration absent: rename main -> next-integration and verify; then confirm
main absent, rename legacy-backup -> main and verify. Read the actual default
after every rename, and restore default main only if needed under recovery
approval. Stop for any conflict, timeout or uncertain result. Preserve all tags,
unrelated refs and docker-release throughout. No delete, merge, new commit,
force push or history rewrite is a recovery operation.

Final acceptance requires exact final main/legacy-backup/docker-release SHAs,
default main, full integration tree/history preservation, all unrelated refs and
settings unchanged, four false Variables, zero active workflows/runs and revoked
credentials. Source renaming does not complete CI authority migration.

The user's server inspection pins the existing deployment to docker-release;
external administrator automation is not ruled out. Do not access the server.

Official references (reviewed 2026-11-25):
- https://docs.github.com/en/rest/branches/branches#rename-a-branch
- https://docs.github.com/en/rest/repos/repos#update-a-repository
- https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration
