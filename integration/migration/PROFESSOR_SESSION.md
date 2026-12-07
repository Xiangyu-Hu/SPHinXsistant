# Consolidated professor session

Use your own browser signed in as Xiangyu-Hu. No terminal, PAT or private-key
transfer to the student is required. This checklist is preparation, not approval
to execute remote changes. Temporary Setup and permanent Writer are different Apps.

## Can be grouped in the next approved browser session

1. Open the installed temporary Setup App permission review:
   https://github.com/settings/installations/185841688
   Verify App SPHinXsistant-Repository-Setup, only SPHinXsistant selected, and
   approve the pending Contents read/write update. Other permissions remain the
   already reviewed grant. Stop for extra repositories or unexpected changes.
   This approval updates an existing installation; do not reinstall the App.
   Registration changing alone has not approved it. The operator then verifies
   actual grant and exact branches read-only before a separately authorized cutover.
2. When the reviewed permanent Writer setup is ready, follow WRITER_PROFESSOR.md:
   create a private professor-owned SPHinXsistant-CI-Writer with only Contents
   read/write and Metadata read; all other permissions/events/OAuth/webhooks off.
   Install Only select repositories -> SPHinXsistant only. This can share the
   browser session with step 1, but it is a distinct registration/installation.
3. Share only its public numeric App ID. Do not send the PEM, a token, personal
   credentials or private screenshots. An optional installation settings URL/ID
   is non-secret, but the operator must independently verify it later.

## Requires later verified prerequisites

4. Once exact trusted main-bound verification source, protected Environments and
   rulesets have been reviewed, generate/retain the Writer PEM on your device and
   paste the complete multiline PEM directly into GitHub Actions Secret
   CI_V2_AUDIT_APP_PRIVATE_KEY. Never use the Setup key. A pre-existing Secret
   requires reviewed ownership/rotation; never overwrite it blindly. Do not
   provision the key for an unprotected ID-discovery/bootstrap workflow.
5. Review the exact destination source, observed resource IDs, governance/policy
   subjects and renewed validity period. Complete genuine Owner approvals and
   the approved hosted credential-verification Environment gates. Disable
   administrator bypass in each required Environment UI if live verification
   still finds it enabled (up to two saves). Keep the existing review profile;
   do not add per-update approval to the automatic writer as a substitute.

The operator prepares the source/configuration packet and collects supported
public IDs automatically on a trusted approved runner later. The current frozen
verifier is pinned to old IDs and must not be run unchanged. A safe successor
collector is not deployed yet, and no Run workflow button is promised now.

Steps 4-5 cannot be assumed complete in the initial browser visit: real resource
IDs, cutover, reviewed source/contracts and genuine approval subjects must exist.
All four automation Variables remain false. No policy is automatically extended
past its current 2026-12-09 expiry. No repeat initial Setup authorization is needed.
