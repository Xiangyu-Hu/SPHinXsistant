"""Offline packet assembly tests; never manufacture live authority evidence."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
import provision as p
import build_intent as build
import authority_inputs as authority
from test_provision import Fake,intent

class PacketTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.folder=Path(self.tmp.name)
        self.obs=p.inspect(Fake());(self.folder/'observation.json').write_text(json.dumps(self.obs))
        self.packet={'identity':p.IDENTITY,'observation':'observation.json','authority_packet':{'status':'INDEPENDENTLY_REVIEWED','sha256':'d'*64,'successor_ci_revision':'e'*40}}
    def test_original_json_newline_and_hash_preserved(self):
        text=json.dumps({'repository':p.IDENTITY['repository'],'repository_id':p.IDENTITY['repository_id']})+'\n'
        (self.folder/'continuous.json').write_text(text);self.packet['deployment_files']={'CONTINUOUS_BUILD_DEPLOYMENT':'continuous.json'}
        result=build.build(self.packet,self.folder)
        self.assertEqual(result['variables']['CONTINUOUS_BUILD_DEPLOYMENT_JSON'],text)
        self.assertEqual(result['variables']['CONTINUOUS_BUILD_DEPLOYMENT_SHA256'],p.bytehash(text))
    def test_lifecycle_path_and_byte_hash_are_generated(self):
        raw='{}\n';(self.folder/'policy.json').write_text(raw)
        self.packet['lifecycle_policy']={'source_file':'policy.json','tracked_path':'configs/reviewed.json'}
        self.assertEqual(build.build(self.packet,self.folder)['variables']['AUTOMATIC_LIFECYCLE_POLICY_SHA256'],p.bytehash(raw))
    def test_packet_cannot_escape_deployment_file_directory(self):
        self.packet['deployment_files']={'CONTINUOUS_BUILD_DEPLOYMENT':'../elsewhere.json'}
        with self.assertRaises(p.Refused):build.build(self.packet,self.folder)
    def test_unknown_deployment_kind_is_rejected(self):
        self.packet['deployment_files']={'UNREVIEWED':'x.json'}
        with self.assertRaises(p.Refused):build.build(self.packet,self.folder)
    def test_authority_export_marks_approval_and_renewal_unset(self):
        result=authority.collect(self.obs,intent())
        self.assertEqual(result['authorization'],'NOT_GRANTED');self.assertIsNone(result['owner_approval_records']);self.assertIsNone(result['policy_renewal']['new_expires_at'])
        self.assertIsNone(result['source_identities']['successor_ci_revision']);self.assertEqual(result['environment_ids'],{})

if __name__=='__main__':unittest.main()
