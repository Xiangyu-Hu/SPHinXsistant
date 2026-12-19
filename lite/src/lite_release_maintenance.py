"""One public-compatible construction path shared by manual and scheduled jobs."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
from .corpus_snapshot import read_json, write_json
from .lite_git import require, REPOSITORIES
from .lite_release_package import BOOTSTRAP_ID, unpack, native_integrity, verify_bundle, prepare
from .lite_releases import discover
from .lite_public import (require_public_repository,benchmark_input,project_bundle,make_handoff)

BENCHMARK_SHA='bac0b31b74410eaff00246e628187ee07c4aaefb8747ad076f090393b71d1ab7'
BOOTSTRAP_SHA='73e63c1c4e150c415369cc395196d084ac1dcc684b8a88b324fbf1469625b5b8'


def input_asset(transport, asset_id, expected_sha, output):
    require(isinstance(asset_id,int) and asset_id>0,'Authorized public input asset ID required')
    if Path(output).exists():
        require(not Path(output).is_symlink() and hashlib.sha256(Path(output).read_bytes()).hexdigest()==expected_sha, 'Existing public input checksum mismatch')
        return
    raw=transport.download({'id':asset_id,'name':Path(output).name})
    require(hashlib.sha256(raw).hexdigest()==expected_sha,'Public input checksum mismatch')
    Path(output).parent.mkdir(parents=True,exist_ok=True)
    with Path(output).open('xb') as stream:stream.write(raw)


def run(project,transport,output,*,mode='maintenance',bootstrap_asset_id=None,bootstrap_sha256=None,
        benchmark_asset_id=None,benchmark_mode=None,review=None):
    project=Path(project).resolve();output=Path(output).resolve()
    require(output.is_relative_to(project/'state') and mode in ('bootstrap','maintenance'),'Invalid Lite maintenance output/mode')
    for name in ('src','scripts','configs','tools','.git','.venv','.venv-app','local-baseline'):
        protected=project/name
        require(not output.is_relative_to(protected) and not protected.is_relative_to(output),'Protected maintenance output overlap')
    require(not output.exists(),'Release maintenance output exists')
    require_public_repository(transport.repository())
    review=read_json(project/'configs/lite_public_distribution.json') if review is None else review
    if benchmark_mode is None:benchmark_mode=review.get('selected_hosted_benchmark_mode','original-public')
    require(benchmark_mode in ('unavailable','original-public','alternative-public'),'Invalid benchmark mode')
    require(benchmark_mode!='unavailable' or benchmark_asset_id is None,'Supplied benchmark cannot silently become unavailable')
    output.mkdir(parents=True);scratch=project/'state/tmp';scratch.mkdir(parents=True,exist_ok=True)
    simulation=getattr(transport,'local_simulation',False) is True
    if mode=='bootstrap':
        require(bootstrap_sha256==BOOTSTRAP_SHA,'Independently pinned accepted initial archive required')
        input_asset(transport,bootstrap_asset_id,bootstrap_sha256,output/'initial.tar.gz')
        unpack(output/'initial.tar.gz',output/'initial',bootstrap_sha256)
        require(native_integrity(output/'initial')['version_id']==BOOTSTRAP_ID,'Not the accepted initial native version')
        prepare(project,output/'initial',output/'local-package',bootstrap=True)
        envelope=project_bundle(project,output/'local-package',output/'publication')
        make_handoff(output/'publication',output/'handoff',scratch,review=review,simulation=simulation)
        result={'status':'READY','mode':mode,'tag':envelope['tag'],'publication_eligible':True}
    else:
        selected=discover(transport,output/'previous-release',scratch)
        verify_bundle(output/'previous-release',scratch,restore_to=output/'previous')
        from .lite_sources import detect
        from .lite_build import maintain
        detected=detect(selected['envelope']['native']['upstreams'])
        if not detected['changed']:
            result={'status':'NO_CHANGE','mode':mode,'version_id':selected['envelope']['native']['version_id'],
                'publication_eligible':False,'corpus_version_created':False}
        else:
            benchmark=None
            if benchmark_mode!='unavailable':
                require(review.get('benchmark_public_authorized') is True and
                        review.get('evaluation_evidence_public_authorized') is True,'Public benchmark and evidence authorization required')
                benchmark=output/'evaluation-input/benchmark.json'
                input_asset(transport,benchmark_asset_id,review.get('benchmark_sha256'),benchmark)
                benchmark_input(benchmark_mode,benchmark,expected_sha=review.get('benchmark_sha256'),
                    public_authorized=True,evidence_authorized=True)
            source=output/'source'
            for repo,url in REPOSITORIES.items():
                checkout=source/'repos'/repo;checkout.mkdir(parents=True)
                subprocess.run(['git','init','-q',str(checkout)],check=True)
                subprocess.run(['git','-C',str(checkout),'remote','add','origin',url],check=True)
            result=maintain(project,output/'previous',source,output/'maintenance',detection=detected,
                benchmark=benchmark,benchmark_mode=benchmark_mode)
            require(result.get('publication_eligible') is True and result['status'] in ('PASS','WARNING'),
                    'Mandatory validation failed; previous Release retained')
            prepare(project,output/'maintenance/candidate',output/'local-package',quality=output/'maintenance/quality',
                previous=output/'previous',full=output/'maintenance/full')
            evaluation='OPTIONAL_BENCHMARK_UNAVAILABLE' if benchmark_mode=='unavailable' else 'AUTHORIZED_ORIGINAL_PUBLIC'
            envelope=project_bundle(project,output/'local-package',output/'publication',evaluation=evaluation)
            make_handoff(output/'publication',output/'handoff',scratch,review=review,simulation=simulation,
                evidence=output/'maintenance/quality' if benchmark is not None else None,benchmark=benchmark)
            result={'status':'READY','mode':mode,'tag':envelope['tag'],'publication_eligible':True,
                'quality_decision':result['status'],'benchmark_mode':benchmark_mode}
    write_json(output/'operation.json',result)
    return result
