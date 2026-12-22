# Existing deployment tools

These are sanitized source copies of the accepted deployment tools, not an installer or a new service. Publishing them does not change the running server. Do not copy examples over the live configuration, rerun initialization or repeat the Share `configure` operation.

Use [README.md](../README.md#7-maintenance-guide) to retrieve the current Share URL and [OPERATIONS.md](../OPERATIONS.md) for renewal, key/model maintenance, recovery and rollback.

## Source-to-installed-path mapping

`$SPHINX_ROOT`, `$SPHINX_PYTHON` and `$SPHINX_NVIDIA_ENV` refer to the private values set in the README. Replace angle-bracket placeholders only in an explicitly authorized deployment copy; `.template` files are not ready-to-run scripts.

| Repository source | Existing installed location / purpose |
|---|---|
| `g2deploy/*.py` at repository root | `$SPHINX_ROOT/releases/application-lite-adaptation/app/g2deploy/`; Application Controller, Lite integration and authenticated native Share. |
| `lite/` at repository root | `$SPHINX_ROOT/consumers/lite-c2aedd76096e`; keep this Python module root isolated from the Application. |
| `service-lite/operation.sh.template` | `$SPHINX_ROOT/service-lite/operation.sh`; existing locked cron entry for `recover` and `update`. |
| `service-lite/service_operation.py.template` | `$SPHINX_ROOT/service-lite/service_operation.py`; default model, existing recovery and Release polling. |
| `service-lite/rollback.py.template` | `$SPHINX_ROOT/service-lite/rollback.py`; existing `pause` and `restore-g0` operations. |
| `service-share-task14-2/share_remote.py.template` | `$SPHINX_ROOT/service-share-task14-2/share_remote.py`; authenticated `readback` and Share-only `rollback`. Its historical `configure` path must not be repeated on the accepted deployment. |
| `bin/with-existing-llm-environment` | `$SPHINX_ROOT/releases/d1-3fed49bc4b99/bin/with-existing-llm-environment`; sources the existing private NVIDIA shell configuration without copying it. |
| `bin/with-existing-reader-environment` | `$SPHINX_ROOT/releases/d1-3fed49bc4b99/bin/with-existing-reader-environment`; reads the existing private read-token file only for Release consumption. |
| `config/application-lite.json.example` | Inert format example for `$SPHINX_ROOT/config/application-lite.json`, not an export or replacement of the enabled live configuration. |
| `service-lite/default-model.json` | Non-secret default model binding used with the same `MODEL` constant in both operational Python tools. |
| `config/nvidia.env.example` | Format and approved defaults only; contains no API key. Keep the actual file private, owned by the deployment account, mode `0600`. |
| `service-lite/crontab.template` | Records existing minute recovery, `@reboot` recovery and 15-minute Release polling. Do not replace unrelated cron entries. |

Share renewal uses the existing locked Controller procedure in [OPERATIONS.md](../OPERATIONS.md#1-restore-gradio-share-access); no separate renewal command or automatic public-tunnel monitor is implemented.

## Existing files reused without duplication

The production repository already contains `scripts/aggregate_user_testing_feedback.py`, `scripts/export_user_testing_session_md.py` and their `src/user_testing_origin.py` dependency. They run from `$SPHINX_APP/scripts/` with `--user-testing-root "$SPHINX_ROOT/feedback"` as shown in the README. No weekly reporting cron job is installed.

Application dependencies remain in `configs/gradio_research_requirements.txt`; Lite consumer dependencies remain in `lite/configs/gradio_research_requirements.txt`, with native construction requirements separately in `lite/configs/lite_construction_requirements.txt`. Reuse the accepted native Python 3.12 runtime; publication does not install or upgrade dependencies and does not change ARM64/QEMU construction.

## Preserve private operational bindings

Keep the existing Share auth file, `service-share-task14-2/baseline.json`, source identities, operation locks, saved launch specifications and G0 archive private and unchanged. They are required by the installed helpers but are not public configuration templates. Substitute `<private-relative-g0-spec-path>` with the existing archived-spec path only in a private deployment copy. An inert example cannot recreate this saved recovery state. The original G0 remains local-only.

The Share helper's historical setup references its private `source-identities.json`, payload and backups. These are not a second installer to run after publication. Changing installed operational files can invalidate baseline hashes; follow the existing coordinated maintenance instructions rather than substituting a template over them.

Authentication is implemented; server-side enforcement of fixed Model/Base URL values is not. Retain the README's trusted-academic-user restriction and default-settings notice. Submission write authentication and Expert Collection remain pending. Key rotation, permanent model replacement, manual expired-tunnel renewal, forced worker-exit recovery and actual reboot recovery remain unverified as described in OPERATIONS.md and the delivery evidence.
