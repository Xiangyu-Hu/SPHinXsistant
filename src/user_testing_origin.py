"""Small shared origin boundary for existing user-testing consumers."""
from __future__ import annotations

import os

USER_TESTING_ORIGIN = 'user_testing'
DEMO_ORIGIN = 'synthetic_demo'

# Fixed compatibility exclusions for the eight individually verified pre-marker
# sessions. See development/evidence/synthetic-session-relocation.json. These
# identities remain excluded if original archives are copied back or rated later.
# This is not a general tester-name/model heuristic or an identity registry.
LEGACY_DEMO_SESSION_IDS = frozenset({
    'session_20261125_104344_6165ea',
    'session_20261125_104344_a1e2e4',
    'session_20261125_104345_139277',
    'session_20261125_104446_1b2e73',
    'session_20261125_104446_35bc16',
    'session_20261125_104447_e2f5c0',
    'session_20261125_104448_b15f56',
    'session_20261125_105933_b08eae',
})


def runtime_is_demo() -> bool:
    """Application configuration only; never infer origin from UI inputs."""
    return os.environ.get('SPHINX_EXPERT_MODE') == 'synthetic-demo'


def excluded_from_normal_review(record: dict) -> bool:
    """Missing markers remain legacy/unknown, never proof of genuine review.

    Unknown explicit origins fail closed. Confirmed historical demo identities
    cannot be relabelled ordinary by adding or changing an origin field.
    """
    return (
        ('session_origin' in record and record['session_origin'] != USER_TESTING_ORIGIN)
        or (isinstance(record.get('session_id'), str)
            and record['session_id'] in LEGACY_DEMO_SESSION_IDS)
    )
