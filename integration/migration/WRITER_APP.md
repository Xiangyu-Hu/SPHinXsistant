# Professor-owned CI Writer: recommended browser procedure

Preparation only, reviewed against official GitHub documentation on 2026-11-25.
This permanent Writer procedure has not been executed: no Writer App, key or
installation was created. Live Setup observations are separate private evidence.
The frozen CI V2 remains unchanged. Setup permission-transition compatibility is
documented separately in SETUP_APP.md; it never substitutes for Writer authority.

## Recommendation and comparison

Use **manual registration in GitHub's own web UI**, then browser Secret entry.
This meets the present no-terminal/no-PAT/no-student-key-transfer preference
without a new helper, callback server or authentication framework. The short
professor checklist is WRITER_PROFESSOR.md.

| Method | Professor interaction | Supporting implementation / key handling | Decision |
| --- | --- | --- | --- |
| Simplified manual UI | Fill the small settings table, install one repo, download one key, paste it into GitHub Secret; share one public App ID | GitHub pages and a local plain-text viewer; PEM goes from professor's device directly to GitHub | Recommended now |
| Manifest | Confirm a proposed name; still install, provision Secret and give later Owner approval | Browser POST plus redirect/state validation and server-side code conversion within one hour; conversion receives a real PEM and other secrets | Fewer registration fields, but no existing reviewed helper; not simpler overall here |

