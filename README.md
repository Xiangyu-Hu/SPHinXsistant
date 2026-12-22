# SPHinXsistant

Repository-grounded assistance for **SPHinXsys** and **SPHinXsim**, with a Gradio interface, persistent Feedback and automated corpus maintenance.

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [System Architecture](#2-system-architecture)
3. [User Guide](#3-user-guide)
4. [Feedback Collection and Reporting](#4-feedback-collection-and-reporting)
5. [Expert-Grounded Answering Skill](#5-expert-grounded-answering-skill)
6. [Automated Corpus Maintenance](#6-automated-corpus-maintenance)
7. [Maintenance Guide](#7-maintenance-guide)

## 1. Project Overview

SPHinXsistant helps professors, researchers, developers and invited testers explore the [SPHinXsys](https://github.com/Xiangyu-Hu/SPHinXsys) and [SPHinXsim](https://github.com/Xiangyu-Hu/SPHinXsim) repositories. It answers questions about code, installation, configuration and simulation workflows using retrieved repository evidence.

The assistant distinguishes C++ simulation-library APIs from higher-level Python tooling and configuration workflows. Answers include source references and corpus provenance so users can inspect the relevant implementation and version.

This is an academic assistance tool. Check cited sources before relying on an answer for engineering or scientific conclusions.

## 2. System Architecture

```mermaid
flowchart LR
    U[SPHinXsys and SPHinXsim] --> C[GitHub CI V2-Lite construction and validation]
    C --> R[Published Lite Release package]
    R --> V[Remote isolated ReleaseConsumer verification]
    V --> K[Versioned JSONL corpus storage]
    K --> X[Existing Controller activation and recovery]
    X --> A[Gradio Application and BM25 retrieval]
    T[Authenticated browser tester] --> A
    A --> L[NVIDIA-hosted LLM]
    L --> A
    A --> E[Answer, sources and provenance]
    A --> F[Server-side Feedback JSONL]
    F --> M[Manual aggregation and Markdown export]
    M --> H[Human review]
```

CI V2-Lite constructs and validates the repository corpus on GitHub, then publishes accepted Releases. The remote Consumer verifies and stages a Release before the Controller activates it. GitHub construction and remote activation are separate operations.

The Application uses **BM25 retrieval** over JSONL corpus records and an **NVIDIA-hosted LLM** to generate evidence-grounded answers. Gradio presents answers, sources and provenance. Feedback remains on the server for aggregation, export and human review; it does not automatically alter the corpus or train the model.

## 3. User Guide

1. **Obtain the Share URL.** Ask an authorized operator for the current address and your Gradio login details.
2. **Open and log in.** Open the URL in a browser, enter the privately supplied username and password, and sign in.
3. **Enter your Tester ID.** In **Tester ID**, enter the label assigned for your evaluation. Do not leave the default `local_tester` value.
4. **Ask a question.** Type your question in **Question** and click **Ask**. Wait for the status to show completion. For example:

   > What should I do if cl is not found when building SPHinXsim on Windows?

5. **Review the result.** Read the answer and check **Sources** for file paths and line references. Open **Retrieved Evidence** to inspect the supporting excerpts.
6. **Adjust retrieval if needed.** Open **Advanced Settings** and move the **Top-K** slider to change how many source records are retrieved. The default is `5`, with a range of `1`–`10`. Click **Ask** again to generate an answer using the new setting.
7. **Save Feedback.** Click **Helpful**, **Needs review** or **Suggest correction** below the answer. Use the Feedback steps below.

Browser testers do not need a GitHub account, personal NVIDIA API key, local installation or SSH access. If the Share URL stops working, ask an operator for the current address.

**Security:** keep the default Model and Base URL unchanged. Changing the Base URL may expose server-side API credentials. Access should be limited to trusted academic users.

### Helpful

After receiving an answer, click **Helpful** below it. Check the Feedback confirmation message to confirm that the rating was saved.

### Needs Review

1. Click **Needs review** below the answer.
2. In the **Needs review feedback** form, select a **Feedback category**.
3. Enter a comment if you want to explain the issue.
4. Click **Save review** and check the confirmation message.

### Suggest Correction

1. Click **Suggest correction** below the answer.
2. Enter your proposed correction in the **Suggested correction** field.
3. Click **Save correction** and check the confirmation message.

## 4. Feedback Collection and Reporting

### Submission availability

Submission is currently unavailable because authorized server-side GitHub write authentication has not been configured. **Feedback is saved independently on the server.** Questions, answers and associated Feedback can be manually collected at regular intervals using **Feedback Aggregation** and **Markdown Export**, as described below.

### Administrator setup

An authorized administrator should first connect and set the deployment-path variables in [Maintenance Guide](#7-maintenance-guide). **Run every command below inside that remote SSH session.** No local project checkout, GitHub write credential or LLM request is needed for reporting.

### Collect saved Feedback

List the tester directories, then locate their saved sessions:

```bash
find "$SPHINX_ROOT/feedback" -mindepth 1 -maxdepth 1 -type d \
  ! -name review_batches ! -name markdown_exports ! -name '.*' -print
find "$SPHINX_ROOT/feedback" -mindepth 2 -maxdepth 2 -type f \
  -name 'session_*.jsonl' -print
```

To inspect stored questions, answers and Feedback privately, replace the placeholder with an absolute session path from the listing:

```bash
SPHINX_SESSION='<absolute-session-path-from-the-listing>'
sed -n '1,5p' "$SPHINX_SESSION"
```

### Generate Feedback Aggregation reports

Run this command to collect unreviewed Needs Review items and records containing suggested corrections:

```bash
"$SPHINX_PYTHON" -s -B "$SPHINX_APP/scripts/aggregate_user_testing_feedback.py" \
  --user-testing-root "$SPHINX_ROOT/feedback" --only-unreviewed
```

The command prints the selected count and paths to the **JSONL** and **Markdown** review batches. They are saved in `$SPHINX_ROOT/feedback/review_batches/`. Aggregation does not mark items reviewed; later runs may include the same unresolved Feedback.

### Export questions, answers and Feedback to Markdown

**Export all normal tester sessions:**

```bash
"$SPHINX_PYTHON" -s -B "$SPHINX_APP/scripts/export_user_testing_session_md.py" \
  --user-testing-root "$SPHINX_ROOT/feedback" --all-sessions
```

**Export one tester:** replace the placeholder with the actual directory name listed in step 4.

```bash
SPHINX_TESTER='<actual-tester-directory-name>'
"$SPHINX_PYTHON" -s -B "$SPHINX_APP/scripts/export_user_testing_session_md.py" \
  --user-testing-root "$SPHINX_ROOT/feedback" \
  --input-dir "$SPHINX_ROOT/feedback/$SPHINX_TESTER"
```

**Export one session:** use the `SPHINX_SESSION` path selected in step 4.

```bash
"$SPHINX_PYTHON" -s -B "$SPHINX_APP/scripts/export_user_testing_session_md.py" \
  --user-testing-root "$SPHINX_ROOT/feedback" --session "$SPHINX_SESSION"
```

Each session report contains its questions, answers, Feedback and sources. Reports are saved under `$SPHINX_ROOT/feedback/markdown_exports/<tester_id>/<session_id>.md`. Keep `--user-testing-root` in these commands so they read the production Feedback directory.

### Locate and view generated reports

List the review batches and session Markdown exports:

```bash
find "$SPHINX_ROOT/feedback/review_batches" -maxdepth 1 -type f -print
find "$SPHINX_ROOT/feedback/markdown_exports" -type f -name '*.md' -print
```

Select a Markdown path from the listing, then read the report in the remote terminal:

```bash
SPHINX_REPORT='<actual-markdown-report-path>'
sed -n '1,200p' "$SPHINX_REPORT"
```

An administrator can repeat this collection and review process regularly, for example weekly. No weekly reporting job is configured. Keep session data and generated reports private; do not publish them in the GitHub repository.

**The records associated with `delivery_tester` and `local_tester` were generated for development and deployment verification and should be excluded from formal scientific evaluation.**

All-session Markdown export automatically excludes `local_tester`, but may include `delivery_tester`. Exclude both from formal evaluation while preserving the existing records unchanged.

## 5. Expert-Grounded Answering Skill

The **Expert-Grounded Answering Skill is implemented and integrated** with repository-grounded answering. The existing skill can be enabled once suitable Feedback and corrections collected during user testing have been reviewed and approved by domain experts. The production collection is not yet configured; ordinary tester Feedback does not automatically become expert-approved knowledge.

## 6. Automated Corpus Maintenance

CI V2-Lite detects upstream changes, constructs and validates the corpus, and automatically publishes accepted Lite Releases. The remote Consumer verifies a new Release before staging it; the Controller then activates the corpus through a controlled worker restart.

| Operation | Schedule |
|---|---|
| GitHub CI V2-Lite | Twice per month, `17 3 1,15 * *` — the first and fifteenth at 03:17 UTC; GitHub execution can be delayed. |
| Remote Release polling | Every 15 minutes. |
| Application recovery check | Every minute. |
| Server-start recovery | Existing user-cron `@reboot` entry. |

An unchanged accepted corpus requires no repeated package download or worker restart. A new corpus can restart the worker and change the Share URL. Routine maintenance does not require the student's computer or an open SSH session.

On **22 December 2026**, the operator independently observed a newer corpus activated without manual deployment, retrieved the changed Share URL from macOS, and successfully used the public interface. This provides practical verification of the unattended maintenance workflow. Actual reboot and unexpected worker-exit recovery remain untested. Historical Strict CI source is preserved; Lite is the active maintenance system.

The revised workflow schedule takes effect on GitHub after publication. The first-and-fifteenth schedule is not an exact fourteen-day interval; remote polling and recovery schedules remain unchanged.

## 7. Maintenance Guide

### 7.1 Remote Server Connection

From your **local terminal**, connect using the privately supplied, authorized deployment account and host:

```bash
ssh -o StrictHostKeyChecking=yes '<authorized-account>@<server-host>'
```

Use established host trust; do not disable host-key checking. Gradio login does not grant SSH access.

### 7.2 Deployment Environment Setup

In the **remote SSH session**, replace the three placeholders with the existing installation's absolute paths supplied privately, then run:

```bash
umask 077
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP LD_PRELOAD
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export SPHINX_ROOT='<private-absolute-production-root>'
export SPHINX_PYTHON='<existing-native-python-executable>'
export SPHINX_NVIDIA_ENV='<existing-private-nvidia-environment-file>'
export SPHINX_APP="$SPHINX_ROOT/releases/application-lite-adaptation/app"
export SPHINX_LLM_LOADER="$SPHINX_ROOT/releases/d1-3fed49bc4b99/bin/with-existing-llm-environment"
export SPHINX_FEEDBACK_ROOT="$SPHINX_ROOT/feedback"
```

### 7.3 Retrieve the Current Gradio Share URL

Run in the **same remote SSH session**:

```bash
"$SPHINX_LLM_LOADER" "$SPHINX_NVIDIA_ENV" "$SPHINX_PYTHON" -s -B \
  "$SPHINX_ROOT/service-share-task14-2/share_remote.py" readback
```

### 7.4 Locate the Current URL

Look for `status: TASK14_2_AUTHENTICATED_SHARE_TECHNICAL_ACCEPTANCE_PASS` and copy the HTTPS address in `share_url`. A URL in an error or pending result may be stale. If the operation lock is busy, wait for the current operation to finish and read back again.

### 7.5 Open and Verify Access

Open the URL in a browser and log in using the privately supplied Gradio credentials. Confirm that the Application opens successfully.

The Share URL may change following an automatic corpus update or Application restart. Repeat these steps to retrieve the current address. If this does not restore access, see [OPERATIONS.md](OPERATIONS.md) for troubleshooting and detailed maintenance procedures.
