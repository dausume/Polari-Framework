"""
@module jig_generation.custom.jig_checks

Read-only analyses over the jig rows (arc jgn).

  coverage(family)   each family's strategies with build status and hand / machine routes; a strategy without both
                     routes is a named gap (D-plw-12).
  knob_parity()      migration step 1 proof: the seeded rows equal mech.custom.assembly_jigs, and a design hash made
                     from the row knobs equals the one made from the code's dicts.
  registry(manager, stage)   the strategies of a stage in the code's REGISTRY shape (rows first, code fallback) - the
                     reader assembly_jigs will call in migration step 2.
"""
import json

from polariNoCode.analysis_calls import read_only

from jig_generation.objects.jig._shared import loads


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _rows(manager, cls):
    live = list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values()) if manager is not None else []
    if live:
        return live
    from jig_generation.jig_generation_seed import tables
    return tables().get(cls, [])


def knob_set(manager, set_name, version, fallback=None):
    """the knob dict of a set + where it came from: the live row, else the fallback (the code's dict)."""
    for r in _rows(manager, 'JigKnobSet'):
        if _g(r, 'set_name') == set_name and _g(r, 'version') == version:
            k = loads(_g(r, 'knobs_json', '{}'), None)
            if k is not None:
                return k, 'row %s' % _g(r, 'name')
    return fallback, 'code fallback'


def registry(manager, stage=None):
    """REGISTRY entries rebuilt from the strategy rows that carry one, in their order."""
    out = [(int(_g(r, 'order', 0)), loads(_g(r, 'registry_json', '{}'), {})) for r in _rows(manager, 'JigStrategy')]
    return [e for _o, e in sorted(out, key=lambda x: x[0]) if e and (stage is None or e.get('stage') == stage)]


@read_only
def coverage(manager=None, family=''):
    fams = [f for f in _rows(manager, 'JigFamily') if not family or _g(f, 'name') == family]
    strats = _rows(manager, 'JigStrategy')
    out, gaps = [], []
    for f in sorted(fams, key=lambda f: _g(f, 'name')):
        ss = sorted([s for s in strats if _g(s, 'family_ref') == _g(f, 'name')], key=lambda s: int(_g(s, 'order', 0)))
        rows = []
        for s in ss:
            st = _g(s, 'build_status')
            hand, mach = bool(_g(s, 'hand_route')), bool(_g(s, 'machine_route'))
            miss = [] if st == 'no-jig' else [x for x, ok in (('hand route', hand), ('machine route', mach)) if not ok]
            if st == 'not-built':
                miss.append('generator')
            rows.append(dict(strategy=_g(s, 'name'), build_status=st, hand_route=_g(s, 'hand_route'),
                             machine_route=_g(s, 'machine_route'), generator=_g(s, 'generator'), missing=miss))
            gaps += ['%s: %s' % (_g(s, 'name'), m) for m in miss]
        out.append(dict(family=_g(f, 'name'), stage=_g(f, 'stage'), consumer=_g(f, 'consumer_module'), strategies=rows,
                        has_usable=any(r['build_status'] in ('built', 'designed') for r in rows)))
    return dict(ok=True, families=out, gaps=gaps, rule='every jig strategy needs a hand route and a machine route (D-plw-12)')


@read_only
def knob_parity(manager=None):
    from mech.custom import assembly_jigs as aj
    from mech.custom.assembly_geometry import sha
    res = []
    for n in ('JIG', 'FENCE', 'PIN', 'SADDLE', 'PEG'):
        k, src = knob_set(manager, n, aj.VERSION)
        code = getattr(aj, n)
        res.append(dict(set=n, equal=k == code, hash_equal=k is not None and sha(dict(v=aj.VERSION, k=k)) ==
                        sha(dict(v=aj.VERSION, k=code)), source=src))
    reg = registry(manager)
    reg_ok = json.loads(json.dumps(aj.REGISTRY)) == reg
    return dict(ok=True, knob_sets=res, registry_equal=reg_ok, all_equal=reg_ok and all(r['equal'] and r['hash_equal']
                                                                                         for r in res),
                version=aj.VERSION)
