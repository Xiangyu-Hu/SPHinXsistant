# Temporary Setup App operation and revocation

Verified: **5923576**, **SPHinXsistant-Repository-Setup**, owner
**XiangruZhang007 / 239840087**, public. Allowlisted actual metadata is in
evidence/setup-app-identity.json. GET /app does not document visibility,
webhook-enable or OAuth-enable switches: visibility was verified separately
with unauthenticated GET /apps/{verified_slug}. Disabled webhook/OAuth remain
user-reported; empty subscribed events were observed. Credentials were never
printed, copied to files, committed or archived.

Verified link: https://github.com/apps/sphinxsistant-repository-setup/installations/new

The original public metadata evidence describes the initial baseline. Later live
installation/inspection evidence is private. See PROFESSOR_SESSION.md for the
consolidated browser checklist and BRANCH_CUTOVER.md for the future gated rename
procedure. No remote operation is authorized merely by these instructions.

## Credential and scope boundaries

The key stays outside project workspaces. An explicit absolute path must name a
regular current-user-owned 0600 file; symlinks are rejected. An inherited FD >2
can reference that file or a private pipe. Git workspace ancestors and this
workspace are rejected. Keys are bounded to 4096 bytes. OpenSSL signs RS256 through
an inherited pipe; JWT iat is backdated 60 seconds, exp is five minutes ahead.
No credential enters argv, plans, evidence or journals. Close clears the key buffer;
Python cannot guarantee erasure of all transient immutable copies or protection
against privileged debuggers. Avoid process tracing and core dumps.

Before destination use, an exact `USE SETUP INSTALLATION ...` argument is required.
App-JWT discovery calls GET /app, GET /repos/Xiangyu-Hu/SPHinXsistant/installation
and GET /app/installations/{actual_id}. It requires App 5923576, professor account
37415154, selected-repository mode, exact reviewed permission profiles and explicit non-suspended
status. A 404 is unavailable/ambiguous, not an empty installation. Expected IDs,
owners and permissions are never silently rewritten.

JWT installation metadata exposes selected/all, but not the selected repository
list. To detect additional repositories the tool first issues a **Metadata-read-only
scope-audit credential**, omitting repository_ids solely to observe the full grant.
It uses that credential only for GET /installation/repositories, requires
total_count=1 and the exact destination name/ID/Owner, and immediately revokes it,
including on rejection. It never calls another repository endpoint or reads other
repository content. No administrative credential is minted on a bad full grant.
A target-narrowed credential would hide excess installation scope and cannot
substitute for this check. The audit credential never configures resources.

Only then does POST /app/installations/{id}/access_tokens explicitly request
repository_ids=[1375879845] and an operation-specific permission subset. Returned
repository membership, exact requested permissions and expiration must match. Operational tokens renew
60 seconds before expiry, rechecking App, installation, suspension and full grant.
Old tokens are revoked. Close uses DELETE /installation/token and discards local
credentials even on revocation failure. Such a failure is reported as unverified;
wait for at-most-hour expiry and inspect before retrying. No blind write retry
occurs on 401/network failure, and no gh login credential is persisted.

## Registered, installed, requested and required permissions

The old exact profile has Administration/Variables/Secrets/Environments write,
Actions/Metadata read and Contents read. The only additional reviewed profile
changes Contents to write. GET /app reports the registered profile; two consistent
App-JWT installation observations report the actual grant. Both maps must match
one of these exact profiles, with grant <= registration. Unknown keys, unrelated
permission upgrades, missing baseline permissions or extra repositories fail.
A registration change does not approve the installation update.

The pending state (registration Contents write, installation Contents read) is
supported for inspection and existing foundation operations. The verified
principal preserves `permissions` as actual grant and adds `registered_permissions`.
Old exact principal snapshots remain valid offline; live new observations differ
and old plans must be re-inspected/reviewed rather than patched to match.

| Operation profile | Requested token permissions |
| --- | --- |
| inspect (default) | Administration write; Variables/Secrets/Actions/Contents/Metadata read |
| variables | Variables write, Metadata read |
| environments | Administration write, Metadata read |
| rulesets | Administration write, Metadata read |
| secrets | Secrets write, Metadata read |
| branch_cutover | Administration write, Contents write, Metadata read |

Inspect performs GET only. Its Administration write permission is required for
complete ruleset bypass visibility; absence of bypass fields is never normalized
to empty. Environment creation/branch-policy endpoints document Administration
write, not a need to request all installed grants. Unused Environments permission
is omitted from tokens. Variables write uses the API key actions_variables.
The seven registered/granted keys remain checked exactly even when a token only
requests two. No token can acquire permission beyond the actual installation.

