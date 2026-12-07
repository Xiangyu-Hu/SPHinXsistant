"""Actual app binding checks, without sudo or OS isolation claims."""
import ast
import contextlib
import hashlib
import importlib
import inspect
import io
import json
import os
from pathlib import Path
import sys
from .common import require, digest
from . import expert, provenance

def corpus_env(project):
    # Support the inspected app only. Fail closed for hard-coded/unknown variants.
    path=Path(project)/'apps/gradio_app_v1.py'
    tree=ast.parse(path.read_text())
    assignments=[n for n in tree.body if isinstance(n,ast.Assign)
                 and any(isinstance(t,ast.Name) and t.id=='CORPUS_PATH' for t in n.targets)]
    require(len(assignments)==1,'UNSUPPORTED_APPLICATION_CORPUS_BINDING')
    calls=[n for n in ast.walk(assignments[0].value) if isinstance(n,ast.Call)
           and isinstance(n.func,ast.Attribute) and n.func.attr=='get'
           and isinstance(n.func.value,ast.Attribute) and isinstance(n.func.value.value,ast.Name)
           and n.func.value.value.id=='os' and n.func.value.attr=='environ']
    require(len(calls)==1 and calls[0].args and isinstance(calls[0].args[0],ast.Constant)
            and isinstance(calls[0].args[0].value,str),'UNSUPPORTED_APPLICATION_CORPUS_BINDING')
    return calls[0].args[0].value

def bind(spec):
    project=Path(spec['app_checkout']).resolve(); path=Path(spec['corpus_path']).resolve()
    require(digest(path)==spec['corpus_sha256'],'CORPUS_DIGEST_MISMATCH')
    expert.bind_environment(spec)
    provenance.bind_environment(spec)
    key=corpus_env(project);os.environ[key]=str(path)
    sys.path.insert(0,str(project))
    from src import grounded_answer_v1, retrieval_v1
    # Loading and health never invoke the LLM. Runtime service retains normal answering.
    module=importlib.import_module('apps.gradio_app_v1')
    require(Path(module.__file__).resolve()==project/'apps/gradio_app_v1.py','WRONG_APPLICATION_MODULE')
    require(Path(grounded_answer_v1.__file__).resolve()==project/'src/grounded_answer_v1.py'
            and Path(retrieval_v1.__file__).resolve()==project/'src/retrieval_v1.py','WRONG_RETRIEVAL_MODULE')
    require(Path(module.CORPUS_PATH).resolve()==path,'APPLICATION_PATH_MISMATCH')
    with contextlib.redirect_stdout(io.StringIO()):
        app=module.build_app()
    try:
        callbacks=[inspect.unwrap(v.fn) for v in app.fns.values() if v.fn is not None
                   and getattr(inspect.unwrap(v.fn),'__name__','')=='ask']
        assistants=[inspect.getclosurevars(f).nonlocals['assistant'] for f in callbacks]
        require(assistants and all(a is assistants[0] for a in assistants),'CALLBACK_ASSISTANT_MISMATCH')
        retriever=assistants[0].retriever
        raw=path.read_bytes(); rows=[json.loads(line) for line in raw.splitlines() if line]
        require(type(retriever) is retrieval_v1.RetrievalV1 and retriever.records==rows
                and Path(retriever.corpus_path).resolve()==path,'RETRIEVER_BINDING_MISMATCH')
        require(len(rows)==spec['record_count'] and hashlib.sha256(raw).hexdigest()==spec['corpus_sha256'],
                'COMPLETE_CORPUS_MISMATCH')
        queries=spec['queries'];require(1<=len(queries)<=3,'BOUNDED_QUERIES_REQUIRED')
        results=[]
        for probe in queries:
            require(isinstance(probe['query'],str) and 0<len(probe['query'])<=2048,'INVALID_PROBE')
            hits=retriever.search(probe['query'],top_k=5)
            require(hits and all(h.record in rows for h in hits),'RETRIEVAL_NOT_BOUND_TO_CORPUS')
            ids=[h.record['chunk_id'] for h in hits]
            require(set(probe) in ({'query','expected_chunk_id'},{'query','expected_source_path'}),'INVALID_RETRIEVAL_PROBE')
            require((probe.get('expected_chunk_id') in ids) if 'expected_chunk_id' in probe else
                    any(h.record['source_path']==probe['expected_source_path'] for h in hits),
                    'EXPECTED_RETRIEVAL_EVIDENCE_MISSING')
            results.append({'query':probe['query'],'chunk_ids':ids})
        require(digest(path)==spec['corpus_sha256'],'CORPUS_CHANGED_DURING_LOAD')
        expert_proof=expert.binding(assistants[0],spec)
        proof={'metadata':provenance.binding(assistants[0],spec),
               'application_identity':spec.get('application_source',{}).get('identity'),
               'expert':expert_proof,'corpus_path':str(path),'corpus_sha256':spec['corpus_sha256'],'records':len(rows),
               'complete_records_equal':True,'callbacks_share_assistant':True,
               'retriever_class':'src.retrieval_v1.RetrievalV1','corpus_environment_variable':key,
               'retrieval':results,'verification_scope':'LOADING_AND_RETRIEVER_HEALTH_ONLY','llm_calls':False,'app_id':app.app_id,'os_isolation':'NOT_PROVIDED'}
        return app,retriever,proof
    except BaseException:
        with contextlib.redirect_stdout(io.StringIO()): app.close()
        raise
