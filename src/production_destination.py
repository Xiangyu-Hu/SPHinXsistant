"""Closed destination identity. Missing provisioning is never inferred as safe.

This tracked input must be completed from actual observations before final
contracts/Genesis are sealed. It is not a policy, approval or token source.
"""
import json
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / 'configs/production_resources.json'
IDENTITY = {'repository': 'Xiangyu-Hu/SPHinXsistant', 'repository_id': 1375879845,
            'default_branch': 'main', 'owner_id': 37415154,
            'writer_app_id': 6026750, 'writer_installation_id': 188308400,
            'writer_app_owner_id': 239840087}

def resources():
    value = json.loads(PATH.read_text())
    if value.get('schema_version') != 1 or any(
            type(value.get(k)) is not type(v) or value[k] != v for k,v in IDENTITY.items()):
        raise ValueError('DESTINATION_IDENTITY_MISMATCH')
    return value

def require_provisioned():
    value = resources()
    if value.get('provisioning_verified') is not True or value.get('writer_ownership_approved') is not True:
        raise ValueError('DESTINATION_NOT_PROVISIONED_OR_APPROVED')
    for domain, names in [('environments', ('ci-v2-audit-writer','ci-v2-automatic-writer')),
                          ('rulesets', ('history','writer','source'))]:
        rows = value.get(domain,{})
        if set(rows) != set(names) or any(type(rows[n]) is not int or rows[n] <= 0 for n in names):
            raise ValueError('DESTINATION_RESOURCE_IDS_UNRESOLVED')
    pin = value.get('credential_observation_sha256')
    if not isinstance(pin,str) or len(pin)!=64 or any(c not in '0123456789abcdef' for c in pin):
        raise ValueError('DESTINATION_OWNER_OBSERVATION_UNRESOLVED')
    return value
