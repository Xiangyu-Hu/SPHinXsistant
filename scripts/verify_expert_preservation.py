"""Read-only comparison with recorded frozen workspace states and local baseline."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
expected = json.loads((ROOT / 'development/workspace-states.json').read_text())
results = {}
for name, before in expected.items():
    path = ROOT.parent / name
    def git(*args):
        return subprocess.check_output(['git', '-C', str(path), *args])
    after = dict(head=git('rev-parse', 'HEAD').decode().strip(),
                 branch=git('branch', '--show-current').decode().strip(),
                 status=git('status', '--porcelain').decode(),
                 tracked_diff_sha256=hashlib.sha256(git('diff', 'HEAD')).hexdigest())
    results[name] = dict(unchanged=after == before, actual=after)
assert all(v['unchanged'] for v in results.values()), results
baseline = 'a4888d33f85c3f321c190b261681402522e6cea0'
protected = ['src/retrieval_v1.py', *[str(p.relative_to(ROOT)) for p in (ROOT / 'tests/retrieval_benchmarks').rglob('*') if p.is_file()],
             *[str(p.relative_to(ROOT)) for p in (ROOT / 'g2deploy').rglob('*.py')]]
for name in protected:
    original = subprocess.check_output(['git', '-C', str(ROOT), 'show', f'{baseline}:{name}'])
    assert (ROOT / name).read_bytes() == original, name
report = dict(status='PASS', workspaces=results, protected_local_files=len(protected),
              scope='HEAD, branch, porcelain status, tracked diff hash; initial untracked contents were not hashed')
(ROOT / 'development/evidence/preservation-final.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(dict(status='PASS', workspaces=len(results), protected_files=len(protected))))
