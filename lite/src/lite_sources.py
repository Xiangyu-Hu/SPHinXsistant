"""Technical Git proofs reused verbatim from the verified Strict source.

No approval, registry, policy or publication imports. Proofs establish Git object
integrity; the caller obtains target revisions from the allowlisted remote refs.
"""
import base64
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
from .corpus_snapshot import SnapshotError
from .corpus_snapshot_build import selected_files
REPOSITORIES = {'SPHinXsys': 'https://github.com/Xiangyu-Hu/SPHinXsys.git',
                'SPHinXsim': 'https://github.com/Xiangyu-Hu/SPHinXsim.git'}
REFS = {'SPHinXsys': 'master', 'SPHinXsim': 'main'}

def require(ok, message):
    if not ok:
        raise SnapshotError(message)

def _git(root, *args):
    env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'GIT_NO_REPLACE_OBJECTS': '1',
           'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull}
    return subprocess.check_output(['git', '--no-optional-locks', '-c', 'core.fsmonitor=false',
                                   '-C', str(root), *args], env=env, stderr=subprocess.PIPE)

def _object(raw, kind):
    return hashlib.sha1(kind.encode() + b' ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()

def _encoded(raw):
    return base64.b64encode(raw).decode('ascii')

def _decoded(value, kind, oid):
    raw = base64.b64decode(value, validate=True)
    require(_object(raw, kind) == oid, 'Git object checksum mismatch')
    return raw

def _commit(raw):
    header = raw.split(b'\n\n', 1)[0].splitlines()
    trees = [s[5:].decode('ascii') for s in header if s.startswith(b'tree ')]
    parents = [s[7:].decode('ascii') for s in header if s.startswith(b'parent ')]
    require(len(trees) == 1 and re.fullmatch('[0-9a-f]{40}', trees[0]), 'Invalid commit tree')
    return trees[0], parents

def _tree(raw):
    entries = {}; cursor = 0
    while cursor < len(raw):
        space = raw.index(b' ', cursor); end = raw.index(b'\0', space)
        mode = raw[cursor:space].decode('ascii'); name = raw[space + 1:end].decode('utf-8')
        require(name not in entries and '/' not in name and name not in ('.', '..'), 'Invalid Git tree entry')
        oid = raw[end + 1:end + 21]
        require(len(oid) == 20, 'Truncated tree object')
        entries[name] = (mode, oid.hex()); cursor = end + 21
    return entries

def verify_proof(proof, selection):
    """Offline commit -> tree -> path -> raw blob chain, with no original root."""
    require(set(proof) == {'repository', 'url', 'commit', 'commit_raw', 'trees'}, 'Invalid Git proof schema')
    repo = proof['repository']
    require(proof['url'] == REPOSITORIES.get(repo), 'Incorrect repository identity')
    tree, _ = _commit(_decoded(proof['commit_raw'], 'commit', proof['commit']))
    objects = {oid: _tree(_decoded(raw, 'tree', oid)) for oid, raw in proof['trees'].items()}
    used = set()
    for item in selection:
        if item['repository'] != repo:
            continue
        current = tree
        parts = item['path'].split('/')
        for index, name in enumerate(parts):
            require(current in objects, 'Missing Git directory proof')
            used.add(current)
            mode, oid = objects[current].get(name, (None, None))
            if index == len(parts) - 1:
                require((mode, oid) == (item['git_mode'], item['git_blob']), 'Selected bytes/mode differ from Git tree')
            else:
                require(mode == '40000', 'Unsupported symlink/gitlink path')
                current = oid
    require(used == set(objects), 'Extraneous/unbound Git tree proof')
    return proof['commit']

def verify_sources(project, source, revisions):
    require(set(revisions) == set(REPOSITORIES) and all(isinstance(s, str) and
            re.fullmatch('[0-9a-f]{40}', s) for s in revisions.values()), 'Invalid exact commit pair')
    source = Path(source)
    for repo in REPOSITORIES:
        root = source / 'repos' / repo
        require(not root.is_symlink() and root.resolve().is_relative_to(source.resolve()), 'Unsafe checkout root')
        require(_git(root, 'rev-parse', '--show-toplevel').decode().strip() == str(root.resolve()), 'Not a standalone checkout')
        require(_git(root, 'remote', 'get-url', 'origin').decode().strip() == REPOSITORIES[repo], 'Incorrect repository identity')
        require(_git(root, 'rev-parse', 'HEAD').decode().strip() == revisions[repo], 'Incorrect declared Git commit')
        require(_git(root, 'cat-file', '-t', revisions[repo]).strip() == b'commit', 'Missing commit object')
        require(not _git(root, '-c', 'core.fileMode=true', 'status', '--porcelain=v1', '--untracked-files=all', '--ignore-submodules=none'), 'Dirty source checkout')
    selection = selected_files(project, source)
    proofs = {}
    for repo, sha in revisions.items():
        root = source / 'repos' / repo
        raw = _git(root, 'cat-file', 'commit', sha)
        top, _ = _commit(raw); objects = {}
        for item in selection:
            if item['repository'] != repo:
                continue
            path = root / item['path']
            require(all(not p.is_symlink() for p in [path, *path.parents] if p.is_relative_to(root)), 'Symlink source path')
            require(stat.S_ISREG(path.stat().st_mode), 'Nonregular selected source')
            current = top
            for index, name in enumerate(item['path'].split('/')):
                if current not in objects:
                    objects[current] = _git(root, 'cat-file', 'tree', current)
                mode, oid = _tree(objects[current]).get(name, (None, None))
                if index == len(item['path'].split('/')) - 1:
                    require((mode, oid) == (item['git_mode'], item['git_blob']), 'Selected bytes/mode differ from Git tree')
                else:
                    require(mode == '40000', 'Unsupported symlink/gitlink path'); current = oid
        proofs[repo] = {'repository': repo, 'url': REPOSITORIES[repo], 'commit': sha,
                       'commit_raw': _encoded(raw), 'trees': {k: _encoded(v) for k, v in sorted(objects.items())}}
        verify_proof(proofs[repo], selection)
    return selection, proofs


def detect(previous, resolver=None):
    """Resolve each remote ref once; the resulting exact pair is frozen input."""
    from scripts.check_upstream_updates import query_latest_commit
    resolver = resolver or query_latest_commit
    require(set(previous) == set(REPOSITORIES), 'Invalid previous source pair')
    target = {repo: resolver(url, REFS[repo]) for repo, url in REPOSITORIES.items()}
    require(all(re.fullmatch('[0-9a-f]{40}', value) for value in target.values()), 'Invalid target commit')
    return {'previous': previous, 'target': target, 'changed': [repo for repo in target if target[repo] != previous[repo]],
            'refs': REFS, 'repositories': REPOSITORIES}


def checkout(source, revisions):
    """Only existing independently provisioned checkouts; never modify a remote."""
    for repo, revision in revisions.items():
        root = Path(source) / 'repos' / repo
        require(_git(root, 'remote', 'get-url', 'origin').decode().strip() == REPOSITORIES[repo], 'Incorrect repository identity')
        require(not _git(root, 'status', '--porcelain=v1', '--untracked-files=all'), 'Dirty checkout before freezing')
        _git(root, 'fetch', '--no-tags', 'origin', revision)
        _git(root, 'checkout', '--detach', revision)
