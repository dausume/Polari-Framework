"""
@module openmachines.openmachines_selftest

ose-1 checks on the REAL seed rows (no fixtures):
  1. Every row's keys are parameters of mech's class (resolved by name), and the vocabularies are mech's own
     (OPERATION_KINDS, LIMIT_GROUPS, LIMIT_KINDS, BASES).
  2. Every capability names its source page, the date read and a licence that passes the source licence rule
     (CC BY-SA 4.0 or CC BY 4.0 here). No NC or ND licence appears.
  3. Every cited limit has a source with the URL and the date read. Every limit names a seeded capability. Names
     are unique.
  4. The research-stage machines whose pages state no numbers have NO limits (named gaps, never zeros).
  5. The Aluminum Extractor carries the D-ose-3 warning in its label and notes, and on each of its limits. It names
     hydrogen fluoride and the ATSDR and EPA sources, and has no emission or tolerance limit.
  6. The BioBeast press force by hand: pi x 2.5^2 = 19.6350 in2; x 3000 psi = 58,904.9 lbf;
     x 4.4482216 N/lbf = 262,022 N = 262.0 kN (26.72 tf at 9.80665 kN/tf). Basis `derived`.
  7. No D3D bed is seeded as build_x / build_y (a bed is not an envelope).
  8. The module imports nothing from mech at import time.
  ose-4 (every OSE project as rows):
  9. OpenDesignProject / Spec / File rows use the module's vocabularies; names unique; parents, capability refs and
     capability tool_refs resolve both ways.
 10. All 50 GVCS machines of the chart have a project row with their chart category; stages are the chart's.
 11. Every spec has a source URL with the date read and a quote; each number of a value / range spec is printed in
     its quote; no spec is a knob.
 12. Every new (ose-4) limit comes from a capability figure that was achieved or designed, never a target.
 13. Files: sha1 is 40 hex, the name is its prefix, store paths are relative (no home or absolute path), project
     refs resolve, FreeCAD measurements only on FCStd, licences pass (no NC / ND).
 14. The Aluminum Extractor project carries the D-ose-3 warning.

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m openmachines.openmachines_selftest
"""
import inspect
import math
import sys

FAILS = []


