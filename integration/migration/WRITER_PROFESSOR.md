# Professor checklist: permanent CI Writer

For the later authorized setup session; nothing has been created or installed.
Use your own device, signed in as **Xiangyu-Hu**. No terminal, PAT or private-key
transfer to the student is needed. The Writer is separate from temporary Setup
App 5923576. Technical rationale and API limits are in WRITER_APP.md. PROFESSOR_SESSION.md
groups the pending Setup update and later Writer actions while keeping key entry
and genuine approvals behind their prerequisites.

1. **Create the App** at [New GitHub App](https://github.com/settings/apps/new):

   | Setting | Value |
   | --- | --- |
   | Name | SPHinXsistant-CI-Writer (choose a short unique suffix if occupied) |
   | Homepage | https://github.com/Xiangyu-Hu/SPHinXsistant |
   | Contents | Read and write |
   | Metadata | Read-only (normally automatic) |
   | Other permissions | No access |
   | Webhook Active, OAuth during installation, Device Flow | All unchecked |
   | Callback URL, Setup URL, webhook URL/secret | Empty |
   | Events | None |
   | Installation availability | Only on this account |

   Click **Create GitHub App**. Copy the numeric **App ID** from its settings;
   share this public ID with the operator, never a key or token.

2. **Install** from that App's **Install App** page: choose **Xiangyu-Hu** ->
   **Only select repositories** -> **SPHinXsistant only** -> **Install**.
   Do not select All repositories. No manually constructed App URL is needed.

3. **Create your private key**: App settings -> **Credentials -> Key pairs ->
   New key** (older UI: Generate a private key). Keep the downloaded PEM in a
   private local folder outside the project. Do not send it to the student.

4. **Once the reviewed repository/workflows and protections are ready**, open
   [Actions secrets](https://github.com/Xiangyu-Hu/SPHinXsistant/settings/secrets/actions)
   -> **New repository secret**. Name: **CI_V2_AUDIT_APP_PRIVATE_KEY**.
   Open the PEM in a local plain-text viewer, copy its complete multiline contents
   including BEGIN/END lines, paste directly into GitHub and click **Add secret**.
   Clear your clipboard; keep the original privately. If that Secret already
   exists, review its ownership/rotation first rather than overwriting it.

Later, approve exact setup/source/policy subjects and the existing audit gate
when requested. A separately reviewed destination workflow can collect and verify
IDs using your Secret without exposing it to the student; that collector is not
deployed yet. You need not manually enter IDs into implementation files. You may
share the installation settings URL as non-secret metadata if needed. Do not run
the historical verifier unchanged: it is pinned to the old repository and App.
Existing Environment bypass confirmations and genuine hosted verification still
apply. Automatic switches stay false until separately accepted.
