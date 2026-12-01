"""
@module mech.custom.animation.script

Load and validate a motion script (schema "assembly-motion/1", written by the step / proof engine). A malformed script is
refused with ScriptError(code, detail): the code names the reason (e.g. "unknown-body", "bad-rotation"). Optional
fields the contract does not name are ignored. Optional fields used when present:
  top level  "subassemblies" (coordinator addendum 2026-11-29)
  step       "subassembly", "moved_subassemblies", "simulated" (sampled poses, see timeline), proof "coverage"
"""
import json
import math
from pathlib import Path

SCHEMA = 'assembly-motion/1'
KINDS = ('linear', 'rotate', 'screw')
GRADES = ('valid', 'provisional', 'invalid')
VERDICTS = ('pass', 'fail', 'gap')


class ScriptError(ValueError):
    def __init__(self, code, detail=''):
        self.code, self.detail = code, detail
        super().__init__('%s: %s' % (code, detail) if detail else code)


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _vec(v, n=3):
    return isinstance(v, list) and len(v) == n and all(_num(c) for c in v)


def check_pose(p, where):
    if not isinstance(p, dict):
        raise ScriptError('bad-pose', where + ' is not an object')
    if not _vec(p.get('pos')):
        raise ScriptError('bad-pose', where + '.pos must be 3 numbers')
    r = p.get('rot')
    if not (isinstance(r, list) and len(r) == 3 and all(_vec(row) for row in r)):
        raise ScriptError('bad-rotation', where + '.rot must be a 3x3 matrix')
    for i in range(3):
        for j in range(3):
            d = sum(r[k][i] * r[k][j] for k in range(3)) - (1.0 if i == j else 0.0)
            if abs(d) > 1e-4:
                raise ScriptError('bad-rotation', where + '.rot is not orthonormal')
    det = (r[0][0] * (r[1][1] * r[2][2] - r[1][2] * r[2][1]) - r[0][1] * (r[1][0] * r[2][2] - r[1][2] * r[2][0])
           + r[0][2] * (r[1][0] * r[2][1] - r[1][1] * r[2][0]))
    if abs(det - 1) > 1e-4:
        raise ScriptError('bad-rotation', where + '.rot has determinant %.4f (a reflection or scale)' % det)


def _rel(path, where):
    if not isinstance(path, str) or not path or path.startswith('/') or '\\' in path or '..' in Path(path).parts:
        raise ScriptError('bad-path', where + ' must be a relative path inside the script folder')


