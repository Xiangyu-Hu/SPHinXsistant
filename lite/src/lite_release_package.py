"""Portable Release assets and integrity checks. No parser or publisher imports.

The native ID remains authoritative. The envelope binds transport bytes and an
unaltered aggregate quality sidecar; private benchmark/row evidence stays separate.
"""
from collections import Counter
import gzip
import hashlib
import io
from pathlib import Path, PurePosixPath
import re
import shutil
import tarfile
import tempfile
from .corpus_snapshot import (checked_file, digest, file_digest, read_json, read_records,
    write_json, source_bytes, _source_span, validate_graph, canonical)
from .lite_git import require, REPOSITORIES, verify_proof, _commit, _decoded, _tree, _object

REPOSITORY = 'Xiangyu-Hu/SPHinXsistant'
BOOTSTRAP_ID = 'sha256-c67cab6bfa2bccd5888fa4ed7ab14f9638c18f1424fa7f2e5686e86078b0de3d'
ASSETS = ('corpus.tar.gz', 'validation.json', 'notices-review.json')
MAX_BYTES = 1024**3
NOTICES = ('Apache-2.0-SPHinXsys.txt', 'MIT-SPHinXsim.txt',
    'ISC-Mapbox-earcut-matching-revision.txt', 'TriangleMeshDistance-MIT-source-notice.txt',
    'Polar-decomposition-MIT-source-notice.txt', 'stl-reader-BSD-source-notice.txt', 'TinyXML-2-source-notice.txt')


def tag_for(upstreams):
    require(set(upstreams) == set(REPOSITORIES) and all(re.fullmatch('[0-9a-f]{40}', s) for s in upstreams.values()), 'Invalid source pair')
    return 'lite-corpus-' + digest(upstreams)


def payload_files(root):
    root = Path(root)
    require(root.is_dir() and not root.is_symlink(), 'Invalid payload root')
    result = {}
    for p in sorted(root.rglob('*')):
        require(not p.is_symlink(), 'Symlink payload member')
        if p.is_dir(): continue
        require(p.is_file(), 'Special payload member')
        rel = p.relative_to(root).as_posix()
        result[rel] = file_digest(checked_file(root, rel))
    return result


def verify_notices(root, manifest, proofs):
    for name in NOTICES:
        require(len(checked_file(root, 'notices/licenses/' + name).read_bytes()) > 100, 'Missing/invalid license notice')
    bindings = read_json(root / 'target-license-bindings.json') if (root / 'target-license-bindings.json').exists() else None
    if bindings is not None: require(set(bindings) == set(REPOSITORIES), 'Missing target license binding')
    hashes = {}
    for repo in REPOSITORIES:
        rel = ('notices/target-licenses/' + repo + '.txt') if bindings else ('notices/licenses/' + ('Apache-2.0-SPHinXsys.txt' if repo == 'SPHinXsys' else 'MIT-SPHinXsim.txt'))
        raw = checked_file(root, rel).read_bytes(); proof = proofs[repo]
        top, _ = _commit(_decoded(proof['commit_raw'], 'commit', proof['commit']))
        entries = _tree(_decoded(proof['trees'][top], 'tree', top))
        require(entries.get('LICENSE') == ('100644', _object(raw, 'blob')), 'License differs from exact Git root LICENSE')
        hashes[repo] = hashlib.sha256(raw).hexdigest()
        if bindings:
            require(bindings[repo] == {'revision': manifest['identity']['upstreams'][repo], 'source_path': 'LICENSE', 'sha256': hashes[repo]}, 'Wrong target license binding')
    return hashes


