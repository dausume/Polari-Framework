"""
@module openmachines.openmachines_priority

mpm-1 (arc mpm, suite AI-Notes/plans/MACHINE_PRIORITY_AND_MODULAR_SHAPES_PLAN.md): which open machines are needed
most. One MachinePriorityWeights row holds the policy (D-mpm-1, Dustin 2026-12-16: "Bootstrapping": machines that make
the parts of other machines first). One MachinePriority row per OSE machine / version is computed from rows that are
already cited: its capabilities, GVCS stage, stated figures and CAD files. Nothing here is a new fact.
"""
import json

PROV = 'mpm-1'
WEIGHTS_NAME = 'mpw:bootstrap-first'

#: Part-making processes (the capability `process` names openmachines uses). Tier 1 makes metal / plastic /
#: electronic machine parts directly; tier 0.5 makes the feedstock tier-1 machines work. Absent = 0 (CEB pressing,
#: sawing timber, pyrolysis, farming...). A knob of D-mpm-1.
PROCESS_TIERS = {
    **{p: 1.0 for p in ('cnc-cutting', 'cnc-plasma-cutting', 'plasma-cut', 'thermal-cutting', 'drilling', 'milling',
                        'turning', 'electric-discharge-machining', 'hole-punching', 'shearing-punching',
                        'shear-punch-notch', 'hot-press-forge', 'rod-wire-roll', 'fdm-print',
                        'fused-filament-fabrication', 'fused-pellet-extrusion', 'injection-mold', 'pcb-isolation-mill',
                        'pcb-assembly', 'arc-melt', 'induction-melt',
                        # the same, as the pages' own `makes` names them (machines with no capability yet)
                        'welding', 'plasma-cutting', 'laser-cutting', 'roll-bending', 'rolling', 'forging',
                        'hot-extrusion', 'metal-casting', 'metal-melting', 'arc-melting', 'injection-molding',
                        'pcb-milling', 'electrical-discharge-machining', 'edm-drilling', 'wire-edm',
                        'multi-head-cnc-fabrication', 'band-sawing', 'hot-dip-galvanizing')},
    **{p: 0.5 for p in ('filament-extrusion', 'extrude', 'shredding', 'heated-sheet-press',
                        'clay-aluminium-extraction', 'aluminum-extraction', 'plastic-extrusion', 'filament-fusing',
                        'ball-milling')},
}

#: Maturity by the GVCS chart's stage; off the chart, by the strongest status of the page's own figures.
STAGE_SCORES = {'full-release': 1.0, 'almost-done': 0.8, 'prototype': 0.6, 'design': 0.4, 'planning': 0.1,
                'off-chart:achieved': 0.5, 'off-chart:design': 0.3, 'off-chart:none': 0.1}

#: How much each component counts. `shared` = min(1, module groups / 3) from mpm-2 (MachineModuleGroup).
WEIGHTS = {'bootstrap': 0.5, 'maturity': 0.2, 'documentation': 0.2, 'shared': 0.1}

SEED_PRIORITY_WEIGHTS = [dict(
    name=WEIGHTS_NAME, weights_json=json.dumps(WEIGHTS, sort_keys=True),
    process_tiers_json=json.dumps(PROCESS_TIERS, sort_keys=True),
    stage_scores_json=json.dumps(STAGE_SCORES, sort_keys=True), decision_ref='D-mpm-1', is_prior=True,
    provenance_id=PROV,
    notes='Dustin 2026-12-16 chose "Bootstrapping": machines that make the parts of other machines rank first. The '
          'weights, tiers and stage scores are knobs proposed by isle-core under that ruling; edit them to re-rank.',
    _converge=('weights_json', 'process_tiers_json', 'stage_scores_json', 'decision_ref', 'notes'))]


