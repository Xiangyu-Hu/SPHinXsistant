"""Small public export boundary; integrity and distribution rights are separate.

No keys, policy chain, registry or per-generation approval. The reviewed config
records explicit user-provided redistribution scope and known license obligations.
Exact content and license/provenance checks still fail closed on drift.
"""
import io
import json
from pathlib import Path
import re
import shutil
import tarfile
import tempfile
from .corpus_snapshot import canonical, digest, file_digest, read_json, write_json, checked_file
from .lite_git import require
from . import lite_release_package as package

PUBLIC_KIND = 'lite-public-validation'
PARITY = ('corpus.jsonl','selection.json','inventory.json','extraction-graph.json')
BENCHMARK_SHA = 'bac0b31b74410eaff00246e628187ee07c4aaefb8747ad076f090393b71d1ab7'


def require_public_repository(repo):
    require(repo and repo['full_name'] == package.REPOSITORY and repo['private'] is False,
            'Configured public Lite repository required')


def new_output(path):
    from .lite_runtime_storage import no_links
    path=no_links(path);project=Path(__file__).resolve().parents[1]
    require(path.is_relative_to(project/'state'),'Public output must stay inside managed Lite state')
    parts=path.relative_to(project/'state').parts
    require(parts and ((parts[0] in ('lite6_public','lite6_public_authorized','lite7','job') and len(parts)>1) or parts==('publish-restored',)),
            'Public output overlaps historical evidence or an unapproved root')
    require(not path.exists(),'Public output already exists')
    return path


def public_projection(report, native, root, *, evaluation='LOCAL_ONLY_RESTRICTED', original_sha=None):
    require(report['technical']['status'] == 'PASS' and not report['technical']['errors'] and
            report['publication_eligible'] is True and report['decision'] in ('PASS','WARNING'),
            'Mandatory technical failure blocks projection')
    bootstrap = native['version_id'] == package.BOOTSTRAP_ID
    r1 = report['technical']['r1'] if bootstrap else report['technical']['checks']['candidate_r1']
    result = {'schema_version':1,'kind':PUBLIC_KIND,'native':native,
        'technical':{'status':'PASS','errors':[], 'r1':{k:r1[k] for k in ('loading','retrieval_functionality','application_top_k','records')},
            'exact_source_spans':'VERIFIED_BY_NATIVE_READER',
            'parity':{'status':'IMPORTED_BASELINE' if bootstrap else 'FULL_INCREMENTAL_PARITY_PASS',
                'artifacts':{n:file_digest(Path(root)/n) for n in PARITY}}},
        'evaluation':{'status':'NOT_EXECUTED_IMPORTED_BOOTSTRAP' if bootstrap else evaluation,
            'source_report_sha256':original_sha or digest(report),
            'public_publisher_rescoring':'NOT_CLAIMED' if evaluation != 'AUTHORIZED_ORIGINAL_PUBLIC' else 'REQUIRED'},
        'decision':report['decision'] if evaluation == 'AUTHORIZED_ORIGINAL_PUBLIC' else 'WARNING',
        'producer_quality_decision':report['decision'],'publication_eligible':True,
        'limitations':['Integrity does not grant distribution permission.',
            'Unavailable public diagnostics are not scientific acceptance; no inaccessible-evidence rescoring is claimed.']}
    if evaluation=='AUTHORIZED_ORIGINAL_PUBLIC' and not bootstrap:
        benchmark=report['benchmark']
        result['evaluation']['benchmark']={k:benchmark[k] for k in ('id','sha256','questions',
            'primary_combined_denominator','documentation_denominator')}
        aggregate={}
        for label in 'ABCD':
            condition=report['conditions'].get(label,{'status':'UNAVAILABLE'})
            entry={'status':condition['status']}
            if condition['status']=='COMPLETE':
                for field in ('combined_primary','documentation_only'):
                    metric=condition['metrics'][field]
                    entry[field]={'denominator':metric['n'],'hit_at_5':metric['strict_hits_at_5'],
                                  'hit_at_10':metric['strict_hits_at_10']}
            aggregate[label]=entry
        result['evaluation']['aggregate_metrics']=aggregate
    result['report_id']='sha256-'+digest(result)
    verify_projection(result,native,root)
    return result