GitHub documents Manifest registration as a three-stage handshake. A static HTML
form alone does not finish it. Browser-only cross-origin API conversion is not a
documented substitute. A one-shot local helper could avoid persistent hosting,
but would need launching, callback/state/error handling and secure credential
storage. Do not send a professor's conversion code to a student-hosted callback:
its redeemer receives the private key. No such helper/form is implemented or
required by this recommendation. [Manifest documentation](https://docs.github.com/en/apps/sharing-github-apps/registering-a-github-app-from-a-manifest).

If a future separately reviewed local Manifest helper is justified, keep
public=false, default_permissions={contents:write, metadata:read},
default_events=[], request_oauth_on_install=false, callback_urls=[],
setup_on_update=false, and no persistent listener. The official hook_attributes
schema marks url required when that object is supplied; do not present the old
active:false-only object as a fully verified payload. Disabled-hook manifest
behavior must be validated before offering an executable registration form.
Manual registration explicitly supports turning webhooks off and needs no URL.

## Exact manual registration settings

Sign in **as Xiangyu-Hu** and open https://github.com/settings/apps/new.
The App must be registered under that personal account, expected Owner ID
**37415154**, not the student account or another organization. Do not infer
ownership merely from which repository it can access.

| Field | Exact setting |
| --- | --- |
| GitHub App name | Proposed **SPHinXsistant-CI-Writer**; availability not checked. If occupied, professor chooses a short unique suffix; collect the actual slug afterward |
| Description | `Restricted CI V2 writer for Xiangyu-Hu/SPHinXsistant.` |
| Homepage URL | `https://github.com/Xiangyu-Hu/SPHinXsistant` |
| Callback URL | Empty |
| Request user authorization (OAuth) during installation | Unchecked |
| Enable Device Flow | Unchecked |
| Expire user authorization tokens | Leave default checked; unused because no user authorization flow |
| Setup URL / Redirect on update | Empty / unchecked |
| Webhook Active | **Unchecked**; leave webhook URL/secret empty |
| Repository permissions: Contents | **Read and write** |
| Repository permissions: Metadata | **Read-only** (normally selected automatically) |
| All other repository, organization and account permissions | **No access** |
| Subscribe to events | None |
| Where can this GitHub App be installed? | **Only on this account** (private) |

Click **Create GitHub App**. Record its actual numeric **App ID**, distinct from
Client ID and Installation ID. This ID is not a credential and may be shared.
No Administration, Secrets, Variables, Actions, Environments, Workflows or
Pull requests permission is added to the Writer. These settings follow
[manual registration](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app).

## Install only the destination

From the new App settings, **Install App** -> **Install** beside Xiangyu-Hu ->
**Only select repositories** -> **SPHinXsistant** only -> review the two
permissions -> **Install**. Expected repository ID is **1375879845**. Do not use
All repositories or install on another account. If the desired account/repo is
unavailable, stop and resolve the mismatch rather than expanding visibility or
permissions. Do not guess an installation URL from the proposed name: use the
actual App's own Install App page. [Installation instructions](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app).

## Key and Secret: professor directly to GitHub

On the professor's device, in the Writer App settings choose **Credentials ->
Key pairs -> New key** (older UI: Generate a private key). GitHub downloads a
PEM; it retains only the public portion. Keep the PEM outside project workspaces
in a private local folder. Never send it through chat, email, a student machine,
shared/cloud editor, screenshot or repository. No PEM download/generation is
performed by this preparation. [Current key UI and storage guidance](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps).

**Provision the Secret only when the exact destination source/workflows and
access protections have been reviewed.** Repository Secrets are available to
eligible workflow code, so browser entry avoids direct student key transfer but
does not make a malicious or unreviewed workflow safe. Retain the existing
Owner-controlled source, Environment and credential-use gates; do not introduce
an unguarded bootstrap workflow merely to accelerate discovery.

On the professor's own device open the PEM in a local plain-text viewer, copy its
entire multiline contents including BEGIN/END lines, and paste directly into:
https://github.com/Xiangyu-Hu/SPHinXsistant/settings/secrets/actions
-> **New repository secret**, name **CI_V2_AUDIT_APP_PRIVATE_KEY**, then **Add secret**.
Clear the clipboard afterward and retain the original in private storage for
controlled recovery/rotation. Do not paste escaped newline text, Base64, a Setup
key, token, or Client Secret. Secret contents cannot later be fetched by the
operator through the GitHub API. Review an existing same-named Secret instead
of silently overwriting it; also check Environment/organization overrides.
[Browser Secret creation](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets),
[GitHub's App-key-as-Actions-Secret guidance](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/making-authenticated-api-requests-with-a-github-app-in-a-github-actions-workflow).

This path does not use the Setup tool's stdin/FD Secret upload: that fallback
requires local operator execution and access to the PEM. GitHub web login
suffices; the Writer needs no Secrets write permission to have its key stored by
the professor. Never use temporary Setup App **5923576** as the Writer.

## Automatic identifier collection: supported APIs and present limits

| Identifier / check | Minimum input | Supported automated observation |
| --- | --- | --- |
| Actual App ID, slug, owner, exact permissions | One public App ID copied from registration settings, plus Writer key already in the protected runner Secret | Sign short-lived JWT, then GET /app; verify owner.id=37415154, expected actual App ID, exact contents:write/metadata:read, and App ID !=5923576 |
| Actual Installation ID | Verified Writer JWT and fixed destination path | GET /repos/Xiangyu-Hu/SPHinXsistant/installation returns id/app_id/account/selection; cross-check GET /app/installations/{returned_id}; reject missing/inaccessible/suspended/wrong-account grants |
| Full granted repository list and actual destination identity | Validated installation | Existing credential verifier's read-only full-installation scope check, then explicit repository-scoped issuance, target ID/name checks, immediate revocation; only target repo is permitted |

JWT signing requires an issuer (App ID or Client ID); a PEM alone does not reveal
it. Therefore manual registration needs **one public identifier handoff**, not
manual typing of both IDs into multiple files. Prefer App ID to match existing
code; no new configuration Variable is prescribed. The returned IDs and sanitized
identity observations may be shared with the student. Never share PEM/JWT/tokens
or unfiltered API responses. [JWT issuer](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app),
[App and repository-installation APIs](https://docs.github.com/en/rest/apps/apps).

The current local observer in provision.py can read Writer metadata only when
provided the Writer key and App ID. The student's Setup JWT cannot impersonate
that private Writer or discover its installation as if it were the Writer.
For the preferred no-key-transfer path, later identifier collection must execute
on a trusted GitHub runner using the Secret, with a professor-approved exact
source/revision and public App-ID seed. It needs no professor terminal or PAT.
This collector workflow is **not currently implemented/deployed**; no Run workflow
button for it is promised now. Prepare/review it only in separately authorized
successor work, and collect metadata without bypassing existing pre-secret gates.
If that future collector is not available, the professor may share the non-secret
installation settings URL/ID; it remains unverified until live Writer checks.

Existing scripts/verify_ci_v2_writer_credentials.py and its workflow are pinned
to historical App **5855475**, installation **184185108**, student repository,
branch, actor and governance subjects. They are not automatic discovery tools
and must not be run unchanged for the professor. The existing verifier already
checks full scope, credential issuance/revocation and protected controls, but its
coherent destination successor must first bind independently verified actual IDs,
source/slug/Owner/governance and genuine approvals. Keep frozen originals intact.
Discovery output is observation, not self-authorizing CI acceptance.

## Completion criteria and remaining professor actions

Required now in the eventual authorized setup session: create the minimal App,
install it on the one repo, generate/download the private PEM, and share only the
public App ID. When trusted source/protections are ready, paste PEM directly into
the GitHub Secret. Registration, installation and Secret creation are distinct
GitHub confirmations; Manifest cannot eliminate the latter two.

Later: review exact destination-bound plans/source/policy subjects; approve the
existing audit Environment when required; initiate/approve the reviewed hosted
credential-verification run. Administrator bypass stays true on both Environments
for exceptional administrative recovery; no UI save is required. ID discovery,
Secret presence and successful App registration
do not waive these decisions. All four automation switches remain false.
Temporary Setup uninstall still needs its separate exact confirmation and must
preserve this permanent Writer. No actual Writer/destination/hosted PASS is claimed.

The consolidated session order is PROFESSOR_SESSION.md. Final destination source,
resource/identity inputs and pre-secret verification dependencies are prepared in
FINAL_MAIN_AUTHORITY_PREPARATION.md and preparation/final-main-inputs.json, which
are intentionally not loadable authority or provisioning plans.

Private availability must also be confirmed by the professor's actual App
settings (Only on this account). Do not infer it from repository selection,
a slug, or an ambiguous unauthenticated 404. Preserve that Owner confirmation
alongside live JWT ownership/permission checks in the final reviewed packet.
