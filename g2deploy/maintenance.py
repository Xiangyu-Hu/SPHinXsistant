"""Explicit application-only maintenance on the existing locked lifecycle.

No cache, alternate authority or token minting. All live scientific/governance
checks still run in the unchanged trusted CI selector twice.
"""
import hashlib
import json
from pathlib import Path
import re
import tempfile
from .common import require, digest, read, atomic
from . import expert

AUTHORIZATION = 'MAINTAIN APPLICATION ONLY'


def identity(files):
    return 'sha256-' + hashlib.sha256(json.dumps(files, sort_keys=True,
        separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def verify_source(source, project):
    root = Path(project)
    require(root.is_absolute() and root.resolve(strict=True) == root
            and not any(p.is_symlink() for p in (root, *root.parents)), 'APPLICATION_ROOT_INVALID')
    require(source['identity'] == identity(source['files']), 'APPLICATION_IDENTITY_INVALID')
    require(source['files'], 'APPLICATION_IDENTITY_INVALID')
    for name, entry in source['files'].items():
        require(isinstance(name, str) and not name.startswith('/')
                and all(x not in ('', '.', '..') for x in name.split('/')), 'APPLICATION_SOURCE_PATH_INVALID')
        p = root/name
        require(p.is_file() and not any(v.is_symlink() for v in (p, *p.parents)), 'APPLICATION_SOURCE_PATH_INVALID')
        require(digest(p) == entry['sha256'] and p.stat().st_mode & 0o777 == entry['mode'],
                'APPLICATION_SOURCE_CHANGED')
    for p in root.rglob('*'):
        require(not p.is_symlink(), 'APPLICATION_SOURCE_PATH_INVALID')
        if p.is_file() and (p.suffix in ('.py', '.pyc', '.pth', '.so', '.pyd', '.zip')
                           or p.name in ('sitecustomize', 'usercustomize')):
            require(p.relative_to(root).as_posix() in source['files'], 'UNBOUND_APPLICATION_CODE')
        require(p.suffix != '.pth' and not any(p.name == n or p.name.startswith(n+'.')
                for n in ('sitecustomize', 'usercustomize')), 'UNBOUND_STARTUP_CODE')


def bundle(root, expected):
    root = Path(root)
    require(isinstance(expected, str) and re.fullmatch('[0-9a-f]{64}', expected), 'APPROVED_MANIFEST_REQUIRED')
    p = root/'evidence/candidate-manifest.json'
    require(p.is_file() and not p.is_symlink() and digest(p) == expected, 'APPROVED_MANIFEST_MISMATCH')
    m = read(p)
    require(m['remote_root'] == str(root), 'APPLICATION_BUNDLE_ROOT_MISMATCH')
    files = {name: {k: v[k] for k in ('sha256', 'mode')} for name, v in m['source_inventory'].items()}
    source = {'identity': identity(files), 'files': files}
    verify_source(source, root/'app')
    for name, entry in m['external_files'].items():
        require(not name.startswith('/') and all(x not in ('', '.', '..') for x in name.split('/')),
                'APPLICATION_BUNDLE_PATH_INVALID')
        p = root/name
        require(p.is_file() and not any(x.is_symlink() for x in (p, *p.parents))
                and digest(p) == entry['sha256'] and p.stat().st_mode & 0o777 == entry['mode'],
                'APPLICATION_BUNDLE_CHANGED')
    binding = read(root/'evidence/source-binding.json')
    require(binding['schema_version'] == 1 and binding['root'] == str(root/'app')
            and binding['files'] == files, 'APPLICATION_BINDING_MISMATCH')
    return source


def current_candidate(settings):
    require(settings.get('_maintenance_authorization') == AUTHORIZATION, 'APPLICATION_MAINTENANCE_NOT_AUTHORIZED')
    config = settings.get('application_maintenance', {})
    require(isinstance(config, dict) and config.get('enabled') is True, 'APPLICATION_MAINTENANCE_DISABLED')
    project = Path(settings['app_checkout'])
    source = bundle(project.parent, settings.get('_approved_manifest'))
    path = Path(settings['_config_path'])
    require(path.resolve() == project.parent/'configs/qemu-trial.json', 'MAINTENANCE_CONFIG_LOCATION_MISMATCH')
    require(read(path) == {k: v for k, v in settings.items() if not k.startswith('_')},
            'MAINTENANCE_CONFIGURATION_CHANGED')
    return source


def previous_source(settings, old_spec, new_source):
    project = Path(old_spec['app_checkout'])
    if project == Path(settings['app_checkout']):
        expected = new_source
    else:
        previous = settings['application_maintenance']
        require(project == Path(previous['previous_root'])/'app', 'UNREVIEWED_PREVIOUS_APPLICATION')
        expected = bundle(project.parent, previous['previous_manifest_sha256'])
    if old_spec.get('application_source'):
        require(old_spec['application_source'] == expected, 'PREVIOUS_APPLICATION_IDENTITY_MISMATCH')
    for n, pin in old_spec['app_pins'].items():
        require(n in expected['files'] and expected['files'][n]['sha256'] == pin, 'PREVIOUS_LAUNCH_PIN_MISMATCH')
    return expected


def same_expert(left, right):
    # The complete Q7 Expert snapshot (including QA bytes and upstream binding)
    # must remain exactly equal. Research metadata is a separate optional asset.
    return expert.same_configuration(left, right)


def selected_identity(receipt):
    return {k: receipt.get(k) for k in ('generation', 'state_sha', 'parent',
                                      'policy_sha256', 'implementation_revision', 'construction')}


def execute(settings, control, freshness, discover, spec_for, verify):
    from .controller import startup_env
    source = current_candidate(settings)
    require(settings.get('execution_enabled') is True, 'APPLICATION_EXECUTION_DISABLED')
    # Never turn on or borrow the automatic corpus update permission.
    require(settings.get('automatic_updates_enabled') is False, 'MAINTENANCE_REQUIRES_AUTOMATIC_UPDATES_DISABLED')
    before = control.load(); handle = before['active']; control.health(handle)
    old = read(handle['spec_file'])
    previous = previous_source(settings, old, source)
    require(digest(old['corpus_path']) == old['corpus_sha256'], 'ACTIVE_CORPUS_CHANGED')
    temporal, _ = freshness(settings)
    work = Path(tempfile.mkdtemp(prefix='app-maintenance-', dir=control.root))
    first = discover(settings, work)
    atomic(work/'selection.json', first)
    require(first['parent']['corpus_sha256'] == old['corpus_sha256']
            and first['parent']['node_id'] == old['identity'].get('parent_id')
            and first['generation'] == old['identity'].get('generation'), 'APPLICATION_MAINTENANCE_CORPUS_MISMATCH')
    with Path(old['corpus_path']).open('rb') as stream:
        count = sum(1 for line in stream if line.strip())
    require(count == old['record_count'], 'ACTIVE_CORPUS_CHANGED')
    spec = spec_for(settings, old['corpus_path'], old['corpus_sha256'], count,
                    settings['queries'], old['identity'], selection=first)
    spec['application_source'] = source
    require(same_expert(old, spec), 'APPLICATION_MAINTENANCE_EXPERT_CHANGE_FORBIDDEN')
    require(all(old.get(k) == spec.get(k) for k in ('app_python', 'bind', 'port', 'health_port',
                'startup_environment', 'credential_environment_names', 'queries')), 'APPLICATION_MAINTENANCE_RUNTIME_CHANGE_FORBIDDEN')
    old_bound = {**old, 'application_source': previous}
    startup_env(spec); startup_env(old_bound)
    loading = verify(spec, control.root); verify(old_bound, control.root)
    atomic(work/'application-staging.json', {'spec': spec, 'loading': loading,
                                            'previous_application_identity': previous['identity']})
    recheck = Path(tempfile.mkdtemp(prefix='app-recheck-', dir=control.root))
    latest = discover(settings, recheck)
    atomic(recheck/'selection.json', latest)
    require(selected_identity(first) == selected_identity(latest), 'SELECTION_CHANGED_BEFORE_ACTIVATION')

    def final_gate():
        freshness(settings, temporal)
        require(current_candidate(settings) == source, 'APPLICATION_IDENTITY_CHANGED')
        require(previous_source(settings, old, source) == previous, 'PREVIOUS_APPLICATION_IDENTITY_MISMATCH')
        require(control.load() == before and read(handle['spec_file']) == old, 'ACTIVE_SERVICE_STATE_CHANGED')
        control.health(handle)
        require(digest(old['corpus_path']) == old['corpus_sha256'], 'ACTIVE_CORPUS_CHANGED')
    final_gate()
    result = control.activate(spec, source_previous=previous, before_stop=final_gate)
    atomic(work/'maintenance-result.json', {**result, 'selector_invocations': 2,
        'automatic_updates_enabled': False, 'new_application_identity': source['identity']})
    return {**result, 'selector_invocations': 2, 'automatic_updates_enabled': False,
            'application_identity': source['identity'] if result['status'] in ('ACTIVATED_VERIFIED','NO_CHANGE') else previous['identity'],
            'requested_application_identity': source['identity'], 'evidence_directory': str(work)}
