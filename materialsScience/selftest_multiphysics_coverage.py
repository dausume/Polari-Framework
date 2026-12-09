"""mpe-0 selftest (states updated for mpe-1): PhysicsInterface seed, template cell tags, and the coverage grid — hand-computed checks.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_multiphysics_coverage

The expected cell states below are the plan's §3 hand table (MULTIPHYSICS_ENGINE_PLAN.md), with the capability of
each requirement fixed by a stub (fem/always/darcy live, ngspice absent) so the grid is deterministic.
"""
import ast
import json
import os
from types import SimpleNamespace

from materialsScience import multiphysics_coverage as mc
from materialsScience.engine_model_seed import SEED_ENGINE_MODEL_TEMPLATES
from materialsScience.physics_interface import DIMENSIONS, interface_problems, template_cell_problems
from materialsScience.physics_interface_seed import (CELL_TAGS, SEED_IMPLEMENTATION_CELLS, SEED_PHYSICS_INTERFACES,
                                                     coverage_seed_rows)
from materialsScience.scale_execution import ENGINE_REGISTRY

PASSED = FAILED = 0
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _defines(ref):
    """module:function -> the function is defined at module top level (read with ast; nothing imported)."""
    mod, fn = ref.split(':')
    rel = mod.replace('.', os.sep) + '.py'
    for base in (ROOT, os.path.join(ROOT, 'modules')):
        path = os.path.join(base, rel)
        if os.path.exists(path):
            tree = ast.parse(open(path).read())
            return any(isinstance(n, ast.FunctionDef) and n.name == fn for n in tree.body)
    return False


def _mgr(interfaces, templates):
    def table(rows):
        return {r['name']: SimpleNamespace(**{'enabled': True, **r}) for r in rows}
    return SimpleNamespace(objectTables={'PhysicsInterface': table(interfaces), 'EngineModelTemplate': table(templates)})


LIVE = {'fem': True, 'always': True, 'darcy': True, 'ngspice': False, 'kwant': False}
STEPPER_PRESENT = any(c["implementation_ref"].startswith("motors.custom.stepper_dynamics") for c in SEED_IMPLEMENTATION_CELLS)


def stub_capability(req):
    ok = LIVE.get(str(req).split('.')[0], False)
    return ok, {'available': ok, 'suggestion': None if ok else {'knob': 'stub: %s absent' % req}}


# --- the catalog is well formed ---
names = [r['name'] for r in SEED_PHYSICS_INTERFACES]
check('15 physics, names unique', len(names) == 15 and len(set(names)) == 15, names)
for r in SEED_PHYSICS_INTERFACES:
    check('interface well formed: %s' % r['name'], interface_problems(r) == [], interface_problems(r))

# --- every cell is tagged correctly and points at real code ---
tagged = [t for t in SEED_ENGINE_MODEL_TEMPLATES if t.get('physics_interface')]
check('existing templates tagged additively (5)', {t['name'] for t in tagged} == set(CELL_TAGS), [t['name'] for t in tagged])
check('untagged templates keep no physics (DFT stays out)',
      all(not t.get('physics_interface') for t in SEED_ENGINE_MODEL_TEMPLATES if t['engine_kind'] == 'dft'))
for t in tagged + SEED_IMPLEMENTATION_CELLS:
    check('cell tags valid: %s' % t['name'], template_cell_problems(t, set(names)) == [],
          template_cell_problems(t, set(names)))
for t in SEED_IMPLEMENTATION_CELLS:
    check('implementation exists: %s' % t['implementation_ref'], _defines(t['implementation_ref']))
    # mpe-1: a cell is either catalog-only (no key) or carries the registry key whose adapter runs its engine
    check('cell key is empty or a registry key: %s' % t['name'],
          t['engine_key'] == '' or t['engine_key'] in ENGINE_REGISTRY, t['engine_key'])
for t in tagged:
    check('tagged template is in the registry: %s' % t['name'], t['engine_key'] in ENGINE_REGISTRY)
cell_names = [t['name'] for t in SEED_IMPLEMENTATION_CELLS]
check('cell names unique', len(cell_names) == len(set(cell_names)))

