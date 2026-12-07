# Production initialization through GitHub

The previous request to run a local Owner collector is superseded. No local
Python, CLI authentication, JSON transfer, six-hour coordination window, annual
policy renewal or initial Audit approval is required for the selected route.
Completed provisioning, App verification, source cutover and Root publication
remain accepted and are not repeated.

The final source contains the exact configuration snapshots, source/Owner/
scheduled/lifecycle policies and planned generation-0 objects. Snapshots identify
Setup App 5923576 / installation 185841688 as the actual observer, **not the Owner**.
The protected PR approval supplies the Owner's policy decision; the later workflow
supplies authenticated live Owner dispatch and hosted credential evidence.
The resource flag provisioning_verified=true records accepted configuration only.
It is not a hosted credential check, policy approval or activation.

Review [initialization-manifest.json](initialization-manifest.json), SHA-256
`a499fcf8164e129e11124b97f85757f029a85f9dfd501102bd306b69c799533b`. Its proposed fresh data ref is
`refs/heads/ci-v2-authority-audit/derived-parent-state-v2`, expected parentless commit
`af36c01ca02ce6b7d1d101fe9b19e34c852602cc`, generation 0 and no entries. **These objects have not been created remotely.**
Source policies explicitly use expires_at=null: valid until protected replacement
or revocation, with current live projection/token/context checks retained. Keep
512 accepted generations and at most 4096 upstream commits per source transition
as existing work bounds. [Constraint review](CONSTRAINT_REVIEW.md) explains why.

| Supervisor action and purpose | Why authorization is needed | Exact page / operation | Expected approval content or result | Frequency |
| --- | --- | --- | --- | --- |
| Approve final source, Policy, exact planned Genesis and conditional activation together | Actual source ruleset 28927013 requires CODEOWNER @Xiangyu-Hu. This is the one initial policy decision, using GitHub authentication. | [PR #8 Files changed](https://github.com/Xiangyu-Hu/SPHinXsistant/pull/8/files) → Review changes → Approve, authenticated as Xiangyu-Hu. | Use the text below, substituting the current reviewed PR head shown by GitHub. Operator uses the ordinary protected merge with that head and merge_method=merge. No bypass or separate Owner CLI evidence. | One initialization review. Future protected source/Policy changes remain protected; routine corpus maintenance requires no PR review. |
| Verify the existing hosted Writer credential | The retained verifier requires actual Owner actor and triggering actor 37415154 on first-attempt workflow_dispatch, current protected main, main-only automatic Environment and exact existing App scope. GitHub itself generally requires write permission to dispatch; the Owner restriction is this retained initialization safeguard. | After the operator confirms the merge and temporary preparation switch: [Writer Credential Verification](https://github.com/Xiangyu-Hu/SPHinXsistant/actions/workflows/ci_v2_writer_credentials.yml) → Run workflow → main. No inputs. | Return the new run URL. The single automatic Environment job verifies the existing repository Secret, narrow installation/token scope, current rule projection and token revocation. No corpus/Registry/server writes. Do not dispatch upstream maintenance. | Once at initialization; later only credential rotation or exceptional recovery. No routine dispatch or Environment approval. |

Combined PR approval text:

> I approve final PR #8 head HEAD_SHA and initialization manifest
> a499fcf8164e129e11124b97f85757f029a85f9dfd501102bd306b69c799533b, including explicit validity until protected replacement/revocation,
> 512-generation/4096-commit work bounds, unchanged Practical C scientific
> requirements, and the listed Owner-managed governance risks. I approve the
> manifest's exact fresh generation-0 ref and objects. Preserve administrator
> bypass true, both reviewer/branch profiles and minimal Writer scope. After
> protected merge, genuine hosted credential verification, exact external
> binding-plan approval and verified Genesis readback, enable only the three
> Strict routine switches and keep preparation false. No server changes.

No manual Audit job is used to initialize the routine path. Its Environment and
supervisor reviewer remain unchanged for exceptional operations. The later exact
four-Variable binding plan needs approval under the existing provisioner, but the
current user can approve it; this is **not another supervisor-only authorization**.
That plan's actual merge-dependent SHA will be provided after the protected merge.
No unknown plan is preapproved here. See [operator continuation](OPERATOR_CONTINUATION.md).
