"""
@module motors.custom.solenoid_prototype_sheet

Review item 8 ("solenoid prototype"; the review's wording was not retained, scope INTERPRETED - see
README_design_campaigns.md): the BUILD SPECIFICATION of one solenoid campaign finalist as data, for whenever a build
happens (Dustin 2026-12-16: no manual work is planned soon, so nothing here is scheduled).

From a design_campaign_cli result for exp:solenoid-latch-pilot it takes one finalist (by key, else the finalist whose
plunger eddy time constant is shortest - the one whose simulated seat time is trustworthy) and writes:

  - parts: every generated region (coil, plunger, pole, housing, plates) with its dimensions in mm and its recipe;
  - winding: wire, requested / fitted turns, layers, process, predicted cold resistance, conductor length;
  - drive: supply, pulse, current limit;
  - predictions (SIMULATED, per corner): seat time over the wire-tolerance corners, energy per actuation, peak
    current, steady hot spot, static force at rest vs the required force;
  - acceptance tests: each with the predicted value, the pass rule (from the campaign's own limits) and EMPTY
    measured columns. Measured rows go back as ExperimentMeasurement rows (evidence 'measured').

Cautions carried: enamel OD nominal (measure the spool), solid-steel parts whose eddy time constant is a sizeable
fraction of the seat time (their simulated seat time is optimistic).
"""
import json

MEASURED_COLUMNS = ('measured_value', 'measured_units', 'instrument', 'operator', 'date', 'notes')


def _mm(v):
    return round(float(v) * 1e3, 3)


def pick(res, key=None):
    fin = [c for c in res.get('candidates', []) if c.get('status') == 'finalist']
    if key:
        fin = [c for c in fin if c.get('key') == key]
    if not fin:
        return None

    def plunger_tau(c):
        r = [k['result'] for k in c.get('corners') or [] if (k.get('result') or {}).get('eddy_tau_s')]
        return min((x['eddy_tau_s'].get('plunger', 1e9) for x in r), default=1e9)
    return sorted(fin, key=plunger_tau)[0]


