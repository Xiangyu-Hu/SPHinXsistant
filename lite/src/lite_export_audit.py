"""Audit the complete bounded operational export without importing its modules."""
import ast
import hashlib
from pathlib import Path

# Files read dynamically, hashed into contracts, or used by subprocess entry points.
RUNTIME_FILES = (
    '.github/workflows/ci_v2_lite.yml', 'scripts/lite_setup.py',
    'scripts/lite_maintain.py', 'scripts/check_upstream_updates.py',
    'scripts/lite_gradio.py', 'apps/gradio_app_v1.py',
    'configs/lite_public_distribution.json', 'configs/lite_construction_requirements.txt',
    'configs/ci_v2_parser_requirements.txt', 'configs/gradio_research_requirements.txt',
    'configs/indexing_scope.json', 'configs/documentation_scope.json',
    'src/retrieval_v1.py', 'src/lite_build.py',
)
MODE_A_FILES = ('src/lite_quality.py', 'src/lite_drift.py',
    'src/remediation_evaluation.py', 'src/retrieval_v2.py',
    'src/retrieval_evaluation_io.py', 'src/retrieval_evaluation_criteria.py',
    'src/retrieval_evaluation_reports.py')
RESTRICTED = ('state/', 'local-baseline/', 'reference/', 'data/', 'repos/', '.env',
    '.venv/', '.venv-app/', 'tools/', 'development/', 'corpora/')


