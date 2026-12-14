"""
@module motors.custom.axf_variants

Arc mrg (mrg-3v, Dustin 2026-12-13: "we do not want to be eliminating these variants, let's account for critical
variations in design and material like adding potting and fins vs not, and switching different materials and sheet
depth"). The axial-flux design / material variant axes (MotorVariantAxis rows) and the sweep that evaluates every
combination on a base design, keeping each as a MotorVariantRun row: ok, unknown (an input not cited), refused (the
model says why) or error. 'ok' variants also get a MotorModelEntry card so drive sizing chooses among all of them.

Nothing is ranked away: the result marks the NON-DOMINATED variants (no other variant is at least as good on holding
torque, peak power and mass and better on one) as a reading aid only.

Speed: thermal variants of one magnetic design share the FEM (axf_srm flux cache, one current grid up to the
highest rated current among them, fem_current_max_a); the waveform curve uses the coarse 'fast' angle grid.
"""
import copy
import itertools
import json

SRM_TOP = 'axial-dual-stator'
PM_TOP = 'axial-dual-rotor-coreless'
ABBR = {'potting': 'pot', 'former': 'frm', 'cooling': 'cool', 'steel': 'stl', 'sheet': 'sh'}
AVAIL_ORDER = ('unknown', 'commercial', 'recycled', 'open-buy', 'open-make')   # least open first

_FINS = {'material': 'al-6061', 'fin_h_mm': 15, 'fin_t_mm': 1.5, 'fin_pitch_mm': 5, 'ring_w_mm': 20}


def _opt(value, label, patch, availability, basis='', source='', notes=''):
    return dict(value=value, label=label, patch=patch, availability=availability, basis=basis, source=source,
                notes=notes)


def _pot(mat, bond):
    return {'thermal_path': {'potting': mat, 'bond': bond}}