def native_integrity(root):
    """Consumer validation reuses schema/span/graph/Git validators without extraction."""
    root = Path(root); m = read_json(checked_file(root, 'lite-manifest.json')); i = m['identity']
    require(set(m) == {'schema_version','kind','version_id','identity'} and type(m['schema_version']) is int and m['schema_version'] == 1 and m['kind'] == 'lite-technical-corpus', 'Unsupported native package')
    require(m['version_id'] == 'sha256-' + digest(i), 'Wrong native version identity')
    actual = payload_files(root); actual.pop('lite-manifest.json')
    require(i['files'] == actual, 'Native payload missing/corrupt/unexpected')
    require(i['build_fingerprint'] == digest(read_json(checked_file(root, 'build-contract.json'))), 'Wrong build contract')
    require(i['validation'] in ('BOOTSTRAP_IMPORTED','FULL_INCREMENTAL_PARITY_PASS'), 'Missing native technical validation')
    selection = read_json(root/'selection.json'); inventory = read_json(root/'inventory.json'); graph = read_json(root/'extraction-graph.json')
    proofs = read_json(root/'source-proofs.json')
    require(set(proofs) == set(i['upstreams']) == set(REPOSITORIES), 'Incomplete upstream proofs')
    for repo,proof in proofs.items():
        require(proof['repository'] == repo and verify_proof(proof,selection) == i['upstreams'][repo], 'Wrong exact upstream binding')
    require(len(selection) == len(inventory) == len(graph), 'Incomplete inventory/graph')
    paths = {'input/repos/'+s['repository']+'/'+s['path'] for s in selection}
    require(paths == {n for n in actual if n.startswith('input/repos/')}, 'Incomplete source selection')
    components = {c: read_records(root/('components/'+c+'.jsonl')) for c in ('sys','sim','documentation')}
    records = read_records(root/'corpus.jsonl')
    require(records == sum(components.values(), []), 'Component content/order mismatch')
    require(len(records) == i['record_count'] and file_digest(root/'corpus.jsonl') == i['corpus_sha256'], 'Wrong corpus identity')
    require(all(re.fullmatch(r'(?:[0-9a-f]{40}|doc-[0-9a-f]{64})', r['chunk_id']) for r in records), 'Invalid portable chunk ID')
    cursors = dict.fromkeys(components,0); references = Counter(); seen = set()
    for s,inv,g in zip(selection,inventory,graph):
        require(s['repository'] in REPOSITORIES and s['component'] in components and s['git_mode'] in ('100644','100755'), 'Invalid source classification')
        key = s['repository'],s['path']; require(key not in seen, 'Duplicate selected source'); seen.add(key)
        require(all(inv[k] == v for k,v in s.items()) and (g['repository'],g['path']) == key, 'Wrong inventory/graph source')
        c=s['component']; count=inv['chunk_count']; start=cursors[c]
        require(type(count) is int and count >= 0 and inv['record_start'] == start, 'Wrong inventory offsets')
        rows=components[c][start:start+count]
        require(len(rows) == count and inv['record_digest'] == digest(rows) and inv['chunk_ids'] == [r['chunk_id'] for r in rows], 'Wrong record inventory')
        require(inv['error'] is None and inv['status'] == ('SUCCESS_WITH_CHUNKS' if count else 'SUCCESS_ZERO_CHUNKS'), 'Incomplete extraction event')
        source=checked_file(root,'input/repos/'+s['repository']+'/'+s['path'])
        require(('100755' if source.stat().st_mode & 0o111 else '100644') == s['git_mode'], 'Source file mode differs from Git proof')
        raw=source.read_bytes()
        require(len(raw) == s['source_bytes'] and hashlib.sha256(raw).hexdigest() == s['source_sha256'] and _object(raw,'blob') == s['git_blob'], 'Wrong source bytes')
        data=source_bytes(raw,c=='documentation')
        for r in rows:
            require(r['repository'] == s['repository'] and r['source_path'] == 'repos/'+s['repository']+'/'+s['path'] and r['source_role'] == s['source_role'], 'Wrong record source')
            _source_span(r,data)
        references.update(validate_graph(g,rows,data)); cursors[c]+=count
    require(all(cursors[c] == len(components[c]) for c in components), 'Uninventoried records')
    if i['validation'] == 'FULL_INCREMENTAL_PARITY_PASS':
        parity=read_json(checked_file(root,'parity.json'))
        require(set(parity) == {'corpus.jsonl','selection.json','inventory.json','extraction-graph.json'} and all(v['exact_bytes_equal'] is True and v['sha256'] == file_digest(root/n) for n,v in parity.items()), 'Invalid parity evidence')
    licenses=verify_notices(root,m,proofs)
    return {'version_id':m['version_id'],'upstreams':i['upstreams'],'corpus_sha256':i['corpus_sha256'],
        'record_count':len(records),'parent':i['parent'],'build_fingerprint':i['build_fingerprint'],'licenses':licenses}