def audit_export(root, *, mode='original-public', expected=None):
    """Resolve imports against this tree only, including imports inside functions.

    This is a deployment audit, not a proof of arbitrary Python reachability.
    Dynamic loaders/resources are inventoried and exercised by the standalone
    acceptance; external installed dependencies and provisioned inputs are separate.
    """
    root = Path(root).resolve()
    files = {p.relative_to(root).as_posix(): p for p in root.rglob('*')
             if p.is_file() and '.git' not in p.relative_to(root).parts}
    errors = []
    for name,p in files.items():
        if p.is_symlink() or not p.resolve().is_relative_to(root):
            errors.append('UNSAFE_FILE:'+name)
        if name.startswith(RESTRICTED):errors.append('RESTRICTED_FILE:'+name)
    if expected is not None and set(files) != set(expected):
        errors.append('EXPORT_FILE_SET_MISMATCH')
    required = set(RUNTIME_FILES) | (set(MODE_A_FILES) if mode=='original-public' else set())
    imports=[]; dynamic=[]; subprocesses=[]; excluded=[]; historical_resources=[]
    for name,p in sorted(files.items()):
        if not name.endswith('.py'):continue
        tree=ast.parse(p.read_text(),filename=name)
        # Only the existing fixed non-Lite format reader is outside the profile.
        ignored=set()
        if name=='src/incremental_corpus.py':
            for node in ast.walk(tree):
                if isinstance(node,ast.If) and ast.dump(node.test,include_attributes=False)==ast.dump(
                        ast.parse("baseline_format == 'research'",mode='eval').body,include_attributes=False):
                    for n in ast.walk(node):
                        if isinstance(n,ast.ImportFrom) and n.module=='research_baseline' and n.level==1:
                            ignored.add(id(n));excluded.append({'file':name,'module':'src.research_baseline','guard':"baseline_format == 'research'"})
        for node in ast.walk(tree):
            if isinstance(node,(ast.Import,ast.ImportFrom)):
                if id(node) in ignored:continue
                modules=[]
                if isinstance(node,ast.Import):modules=[x.name for x in node.names]
                else:
                    module=node.module or ''
                    if node.level:
                        parent=list(Path(name).with_suffix('').parts[:-1]);parent=parent[:len(parent)-node.level+1]
                        module='.'.join(parent+([module] if module else []))
                    if module in ('src','scripts','apps'):
                        modules=[module+'.'+x.name for x in node.names if x.name!='*']
                    else:modules=[module]
                for module in modules:
                    if module.split('.')[0] not in ('src','scripts','apps'):continue
                    target=module.replace('.','/')+'.py'
                    if target not in files:errors.append('MISSING_IMPORT:'+name+':'+str(node.lineno)+':'+target)
                    imports.append({'file':name,'line':node.lineno,'module':module,'target':target})
            if isinstance(node,ast.Call):
                call=ast.unparse(node.func)
                if call in ('__import__','importlib.import_module','importlib.util.spec_from_file_location'):
                    dynamic.append({'file':name,'line':node.lineno,'call':ast.unparse(node)})
                if call.startswith('subprocess.'):
                    subprocesses.append({'file':name,'line':node.lineno,'call':ast.unparse(node)})
            if isinstance(node,ast.Constant) and isinstance(node.value,str):
                value=node.value
                # Hash/read dependencies are literal first-party code/config paths.
                if name!='src/lite_export_audit.py' and value.startswith(('src/','scripts/','configs/')) and value.endswith(('.py','.json','.txt')):
                    if value in ('src/version_aware_evidence.py','scripts/version_aware_evidence.py') and name=='src/lite_drift.py':
                        if any(isinstance(n,ast.Name) and n.id=='FILES' and isinstance(n.ctx,ast.Load) for n in ast.walk(tree)):
                            errors.append('HISTORICAL_FILES_CONSTANT_BECAME_REACHABLE')
                        historical_resources.append({'file':name,'path':value,'reason':'unused historical FILES constant; Lite implementation() hashes current Lite files'})
                    elif value=='scripts/evaluate_remediation_step_1_7.py' and name=='src/remediation_evaluation.py':
                        if any(isinstance(n,ast.Name) and n.id=='validate_manifest' and isinstance(n.ctx,ast.Load) for n in ast.walk(tree)):
                            errors.append('HISTORICAL_MANIFEST_READER_BECAME_REACHABLE')
                        historical_resources.append({'file':name,'path':value,'reason':'historical validate_manifest entry point; Lite calls evaluate and current_availability with explicit frozen benchmark'})
                    elif value not in ('configs/upstream_baseline.json',):required.add(value)
    # The dynamic evaluator selects these exact implementation files.
    if mode=='original-public':required.update(MODE_A_FILES)
    for name in sorted(required):
        if name not in files:errors.append('MISSING_RUNTIME_FILE:'+name)
    if excluded:
        build=files.get('src/lite_build.py')
        if build is None or "baseline_format='lite'" not in build.read_text():
            errors.append('RESEARCH_EXCLUSION_WITHOUT_FIXED_LITE_CALLER')
    hashes={n:hashlib.sha256(p.read_bytes()).hexdigest() for n,p in sorted(files.items())}
    if expected is not None:
        for n,s in expected.items():
            if hashes.get(n)!=s:errors.append('HASH_MISMATCH:'+n)
    return {'status':'PASS' if not errors else 'FAIL','errors':sorted(set(errors)),
        'file_count':len(files),'files':hashes,'first_party_imports':imports,
        'runtime_files':sorted(required),'dynamic_loaders':dynamic,'subprocess_calls':subprocesses,
        'excluded_historical_imports':excluded,'excluded_historical_resources':historical_resources,
        'externally_provisioned_inputs':['pinned construction environment and chunker Git checkout',
            'separate pinned application environment including package templates',
            'verified previous four-asset corpus Release','exact authorized original-public benchmark',
            'exact configured upstream Git revisions'],
        'optional_legacy_defaults':['static application demo corpus (managed mode receives provider)',
            'historical upstream_baseline.json CLI default (detect calls query_latest_commit directly)',
            'historical local-baseline benchmark default (Hosted passes pinned explicit input)']}


def audit_import_origins(root, modules):
    """Reject first-party modules accidentally resolved from another checkout."""
    root=Path(root).resolve();findings=[]
    for name,module in sorted(modules.items()):
        if name.split('.')[0] not in ('src','scripts','apps'):continue
        filename=getattr(module,'__file__',None)
        if filename and not Path(filename).resolve().is_relative_to(root):
            findings.append({'module':name,'origin':str(Path(filename).resolve())})
    return {'status':'FAIL' if findings else 'PASS','unexpected_origins':findings}
