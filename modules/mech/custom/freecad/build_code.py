"""@module mech.custom.freecad.build_code
mj-3: the code a B-rep BUILD runs (assembly_worker.build_spec and the family builders it calls), hashed as one value.
The isle's cad-engines image bakes the framework's mech code; a caller and the engine must agree on THIS hash, not on
the whole framework commit, so a framework release that does not touch the build keeps working (pol-core, 2026-12-21),
while a change to any file below makes the engine refuse (409) until its image is rebuilt. Pure stdlib: both sides
import it (the engine with /srv/framework/modules on its path).
"""
import hashlib
import os

#: relative to the framework's modules/ folder; every file build_spec imports for a spec kind
BUILD_FILES = (
    'mech/custom/freecad/assembly_worker.py',
    'mech/custom/freecad/build_code.py',
    'mech/custom/families/corner_cube.py',
    'mech/custom/families/formed_steel.py',
    'mech/custom/voron/build_rows.py',
)


def build_code_sha(modules_dir):
    """sha256 over (path, file sha256) of BUILD_FILES under modules_dir; a missing file is part of the hash."""
    h = hashlib.sha256()
    for rel in BUILD_FILES:
        p = os.path.join(modules_dir, rel)
        d = hashlib.sha256(open(p, 'rb').read()).hexdigest() if os.path.exists(p) else 'missing'
        h.update(('%s %s\n' % (rel, d)).encode())
    return h.hexdigest()
