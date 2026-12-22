# Operations and Troubleshooting

These procedures are for authorized administrators. First follow [Remote Server Connection](README.md#71-remote-server-connection) and [Deployment Environment Setup](README.md#72-deployment-environment-setup). Run the commands below inside that remote SSH session. No local project checkout is required.

Arrange account access/ownership with the server owner; do not use or distribute the student's personal password. Keep server addresses, private paths, credentials and actual Feedback outside the public repository. Do not repeat installers, initialization or bootstrap for routine maintenance.

The Application uses loopback ports **7863** (Gradio) and **7864** (health). Persistent configuration is under `$SPHINX_ROOT/config/`; corpus, state and Feedback are under `corpora/`, `state/` and `feedback/`. Existing service helpers are under `service-lite/` and `service-share-task14-2/`.

Use the existing [Share URL readback](README.md#73-retrieve-the-current-gradio-share-url) before changing the service. It checks local health and authenticated public access without an LLM request or restart. Expect `public_access.authenticated_config: PASS`, `public_access.unauthenticated_config: DENIED_401` and `llm.live_and_saved_defaults_match: true`. If only login fails, confirm the approved credentials privately.

## 1. Restore Gradio Share Access

Cron checks **local** Application health, not public tunnel availability. Manual public readback detects external failure but does not renew the tunnel. A healthy local worker can therefore remain running after public Share fails.

If the correct URL still fails while local health is verified, an authorized operator can use this Controller-owned same-spec restart. It briefly interrupts service and can change the URL. **This manual renewal procedure has not yet been exercised.**

Run inside the **remote SSH session**, after completing [Deployment Environment Setup](README.md#72-deployment-environment-setup):

```bash
"$SPHINX_LLM_LOADER" "$SPHINX_NVIDIA_ENV" "$SPHINX_PYTHON" -s -B - <<'PYRENEW'
import fcntl, json, os, sys, time
from pathlib import Path
root = Path(os.environ['SPHINX_ROOT'])
service = root / 'service-lite'
sys.path.insert(0, str(root / 'releases/application-lite-adaptation/app'))
sys.path.insert(0, str(service))
from g2deploy.common import read, lock, require
from g2deploy.controller import RestartController, startup_env
from service_operation import default_environment
try:
    default_environment()
    with (service / 'operation.lock').open('a') as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with lock(root / 'state'):
            controller = RestartController(root / 'state')
            state = controller.load()
            handle = state['active']
            spec = read(handle['spec_file'])
            before = controller.health(handle)
            require(spec['identity']['kind'] == 'LITE_RELEASE', 'ACTIVE_LITE_REQUIRED')
            require(spec.get('gradio_access', {}).get('share') is True,
                    'SAVED_AUTHENTICATED_SHARE_REQUIRED')
            require(spec['startup_environment'].get('LLM_MODEL') == os.environ['LLM_MODEL'],
                    'MODEL_BINDING_CHANGED')
            startup_env(spec)
            controller.stop(handle)
            recovered = controller.recover()
            proof = controller.health(controller.load()['active'])
            require(proof['identity'] == before['identity']
                    and proof['corpus_sha256'] == before['corpus_sha256']
                    and proof['records'] == before['records'], 'RECOVERED_CORPUS_MISMATCH')
            deadline = time.monotonic() + 120
            while not proof.get('share_url') and time.monotonic() < deadline:
                time.sleep(3)
                proof = controller.health(controller.load()['active'])
            print(json.dumps({
                'status': 'LOCAL_APPLICATION_RECOVERED_PUBLIC_READBACK_REQUIRED',
                'recovery_status': recovered['status'],
                'pid': proof['pid'], 'records': proof['records'],
                'share_url': proof.get('share_url'),
                'public_reachability': 'NOT_CHECKED_BY_THIS_RESTART',
                'model_requests': 0}))
except Exception as error:
    print(json.dumps({'status': 'MAINTENANCE_STOPPED_PRESERVE_STATE',
                      'exception_type': type(error).__name__,
                      'automatic_retry': False, 'model_requests': 0}))
    raise SystemExit(1) from None
PYRENEW
```

This uses the existing locks and owned-process checks, preserving the current corpus, model, authentication, Feedback and cron settings. Ordinary recovery leaves a healthy worker running; activation of an identical specification may also avoid a restart.

Then run the [Share URL readback](README.md#73-retrieve-the-current-gradio-share-url) to verify the new external URL before distributing it. If public access still fails but local health is good, preserve the worker and diagnostics rather than repeatedly restarting: a tunnel-provider/network outage may be the cause. Stop if the Controller state is uncertain or the local Application is unhealthy.

## 2. Update the NVIDIA API Key

If answering reports authentication failure while the interface remains healthy:

1. Privately edit only `LLM_API_KEY` in the existing `$SPHINX_NVIDIA_ENV` file. Preserve shell syntax, ownership, mode `0600`, Base URL and other assignments. Never put the key into command arguments, chat, source or public settings.
2. Use the same-spec restart in [Restore Gradio Share Access](#1-restore-gradio-share-access). The running worker does not hot-reload its environment; ordinary healthy-worker recovery does not refresh the key.
3. Retrieve the new Share URL and verify defaults. Readback compares loaded/live keys in memory without printing them; it does not test NVIDIA acceptance. Confirm provider functionality through an authorized real question when appropriate.

Key rotation/reload has not yet been exercised. There is no automatic model fallback.

## 3. Change the Default LLM Model

A persistent model change requires coordinated updates, not just one JSON edit:

| Existing file below `$SPHINX_ROOT` | Required update |
|---|---|
| `service-lite/default-model.json` | Set `LLM_MODEL` to the approved replacement identifier. |
| `service-lite/service_operation.py` | Set the existing `MODEL` constant to the same value. |
| `service-share-task14-2/share_remote.py` | Set its existing `MODEL` expectation to the same value. |
| `service-share-task14-2/baseline.json` | Preserve the historical baseline privately, then update the accepted `service.service_files` hashes for the changed adapter/default file. Keep unrelated bindings intact. |

Under the existing service and Controller locks, retain prior files for reversal and activate a **copy** of the current specification with the replacement model:

```python
requested = {**spec, 'startup_environment': {
    **spec['startup_environment'], 'LLM_MODEL': replacement_model}}
result = controller.activate(requested)
```

This is an existing Controller API excerpt, not a new CLI command. Obtain `controller` and `spec` using the locked setup in [Restore Gradio Share Access](#1-restore-gradio-share-access), then use activation instead of its unchanged-spec stop/recovery step. Keep the key loader, Base URL, corpus, Feedback and Share settings unchanged; do not edit saved launch specifications in place.

Changing only the JSON can cause `DEFAULT_MODEL_CONFIGURATION_CHANGED`; changing only the legacy model assignment in the NVIDIA file is overridden by the service adapter. Verify live/saved/UI defaults with the consistently updated readback. If activation fails, retain the receipt and restore consistent prior bindings rather than repeatedly restarting. **Permanent-model replacement has not yet been exercised.**

## 4. Application Recovery

In the **remote SSH session**:

```bash
bash "$SPHINX_ROOT/service-lite/operation.sh" recover
```

The existing wrapper loads credentials and checks the saved worker. It keeps a healthy worker running and can recover an absent worker from its saved verified specification. If an update holds the lock, recovery can skip; use readback to establish actual state.

Inspect existing sanitized receipts when needed:

```bash
sed -n '1,20p' "$SPHINX_ROOT/service-lite/last-recover.json"
sed -n '1,20p' "$SPHINX_ROOT/service-lite/last-update.json"
```

A live-but-unhealthy worker is reported rather than forcibly recycled. Stop for reconciliation on `RESTARTING`, `STATE_UNCERTAIN`, `RECONCILIATION_REQUIRED`, failed rollback, ownership mismatch or occupied ports. Do not delete locks, overwrite Controller state or terminate arbitrary PIDs.

## 5. Pause Updates and Rollback

These are optional administrator actions, not routine startup steps. Use the existing remote session and loader.

Disable Share while retaining the current corpus and automatic updates:

```bash
"$SPHINX_LLM_LOADER" "$SPHINX_NVIDIA_ENV" "$SPHINX_PYTHON" -s -B \
  "$SPHINX_ROOT/service-share-task14-2/share_remote.py" rollback
```

Pause automatic corpus replacement while retaining minute and server-start recovery:

```bash
"$SPHINX_LLM_LOADER" "$SPHINX_NVIDIA_ENV" "$SPHINX_PYTHON" -s -B \
  "$SPHINX_ROOT/service-lite/rollback.py" pause
```

Restore archived G0 only when an explicit return to the original deployment is required:

```bash
"$SPHINX_LLM_LOADER" "$SPHINX_NVIDIA_ENV" "$SPHINX_PYTHON" -s -B \
  "$SPHINX_ROOT/service-lite/rollback.py" restore-g0
```

G0 restoration pauses updates and activates a copy of the archived specification with the working model default. Original G0 remains unchanged and is **local-only**, without authenticated public Share. The Controller's moving previous slot is not guaranteed to be G0. Preserve backups and earlier corpus versions; do not manually rewrite state or rerun installers. Historical G0 restoration and deliberately induced failure rollback have not been re-tested for the current deployment.
