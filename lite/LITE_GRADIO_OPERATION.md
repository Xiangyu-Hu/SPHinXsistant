# Managed Lite Gradio — local operation

Use the existing `.venv-app`, Gradio 6.27.0, single Python process/POSIX. The static
`apps/gradio_app_v1.py` entry point remains available. The managed entry point is
`scripts/lite_gradio.py`. It imports no construction parsers and starts no worker
at import or per browser. R1 BM25 Top-K is fixed at 5. History is a display log;
previous answers are not inserted into the current retrieval prompt.

First deployment uses **fresh** managed storage. Configure the explicit authorized
four-asset bootstrap bundle; do not copy old runtime directories or replace an
existing native ID with a different envelope. Existing committed local state is
verified and recovered without GitHub access. If no active state exists and no
bootstrap is specified, the existing anonymous latest-Release consumer must
successfully initialize; invalid state is an error, never a historical fallback.

```bash
GRADIO_ANALYTICS_ENABLED=False .venv-app/bin/python -B scripts/lite_gradio.py \
  --bootstrap /absolute/path/to/verified/bootstrap-bundle \
  --runtime-root "$PWD/state/lite-runtime/runtime-data" \
  --feedback-root "$PWD/state/lite-local-feedback" --port 7861
```

The host is localhost; `share=False` is fixed. Choose an available port without
stopping other applications. No LLM call is authorized by this phase. Later
production provider configuration uses separately supplied `LLM_API_KEY`,
`LLM_MODEL`, optional `LLM_BASE_URL`; no credential is persisted by the launcher.
The existing model/base URL controls remain available. An explicit
`--deterministic-llm` flag instead installs a clearly labeled local synthetic
response double and never contacts a provider. It is not a production answer mode.

Polling defaults to 900 seconds; `--polling-interval` configures it and `--no-poll`
disables it. Start/stop belongs to the application process. Browser connections
and disconnects do not own workers. SIGINT/SIGTERM stop polling, drain callbacks,
close the local administrator socket and Gradio, then release storage ownership.
If a bounded update/request has not finished, shutdown retains ownership and must
be retried rather than allowing another process to reuse a live runtime.

Feedback stays local. Select the desired answer in **Feedback for answer**;
Helpful, Needs review and Suggested correction apply to that answer even after
activation/rollback. Server session registries bind opaque answer IDs to captured
metadata and existing logger records; browser supplied paths or corpus identities
are ignored/rejected. Feedback edits are idempotent field updates; they do not
append duplicate interactions or trigger rollback. IDs are session-scoped and
expire on process restart; prior on-disk records stay intact. Anonymous sessions
are Gradio session-hash boundaries, not authenticated user accounts. Do not share
session identifiers. No retired index is retained for feedback.

The additive record fields are `answer_id`, `corpus_generation` (including exact
native/hash/package/revisions/count/R1/Top-K/producer and Expert applicability),
and populated `retrieval_version`. Historical records are not rewritten. Session
files and actual Expert collections are excluded from export, Git and Release
handoffs. The legacy submission button is disabled **and its callback rejects
all submission modes** in managed operation. No replacement remote service exists.

Expert is disabled by default; `--expert-collection /local/path.json` enables the
unchanged version-aware Skill. Configure actual collections separately from
published source/packages. Synthetic entries require explicit test mode. Updates
never edit/approve/migrate collections.

Administrative operations use the existing manager in the live application:

```bash
.venv-app/bin/python -B scripts/lite_gradio.py --admin status
.venv-app/bin/python -B scripts/lite_gradio.py --admin rollback --reason 'Local review'
.venv-app/bin/python -B scripts/lite_gradio.py --admin resume --reason 'Review complete'
.venv-app/bin/python -B scripts/lite_gradio.py --admin check
```

Use the same `--runtime-root` when customized. The Unix socket is in its parent,
mode 0600, and checks Linux peer UID. Only the application's OS user is trusted;
ordinary remote Gradio users have no admin component or API endpoint. This is not
protection against malicious code running as that same OS user. No second manager
is started by the admin client and `active.json` is never edited externally.
Rollback selects an existing verified version and persists HOLD; polls cannot
activate while held. Resume is explicit. Feedback/WARNING never causes rollback.

Status distinguishes active, latest discovered, last result/operation, producer
WARNING, previous availability and AUTO/HOLD. Each answer's technical details
show its captured version/package separately. Source hyperlinks use exact upstream
revisions and line ranges. Status never exposes session data or internal paths.

Mode A public CI default, exact benchmark, independent 512-row verification,
license/distribution bindings and zero-cost Hosted guard remain unchanged. The
new export is local only. Lite 8 still requires explicit setup authorization,
reviewed final export, exact bootstrap/benchmark public inputs, account-specific
zero-cost confirmation and real native permission/Hosted acceptance. No remote
setup, publication, paid operations or server deployment is performed here.