def priority_rows(projects, capabilities, specs, files, makes=None, groups_by_project=None):
    """MachinePriority rows for every OSE machine and machine-version. A family with no capability of its own takes
    its best version's bootstrap score (and says which); CAD files of its versions count for the family too."""
    groups_by_project = groups_by_project or {}
    caps = {c['name']: c for c in capabilities}
    cap_of = {}
    for c in capabilities:
        k = (c.get('tool_ref') or '').partition(':')[2]
        if k:
            cap_of.setdefault(k, []).append(c)
    for p in projects:
        if p.get('capability_ref') and p['capability_ref'] in caps and caps[p['capability_ref']] not in cap_of.get(
                p['name'], []):
            cap_of.setdefault(p['name'], []).append(caps[p['capability_ref']])
    status = {}
    for s in specs:
        st = s.get('status', '')
        if st and not s.get('key', '').startswith('benchmark_'):
            status.setdefault(s['project_ref'], set()).add(st)
    cad = {}
    for f in files:
        cad[f['project_ref']] = cad.get(f['project_ref'], 0) + 1
    children = {}
    for p in projects:
        if p['kind'] == 'machine-version' and p['parent']:
            children.setdefault(p['parent'], []).append(p['name'])

    makes = makes or {}

    def boot(k):
        """Best tier from the machine's capabilities, or from the making process its page states (`makes`): a
        welder at GVCS Planning has no capability yet, but it is still for making parts (maturity scores that)."""
        best = (0.0, '', '')
        for c in cap_of.get(k, []):
            t = PROCESS_TIERS.get(c['process'], 0.0)
            if t > best[0]:
                best = (t, 'capability ' + c['name'], c['process'])
        mk = makes.get(k) or {}
        t = PROCESS_TIERS.get(mk.get('process', ''), 0.0)
        if t > best[0]:
            best = (t, 'stated purpose (makes)', mk['process'])
        return best

    want = [p for p in projects if p.get('publisher', 'ose') == 'ose' and p['kind'] in ('machine', 'machine-version')]
    rows = []
    for p in want:
        k = p['name']
        b, bcap, bproc = boot(k)
        via = ''
        if not b:
            for ch in children.get(k, []):
                cb = boot(ch)
                if cb[0] > b:
                    b, bcap, bproc, via = cb[0], cb[1], cb[2], ch
        sts = status.get(k, set())
        if p['stage']:
            mkey = p['stage']
        else:
            mkey = 'off-chart:' + ('achieved' if 'achieved' in sts else 'design' if 'design' in sts else 'none')
        m = STAGE_SCORES.get(mkey, 0.0)
        nfig = 1 if sts - {'target'} else 0
        ncad = cad.get(k, 0) + sum(cad.get(ch, 0) for ch in children.get(k, []))
        d = 0.5 * nfig + 0.5 * (1 if ncad else 0)
        g = groups_by_project.get(k, [])
        sh = min(1.0, len(g) / 3.0)
        comp = {
            'bootstrap': dict(score=b, from_=[bcap] if bcap else [], why=(
                '%s: %s is a tier-%g part-making process%s' % (bcap, bproc, b, ' (via version %s)' % via if via
                                                                  else '')) if b else
                'no part-making process (neither its capabilities nor its stated purpose is in the weights row\'s tiers)'),
            'maturity': dict(score=m, from_=[mkey], why='GVCS stage %s' % p['stage'] if p['stage'] else
                             'off the GVCS chart; strongest figure status: %s' % mkey.split(':')[1]),
            'documentation': dict(score=d, from_=['figures' if nfig else 'no achieved/design figures',
                                                  '%d CAD files' % ncad],
                                  why='half for stated figures of a built / designed machine, half for CAD in the store'),
            'shared': dict(score=sh, from_=g, why='in %d shared module groups (mpm-2: a stated achieved / design / target use, or the module\'s own project)' % len(g)),
        }
        score = sum(WEIGHTS[c] * comp[c]['score'] for c in WEIGHTS)
        comp = {c: {('from' if kk == 'from_' else kk): vv for kk, vv in v.items()} for c, v in comp.items()}
        rows.append(dict(name='prio:%s:%s' % (WEIGHTS_NAME.split(':', 1)[1], k), project_ref=k, weights_ref=WEIGHTS_NAME,
                         score=round(score, 4), rank=0, components_json=json.dumps(comp, sort_keys=True),
                         is_prior=False, provenance_id=PROV, notes='',
                         _converge=('weights_ref', 'score', 'rank', 'components_json', 'notes')))
    rows.sort(key=lambda r: (-r['score'], r['project_ref']))
    for i, r in enumerate(rows, 1):
        r['rank'] = i
    return rows
