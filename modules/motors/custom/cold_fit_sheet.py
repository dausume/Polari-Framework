"""
@module motors.custom.cold_fit_sheet

The paired grooved-vs-smooth cold-fit campaign's RUN SHEET (task 2026-12-15; campaign exp:cold-fit-grooved-vs-smooth).
Same outer envelope, same measured spool, same requested turns for both formers; the maximum usable turns of each
former is a SEPARATE measurement (wind until the next turn will not lie, count, unwind - never the requested-turns
build). Build order alternates per operator (ABBA / BAAB) so learning and fatigue do not fall on one process; every
row names its operator and build. The sheet carries the DERIVED prediction of each process (winding_process.fit) next
to EMPTY measured columns: nothing here is a measurement. Measured rows go back as ExperimentMeasurement rows (evidence
'measured', operator_ref, candidate_ref = the build id).

Judged after the builds: beginner repeatability = the spread (max - min) and the coefficient of variation of winding
time, turn error and room-temperature resistance per process over operators and builds; a process is "repeatable for a
beginner" only from those measured numbers - this module states no verdict.
"""
import csv
import io

from polariNoCode.analysis_calls import read_only

ENVELOPE = dict(build_m=0.003, traverse_m=0.010, former_radius_m=0.006, lead_length_m=0.15)
MEASURED_COLUMNS = ('winding_time_s', 'actual_turns', 'max_usable_turns_separate', 'wound_od_mm', 'wound_length_mm',
                    'r_room_ohm', 'room_temp_c', 'rework_count', 'enamel_od_measured_mm', 'notes')


def run_sheet(operators=('op-1', 'op-2'), builds_per_process=2, awg=20, requested_turns=24, enamel_od_mm=None,
              envelope=None):
    from motors.custom import winding_process as W
    env = dict(ENVELOPE, **(envelope or {}))
    procs = ('fdm-voron-0.2-grooved', 'smooth-contact-wound')
    pred = {p: W.fit(env, p, {'awg': awg}, enamel_od_mm=enamel_od_mm, requested_turns=requested_turns)
            for p in procs}
    pmax = {p: W.fit(env, p, {'awg': awg}, enamel_od_mm=enamel_od_mm) for p in procs}
    rows = []
    for oi, op in enumerate(operators):
        a, b = (procs if oi % 2 == 0 else procs[::-1])
        order = []
        for k in range(builds_per_process):
            order += [a, b] if k % 2 == 0 else [b, a]                # ABBA ... per operator
        for n, p in enumerate(order, 1):
            r = pred[p]
            rows.append(dict(build_id='cf-%s-%02d' % (op, n), operator=op, build_order=n, process=p,
                             requested_turns=requested_turns, spool='AWG %d (one measured spool)' % awg,
                             predicted_fits=r.get('buildable'), predicted_r20_ohm=round(r['r_20c_ohm'], 4)
                             if r.get('buildable') else None,
                             predicted_max_turns=pmax[p].get('max_turns'),
                             predicted_basis='DERIVED (winding_process %s; %s)' % (
                                 W.VERSION, (r.get('wire') or {}).get('enamel_basis', '')),
                             **{c: '' for c in MEASURED_COLUMNS}))
    return dict(ok=True, envelope=env, rows=rows, predictions={p: dict(fits=pred[p].get('buildable'),
                                                                       refusal=pred[p].get('refusal'),
                                                                       max_turns=pmax[p].get('max_turns'),
                                                                       layers=pred[p].get('layers'),
                                                                       groove=pred[p].get('groove'))
                                                               for p in procs},
                evidence='run sheet: predictions DERIVED, measured columns EMPTY (no measurement made)',
                judge='after the builds: spread and CV of winding time, |turn error|, room R per process, over '
                      'operators and builds; ExperimentMeasurement rows evidence=measured')


def to_csv(sheet):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(sheet['rows'][0].keys()))
    w.writeheader()
    for r in sheet['rows']:
        w.writerow(r)
    return buf.getvalue()


@read_only
def cold_fit_run_sheet(manager=None, operators='', builds_per_process='', awg='', requested_turns='',
                       enamel_od_mm='', **_):
    """analysis motors-cold-fit-run-sheet"""
    ops = tuple(x.strip() for x in str(operators or '').split(',') if x.strip()) or ('op-1', 'op-2')
    sh = run_sheet(ops, int(builds_per_process or 2), int(awg or 20), int(requested_turns or 24),
                   float(enamel_od_mm) if str(enamel_od_mm or '').strip() else None)
    sh['csv'] = to_csv(sh)
    return sh