SEED_AXF_VARIANT_AXES = [
    dict(name='axf-potting', display_name='Winding potting (fills between the turns)', axis_key='potting',
         topologies_json=json.dumps([SRM_TOP, PM_TOP]), default_option='air', options_json=json.dumps([
             _opt('air', 'unpotted (air between turns)', _pot('air', 'epoxy'), 'open-make'),
             _opt('epoxy', 'plain epoxy', _pot('epoxy', 'epoxy'), 'commercial', 'cited', 'MG 832C TDS'),
             _opt('silica-xerogel', 'sol-gel (silica xerogel, undensified)', _pot('silica-xerogel', 'silica-xerogel'),
                  'open-make', 'cited', 'Ding et al. 2018 (CC BY)',
                  'an insulator: kept to show it, not a heat path (D-mrg-16)'),
             _opt('alumina-epoxy-31', 'alumina-filled epoxy ~31 vol % (pourable)',
                  _pot('alumina-epoxy-31', 'alumina-epoxy-31'), 'commercial', 'cited', 'Lee Sanchez 2021 (CC BY)'),
             _opt('alumina-epoxy-55', 'alumina-filled epoxy ~55 vol % (vacuum + pressure)',
                  _pot('alumina-epoxy-55', 'alumina-epoxy-55'), 'commercial', 'cited', 'Lee Sanchez 2021 (CC BY)'),
             _opt('aln-epoxy-52', 'AlN-filled epoxy ~52 vol % (vacuum + pressure)',
                  _pot('aln-epoxy-52', 'aln-epoxy-52'), 'commercial', 'cited', 'Lee Sanchez 2022 (CC BY)',
                  'AlN powder can be made locally (carbothermal, 1600-1800 C); the epoxy is bought'),
         ])),
    dict(name='axf-former', display_name='Coil former (SRM) / stator plate (coreless PM) material', axis_key='former',
         topologies_json=json.dumps([SRM_TOP, PM_TOP]), default_option='pla', options_json=json.dumps([
             _opt('pla', 'printed PLA', {'thermal_path': {'former': 'pla'}}, 'open-make', 'cited', 'Tychanicz 2019'),
             _opt('alumina-epoxy-55', 'cast alumina-epoxy', {'thermal_path': {'former': 'alumina-epoxy-55'}},
                  'commercial', 'cited', 'Lee Sanchez 2021 (CC BY)'),
             _opt('alumina', 'fired alumina ceramic', {'thermal_path': {'former': 'alumina'}}, 'open-make', 'cited',
                  'Wikipedia / NBS (CC BY-SA)', 'firing ~1500-1600 C; cannot be fired around the copper'),
             _opt('aln', 'sintered AlN ceramic', {'thermal_path': {'former': 'aln'}}, 'open-make', 'cited',
                  'Kim et al. 2022 (CC BY)', 'carbothermal powder + ~1800 C N2 sintering with Y2O3: hard'),
         ])),
    dict(name='axf-cooling', display_name='Cooling: fins and fan', axis_key='cooling',
         topologies_json=json.dumps([SRM_TOP, PM_TOP]), default_option='still', options_json=json.dumps([
             _opt('still', 'no fins, still air', {'thermal_path': {'sink': {'fin_h_mm': 0}, 'air_speed_m_s': 0}},
                  'open-make'),
             _opt('fins', 'aluminium fins, still air', {'thermal_path': {'sink': _FINS, 'air_speed_m_s': 0}},
                  'open-buy', notes='natural convection h assumed (10 W/m2K) on fins and base'),
             _opt('fins-fan', 'aluminium fins + fan 3 m/s', {'thermal_path': {'sink': _FINS, 'air_speed_m_s': 3.0}},
                  'open-buy', notes='fan is a wear part: derate to the fan-failed rating (D-mrg-16)'),
         ])),
    dict(name='axf-steel', display_name='SRM steel', axis_key='steel', topologies_json=json.dumps([SRM_TOP]),
         default_option='mild', options_json=json.dumps([
             _opt('mild', 'low-carbon steel (MODEL B-H, mu_ri 1000 assumed)',
                  {'steel_bh': 'frohlich-iron', 'steel_mu_ri': 1000.0}, 'open-buy'),
             _opt('m400', 'electrical steel M400-50A (pyleecan curve)',
                  {'steel_bh': 'M400-50A', 'steel_mu_ri': None}, 'commercial', 'cited', 'pyleecan (Apache-2.0)'),
             _opt('salvaged', 'salvaged transformer laminations (grade unknown)',
                  {'steel_bh': 'salvaged-unmeasured', 'steel_mu_ri': None}, 'recycled', 'undetermined', '',
                  'B-H unknown until a sample is measured: the run stays UNKNOWN, not dropped'),
         ])),
    dict(name='axf-sheet', display_name='SRM steel sheet thickness (stacking factor is a knob)', axis_key='sheet',
         topologies_json=json.dumps([SRM_TOP]), default_option='solid', options_json=json.dumps([
             _opt('solid', 'solid steel', {'steel_lamination_mm': None, 'steel_stacking_factor': None}, 'open-buy'),
             _opt('0.5', '0.5 mm sheet, k 0.90', {'steel_lamination_mm': 0.5, 'steel_stacking_factor': 0.90},
                  'open-buy', 'knob', notes='stacking factor unmeasured'),
             _opt('0.35', '0.35 mm sheet, k 0.88', {'steel_lamination_mm': 0.35, 'steel_stacking_factor': 0.88},
                  'open-buy', 'knob', notes='salvaged E-I laminations are often 0.35-0.5 mm'),
             _opt('0.25', '0.25 mm shim, k 0.85', {'steel_lamination_mm': 0.25, 'steel_stacking_factor': 0.85},
                  'open-buy', 'knob'),
             _opt('0.1', '0.1 mm shim or hand-rolled, k 0.80', {'steel_lamination_mm': 0.1,
                                                                'steel_stacking_factor': 0.80},
                  'open-make', 'knob', notes='shim stock, or rolled from annealed strip and re-annealed'),
             _opt('0.05', '0.05 mm shim, k 0.70', {'steel_lamination_mm': 0.05, 'steel_stacking_factor': 0.70},
                  'open-buy', 'knob', notes='insulation is a larger share of thin sheet'),
         ])),
]
for _a in SEED_AXF_VARIANT_AXES:
    _a.update(is_prior=True, provenance_id='mrg-3v',
              description=_a.get('description') or _a['display_name'] + ' (arc mrg, mrg-3v)')


