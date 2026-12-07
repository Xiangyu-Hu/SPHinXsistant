"""Exact aware GitHub API instants; policy serialization stays unchanged."""
from datetime import datetime,timezone
import re

def instant(value):
    # Accept equivalent RFC3339 representations without truncation or tolerance.
    # Python preserves at most microseconds: reject finer, unsupported precision.
    if not isinstance(value,str) or not re.fullmatch(
        r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)',value):
        raise ValueError('INVALID_GITHUB_API_TIME')
    if value.endswith('-00:00') or value[-1]!='Z' and (int(value[-5:-3])>23 or int(value[-2:])>59):
        raise ValueError('INVALID_GITHUB_API_TIME')
    try:
        parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
        if parsed.utcoffset() is None:raise ValueError()
        return parsed.astimezone(timezone.utc)
    except (ValueError,OverflowError):
        raise ValueError('INVALID_GITHUB_API_TIME') from None
