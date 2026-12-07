# GitHub REST authentication compatibility review

Reviewed against current official GitHub documentation on **2026-11-25**.
Requests pin API version **2026-03-10**. This is a documented compatibility
assessment, not a destination live test. Actual GET /app observed the seven
permissions in evidence/setup-app-identity.json, including the API permission key
**actions_variables** for the UI's Variables permission. This describes the original permission baseline. The reviewed Contents-write
registration transition is now supported separately from actual installation
approval; SETUP_APP.md defines exact profiles and per-operation token narrowing. All actual provisioning operations are listed below; pagination uses
the same authentication as the corresponding endpoint.

| Actual endpoint (beneath /repos/{exact_owner}/{exact_repo} unless stated) | Installation token supported | Required repository permission / behavior |
| --- | --- | --- |
| GET repository metadata | Yes | Metadata read; validate ID/name/Owner/default branch/visibility and writable state |
| GET /branches/main | Yes | Contents read; bind observed HEAD |
| GET /contents?ref={head} | Yes | Contents read; root file metadata only |
| GET /releases | Yes | Contents read; release/asset metadata only, no asset download/upload |
| GET /actions/variables | Yes | Variables read |
| POST /actions/variables; PATCH /actions/variables/{name} | Yes | Variables write; existing exact-name/byte-hash/review checks |
| GET /actions/secrets | Yes | Secrets read; names/update metadata only |
| GET /actions/secrets/public-key; PUT /actions/secrets/CI_V2_AUDIT_APP_PRIVATE_KEY | Yes | Secrets read/write respectively; performed by gh secret set, local sealed-box encryption and stdin; no secret retrieval |
| GET /environments and /environments/{name} | Yes | Actions read; full current protection shapes required |
| PUT /environments/{two_known_names} | Yes | Endpoint documentation requires Administration write; the App also holds its configured Environments write; supported fields only |
| GET /environments/{name}/deployment-branch-policies | Yes | Actions read |
| POST /environments/{name}/deployment-branch-policies | Yes | Administration write; reviewed main branch only |
| GET /rulesets?includes_parents=true, /rulesets/{id}, /rules/branches/main | Yes | Metadata read supports reads; bypass actors are visible only with write access, supplied by Administration write. Missing full visibility blocks planning |
| POST /rulesets | Yes | Administration write; existing conflicting rulesets preserved |
| GET /actions/permissions, /actions/permissions/selected-actions, /actions/permissions/workflow | Yes | Administration read; never raises global Actions/default workflow-token settings |
| GET /user | **No** | Professor-local gh/PAT fallback only. Setup mode records the verified installation principal instead of pretending to be a user |
| GET /app; GET /repos/{exact}/installation; GET /app/installations/{id} | **No** | App JWT. Setup credentials and independent Writer observation remain separate |
| POST /app/installations/{id}/access_tokens | **No** | App JWT; Metadata-only full-grant audit, then explicit target-repository operational token |
| GET /installation/repositories | Yes | No extra permission required; use the Metadata-only audit token solely to validate the complete grant |
| DELETE /installation/token | Yes | The credential being revoked; no extra permission |
| DELETE /app/installations/{exact_setup_id} | **No** | App JWT; separate exact-confirmation cleanup, never configuration Apply or permanent Writer removal |
| GET /apps/{verified_slug} | Public, unauthenticated | Verify public App metadata; no repository access |

All required repository operations have documented installation-token support.
App-specific JWT endpoints and /user are explicit exceptions with separate
implementations. No permission escalation, broad PAT fallback, silent retry or
fabricated successful response occurs if GitHub rejects an operation.

The documented Environment update body still lacks an administrator-bypass write
field. Production explicitly accepts and retains true on both Environments; no
UI save is required. Missing/malformed values are never inferred as true. Some API permission summaries categorize environment operations
under Environments, while individual create/branch-policy endpoints require
Administration. Both configured grants are retained without broadening; actual
new narrowed write profiles remain untested against real write endpoints in this
preparation. Earlier accepted Foundation writes are preserved in private evidence. Public plan/product
availability and actual response fields must also pass live inspection.

Official primary references, reviewed per operation:

- [Repository metadata](https://docs.github.com/en/rest/repos/repos#get-a-repository), [branches](https://docs.github.com/en/rest/branches/branches#get-a-branch), [contents](https://docs.github.com/en/rest/repos/contents#get-repository-content), [releases](https://docs.github.com/en/rest/releases/releases#list-releases).
- [Variables](https://docs.github.com/en/rest/actions/variables), [Secrets](https://docs.github.com/en/rest/actions/secrets), [gh secret set](https://cli.github.com/manual/gh_secret_set).
- [Environments](https://docs.github.com/en/rest/deployments/environments), [branch policies](https://docs.github.com/en/rest/deployments/branch-policies), [rulesets and bypass visibility](https://docs.github.com/en/rest/repos/rules), [Actions permissions](https://docs.github.com/en/rest/actions/permissions).
- [App JWT endpoints and uninstall](https://docs.github.com/en/rest/apps/apps), [installation endpoints and revocation](https://docs.github.com/en/rest/apps/installations), [App permission/token-type index](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps).
- [JWT expiry](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app), [scoped installation credentials and one-hour expiry](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app).

## Branch cutover permission gate (preparation only)

POST /branches/{branch}/rename supports installation tokens and requires Contents
write; renaming a default branch additionally requires Administration write.
PATCH repository default_branch supports installation tokens with Administration
write. Pending installation Contents read is insufficient even when registration
already says write. BRANCH_CUTOVER.md preserves exact state/verification/recovery
steps. provision.py still denies these repository mutations; no write probe or
cutover is performed during permission compatibility preparation.

- https://docs.github.com/en/rest/branches/branches#rename-a-branch
- https://docs.github.com/en/rest/repos/repos#update-a-repository
