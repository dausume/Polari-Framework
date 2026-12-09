"""
Selftest for the tech-tree module (tt-3).

Run from polari-framework/:  python3 -m techtree.techtree_selftest

Stdlib-only (SimpleNamespace rows, no DB/falcon/treeObject). Covers:
active-tree resolution, structural validation (evidence + knob +
action on every failure), edge derivation from depends_on_json with
stable transient/primary designation, all four per-segment
done-tests, the completion rollup (assignment -> segment -> node ->
tree), and the baseline-achieved gate.
"""

import json
import types

from techtree.custom.techtree_analysis import (
    active_tree_name, node_completion, node_data_gaps, sync_edges,
    tree_completion, tree_payload, validate_tree,
)

_results = []


def check(label, cond, extra=''):
    _results.append((label, bool(cond)))
    print(f'{"PASS" if cond else "FAIL"}: {label}'
          + (f' — {extra}' if extra and not cond else ''))


def _ns(**fields):
    return types.SimpleNamespace(**fields)


def _node(name, deps=(), title=''):
    return _ns(name=name, tree_name='oseb-test', title=title,
               description='', depends_on_json=json.dumps(list(deps)),
               layout_hints_json='{}', notes='')


def _assignment(node, kind, ref):
    return _ns(name=f'{node}:{kind}:{ref}', tech_node=node,
               tree_name='oseb-test', segment_kind=kind,
               ref_name=ref, notes='')


def _mgr():
    """A little OSEB slice: printing + laser both depend on wax
    (shared dep -> transient designation), with all four segment
    kinds exercised."""
    rows = {
        'TechTreeDefinition': {
            'oseb-test': _ns(name='oseb-test', owner='polari',
                             description='', is_active=True,
                             is_baseline=True, notes=''),
        },
        'TechNode': {
            n.name: n for n in [
                _node('wax-materials'),
                _node('3d-printing', deps=('wax-materials',)),
                _node('laser-cnc', deps=('wax-materials',
                                         '3d-printing')),
            ]},
        'TechSegment': {
            # real weighs double on 3d-printing (knob row).
            '3d-printing:real': _ns(
                name='3d-printing:real', tech_node='3d-printing',
                tree_name='oseb-test', kind='real', weight=2.0,
                notes=''),
        },
        'TechSegmentAssignment': {
            a.name: a for a in [
                _assignment('wax-materials', 'theory',
                            'materialsScience'),
                _assignment('wax-materials', 'theory', 'waxsupply'),
                _assignment('3d-printing', 'theory', 'waxprint'),
                _assignment('3d-printing', 'real', 'waxprinter-v1'),
                _assignment('3d-printing', 'business',
                            'one-person-printfarm'),
                _assignment('laser-cnc', 'politics',
                            'open-hardware-tariff'),
            ]},
        'TechDependencyEdge': {},
        # theory substrate: waxprint + materialsScience enabled,
        # waxsupply NOT placed anywhere.
        'ModuleAssignment': {
            'waxprint@prf-a': _ns(name='waxprint@prf-a',
                                  module_name='waxprint',
                                  instance_name='prf-a',
                                  state='enabled'),
            'materialsScience@prf-a': _ns(
                name='materialsScience@prf-a',
                module_name='materialsScience',
                instance_name='prf-a', state='enabled'),
        },
        'PolariModule': {},
        # real/business/politics substrate (tt-6 shapes, duck-typed).
        'RealArtifact': {
            'waxprinter-v1': _ns(
                name='waxprinter-v1', proven=True,
                commercial_route_json='{"vendor": "any"}',
                self_manufacture_route_json='{"guide": "wiki"}'),
        },
        'BusinessModelDefinition': {
            'one-person-printfarm': _ns(
                name='one-person-printfarm', self_sustaining=False,
                evidence_json='[]'),
        },
        'PolicyDefinition': {},
    }
    return _ns(objectTables=rows)