Operation changes revoke the previous token before obtaining a replacement.
branch_cutover additionally requires the exact CUTOVER_CONFIRMATION string and
fresh App/installation/full-scope checks even before cached reuse. A pending or
revoked grant blocks Contents-write issuance. operation_status records required,
proposed and current requested token permissions separately and grants no execution
authority. There is no automatic permission-upgrade request or new branch-write
mode in provision.py. Current preparation does not call the cutover token profile.

The professor approves the pending change in the existing installation settings,
not by reinstalling. See [GitHub permission update rules](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration)
and [token narrowing](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app).

## Operator commands after authorization (not executed)

Use Python 3.12+, OpenSSL and gh. Examples contain generic private paths, not key
values. Outputs default to new 0600 files. The professor needs none of these
commands for initial browser authorization. Plan remains entirely offline.

```bash
python3 integration/migration/provision.py app-check \
  --setup-key-path /private/setup.pem --output /private/app.json

# Only after installation and separately authorized destination inspection:
python3 integration/migration/provision.py inspect \
  --setup-key-path /private/setup.pem \
  --authorize-installation 'USE SETUP INSTALLATION Xiangyu-Hu/SPHinXsistant' \
  --output /private/inspect.json
python3 integration/migration/provision.py plan \
  --observation /private/inspect.json --intent integration/migration/intent.example.json \
  --output /private/plan.json

# Obtain exact plan approval first:
python3 integration/migration/provision.py apply \
  --setup-key-path /private/setup.pem \
  --authorize-installation 'USE SETUP INSTALLATION Xiangyu-Hu/SPHinXsistant' \
  --plan /private/plan.json --approve-plan EXACT_REVIEWED_SHA256 \
  --authorize 'CONFIGURE Xiangyu-Hu/SPHinXsistant' \
  --journal /private/journal.jsonl --output /private/result.json
python3 integration/migration/provision.py verify \
  --setup-key-path /private/setup.pem \
  --authorize-installation 'USE SETUP INSTALLATION Xiangyu-Hu/SPHinXsistant' \
  --plan /private/plan.json --output /private/verification.json
```

Alternatively `exec 3< /private/setup.pem`, replace the path argument with
`--setup-key-fd 3`, then close with `exec 3<&-`. Apply/Verify pin the installation
ID from the reviewed plan. Inspect may additionally pin
`--setup-installation-id ACTUAL_ID`. Credentials are generated internally; no
token-generation command/output is needed. The recorded principal is an actual
setup_installation; GET /user is not attempted with an installation token.

Writer configuration still needs a different approved professor-owned App's live
JWT observer (--writer-app-id/--writer-key-fd), verifying actual ownership,
installation and exact contents:write/metadata:read. The Setup App ID is rejected
as Writer. The Setup client rejects its own key as CI_V2_AUDIT_APP_PRIVATE_KEY.
New Writer Secret writes need validated Writer configuration; gh encrypts locally
and receives the value through stdin, with the Setup credential only in its child
environment. Existing Secret values are never read. Four switches stay false.

## Explicit uninstall after migration acceptance (not executed)

Obtain approval for the actual verified Setup installation ID. Substitute that
same ID in both places below; the literal placeholder cannot pass numeric parsing.

```bash
python3 integration/migration/provision.py uninstall-setup \
  --setup-key-path /private/setup.pem --installation-id ACTUAL_SETUP_INSTALLATION_ID \
  --confirm 'UNINSTALL SETUP APP 5923576 INSTALLATION ACTUAL_SETUP_INSTALLATION_ID FROM Xiangyu-Hu/SPHinXsistant' \
  --output /private/setup-uninstall.json
```

Exact confirmation is checked before network access. The command verifies the
App, destination installation/account and full single-repository grant, revokes
any active credential, then uses **App JWT** DELETE /app/installations/{exact_id}.
Subsequent GET of that installation and the target's Setup installation endpoint
must both return 404. Other failures are unverified, never success. No Variables,
Secrets, Environments, Rulesets, source or permanent Writer installation are
deleted. It cannot search all installations or delete a different App.
GitHub calls are not atomic: if deletion/verification is interrupted, inspect the
exact installation before retrying. The professor can alternatively uninstall
this specific temporary App in GitHub installed-App settings.

App metadata, minting and uninstall require App JWT; token revocation uses the
token being revoked. API_COMPATIBILITY.md lists repository support/manual limits.
See [App APIs](https://docs.github.com/en/rest/apps/apps),
[installation APIs](https://docs.github.com/en/rest/apps/installations) and
[installation-token restrictions](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app).
