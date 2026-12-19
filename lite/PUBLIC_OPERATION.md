# Public Lite operation — current contract

Target: `XiangruZhang007/SPHinXsistant-CI-Lite-Test`, **PUBLIC**. This supersedes
private-repository provisioning in historical Lite 1–6 reports. No private or
auxiliary private repository, Setup/Writer App, Registry, Genesis or per-corpus
Owner approval is required. The current phase performs local preparation only.

## Distribution before setup

Do not push the development repository or its history. Review a new local export
from `src.lite_public_export.export`: exact positive file list, new local Git
history, no remote. It excludes historical checkpoints/reports, Strict reference
code, all ignored state/baselines and collections. Mode C omits frozen
evaluation validators; the authorized Mode A profile includes them.
The authorized original-public (Mode A) export is now the operational default;
it includes the seven unchanged evaluation modules required by the accepted
protocol. The user explicitly confirms public distribution rights for application
and CI source, complete accepted native packages, original 88-question benchmark
and associated detailed evaluation evidence. This records user-provided
authorization, not independent legal verification or a blanket license assignment.
Credentials, actual Expert collections, user sessions/confidential feedback and
unrelated historical research remain excluded. Lite 7 integration is implemented locally. The candidate stays local until
Lite 8 is explicitly authorized.
Source manifests, Git commit messages/author addresses and tree filenames are
publication surfaces even when only selected blob contents are packaged.

The native archives currently contain `notices/README.txt` and
`notices/DELIVERY.md`, with historical private research delivery terms and
provenance. Their bytes contribute to native identity. Do not delete/redact them
under existing IDs. The user has now explicitly authorized their exact accepted
public content; the approved SHA-256 values are bound in the distribution config.
Source/third-party notices,
including ISC Earcut, remain physically included. Root and embedded license
changes/new obligations require review; `lite_public_distribution.json` records
notice fingerprints and explicit user-provided rights, never a new scientific
approval chain. Exact metadata, license and provenance drift still fails closed.
Factual hashes alone do not grant rights.

## Bootstrap and benchmark inputs

In the later explicitly authorized Lite 8 setup, a **public** prerelease such as
`lite-public-inputs-v1` may hold the exact initial archive.
It is not confidential and cannot be selected as latest corpus. Configure native
repository variables `LITE_BOOTSTRAP_ASSET_ID` and
`LITE_BOOTSTRAP_ASSET_SHA256=73e63c1c4e150c415369cc395196d084ac1dcc684b8a88b324fbf1469625b5b8`.
Empty latest still requires explicit one-time workflow bootstrap; arbitrary
initial corpora are rejected. No input has been uploaded.

`LITE_BENCHMARK_MODE` selects one explicit mode for both triggers:

- `unavailable` (Mode C, explicit technical fallback only): no benchmark asset may
  be supplied. Full and
  incremental construction, all four parity artifacts, exact spans and actual R1
  loading/Top-K 5 functionality still run. Report WARNING and
  OPTIONAL_BENCHMARK_UNAVAILABLE; full R1/R2 and Q1 are not claimed. No historical
  Hit@K is copied. The original local benchmark remains available for research.
- `original-public` (Mode A, current selection): **both** original benchmark and
  detailed evidence are explicitly user-authorized in the distribution config.
  During Lite 8, publish the exact authorized `local-baseline/benchmark.json` as a
  public prerelease input, set `LITE_BENCHMARK_MODE=original-public` and its actual
  `LITE_BENCHMARK_ASSET_ID`; pin SHA-256
  `bac0b31b74410eaff00246e628187ee07c4aaefb8747ad076f090393b71d1ab7`.
  The frozen validator and all predicates,
  denominators and algorithms remain unchanged. The publisher independently
  rescores the original bound 512 rows. All nested evidence is public in this
  route; missing/corrupt input or either missing grant rejects rather than
  silently falling back to Mode C. No alternative benchmark is required.
- `alternative-public`: validates explicit authorization and SHA, then reports an
  unsupported-protocol error. The accepted evaluator fixes the original identity,
  group counts and historical predicates. No replacement benchmark is generated.

The public projection has strict fields and its own checksum/report ID. It binds
native identity, parity and R1 health while omitting unauthorized question IDs,
per-question transitions and mapping details. Original reports remain local and
byte-identical. LOCAL_ONLY_RESTRICTED projections are simulation-only, not public
publisher rescoring. In unavailable mode the publisher revalidates native proofs,
source spans, parity binding and actual R1 health without requiring parsers.

## Workflow and handoff

The single workflow keeps daily `17 3 * * *` UTC and manual `maintenance` /
`bootstrap`. Both use `scripts/lite_maintain.py release-run`. Public target,
non-fork, default branch and exact event guards apply to both jobs. There is no
PR trigger. Mode inputs are shell-quoted arrays, not inserted as executable code.
Official Actions remain commit-pinned and checkout credentials are not persisted.
Construction gets contents:read; only the dependent publisher gets contents:write.
No write token is installed with dependencies or passed to extraction workers.
Source files are parser data, not executed build instructions.

