"""
@module motors.custom.design_campaign_cli

Run a seeded motor design campaign outside a running Polari (the same rows and code as the exo-design-campaign
analysis, on an in-memory manager) and write its outputs:

  PYTHONPATH=.:modules python3 -m motors.custom.design_campaign_cli exp:srm-6-4-pilot --out <dir> [--no-refine]
         [--limit N] [--space-fill N] [--promote N]
  PYTHONPATH=.:modules python3 -m motors.custom.design_campaign_cli cold-fit --out <dir>
  PYTHONPATH=.:modules python3 -m motors.custom.design_campaign_cli nema-study --out <dir>   (reads exp_*.json there)
  PYTHONPATH=.:modules python3 -m motors.custom.design_campaign_cli solenoid-prototype --out <dir>
  PYTHONPATH=.:modules python3 -m motors.custom.design_campaign_cli torque-speed --out <dir> [--design JSON]
  PYTHONPATH=.:modules python3 -m motors.custom.design_campaign_cli operating-envelope --out <dir> [--design JSON]
  PYTHONPATH=.:modules python3 -m motors.custom.design_campaign_cli torque-compare --out <dir> --rpm 600[,1000] [--frames 23,34,42]
         [--ambient C]

Writes <dir>/<campaign>.json (every candidate: gates, reasons, derived values, per-corner results, input versions)
and <dir>/<campaign>.md (the summary table). Everything written is SIMULATED or DERIVED; the files say so.
Optional engines: BayBE is not needed here (it only recommends among the feasible candidates afterwards).
"""
import argparse
import json
import os
import sys
import time
from types import SimpleNamespace


def manager():
    from experiment_optimization.experiment_optimization_seed import tables
    t = {c: {r['name']: SimpleNamespace(**r) for r in rows} for c, rows in tables().items()}
    return SimpleNamespace(idList=[], objectTables=t)


def _fmt(v, n=4):
    if v is None:
        return '-'
    if isinstance(v, float):
        return ('%.' + str(n) + 'g') % v
    return str(v)