def pack(root, archive):
    root=Path(root); inventory=payload_files(root)
    with Path(archive).open('xb') as output, gzip.GzipFile(fileobj=output,mode='wb',mtime=0,filename='') as gz, tarfile.open(fileobj=gz,mode='w') as tar:
        for name in inventory:
            p=checked_file(root,name); info=tarfile.TarInfo(name); info.size=p.stat().st_size
            info.mode=0o755 if p.stat().st_mode & 0o111 else 0o644
            with p.open('rb') as stream:tar.addfile(info,stream)


def unpack(archive, output, expected_sha256):
    require(file_digest(archive) == expected_sha256, 'Incorrect transport checksum')
    output=Path(output); require(not output.exists() and not output.is_symlink(),'Restore output exists')
    with tarfile.open(archive,'r:gz') as tar:
        members=[]; seen=set(); total=0
        for m in tar:
            members.append(m)
            require(len(members) <= 10000,'Too many archive members')
            path=PurePosixPath(m.name)
            require(m.isfile() and not path.is_absolute() and path.as_posix() == m.name and all(x not in ('','..','.') for x in path.parts) and '\\' not in m.name and m.name not in seen,'Unsafe/duplicate archive member')
            seen.add(m.name); total+=m.size
            require(m.size >= 0 and total <= MAX_BYTES,'Archive exceeds transport size budget')
        output.mkdir(parents=True)
        for m in members:
            dest=output/m.name; dest.parent.mkdir(parents=True,exist_ok=True)
            with tar.extractfile(m) as source, dest.open('xb') as target:shutil.copyfileobj(source,target)
            dest.chmod(0o755 if m.mode & 0o111 else 0o644)
    return output


