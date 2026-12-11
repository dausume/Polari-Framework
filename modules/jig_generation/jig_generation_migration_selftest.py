"""jgn migration step 3: prove the mech assembly builds give IDENTICAL jigs when assembly_jigs reads its knobs and
REGISTRY from the jig_generation rows (step 2) as when it uses the values written in its own code.

For each assembly (the cube cubby; the small two-level shelf when the voron + shopprofiles machine modules are present)
it builds the assembly model once, then for both sources (code, rows) computes jig_bodies, pin_bodies and the solid
saddle candidates, and compares them by a hash of the full output (every design, spec and placement). Then it runs the
whole step proof (prove_assembly, FreeCAD) both ways on the cubby and compares the step lists.

Run: PYTHONPATH=.:modules python3 -m jig_generation.jig_generation_migration_proof
"""
import contextlib
import copy
import hashlib
import importlib
import io
import json
import os
import sys
import types

_results = []


def check(name, ok, detail=''):
    _results.append(bool(ok))
    print('  %s  %s%s' % ('PASS' if ok else 'FAIL', name, '' if ok or not detail else '\n        ' + str(detail)[:600]))


def h(v):
    return hashlib.sha256(json.dumps(v, sort_keys=True, default=str).encode()).hexdigest()[:16]




def base_manager():
    from mech.custom.material_core_selftest import M as CORE
    from mech.custom import extrusion_rows as ops
    from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_VARIANTS
    from mech.mech_motion_seed import mech_seed_pairs
    m = types.SimpleNamespace(objectTables={}, idList=[])
    for c, rows in CORE.objectTables.items():
        m.objectTables[c] = dict(rows)
    for n, _c, rows in mech_seed_pairs():
        if n in ('AnalysisDefinition', 'SolutionDefinition', 'MechMaterialOption', 'MechPartFamily', 'DimensionSource',
                 'ManufacturingCapability', 'ManufacturingLimit'):
            m.objectTables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rows})
    m.objectTables['MechPartVariant'] = {v['name']: types.SimpleNamespace(**copy.deepcopy(v)) for v in SEED_PART_VARIANTS}
    m.objectTables['MechFeature'] = {f['name']: types.SimpleNamespace(**copy.deepcopy(f)) for f in SEED_FEATURES}
    ops.extrusion_refresh(m)
    return m


def with_rows(m, on):
    from jig_generation.jig_generation_seed import tables
    T = tables()
    for c in ('JigKnobSet', 'JigStrategy'):
        if on:
            m.objectTables[c] = {r['name']: types.SimpleNamespace(**r) for r in T[c]}
        else:
            m.objectTables.pop(c, None)


def jig_outputs(m, model):
    from mech.custom import assembly_jigs as aj
    src = aj.use_rows(m)
    jb = aj.jig_bodies(m, copy.deepcopy(model))
    pins = aj.pin_bodies(m, copy.deepcopy(model))
    sc = aj.saddle_candidates(m, copy.deepcopy(model), copy.deepcopy(pins), solid=True)
    return src, dict(jigs=h(jb), pins=h(pins), saddles=h(sc), n=(len(jb), len(pins), len(sc)),
                     designs=sorted({b['design'].get('hash', '') if isinstance(b.get('design'), dict) else ''
                                     for b in jb.values()}))


def machine_pairs(module):
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), module, 'polari-app.json')
    if not os.path.exists(path):
        return None
    mod, _, attr = (json.load(open(path)).get('seedPairs') or '').partition(':')
    return list(getattr(importlib.import_module(mod), attr))