def verify_projection(report,native,root):
    require(set(report)=={'schema_version','kind','native','technical','evaluation','decision',
        'producer_quality_decision','publication_eligible','limitations','report_id'},'Unexpected public report fields')
    logical=dict(report);rid=logical.pop('report_id')
    require(rid=='sha256-'+digest(logical) and report['schema_version']==1 and report['kind']==PUBLIC_KIND and
            report['native']==native,'Wrong public report identity/binding')
    technical=report['technical']
    require(set(technical)=={'status','errors','r1','exact_source_spans','parity'} and
        technical['status']=='PASS' and technical['errors']==[] and
        technical['exact_source_spans']=='VERIFIED_BY_NATIVE_READER','Invalid mandatory public validation')
    require(technical['r1']=={'loading':'PASS','retrieval_functionality':'PASS','application_top_k':5,
        'records':native['record_count']},'Missing public R1 health binding')
    bootstrap=native['version_id']==package.BOOTSTRAP_ID
    require(technical['parity']=={'status':'IMPORTED_BASELINE' if bootstrap else 'FULL_INCREMENTAL_PARITY_PASS',
        'artifacts':{n:file_digest(Path(root)/n) for n in PARITY}},'Public parity binding mismatch')
    evaluation=report['evaluation']
    require(set(evaluation)==({'status','source_report_sha256','public_publisher_rescoring'} |
            ({'benchmark','aggregate_metrics'} if evaluation.get('status')=='AUTHORIZED_ORIGINAL_PUBLIC' else set())) and
            re.fullmatch('[0-9a-f]{64}',evaluation['source_report_sha256']),'Unsafe public evaluation metadata')
    require(evaluation['status'] in ('NOT_EXECUTED_IMPORTED_BOOTSTRAP','OPTIONAL_BENCHMARK_UNAVAILABLE',
        'LOCAL_ONLY_RESTRICTED','AUTHORIZED_ORIGINAL_PUBLIC'),'Unsupported public evaluation mode')
    require(bootstrap == (evaluation['status']=='NOT_EXECUTED_IMPORTED_BOOTSTRAP'),'Wrong bootstrap diagnostics')
    authorized=evaluation['status']=='AUTHORIZED_ORIGINAL_PUBLIC'
    require(evaluation['public_publisher_rescoring']==('REQUIRED' if authorized else 'NOT_CLAIMED'), 'Wrong rescoring claim')
    if authorized:
        require(evaluation['benchmark']=={'id':'step_1_6_frozen_evaluation_v2','sha256':BENCHMARK_SHA,
            'questions':88,'primary_combined_denominator':84,'documentation_denominator':40},'Wrong public benchmark identity')
        require(set(evaluation['aggregate_metrics'])==set('ABCD'),'Missing condition availability')
        for condition in evaluation['aggregate_metrics'].values():
            require(condition.get('status') in ('COMPLETE','UNAVAILABLE'),'Invalid diagnostic availability')
            if condition['status']=='UNAVAILABLE':
                require(set(condition)=={'status'} and report['decision']=='WARNING','Unavailable diagnostics cannot claim PASS')
                continue
            require(set(condition)=={'status','combined_primary','documentation_only'},'Unsafe public metrics')
            for field,n in (('combined_primary',84),('documentation_only',40)):
                metric=condition[field]
                require(set(metric)=={'denominator','hit_at_5','hit_at_10'} and metric['denominator']==n and
                    all(type(metric[k]) is int and 0<=metric[k]<=n for k in metric),'Invalid public metric denominator/value')

    require(report['publication_eligible'] is True and report['producer_quality_decision'] in ('PASS','WARNING') and
        report['decision'] == (report['producer_quality_decision'] if authorized else 'WARNING'),
        'Unavailable diagnostics cannot masquerade as PASS')
    require(report['limitations']==['Integrity does not grant distribution permission.',
        'Unavailable public diagnostics are not scientific acceptance; no inaccessible-evidence rescoring is claimed.'],
        'Unexpected public report text')