def _merge(base, patch):
    out = copy.deepcopy(base)
    for k, v in patch.items():
        if v is None:
            out.pop(k, None)
        elif isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def axes_for(manager, topology):
    rows = list(((getattr(manager, 'objectTables', None) or {}).get('MotorVariantAxis') or {}).values())
    src = [{k: getattr(r, k, None) for k in ('name', 'axis_key', 'topologies_json', 'options_json',
                                             'default_option')} for r in rows] or SEED_AXF_VARIANT_AXES
    out = []
    for a in src:
        if topology in json.loads(a['topologies_json'] or '[]'):
            out.append(dict(a, options=json.loads(a['options_json'] or '[]')))
    return out


def _parse_options(text):
    sel = {}
    for part in (text or '').split(';'):
        if '=' in part:
            k, v = part.split('=', 1)
            sel[k.strip()] = [x.strip() for x in v.split('|') if x.strip()]
    return sel


def _least_open(avails):
    for a in AVAIL_ORDER:
        if a in avails:
            return a
    return 'unknown'


def _summary(card, srm):
    th = (card.get('checks') or {}).get('thermal') or {}
    best = max(card['curve'], key=lambda p: p['out_w']) if card.get('curve') else {}
    edges = [e for e in (card.get('checks') or {}).get('validity_edges', []) if not e.get('status')]
    lim = min(edges, key=lambda e: e['edge_rps'])['regime'] if edges else ''
    return dict(holding_torque_nm=card['holding_torque_nm'], rated_current_a=card['rated_current_a'],
                allowed_loss_w=card.get('allowed_copper_loss_w', 0.0),
                fan_failed_current_a=th.get('fan_failed_current_a', -1.0) if th.get('network', {}).get('h_basis', '')
                .startswith('forced') else -1.0,
                peak_power_w=best.get('out_w', 0.0), peak_power_rps=best.get('speed_rps', 0.0),
                valid_speed_max_rps=card.get('valid_speed_max_rps', card['curve'][-1]['speed_rps']
                                             if card.get('curve') else 0.0),
                limiting_edge=lim, mass_kg=card.get('mass_kg', 0.0))


