"""Derive existing CI contract hashes from a reviewed exact execution checkout.

No new contract/registry/authority mechanism; existing project builders execute
unchanged. Output is source evidence only and cannot grant Owner authorization.
"""
import argparse,hashlib,json,os
from pathlib import Path
import subprocess,sys
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--checkout',type=Path,required=True);p.add_argument('--expected-revision',required=True);p.add_argument('--output',type=Path,required=True)
a=p.parse_args();checkout=a.checkout.resolve()
assert __import__('re').fullmatch('[0-9a-f]{40}',a.expected_revision)
assert subprocess.check_output(['git','-C',str(checkout),'rev-parse','HEAD']).decode().strip()==a.expected_revision
subprocess.run(['git','-C',str(checkout),'diff','--quiet','HEAD','--'],check=True)
assert not subprocess.check_output(['git','-C',str(checkout),'ls-files','--others','--exclude-standard','--','src','scripts','configs','.github']).strip()
sys.path.insert(0,str(checkout))
from src.corpus_snapshot import digest
from src import genuine_continuous_execution as genuine,automatic_lifecycle_policy as automatic
from src import hosted_parent_authority_transition as transition
assert Path(genuine.__file__).resolve().is_relative_to(checkout)
contracts={'continuous_execution':genuine.contract(checkout),'automatic_lifecycle_v3':automatic.contract(checkout,profile=3),'parent_transition':transition.contract(checkout)}
result={'purpose':'EXISTING_SOURCE_CONTRACT_INPUTS_ONLY','authorization':'NOT_GRANTED','execution_revision':a.expected_revision,
        'application_identity':'distinct; not inferred from execution checkout','canonical_sha256':{k:digest(v) for k,v in contracts.items()},
        'contracts':contracts,'hosted_acceptance':'NOT EXECUTED','owner_approval':None}
a.output.parent.mkdir(parents=True,exist_ok=True)
fd=os.open(a.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
with os.fdopen(fd,'w') as stream:json.dump(result,stream,indent=2);stream.write('\n')
print(json.dumps({'status':'SOURCE_INPUTS_DERIVED','execution_revision':a.expected_revision,'authority_granted':False}))