# --- the grid matches the plan's hand table ---
mgr = _mgr(SEED_PHYSICS_INTERFACES, SEED_ENGINE_MODEL_TEMPLATES + SEED_IMPLEMENTATION_CELLS)
grid = mc.coverage(mgr, capability_fn=stub_capability, registry=ENGINE_REGISTRY)
check('grid ok, no data problems', grid['ok'] and grid['problems'] == [], grid.get('problems'))
cell = {(row['physics'], d): c for row in grid['rows'] for d, c in row['cells'].items()}
EXPECTED = {   # hand table after mpe-1 (adapters + closed-form cells); plan §3
    ('heat-conduction', '2d-planar'): 'runnable',          # fem-steady-conduction, fem.conduction
    ('linear-elasticity', '2d-planar'): 'runnable',        # fem-elasticity-2d
    ('homogenisation', '2d-planar'): 'runnable',           # effective conductivity / permeability
    ('homogenisation', 'analytic'): 'runnable',            # percolation, analytic registry key
    ('magnetostatics', '2d-planar'): 'runnable',           # fem.magnetostatic-2d adapter
    ('magnetostatics', 'lumped'): 'runnable',    # mpe-8 table.solenoid-inductance (netlist cell stays catalog-only)
    ('magnetostatics', 'analytic'): 'runnable',            # dipole / wire adapters, solenoid / loop closed forms
    ('porous-flow', '2d-planar'): 'runnable',              # fem.darcy-head (darcy live in the stub)
    ('porous-flow', 'analytic'): 'runnable',               # darcy_1d
    ('heat-conduction', '2d-plate'): 'runnable',
    ('heat-transient', '2d-plate'): 'runnable',
    ('heat-conduction', 'lumped'): 'runnable',             # lumped.thermal-rc
    ('heat-conduction', 'analytic'): 'runnable',           # slab_conduction
    ('heat-transient', 'analytic'): 'runnable',            # lumped_capacity
    ('linear-elasticity', 'analytic'): 'runnable',         # cantilever, Lame
    ('thermal-expansion', 'analytic'): 'runnable',
    ('electric-current', 'analytic'): 'runnable',          # wire_resistance
    ('magnetoquasistatics', 'analytic'): 'runnable',       # skin_depth
    ('circuit', 'analytic'): 'runnable',                   # rl_step
    ('rigid-motion', '1d'): 'runnable',                    # mech.motion-1dof
    ('contact', 'analytic'): 'runnable',                   # contact.hertz-point
    ('electric-current', 'lumped'): 'not-meaningful',      # its lumped level IS the circuit physics
    ('circuit', 'lumped'): 'needs-capability',             # every circuit cell needs ngspice; absent in the stub
    ('circuit', '3d'): 'not-meaningful',
    ('semiconductor-device', 'analytic'): 'runnable',      # F0 band structure, cnt.material-values
    ('semiconductor-device', 'lumped'): 'catalog-only',    # F1 VS compact model, silicon MOSFET rows
    ('semiconductor-device', '1d'): 'catalog-only',        # F2 live; F3 NEGF needs kwant (absent in the stub)
    ('semiconductor-device', '3d'): 'gap',                 # no TCAD
    ('electro-thermal', 'lumped'): 'needs-capability',    # settle needs ngspice
    # stepper: Codex's, not adapted yet; listed only once its engine is in the tree (physics_interface_seed)
    ('electromechanical', 'lumped'): 'runnable',          # mpe-9: lumped.solenoid-actuator (stepper catalog-only)
    ('magnetostatics', '2d-axisymmetric'): 'runnable',     # mpe-3 built: fem.axisym-magnetostatic (T1)
    ('linear-elasticity', '2d-axisymmetric'): 'runnable',  # mpe-3 built: fem.axisym-elasticity (T1, P2)
    ('heat-conduction', '2d-axisymmetric'): 'runnable',    # mpe-3 built: fem.axisym-heat (T1, P2)
    ('electric-current', '2d-axisymmetric'): 'runnable',   # mpe-3 built: fem.axisym-current
    ('electric-current', '2d-planar'): 'runnable',         # mpe-3 built: fem.planar-current
    ('heat-conduction', '1d'): 'runnable',                 # mpe-3 built: fem.heat-1d
    ('magnetostatics', '3d'): 'planned',                   # mpe-5
    ('magnetoquasistatics', '3d'): 'planned',              # mpe-7
    ('magnetoquasistatics', 'lumped'): 'gap',
    ('linear-elasticity', '2d-plate'): 'gap',              # G5
    ('rigid-motion', '3d'): 'gap',                         # G1-G8
    ('rigid-motion', '2d-plate'): 'not-meaningful',
    ('porous-flow', 'lumped'): 'not-meaningful',
}
for key, state in EXPECTED.items():
    check('cell %s x %s = %s' % (key + (state,)), cell[key]['state'] == state, cell[key]['state'])