def validate(s):
    if not isinstance(s, dict):
        raise ScriptError('not-an-object')
    if s.get('schema') != SCHEMA:
        raise ScriptError('bad-schema', 'expected %r, got %r' % (SCHEMA, s.get('schema')))
    for k in ('assembly', 'bodies', 'steps', 'final'):
        if k not in s:
            raise ScriptError('missing-field', k)
    if s.get('units', 'mm') != 'mm':
        raise ScriptError('bad-units', 'only mm is supported, got %r' % s.get('units'))
    if not isinstance(s['bodies'], list) or not s['bodies']:
        raise ScriptError('no-bodies')
    if not isinstance(s['steps'], list):
        raise ScriptError('bad-steps', 'steps must be a list')
    if not isinstance(s['final'], dict):
        raise ScriptError('bad-final', 'final must be an object')
    for k in ('up', 'down'):
        if k in s and not (_vec(s[k]) and any(s[k])):
            raise ScriptError('bad-direction', k)
    ids = set()
    for i, b in enumerate(s['bodies']):
        w = 'bodies[%d]' % i
        if not isinstance(b, dict) or not isinstance(b.get('id'), str) or not b['id']:
            raise ScriptError('bad-body', w + ' needs a string id')
        if b['id'] in ids:
            raise ScriptError('duplicate-body', b['id'])
        ids.add(b['id'])
        if not isinstance(b.get('variant'), str) or not b['variant']:
            raise ScriptError('bad-body', b['id'] + ' needs a variant')
        _rel(b.get('mesh'), b['id'] + '.mesh')
        check_pose(b.get('final_pose'), b['id'] + '.final_pose')
        if b.get('mass_g') is not None and not _num(b['mass_g']):
            raise ScriptError('bad-body', b['id'] + '.mass_g')
    subs = {}
    for i, sa in enumerate(s.get('subassemblies') or []):
        if not isinstance(sa, dict) or not isinstance(sa.get('id'), str) or not sa['id']:
            raise ScriptError('bad-subassembly', 'subassemblies[%d] needs an id' % i)
        if sa['id'] in subs or sa['id'] in ids:
            raise ScriptError('duplicate-subassembly', sa['id'])
        subs[sa['id']] = sa
    for sa in subs.values():
        for m in sa.get('members') or []:
            if m not in ids and m not in subs:
                raise ScriptError('unknown-member', '%s lists %r' % (sa['id'], m))
        for m in sa.get('instances') or []:
            if not isinstance(m, str):
                raise ScriptError('bad-subassembly', sa['id'] + '.instances')
    # sub-assembly nesting must be a tree
    def walk(sid, seen):
        if sid in seen:
            raise ScriptError('subassembly-cycle', ' -> '.join(seen + [sid]))
        for m in subs[sid].get('members') or []:
            if m in subs:
                walk(m, seen + [sid])
    for sid in subs:
        walk(sid, [])
    steps, seqs = set(), set()
    for i, st in enumerate(s['steps']):
        w = 'steps[%d]' % i
        if not isinstance(st, dict) or 'id' not in st:
            raise ScriptError('bad-step', w + ' needs an id')
        if st['id'] in steps:
            raise ScriptError('duplicate-step', str(st['id']))
        steps.add(st['id'])
        if not isinstance(st.get('seq'), int) or isinstance(st.get('seq'), bool):
            raise ScriptError('bad-step', '%s.seq must be an integer' % st['id'])
        if st['seq'] in seqs:
            raise ScriptError('duplicate-seq', str(st['seq']))
        seqs.add(st['seq'])
        for b in st.get('moved') or []:
            if b not in ids:
                raise ScriptError('unknown-body', '%s.moved lists %r' % (st['id'], b))
        if st.get('subassembly') is not None and st['subassembly'] not in subs:
            raise ScriptError('unknown-subassembly', '%s.subassembly %r' % (st['id'], st['subassembly']))
        for m in st.get('moved_subassemblies') or []:
            if m not in subs:
                raise ScriptError('unknown-subassembly', '%s.moved_subassemblies %r' % (st['id'], m))
        if not isinstance(st.get('motions', []), list):
            raise ScriptError('bad-step', '%s.motions must be a list' % st['id'])
        for j, mo in enumerate(st.get('motions') or []):
            mw = '%s.motions[%d]' % (st['id'], j)
            if not isinstance(mo, dict) or mo.get('body') not in ids:
                raise ScriptError('unknown-body', mw + '.body %r' % (mo.get('body') if isinstance(mo, dict) else mo))
            if mo.get('kind') not in KINDS:
                raise ScriptError('bad-motion-kind', mw + ' kind %r' % mo.get('kind'))
            check_pose(mo.get('start_pose'), mw + '.start_pose')
            check_pose(mo.get('end_pose'), mw + '.end_pose')
            if mo['kind'] in ('rotate', 'screw'):
                if not (_vec(mo.get('axis')) and any(abs(c) > 1e-12 for c in mo['axis'])):
                    raise ScriptError('bad-axis', mw + ' needs a non-zero axis')
            if mo['kind'] == 'rotate' and not _num(mo.get('angle_deg')):
                raise ScriptError('missing-field', mw + '.angle_deg')
            if mo['kind'] == 'screw':
                for k in ('pitch_mm', 'turns'):
                    if not _num(mo.get(k)):
                        raise ScriptError('missing-field', mw + '.' + k)
        if st.get('duration_hint_s') is not None and not (_num(st['duration_hint_s']) and st['duration_hint_s'] >= 0):
            raise ScriptError('bad-step', '%s.duration_hint_s' % st['id'])
        pr = st.get('proof')
        if not isinstance(pr, dict):
            raise ScriptError('missing-field', '%s.proof' % st['id'])
        if pr.get('grade') not in GRADES:
            raise ScriptError('bad-grade', '%s.proof.grade %r' % (st['id'], pr.get('grade')))
        for c in pr.get('checks') or []:
            if not isinstance(c, dict) or c.get('verdict') not in VERDICTS:
                raise ScriptError('bad-verdict', '%s check %r' % (st['id'], c.get('name') if isinstance(c, dict) else c))
        if st.get('physics') is not None and not isinstance(st['physics'], dict):
            raise ScriptError('bad-step', '%s.physics must be an object' % st['id'])
    return s


def load(path):
    """Parse + validate. Returns (script, folder)."""
    p = Path(path)
    try:
        s = json.loads(p.read_text())
    except FileNotFoundError:
        raise ScriptError('no-file', str(p))
    except json.JSONDecodeError as e:
        raise ScriptError('bad-json', str(e))
    return validate(s), p.parent