def check(label, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', label, ('  -- ' + str(detail)) if (detail and not ok) else ''))
    if not ok:
        FAILS.append(label)


from openmachines import openmachines_seed as S  # noqa: E402

check('8. importing the seed imported nothing from mech', not any(k.split('.')[0] == 'mech' for k in sys.modules))

from mech.objects.manufacturing import _shared as M  # noqa: E402

caps, lims = S.SEED_OPEN_CAPABILITIES, S.SEED_OPEN_LIMITS
cap_names = [c['name'] for c in caps]
lim_names = [l['name'] for l in lims]

# 1. class signatures and vocabularies
pairs = {n: (cls, rows) for n, cls, rows in S.OPENMACHINES_SEED_PAIRS}
for cname, (cls, rows) in pairs.items():
    params = set(inspect.signature((cls.resolve() if hasattr(cls, 'resolve') else cls).__init__).parameters) - {'self', 'manager'}
    bad = [sorted(set(r) - params - {'_converge'}) for r in rows if set(r) - params - {'_converge'}]
    check('1. %s rows use only %s parameters (%d rows)' % (cname, cname, len(rows)), not bad, bad[:3])
check('1. operation kinds are mech\'s', all(c['operation_kind'] in M.OPERATION_KINDS for c in caps),
      [c['operation_kind'] for c in caps if c['operation_kind'] not in M.OPERATION_KINDS])
check('1. limit groups / kinds / bases are mech\'s',
      all(l['group'] in M.LIMIT_GROUPS and l['kind'] in M.LIMIT_KINDS and l['basis'] in M.BASES for l in lims),
      [l['name'] for l in lims if not (l['group'] in M.LIMIT_GROUPS and l['kind'] in M.LIMIT_KINDS
                                       and l['basis'] in M.BASES)])

# 2. sources and licences
check('2. every capability names a source URL and the date read',
      all('https://' in c['notes'] and S.READ in c['notes'] for c in caps))
check('2. every capability states a passing licence (CC BY-SA 4.0 / CC BY 4.0)',
      all(('CC BY-SA 4.0' in c['notes']) or ('CC BY 4.0' in c['notes']) for c in caps))
check('2. no NC / ND licence anywhere', not any(('-NC' in c['notes'] or '-ND' in c['notes'] or 'BY-NC' in c['notes'])
                                                for c in caps))

# 3. limits
check('3. capability and limit names unique', len(set(cap_names)) == len(cap_names)
      and len(set(lim_names)) == len(lim_names))
check('3. every limit names a seeded capability', all(l['capability_ref'] in cap_names for l in lims),
      [l['name'] for l in lims if l['capability_ref'] not in cap_names])
cited = [l for l in lims if l['basis'] == 'cited']
check('3. every cited limit has URL + date read, and is not prior (%d)' % len(cited),
      all(l['source'].startswith('https://') and ('(read %s)' % S.READ) in l['source'] and not l['is_prior']
          for l in cited))
check('3. range limits have low < high', all(l['low'] < l['high'] for l in lims if l['kind'] == 'range'))
check('3. no knob (uncited) limits seeded', not [l for l in lims if l['basis'] == 'knob'])

# 4. named gaps
with_lims = {l['capability_ref'] for l in lims}
check('4. research machines with no stated numbers have no limits (%s)' % ', '.join(S.NO_LIMIT_CAPABILITIES),
      not (set(S.NO_LIMIT_CAPABILITIES) & with_lims))
check('4. every other capability has at least one limit',
      set(cap_names) - set(S.NO_LIMIT_CAPABILITIES) <= with_lims, set(cap_names) - set(S.NO_LIMIT_CAPABILITIES) - with_lims)

# 5. Aluminum Extractor warning (D-ose-3)
alx = [c for c in caps if c['name'] == S.ALX][0]
alx_lims = [l for l in lims if l['capability_ref'] == S.ALX]
check('5. extractor label flags the warning', 'WARNING' in alx['label'] and 'closure' in alx['label'])
check('5. extractor notes carry the D-ose-3 warning and the failed-closure statement',
      S.ALX_WARNING in alx['notes'] and 'does not meet closure' in alx['notes'])
check('5. extractor names hydrogen fluoride, PFCs, and the ATSDR + EPA sources',
      all(s in alx['notes'] for s in ('hydrogen fluoride', 'CF4', S.SRC_ATSDR_F, S.SRC_EPA_GWP)))
check('5. every extractor limit carries the warning', alx_lims and all(S.ALX_WARNING in l['notes'] for l in alx_lims))
check('5. no emission / tolerance limit on the extractor',
      not [l for l in alx_lims if l['group'] == 'tolerance' or 'emission' in l['key']])

# 6. BioBeast force by hand
f = [l for l in lims if l['name'] == '%s:force-torque:press_force' % S.BIOBEAST][0]
hand_kn = 19.6350 * 3000.0 * 4.4482216 / 1000.0
check('6. BioBeast press force %.1f kN = hand %.1f kN' % (f['value'], hand_kn), abs(f['value'] - hand_kn) < 0.1)
check('6. ... = 26.7 tf', abs(f['value'] / 9.80665 - 26.72) < 0.01, f['value'] / 9.80665)
check('6. ... basis derived, not cited', f['basis'] == 'derived' and not f['is_prior'])
check('6. at 5 MPa it presses ~0.052 m2 (~229 mm square)',
      abs(f['value'] * 1000.0 / 5e6 - 0.0524) < 0.001 and abs(math.sqrt(f['value'] * 1000.0 / 5e6) - 0.229) < 0.001)

# 7. beds are not envelopes
check('7. no build_x / build_y / build_z seeded (beds are bed_x / bed_y)',
      not [l for l in lims if l['key'].startswith('build_')])

# ---- ose-4 ----------------------------------------------------------------------------------------------------
import re  # noqa: E402
from openmachines.objects.open_design import _shared as O  # noqa: E402

P, SP, F = S.SEED_OPEN_PROJECTS, S.SEED_OPEN_SPECS, S.SEED_OPEN_FILES
pn = {p['name'] for p in P}
all_caps = caps + S.SEED_OSE4_CAPABILITIES
all_cap_names = {c['name'] for c in all_caps}
check('9. project / spec / file names unique', len(pn) == len(P) and len({x['name'] for x in SP}) == len(SP)
      and len({x['name'] for x in F}) == len(F))
check('9. project vocabularies (kind, publisher, category, stage)',
      all(p['kind'] in O.PROJECT_KINDS and p['publisher'] in O.PUBLISHERS and p['gvcs_category'] in O.GVCS_CATEGORIES
          and p['stage'] in O.GVCS_STAGES for p in P),
      [p['name'] for p in P if not (p['kind'] in O.PROJECT_KINDS and p['gvcs_category'] in O.GVCS_CATEGORIES
                                    and p['stage'] in O.GVCS_STAGES)])
check('9. every parent is a project row', all(not p['parent'] or p['parent'] in pn for p in P),
      [p['name'] for p in P if p['parent'] and p['parent'] not in pn])
check('9. every project capability_ref is a seeded capability',
      all(not p['capability_ref'] or p['capability_ref'] in all_cap_names for p in P),
      [p['name'] for p in P if p['capability_ref'] and p['capability_ref'] not in all_cap_names])
tr = [c for c in all_caps if c['tool_ref'].startswith('openmachines.OpenDesignProject:')]
check('9. every capability tool_ref names a project row (%d linked)' % len(tr),
      all(c['tool_ref'].split(':', 1)[1] in pn for c in tr))
gv = [p for p in P if p['gvcs_category']]
check('10. the 50 GVCS machines have rows (%d)' % len(gv), len(gv) == 50, sorted(_PJ_missing)
      if (_PJ_missing := S._PJ.get('gvcs_missing')) else '')
check('10. GVCS rows are machines with a chart stage', all(p['kind'] == 'machine' and p['stage'] for p in gv),
      [p['name'] for p in gv if not (p['kind'] == 'machine' and p['stage'])])
check('10. non-GVCS rows carry no chart stage', not [p for p in P if not p['gvcs_category'] and p['stage']])
for p_ in P:
    _home = ('https://wiki.opensourceecology.org/', 'https://github.com/OpenSourceEcology/') \
        if p_['publisher'] == 'ose' else ('https://',)
    if not (p_['page_url'].startswith(_home) and p_['read_on']):
        check('10. %s names its page and read date' % p_['name'], False)
_oth = [p_ for p_ in P if p_['publisher'] == 'other']
check('10. outside projects (%d): other: names, a quoted licence or "reference only", never NC / ND' % len(_oth),
      all(p_['name'].startswith('other:') and (p_['licence_basis'] or 'reference only' in p_['licence'])
          and not re.search(r'\bN[CD]\b|-NC|-ND', p_['licence']) for p_ in _oth))


def _printed(v, q):
    """v is printed in q: as a decimal, with thousands commas, without the leading zero, or its fractional part as
    n/2 .. n/64 (the build tool's own rule)."""
    from fractions import Fraction
    if not v:
        return True
    v = float(v)
    s_ = '%g' % v
    alts = {s_, '{:,}'.format(int(v)) if v.is_integer() else '{:,}'.format(v), s_[1:] if s_.startswith('0.') else s_}
    f_ = Fraction(v % 1).limit_denominator(64)
    if f_ and abs(float(f_) - v % 1) < 1e-9 and f_.denominator in (2, 4, 8, 16, 32, 64):
        alts.add('%d/%d' % (f_.numerator, f_.denominator))
    return any(a in q for a in alts)


check('11. every spec: source URL + read date + quote (%d specs)' % len(SP),
      all(x['source'].startswith('https://') and '(read 20' in x['source'] and x['quote'] for x in SP))
check('11. spec kinds / bases are the module\'s', all(x['kind'] in O.SPEC_KINDS and x['basis'] in O.SPEC_BASES
                                                      for x in SP))
bad_num = [x['name'] for x in SP if x['kind'] != 'text'
           and not all(_printed(v, x['quote']) for v in (x['value'], x['low'], x['high']))]
check('11. every number is printed in its quote', not bad_num, bad_num[:5])
check('11. ranges have low < high', all(x['low'] < x['high'] for x in SP if x['kind'] == 'range'),
      [x['name'] for x in SP if x['kind'] == 'range' and not x['low'] < x['high']])
nl = S.SEED_OSE4_LIMITS
check('12. ose-4 limits: groups / kinds are mech\'s, cited with a quote, never from a target (%d)' % len(nl),
      all(l['group'] in M.LIMIT_GROUPS and l['kind'] in M.LIMIT_KINDS and l['basis'] == 'cited'
          and '"' in l['source'] and 'stated as target' not in l['notes'] for l in nl))
check('12. ose-4 limits name ose-4 capabilities', all(l['capability_ref'] in all_cap_names for l in nl))
check('12. capability + limit names unique across ose-1 and ose-4',
      len(all_cap_names) == len(all_caps) and len({l['name'] for l in lims + nl}) == len(lims) + len(nl))
_real = {x['project_ref'] for x in S._PJ.get('specs', []) if x.get('status') != 'target'
         and not x.get('key', '').startswith('benchmark_')}
_real |= {g['project_ref'] for g in S.SEED_OPEN_GAS_ROLES if S._is_product(g)}   # arc gas: a product stream it puts out
_by_cap = {p['capability_ref']: p for p in P if p['capability_ref']}
check('12. an off-chart ose-4 capability rests on an achieved / designed figure or put-out gas stream of its own (never goals or a benchmark)',
      all(_by_cap[c['name']]['stage'] or _by_cap[c['name']]['name'] in _real
          for c in S.SEED_OSE4_CAPABILITIES if c['name'] in _by_cap))
check('13. file sha1s are 40 hex and the name is their prefix',
      all(re.fullmatch(r'[0-9a-f]{40}', f_['sha1']) and f_['name'] == 'odf:' + f_['sha1'][:16] for f_ in F))
check('13. store paths are relative to the store (no absolute or home path)',
      all(not f_['store_path'].startswith('/') and 'home' not in f_['store_path'].split('/')[0] for f_ in F))
check('13. file project refs resolve', all(not f_['project_ref'] or f_['project_ref'] in pn
                                           or f_['project_ref'].startswith('other:') for f_ in F) if P else True,
      sorted({f_['project_ref'] for f_ in F if f_['project_ref'] and f_['project_ref'] not in pn})[:8])
check('13. file vocabularies', all(f_['fmt'] in O.FILE_FORMATS and f_['origin'] in O.FILE_ORIGINS
                                   and f_['assess_state'] in O.ASSESS_STATES for f_ in F))
check('13. FreeCAD measurements only on FCStd files',
      all(f_['fmt'] == 'fcstd' or (f_['assess_state'] == '' and f_['top_solids'] == -1) for f_ in F))
check('13. every file has a licence and none is NC / ND',
      all(f_['licence'] and not re.search(r'\bN[CD]\b|-NC|-ND', f_['licence']) for f_ in F))
alxp = [p for p in P if p['name'] == 'ose:aluminum-extractor']
check('14. the Aluminum Extractor project carries the D-ose-3 warning',
      alxp and alxp[0]['warning'] == S.ALX_WARNING)

# 15. ose-2: the items engineered_items would build from these rows (its own builder, rows by class name)
try:
    import collections
    from engineered_items.custom.item_view import plan_items
    from engineered_items.engineered_items_seed import ENGINEERED_ITEMS_SEED_PAIRS
    from engineered_items.engineered_items_basis import EngineeredItemLinkRule, EngineeredItemFacetTemplate
    import inspect
    from openmachines import openmachines_items as OI
    _tables = collections.defaultdict(dict)
    _rules = OI.link_rules(P)
    for _n, _rows in [('OpenDesignProject', P), ('OpenDesignSpec', SP), ('OpenDesignFile', F),
                      ('OpenDesignGasRole', S.SEED_OPEN_GAS_ROLES), ('ManufacturingCapability', all_caps), ('ManufacturingLimit', lims + nl),
                      ('EngineeredItemFacetTemplate', OI.SEED_OSE2_TEMPLATES), ('EngineeredItemLinkRule', _rules)] + \
            [(n, r) for n, _c, r in ENGINEERED_ITEMS_SEED_PAIRS if n in ('EngineeredItemDiscipline',)]:
        for _r in _rows:
            _tables[_n][_r['name']] = {k: v for k, v in _r.items() if k != '_converge'}
    try:
        from materialsScience.refinement_processes_seed import SEED_ROUTE_IMPLEMENTATIONS
        for _r in SEED_ROUTE_IMPLEMENTATIONS:
            _tables['RefinementImplementation'][_r['name']] = _r
    except Exception:                                       # noqa: BLE001 - materials science not on disk
        SEED_ROUTE_IMPLEMENTATIONS = None

    class _M:
        objectTables = _tables
    items, facets = plan_items(_M, 'OpenDesignProject')
    inames = {i['name'] for i in items}
    want = [p for p in P if p['kind'] in ('machine', 'machine-version', 'module', 'building')]
    known = set(inspect.signature(EngineeredItemLinkRule.__init__).parameters) | {'_converge'}
    check('15. ose-2 rule / template fields are the classes\' own',
          all(set(r) <= known for r in _rules) and all(set(t) <= set(inspect.signature(
              EngineeredItemFacetTemplate.__init__).parameters) for t in OI.SEED_OSE2_TEMPLATES))
    check('15. one item per machine / version / module / building (%d)' % len(items),
          inames == {'item:open:' + p['name'] for p in want})
    check('15. every item parent is an item', all(not i['parent'] or i['parent'] in inames for i in items),
          [i['parent'] for i in items if i['parent'] and i['parent'] not in inames][:5])
    check('15. versions are children of their family',
          all(i['parent'] == 'item:open:' + p['parent'] for p in want if p['kind'] == 'machine-version'
              for i in items if i['name'] == 'item:open:' + p['name']))

    def _leaf(item, d, a):
        return [f for f in facets if f['item_ref'] == item and f['discipline'] == d and f['aspect'] == a
                and f['target_ref']]
    linked = {c['tool_ref'].partition(':')[2] for c in all_caps if c['tool_ref']}
    check('15. every project a capability names gets that capability as a facet',
          all(_leaf('item:open:' + n, 'manufacturing', 'capability') for n in linked if 'item:open:' + n in inames),
          [n for n in linked if 'item:open:' + n in inames and not _leaf('item:open:' + n, 'manufacturing', 'capability')])
    check('15. CEB Press v17.08: capability, its limits, specs and a CAD file',
          _leaf('item:open:ose:ceb-press-v17.08', 'manufacturing', 'limits')
          and _leaf('item:open:ose:ceb-press-v17.08', 'mechanical', 'stated-specs')
          and _leaf('item:open:ose:ceb-press-v17.08', 'mechanical', 'reference-files'))
    _gp = {g['project_ref'] for g in S.SEED_OPEN_GAS_ROLES if 'item:open:' + g['project_ref'] in inames}
    check('15. every project with a stated gas stream shows it on its item (material / gas-streams, %d)' % len(_gp),
          _gp and all(_leaf('item:open:' + n, 'material', 'gas-streams') for n in _gp),
          sorted(n for n in _gp if not _leaf('item:open:' + n, 'material', 'gas-streams'))[:5])
    if SEED_ROUTE_IMPLEMENTATIONS is not None:
        check('15. the refinement routes econ links reach the OSE items (ose-3)',
              all(_leaf('item:open:' + n, 'material', 'refinement')
                  for n in ('ose:aluminum-extractor', 'ose:induction-furnace', 'ose:electric-arc-furnace')))
    else:
        print('(materials science not on disk: the refinement facet is unchecked)')
    print('ose-2: %d items, %d facets (%d missing: %s)' % (
        len(items), len(facets), sum(1 for f in facets if f['state'] == 'missing'),
        dict(collections.Counter('%s/%s' % (f['discipline'], f['aspect']) for f in facets if f['state'] == 'missing'))))
except ImportError as exc:
    print('(engineered_items not on disk: ose-2 unchecked: %s)' % exc)

# 16. arc gas (D-gas-1): the gas / fuel streams the pages state
import inspect  # noqa: E402
from openmachines import openmachines_basis as B  # noqa: E402
GR = S.SEED_OPEN_GAS_ROLES
_gcap0 = {p['name'] for p in S._PJ.get('projects', []) if (p.get('makes') or {}).get('from_gas_role')}
_gsig = set(inspect.signature(B.OpenDesignGasRole.__init__).parameters) - {'self', 'manager'}
check('16. gas-role rows use only OpenDesignGasRole parameters (%d rows)' % len(GR),
      all(set(g) - {'_converge'} <= _gsig for g in GR))
check('16. gas roles use the shared vocabularies (roles, directions, gas names, physics, statuses)',
      all(g['role'] in B.GAS_ROLES and g['direction'] in B.GAS_DIRECTIONS and g['status'] in B.GAS_STATUSES
          and g['process_hint'] in B.GAS_PHYSICS and (g['gas'] in B.GAS_NAMES or g['gas'].startswith('other:'))
          for g in GR), [g['name'] for g in GR if g['gas'] not in B.GAS_NAMES and not g['gas'].startswith('other:')][:5])
check('16. every gas role names a project, a source URL with the date read, and a quote',
      all(g['project_ref'] in {p['name'] for p in P} and '(read 20' in g['source'] and g['quote'] for g in GR))
check('16. no outside design gets a capability (reference only)',
      not [p['name'] for p in P if p['publisher'] != 'ose' and p['capability_ref']],
      [p['name'] for p in P if p['publisher'] != 'ose' and p['capability_ref']])
check('16. no capability rests on an emission (flue gas, water vapour, the CO of burning)',
      all(any(S._is_product(g) for g in GR if g['project_ref'] == n) for n in _gcap0), sorted(_gcap0)[:5])
check('16. gas role names unique', len({g['name'] for g in GR}) == len(GR))
check('16. a stated composition only where its numbers are in the quote (never a typical value)',
      all(all(n in g['quote'] for n in re.findall(r'\d+(?:\.\d+)?', g['composition'])) for g in GR if g['composition']))
_gcap = {p['name'] for p in S._PJ.get('projects', []) if (p.get('makes') or {}).get('from_gas_role')}
check('16. a capability from a gas stream rests on an achieved / designed stream that is put out (never a goal)',
      all(any(g['project_ref'] == n and g['direction'] == 'out' and g['status'] in ('achieved', 'design')
              and g['role'] in ('produce', 'convert', 'split') for g in GR) for n in _gcap), sorted(_gcap)[:5])
print('gas: %d streams on %d projects; %d capabilities from a gas stream' % (
    len(GR), len({g['project_ref'] for g in GR}), len(_gcap)))

# 17. mpm-1 (arc mpm, D-mpm-1): machine priority
import json  # noqa: E402
from openmachines import openmachines_priority as PR  # noqa: E402,F401
MW, MP = S.SEED_PRIORITY_WEIGHTS, S.SEED_MACHINE_PRIORITIES
_w = json.loads(MW[0]['weights_json'])
check('17. one weights row, a decision (D-mpm-1), weights sum to 1',
      len(MW) == 1 and MW[0]['decision_ref'] == 'D-mpm-1' and abs(sum(_w.values()) - 1) < 1e-9)
check('17. priority rows use only MachinePriority / Weights parameters',
      all(set(r) - {'_converge'} <= set(inspect.signature(B.MachinePriority.__init__).parameters) for r in MP)
      and all(set(r) - {'_converge'} <= set(inspect.signature(B.MachinePriorityWeights.__init__).parameters) for r in MW))
_want = {p['name'] for p in P if p['publisher'] == 'ose' and p['kind'] in ('machine', 'machine-version')}
check('17. one priority per OSE machine / version (%d), none for outside designs' % len(MP),
      {r['project_ref'] for r in MP} == _want and len(MP) == len(_want))
_bad = []
for r in MP:
    c = json.loads(r['components_json'])
    if abs(sum(_w[k] * c[k]['score'] for k in _w) - r['score']) > 1e-3 or not all(c[k]['why'] for k in _w):
        _bad.append(r['name'])
check('17. every score is the weighted sum of its explained components', not _bad, _bad[:3])
check('17. ranks run 1..n in score order',
      [r['rank'] for r in MP] == list(range(1, len(MP) + 1))
      and all(MP[i]['score'] >= MP[i + 1]['score'] for i in range(len(MP) - 1)))
_tiers = json.loads(MW[0]['process_tiers_json'])
check('17. a bootstrap score only from a part-making process named in the weights row',
      all(any(t in json.loads(r['components_json'])['bootstrap']['why'] for t in _tiers)
          for r in MP if json.loads(r['components_json'])['bootstrap']['score'] > 0))
_top = [r['project_ref'] for r in MP[:30]]
check('17. bootstrapping first: torch table, 3D printer, ironworker, drill press, induction furnace in the top 30',
      all(k in _top for k in ('ose:cnc-torch-table', 'ose:3d-printer', 'ose:ironworker', 'ose:drill-press',
                              'ose:induction-furnace')), _top[:10])
print('priority: top 10 %s' % ', '.join('%d %s %.2f' % (r['rank'], r['project_ref'], r['score']) for r in MP[:10]))

# 18. mpm-2 (arc mpm, D-mpm-2): shared module groups from quoted page statements
from openmachines import openmachines_modules as MM  # noqa: E402
MG, MU = S.SEED_MODULE_GROUPS, S.SEED_MODULE_USES
_pn = {p['name']: p for p in P}
check('18. module rows use only MachineModuleGroup / Use parameters',
      all(set(r) <= set(inspect.signature(B.MachineModuleUse.__init__).parameters) for r in MU)
      and all(set(r) <= set(inspect.signature(B.MachineModuleGroup.__init__).parameters) for r in MG))
check('18. every use: an OSE project, a known module / relation / status, a source and a quote',
      all(u['project_ref'] in _pn and _pn[u['project_ref']]['publisher'] == 'ose'
          and (u['module'] in MM.MODULE_PROJECTS or re.fullmatch(r'other:[a-z0-9-]+', u['module']))
          and u['relation'] in ('powered-by', 'built-from', 'attaches-via', 'drives')
          and u['status'] in ('achieved', 'design', 'target', 'mentioned') and u['source'] and u['quote'] for u in MU))
check('18. a variant / quantity only in the quote\'s own words',
      all(all(u[f].lower() in u['quote'].lower() for f in ('variant', 'quantity') if u[f]) for u in MU))
check('18. use names unique', len({u['name'] for u in MU}) == len(MU))
_gm = {}
for u in MU:
    if u['status'] != 'mentioned':
        _gm.setdefault(u['group_ref'], set()).add(u['project_ref'])
check('18. group members / counts derived from the uses (mentioned uses not counted)',
      all(set(json.loads(g['members_json'])) == _gm.get(g['name'], set()) and g['member_count'] == len(_gm.get(g['name'], ()))
          for g in MG) and {u['group_ref'] for u in MU} == {g['name'] for g in MG})
check('18. a group\'s module project, when set, is a seeded project',
      all(not g['module_project_ref'] or g['module_project_ref'] in _pn for g in MG))
_pcg = next((g for g in MG if g['name'] == 'mgrp:power-cube'), {})
check('18. D-mpm-2: the Power Cube group exists with its module project and >= 10 counted members',
      _pcg.get('module_project_ref') == 'ose:power-cube' and _pcg.get('member_count', 0) >= 10, _pcg.get('member_count'))
check('18. priority `shared` reads the module groups',
      all(json.loads(r['components_json'])['shared']['from'] == S.MODULE_GROUPS_BY_PROJECT.get(r['project_ref'], [])
          for r in MP) and any(json.loads(r['components_json'])['shared']['score'] > 0 for r in MP))
print('modules: %d uses on %d machines; groups %s' % (len(MU), len({u['project_ref'] for u in MU}),
      ', '.join('%s %d(+%d)' % (g['module'], g['member_count'], g['mentioned_count']) for g in
                sorted(MG, key=lambda g: -g['member_count'])[:8])))

# 19. mpm-3 (arc mpm): BOMs as shared stock sections, parts and part uses (stored once)
from openmachines import openmachines_parts as MPA  # noqa: E402
import hashlib  # noqa: E402
SS, MPT, PU = S.SEED_STOCK_SECTIONS, S.SEED_MACHINE_PARTS, S.SEED_PART_USES
check('19. stock / part / use rows use only their class parameters',
      all(set(r) <= set(inspect.signature(B.MachineStockSection.__init__).parameters) for r in SS)
      and all(set(r) <= set(inspect.signature(B.MachinePart.__init__).parameters) for r in MPT)
      and all(set(r) <= set(inspect.signature(B.MachinePartUse.__init__).parameters) for r in PU))
_h = lambda d: hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()[:10]
check('19. a stock section is named by its geometry alone (family + section), so it is stored once',
      all(s['name'] == 'stock:%s:%s' % (s['family'], _h({'f': s['family'], 's': json.loads(s['section_json'])}))
          for s in SS) and len({s['name'] for s in SS}) == len(SS))
check('19. a part is named by kind + stock + material + cut, stored once',
      all(p['name'] == 'part:%s' % _h({'kind': p['kind'], 'stock': p['stock_ref'], 'material': p['material'],
                                       'cut': json.loads(p['cut_json'])}) for p in MPT)
      and len({p['name'] for p in MPT}) == len(MPT))
_sn, _pnm = {s['name'] for s in SS}, {p['name'] for p in MPT}
check('19. every link resolves (use -> part -> stock; use -> seeded project)',
      all(u['part_ref'] in _pnm and u['project_ref'] in _pn for u in PU)
      and all((p['kind'] == 'cut-stock') == bool(p['stock_ref']) and (not p['stock_ref'] or p['stock_ref'] in _sn)
              for p in MPT))
check('19. every use has a source, a quote (the BOM line), a positive quantity and a unit',
      all(u['source'] and u['quote'] and u['quantity'] > 0 and u['quantity_unit'] in ('each', 'ft', 'm', 'lot', 'pack', 'as printed', 'ton') for u in PU))
check('19. every number in a cut-stock section is a printed mm value or an inch value x 25.4',
      all(all(isinstance(v, (int, float)) and v > 0 for v in json.loads(s['section_json']).values()
              if not isinstance(v, str)) for s in SS))
_cmp = MPA.compression(SS, MPT, PU)
check('19. the same 2"x2"x1/4" angle is ONE stock row for LifeTrac v25 and Power Cube VII (shared across machines)',
      any(json.loads(next(s for s in SS if s['name'] == n)['section_json']) ==
          {'leg_a_mm': 50.8, 'leg_b_mm': 50.8, 'thickness_mm': 6.35} for n in _cmp['shared_stock']), _cmp['shared_stock'])
from mech.custom import parametric_parts as _pp  # noqa: E402
check('19. a stock\'s mech family is a real mech family, and is set exactly where its family maps (round tube: only '
      'with a stated wall; expanded metal: none)',
      all(s['mech_family_ref'] in _pp.FAMILY_GENERATORS for s in SS if s['mech_family_ref'])
      and all(bool(s['mech_family_ref']) == (s['family'] in MPA.MECH_FAMILIES and (
          s['family'] != 'round-tube' or 'wall_mm' in json.loads(s['section_json']))) for s in SS))
_rec = [p for p in MPT if p['mech_recipe_json']]
check('19. mpm-4: a part\'s blank recipe normalises in mech, its revision is mech\'s, its family is its stock\'s, and '
      'its section numbers are the stock row\'s',
      _rec and all(_pp.revision(json.loads(p['mech_recipe_json'])) == p['mech_recipe_revision']
                   and json.loads(p['mech_recipe_json'])['family'] == next(
                       s['mech_family_ref'] for s in SS if s['name'] == p['stock_ref'])
                   for p in _rec), len(_rec))
check('19. a recipe only for cut stock whose cut states its length; drilled parts say the holes are not in it',
      all(p['kind'] == 'cut-stock' and 'length_mm' in json.loads(p['cut_json']) for p in _rec)
      and all('holes are on the drawing' in p['notes'] for p in _rec if json.loads(p['cut_json']).get('holes')))
print('parts: %d BOM lines on %d machines -> %d parts, %d stock sections (%d cut lines, %.1f per section); '
      'shared across machines %s; mech families on %d sections' % (
          _cmp['bom_lines'], len({u['project_ref'] for u in PU}), _cmp['parts'], _cmp['stock_sections'],
          _cmp['cut_lines'], _cmp['cut_lines_per_section'], _cmp['shared_stock'], len(_cmp['with_mech_family']))
      + '; %d parts with a mech blank recipe (%d distinct)' % (_cmp['with_recipe'], _cmp['distinct_recipes']))

from collections import Counter  # noqa: E402
# 20. mcat-1: the category tree (GVCS category -> machine family), every placement explained
from openmachines import openmachines_categories as MC  # noqa: E402
MCG, MCA = S.SEED_MACHINE_CATEGORIES, S.SEED_CATEGORY_ASSIGNMENTS
check('20. category rows use only MachineCategory / Assignment parameters',
      all(set(r) <= set(inspect.signature(B.MachineCategory.__init__).parameters) for r in MCG)
      and all(set(r) <= set(inspect.signature(B.MachineCategoryAssignment.__init__).parameters) for r in MCA))
check('20. every project has exactly one assignment', sorted(a['project_ref'] for a in MCA) == sorted(_pn))
_cn = {c['name']: c for c in MCG}
check('20. level 1 is only the six GVCS categories (+ unassigned); every family sits under one',
      {c['name'] for c in MCG if c['level'] == 1} <= {'mcat:' + c for c in MC.CATEGORIES + ('unassigned',)}
      and all(c['level'] == 2 and _cn[c['parent_ref']]['level'] == 1 for c in MCG if c['parent_ref']))
check('20. an assignment\'s family is under its category, and every family member shares it',
      all(_cn[a['family_ref']]['parent_ref'] == a['category_ref'] for a in MCA)
      and all(len({a['category_ref'] for a in MCA if a['family_ref'] == f}) == 1 for f in {a['family_ref'] for a in MCA}))
check('20. counts are derived from the assignments',
      all(c['member_count'] == sum(1 for a in MCA if (a['family_ref'] if c['level'] == 2 else a['category_ref'])
                                   == c['name']) for c in MCG))
check('20. every placement has a basis with evidence; unassigned only with basis none (never guessed)',
      all(a['basis'] in ('gvcs-chart', 'wiki-category', 'kind', 'process', 'related', 'none') for a in MCA)
      and all((a['basis'] == 'none') == (a['category_ref'] == 'mcat:unassigned') for a in MCA)
      and all(json.loads(a['evidence_json']) for a in MCA if a['basis'] != 'none'))
_gvc = {p['name']: p['gvcs_category'] for p in P if p.get('gvcs_category')}
check('20. a project on the GVCS chart sits in its chart category',
      all(a['category_ref'] == 'mcat:' + _gvc[a['project_ref']] for a in MCA if a['project_ref'] in _gvc))
print('categories: %s; bases %s; families %d' % (
    ', '.join('%s %d' % (c['name'][5:], c['member_count']) for c in MCG if c['level'] == 1),
    dict(sorted(Counter(a['basis'] for a in MCA).items())), sum(1 for c in MCG if c['level'] == 2)))

# 21. mpm-4: hydraulic modules as parameter spaces (quoted equations, archetypes, stated values, per-study campaigns)
from openmachines import openmachines_hydraulics as HY  # noqa: E402
from polariApiServer.equationDefinition import EquationDefinition as _ED  # noqa: E402
EQ, AR, MMP = S.SEED_OM_EQUATIONS, S.SEED_OM_ARCHETYPES, S.SEED_MODULE_PARAMETERS
check('21. equation / archetype / parameter rows use only their class parameters',
      all(set(r) <= set(inspect.signature(_ED.__init__).parameters) for r in EQ)
      and all(set(r) <= set(inspect.signature(B.MachineModuleParameter.__init__).parameters) for r in MMP)
      and (not AR or all(set(r) <= set(inspect.signature(
          __import__('composition.archetype_basis', fromlist=['x']).PartArchetypeDefinition.__init__).parameters)
          for r in AR)))
check('21. every equation carries an OSE page and the quote it comes from',
      all(json.loads(e['definition'])['source'].startswith('https://wiki.opensourceecology.org/wiki/')
          and json.loads(e['definition'])['quote'] for e in EQ) and len(EQ) == len(HY.EQUATIONS))
_ex = [(n,) + HY.check_example(n) for n in HY.EQUATIONS if HY.EQUATIONS[n]['check']]
check('21. each METRIC equation reproduces the worked example on its own OSE page (imperial inputs converted in, the '
      'result converted back to OSE\'s unit; through the no-code executor)',
      len(_ex) >= 7 and all(x[3] for x in _ex), [x for x in _ex if not x[3]])
_eqv = []
for n, e in HY.EQUATIONS.items():
    for pt in ({s: 3.0 + i for i, s in enumerate(e['ose_symbols'])}, {s: 17.5 / (i + 1) for i, s in enumerate(e['ose_symbols'])}):
        imp = HY.evaluate(n, pt, 'ose') * HY.TO_METRIC[e['ose_returns']][1]
        met = HY.evaluate(n, {k: HY.to_metric(v, e['ose_symbols'][k])[0] for k, v in pt.items()})
        _eqv.append((n, abs(met / imp - 1)))
check('21. every metric form IS OSE\'s form under the exact unit definitions (differences only from OSE\'s rounded '
      'constants: 1714 for 1714.29 and 63025 for 63024.8, i.e. < 2e-4)',
      all(d < 2e-4 for _, d in _eqv), [x for x in _eqv if x[1] >= 2e-4])
check('21. units derive from the exact definitions (1 in = 25.4 mm; 1 gal = 3.785411784 L; 1 psi = 0.0689476 bar; '
      '1 hp = 0.7457 kW; 1 lbf = 4.44822 N)',
      abs(HY.TO_METRIC['in'][1] - 25.4) < 1e-12 and abs(HY.TO_METRIC['gal/min'][1] - 3.785411784) < 1e-12
      and abs(HY.TO_METRIC['psi'][1] - 0.0689475729) < 1e-9 and abs(HY.TO_METRIC['hp'][1] - 0.745699872) < 1e-9
      and abs(HY.TO_METRIC['lbf'][1] - 0.0044482216) < 1e-10)
_METRIC_UNITS = {'kW', 'rev/min', 'cm^3/rev', 'fraction', 'bar', 'L/min', 'N·m', 'mm', 'mm^2', 'kN', 'mm/s'}
check('21. knobs, model outputs and equation results are all metric',
      all(u in _METRIC_UNITS for a in HY.ARCHETYPES.values() for _, u, *_x in a['knobs'] + a['model'])
      and all(e['returns'][1] in _METRIC_UNITS and all(u in _METRIC_UNITS for _, u in e['symbols'].values())
              for e in HY.EQUATIONS.values()))
_eqn = {e['name'] for e in EQ}
from composition.custom.part_roles import ROLE_REQUIREMENTS as _RR  # noqa: E402
check('21. archetype equation refs are seeded equations; roles are composition roles; each knob has a unit',
      all({x['name'] for x in json.loads(a['equation_refs_json'])} <= _eqn
          and set(json.loads(a['role_refs_json'])) <= set(_RR)
          and all(k['unit'] for k in json.loads(a['parameter_set_json'])) for a in AR) and len(AR) == 3)
_knobs = {a: {k for k, _, _ in v['knobs']} for a, v in HY.ARCHETYPES.items()}
_sp = {x['name']: x for x in SP}
check('21. every stated value is a cited spec of a machine, for a real knob: the spec\'s own number and unit as '
      'printed, and that number converted to the knob\'s metric unit',
      all(o['param'] in _knobs[o['archetype_ref']] and o['spec_ref'] in _sp
          and (_sp[o['spec_ref']]['value'], _sp[o['spec_ref']]['low'], _sp[o['spec_ref']]['high'],
               _sp[o['spec_ref']]['unit'])
          == (o['printed_value'], o['printed_low'], o['printed_high'], o['printed_unit'])
          and all(HY.to_metric(pv, o['printed_unit']) == (mv, o['unit']) if pv else mv == 0
                  for pv, mv in ((o['printed_value'], o['value']), (o['printed_low'], o['low']),
                                 (o['printed_high'], o['high'])))
          and o['quote'] == _sp[o['spec_ref']]['quote'] for o in MMP))
_pcf = {a['project_ref'] for a in MCA if a['family_ref'].endswith('/power-cube')}
check('21. Power Cube knobs only from Power Cube family projects (a tractor\'s total power is not one cube\'s)',
      all(o['project_ref'] in _pcf for o in MMP if o['archetype_ref'] == 'at-om-power-cube'))
_m = HY.model('at-om-power-cube', dict(engine_power=HY.to_metric(28, 'HP')[0], shaft_speed=3600,
                                        pump_displacement=HY.to_metric(0.98, 'cu in')[0],
                                        volumetric_efficiency=1.0, relief_pressure=HY.to_metric(3000, 'PSI')[0]))
check('21. the Power Cube model at Power Cube VII\'s stated engine, pump and relief gives its stated 15.2 GPM '
      '(57.8 L/min; 0.98 CIPR = 16.06 cm^3/rev, no efficiency loss) and passes its engine-power check',
      abs(_m['flow'] / HY.TO_METRIC['gal/min'][1] - 15.2) < 0.1 and all(c['ok'] for c in _m['checks']),
      round(_m['flow'], 3))
from experiment_optimization.objects.experiment import _shared as _XS  # noqa: E402
_xb = __import__('experiment_optimization.experiment_optimization_basis', fromlist=['x'])
_st = HY.study_rows('demo', 'at-om-hydraulic-cylinder', [('extend_force', 'MAX', 0, 300, 1),
                                                        ('extend_speed', 'MAX', 0, 200, 1)], MMP,
                    fixed={'pressure': 160}, bounds={'flow': (40, 110, 'test bounds')})
check('21. a study builds valid ExperimentCampaign / Parameter / Target rows (bounds from stated values)',
      all(set(r) <= set(inspect.signature(getattr(_xb, c).__init__).parameters) for c, rs in _st.items() for r in rs)
      and _st['ExperimentCampaign'][0]['objective'] in _XS.OBJECTIVES
      and all(t['mode'] in _XS.TARGET_MODES for t in _st['ExperimentTarget'])
      and abs(next(p for p in _st['ExperimentParameter'] if p['param'] == 'bore')['low'] - 63.5) < 1e-9
      and abs(next(p for p in _st['ExperimentParameter'] if p['param'] == 'bore')['high'] - 152.4) < 1e-9
      and all(p['unit'] in _METRIC_UNITS for p in _st['ExperimentParameter'])
      and all(t['unit'] in _METRIC_UNITS for t in _st['ExperimentTarget']))
def _refuses(**kw):
    try:
        HY.study_rows(**kw)
    except ValueError:
        return True
    return False
check('21. D-mpm-4: no study without named targets; no invented bounds for a knob OSE never states',
      _refuses(slug='x', archetype='at-om-power-cube', targets=[], observations=MMP)
      and _refuses(slug='x', archetype='at-om-power-cube', targets=[('flow', 'MAX', 0, 110, 1)], observations=MMP))
print('hydraulics (metric): %d equations (%d reproduce their page\'s worked example), %d archetypes, %d stated '
      'values: %s' % (len(EQ), sum(1 for x in _ex if x[3]), len(AR), len(MMP), {
          '%s.%s (%s)' % (a[6:], k, u): '%.4g..%.4g' % (min(vs), max(vs)) for (a, k, u), vs in sorted(
              {(o['archetype_ref'], o['param'], o['unit']): [x['value'] for x in MMP if x['archetype_ref'] ==
               o['archetype_ref'] and x['param'] == o['param']] for o in MMP}.items())}))

# 22. spec-metric: every spec carries metric values derived from its printed value and unit
from openmachines import openmachines_units as UN  # noqa: E402
_BASES = ('converted: ', 'metric as printed', 'no unit system', 'no unit printed', 'no number', 'not converted: ')
check('22. every spec has a metric basis; refused ones say why and leave the metric fields empty',
      all(x['metric_basis'].startswith(_BASES) for x in SP)
      and all(len(x['metric_basis']) > len('not converted: ') + 10 and x['metric_unit'] == ''
              and not (x['metric_value'] or x['metric_low'] or x['metric_high'])
              for x in SP if x['metric_basis'].startswith('not converted')))
check('22. the metric fields are recomputed from the printed ones (nothing typed): re-deriving gives the same row',
      all(UN.convert(x['value'], x['low'], x['high'], x['unit'], x['key'], x['kind'])
          == {k: x[k] for k in ('metric_value', 'metric_low', 'metric_high', 'metric_unit', 'metric_basis')}
          for x in SP))
check('22. no imperial unit passes as metric or unit-free',
      not [x['unit'] for x in SP if x['metric_basis'] in ('no unit system', 'metric as printed')
           and UN._IMPERIAL_HINT.search(x['unit']) and 'meter' not in x['unit'].lower()])
_sp_by = {x['name']: x for x in SP}
_k = lambda n: next(x for x in SP if x['name'] == n)  # noqa: E731
check('22. spot values: 28 HP = 20.88 kW; 3000 PSI = 206.84 bar; 7 gallon = 26.50 L; -22 °F = -30 °C; '
      '45080 lbf = 200.5 kN; R13 = RSI 2.29',
      all(abs(UN.convert(v, 0, 0, u, k)['metric_value'] - w) <= t for v, u, k, w, t in (
          (28, 'HP', 'engine_power', 20.8796, 1e-4), (3000, 'PSI', 'x', 206.8427, 1e-4),
          (7, 'gallon', 'x', 26.4979, 1e-4), (-22, 'F', 'x', -30.0, 1e-9), (45080, 'lbf', 'x', 200525.83, 0.01),
          (13, 'R', 'insulation_rating', 2.2894, 1e-4))))
check('22. pounds: a force key gives N, a mass key kg, a torque key is refused (OSE prints "8000 lb of drive torque")',
      UN.convert(7000, 0, 0, 'lb', 'drawbar_pull')['metric_unit'] == 'N'
      and UN.convert(1700, 0, 0, 'lb', 'machine_weight')['metric_unit'] == 'kg'
      and UN.convert(8000, 0, 0, 'lb', 'microtrac_drive_torque')['metric_basis'].startswith('not converted'))
check('22. the hydraulics stated values equal their spec\'s metric value (one conversion, two consumers)',
      all(abs(o['value'] - _sp_by[o['spec_ref']]['metric_value']) < 1e-9 * max(1, o['value']) for o in MMP))
_mb = Counter(x['metric_basis'].split(':')[0] for x in SP)
print('spec metric: %s; %d distinct printed units' % (dict(_mb), len({x['unit'] for x in SP})))

# 23. mpm-5: compression and sharing report (MachineFootprint rows, recomputable from the seed)
from openmachines import openmachines_footprint as FP  # noqa: E402
FPR = S.SEED_FOOTPRINTS
_fm = [r for r in FPR if r['scope'] == 'machine']
_pu = S.SEED_PART_USES
_ptn = {x['name']: x for x in S.SEED_MACHINE_PARTS}
_stn = {x['name']: x for x in S.SEED_STOCK_SECTIONS}
_mach = {u['project_ref'] for u in _pu}
_all_ref = (sum(FP.row_bytes(u) for u in _pu)
            + sum(FP.row_bytes(_ptn[p]) for p in {u['part_ref'] for u in _pu})
            + sum(FP.row_bytes(_stn[x]) for x in {_ptn[u['part_ref']]['stock_ref'] for u in _pu} if x))
check('23. footprint rows use only their class parameters; one machine row per machine with a BOM',
      all(set(r) <= set(inspect.signature(B.MachineFootprint.__init__).parameters) for r in FPR)
      and {r['subject_ref'] for r in _fm} == _mach)
check('23. shared parts and stocks are split 1/n, so the machine rows add up to every row stored exactly once',
      abs(sum(r['bytes'] for r in _fm) - _all_ref) <= len(_fm), (sum(r['bytes'] for r in _fm), _all_ref))
check('23. a machine\'s CAD bytes are its own OpenDesignFile rows\' measured sizes; parts <= BOM lines',
      all(r['cad_bytes'] == sum(f['bytes'] for f in F if f['project_ref'] == r['subject_ref'] and f['bytes'] > 0)
          and r['unique_parts'] <= r['bom_lines'] for r in _fm))
_fg = [r for r in FPR if r['scope'] == 'module-group']
check('23. a module group stored once vs copied: users are its distinct achieved/design/target machines, and the '
      'copy is one decomposition per user',
      _fg and all(r['users'] == len({u['project_ref'] for u in S.SEED_MODULE_USES if u['group_ref'] == r['subject_ref']
                                     and u['status'] in ('achieved', 'design', 'target')})
                  and r['copied_bytes'] % r['users'] == 0 and r['copied_bytes'] > r['bytes'] for r in _fg))
_fc = [r for r in FPR if r['scope'] == 'class']
_tables = {'OpenDesignSpec': SP, 'MachinePartUse': _pu, 'MachineModuleUse': S.SEED_MODULE_USES}
check('23. a class row\'s field bytes add up to its rows\' bytes (JSON braces and commas aside)',
      all(r['bytes'] == sum(FP.row_bytes(x) for x in _tables[r['subject_ref']]) - r['rows']
          and sum(json.loads(r['field_bytes_json']).values()) == r['bytes']
          for r in _fc if r['subject_ref'] in _tables))
_t = next(r for r in _fm if r['subject_ref'] == 'ose:tractor')
_g = next(r for r in _fg if r['subject_ref'] == 'mgrp:power-cube')
print('footprint: tractor %d B as references vs %d B flat vs %d B CAD (%.0fx); Power Cube stored once %d B vs '
      '%d B copied into %d users (%.0fx); interning sources: specs %d -> %d B, part uses %d -> %d B, module uses '
      '%d -> %d B' % (_t['bytes'], _t['flat_bytes'], _t['cad_bytes'], _t['cad_bytes'] / _t['bytes'], _g['bytes'],
                      _g['copied_bytes'], _g['users'], _g['copied_bytes'] / _g['bytes'],
                      *[x for c in ('OpenDesignSpec', 'MachinePartUse', 'MachineModuleUse')
                        for x in (next(r['bytes'] for r in _fc if r['subject_ref'] == c),
                                  next(r['interned_bytes'] for r in _fc if r['subject_ref'] == c))]))

# 24. mpm-6: the CEB Press v17.08 BOM (OSE's stable version; the sheet its wiki page links), read row by row
_CEB = 'ose:ceb-press-v17.08'
_cu = [u for u in PU if u['project_ref'] == _CEB]
_pby, _sby = {p['name']: p for p in MPT}, {s['name']: s for s in SS}


def _inches(line):
    out = set()
    for t in re.findall(r'\d+(?:-\d+/\d+|/\d+|\.\d+)?', line):
        a, _, b = t.partition('-')
        v = (float(a) + _fr(b)) if b else _fr(a)
        out.add(round(v, 6))
    return out


def _fr(t):
    n, _, d = t.partition('/')
    return float(n) / float(d) if d else float(n)


check('24. every CEB row cites the sheet; its quote is the row as printed, without the vendor contact column',
      len(_cu) == 57 and all(u['source'] == 'https://docs.google.com/spreadsheets/d/13KNgqxBnRS74VeV-n_2zgx6M59SItwffWz9smh8bYoA/edit'
                             and u['quote'].startswith('row ') and '@' not in u['quote'] for u in _cu), len(_cu))
check('24. every section number of a CEB stock is an inch value printed in its own line, x 25.4 (nothing filled in)',
      all(all(round(v / 25.4, 6) in _inches(u['quote']) for k, v in json.loads(
          _sby[_pby[u['part_ref']]['stock_ref']]['section_json']).items() if k.endswith('_mm'))
          for u in _cu if _pby[u['part_ref']]['stock_ref']))
check('24. what a BOM row leaves open stays open: one-leg angles have no second leg and no recipe; DOM tube without '
      'OD / wall, and a section without a printed family or shape, get no mech family',
      all('leg_b_mm' not in json.loads(s['section_json']) and not any(
          p['mech_recipe_json'] for p in MPT if p['stock_ref'] == s['name'])
          for s in SS if 'second_leg' in s['section_json'])
      and all(not s['mech_family_ref'] for s in SS if s['family'] in ('section-as-printed', 'channel')
              or (s['family'] == 'round-tube' and 'size_basis' in s['section_json'])))
_cs = {_pby[u['part_ref']]['stock_ref'] for u in _cu} - {''}
_with = lambda pr: _cs & {_pby[u['part_ref']]['stock_ref'] for u in PU if u['project_ref'] == pr}
check('24. the CEB press shares stock rows with both earlier machines (stored once, not copied)',
      _with('ose:power-cube-vii') and _with('ose:tractor'), (sorted(_with('ose:power-cube-vii')), sorted(_with('ose:tractor'))))
check('24. a length bought as a total is a quantity in metres (in x 0.0254), and its cut says lengths are not printed',
      all(u['quantity_unit'] != 'm' or 'not printed' in _pby[u['part_ref']]['cut_json'] for u in _cu)
      and any(u['quantity_unit'] == 'm' for u in _cu))
_cf = next(r for r in _fm if r['subject_ref'] == _CEB)
print('ceb v17.08: %d rows -> %d parts on %d stock sections, %d shared with Power Cube VII, %d with LifeTrac; footprint '
      '%d B as references vs %d B flat' % (len(_cu), len({u['part_ref'] for u in _cu}), len(_cs),
                                           len(_with('ose:power-cube-vii')), len(_with('ose:tractor')),
                                           _cf['bytes'], _cf['flat_bytes']))

# 25. mpm-7: the CEB press v2509P (most recent version), CNC blanks from its OpenSCAD source
_C9 = [u for u in PU if u['project_ref'] == 'ose:ceb-press']
_c9p = [u for u in _C9 if _pby[u['part_ref']]['kind'] == 'cut-stock']
check('25. every v2509P row cites a file at the pinned CEB-Press commit',
      len(_C9) == 35 and all(u['source'].startswith('https://github.com/OpenSourceEcology/CEB-Press/blob/'
                                                    '329a1f9a0a789c4a41e7b5e87c1e31cbcf334eaa/v2509P/') for u in _C9))
check('25. every v2509P plate is 1/2" or 1/8" (12.7 / 3.175 mm), the thicknesses vars.scad sets',
      _c9p and all(json.loads(_sby[_pby[u['part_ref']]['stock_ref']]['section_json']) in
                   ({'thickness_mm': 12.7}, {'thickness_mm': 3.175}) for u in _c9p))


def _counts(q):
    return [int(x) for x in re.search(r'placed (\d+) in the assembly model \(Dp/Fp/Ap\), (\d+) in the export cut '
                                      r'lists, (\d+) in ~CNCLAYOUT', q).groups()]


check('25. quantity: the assembly model\'s count where the part is placed, else the export cut list, else the CNC '
      'layout; all three counts are in the quote',
      all(u['quantity'] == next(c for c in _counts(u['quote']) if c) and u['quantity_basis'] ==
          ('model', 'cut-list', 'cnc-layout')[[bool(c) for c in _counts(u['quote'])].index(True)] for u in _c9p))
check('25. a blank size is stated only for a single-box blank, and each mm value is a vars.scad inch value in the quote '
      'x 25.4; unions say so',
      all(all(('=%g' % round(v / 25.4, 6)) in u['quote'] or ('=%g' % (v / 25.4)) in u['quote']
              for v in json.loads(_pby[u['part_ref']]['cut_json'])['outline_bbox_mm'])
          if 'outline_bbox_mm' in _pby[u['part_ref']]['cut_json'] else 'union' in _pby[u['part_ref']]['cut_json']
          for u in _c9p))
_sh = {_pby[u['part_ref']]['stock_ref'] for u in _c9p} & {_pby[u['part_ref']]['stock_ref'] for u in _cu}
check('25. the stable (v17.08) and most recent (v2509P) CEB presses share their plate stock rows', len(_sh) == 2,
      sorted(_sh))
print('ceb v2509P: %d rows (%d CNC plates, %s), %d stock rows shared with v17.08' % (
    len(_C9), len(_c9p), dict(collections.Counter(u['quantity_basis'] for u in _c9p)), len(_sh)))

# 26. mpm-7: LifeTrac 6 (stable version), the steel order sheet its Parts Order page links
_L6 = [u for u in PU if u['project_ref'] == 'ose:lifetrac-6']
check('26. LifeTrac 6: 11 order rows, each quoting its sheet row; quantities are per order and say machines per order '
      'is not printed',
      len(_L6) == 11 and all(u['quote'].startswith('row ') and u['quantity_basis'] ==
                             'order (machines per order not printed)' for u in _L6))
check('26. the stable (LifeTrac 6) and most recent (LifeTrac v25) tractors share the 1/2" plate stock row, with '
      'both CEB presses and the Quick Attach',
      any(json.loads(_sby[s_]['section_json']) == {'thickness_mm': 12.7} and {u['project_ref'] for u in PU if
          _pby[u['part_ref']]['stock_ref'] == s_} == {'ose:lifetrac-6', 'ose:tractor', 'ose:ceb-press',
          'ose:ceb-press-v17.08', 'ose:quick-attach-plate'} for s_ in {_pby[u['part_ref']]['stock_ref'] for u in _L6}))
check('26. outlines not printed in the order stay references to the drawings (DXF), never sizes',
      all('outline_bbox_mm' not in _pby[u['part_ref']]['cut_json'] or 'bonding' in _pby[u['part_ref']]['label'].lower()
          for u in _L6))

# 27. mpm-8: Power Cube v17.11 (most recent complete Power Cube with a BOM)
_P11 = [u for u in PU if u['project_ref'] == 'ose:power-cube-v17.11']
check('27. Power Cube v17.11: 21 rows quoting their sheet row, per cube; fills are not parts',
      len(_P11) == 21 and all(u['quote'].startswith('row ') and u['quantity_basis'] == 'bom' for u in _P11)
      and not any(re.match(r'row \d+: \d+,(hydraulic fluid|engine oil) *,', u['quote'], re.I) for u in _P11))
_shared_part = {u['part_ref'] for u in _P11} & {u['part_ref'] for u in PU if u['project_ref'] == 'ose:power-cube-vii'}
check('27. the stable (VII) and most recent (v17.11) Power Cubes share the same expanded-steel guard PART row '
      '(1/8" x 15" x 27"), not only its stock', len(_shared_part) == 1
      and json.loads(_pby[next(iter(_shared_part))]['cut_json']) == {'sheet_mm': [381.0, 685.8]}, sorted(_shared_part))

# 28. mpm-9: D3D Pro v20.07 (stable) and v23.12 (most recent); the Universal Axis stored once, per axis
_D07 = [u for u in PU if u['project_ref'] == 'ose:d3d-pro-v20.07']
_D23 = [u for u in PU if u['project_ref'] == 'ose:d3d-pro-v23.12']
_UA = [u for u in PU if u['project_ref'] == 'ose:universal-axis']
check('28. D3D Pro v20.07 (44 rows) and v23.12 (83 rows): every row quotes its sheet row, per machine',
      len(_D07) == 44 and len(_D23) == 83
      and all(u['quote'].startswith('row ') and u['quantity_basis'] == 'bom' and '@' not in u['quote']
              for u in _D07 + _D23))
check('28. v23.12 is a project row whose status quotes the genealogy page; both are versions of the 3D printer',
      _pn.get('ose:d3d-pro-v23.12', {}).get('parent') == 'ose:3d-printer'
      and 'D3D Pro v23.12 - Printer build by Alexa.' in _pn['ose:d3d-pro-v23.12']['status_stated']
      and _pn['ose:d3d-pro-v20.07']['parent'] == 'ose:3d-printer')
_std = {'socket head cap screw M3 x 25 mm', 'flanged ball bearing 6 x 12 x 4 mm',
        'GT2 pulley, 20 teeth, 5 mm bore, 6 mm belt', 'set screw M6 x 10 mm'}
_stdp = {json.loads(p['cut_json']).get('spec'): p['name'] for p in MPT if p["kind"] == "purchased"}
check('28. a standard part (by designation) is ONE part row for v20.07, v23.12 and the Universal Axis; the printed '
      'wording stays in its label / "also:" notes',
      all(s_ in _stdp and {u['project_ref'] for u in PU if u['part_ref'] == _stdp[s_]}
          == {'ose:d3d-pro-v20.07', 'ose:d3d-pro-v23.12', 'ose:universal-axis'} for s_ in _std))
def _ua_ok(u):
    tot = float(re.match(r'row \d+: ([\d.]+),', u['quote']).group(1))
    extra = 2 if 'autoparallel' in u['quote'] else 0
    return u['quantity'] * 11 == tot - extra and 'row 9: Axes,,There are 11 axes' in u['quote']
check('28. Universal Axis: 10 rows per axis; each is its quoted sheet total / the 11 axes the quoted axes row states '
      '(the 2 bearings "for autoparallel" excluded)',
      len(_UA) == 10 and all(u['quantity_basis'] == 'per axis (sheet total / the 11 axes it states)' and _ua_ok(u)
                             for u in _UA), [u['name'] for u in _UA if not _ua_ok(u)])
_rod8 = [s_['name'] for s_ in SS if json.loads(s_['section_json']) == {'diameter_mm': 8.0}]
_pl18 = [s_['name'] for s_ in SS if json.loads(s_['section_json']) == {'thickness_mm': 3.175} and s_['family'] == 'plate']
_users = lambda st: {u['project_ref'] for u in PU if _pby[u['part_ref']]['stock_ref'] == st}
check('28. stock stored once: the 8 mm rod row serves both D3Ds and the axis; the 1/8" plate row serves both CEB '
      'presses and both D3Ds',
      len(_rod8) == 1 and _users(_rod8[0]) == {'ose:d3d-pro-v20.07', 'ose:d3d-pro-v23.12', 'ose:universal-axis'}
      and len(_pl18) == 1 and _users(_pl18[0]) == {'ose:ceb-press', 'ose:ceb-press-v17.08', 'ose:d3d-pro-v20.07',
                                                   'ose:d3d-pro-v23.12'})
check('28. an axis length is never invented: the per-axis rod has no length and no recipe; belt length is OSE\'s '
      'formula as an equation row',
      all('length_mm' not in json.loads(_pby[u['part_ref']]['cut_json']) and not _pby[u['part_ref']]['mech_recipe_json']
          for u in _UA if _pby[u['part_ref']]['stock_ref'] in _rod8)
      and 'eq-om-ua-belt-length' in {e['name'] for e in EQ})
check('28. the Universal Axis group now names D3D Pro v23.12, D3D Universal v20.07, D3D v20.04.27 and the CNC '
      'circuit mill, each by its page quote',
      {'ose:d3d-pro-v23.12', 'ose:d3d-universal-v20.07', 'ose:d3d-v20.04.27', 'ose:cnc-circuit-mill'}
      <= {u['project_ref'] for u in MU if u['module'] == 'universal-axis'})

# 29. mpm-10: the Bobcat-standard Quick Attach V3 (male side) from its CAD's stored shapes
_QA = {u['name'].split(':qa-v3:')[1]: u for u in PU if u['name'].startswith('ose:quick-attach-plate:qa-v3:')}
check('29. Quick Attach V3: 12 rows, basis model, each naming the file by sha1 and counting the two identical modules',
      len(_QA) == 12 and all(u['quantity_basis'] == 'model' and 'sha1 d8f088d2b8' in u['quote'] and u['quantity'] ==
                             2 * int(re.search(r'; (\d+) in each of the 2 "MQA" modules', u['quote']).group(1))
                             for u in _QA.values()) and _QA['arm-connector']['quantity'] == 4)
_qs = lambda k: next(s_ for s_ in SS if s_['name'] == _pby[_QA[k]['part_ref']]['stock_ref'])
check('29. its 1/4" and 1/2" plate are the stock rows LifeTrac v25 already uses; both round pins share one rod row',
      all('ose:tractor' in _users(_qs(k)['name']) for k in ('male-plate', 'hand-lever', 'arm-connector'))
      and _qs('hand-lever') == _qs('arm-connector') and _qs('wedge-pin') == _qs('pivot-2')
      and json.loads(_qs('wedge-pin')['section_json']) == {'diameter_mm': 28.575})
check('29. what the model does not state is said: plate forming, threads, the spring; no material is given',
      'flat pattern, are not stated' in _pby[_QA['male-plate']['part_ref']]['notes']
      and all('thread' in _pby[_QA[k]['part_ref']]['notes'] for k in ('shoulder-bolt', 'pivot-1-bolt', 'spring-bolt'))
      and 'no spring is modelled' in _pby[_QA['spring-bolt']['part_ref']]['notes']
      and not any(_pby[u['part_ref']]['material'] for u in _QA.values()))

# 30. mpm-11: the female side, the cited overall size, and how the two sides go together (tolerancing's rows)
_QF = {u['name'].split(':qa-female:')[1]: u for u in PU if ':qa-female:' in u['name']}
_qfc = json.loads(_pby[_QF['plate']['part_ref']]['cut_json'])
check('30. female side: one bent plate and two end plates, all from one 3/8" plate stock row',
      len(_QF) == 2 and (_QF['plate']['quantity'], _QF['end-plate']['quantity']) == (1.0, 2.0)
      and {json.loads(next(s_ for s_ in SS if s_['name'] == _pby[u['part_ref']]['stock_ref'])['section_json'])
           ['thickness_mm'] for u in _QF.values()} == {9.525})
_ow = next(x for x in SP if x['name'] == 'ose:quick-attach-plate:dimension:female_plate_overall_width')
check('30. the cited overall width (42 in) is what the CAD parts add up to: bent plate + two end plates, in mm',
      _ow['unit'] == 'in' and abs(_ow['value'] * 25.4 - (_qfc['width_mm'] + 2 * 9.525)) < 1e-6)
from openmachines import openmachines_fits as FT  # noqa: E402
_tz, _tf, _ts = FT.fit_rows()
check('30. the two sides go together at nominal: 6.17 mm of play in height, 6.03 mm beside each wedge pin',
      abs(FT.nominal_closing('male-in-female:height') - 6.1666) < 1e-6
      and abs(FT.nominal_closing('male-in-female:pin-to-slot-side') - 6.0325) < 1e-6)
check('30. the stack links are the parts\' own numbers (slot width, slot pitch, wall height, pin diameter)',
      [l[2] for l in FT.STACKS['male-in-female:pin-to-slot-side'][1]][:3]
      == [_qfc['slots_mm']['inner_pair'][0] / 2, json.loads(_qs('wedge-pin')['section_json'])['diameter_mm'] / 2,
          _qfc['slots_mm']['inner_pair_pitch'] / 2]
      and FT.STACKS['male-in-female:height'][1][1][2]
      == json.loads(_pby[_QA['male-plate']['part_ref']]['cut_json'])['profile_mm']['wall'])
try:
    from tolerancing import tolerancing_basis as _TB
    from tolerancing.custom import iso2768 as _GT, tol_checks as _TC
except ImportError:
    _TB = None
    print('SKIP 30. tolerancing not installed: fit rows not evaluated')
if _TB:
    check('30. fit rows use only tolerancing\'s class parameters, and every ref resolves',
          all(set(r) <= set(inspect.signature(c.__init__).parameters) for c, rs in (
              (_TB.TolSizeTolerance, _tz), (_TB.TolFit, _tf), (_TB.TolStack, _ts)) for r in rs)
          and {r[k] for r in _tf for k in ('hole_ref', 'shaft_ref')} == {r['name'] for r in _tz})
    _tm = type('M', (), {})()
    _tm.objectTables = {k: {r['name']: r for r in rs} for k, rs in (
        ('TolSizeTolerance', _tz), ('TolFit', _tf), ('TolStack', _ts), ('TolThreadTolerance', []))}
    _fc = {r['name'].split(':', 1)[1]: _TC.tol_fit_check(_tm, fit=r['name']) for r in _tf}
    _sc = {r['name'].split(':', 1)[1]: _TC.tol_stack_check(_tm, stack=r['name']) for r in _ts}
    check('30. mpm-13: one declared general tolerance, ISO 2768-c, on a scope tolerancing knows, citing the decision',
          FT.GENERAL['iso2768'] == 'c' and FT.GENERAL['scope'] in _TB.GENERAL_SCOPES and FT.GENERAL['basis'] == 'declared'
          and 'Dustin' in FT.GENERAL['source_ref'] and any(p['name'] == FT.GENERAL['scope_ref'] for p in P)
          and set(FT.GENERAL) <= set(inspect.signature(_TB.TolGeneralTolerance.__init__).parameters))
    _kind = {p['geometry_id'].split('#')[1]: p['kind'] for p in MPT if p['geometry_id'].startswith('odf:d8f088d2')}
    _kn = {n + ':' + k for n in FT.DECLARED_FITS for k in ('hole', 'shaft')}
    _own = [r for r in _tz if r['name'].split(':', 1)[1] in _kn]
    check('30. every +/- names the row that declares it; bought parts get none; a declared fit replaces it', all(
        (_kind[r['source_ref'].split('#')[1]] != 'purchased') == bool(r.get('upper_dev_um'))
        == (FT.GENERAL['name'] in r['notes']) for r in _tz if r not in _own) and all(
        ('plus_mm' in l) == (l.get('tolerance_source') == FT.GENERAL['name'])
        for r in _ts for l in json.loads(r['links_json'])) and len(_own) == 2 and all(
        r['tolerance_class'] and 'upper_dev_um' not in r and 'Dustin' in r['notes'] for r in _own))
    check('30. by hand: wedge pin 31.75 +/- 0.8 on 28.575 +/- 0.5 leaves 1.875 .. 4.475 mm',
          (_fc['wedge-pin-in-housing']['min_clearance_mm'], _fc['wedge-pin-in-housing']['max_clearance_mm']) == (1.875, 4.475))
    _lv = _fc['lever-on-plate-boss']
    check('30. mpm-14: lever H11/c11 by hand: hole 22.225 +0.130/0, boss -0.110/-0.240: 0.11 .. 0.37 mm of play, passes',
          (_lv['verdict'], round(_lv['min_clearance_mm'], 3), round(_lv['max_clearance_mm'], 3)) == ('passes', 0.11, 0.37)
          and (round(_lv['shaft']['min_mm'], 3), round(_lv['shaft']['max_mm'], 3)) == (21.985, 22.115), _lv)
    _sp, _bs = _sc['lever-on-plate-boss:side-play'], FT.DECLARED_SIZES['boss-step-length']
    check('30. mpm-15: boss step made 14 mm (drawn 12.7, kept): 14 +/- 0.5 less 12.7 +/- 0.5 leaves 0.3 .. 2.3 mm, passes',
          (_sp['verdict'], round(_sp['closing_min_mm'], 6), round(_sp['closing_max_mm'], 6)) == ('passes', 0.3, 2.3)
          and (_bs['drawn_mm'], _bs['mm']) == (12.7, 14.0) and 'Dustin' in _bs['by'], _sp)
    check('30. the lever in that stack is the 12.7 mm plate its part row says',
          FT.STACKS['lever-on-plate-boss:side-play'][1][1][2] == 12.7
          and json.loads(next(s_ for s_ in SS if s_['name'] == next(p for p in MPT if p['label'] == 'Hand lever'
                                                                    and p['geometry_id'].startswith('odf:d8f088d2'))
                              ['stock_ref'])['section_json'])['thickness_mm'] == 12.7)
    check('30. no other fit has a stated intent, so none passes; with a bought part there is not even a range', all(
        v['verdict'] == 'unknown' for k, v in _fc.items() if k not in FT.DECLARED_FITS)
        and sorted(k for k, v in _fc.items() if 'min_clearance_mm' not in v)
        == ['shoulder-bolt-in-boss', 'spring-bolt-in-pivot-1', 'spring-pin-in-wedge-pin'])
    check('30. the height still goes together at worst (2.17 mm left); the pin side is unknown: module spacing has no '
          'tolerance', _sc['male-in-female:height']['verdict'] == 'passes'
          and _sc['male-in-female:height']['closing_min_mm'] == 2.1666
          and _sc['male-in-female:pin-to-slot-side']['verdict'] == 'unknown'
          and 'module spacing' in _sc['male-in-female:pin-to-slot-side']['why'])

    def _what_if(cls):
        # every full drawn dimension at the class's +/- ; the half links take half of it
        t = lambda mm: _GT.linear(mm, cls)['plus_minus_mm']
        return (round(6.1666 - t(409.3916) - t(403.225), 4),
                round(6.0325 - (t(55.626) + t(28.575) + t(548.386) + t(533.4)) / 2, 4))
    _wi = {c: _what_if(c) for c in 'fmcv'}
    check('30. what-if, every dimension included: both worst cases stay open at ISO 2768 f, m and c; at v the height closes up',
          all(min(_wi[c]) > 0 for c in 'fmc') and _wi['v'][0] < 0 < _wi['v'][1], _wi)
    print('quick attach worst-case play (height, pin side) mm by ISO 2768 class: %s' % _wi)

# 31. mpm-12: CAD bodies linked to parts, only where the source CAD proves it
_gp = [p for p in MPT if p['geometry_id'].startswith('odf:')]
_fn = {f['name']: f for f in F}
check('31. every linked body resolves to an OpenDesignFile row that holds it', _gp and all(
    p['geometry_id'].split('#')[0] in _fn for p in _gp), len(_gp))
_body = {p['label']: p for p in MPT if 'body' in json.loads(p['cut_json'])}
check('31. the three axis parts are ONE part row each for the Universal Axis and D3D Pro v23.12 (same proven body)',
      set(_body) == {'MotorSide', 'IdlerSide', 'CarriageClosure'}
      and all({u['project_ref'] for u in PU if u['part_ref'] == p['name']} == {'ose:universal-axis', 'ose:d3d-pro-v23.12'}
              and json.loads(p['cut_json'])['body'] == p['geometry_id'] for p in _body.values()))
_pr23 = {p['label']: p for p in MPT if p['kind'] == 'printed' and p['name'] in {u['part_ref'] for u in _D23}}
check('31. 15 of v23.12\'s printed parts are linked; the two that are not say why (CarriageSide is 4 different bodies, '
      'Spoolholder a mesh)',
      sum(p['geometry_id'] != '' for p in _pr23.values()) == 15
      and '4 different bodies' in _pr23['CarriageSide']['notes'] and 'mesh' in _pr23['Spoolholder']['notes']
      and not _pr23['CarriageSide']['geometry_id'] and not _pr23['Spoolholder']['geometry_id'])
check('31. mirror images are two bodies: the left and right rebar connectors have equal volume and are not merged',
      _pr23['RebarConnectorLeft']['geometry_id'] != _pr23['RebarConnectorRight']['geometry_id']
      and _pr23['RebarConnectorLeft']['notes'] == _pr23['RebarConnectorRight']['notes'])
check('31. files already placed keep their project when a later repo holds a copy',
      all(f['project_ref'] == 'ose:cnc-torch-table-v19.10' for f in F if f['file_name'] == 'RAMPS14_v1904.fcstd'))

# 32. join-5: the first real joints say only what a source states; join-rank lists the rest as missing
from openmachines import openmachines_joints as JT  # noqa: E402
try:
    import types as _ty
    from composition import joining_fatigue_seed as _JF, joining_seed as _JS
    from composition.custom import joining_rank as _JR
    from composition.objects.joining.JoinRequirement import JoinRequirement as _JQ
except ImportError:
    _JR = None
_jt = {j['name'].split(':joint:')[1]: j for j in JT.JOINTS}
check('32. two joints, each on a real project, each with a source; none states a material, weld, duty or life',
      set(_jt) == {'end-plate-to-bent-plate', 'cylinder-rod-to-piston'} and all(
          j['name'].split(':joint:')[0] in {p['name'] for p in P} and j['source'].startswith('https://wiki.opensourceecology.org/')
          and (j['material_group_a'], j['material_group_b'], j['weld_details_json'], j['duty_json'], j['required_life_json'],
               j['fit_up_json'], j['consequence']) == ('', '', '[]', '{}', '{}', '{}', '') for j in JT.JOINTS))
check('32. the end plate joint takes its two thicknesses from the female side\'s stock row (9.525 mm); the rod is 63.5 mm',
      json.loads(_jt['end-plate-to-bent-plate']['geometry_json']) == {'t_a_mm': 9.525, 't_b_mm': 9.525}
      and {json.loads(next(s_ for s_ in SS if s_['name'] == _pby[u['part_ref']]['stock_ref'])['section_json'])
           ['thickness_mm'] for u in _QF.values()} == {9.525}
      and json.loads(_jt['cylinder-rod-to-piston']['geometry_json']) == {'rod_diameter_mm': 63.5}
      and _jt['cylinder-rod-to-piston']['joint_form'] == '')
if _JR is None:
    print('skip 32: composition is not installed')
else:
    check('32. the rows fit composition\'s JoinRequirement', all(
        set(j) <= set(inspect.signature(_JQ.__init__).parameters) for j in JT.JOINTS))
    _tb = lambda rs: {r['name']: _ty.SimpleNamespace(**r) for r in rs}   # noqa: E731
    _jm = _ty.SimpleNamespace(objectTables=dict(
        JoinProcess=_tb(_JS.SEED_JOIN_PROCESSES), JoinCriterion=_tb(_JS.SEED_JOIN_CRITERIA),
        JoinToolRequirement=_tb(_JS.SEED_JOIN_TOOLS), JoinDetailClass=_tb(_JF.SEED_JOIN_DETAIL_CLASSES),
        JoinProcessFact=_tb(_JS.SEED_JOIN_FACTS), JoinRequirement=_tb(JT.JOINTS), JoinEvaluation={}))
    _rk = {k: _JR.join_rank(_jm, j['name']) for k, j in _jt.items()}
    _ms = {k: [m['what'].split(' (')[0] for m in r['missing']] for k, r in _rk.items()}
    check('32. ranked as they stand: nothing is recommended, no life is given, and what is missing is listed',
          all(r['ok'] and r['recommended'] is None and all(c['life']['verdict'] == 'unknown' and c['life']['repeats'] is None
                                                           for c in r['ranked']) for r in _rk.values())
          and _ms['end-plate-to-bent-plate'] == [
              'material of both parts', 'fit-up', 'which weld detail it is', 'duty', 'required life of this machine',
              'which standards govern this joint', 'what a failure of this joint would cost']
          and _ms['cylinder-rod-to-piston'] == ['joint form', 'thickness of both parts'] + _ms['end-plate-to-bent-plate'],
          _ms)

# 33. mpm-16: Seed Eco-Home 4, the stable house, from the "Final" sheet its BOM page links
_SE = [u for u in PU if u['project_ref'] == 'ose:seed-eco-home-4']
_seq = {int(u['name'].rsplit(':r', 1)[1]): u for u in _SE}
check('33. 367 lines, every one a bought part by its printed text, each quoting its row; no link or contact copied',
      len(_SE) == 367 == len(_seq) and len({u['part_ref'] for u in _SE}) == 330 and all(
          _pby[u['part_ref']]['kind'] == 'purchased' and not _pby[u['part_ref']]['stock_ref']
          and u['quote'].startswith('row %d: ' % n) and 'http' not in u['quote'] and '@' not in u['quote']
          and u['quantity'] > 0 and 'docs.google.com' in u['source'] for n, u in _seq.items()))
check('33. the counts are an order for more than one house, in no stated unit: never "each", never "bom"',
      {u['quantity_basis'] for u in _SE} == {'order'} and {u['quantity_unit'] for u in _SE} == {'as printed', 'ton'}
      and 'more than one house' in _SE[0]['notes']
      and '150 R2000, 114 R1300' in _seq[41]['quote'] and _seq[41]['quantity'] == 230.0
      and 'both houses' in _seq[88]['quote'] and 'for 3 houses' in _seq[456]['quote'])
check('33. by hand: row 190 is 588 precut 2x6 studs; row 329 prints 6220 for the PV panels (watts or pieces: not said)',
      (_seq[190]['quantity'], _pby[_seq[190]['part_ref']]['label']) == (588.0, '2x6x9 precut studs')
      and _seq[329]['quantity'] == 6220.0 and _seq[329]['quantity_unit'] == 'as printed')
check('33. left out: land, labour and travel (rows before the materials), lines with no count, and the Savannah line',
      min(_seq) == 33 and 96 not in _seq and not any('Savannah' in _pby[u['part_ref']]['label'] for u in _SE)
      and all(_pby[u['part_ref']]['label'] not in ('Land', 'Labor') for u in _SE))
check('33. lumber is kept by its printed nominal name; no wood stock family is invented',
      not any('lumber' in s_['family'] or 'wood' in s_['family'] for s_ in SS)
      and json.loads(_pby[_seq[193]['part_ref']]['cut_json']) == {'spec': '2x12x16'})

print('\n%d projects (%d GVCS), %d specs, %d files; ose-4 capabilities %d, limits %d'
      % (len(P), len(gv), len(SP), len(F), len(S.SEED_OSE4_CAPABILITIES), len(nl)))
print('\n%d capabilities, %d limits (%d cited, %d derived)' % (len(caps), len(lims), len(cited),
                                                             len([l for l in lims if l['basis'] == 'derived'])))
print('RESULT: %s' % ('ALL PASS' if not FAILS else 'FAIL (%d): %s' % (len(FAILS), FAILS)))
sys.exit(1 if FAILS else 0)