def variant_sweep(manager, design, axes=None, options=None, write=True, sweep='', limit=None):
    from motors.custom.axf_sensitivity import _design, _card
    from motors.custom import axf_srm as SR
    from motors.custom import axial_flux as AX
    base = _design(manager, design)
    if base is None:
        return dict(error='no MotorDesignDefinition %r' % design)
    top = getattr(base, 'topology', '')
    srm = top == SRM_TOP
    all_axes = axes_for(manager, top)
    if not all_axes:
        return dict(error='no variant axes for topology %r' % top)
    want = [a for a in all_axes if not axes or a['axis_key'] in axes]
    sel = options or {}
    choice = []
    for a in want:
        opts = [o for o in a['options'] if not sel.get(a['axis_key']) or o['value'] in sel[a['axis_key']]]
        choice.append((a, opts))
    P0 = json.loads(base.params_json or '{}')
    # axes not swept keep the base design's own params (no patch) - the base stays what it is
    combos = list(itertools.product(*[[(a, o) for o in opts] for a, opts in choice]))
    if limit:
        combos = combos[:int(limit)]
    resolved = []
    for combo in combos:
        P = P0
        for a, o in combo:
            P = _merge(P, o['patch'])
        if srm and P.get('curve_model', 'waveform') == 'waveform':
            P = dict(P, curve_model='waveform', waveform_grid='fast')
        resolved.append((combo, P))
    # rating pre-pass: one FEM current grid per magnetic design (steel x sheet) up to its highest rated current
    if srm:
        top_i = {}
        for combo, P in resolved:
            mkey = json.dumps({k: P.get(k) for k in ('steel_bh', 'steel_mu_ri', 'steel_lamination_mm',
                                                     'steel_stacking_factor')}, sort_keys=True)
            r = _card(manager, base, dict(P, _rating_only=True), srm)
            if 'rated_current_a' in r:
                top_i[mkey] = max(top_i.get(mkey, 0.0), r['rated_current_a'])
        resolved = [(c, dict(P, fem_current_max_a=top_i.get(json.dumps(
            {k: P.get(k) for k in ('steel_bh', 'steel_mu_ri', 'steel_lamination_mm', 'steel_stacking_factor')},
            sort_keys=True), 0.0))) for c, P in resolved]
    runs = []
    table = (getattr(manager, 'objectTables', None) or {}).get('MotorVariantRun') or {}
    for combo, P in resolved:
        values = {a['axis_key']: o['value'] for a, o in combo}
        code = '.'.join('%s=%s' % (ABBR.get(k, k), v) for k, v in values.items())
        name = 'axfv-%s-%s' % (design, code)
        avail = _least_open([o['availability'] for _, o in combo])
        try:
            card = _card(manager, base, P, srm)
        except ValueError as exc:                       # e.g. an unknown B-H curve
            card = dict(error=str(exc), _unknown=True)
        rec = dict(name=name, base_design_ref=design, sweep_ref=sweep or 'motors-axf-variant-sweep',
                   axis_values_json=json.dumps(values), variant_code=code, params_json=json.dumps(P),
                   availability=avail, provenance_id='mrg-3v')
        if 'error' in card:
            err = card['error']
            unknown = card.get('_unknown') or 'unknown' in err or 'not cited' in err
            rec.update(status='unknown' if unknown else 'refused', reason=err, results_json='{}')
        else:
            sm = _summary(card, srm)
            rec.update(status='ok', reason='', results_json=json.dumps(dict(
                curve=card['curve'], thermal=(card.get('checks') or {}).get('thermal'),
                steel=(card.get('checks') or {}).get('steel'), gaps=card.get('gaps', [])[-4:]), default=float), **sm)
            if write:
                card = dict(card, design=name.replace('axfv-', 'axf-', 1))
                if srm:
                    row, _ = SR.write_srm_entry(manager, card, label='%s variant %s (model)' % (design, code))
                else:
                    row, _ = AX.write_model_entry(manager, card, label='%s variant %s (model)' % (design, code))
                rec['model_entry_ref'] = row
        if write:
            _upsert_run(manager, table, rec)
        runs.append(rec)
    ok = [r for r in runs if r['status'] == 'ok']
    # criteria: holding torque, peak power, openness (higher better), mass (lower better). Mass excludes potting,
    # fins and fan (a gap), so it separates only the steel choices.
    def crit(r):
        return (r['holding_torque_nm'], r['peak_power_w'], AVAIL_ORDER.index(r['availability']), -r['mass_kg'])
    for r in ok:
        c = crit(r)
        r['non_dominated'] = not any(o is not r and all(a >= b for a, b in zip(crit(o), c)) and crit(o) != c
                                     for o in ok)
    counts = {s: sum(1 for r in runs if r['status'] == s) for s in ('ok', 'unknown', 'refused', 'error')}
    table_out = [{k: r.get(k) for k in ('variant_code', 'status', 'holding_torque_nm', 'peak_power_w',
                                        'peak_power_rps', 'valid_speed_max_rps', 'limiting_edge', 'rated_current_a',
                                        'fan_failed_current_a', 'mass_kg', 'availability', 'non_dominated',
                                        'reason')} for r in runs]
    return dict(design=design, topology=top, axes=[a['axis_key'] for a, _ in choice], combinations=len(runs),
                counts=counts, variants=table_out,
                note='every combination is kept (ok / unknown / refused); non_dominated is a reading aid only')


def _upsert_run(manager, table, rec):
    from motors.objects.motor_variant.MotorVariantRun import MotorVariantRun
    row = next((r for r in table.values() if getattr(r, 'name', '') == rec['name']), None)
    if row is None:
        MotorVariantRun(manager=manager, **rec)
        return
    for k, v in rec.items():
        if k != 'name':
            setattr(row, k, v)


def axf_variant_sweep(manager, design='', axes='', options='', write='yes', sweep='', limit='', **_):
    """analysis motors-axf-variant-sweep: every combination of the chosen variant axes on a base design (mrg-3v)"""
    ax = [x.strip() for x in (axes or '').split(',') if x.strip()] or None
    return variant_sweep(manager, design or 'axf-srm-6s4r-lam05-mild', axes=ax, options=_parse_options(options),
                         write=str(write or 'yes').lower() in ('yes', 'true', '1'), sweep=sweep,
                         limit=int(limit) if str(limit or '').strip() else None)
