"""Prepare a new, bounded local publication candidate; never push local history."""
import json
from pathlib import Path
import re
import shutil
import subprocess
from .corpus_snapshot import file_digest,read_json,write_json
from .lite_git import require

# The unavailable-benchmark operational closure deliberately excludes historical
# reports, Strict references, sessions, Expert collections and frozen predicates.
MODULES = ('chunk_generation_v1','chunk_identity','corpus_snapshot','corpus_snapshot_build','cpp_coverage',
 'documentation_chunking','indexing_scope','incremental_corpus','lite_baseline','lite_build','lite_sources',
 'lite_git','lite_export_audit','lite_validate','lite_release_package','lite_releases','lite_public','lite_public_export',
 'lite_release_maintenance','lite_gradio','lite_runtime','lite_runtime_storage','lite_update_manager','retrieval_v1',
 'grounded_answer_v1','expert_grounded_skill','user_testing_logging_v1','user_testing_origin','versioned_corpus_storage')
ALLOWLIST = tuple('src/'+n+'.py' for n in MODULES) + (
 '.github/workflows/ci_v2_lite.yml','.gitignore','apps/gradio_app_v1.py',
 'configs/ci_v2_parser_requirements.txt','configs/lite_construction_requirements.txt',
 'configs/gradio_research_requirements.txt','configs/documentation_scope.json','configs/indexing_scope.json',
 'configs/lite_public_distribution.json','scripts/lite_gradio.py','LITE_GRADIO_OPERATION.md','scripts/lite_setup.py','scripts/lite_maintain.py','scripts/check_upstream_updates.py',
 'scripts/corpus_snapshot.py','scripts/combine_candidate_corpus.py','scripts/build_incremental_corpus.py',
 'tests/test_incremental_corpus.py','scripts/submit_user_testing_session.py',
 'scripts/export_user_testing_session_md.py','scripts/aggregate_user_testing_feedback.py','PUBLIC_OPERATION.md')


def export(project,output,*,review):
    project=Path(project).resolve();output=Path(output)
    from .lite_runtime_storage import no_links
    output=no_links(output)
    require(any(output.is_relative_to(project/'state'/scope) and output != project/'state'/scope
                for scope in ('lite6_public','lite6_public_authorized','lite7','lite9_1')) and not output.exists(),
            'Export requires a fresh scoped directory')
    mode=review.get('selected_hosted_benchmark_mode','unavailable')
    require(mode in ('unavailable','original-public'),'Unsupported export benchmark profile')
    names=ALLOWLIST
    if mode=='original-public':
        require(review.get('benchmark_public_authorized') is True and
                review.get('evaluation_evidence_public_authorized') is True,
                'Evaluated source export requires explicit public research authorization')
        names+=tuple('src/'+n+'.py' for n in ('lite_quality','lite_drift','remediation_evaluation',
            'retrieval_evaluation_io','retrieval_evaluation_criteria','retrieval_evaluation_reports','retrieval_v2'))
    files={}
    for name in names:
        require(not name.startswith(('state/','local-baseline/','reference/')) and '..' not in Path(name).parts and not Path(name).is_absolute(), 'Restricted public export path')
        p=project/name
        require(p.is_file() and not p.is_symlink(),'Missing/unsafe public export source')
        raw=p.read_bytes()
        require(not re.search(rb'-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|sk-proj-[A-Za-z0-9_-]{20,}',raw), 'Potential credential in reviewed source')
        files[name]=file_digest(p)
    output.mkdir(parents=True)
    for name in files:
        target=output/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(project/name,target)
    from .lite_export_audit import audit_export
    if mode=='original-public':
        audit=audit_export(output,mode=mode,expected=files)
        require(audit['status']=='PASS','Incomplete operational export: '+str(audit['errors']))
    # Complete development history is intentionally not copied. This isolated
    # candidate is for review only, no remote and no blanket license assignment.
    subprocess.run(['git','init','-q',str(output)],check=True)
    subprocess.run(['git','-C',str(output),'add','--',*files],check=True)
    subprocess.run(['git','-C',str(output),'-c','user.name=CI V2-Lite','-c','user.email=ci-v2-lite@localhost',
                    'commit','-q','-m','Prepare reviewed public operational candidate; local integration and setup pending'],check=True)
    manifest={'kind':'lite-public-export-candidate','files':files,
        'publication_ready':False,'reason':'Local candidate only; explicit Lite 8 setup authorization and provisioning remain required.',
        'distribution_authorization':review.get('authorization',{}).get('basis','UNCONFIRMED'),
        'benchmark_mode':mode,'excluded':['state/','local-baseline/','reference/','historical reports/checkpoints',
            'raw benchmark questions and historical evidence','sessions and Expert collections'],
        'source_history_copied':False,'remote_writes':0,
        'candidate_commit':subprocess.check_output(['git','-C',str(output),'rev-parse','HEAD']).decode().strip()}
    return manifest
