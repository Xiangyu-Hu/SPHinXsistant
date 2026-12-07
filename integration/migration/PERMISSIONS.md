# Exact settings and permission matrix

Previously reported target ID 1375879845, Owner ID 37415154, main/public are
expectations only; every live inspection must revalidate all five identity fields.
A collaborator who can write code/Variables/Secrets has not thereby obtained
repository administration. No destination access was performed in preparation.
API_COMPATIBILITY.md now enumerates every actual endpoint's installation-token
support and exceptions (reviewed 2026-11-25). Setup App 5923576 was verified
separately without accessing the destination. Its Variables API key is
actions_variables; all seven configured permissions match the real App response.

| Interface / operation | Temporary setup permission | Persistent writer | Package behavior |
| --- | --- | --- | --- |
| Repository metadata, HEAD, contents, Release metadata | Metadata:read, Contents:read | contents:write/metadata:read only as actual writer requires | GET only; identity/HEAD bound in plan; no source/asset uploads |
| Repository Variables | Variables:read for Inspect; write for Apply | None | GET/POST/PATCH, exact names only |
| Secret names / secure creation | Secrets:read/write | None | GET metadata only; gh secret set encrypts locally and receives a private FD value via stdin; existing values never fetched/backed up |
| Environment policies and deployment branch patterns | Actions:read for inspection, Administration:write for changes | None | GET/PUT supported fields/POST branch pattern; no delete, no overwrite of conflicting protections |
| Required reviewers | Administration:write | None | Audit: exactly Owner user, prevent_self_review=false; automatic: no required-reviewer rule; both only main branch |
| Administrator bypass | Read-only observation; retain true on both environments | None | Accepted production configuration for exceptional administrative recovery; preserve reviewers and main-only branches; no UI save or unsupported write parameter |
| Rulesets | Metadata:read/public rules, Administration:read/write for complete bypass observation/create | App may bypass only the reviewed restricted writer rule | GET/POST only; preserve unrelated/stronger existing rules; require full bypass visibility |
| Actions allowed-actions/default workflow permissions | Administration:read (inspection) | None | Read only; disabled/restricted policy conflicts require separate Owner decision. No automatic global setting change |
| App metadata/installation | Setup App JWT and verified repository-scoped installation credentials; independent Writer JWT observer | contents:write/metadata:read, repository selected | Setup App identity/public visibility PASS; actual installation/token generation NOT EXECUTED. SETUP_APP.md documents full-grant checks, expiry/disposal and exact cleanup. No genuine Owner approval is minted |
| Future source workflow import | Student existing write; Workflows:write token permission if that authentication method requires it | Not granted setup admin | Outside this config tool; observe destination history and branch rules, no force push |
| Actual Owner approval / protected writer verification | Owner role and exact existing approval mechanism | Existing policy-bound writer only | Cannot be replaced by setup authentication or a Secret's presence |

Endpoint permissions follow the actual
[Environment](https://docs.github.com/en/rest/deployments/environments),
[branch policy](https://docs.github.com/en/rest/deployments/branch-policies),
[Ruleset](https://docs.github.com/en/rest/repos/rules),
[Variables](https://docs.github.com/en/rest/actions/variables),
[Secrets](https://docs.github.com/en/rest/actions/secrets), and
[Actions settings](https://docs.github.com/en/rest/actions/permissions) APIs.
Secrets use [gh secret set](https://cli.github.com/manual/gh_secret_set), not a
custom credential collector. App metadata calls require
[App JWT authentication](https://docs.github.com/en/rest/apps/apps#get-the-authenticated-app).

## Exact Variables and consumers

The complete scanned consumer locations/line numbers are in
`evidence/settings-inventory.json`. Four switches are required by this package
and always configured to the literal string `false` during initial setup. All
other settings are conditional on their selected existing workflow; none is
needed for ordinary local RAG, and none is a speculative new variable.

| Variable names | Classification / actual consumer |
| --- | --- |
| CONTINUOUS_CONSTRUCTION_ENABLED, CONTINUOUS_PUBLICATION_ENABLED, AUTOMATIC_LIFECYCLE_ENABLED | Required setup safety switches; upstream_refresh.yml conditions |
| PARENT_AUTHORITY_WRITER_PREPARATION_ENABLED | Required setup safety switch; ci_v2_parent_authority_transition.yml condition |
| CONTINUOUS_BUILD_DEPLOYMENT_JSON, CONTINUOUS_BUILD_DEPLOYMENT_SHA256 | Conditional continuous preflight/build/publication; upstream_refresh.yml; src/genuine_continuous_execution.py deployment(), _shape() |
| AUTOMATIC_LIFECYCLE_POLICY_PATH, AUTOMATIC_LIFECYCLE_POLICY_SHA256 | Conditional automatic policy/preflight; upstream_refresh.yml; src/automatic_lifecycle_policy.py load()/validate() |
| OWNER_REGISTRATION_DEPLOYMENT_JSON, OWNER_REGISTRATION_DEPLOYMENT_SHA256 | Conditional Owner registration; ci_v2_owner_registration.yml; src/hosted_registration.py _deployment() |
| HISTORICAL_ARCHIVE_DEPLOYMENT_JSON, HISTORICAL_ARCHIVE_DEPLOYMENT_SHA256 | Conditional archive publication; ci_v2_historical_archive.yml; src/historical_candidate_archive.py configuration() |
| PARENT_AUTHORITY_TRANSITION_DEPLOYMENT_JSON, PARENT_AUTHORITY_TRANSITION_DEPLOYMENT_SHA256 | Conditional Parent transition; ci_v2_parent_authority_transition.yml; src/hosted_parent_authority_transition.py _deployment(), scripts/parent_authority_writer_gate.py |

build_intent.py serializes independently reviewed packet files as their exact
UTF-8 JSON bytes and SHA-256 including original final newline. It calculates the
lifecycle policy's file-byte SHA; its tracked configs path is preserved. Canonical
contract/Registry-entry hashes remain the existing src.corpus_snapshot.digest
and existing contract builder functions, not these byte hashes. This tool does
not validate/reissue a complete CI authorization merely by setting Variables.

CI_V2_AUDIT_APP_PRIVATE_KEY is the only conditional custom workflow Secret
(writer credential, Parent transition and automatic writer workflows).
GITHUB_TOKEN is built-in and must not be manually recreated. LLM_API_KEY and
GITHUB_READ_TOKEN are local/server credentials with separate lifetimes/purposes;
they are not setup permissions or newly required Actions Secrets.

Job-scoped contents:write/actions:read and conditional pull-requests:write are
already declared by actual publication/archive/proposal jobs. A read-default
workflow token does not by itself require globally enabling write. Confirm real
allowed-actions/token policy/runner availability; change policy only under a
separately reviewed need. Writer App admin/Secrets/Variables permissions are
unnecessary and are refused by the prepared minimal writer profile.