check('no undeclared cells', grid['summary']['undeclared'] == 0, grid['summary'])
check('summary covers every cell (15 x 7 = 105)', sum(grid['summary'].values()) == 15 * len(DIMENSIONS), grid['summary'])
miss = cell[('circuit', 'lumped')]['implementations'][0]
check('needs-capability names the missing requirement and a suggestion',
      miss['missing'] == ['ngspice'] and miss['suggestions'], miss)
check('circuit has four existing ngspice cells', len(cell[('circuit', 'lumped')]['implementations']) == 4)
f = {i['template']: i for i in cell[('semiconductor-device', '1d')]['implementations']}
check('F3 NEGF listed as unavailable beside the live F2 cell',
      f['cell:semiconductor-device:1d:cnt_kwant.f3_oracle']['available'] is False
      and f['cell:semiconductor-device:1d:cnt_tob.tob_iv']['available'] is True, f)
check('runnable cell names its tier and engine', cell[('heat-conduction', '2d-planar')]['implementations'][0]['tier'] == 'T1'
      and cell[('heat-conduction', '2d-planar')]['implementations'][0]['engine_key'] == 'fem.conduction')
check('assumption travels with the cell', 'revolution' in cell[('magnetostatics', '2d-axisymmetric')]['assumption'])

# --- filters, refusals, problems ---
one = mc.coverage(mgr, physics='magnetostatics', capability_fn=stub_capability, registry=ENGINE_REGISTRY)
check('physics filter', [r['physics'] for r in one['rows']] == ['magnetostatics'])
check('unknown physics refused', mc.coverage(mgr, physics='alchemy', capability_fn=stub_capability)['ok'] is False)
bad_iface = dict(SEED_PHYSICS_INTERFACES[0], name='bad', dimensions_json=json.dumps({'2d-planar': {'meaningful': False}}))
bad_cell = dict(SEED_IMPLEMENTATION_CELLS[2], name='cell:bad', physics_interface='bad', dimension='2d-planar')
g2 = mc.coverage(_mgr([bad_iface], [bad_cell]), capability_fn=stub_capability, registry=ENGINE_REGISTRY)
check('implementation on a not-meaningful dimension is flagged',
      any('declared not meaningful but has implementations' in p for p in g2['problems']), g2['problems'])
check('undeclared dimensions are counted and flagged',
      g2['summary']['undeclared'] == len(DIMENSIONS) - 1 and any('not declared' in p for p in g2['problems']))
check('unknown physics on a template flagged',
      template_cell_problems(dict(bad_cell, physics_interface='nope'), {'bad'}) != [])
fast = mc.coverage_analysis(mgr, probe_workers='0')
fast_cell = {(r['physics'], d): c for r in fast['rows'] for d, c in r['cells'].items()}
check('probe_workers=0 reports ngspice unprobed, keeps fem live',
      fast_cell[('circuit', 'lumped')]['state'] == 'needs-capability'
      and fast_cell[('heat-conduction', '2d-planar')]['state'] in ('runnable', 'needs-capability'))
analyses, solutions = coverage_seed_rows()
check('coverage analysis seeded with a runnable solution',
      analyses[0]['callable_ref'] == 'materialsScience.multiphysics_coverage:coverage_analysis'
      and solutions[0]['name'] == 'msci-run-multiphysics-coverage')

print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
raise SystemExit(1 if FAILED else 0)