def project_bundle(project, original, output, *, evaluation='LOCAL_ONLY_RESTRICTED'):
    project=Path(project).resolve();original=Path(original).resolve();output=new_output(output)
    require(output.is_relative_to(project/'state') and not output.exists() and
        not output.is_relative_to(original) and not original.is_relative_to(output),'Unsafe public projection output')
    scratch=project/'state/tmp'
    with tempfile.TemporaryDirectory(dir=scratch) as name:
        root=Path(name)/'native';envelope=package.verify_bundle(original,scratch,restore_to=root)
        report=read_json(original/'validation.json')
        projection=public_projection(report,envelope['native'],root,evaluation=evaluation,
            original_sha=file_digest(original/'validation.json'))
    output.mkdir(parents=True)
    shutil.copyfile(original/'corpus.tar.gz',output/'corpus.tar.gz')
    write_json(output/'validation.json',projection)
    review=read_json(original/'notices-review.json')
    review['scope']='Complete source bytes/notices retained. Public redistribution requires the separate reviewed distribution boundary.'
    write_json(output/'notices-review.json',review)
    envelope['assets']={n:{'sha256':file_digest(output/n),'bytes':(output/n).stat().st_size} for n in package.ASSETS}
    write_json(output/'release.json',envelope)
    package.verify_bundle(output,scratch)
    return envelope


def monitor_unavailable(project, previous, candidate, full, output):
    """Real mandatory validation, no benchmark open, no old metric substitution."""
    from .lite_validate import validate_pair, integrity_pair
    project=Path(project);output=new_output(output)
    require(not output.exists() and output.resolve().is_relative_to(project.resolve()/'state'), 'Unsafe optional-monitor output')
    output.mkdir(parents=True)
    technical=validate_pair(project,Path(previous),Path(candidate),Path(full))
    if technical['status']=='PASS':integrity_pair(project,Path(previous),Path(candidate),Path(full))
    report={'schema_version':1,'kind':'lite-quality-sidecar','technical':technical,
        'conditions':{},'comparisons':{},'benchmark':{'status':'OPTIONAL_BENCHMARK_UNAVAILABLE',
            'reason':'EXPLICIT_BENCHMARK_UNAVAILABLE_MODE'},
        'diagnostic_errors':[{'stage':'quality','type':'OPTIONAL_BENCHMARK_UNAVAILABLE',
            'message':'Full R1/R2 evaluation and Q1 mapping were not executed.'}],
        'decision':'WARNING' if technical['status']=='PASS' else 'FAIL',
        'publication_eligible':technical['status']=='PASS','warnings':['QUALITY_DIAGNOSTICS_UNAVAILABLE']}
    report['report_id']='sha256-'+digest(report)
    write_json(output/'technical.json',technical);write_json(output/'quality-report.json',report)
    write_json(output/'checksums.json',{p.name:file_digest(p) for p in output.iterdir()})
    return report


def benchmark_input(mode, path=None, *, expected_sha=None, public_authorized=False, evidence_authorized=False):
    require(mode in ('unavailable','original-public','alternative-public'),'Invalid benchmark mode')
    if mode=='unavailable':
        require(path is None and expected_sha is None,'Supplied benchmark cannot silently become unavailable')
        return None
    require(public_authorized is True and evidence_authorized is True,'Benchmark AND detailed evidence require public authorization')
    require(path is not None and Path(path).is_file() and not Path(path).is_symlink(),'Missing authorized benchmark')
    require(isinstance(expected_sha,str) and file_digest(path)==expected_sha,'Supplied benchmark checksum mismatch')
    if mode=='alternative-public':
        raise ValueError('ALTERNATIVE_BENCHMARK_UNSUPPORTED: existing frozen validator fixes identity, counts and historical predicates')
    require(expected_sha==BENCHMARK_SHA,'Original benchmark identity mismatch')
    from .retrieval_evaluation_io import validate_structure
    validate_structure(read_json(path))
    return Path(path)


def notice_fingerprint(text):
    lines=[line.strip() for line in text.splitlines() if re.search(
        r'license|copyright|permission|redistribution|warranty',line,re.I)]
    return digest(lines)