if __name__ == '__main__':
    print('== suite: active tree resolution ==')
    mgr = _mgr()
    check('active tree resolves', active_tree_name(mgr) == 'oseb-test')
    mgr.objectTables['TechTreeDefinition']['oseb-test'].is_active = False
    check('baseline is the fallback when nothing is active',
          active_tree_name(mgr) == 'oseb-test')

    print('== suite: validation ==')
    mgr = _mgr()
    report = validate_tree(mgr, 'oseb-test')
    check('healthy tree validates', report.get('valid'),
          json.dumps(report.get('findings')))
    check('unknown tree refused honestly',
          not validate_tree(mgr, 'nope').get('ok'))
    broken = _mgr()
    broken.objectTables['TechNode']['ghost-consumer'] = _node(
        'ghost-consumer', deps=('no-such-tech',))
    broken.objectTables['TechSegmentAssignment']['bad'] = _ns(
        name='bad', tech_node='ghost-node', tree_name='oseb-test',
        segment_kind='vibes', ref_name='', notes='')
    report = validate_tree(broken, 'oseb-test')
    checks = {f['check'] for f in report['findings']}
    check('unknown dep + unknown node + bad kind + empty ref caught',
          {'unknown-tech-dependency', 'assignment-unknown-node',
           'unknown-segment-kind',
           'assignment-without-ref'} <= checks,
          json.dumps(sorted(checks)))
    check('every finding carries evidence + knob + action',
          all(f['evidence'] and f['knob'] and f['action']
              for f in report['findings']))

    print('== suite: edge derivation + designation ==')
    mgr = _mgr()
    result = sync_edges(mgr, 'oseb-test')
    edges = mgr.objectTables['TechDependencyEdge']
    check('edges derived from depends_on_json',
          sorted(result['created']) == [
              '3d-printing->wax-materials',
              'laser-cnc->3d-printing',
              'laser-cnc->wax-materials'])
    wax_edges = [e for e in edges.values()
                 if e.depends_on_tech == 'wax-materials']
    check('shared tech: one primary, one transient',
          sorted((e.is_primary, e.is_transient)
                 for e in wax_edges) == [(False, True),
                                         (True, False)])
    check('alphabetically-first dependent is primary',
          [e.tech_node for e in wax_edges
           if e.is_primary] == ['3d-printing'])
    check('solo dep is primary, not transient',
          all(e.is_primary and not e.is_transient
              for e in edges.values()
              if e.depends_on_tech == '3d-printing'))
    # Stability: hand the primary to laser-cnc; a re-sync keeps it.
    for e in wax_edges:
        e.is_primary = e.tech_node == 'laser-cnc'
        e.is_transient = not e.is_primary
    sync_edges(mgr, 'oseb-test')
    check('existing primary survives re-sync',
          [e.tech_node for e in wax_edges
           if e.is_primary] == ['laser-cnc'])
    # Stale edges drop when the dep statement changes.
    mgr.objectTables['TechNode']['laser-cnc'].depends_on_json = (
        json.dumps(['3d-printing']))
    result = sync_edges(mgr, 'oseb-test')
    check('stale edge removed on re-sync',
          result['removed'] == ['laser-cnc->wax-materials'])

    print('== suite: completion rollup ==')
    mgr = _mgr()
    wax = node_completion(mgr, 'oseb-test', 'wax-materials')
    check('theory 1/2 (waxsupply unplaced)',
          wax['segments'][0]['done'] == 1
          and wax['segments'][0]['total'] == 2)
    check('undone theory gap names the pol allocate knob',
          any('pol allocate waxsupply' in g['action']
              for g in wax['gaps']))
    check('absent segments take no space',
          wax['segmentsPresent'] == ['theory'])
    printing = node_completion(mgr, 'oseb-test', '3d-printing')
    check('3d-printing presents theory+real+business',
          printing['segmentsPresent'] == ['theory', 'real',
                                          'business'])
    # theory 1/1, real 1/1 (weight 2), business 0/1 ->
    # (1*1 + 1*2 + 0*1) / 4
    check('node completion is the weighted mean over present '
          'segments', abs(printing['completionLevel'] - 0.75) < 1e-9,
          str(printing['completionLevel']))
    check('unproven business names the missing evidence',
          any('self-sustaining' in g['evidence']
              for g in printing['gaps']))
    laser = node_completion(mgr, 'oseb-test', 'laser-cnc')
    check('politics without a PolicyDefinition is honest',
          laser['completionLevel'] == 0.0
          and any('no PolicyDefinition' in g['evidence']
                  for g in laser['gaps']))

    tree = tree_completion(mgr, 'oseb-test')
    check('tree completion is the mean over nodes',
          abs(tree['completionLevel']
              - (0.5 + 0.75 + 0.0) / 3) < 1e-9,
          str(tree['completionLevel']))
    check('baseline not achieved while gaps remain',
          not tree['baselineAchieved'])

    # Close every gap -> baseline achieved.
    mgr.objectTables['ModuleAssignment']['waxsupply@prf-a'] = _ns(
        name='waxsupply@prf-a', module_name='waxsupply',
        instance_name='prf-a', state='enabled')
    bm = mgr.objectTables['BusinessModelDefinition'][
        'one-person-printfarm']
    bm.self_sustaining = True
    bm.evidence_json = '["ran 12 months cash-positive"]'
    mgr.objectTables['PolicyDefinition']['open-hardware-tariff'] = _ns(
        name='open-hardware-tariff',
        policy='tariff exemption for open hardware',
        evidence_json='["EU pilot"]')
    tree = tree_completion(mgr, 'oseb-test')
    check('every gap closed => baseline achieved',
          tree['baselineAchieved'] and tree['completionLevel'] == 1.0,
          json.dumps(tree['gaps']))

    print('== suite: render payload ==')
    mgr = _mgr()
    sync_edges(mgr, 'oseb-test')
    payload = tree_payload(mgr, 'oseb-test')
    check('payload ok + tree meta', payload.get('ok')
          and payload['tree']['isBaseline'])
    check('payload carries segment colors for all five kinds (proof = pf-4: a settled MathClaim)',
          sorted(payload['segmentColors']) == [
              'business', 'politics', 'proof', 'real', 'theory'])
    # pf-4: the `proof` segment kind — a MathClaim, done iff SETTLED (holds, or refuted with a counterexample); read
    # through mathproofs' status reader (soft seam); a missing / conjectured claim is honestly not done
    from techtree.custom.techtree_analysis import assignment_report as _ar
    import types as _t
    mgr.objectTables.setdefault('MathClaim', {})
    for nm, st, ck in (('c-holds', 'decided', 'z3'), ('c-refuted', 'refuted', 'z3'), ('c-open', 'conjectured', '')):
        r_ = _t.SimpleNamespace(name=nm, proof_status=st, checker=ck, certificate_ref='', about_refs_json='[]', budget_s=25.0)
        mgr.objectTables['MathClaim'][id(r_)] = r_
    _rep = {nm: _ar(mgr, _t.SimpleNamespace(name='pf:' + nm, segment_kind='proof', ref_name=nm)) for nm in ('c-holds', 'c-refuted', 'c-open', 'c-missing')}
    check('proof segment: a decided claim is done; a refuted one is done too (a counterexample is knowledge); a conjectured one is not, naming the check door; a missing one is not, naming the seed door',
          _rep['c-holds']['done'] and _rep['c-refuted']['done'] and not _rep['c-open']['done'] and '/check' in _rep['c-open']['action'] and not _rep['c-missing']['done'] and 'no MathClaim' in _rep['c-missing']['evidence'])
    printing = [n for n in payload['nodes']
                if n['name'] == '3d-printing'][0]
    check('payload node carries derived segments + completion',
          printing['segmentsPresent'] == ['theory', 'real',
                                          'business']
          and abs(printing['completionLevel'] - 0.75) < 1e-9)
    check('payload edges carry designation',
          payload['edges'] and all(
              'isPrimary' in e and 'isTransient' in e
              for e in payload['edges']))
    check('unknown tree payload refused honestly',
          not tree_payload(mgr, 'nope').get('ok'))

    print('== suite: domain-tree seed coherence (tt-8) ==')
    from techtree.custom.techtree_analysis import baseline_report
    from techtree.techtree_seed import (
        SEED_BUSINESS_MODELS, SEED_OSEB_POLARI_MODULES,
        SEED_POLICY_DEFINITIONS, SEED_REAL_ARTIFACTS,
        SEED_TECH_NODES, SEED_TECH_SEGMENT_ASSIGNMENTS,
        SEED_TECH_TREE_DEFINITIONS, TREE_ECONOMY, TREE_ELECTRONICS,
        TREE_MANUFACTURING, TREE_MATERIALS, TREE_RESEARCH,
        TREE_SIMULATION, TREE_SUPPLY, retire_legacy_trees,
    )
    from waxprint.waxprint_seed import SEED_WAXPRINT_MODULES

    def _table(seed_list):
        return {s['name']: _ns(**s) for s in seed_list}

    def _seeded_mgr():
        return _ns(objectTables={
            'TechTreeDefinition': _table(SEED_TECH_TREE_DEFINITIONS),
            'TechNode': _table(SEED_TECH_NODES),
            'TechSegment': {},
            'TechSegmentAssignment': _table(
                SEED_TECH_SEGMENT_ASSIGNMENTS),
            'TechDependencyEdge': {},
            'ModuleAssignment': {},
            'PolariModule': _table(SEED_WAXPRINT_MODULES
                                   + SEED_OSEB_POLARI_MODULES),
            'RealArtifact': _table(SEED_REAL_ARTIFACTS),
            'BusinessModelDefinition': _table(SEED_BUSINESS_MODELS),
            'PolicyDefinition': _table(SEED_POLICY_DEFINITIONS),
        })

    domains = _seeded_mgr()
    check('electronics is the active tree',
          active_tree_name(domains) == TREE_ELECTRONICS)
    for tree_name in (TREE_ELECTRONICS, TREE_SUPPLY, TREE_ECONOMY,
                      TREE_MATERIALS, TREE_SIMULATION,
                      TREE_MANUFACTURING, TREE_RESEARCH):
        report = validate_tree(domains, tree_name)
        check(f'{tree_name} seed validates with zero errors',
              report.get('valid'),
              json.dumps(report.get('findings')))
        sync_edges(domains, tree_name)
    by_tree = {}
    for n in SEED_TECH_NODES:
        by_tree[n['tree_name']] = by_tree.get(n['tree_name'], 0) + 1
    from techtree.techtree_seed import TREE_DEVICES, TREE_MOTORS, TREE_ASSEMBLIES
    check('node counts: electronics 44 / supply 25 / economy 4 / '
          'materials 13 / simulation 9 / manufacturing 6 / '
          'research 12 / motors 8 / devices 6 / assemblies 1 (tree-1 added the '
          'motor ladder + the device bootstrap chain; orl 2026-12-08 '
          'added solid-source Si doping + its two supply streams; ssb the battery chain)',
          by_tree == {TREE_ELECTRONICS: 44, TREE_SUPPLY: 25,
                      TREE_ECONOMY: 4, TREE_MATERIALS: 13,
                      TREE_SIMULATION: 9, TREE_MANUFACTURING: 6,
                      TREE_RESEARCH: 12, TREE_MOTORS: 8,
                      TREE_DEVICES: 6, TREE_ASSEMBLIES: 1},
          json.dumps(by_tree))

    edges = domains.objectTables['TechDependencyEdge'].values()
    pla_dependents = [
        e for e in edges if e.depends_on_tech
        == f'{TREE_ELECTRONICS}/precision-laser-apparatus']
    check('Precision Laser Apparatus shared by BLCNC + LASiS => '
          'one primary + transient copy',
          sorted(e.tech_node.split("/")[1]
                 for e in pla_dependents) == [
              'bombastic-laser-cnc', 'lasis']
          and sum(1 for e in pla_dependents if e.is_primary) == 1
          and sum(1 for e in pla_dependents if e.is_transient) == 1)
    cnt_dependents = [e for e in edges if e.depends_on_tech
                      == f'{TREE_SUPPLY}/cnt-supply']
    check('p-doped + n-doped CNT supplies branch off raw CNT supply',
          len(cnt_dependents) == 2
          and sum(1 for e in cnt_dependents if e.is_transient) == 1)
    check('os-pvd requires vacuum pump + piezoelectrics',
          any(e.tech_node == f'{TREE_ELECTRONICS}/os-pvd'
              and e.depends_on_tech
              == f'{TREE_ELECTRONICS}/vacuum-pump' for e in edges)
          and any(e.tech_node == f'{TREE_ELECTRONICS}/os-pvd'
                  and e.depends_on_tech
                  == f'{TREE_ELECTRONICS}/piezoelectrics'
                  for e in edges))

    printing3d = [
        n for n in tree_completion(
            domains, TREE_ELECTRONICS)['nodes']
        if n['node'] == f'{TREE_ELECTRONICS}/3d-printing'][0]
    check('3d-printing still presents ALL FOUR segments at 25%',
          printing3d['segmentsPresent'] == ['theory', 'real',
                                            'business', 'politics']
          and abs(printing3d['completionLevel'] - 0.25) < 1e-9)

    print('== suite: cross-tree refs + zoom-to payload (tt-9) ==')
    payload = tree_payload(domains, TREE_ELECTRONICS)
    lasis = [n for n in payload['nodes']
             if n['name'] == f'{TREE_ELECTRONICS}/lasis'][0]
    check('lasis carries a resolved cross-ref to nanoparticle '
          'supply', lasis['crossRefs'] == [{
              'tree': TREE_SUPPLY,
              'node': f'{TREE_SUPPLY}/nanoparticle-supply',
              'relation': 'produces',
              'treeTitle': 'Raw Supply Chain',
              'nodeTitle': 'Nanoparticle supply',
              'exists': True}], json.dumps(lasis['crossRefs']))
    supply_payload = tree_payload(domains, TREE_SUPPLY)
    nano = [n for n in supply_payload['nodes']
            if n['name'] == f'{TREE_SUPPLY}/nanoparticle-supply'][0]
    check('reverse direction resolved too (produced-by lasis)',
          nano['crossRefs'] and nano['crossRefs'][0]['node']
          == f'{TREE_ELECTRONICS}/lasis'
          and nano['crossRefs'][0]['exists'])
    check('every seeded cross-ref resolves (no dangling)',
          all(ref['exists'] for p in (payload, supply_payload,
                                      tree_payload(domains,
                                                   TREE_ECONOMY))
              for n in p['nodes'] for ref in (n['crossRefs'] or [])))
    # Dangling refs surface as WARN findings, never errors.
    domains.objectTables['TechNode'][
        f'{TREE_ELECTRONICS}/lasis'].cross_refs_json = json.dumps([
            {'tree': TREE_SUPPLY, 'node': f'{TREE_SUPPLY}/nope',
             'relation': 'produces'}])
    report = validate_tree(domains, TREE_ELECTRONICS)
    check('dangling cross-ref caught as a warn finding',
          report['valid'] and any(
              f['check'] == 'dangling-cross-ref'
              for f in report['findings']))
    domains = _seeded_mgr()
    for tree_name in (TREE_ELECTRONICS, TREE_SUPPLY, TREE_ECONOMY):
        sync_edges(domains, tree_name)

    print('== suite: OSEB baseline across domain trees (tt-8) ==')
    baseline = baseline_report(domains)
    check('baseline rolls up all ten domain trees (tta-1c added mechanical-assemblies)',
          [t['name'] for t in baseline['trees']] == sorted([
              TREE_ELECTRONICS, TREE_SUPPLY, TREE_ECONOMY,
              TREE_MATERIALS, TREE_SIMULATION, TREE_MANUFACTURING,
              TREE_RESEARCH, TREE_MOTORS, TREE_DEVICES, TREE_ASSEMBLIES]))
    check('baseline carries domain titles',
          any(t['title'] == 'Electronics / Microelectronics'
              for t in baseline['trees'])
          and any(t['title'] == 'Raw Supply Chain'
                  for t in baseline['trees']))
    expected = sum(t['completionLevel']
                   for t in baseline['trees']) / len(baseline['trees'])
    check('combined completion is the mean over domain trees',
          abs(baseline['completionLevel'] - expected) < 1e-9)
    check('OSEB not achieved while any domain tree is open',
          not baseline['baselineAchieved'])
    check('shells stay honest gaps (agroforestry / microbusiness / '
          'cntsupply named)',
          any('"agroforestry"' in g['evidence']
              for t in baseline['trees'] for g in tree_completion(
                  domains, t['name'])['gaps'])
          and any('"microbusiness"' in g['evidence']
                  for g in tree_completion(
                      domains, TREE_ECONOMY)['gaps'])
          and any('"cntsupply"' in g['evidence']
                  for g in tree_completion(
                      domains, TREE_SUPPLY)['gaps']))
    for t in baseline['trees']:
        print(f"  ({t['title']}: "
              f"{round(t['completionLevel'] * 100, 1)}%)")
    print(f"  (combined OSEB: "
          f"{round(baseline['completionLevel'] * 100, 1)}%)")

    print('== suite: legacy oseb retirement (tt-8) ==')
    legacy = _seeded_mgr()
    legacy.objectTables['TechTreeDefinition']['oseb'] = _ns(
        name='oseb', title='', owner='polari', description='',
        is_active=False, is_baseline=True, notes='')
    legacy.objectTables['TechNode']['oseb/nanoparticles'] = _ns(
        name='oseb/nanoparticles', tree_name='oseb', title='',
        description='', depends_on_json='[]',
        layout_hints_json='{}', notes='')
    legacy.objectTables['PolariModule']['materialsScience'] \
        .tech_node_ref = 'oseb/nanoparticles'
    deletes = []
    legacy.db = _ns(
        deleteRowsWhere=lambda c, col, v: deletes.append(
            (c, col, v)) or 0,
        saveInstanceInDB=lambda row: None)
    removed = retire_legacy_trees(legacy)
    check('legacy tree + node rows removed from the object tree',
          'oseb' not in legacy.objectTables['TechTreeDefinition']
          and 'oseb/nanoparticles'
          not in legacy.objectTables['TechNode'])
    check('DB deletes issued for the legacy rows',
          ('TechTreeDefinition', 'name', 'oseb') in deletes
          and ('TechNode', 'tree_name', 'oseb') in deletes)
    check('stale tech_node_ref remapped (nanoparticles -> lasis)',
          legacy.objectTables['PolariModule']['materialsScience']
          .tech_node_ref == f'{TREE_ELECTRONICS}/lasis')
    check('baseline unaffected after retirement',
          not any(t['name'] == 'oseb'
                  for t in baseline_report(legacy)['trees']))
    check('retirement is idempotent',
          retire_legacy_trees(legacy) == {})

    print('== suite: derived data gaps (mtt-2) ==')
    dg = _mgr()
    # A node that declares three data dependencies: one ready+points,
    # one provisional, one missing entirely.
    dg.objectTables['TechNode']['3d-printing'].data_dependencies_json = \
        json.dumps(['ds-ready', 'ds-provisional', 'ds-missing'])
    dg.objectTables['DigitizedDataset'] = {
        'ds-ready': _ns(name='ds-ready', status='ready',
                        points_json='[{"x": 1, "y": 2}]', notes=''),
        'ds-provisional': _ns(
            name='ds-provisional', status='provisional-low-confidence',
            points_json='[]',
            notes='DATA ASK: photograph the figure and digitize it'),
    }
    node = dg.objectTables['TechNode']['3d-printing']
    gaps = node_data_gaps(dg, node)
    subjects = {g['subject'] for g in gaps}
    check('ready+points dataset raises NO data gap',
          '3d-printing:data:ds-ready' not in subjects)
    check('provisional dataset raises a data gap carrying its DATA ASK',
          any(g['check'] == 'data-provisional'
              and 'DATA ASK' in g['action']
              and g['subject'] == '3d-printing:data:ds-provisional'
              for g in gaps))
    check('missing dataset raises a data-missing gap',
          any(g['check'] == 'data-missing'
              and g['subject'] == '3d-printing:data:ds-missing'
              for g in gaps))
    comp = node_completion(dg, 'oseb-test', '3d-printing')
    check('data gaps surface in node_completion.dataGaps + gaps',
          len(comp['dataGaps']) == 2
          and all(g in comp['gaps'] for g in comp['dataGaps']))
    check('data gaps do NOT change completionLevel (separate axis)',
          abs(comp['completionLevel'] - 0.75) < 1e-9)
    check('a node with no data deps yields no data gaps',
          node_data_gaps(dg, dg.objectTables['TechNode']['wax-materials'])
          == [])
    tp = tree_payload(dg, 'oseb-test')
    p3d = next(n for n in tp['nodes'] if n['name'] == '3d-printing')
    check('render payload carries dataGaps per node',
          len(p3d['dataGaps']) == 2)

    print('\n== suite: wire-1 drawing strain ==')
    from techtree.custom.wire_ladder import (
        bootstrap_loops, drawing_strain, pcd_route, unlock_analysis,
    )
    ds = drawing_strain()
    check('wire manufacturing is a STRAIN of manufacturing-tools, '
          'not a rival tree — that tree already exists for the '
          'cross-cutting apparatus many domains pull on',
          ds['ok'] and 'manufacturing-tools' in ds['answer'])
    un = unlock_analysis()
    check('consumers span 3+ trees, which IS the argument for a '
          'shared node — otherwise each domain rediscovers wire '
          'drawing separately',
          un['ok'] and un['totalConsumers'] >= 6
          and len({t for r in un['byRung'] for t in r['trees']}) >= 3)
    loops = bootstrap_loops()
    check('every circular dependency is carried WITH its break — a '
          'loop without an entry point is a dead end, with one it '
          'is only an ordering problem',
          loops['ok'] and loops['count'] >= 3
          and not loops['unbroken'])
    check('the kiln loop breaks on PYROMETRIC CONES, which is how '
          'our ceramics rung was ALREADY specified — the loop was '
          'broken before we noticed it was a loop',
          any('CONES' in lp['break'].upper()
              for lp in loops['loops']))
    from techtree.custom.wire_ladder import WIRE_CONSUMERS
    check('the clock sits at W2, not W3 — mag-25 corrected an '
          'earlier pass that optimised for power and landed on wire '
          'too fine to run off a cell',
          next(c['rung'] for c in WIRE_CONSUMERS
               if 'magnet wire' in c['consumer']) == 'W2')
    pcd = pcd_route()
    check('every step of the diamond chain has a shortcut EXCEPT '
          'boring the die, so that is the capability to attack',
          pcd['ok'] and len(pcd['irreducible']) == 1
          and 'BORE' in pcd['irreducible'][0]['act'].upper())
    check('industrial specs are reframed against OUR volume: die '
          'life and in-line annealing keep a LINE running fast, and '
          'we need 210 m once',
          '210 m' in pcd['reframing'])

    print('== suite: tree-1 — electric motors + manufacturing '
          'devices ==')
    import json as _t1j

    from techtree.techtree_seed import (
        SEED_TECH_NODES as _T1N,
        SEED_TECH_TREE_DEFINITIONS as _T1T,
    )
    _t1_names = {n['name'] for n in _T1N}
    _mo = {n['name'].split('/')[1]: n for n in _T1N
           if n['tree_name'] == 'electric-motors'}
    _dv = {n['name'].split('/')[1]: n for n in _T1N
           if n['tree_name'] == 'manufacturing-devices'}
    check('both new trees seeded and ACTIVE',
          all(any(t['name'] == nm and t['is_active']
                  for t in _T1T)
              for nm in ('electric-motors',
                         'manufacturing-devices')))
    check('the motor ladder: M1 and M2 build on M0 + drive '
          'electronics; M2b (brushed) and M3 build on M2',
          set(_t1j.loads(_mo['m1-switched-reluctance']
                         ['depends_on_json']))
          == {'electric-motors/m0-lavet-stepper',
              'electric-motors/drive-electronics'}
          and _t1j.loads(_mo['m2b-brushed-pm-dc']
                         ['depends_on_json'])
          == ['electric-motors/m2-pm-rotor']
          and _t1j.loads(_mo['m3-axial-flux']
                         ['depends_on_json'])
          == ['electric-motors/m2-pm-rotor'])
    check('the devices tree is the BOOTSTRAP CHAIN: clock -> '
          'printer -> hoist -> drill -> mini-traction -> train',
          [_t1j.loads(_dv[d]['depends_on_json'])
           for d in ('wax-3d-printer', 'crucible-hoist',
                     'handheld-drill-driver',
                     'miniature-traction-unit',
                     'electric-train-engine')]
          == [[f'manufacturing-devices/{p}'] for p in
              ('m0-wall-clock', 'wax-3d-printer',
               'crucible-hoist', 'handheld-drill-driver',
               'miniature-traction-unit')])
    check('every device names its motor: a powered-by cross ref '
          'into the electric-motors tree',
          all(any(c['relation'] == 'powered-by'
                  and c['tree'] == 'electric-motors'
                  for c in _t1j.loads(n['cross_refs_json']))
              for n in _dv.values()))
    check('the drill is powered by the BRUSHED variant (the '
          'no-electronics power motor)',
          any(c['node'] == 'electric-motors/m2b-brushed-pm-dc'
              for c in _t1j.loads(
                  _dv['handheld-drill-driver']
                  ['cross_refs_json'])))
    check('no dangling deps or cross refs anywhere in the seeds',
          all(d in _t1_names for n in _T1N
              for d in _t1j.loads(n['depends_on_json']))
          and all(c['node'] in _t1_names for n in _T1N
                  for c in _t1j.loads(n['cross_refs_json'])))

    # tta-1b: software / standard done-tests (no commercial route asked; a run + open route instead)
    import types as _ty
    from techtree.custom.techtree_analysis import _real_done as _rd
    from techtree.techtree_seed import SEED_REAL_ARTIFACTS as _RA
    _ram = _ty.SimpleNamespace(objectTables={'RealArtifact': {i: _ty.SimpleNamespace(**r) for i, r in enumerate(_RA)}})
    _sw_done = sorted(r['name'] for r in _RA if r.get('artifact_kind') == 'software' and _rd(_ram, r['name'])[0])
    check('software done = a recorded run + source + licence: the 13 tools the lod runs used are done; KLayout '
          '(never run) is not; a standard waits for its spec; hardware still needs physical proof',
          len(_sw_done) == 13 and 'Yosys' in _sw_done and not _rd(_ram, 'KLayout')[0]
          and 'no spec' in _rd(_ram, 'ELF')[1] and not _rd(_ram, 'clock-lavet-m0b')[0]
          and 'working-hardware' in _rd(_ram, 'clock-lavet-m0b')[1], _sw_done)
    check('every real segment in the seeds names an existing RealArtifact (no dangling tool refs)',
          {a['ref_name'] for a in SEED_TECH_SEGMENT_ASSIGNMENTS if a['segment_kind'] == 'real'}
          <= {r['name'] for r in _RA})

    failed = [label for label, ok in _results if not ok]
    print(f'\n{len(_results) - len(failed)}/{len(_results)} checks '
          f'passed' + (f'; FAILED: {failed}' if failed else ''))
    raise SystemExit(1 if failed else 0)