def quality_binding(report, native, root):
    require(report.get('publication_eligible') is True and report.get('decision') in ('PASS','WARNING'),'Quality FAIL or missing eligibility')
    if report.get('kind') == 'lite-public-validation':
        from .lite_public import verify_projection
        verify_projection(report,native,root)
        return
    technical=report['technical']; require(technical['status'] == 'PASS' and not technical['errors'],'Missing/failed mandatory validation')
    if report.get('kind') == 'lite-bootstrap-validation':
        require(native['version_id'] == BOOTSTRAP_ID and native['parent'] is None and report['native'] == native,'Wrong bootstrap identity')
        require(report['quality_monitoring'] == 'NOT_EXECUTED_IMPORTED_BOOTSTRAP' and report['decision'] == 'WARNING','Bootstrap monitoring must be explicit')
        require(technical['r1']['loading'] == technical['r1']['retrieval_functionality'] == 'PASS','Bootstrap R1 health missing')
        require(report['parity']['status'] == 'IMPORTED_BASELINE_NO_NEW_FULL_INCREMENTAL_BUILD' and report['parity']['artifacts'] == {n:file_digest(root/n) for n in ('corpus.jsonl','selection.json','inventory.json','extraction-graph.json')}, 'Missing imported bootstrap artifact binding')
        return
    require(report['decision'] == ('WARNING' if report['warnings'] or report['diagnostic_errors'] else 'PASS'), 'Quality decision contradicts visible warnings')
    logical=dict(report); identity=logical.pop('report_id')
    require(identity == 'sha256-'+digest(logical),'Wrong quality report identity')
    require(report['kind'] == 'lite-quality-sidecar','Wrong quality sidecar kind')
    checks=technical['checks']; c=checks['candidate']; p=checks['previous']
    require(c['baseline_id'] == native['version_id'] and c['corpus_sha256'] == native['corpus_sha256'] and c['upstreams'] == native['upstreams'] and c['records'] == native['record_count'] and p['baseline_id'] == native['parent'],'Wrong quality candidate/source pair/parent binding')
    require(checks['parity'] == read_json(root/'parity.json') and checks['independent_full']['structural_status'] == 'STRUCTURALLY_VALID','Missing full/parity validation')
    for side in ('previous','candidate'):
        require(checks[side+'_r1']['loading'] == checks[side+'_r1']['retrieval_functionality'] == 'PASS' and checks[side+'_r1']['application_top_k'] == 5,'Required R1 health missing')
    require(set(report['conditions']) <= set('ABCD'),'Unexpected condition status')
    incomplete=set(report['conditions']) != set('ABCD')
    for label,version,side in (('A','r1','previous'),('B','r1','candidate'),('C','r2','previous'),('D','r2','candidate')):
        condition=report['conditions'].get(label)
        if condition is None:continue
        require(condition['retriever'] == version and condition['side'] == side,'Wrong retrieval condition')
        if condition['status'] != 'COMPLETE': incomplete=True; continue
        require(condition['corpus'] == checks[side] and re.fullmatch('[0-9a-f]{64}',condition['rows_sha256']),'Wrong condition binding')
    if incomplete or report['diagnostic_errors']:
        require(report['decision'] == 'WARNING' and bool(report['diagnostic_errors']),'Incomplete diagnostics masquerade as PASS')
    forbidden={'question','requirements','frozen_requirement','original_passage','target_passage','top_10'}
    def safe(value):
        if isinstance(value,dict):return not (set(value)&forbidden) and all(safe(v) for v in value.values())
        return not isinstance(value,list) or all(safe(v) for v in value)
    require(safe(report),'Detailed restricted research evidence is not a Release asset')


def verify_bundle(bundle, scratch, *, restore_to=None):
    bundle=Path(bundle)
    if restore_to is not None:
        destination=Path(restore_to).resolve(); original=bundle.resolve()
        require(not destination.is_relative_to(original) and not original.is_relative_to(destination),'Restore output overlaps package input')
    envelope=read_json(checked_file(bundle,'release.json'))
    require(envelope['schema_version'] == 1 and envelope['kind'] == 'lite-corpus-release' and envelope['repository'] == REPOSITORY,'Wrong Release repository/format')
    require(set(envelope['assets']) == set(ASSETS),'Missing mandatory assets')
    require(set(payload_files(bundle)) == set(ASSETS)|{'release.json'},'Unexpected/missing Release files')
    for name,desc in envelope['assets'].items():
        path=checked_file(bundle,name)
        require(desc == {'sha256':file_digest(path),'bytes':path.stat().st_size},'Corrupt Release asset: '+name)
    with tempfile.TemporaryDirectory(dir=scratch,prefix='lite-package-check-') as temp:
        root=unpack(bundle/'corpus.tar.gz',Path(temp)/'native',envelope['assets']['corpus.tar.gz']['sha256'])
        native=native_integrity(root)
        require(envelope['native'] == native and envelope['tag'] == tag_for(native['upstreams']),'Wrong corpus/source-pair identity')
        require(envelope['source_pair_sha256'] == digest(native['upstreams']) and envelope['mode'] in ('bootstrap','maintenance'),'Wrong source pair/mode')
        require((envelope['mode'] == 'bootstrap') == (native['version_id'] == BOOTSTRAP_ID and native['parent'] is None),'Wrong bootstrap mode')
        quality_binding(read_json(bundle/'validation.json'),native,root)
        review=read_json(bundle/'notices-review.json')
        require(review['native_version_id'] == native['version_id'] and review['upstreams'] == native['upstreams'] and review['licenses'] == native['licenses'] and review['selected_source_hashes'] == {('repos/'+i['repository']+'/'+i['path']):i['source_sha256'] for i in read_json(root/'selection.json')},'Wrong current-target notice review')
        if restore_to is not None:
            require(not Path(restore_to).exists(),'Restore output exists')
            shutil.copytree(root,restore_to)
    return envelope


