"""The shipped collection is empty and cannot claim approved expert knowledge."""
import json
from pathlib import Path
import unittest

class ExpertCollectionDeliveryTests(unittest.TestCase):
    def test_empty_collection_and_disabled_default(self):
        root=Path(__file__).resolve().parents[1]
        self.assertEqual(json.loads((root/'expert_knowledge/references.json').read_text()),
                         {'schema_version':1,'entries':[]})
        settings=json.loads((root/'integration/production/config.template.json').read_text())
        self.assertIs(settings['expert']['enabled'],False)
        self.assertIsNone(settings['expert']['qa_path'])
