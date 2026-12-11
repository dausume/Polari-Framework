"""
@module materialsScience.solenoid_material_results

Codex's saved solenoid material screening, as DESIGN-SPACE ROWS instead of JSON files (Dustin 2026-12-10, Claude
takes over the integration). The files were solenoid_material_comparison.json, _thermal_alternatives.json and
_cooler_candidate.json, read by solenoid_material_compare.saved_comparison. Each saved study maps onto the existing
mpe-18 classes:

  DesignSpaceDefinition   what was varied, and the evaluator that produced it (solenoid_material_compare)
  DesignSpaceRun          one saved evaluation. report_json holds the source plan and its sha256, the operating
                          point, `certified: false`, the limitations and the blocked candidates
  DesignSpacePoint        one evaluated option (a core × gap fill, a thermal alternative, the cooler candidate).
                          point_json holds where it is; extra_json holds the result exactly as the producer wrote it.
                          ok=False always: these are screening results, not qualification

`study_rows(name, result, ...)` converts a producer result into rows, so a new run can write rows directly.
`saved_comparison(manager)` (read-only) rebuilds the same dict the page read before. Parity:
selftest_solenoid_material_results. The old file reader stays until retired.
"""
import json

from polariNoCode.analysis_calls import read_only

COMPARISON, THERMAL, COOLER = 'solenoid-material-comparison', 'solenoid-thermal-alternatives', 'solenoid-cooler-candidate'
EVALUATOR = 'materialsScience.solenoid_material_compare:'
PROV = 'solenoid-material-results-1 (from Codex saved studies 2026-12-09/10)'


def _point(run, idx, point, extra, note):
    return dict(name='%s--p%d' % (run, idx), run_ref=run, idx=idx, key_json=json.dumps([idx]),
                point_json=json.dumps(point, sort_keys=True), origin='seed', parent=-1, note=note, ok=False,
                first_failure='', modes_json='{}', size_json='{}', extra_json=json.dumps(extra, sort_keys=True),
                eval_s=0.0, deciding=True)


def study_rows(comparison=None, thermal=None, cooler=None):
    """{class: rows} for the saved studies. Each argument is the producer's own output (None = not run)."""
    out = {'DesignSpaceDefinition': [], 'DesignSpaceRun': [], 'DesignSpacePoint': []}

    def study(name, evaluator, axes, fixed, report, points, description):
        run = name + '--saved'
        out['DesignSpaceDefinition'].append(dict(
            name=name, description=description, family='solenoid-round', evaluator_ref=EVALUATOR + evaluator,
            evaluator_kwargs_json='{}', axes_json=json.dumps(axes), fixed_json=json.dumps(fixed, sort_keys=True),
            hints_json='{}', plan_json='[]', size_key_json='{}', tol=0.02, persist_policy_json='{}', provenance=PROV))
        out['DesignSpaceRun'].append(dict(
            name=run, definition_ref=name, state='complete', evaluated=len(points), viable=0, stored_points=len(points),
            report_json=json.dumps(report, sort_keys=True), provenance=PROV))
        out['DesignSpacePoint'] += [_point(run, i, p, e, n) for i, (p, e, n) in enumerate(points)]

    if comparison is not None:
        rows = comparison['comparisons']
        study(COMPARISON, 'compare',
              [dict(name='core', kind='discrete', values=sorted({r['core'] for r in rows})),
               dict(name='case_gap_fill', kind='discrete', values=sorted({r['case_gap_fill'] for r in rows}))],
              dict(source_plan=comparison['source_plan'], operating_point=comparison['operating_point']),
              {k: v for k, v in comparison.items() if k != 'comparisons'},
              [(dict(core=r['core'], case_gap_fill=r['case_gap_fill']), r, r.get('status', '')) for r in rows],
              'Fixed-geometry solenoid core x case-gap-fill screening (steady thermal network + nonlinear static force)')
    if thermal is not None:
        study(THERMAL, 'thermal_alternatives', [dict(name='id', kind='discrete', values=[r['id'] for r in thermal])],
              {}, {'source': 'solenoid_thermal_alternatives.json', 'certified': False},
              [(dict(id=r['id']), r, r.get('qualification', '')) for r in thermal],
              'Thermal material redesign: conductivity-only sensitivity at unchanged geometry; not qualification')
    if cooler is not None:
        study(COOLER, 'cooler_candidate', [dict(name='id', kind='discrete', values=[cooler['id']])],
              dict(source_plan=cooler['source_plan']),
              {'source_plan': cooler['source_plan'], 'source_sha256': cooler['source_sha256'], 'certified': False},
              [(dict(id=cooler['id']), cooler, 'static force potential only')],
              'Cooler candidate: static force potential; not proof of pull-in within the pulse')
    return out


def _rows(manager, cls):
    return list(((getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}).values())


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _study(manager, name):
    run = next((r for r in _rows(manager, 'DesignSpaceRun') if _g(r, 'name') == name + '--saved'), None)
    if run is None:
        return None, []
    pts = sorted((p for p in _rows(manager, 'DesignSpacePoint') if _g(p, 'run_ref') == name + '--saved'),
                 key=lambda p: int(_g(p, 'idx', 0)))
    return json.loads(_g(run, 'report_json') or '{}'), [json.loads(_g(p, 'extra_json') or '{}') for p in pts]


@read_only
def saved_comparison(manager=None, **_):
    """The page's solenoid comparison, read from the design-space rows (the same keys the file reader returned)."""
    report, comps = _study(manager, COMPARISON)
    _, thermal = _study(manager, THERMAL)
    if report is None:
        return {'ok': True, 'comparisons': [], 'blocked_candidates': [], 'thermal_alternatives': thermal,
                'limitations': ['Nonlinear field comparison is still running; thermal rows are conductivity-only sensitivity.']}
    result = dict(report, comparisons=comps, thermal_alternatives=thermal, cooler_candidate=[])
    result['limitations'] = list(result.get('limitations', []))
    creport, cool = _study(manager, COOLER)
    if cool:
        row = cool[0]
        if row['source_sha256'] == result['source_sha256']:
            result['cooler_candidate'] = [{**row, **row['thermal']}]
        else:
            result['limitations'].append('Cooler candidate omitted: source plan differs from comparison')
    return {'ok': True, **result}
