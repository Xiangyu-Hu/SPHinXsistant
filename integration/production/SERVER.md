# Server deployment using the existing Controller

No server operation occurred in Final Integration B. Q7 proved a remote trial,
not persistence after all SSH sessions close or after reboot. Use separate source,
state, corpus, feedback and private configuration paths; preserve the old trial.

1. Inspect actual architecture, Python, available service manager/persistence,
   listeners, free disk and legacy hooks without stopping anything. Use a
   user-owned installation root if /srv is not writable; do not require sudo
   merely to create application directories. Verify the approved source-only
   package and hashes. Application and exact CI execution checkouts remain
   distinct. Keep rollback application directories immutable.
2. Reuse accepted native application dependencies. Strict scientific execution
   remains Python 3.12.3/aarch64/hash seed 0 with the exact parser/chunker/runtime
   contract. On the existing x86 trial host, reuse the accepted QEMU wrapper/runtime
   only after rebinding actual source/config/hash pins. Q7's 14400-second budget is
   per Selector invocation; two-selection updates can take hours. Preserve the
   native application startup budget. Do not assume a new-generation timing bound.
3. Fill config.template.json with actual approved destination bindings, source
   paths, interpreter, ports and probes. The template is deliberately inert.
   Configure SPHINX_FEEDBACK_ROOT outside versioned application directories.
   Optionally configure a separate SPHINX_SUBMISSION_CHECKOUT; absence must leave
   local answering/feedback/export usable. Do not give the app a Writer key or
   CI write token. Capture authorized provider variables in an owner-readable
   private EnvironmentFile; the read credential belongs only to the update/
   Selector process. No real model call is part of local B acceptance.
4. Run existing preflight and explicitly authorized start-initial against the
   verified destination Root. Initially automatic_updates_enabled=false. Do not
   adopt an arbitrary running server or edit service-state.json by hand.
5. Install the reviewed user service and update timer examples below only with
   server authorization. Render placeholders using actual paths and allocate
   ports after conflict inspection. A system service or user linger/persistence
   may need administrator approval. Q7's nohup/setsid does not replace this.
6. Start the foreground saved-spec supervisor AFTER initial activation. It calls
   only recover, preserving the previous verified corpus. The separate update
   timer calls the ordinary update CLI behind its existing lock and authority.
   Keep the timer disabled until corpus-update acceptance is authorized.
7. Verify source/corpus/metadata/Expert identity and real HTTP. Stop/restart the
   owned worker and supervisor; prove no duplicate, saved-spec restoration,
   previous-version retention and rollback. Then verify all SSH sessions can
   disconnect and perform an approved reboot test. Verify an update service
   exiting does not kill its detached replacement worker. Test disk/credential/
   network failure while the last accepted corpus stays available.
8. Approve access/proxy/TLS cutover only after independent health/acceptance.
   Back up persistent state, immutable corpus/spec/metadata/QA assets and feedback
   together. Keep the prior app/corpus available; no automatic cleanup of evidence.

The unit examples use KillMode=process because the existing Controller owns
detached workers and a separate one-shot update can launch the next worker.
Default control-group cleanup on a one-shot update could otherwise kill that
replacement. The supervisor's normal shutdown stops only the currently owned
worker through the Controller. This exact service-manager behavior requires
actual host acceptance; it is not established by local pidfd/HTTP tests.

Commands after configuration/authorization:

```bash
python -B -m g2deploy.cli --config /private/app.json status
python -B -m g2deploy.cli --config /private/app.json recover
python -B scripts/serve_verified_application.py --config /private/app.json
python -B -m g2deploy.cli --config /private/app.json update
python -B -m g2deploy.cli --config /private/app.json rollback
```

Recovery requires execution_enabled=true and a previously VERIFIED saved state.
It performs no Selector call and grants no right to activate new corpus bytes.
Expired update authority blocks future updates, not recovery of unchanged already
accepted local serving material. RESTARTING/STATE_UNCERTAIN stays a reconciliation
case. Same-port Controller replacement has bounded downtime; no zero-downtime
claim is made.

The foreground process exits if a live health probe fails unexpectedly. A worker
can die between its ownership check and HTTP probe; Restart=on-failure then
re-enters saved-spec recovery. Administrative stop/update operations must hold
the existing transaction lock. Local tests cover that locked stop and foreground
recovery; actual service-manager crash recovery remains a server acceptance check.