def distribution_findings(root,review):
    """Inspect native members/values and license drift, never silently redact."""
    root=Path(root);files=package.payload_files(root);issues=[]
    if review.get('project_source_public_authorized') is not True:issues.append('PROJECT_SOURCE_PUBLIC_RIGHTS_UNCONFIRMED')
    if review.get('native_payload_public_authorized') is not True:issues.append('NATIVE_PAYLOAD_PUBLIC_RIGHTS_UNCONFIRMED')
    for n in ('notices/README.txt','notices/DELIVERY.md'):
        if n in files and files[n] not in review.get('approved_native_metadata_sha256',[]):
            issues.append('NATIVE_RESEARCH_DELIVERY_METADATA:'+n)
    for path in (root/'notices/target-licenses').glob('*'):
        if path.is_file() and file_digest(path) not in review.get('allowed_notice_hashes',[]):
            issues.append('UNREVIEWED_TARGET_LICENSE:'+path.name)
    mapping=root/'notices/source-and-license-mapping.json'
    if mapping.is_file():
        for entry in read_json(mapping).get('third_party',[]):
            source=root/entry['path']
            if not source.is_file() or file_digest(source)!=entry['sha256']:
                issues.append('THIRD_PARTY_PROVENANCE_REVIEW_REQUIRED:'+entry['path'])
    selected=read_json(root/'selection.json')
    for item in selected:
        path='input/repos/'+item['repository']+'/'+item['path']
        text=checked_file(root,path).read_text(errors='replace')
        if re.search(r'-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|sk-proj-[A-Za-z0-9_-]{20,}',text):
            issues.append('POTENTIAL_CREDENTIAL:'+path)
        for spdx in re.findall(r'SPDX-License-Identifier:\s*([^\r\n*]+)',text):
            if spdx.strip() not in review.get('allowed_spdx',[]):issues.append('UNREVIEWED_SPDX:'+path)
        if re.search(r'license|copyright|permission is hereby granted',text,re.I) and \
           notice_fingerprint(text) not in review.get('reviewed_notice_fingerprints',[]):
            issues.append('CHANGED_OR_NEW_NOTICE_REQUIRES_REVIEW:'+path)
    for n in package.NOTICES:
        if files['notices/licenses/'+n] not in review.get('allowed_notice_hashes',[]):issues.append('UNREVIEWED_LICENSE_NOTICE:'+n)
    return sorted(set(issues))


def verify_public(bundle,scratch,*,review=None,simulation=False):
    envelope=package.verify_bundle(bundle,scratch)
    require(set(envelope)=={'schema_version','kind','repository','tag','source_pair_sha256','mode','native','assets'},'Unexpected public envelope fields')
    if review is not None:
        require(review.get('schema_version')==1 and review.get('repository')==package.REPOSITORY and review.get('visibility')=='PUBLIC','Invalid distribution review target')
    report=read_json(Path(bundle)/'validation.json')
    require(report['kind']==PUBLIC_KIND,'Public publication requires explicitly projected validation')
    if report['evaluation']['status']=='AUTHORIZED_ORIGINAL_PUBLIC' and not simulation:
        require(review and review.get('benchmark_public_authorized') is True and
                review.get('evaluation_evidence_public_authorized') is True,'Public evaluation distribution authorization required')
    with tempfile.TemporaryDirectory(dir=scratch) as name:
        root=Path(name)/'native';package.verify_bundle(bundle,scratch,restore_to=root)
        from .lite_validate import retrieval_health
        health=retrieval_health(root)  # real independent publisher-side R1 checks
        require({k:health[k] for k in ('loading','retrieval_functionality','application_top_k','records')} ==
                report['technical']['r1'],'Publisher R1 health mismatch')
        notices=read_json(Path(bundle)/'notices-review.json')
        require(set(notices)=={'native_version_id','upstreams','licenses','selected_source_hashes','embedded_notices','scope'},'Unexpected public notice fields')
        expected_headers={}
        for item in read_json(root/'selection.json'):
            path='repos/'+item['repository']+'/'+item['path']
            lines=[line.strip() for line in (root/'input'/path).read_text().splitlines() if re.search(r'copyright|SPDX-License-Identifier|licensed under|permission is hereby granted',line,re.I)]
            if lines:expected_headers[path]=lines
        require(notices['embedded_notices']==expected_headers and notices['scope']=='Complete source bytes/notices retained. Public redistribution requires the separate reviewed distribution boundary.','Unverified public notice text')
        findings=distribution_findings(root,review or {})
    require(simulation or not findings,'Public distribution blocked; unresolved content or redistribution rights')
    require(simulation or report['evaluation']['status']!='LOCAL_ONLY_RESTRICTED',
            'Local restricted evaluation cannot be claimed as publicly independently verified')
    return {'envelope':envelope,'distribution_findings':findings,'runtime_health':'PASS'}


