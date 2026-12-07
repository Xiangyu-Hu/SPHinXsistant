# One coordinated production initialization session

**Preparation only.** Genuine Owner observations are the next missing input.
Final PR approval follows after the operator replaces all observation-dependent
placeholders. No provisioning, App verification, source cutover, Secret entry,
Root publication or server operation needs repeating.

The proposed single Policy decision is in [policy-review-scope.json](policy-review-scope.json):
365 days from the genuine Owner observation, synchronized across source,
scheduled construction, lifecycle and runtime governance; no automatic renewal;
existing bounds of 512 generations and 4,096 upstream commits. Preserve Practical
C and PASS_WITH_WARNINGS eligibility, Full Parity, integrity and scientific checks.
Retain both administrator-bypass settings as true, main-only branches, the Audit
supervisor reviewer and the automatic Environment without reviewers. Existing
Owner-managed risk acknowledgements are listed explicitly in the scope file.

| Supervisor action / exact purpose | Why supervisor involvement is necessary | Exact page or operation | Expected content / result | Frequency |
| --- | --- | --- | --- | --- |
| 1. Collect the two genuine Owner observations | Existing validators require AUTHENTICATED_OWNER_CLI, Owner 37415154 and actual administration. Setup/student observations cannot satisfy this identity. | Run the command below in a clean checkout of the exact preparation commit, using the supervisor's existing gh session. GETs only, plus the existing fixed GraphQL query when needed. | Return credential-observation.json, runtime-observation.json and provenance.json. No key/token/password. This records facts and does not approve Policy. | Once for initialization. Credential snapshot lasts six hours; recollect only if it expires before initial verification or protected inputs change. Runtime observation has the reviewed long interval. |
| 2. Approve final source, Policy, planned Genesis and conditional activation together | Source ruleset 28927013 requires CODEOWNER @Xiangyu-Hu. Its protected review can cover all initial Policy subjects together. | [PR #8 Files changed](https://github.com/Xiangyu-Hu/SPHinXsistant/pull/8/files) -> Review changes -> Approve, after genuine observations, actual dates/hashes and Genesis manifest are present and PR is ready. | Use the combined text below with the actual final head and manifest SHA. The operator performs the ordinary protected merge with merge_method=merge and that exact approved head. Do not approve current placeholders. | Initial review. Later protected Policy changes, expiry or capacity renewal are exceptional; no per-Candidate review. |
| 3. Start hosted Writer credential verification | Existing workflow/preflight requires the real dispatch and triggering actor to be Owner 37415154, first attempt, protected main. Student dispatch cannot satisfy it. | [Writer Credential Verification](https://github.com/Xiangyu-Hu/SPHinXsistant/actions/workflows/ci_v2_writer_credentials.yml) -> Run workflow -> main, after the operator reports merged source and temporary preparation switch ready. | No inputs; return the new run URL. Verifies the existing Secret, Writer scope and token revocation without corpus/Registry/server writes. Do not dispatch the upstream maintenance workflow. | Once for initialization; later only credential rotation/recovery or a genuinely corrected failed verification. |
| 4. Approve the credential run's Audit job | Preserved ci-v2-audit-writer requires the supervisor reviewer. The automatic matrix job has no reviewer. | On the exact new run: Review deployments -> ci-v2-audit-writer -> Approve and deploy. Its run-specific URL exists only after action 3. No Environment setting change. | Comment: “Approve initial read-only Writer credential verification on this reviewed main SHA; no corpus publication, Parent advancement or server deployment.” | Once for initialization or exceptional credential recovery. Routine maintenance never depends on this Environment. |

Use the exact preparation head printed in the operator packet:

```bash
python3 -B integration/production/initialization/collect_owner_observation.py \
  --review-head EXACT_CURRENT_PREPARATION_HEAD \
  --runtime-days 365 \
  --output /tmp/sphinxsistant-owner-initialization
```

Coordinate the session so source materialization, final review and credential
verification finish within the existing six-hour credential window. That window
is not a six-hour runtime renewal requirement. The same read supplies both formats.
A different bounded duration can be chosen before final approval.

Combined final approval text, after actual subjects exist:

> I approve final PR #8 head HEAD_SHA and initialization manifest MANIFEST_SHA256,
> including its materialized 365-day synchronized production policies,
> 512-generation/4096-commit bounds, unchanged Practical C scientific requirements
> and listed Owner-managed risk acknowledgements. I approve only the fresh
> destination generation-0 data ref and exact canonical Genesis shown there.
> Preserve administrator bypass true, existing reviewer/branch profiles and
> minimal Writer scope. After protected merge, genuine hosted credential
> verification, exact binding-plan approval and verified Genesis readback, enable
> only the three Strict routine switches and keep preparation false. No automatic
> authority renewal or server modification.

The [operator continuation](OPERATOR_CONTINUATION.md) specifies all remaining
operations and dependencies. A separate exact plan for four authority Variables
must be generated after the actual merge; its approval can come from the current
operator/user and is **not another supervisor-only approval**. No unknown plan
SHA is approved by this text. There is no separate initial manual Audit bootstrap.