def build_spec(res, key=None):
    c = pick(res, key)
    if c is None:
        return dict(ok=False, error='no finalist%s in this result' % (' with key %s' % key if key else ''))
    der = c['derived']
    geo = der['gen_spec']['geometry']
    w = der['winding']
    co, pl = geo['coil'], geo['plunger']
    parts = [dict(part='winding', part_ref=co.get('part_ref'), inner_d_mm=_mm(2 * co['r_inner_m']),
                  outer_d_mm=_mm(2 * co['r_outer_m']), length_mm=_mm(co['length_m'])),
             dict(part='plunger', part_ref=pl.get('part_ref'), d_mm=_mm(2 * pl['radius_m']),
                  length_mm=_mm(pl['length_m']), recipe=c['design'].get('plunger_recipe'),
                  mass_g=round(1e3 * float(der.get('plunger_mass_kg') or 0), 3))]
    for f in geo.get('frame', []):
        parts.append(dict(part=f['id'], part_ref=f.get('part_ref'), r_inner_mm=_mm(f['r0']), r_outer_mm=_mm(f['r1']),
                          length_mm=_mm(f['z1'] - f['z0']), recipe='yoke: %s' % c['design'].get('yoke_recipe')))
    refined = [k for k in c.get('corners') or [] if k.get('fidelity') == 'refined' and (k.get('result') or {}).get('ok')]
    corners = refined or [k for k in c.get('corners') or [] if (k.get('result') or {}).get('ok')]
    preds = []
    for k in corners:
        r = k['result']
        preds.append(dict(corner=k['corner'], seat_time_s=r.get('seat_time_s'),
                          energy_per_actuation_j=r.get('energy_per_actuation_j'), peak_current_a=r.get('peak_current_a'),
                          hot_spot_c=r.get('hot_spot_c'), static_force_at_rest_n=r.get('static_force_at_rest_n'),
                          force_required_at_rest_n=r.get('force_required_at_rest_n'), evidence='simulated'))
    seat = [max(v for v in (p['seat_time_s'] or {}).values() if v is not None) for p in preds if p['seat_time_s']]
    hot = [p['hot_spot_c'] for p in preds if p['hot_spot_c'] is not None]
    taus = {}
    for k in corners:
        for part, t in (k['result'].get('eddy_tau_s') or {}).items():
            taus[part] = max(taus.get(part, 0.0), t)
    slow = {p: t for p, t in taus.items() if seat and t > 0.25 * min(seat)}
    tests = [
        dict(test='cold winding resistance', predicted=round(w['r_20c_ohm'], 3), units='ohm at 20 C',
             pass_rule='within +-10 % of the prediction after correcting to 20 C (enamel / wire tolerance)'),
        dict(test='turns count (from the winding record)', predicted=w['turns'], units='turns',
             pass_rule='equal to the fitted turns; fewer = re-run the campaign at the measured turns'),
        dict(test='static force at rest, coil at the hot steady current', units='N',
             predicted=min(p['static_force_at_rest_n'] for p in preds if p['static_force_at_rest_n'] is not None),
             pass_rule='>= the required force at rest (%s N)' % max(p['force_required_at_rest_n'] or 0 for p in preds)),
        dict(test='seat time at each supply / ambient corner', units='s', predicted=max(seat) if seat else None,
             pass_rule='plunger seats inside the pulse at every corner (pulse %s)' % c['design'].get('pulse')),
        dict(test='energy per actuation (V x I trace over the pulse)', units='J',
             predicted=max(p['energy_per_actuation_j'] for p in preds if p['energy_per_actuation_j'] is not None),
             pass_rule='record; compare with the prediction (no pass rule: the campaign ranks on it)'),
        dict(test='winding temperature after a 1 h run at the campaign duty (thermocouple on the outer layer + '
                  'resistance rise for the mean)', units='C', predicted=max(hot) if hot else None,
             pass_rule='hot spot (from the resistance-rise mean + the modelled hot-spot offset) <= the insulation '
                       'class limit; a week-long run follows before any service claim (long-term limits are hard)'),
    ]
    for t in tests:
        t.update({m: '' for m in MEASURED_COLUMNS})
    cautions = ['enamel OD is NOMINAL: measure the spool and re-fit the turns before winding']
    for p, t in sorted(slow.items()):
        cautions.append('%s eddy time constant %.1f ms is > 25 %% of the %.1f ms seat time: the simulated seat time '
                        'is optimistic for this part' % (p, 1e3 * t, 1e3 * min(seat)))
    return dict(ok=True, campaign=res.get('campaign'), key=c['key'], design=c['design'], status=c['status'],
                evidence='SIMULATED / DERIVED: nothing here is measured; no build is scheduled',
                parts=parts,
                winding=dict(wire=w.get('wire'), turns=w['turns'], max_turns=w.get('max_turns'), layers=w.get('layers'),
                             process=w.get('process'), r_20c_ohm=w['r_20c_ohm'],
                             conductor_length_m=w.get('conductor_length_m'), lead_length_m=w.get('lead_length_m')),
                drive=dict(fixed=res.get('fixed'), pulse=c['design'].get('pulse')),
                predictions=preds, acceptance_tests=tests, cautions=cautions)


def to_markdown(spec):
    if not spec.get('ok'):
        return '# Solenoid prototype sheet\n\n%s\n' % spec.get('error')
    L = ['# Solenoid prototype build sheet (review item 8, scope interpreted)', '',
         '**%s** Campaign `%s`, candidate `%s`: `%s`.' % (spec['evidence'], spec['campaign'], spec['key'],
                                                          json.dumps(spec['design'], sort_keys=True)), '',
         '## Parts', '', '| part | dimensions | recipe |', '|---|---|---|']
    for p in spec['parts']:
        dims = ', '.join('%s %s' % (k, v) for k, v in p.items() if k.endswith('_mm') or k == 'mass_g')
        L.append('| %s | %s | %s |' % (p['part'], dims, p.get('recipe', '-')))
    w = spec['winding']
    L += ['', '## Winding', '', '%s turns (%s layers, max fit %s), %s, wire %s; predicted R20 %.2f ohm, conductor %.1f m.'
          % (w['turns'], w['layers'], w['max_turns'], w['process'], (w['wire'] or {}).get('label'), w['r_20c_ohm'],
             w['conductor_length_m'] or 0), '', '## Acceptance tests (measured columns empty)', '',
          '| test | predicted | units | pass rule | measured |', '|---|---|---|---|---|']
    for t in spec['acceptance_tests']:
        L.append('| %s | %s | %s | %s | |' % (t['test'], t['predicted'], t['units'], t['pass_rule']))
    L += ['', '## Cautions', ''] + ['- %s' % x for x in spec['cautions']]
    return '\n'.join(L) + '\n'