def prepare(project, native_root, output, *, quality=None, previous=None, full=None, bootstrap=False):
    """Producer boundary reuses full native compatibility/parity and accepted evidence."""
    project=Path(project).resolve(); native_root=Path(native_root).resolve(); output=Path(output).resolve()
    require(native_root.is_relative_to(project) and output.is_relative_to(project),'Preparation must stay inside Lite')
    protected_inputs=[Path(p).resolve() for p in (quality,previous,full) if p is not None]
    for protected in (native_root,project/'src',project/'scripts',project/'configs',project/'local-baseline',project/'tools',project/'.git',project/'.venv',project/'.venv-app',*protected_inputs):
        require(not output.is_relative_to(protected) and not protected.is_relative_to(output),'Protected package output overlap')
    require(not output.exists(),'Package output exists')
    native=native_integrity(native_root)
    from .lite_baseline import verify_baseline
    verify_baseline(project,native_root,native['build_fingerprint'],expected_id=native['version_id'])
    if bootstrap:
        require(native['version_id'] == BOOTSTRAP_ID,'Explicit bootstrap accepts only verified initial corpus')
        from .lite_validate import retrieval_health
        report={'schema_version':1,'kind':'lite-bootstrap-validation','native':native,
            'technical':{'status':'PASS','errors':[],'r1':retrieval_health(native_root)},
            'quality_monitoring':'NOT_EXECUTED_IMPORTED_BOOTSTRAP','decision':'WARNING','publication_eligible':True,
            'parity':{'status':'IMPORTED_BASELINE_NO_NEW_FULL_INCREMENTAL_BUILD',
                      'artifacts':{n:file_digest(native_root/n) for n in ('corpus.jsonl','selection.json','inventory.json','extraction-graph.json')},
                      'historical_provenance':read_json(native_root/'lite-manifest.json')['identity']['historical_provenance']}}
    else:
        require(quality is not None and previous is not None and full is not None,'Candidate preparation needs real quality and full/previous evidence')
        from .lite_validate import integrity_pair
        integrity_pair(project,Path(previous),native_root,Path(full))
        quality=Path(quality); report=read_json(quality/'quality-report.json')
        expected=read_json(checked_file(quality,'checksums.json')); actual=payload_files(quality); actual.pop('checksums.json',None)
        require(expected==actual and 'quality-report.json' in expected,'Incomplete/corrupt private quality evidence')
    quality_binding(report,native,native_root)
    output.mkdir(parents=True)
    pack(native_root,output/'corpus.tar.gz')
    if bootstrap:write_json(output/'validation.json',report)
    else:shutil.copyfile(quality/'quality-report.json',output/'validation.json')
    selection=read_json(native_root/'selection.json')
    headers={}
    for i in selection:
        raw=checked_file(native_root,'input/repos/'+i['repository']+'/'+i['path']).read_text(encoding='utf-8')
        lines=[line.strip() for line in raw.splitlines() if re.search(r'copyright|SPDX-License-Identifier|licensed under|permission is hereby granted',line,re.I)]
        if lines:headers['repos/'+i['repository']+'/'+i['path']]=lines
    write_json(output/'notices-review.json',{'native_version_id':native['version_id'],'upstreams':native['upstreams'],'licenses':native['licenses'],
        'selected_source_hashes':{'repos/'+i['repository']+'/'+i['path']:i['source_sha256'] for i in selection},
        'embedded_notices':headers,'scope':'Complete selected source bytes and existing project/third-party notices retained; private test distribution only. No public redistribution grant.'})
    envelope={'schema_version':1,'kind':'lite-corpus-release','repository':REPOSITORY,
        'tag':tag_for(native['upstreams']),'source_pair_sha256':digest(native['upstreams']),
        'mode':'bootstrap' if bootstrap else 'maintenance','native':native,
        'assets':{name:{'sha256':file_digest(output/name),'bytes':(output/name).stat().st_size} for name in ASSETS}}
    write_json(output/'release.json',envelope)
    verify_bundle(output,project/'state/tmp')
    return envelope