def main():
    from polariNoCode.analysis_calls import call_analysis
    from mech.custom import assembly_geometry as ag
    from mech.custom import assembly_proof as ap
    with contextlib.redirect_stdout(io.StringIO()):
        m = base_manager()
        cub = call_analysis(m, 'mech-parametric-assembly', dict(generator='cubby'))['assembly']
    cases = [('cube cubby', cub)]
    MACH = [machine_pairs(x) for x in ('voron', 'shopprofiles')]
    if None not in MACH:
        with contextlib.redirect_stdout(io.StringIO()):
            for n, cls, rows in MACH[0] + MACH[1]:
                if n in ('ManufacturingCapability', 'ManufacturingLimit', 'AccessProfile', 'ToolAccess'):
                    m.objectTables.setdefault(n, {}).update({r['name']: cls(**r) for r in rows
                                                             if r['name'] not in m.objectTables.get(n, {})})
            C1 = 'novalabs-prusa-core-one-fdm'
            sm = call_analysis(m, 'mech-parametric-assembly', dict(generator='shelf-unit', width_mm=300.0, depth_mm=200.0,
                                                                    height_mm=300.0, levels=2, tile_capability=C1,
                                                                    split_capability=C1))
        if sm.get('assembly'):
            cases.append(('small shelf 300 x 200 x 300, 2 levels', sm['assembly']))
    else:
        print('  SKIP  small shelf: voron / shopprofiles modules not present')

    print('== jig generation, code vs rows ==')
    built = {}
    for label, A in cases:
        model = ag.assembly_model(m, A)
        with_rows(m, False)
        s0, o0 = jig_outputs(m, model)
        with_rows(m, True)
        s1, o1 = jig_outputs(m, model)
        check('%s: code path reads the code (%s)' % (label, s0['REGISTRY']), all(v == 'code' for v in s0.values()), s0)
        check('%s: row path reads the rows (%s)' % (label, s1['REGISTRY']), all(v != 'code' for v in s1.values()), s1)
        check('%s: identical jig bodies, pins and solid saddle candidates (%d jigs, %d pins, %d saddle groups; '
              'hash %s)' % (label, o0['n'][0], o0['n'][1], o0['n'][2], o0['jigs']), o0 == o1, (o0, o1))
        built[label] = o0['n'][0] + o0['n'][2]
    check('at least one assembly produced jigs to compare (%s)' % built, any(built.values()), built)

    if len(cases) > 1:
        label, SA = cases[1]
        print('== whole jigged step session on the %s (FreeCAD, solid jigs), code vs rows ==' % label)
        res = {}
        for on in (False, True):
            with_rows(m, on)
            ap.SESSION.clear()                       # each source builds its own session (no in-memory reuse)
            with contextlib.redirect_stdout(io.StringIO()):
                res[on] = ap.session(m, SA, os.path.join(ag.DEFAULT_ROOT, 'jgn-proof-%s' % ('rows' if on else 'code')),
                                     jigs='solid')
        ok = res[False].get('ok') and res[True].get('ok')
        check('both sessions ran', ok, (res[False].get('error'), res[True].get('error')))
        if ok:
            def steps(r):
                return [(x.get('id'), x.get('kind'), x.get('op_group'), sorted(x.get('moved') or []))
                        for x in r['plan']['steps']]

            def tools(r):
                return h({k: (b.get('variant'), b.get('saddle_group'), b.get('placement') or b.get('pose'))
                          for k, b in r['geo']['model']['bodies'].items() if b.get('role') == 'tool'})
            a, b = steps(res[False]), steps(res[True])
            check('identical step lists (%d steps, %d jig fits)' % (len(a), sum(1 for x in a if x[1] == 'jig-fit')),
                  a == b and len(a) > 0, (len(a), len(b)))
            check('identical saddle choices and tool bodies (variant, group, pose); hash %s' % tools(res[False]),
                  h(res[False]['geo']['model'].get('saddle_choice')) == h(res[True]['geo']['model'].get('saddle_choice'))
                  and tools(res[False]) == tools(res[True]))
            check('the code session recorded the code as its knob source',
                  all(v == 'code' for v in res[False]['geo']['model'].get('jig_knob_source', {'x': 'missing'}).values()),
                  res[False]['geo']['model'].get('jig_knob_source'))
            check('the row session recorded the rows as its knob source', all(v != 'code' for v in res[True]['geo']['model'].get('jig_knob_source', {'x': 'code'}).values()),
                  res[True]['geo']['model'].get('jig_knob_source'))
    with_rows(m, False)
    from mech.custom import assembly_jigs as aj
    aj.use_rows(m)                                       # leave the module on the code values
    ag.close_worker()
    print()
    print('%d/%d checks passed' % (sum(_results), len(_results)))
    sys.exit(0 if all(_results) else 1)


if __name__ == '__main__':
    main()