def evaluation_verification(bundle,evidence,benchmark,scratch):
    """Preserve original 512-row rescore without making a private artifact public."""
    projection=read_json(Path(bundle)/'validation.json')
    allowed={'quality-report.json','technical.json','checksums.json','summary.md',
        'mapping/summary.md','mapping/checksums.json','mapping/version_aware_evidence_report.json',
        'r1-transitions.json','r2-transitions.json','r1-version-aware.json','r2-version-aware.json'}|{
        label+suffix for label in 'ABCD' for suffix in ('-rows.json','-availability.json')}
    require(set(package.payload_files(evidence))==allowed,'Unexpected detailed evaluation artifact files')
    original=Path(evidence)/'quality-report.json'
    require(file_digest(original)==projection['evaluation']['source_report_sha256'],'Wrong original report projection binding')
    with tempfile.TemporaryDirectory(dir=scratch) as name:
        root=Path(name);shutil.copyfile(original,root/'validation.json')
        shutil.copyfile(Path(bundle)/'release.json',root/'release.json')
        native_root=root/'native'
        envelope=package.verify_bundle(bundle,scratch,restore_to=native_root)
        raw=read_json(original)
        package.quality_binding(raw,envelope['native'],native_root)
        expected=public_projection(raw,envelope['native'],native_root,
            evaluation=projection['evaluation']['status'],original_sha=file_digest(original))
        require(projection==expected,'Public projection differs from independently checked original')
        return package.verify_private_evidence(root,evidence,benchmark)


def make_handoff(bundle,output,scratch,*,review,simulation=False,evidence=None,benchmark=None):
    """Only exact allowlisted files; inspect nested native archive before upload."""
    bundle=Path(bundle);output=new_output(output)
    result=verify_public(bundle,scratch,review=review,simulation=simulation)
    status=read_json(bundle/'validation.json')['evaluation']['status']
    require((evidence is not None and benchmark is not None)==(status=='AUTHORIZED_ORIGINAL_PUBLIC'),
            'Wrong public evaluation handoff')
    require(not output.exists(),'Handoff output exists');output.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=scratch) as name:
        root=Path(name)/'payload';root.mkdir()
        for n in (*package.ASSETS,'release.json'):shutil.copyfile(bundle/n,root/n)
        if status=='AUTHORIZED_ORIGINAL_PUBLIC':
            require(review.get('benchmark_public_authorized') is True and review.get('evaluation_evidence_public_authorized') is True,
                    'Restricted research artifact handoff forbidden')
            evaluation_verification(bundle,evidence,benchmark,scratch)
            shutil.copytree(evidence,root/'evaluation');shutil.copyfile(benchmark,root/'benchmark.json')
        manifest={'schema_version':1,'kind':'lite-public-handoff','files':package.payload_files(root),
            'envelope_sha256':file_digest(bundle/'release.json'),'simulation_only':simulation,
            'distribution_review_sha256':digest(review)}
        package.pack(root,output/'handoff.tar.gz')
    manifest['archive_sha256']=file_digest(output/'handoff.tar.gz')
    write_json(output/'handoff.json',manifest)
    return manifest


def restore_handoff(input_dir,output,scratch,*,review,simulation=False):
    source=Path(input_dir);output=new_output(output)
    require(set(package.payload_files(source))=={'handoff.json','handoff.tar.gz'},'Unexpected public handoff files')
    m=read_json(source/'handoff.json')
    require(set(m)=={'schema_version','kind','files','envelope_sha256','simulation_only','distribution_review_sha256','archive_sha256'} and
        m['schema_version']==1 and m['kind']=='lite-public-handoff' and m['distribution_review_sha256']==digest(review),
        'Invalid public handoff manifest')
    require(simulation or m['simulation_only'] is False,'Simulation cannot be uploaded or published')
    package.unpack(source/'handoff.tar.gz',output,m['archive_sha256'])
    require(package.payload_files(output)==m['files'],'Public handoff content mismatch')
    required=set(package.ASSETS)|{'release.json'}
    status=read_json(output/'validation.json')['evaluation']['status']
    if status=='AUTHORIZED_ORIGINAL_PUBLIC':
        require(review.get('benchmark_public_authorized') is True and review.get('evaluation_evidence_public_authorized') is True,
                'Unauthorized detailed evidence')
        require(set(p.split('/')[0] for p in m['files'])==required|{'evaluation','benchmark.json'},'Unexpected evaluated artifact')
    else:require(set(m['files'])==required,'Restricted or unexpected artifact files')
    bundle=output/'bundle';bundle.mkdir()
    for n in required:shutil.move(output/n,bundle/n)
    require(file_digest(bundle/'release.json')==m['envelope_sha256'],'Wrong handoff envelope')
    if status=='AUTHORIZED_ORIGINAL_PUBLIC':
        evaluation_verification(bundle,output/'evaluation',output/'benchmark.json',scratch)
    verify_public(bundle,scratch,review=review,simulation=simulation)
    return bundle