The only uploaded artifact files are `handoff.json` and `handoff.tar.gz`, with
one-day retention. Their recursively verified manifest permits exactly the four
corpus assets; the separately authorized original-public route additionally
permits exact named evaluation evidence and benchmark. No broad state/baseline
upload, private-verification artifact or remote dependency cache exists. The
publisher verifies the handoff and original mode-appropriate evidence before any
write. Do not print raw failure bodies or upload local operation/failure logs.
Short retention, obscure IDs, drafts/prereleases and GitHub Secrets do not provide
artifact confidentiality. See [artifact access](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts)
and [cache security](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching).

Native same-repository GITHUB_TOKEN uses only the job permissions described by
[GitHub workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).
Draft-first upload, post-download checks, exact tag duplicates, stale latest
checks and append-only publication remain. Actual repository rules/token behavior
are unverified until Lite 8–9. Enable immutable Releases where available; do not
claim enforcement until configured and tested. [GitHub feature availability](https://docs.github.com/en/code-security/concepts/supply-chain-security/supply-chain-security)
notes this feature is not enabled by default. Keep normal code review and
[branch protection](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

## Anonymous consumer and Lite 7 boundary

Use `ReleaseConsumer(readonly_transport())` with no GitHub token. The transport
uses the configured repository only, approved HTTPS redirects, binary Accept,
content-type/length/size checks and package SHA verification. JSON asset metadata
or HTML errors cannot stand in for archive bytes. Assets produced by this
publisher use application/octet-stream, including JSON file bodies. Both direct
200 and approved 302 redirects are supported by the [asset API contract](https://docs.github.com/en/rest/releases/assets).
No live target request has been made; public GitHub access still needs Hosted
and later application verification.

Polling defaults to 900 seconds. Each unchanged or held check uses four logical
REST calls (repository, latest, assets, envelope); changed checks also transfer
and recheck. Actual simulated counts are in local acceptance. This leaves 16
unchanged requests/hour per instance, but shared institutional IP usage matters:
[GitHub documents 60 anonymous requests/hour/IP](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api).
403/429 Retry-After/reset headers defer further attempts, with bounded exponential
backoff for transient failures. No immediate retry loop or token requirement is
introduced. The existing active runtime serves throughout failures and offline
restart needs no API calls. Do not poll faster to overcome a rate limit.

The implemented managed Gradio mode (`scripts/lite_gradio.py`, documented in
`LITE_GRADIO_OPERATION.md`) acquires one provider lease for retrieval, answering, citations and captured
feedback metadata. Keep the current generation's source revisions independently
of Expert enablement. Start/stop polling with the isolated application's lifecycle;
drain leases before closing storage. Administrative rollback, resume and cleanup
belong to a local/authenticated administrator boundary, never ordinary anonymous
Gradio callbacks. Expert collections and user feedback stay in local separate
storage and outside this publication pipeline. GitHub anonymity does not remove
an independently configured LLM credential requirement; real LLM calls need
separate authorization and zero additional cost.

## Cost, scheduling and later acceptance

Maximum additional spend: **EUR 0.00**. No actual Hosted run is authorized while
storage/billing implications remain uncertain. Set native repository variable
`LITE_ZERO_ADDITIONAL_COST_CONFIRMED=true` only after account-specific confirmation.
The workflow guard defaults to off. This is a deployment prerequisite, not a
per-generation scientific approval.

Standard public Linux runners are free; larger runners are billed. Artifact and
cache allowances are separate and artifact usage shares an account allowance
with Packages: [billing documentation](https://docs.github.com/en/billing/concepts/product-billing/github-actions).
The minimum handoff is about 13–15 MB per run, one-day retention, no cache upload;
at one changed daily run this is roughly 15 MB average retained artifact data,
not an account-wide zero-cost guarantee. Authorized full evidence adds roughly
30.7 MB plus the benchmark. Confirm remaining shared allowance and hard billing
limits in Lite 8 before enabling. No payment settings or subscriptions changed.
[Release limits](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)
allow assets below 2 GiB and document no total release/bandwidth limit; this does
not establish plan entitlements for every other storage product.

Historical local durations (25.418 s incremental, 18.237 s full, 332.019 s quality)
and package sizes are feasibility observations, not current Hosted measurements.
Lite 9 must test real native permissions and public assets. Lite 10 tests actual
anonymous Release-to-Gradio. Lite 11 must observe an actual scheduled event.
[Schedule documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
states public schedules can be disabled after 60 days without repository activity
and may be delayed/dropped. Administrators inspect Actions and re-enable a disabled
workflow through GitHub's normal control. Do not assume NO_CHANGE or Release
creation resets inactivity, and do not manufacture keep-alive commits or add a
second scheduler. No actual GitHub availability, settings or Hosted acceptance is
claimed here.