def markdown(res):
    out = ['# %s' % res['campaign'], '',
           '**SIMULATED / DERIVED - nothing here is measured.** Adapter `%s`; corners: %s.' % (
               res['adapter'], res['corner_rule']), '',
           'Fixed: `%s`' % json.dumps(res['fixed'], sort_keys=True), '',
           'Counts: %s; rejections by gate: %s' % (res['summary']['counts'], res['summary']['rejection_gates']), '',
           '| key | design | status | worst-corner score | refined | min margin | corners passed | limits / reasons |',
           '|---|---|---|---|---|---|---|---|']
    for c in sorted(res['candidates'], key=lambda c: (-(c.get('refined_score') or c['score'] or -1),)):
        why = '; '.join(r['why'] for r in c['rejection']) if c['rejection'] else '; '.join(c['limits'][:3])
        cs = c.get('corners') or []
        npass = sum(1 for k in cs if (k.get('result') or {}).get('score'))
        out.append('| %s%s | %s | %s | %s | %s | %s | %s | %s |' % (
            c['key'], ' (control)' if c['control'] else '', ', '.join('%s=%s' % kv for kv in c['design'].items()),
            c['status'], _fmt(c['score']), _fmt(c.get('refined_score')), _fmt(c['min_margin']),
            '%d / %d' % (npass, len(cs)) if cs else '-', why.replace('|', '/')[:300]))
    return '\n'.join(out) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('campaign')
    ap.add_argument('--out', required=True)
    ap.add_argument('--no-refine', action='store_true')
    ap.add_argument('--limit', type=int, default=None)
    ap.add_argument('--space-fill', type=int, default=0)
    ap.add_argument('--promote', type=int, default=2)
    ap.add_argument('--design', default=None, help='SRM design JSON for torque-speed / operating-envelope '
                                                     '(default: the first finalist of exp_srm-6-4-pilot.json in --out)')
    ap.add_argument('--ambient', type=float, default=40.0, help='operating-envelope ambient C')
    ap.add_argument('--family', default=None, help='torque-speed / torque-compare / operating-envelope: a '
                                                   'MotorFamilyDefinition name, e.g. mfam-hot-100')
    ap.add_argument('--driver-amps', type=float, default=None,
                    help='torque-speed / torque-compare / operating-envelope: driver current limit per phase, A '
                         '(default: the campaign\'s 3 A)')
    ap.add_argument('--rate-by-hot-spot', action='store_true', help='torque-speed / torque-compare / '
                    'operating-envelope: solve the chop current so the winding hot spot sits at its limit '
                    '(fixed rate_by_hot_spot)')
    ap.add_argument('--gang', default=None, help='gang: a MotorGangDefinition name, e.g. mgang-hot-oleoresinous-x6')
    ap.add_argument('--route', default='mas-route-ball-screw-eddy', help='gang-lift: a MechLiftRoute name')
    ap.add_argument('--ratios', default='1,2,3,5', help='gang-lift: comma-separated belt reducer ratios')
    ap.add_argument('--rpm', default='600', help='torque-compare: comma-separated speeds, rpm')
    ap.add_argument('--frames', default=None, help='torque-compare: comma-separated NEMA frames, e.g. 23,34,42 '
                                                   '(default: the case\'s frame and the two below)')
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    if a.campaign == 'cold-fit':
        from motors.custom.cold_fit_sheet import run_sheet, to_csv
        sh = run_sheet()
        open(os.path.join(a.out, 'cold-fit-run-sheet.csv'), 'w').write(to_csv(sh))
        json.dump(sh, open(os.path.join(a.out, 'cold-fit-run-sheet.json'), 'w'), indent=1, default=str)
        print(json.dumps(sh['predictions'], default=str, indent=1))
        return 0
    if a.campaign == 'solenoid-prototype':
        # review item 8 (scope interpreted): build sheet of a solenoid finalist from the campaign JSON in --out
        from motors.custom import solenoid_prototype_sheet as SP
        res = json.load(open(os.path.join(a.out, 'exp_solenoid-latch-pilot.json')))
        spec = SP.build_spec(res)
        json.dump(spec, open(os.path.join(a.out, 'solenoid_prototype_sheet.json'), 'w'), indent=1, default=str)
        open(os.path.join(a.out, 'solenoid_prototype_sheet.md'), 'w').write(SP.to_markdown(spec))
        print(SP.to_markdown(spec))
        return 0
    if a.campaign == 'nema-study':
        # review item 9 (scope interpreted): reads the campaign JSONs already written in --out
        from motors.custom import nema_study as NS
        rows = []
        for f in sorted(os.listdir(a.out)):
            if f.startswith('exp_') and f.endswith('.json'):
                rows += NS.from_campaign(json.load(open(os.path.join(a.out, f))))
        json.dump(rows, open(os.path.join(a.out, 'nema_study.json'), 'w'), indent=1, default=str)
        open(os.path.join(a.out, 'nema_study.md'), 'w').write(NS.to_markdown(rows))
        print(NS.to_markdown(rows))
        return 0
    if a.campaign == 'gang-lift':
        # a MotorGangDefinition row (--gang) on a MechLiftRoute (--route): what it lifts, at --rpm
        from mech_axis_specs.custom import lift_capability as LC
        out = LC.gang_lift(LC.seed_manager(), a.gang, a.route, rpms=[float(x) for x in a.rpm.split(',')],
                           ratios=tuple(float(x) for x in a.ratios.split(',')))
        stem = 'gang_lift_%s_%s' % (str(a.gang).replace(':', '_'), a.route)
        json.dump(out, open(os.path.join(a.out, stem + '.json'), 'w'), indent=1, default=str)
        open(os.path.join(a.out, stem + '.md'), 'w').write(LC.gang_lift_markdown(out))
        print(LC.gang_lift_markdown(out))
        return 0 if out.get('ok') else 1
    if a.campaign == 'gang':
        # a MotorGangDefinition row (--gang NAME) -> its stack torque at --rpm beside catalogue motors
        from motors.custom import motor_gangs as MG, srm_torque_speed as M
        out = MG.evaluate(a.gang, rpms=[float(x) for x in a.rpm.split(',')],
                          frames=a.frames.split(',') if a.frames else None)
        stem = 'gang_' + str(a.gang).replace(':', '_')
        json.dump(out, open(os.path.join(a.out, stem + '.json'), 'w'), indent=1, default=str)
        open(os.path.join(a.out, stem + '.md'), 'w').write(M.compare_markdown(out))
        print(M.compare_markdown(out))
        return 0 if out.get('ok') else 1
    if a.campaign in ('torque-speed', 'operating-envelope', 'torque-compare'):
        # continuous torque-speed curve / sampled ways to run one SRM design (simulated; FEM, tens of minutes)
        if a.design:
            design = json.loads(a.design)
        else:
            res = json.load(open(os.path.join(a.out, 'exp_srm-6-4-pilot.json')))
            design = next(c['design'] for c in res['candidates'] if c['status'] == 'finalist')
        fixed = dict(({'family': a.family} if a.family else {}),
                     **({'driver_i_max_a': a.driver_amps} if a.driver_amps else {}),
                     **({'rate_by_hot_spot': True} if a.rate_by_hot_spot else {})) or None
        if a.campaign == 'torque-compare':
            # direct torque comparison at the same rpm against catalogue motors of the named NEMA frames
            from motors.custom import srm_torque_speed as M
            out, md = M.compare(design, rpms=[float(x) for x in a.rpm.split(',')],
                                frames=a.frames.split(',') if a.frames else None, fixed=fixed), M.compare_markdown
        elif a.campaign == 'torque-speed':
            from motors.custom import srm_torque_speed as M
            out, md = M.curve(design, fixed=fixed), M.to_markdown
        else:
            from motors.custom import srm_operating_envelope as M
            out, md = M.envelope(design, ambient_c=a.ambient, fixed=fixed), M.to_markdown
        stem = 'srm_' + a.campaign.replace('-', '_')
        json.dump(out, open(os.path.join(a.out, stem + '.json'), 'w'), indent=1, default=str)
        open(os.path.join(a.out, stem + '.md'), 'w').write(md(out))
        print(md(out))
        return 0 if out.get('ok') else 1
    from experiment_optimization.custom.design_space import run_campaign
    t0 = time.time()
    res = run_campaign(manager(), a.campaign, write=True, space_fill_n=a.space_fill, promote_top=a.promote,
                       refine=not a.no_refine, limit=a.limit)
    if not res.get('ok'):
        print('refused:', res.get('error'))
        return 1
    res['wall_s'] = round(time.time() - t0, 1)
    stem = a.campaign.replace(':', '_')
    json.dump(res, open(os.path.join(a.out, stem + '.json'), 'w'), indent=1, default=str)
    open(os.path.join(a.out, stem + '.md'), 'w').write(markdown(res))
    print(markdown(res))
    print('wall %.0f s' % res['wall_s'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
