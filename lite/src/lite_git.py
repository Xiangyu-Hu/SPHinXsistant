"""Portable Git object proof checks; no builder, credential or network dependency."""
import base64
import hashlib
import re
from .corpus_snapshot import SnapshotError
REPOSITORIES = {'SPHinXsys': 'https://github.com/Xiangyu-Hu/SPHinXsys.git',
                'SPHinXsim': 'https://github.com/Xiangyu-Hu/SPHinXsim.git'}

def require(ok, message):
    if not ok:
        raise SnapshotError(message)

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
