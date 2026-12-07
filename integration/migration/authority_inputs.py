"""Prepare destination binding inputs, not policy/approval/observation evidence.

Only real IDs from an authenticated inspection are exported. No timestamps are
promoted into Owner attestations. No policy is renewed automatically.
"""
import argparse,hashlib,json
from pathlib import Path
import provision as p

def collect(observation,intent):
    p.check_observation(observation);desired=p.desired(intent)
    r=observation['resources'];ids=observation['observed_ids']
    inputs={'schema_version':1,'purpose':'DESTINATION_SUCCESSOR_BINDING_INPUTS_ONLY','authorization':'NOT_GRANTED',
       'identity':observation['identity'],'observed_head':r['head'],'inspection_sha256':observation['fingerprint'],
       'environment_ids':ids.get('environments',{}),'ruleset_ids':ids.get('rulesets',{}),
       'app_installation':r.get('app_installation'),'release_assets':r.get('releases'),
       'source_identities':{'frozen_ci':'90600b5f0e9809397d3a6c0d98eff180c2d16cfd',
          'deployment_origin':'b85afc67d8532c812503777895b3f1b499205714',
          'expert_origin':'f7c21cc2997f1450894154fef6de97014107d2d9',
          'accepted_application':'3af7dd13b7e2d5d9ad3ae5eb1748e4ff2f4bc140',
          'successor_ci_revision':None,'successor_application_revision':None},
       'governance_observation':None,'owner_approval_records':None,'hosted_acceptance':None,
       'policy_renewal':{'previous_expiry':'2026-12-09T00:00:00Z','new_valid_from':None,'new_expires_at':None,
          'instruction':'Use current explicit policy validity and genuine protected Owner review; null expiry means until revocation, never a clock override or automatic rewrite.'},
       'destination_variables_sha256':{name:p.bytehash(value) for name,value in desired['variables'].items()},
       'unresolved':['Independently review successor source contracts and all affected hash dependencies.',
          'Bind actual workflow IDs/revisions, protected Environment/ruleset IDs, App/install identity and immutable approved asset locators.',
          'Use actual scoped configuration evidence, accurately labelled with its authenticated principal, pinned by protected Owner policy review.',
          'Obtain actual existing Owner approvals/admission and hosted evidence. Setup observations are not those approvals.']}
    return inputs

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--observation',required=True);a.add_argument('--intent',required=True);a.add_argument('--output',required=True);args=a.parse_args()
    p.save(args.output,collect(p.read(args.observation),p.read(args.intent)))
