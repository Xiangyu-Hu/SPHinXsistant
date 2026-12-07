"""No timestamp tolerance, naive local time or loss of supported precision."""
from datetime import datetime,timezone
import unittest
from src.github_api_time import instant
from src.continuous_build_policy import _time as policy_time

class ApiTimeTests(unittest.TestCase):
    def test_equivalent_offsets_and_zero_precision_are_the_same_instant(self):
        canonical=instant('2026-12-07T06:17:00Z')
        for value in ('2026-12-07T06:17:00+00:00','2026-12-07T06:17:00.000000Z',
                      '2026-12-07T07:17:00+01:00','2026-12-07T01:17:00-05:00'):
            self.assertEqual(instant(value),canonical)
            self.assertEqual(instant(value).isoformat(),'2026-12-07T06:17:00+00:00')

    def test_fractional_precision_is_preserved_and_real_differences_remain(self):
        self.assertEqual(instant('2026-12-07T06:17:00.12Z').microsecond,120000)
        self.assertNotEqual(instant('2026-12-07T06:17:00.000001Z'),instant('2026-12-07T06:17:00Z'))
        self.assertNotEqual(instant('2026-12-07T06:17:01Z'),instant('2026-12-07T06:17:00Z'))

    def test_malformed_naive_and_precision_losing_values_are_rejected(self):
        for value in (None,True,1,'2026-12-07T06:17:00','2026-12-07 06:17:00Z',
                      '2026-13-07T06:17:00Z','2026-12-07T06:17:00.1234567Z',
                      '2026-12-07T06:17:00+24:00','2026-12-07T06:17:60Z'):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError,'INVALID_GITHUB_API_TIME'):instant(value)
        for offset in ('+00:60','+23:99','-00:00'):
            with self.assertRaisesRegex(ValueError,'INVALID_GITHUB_API_TIME'):instant('2026-12-07T06:17:00'+offset)

    def test_policy_time_format_and_authority_intervals_are_unchanged(self):
        self.assertEqual(policy_time('2026-12-07T06:17:00Z'),instant('2026-12-07T06:17:00Z'))
        with self.assertRaises(Exception):policy_time('2026-12-07T07:17:00+01:00')
