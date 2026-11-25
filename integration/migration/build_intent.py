"""Assemble exact Variable bytes/pins from a separately reviewed local packet.

This automates serialization, not authority. It does not change or grant an Owner
approval and does not create keys. The packet's original files stay unchanged.
"""
import argparse,hashlib,json
from pathlib import Path
import provision as p

def build(packet,folder):
    p.no_credentials(packet);need=p.need
    need(packet.get('identity')==p.IDENTITY,'PACKET_IDENTITY_MISMATCH')
    obs=p.read(folder/packet['observation']);p.check_observation(obs)
    result={'schema_version':1,'identity':p.IDENTITY,'configure_writer':packet.get('configure_writer',False),
      'writer_secret_required':packet.get('writer_secret_required',False),'writer':packet.get('writer',{}),
      'review_existing_variables':packet.get('review_existing_variables',[]),'variables':{},'authority_packet':packet['authority_packet']}
    for prefix,relative in packet.get('deployment_files',{}).items():
        need(prefix in p.PAIRS,'UNKNOWN_DEPLOYMENT_KIND')
        path=(folder/relative).resolve();need(path.is_relative_to(folder.resolve()),'PACKET_PATH_ESCAPE')
        raw=path.read_bytes();text=raw.decode('utf-8');json.loads(text)
        result['variables'][prefix+'_JSON']=text;result['variables'][prefix+'_SHA256']=hashlib.sha256(raw).hexdigest()
    if packet.get('lifecycle_policy'):
        policy=packet['lifecycle_policy'];relative=policy['source_file'];path=(folder/relative).resolve()
        need(path.is_relative_to(folder.resolve()),'PACKET_PATH_ESCAPE')
        need(__import__('re').fullmatch(r'configs/[A-Za-z0-9_.-]+\.json',policy['tracked_path']),'INVALID_TRACKED_POLICY_PATH')
        result['variables']['AUTOMATIC_LIFECYCLE_POLICY_PATH']=policy['tracked_path']
        result['variables']['AUTOMATIC_LIFECYCLE_POLICY_SHA256']=hashlib.sha256(path.read_bytes()).hexdigest()
    p.desired(result)
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--packet',type=Path,required=True);parser.add_argument('--output',required=True);a=parser.parse_args()
    p.save(a.output,build(p.read(a.packet),a.packet.resolve().parent))