def verify_private_evidence(bundle, evidence, benchmark):
    """Recheck retained research rows without running retrieval or importing parsers."""
    from .retrieval_evaluation_criteria import outcome
    from .retrieval_evaluation_io import validate_structure
    from .retrieval_evaluation_reports import metric
    evidence=Path(evidence); bundle=Path(bundle); benchmark=Path(benchmark)
    require(file_digest(benchmark)=='bac0b31b74410eaff00246e628187ee07c4aaefb8747ad076f090393b71d1ab7','Wrong private benchmark identity')
    spec=read_json(benchmark);validate_structure(spec); questions={q['id']:q for q in spec['questions']}
    actual=payload_files(evidence);actual.pop('checksums.json',None)
    require(read_json(checked_file(evidence,'checksums.json'))==actual,'Incomplete/corrupt private verification evidence')
    require(checked_file(evidence,'quality-report.json').read_bytes()==checked_file(bundle,'validation.json').read_bytes(),'Wrong private quality report binding')
    report=read_json(bundle/'validation.json')
    require(read_json(checked_file(evidence,'technical.json'))==report['technical'],'Wrong retained mandatory evidence')
    count=0
    for label,condition in report['conditions'].items():
        if condition['status']!='COMPLETE':continue
        file=checked_file(evidence,label+'-rows.json')
        require(file_digest(file)==condition['rows_sha256'],'Wrong raw retrieval rows binding')
        rows=read_json(file); expected={(q['id'],'combined') for q in spec['questions']}|{(q['id'],'documentation_only') for q in spec['questions'] if q['group']=='A'}
        require(len(rows)==len(expected) and {(r['id'],r['mode']) for r in rows}==expected,'Frozen evaluation denominator changed')
        for row in rows:
            q=questions[row['id']]; records=[x['record'] for x in row['top_10']]
            require(row['question']==q['question'] and row['group']==q['group'] and row['strict']==outcome(records,q['requirements']),'Frozen question/predicate/outcome changed')
            require(row['semantic_anchor']==outcome(records,spec['semantic_supplement']['questions'].get(q['id'],q['requirements'])),'Wrong semantic supplement outcome')
            require(row['top_5_ids']==row['top_10_ids'][:5],'Wrong Top-K prefix evidence')
        require(condition['metrics']['combined_primary']==metric([r for r in rows if r['mode']=='combined' and r['group']!='D']) and condition['metrics']['documentation_only']==metric([r for r in rows if r['mode']=='documentation_only']),'Wrong reported retrieval metrics')
        count+=len(rows)
    if report.get('mapping'):
        mapping=read_json(checked_file(evidence,'mapping/version_aware_evidence_report.json'))
        logical=dict(mapping);rid=logical.pop('report_id')
        require(rid==report['mapping']['report_id']=='sha256-'+digest(logical) and mapping['summary']==report['mapping']['summary'],'Wrong detailed mapping evidence')
        require(mapping['target']['package_id']==read_json(bundle/'release.json')['native']['version_id'],'Wrong mapped corpus version')
    return {'status':'VERIFIED','frozen_rows_rescored':count,'private_evidence_published_as_release_assets':False}
