# Operator continuation after genuine initial Owner input


1. Validate the returned observations with the existing credential/runtime
   validators. Materialize only the five proposed production config changes plus
   the genuine observation files. Set provisioning_verified=true and the actual
   credential observation pin only when their existing checks are satisfied.
2. Recompute native contracts from the completed resource inputs. Preserve all
   five scientific fingerprints. Bind the actual Root Registry/reference,
   runtime observation, source/scheduled policy byte hashes and disabled application
   deployment adapter. Keep the Root's historical orchestration identity separate
   from the new native execution contract; do not rewrite historical qualification.
3. Use derived_parent_registry.genesis() and serialize() to compute the fresh
   parentless data Genesis, using the existing canonical Git object recipe. Its
   expected SHA may be computed before creation; label it planned until actual
   remote readback. The scope excludes genesis_sha, avoiding a hash cycle. Put the
   exact tree/commit/ref request bodies and expected SHAs in the final review
   manifest, then seal source and policies in the final PR #8 head.
4. Request the single combined review above after all source changes are present.
   Do not request approval now and then invalidate it with the observation commit.
   Use a normal **merge commit**, preserving reviewed Root revision cfe7fab as an
   ancestor. Squashing/rebasing would break that existing root-revision binding.
   After approval the operator may call PUT /repos/Xiangyu-Hu/SPHinXsistant/pulls/8/merge
   with sha=the_exact_approved_head and merge_method=merge; preserve the source branch.
   Verify actual main/tree, required review and ancestry. A test merge SHA is not
   the actual protected merge.
5. Recompute final contracts in the exact protected checkout. Serialize external
   deployment JSON with the actual protected merge SHA, without embedding that
   SHA into its own source commit. The current placeholders are deliberately
   non-loadable and grant no execution authority.
6. Prepare one fresh existing provisioning plan for only the four missing authority
   Variables named in binding-templates.json. Keep configure_writer=false and
   writer_secret_required=false: no resource/Secret recreation or App preflight.
   All four switches remain false in this binding plan. Exact-plan approval is
   still required by provision.apply; the current operator/user can supply it.
   **It is not a supervisor-only action.** The exact SHA is unknowable until the
   genuine observations, approved policies and actual protected merge exist.
   Present that concrete plan then; do not ask for approval of placeholders.
7. Once the source and binding plan are approved, temporarily set only
   PARENT_AUTHORITY_WRITER_PREPARATION_ENABLED=true for actions 3-4. Keep the three
   routine switches false. No optional manual transition/archive/registration
   workflow is enabled. Return the preparation switch to false after the run,
   including on failure. Validate both actual matrix results and revoked-token
   evidence; Secret-name presence or a green conclusion alone is insufficient.
8. Under the existing approved Writer, create only the reviewed data tree,
   parentless commit and new ref refs/heads/ci-v2-authority-audit/derived-parent-state-v2
   using POST /git/trees, POST /git/commits and POST /git/refs in this repository.
   Stop if that ref already exists or any write outcome is uncertain; never force,
   delete, overwrite or blindly repeat it. Verify every expected object and use
   the existing consume() to confirm generation=0, entries=[] and the original
   selected Root. Never import the old test G1 or completed Audit transaction.
9. No separate initial R4/manual Audit Genesis or manual transition is required.
   automatic_writer.protocol initializes its own transaction Audit when an actual
   admitted scheduled Candidate needs one. Do not create speculative Audit state.
10. After all prerequisite readbacks pass, enable only CONTINUOUS_CONSTRUCTION_ENABLED,
    CONTINUOUS_PUBLICATION_ENABLED and AUTOMATIC_LIFECYCLE_ENABLED, then read back
    all four switches. The prior user authorization and combined initial policy
    approval cover this conditional activation; do not add a per-update approval.
    Observe the existing daily 06:17 UTC schedule (07:17 CET in December). Distinguish
    NO_UPDATE, scientific rejection, publication, Audit completion, advancement
    and subsequent reuse. No manual smoke run is scheduled by this package.

Application deployment adapter remains disabled. No remote server operation,
new dependency installation, paid runner or provider call is part of preparation.
The repository is public; ubuntu-24.04-arm is an existing standard runner.
Routine maintenance remains autonomous within its reviewed bounds. Policy
expiry/capacity changes or genuinely uncertain state are exceptional operations.

Official behavior references:

- [Stale review dismissal and protected reviews](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets).
- [Workflow dispatch API](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event).
- [Reviewing the existing Environment job](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments).
- [Standard public-repository runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).
