"""
@module openmachines.openmachines_press_tiers

Powder-consolidation press tiers (Dustin via econ, 2026-12-22): presses as a category of machines we search for, for
permanent-magnet consolidation (sintered/aligned ferrite, Fe16N2, hard-soft hybrids). Each tier is a REQUESTED
capability: what the process needs (temperature, pressure, atmosphere, heating, field, hold), each value cited. The open
machines already seeded (openmachines_seed) are matched against it; what no machine shows is a named gap.

Rules kept here:
  - A requirement the open sources do not state has value None and is listed as a named gap, never a number.
  - A machine figure that is missing is 'unknown' for that requirement, never a pass and never 0.
  - Pressure on a small die comes from the machine's force: the die area that reaches a pressure is F / P (derived).
  - Units: metric. 'ton' without a qualifier is ambiguous (short / long / metric) and is not converted.
  - The published Fe16N2 point is spark plasma sintering under vacuum; a heated press reaching its temperature and
    pressure (tier P2) is untested, and the tier says so.

Outside designs get no capability (openmachines selftest 16), so a cited outside press is carried here as a
REFERENCE machine (its quoted figures only) and marked reference=True in the results.

Reads seed lists or manager.objectTables (rows by class name); writes nothing.
"""

G0 = 9.80665  # m/s2, standard gravity (CGPM 1901), for kgf / tonne-force

CRYSTALS = ('Grigoras et al., Crystals 2025, 15(11), 969, doi:10.3390/cryst15110969, '
            'https://www.mdpi.com/2073-4352/15/11/969 (read 2026-12-22)')
JPD = ('Granados-Miralles & Jenus, "On the potential of hard ferrite ceramics for permanent magnet technology - a review '
       'on sintering strategies", J. Phys. D: Appl. Phys. 54 (2021) 303001, doi:10.1088/1361-6463/abfad4, CC BY 4.0 '
       '(read 2026-12-22)')
DEFINITION = 'tier definition (press-tier names agreed with econ 2026-12-22)'

KILN = 'ose:kiln'


def _q(src, quote):
    return '%s: %s' % (src, quote)


def _req(key, kind, low=None, high=None, unit='', text=(), source='', why=''):
    """kind: range (low..high unit) | oneof (text: accepted values) | none (no constraint).
    low/high None for a range = not held from an open source: a named gap (why says so)."""
    return dict(key=key, kind=kind, low=low, high=high, unit=unit, text=tuple(text), source=source, why=why,
                held=not (kind == 'range' and (low is None or high is None)))


_FE16N2_T = _req('temperature', 'range', 225.0, 325.0, 'C',
                 source=_q(CRYSTALS, 'consolidation window 498-598 K; "548 K and 60 MPa"; abstract: "the '
                                     'alpha\'\'-Fe16N2 phase remains stable up to ~523 K"'),
                 why='498-598 K = 224.85-324.85 C, held as 225-325 C')
_FE16N2_P = _req('pressure', 'range', 40.0, 80.0, 'MPa', source=_q(CRYSTALS, 'pressures 40-80 MPa; "548 K and 60 MPa"'))
_FE16N2_HOLD = _req('hold', 'range', 3.0, 8.0, 'min', source=_q(CRYSTALS, 'hold 3-8 min'))
_VACUUM = _req('atmosphere', 'oneof', text=('vacuum', 'inert'),
               source=_q(CRYSTALS, 'sintered "under vacuum conditions (~10-2 Pa)"; introduction: decomposition '
                                   '"occurs beyond 473 K under ambient pressure conditions"'),
               why='the published run is vacuum; inert gas is accepted as untested, not cited')
_AMBIENT = _req('temperature', 'oneof', text=('ambient',), source=DEFINITION)

TIERS = [
    dict(name='press-tier:p0-cold-uniaxial-die', label='P0 cold uniaxial die', use=(
        'Green compacts before the kiln. Ferrite platelets self-align under uniaxial pressing: ' + _q(
            JPD, 'Fig. 2 "shape-induced orientation occurring during compaction of M-type platelets under uniaxial '
                 'pressure"')),
         requires=[_AMBIENT,
                   _req('pressure', 'range', unit='MPa',
                        why='ferrite green-compact pressure: not stated in the J. Phys. D review; no open source held'),
                   _req('field', 'none', source=DEFINITION)]),
    dict(name='press-tier:p1-field-aligning-die', label='P1 field-aligning die', use=(
        'Aligned sintered ferrite: anisotropic magnets reach "33.0-41.8 kJ m-3" vs isotropic "up to about 10" (' + JPD +
        ', section 3; the paper prints the isotropic unit as kJ m-1, a typo). Cited B_r examples, not limits: aligned '
        '0.32-0.44 T across the cited studies, isotropic 0.2-0.21 T (Went 1952), both from the same review.'),
         requires=[_AMBIENT,
                   _req('pressure', 'range', unit='MPa',
                        why='ferrite green-compact pressure: not stated in the J. Phys. D review; no open source held'),
                   _req('field', 'oneof', text=('aligning-field',), source=_q(
                       JPD, '3.1 "pressed-formed as an aqueous sludge under an applied external magnetic field"')),
                   _req('field_strength', 'range', unit='T',
                        why='aligning field strength: not stated in the review; the patents seen are not expired')]),
    dict(name='press-tier:p2-low-temp-hot-press', label='P2 low-temperature hot press', use=(
        'Fe16N2 consolidation at the published window by a heated press instead of SPS: UNTESTED (the published run '
        'is SPS under vacuum; whether slower platen heating preserves the phase is unknown). Also polymer-bonded '
        'magnets, where air is acceptable.'),
         requires=[_FE16N2_T, _FE16N2_P, _VACUUM,
                   _req('heating', 'oneof', text=('heated platens', 'heated die'), source=DEFINITION),
                   _FE16N2_HOLD]),
    dict(name='press-tier:p3-graphite-die-hot-press', label='P3 graphite-die hot press', use=(
        'No magnet row uses it from an open source yet; no open machine found (commercial only).'),
         requires=[_req('temperature', 'range', unit='C', why='not held from an open source'),
                   _req('pressure', 'range', unit='MPa', why='not held from an open source'),
                   _req('heating', 'oneof', text=('graphite die',), source=DEFINITION)]),
    dict(name='press-tier:p4-pulsed-current-sps', label='P4 pulsed-current (SPS/FAST)', use=(
        'The published Fe16N2 route (' + CRYSTALS + '); also exchange-coupled hard-soft hybrids, whose nm-scale soft '
        'regions do not survive a slow sinter (econ, uncited).'),
         requires=[_FE16N2_T, _FE16N2_P, _VACUUM,
                   _req('heating', 'oneof', text=('joule-through-die',),
                        source=_q(CRYSTALS, 'spark plasma sintering (joule heating through a graphite die)')),
                   _FE16N2_HOLD]),
    dict(name=KILN, label='K kiln (pressureless sinter, its own row)', use=(
        'Sinters P0/P1 ferrite compacts. Fe16N2 cannot use it (stable only to ~523 K, ' + CRYSTALS + '). Additives '
        '(same review, 3.1): SiO2 1-1.8 wt% "to improve the coercivity" (Kobayashi 2013); small SiO2 additions '
        '"suppress ferrite grain growth"; CaO "promotes densification" but causes grain growth that lowers coercivity.'),
         requires=[_req('temperature', 'range', 1100.0, 1350.0, 'C', source=_q(
                       JPD, '2.2 "Hexaferrites are generally sintered between 1100 C and 1350 C"; 3.1 Stuijts "tested '
                            'sintering temperatures ranging from 1250 C to 1340 C"')),
                   _req('pressure', 'none', source=DEFINITION),
                   _req('atmosphere', 'range', unit='', why='atmosphere: not stated in the review')],
         kind='kiln'),
]

# ---- machine figures ------------------------------------------------------------------------------------------

FORCE_KEYS = ('press_force', 'main_cylinder_force', 'compression_force')
PRESSURE_KEYS = ('platen_pressure', 'die_pressure')
TEMPERATURE_KEYS = ('max_platen_temperature', 'max_die_temperature', 'max_temperature', 'max_furnace_temperature')
#: kN per unit. 'ton' is absent on purpose (ambiguous).
_FORCE_KN = {'kn': 1.0, 'n': 1e-3, 'mn': 1e3, 'short tons': 0.90718474 * G0, 'short ton': 0.90718474 * G0,
             't': G0, 'tonne': G0, 'tonnes': G0, 'tf': G0, 'kgf': G0 * 1e-3}
_PRESSURE_MPA = {'mpa': 1.0, 'kpa': 1e-3, 'pa': 1e-6, 'gpa': 1e3, 'bar': 0.1, 'psi': 0.00689475729}


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _celsius(v, unit):
    u = (unit or '').strip().lower().replace('°', '')
    return v if u in ('c', 'degc') else (v - 273.15 if u == 'k' else None)


def machine_figures(limits):
    """The press figures of one capability's limit rows: force_kn, pressure_mpa, temperature_c and text keys, each
    with the limit name it came from; figures in an unconvertible unit are listed in `unconverted`."""
    out = dict(texts={}, unconverted=[])
    for r in limits:
        key, unit, name = _g(r, 'key'), (_g(r, 'unit', '') or ''), _g(r, 'name')
        if (_g(r, 'basis', '') or '') == 'undetermined':
            continue
        if (_g(r, 'kind') or 'value') == 'text':
            out['texts'][key] = (_g(r, 'text_value', ''), name)
            continue
        v = _g(r, 'high') if _g(r, 'kind') == 'range' else _g(r, 'value')
        if key in FORCE_KEYS:
            f = _FORCE_KN.get(unit.strip().lower())
            if f is None:
                out['unconverted'].append('%s (%s %s: unit is ambiguous or unknown)' % (name, v, unit))
            elif 'force_kn' not in out or v * f > out['force_kn'][0]:
                out['force_kn'] = (v * f, name)
        elif key in PRESSURE_KEYS:
            f = _PRESSURE_MPA.get(unit.strip().lower())
            if f is None:
                out['unconverted'].append('%s (%s %s)' % (name, v, unit))
            else:
                out['pressure_mpa'] = (v * f, name)
        elif key in TEMPERATURE_KEYS:
            c = _celsius(v, unit)
            if c is None:
                out['unconverted'].append('%s (%s %s)' % (name, v, unit))
            else:
                out['temperature_c'] = (c, name)
    return out


def die_area_cm2(force_kn, pressure_mpa):
    """Largest die face (cm2) on which a force reaches a pressure: F / P. Derived, ideal (no friction)."""
    return force_kn * 1e3 / (pressure_mpa * 1e6) * 1e4


def _check(req, fig):
    """One requirement against one machine: status met | partial | unmet | unknown | n/a, with why."""
    k, kind = req['key'], req['kind']
    if kind == 'none':
        return dict(status='n/a', why='no constraint')
    if not req['held']:
        return dict(status='unknown', why='requirement not held: ' + req['why'])
    if k == 'temperature' and kind == 'oneof':
        return dict(status='met', why='a press works at ambient')
    if k == 'temperature':
        if 'temperature_c' not in fig:
            return dict(status='unknown', why='machine states no maximum temperature')
        t, src = fig['temperature_c']
        st = 'met' if t >= req['high'] else ('partial' if t >= req['low'] else 'unmet')
        return dict(status=st, why='max %.0f C (%s) vs %.0f-%.0f C' % (t, src, req['low'], req['high']))
    if k == 'pressure':
        if 'force_kn' in fig:
            f, src = fig['force_kn']
            return dict(status='met', why='%.2f kN (%s): die up to %.2f cm2 at %.0f MPa, %.2f cm2 at %.0f MPa (derived '
                                          'F/P)' % (f, src, die_area_cm2(f, req['low']), req['low'],
                                                    die_area_cm2(f, req['high']), req['high']),
                        die_area_cm2=[die_area_cm2(f, req['low']), die_area_cm2(f, req['high'])])
        if 'pressure_mpa' in fig:
            p, src = fig['pressure_mpa']
            st = 'met' if p >= req['high'] else ('partial' if p >= req['low'] else 'unmet')
            return dict(status=st, why='%.3g MPa over its platen (%s), no force held' % (p, src))
        return dict(status='unknown', why='machine states no force or pressure' + (
            '; not converted: ' + '; '.join(fig['unconverted']) if fig['unconverted'] else ''))
    if kind == 'oneof':
        if k not in fig['texts']:
            return dict(status='unknown', why='machine states no %s' % k)
        v, src = fig['texts'][k]
        return dict(status='met' if v in req['text'] else 'unmet', why='%s = %r (%s)' % (k, v, src))
    if k not in fig:
        return dict(status='unknown', why='machine states no %s' % k)
    return dict(status='unknown', why='no rule for %s' % k)


def _is_press(fig):
    return 'force_kn' in fig or 'pressure_mpa' in fig or any('force' in u for u in fig['unconverted'])


def coverage(capabilities, limits):
    """Every tier against every press (for the kiln: every machine with a stated maximum temperature that is not a
    press).
    Returns [{tier, label, gaps: [named requirement gaps], machines: [...], met_by: [...], verdict}]."""
    by_cap = {}
    for r in limits:
        by_cap.setdefault(_g(r, 'capability_ref'), []).append(r)
    figs = {_g(c, 'name'): machine_figures(by_cap.get(_g(c, 'name'), [])) for c in capabilities}
    refs = {_g(c, 'name') for c in capabilities if _g(c, 'reference', False)}
    out = []
    for t in TIERS:
        gaps = ['%s: %s' % (r['key'], r['why']) for r in t['requires'] if not r['held']]
        rows = []
        for name, fig in sorted(figs.items()):
            if not (('temperature_c' in fig and not _is_press(fig)) if t.get('kind') == 'kiln' else _is_press(fig)):
                continue
            checks = {r['key']: _check(r, fig) for r in t['requires']}
            sts = [c['status'] for c in checks.values() if c['status'] != 'n/a']
            st = ('met' if sts and all(s == 'met' for s in sts) else
                  'unmet' if 'unmet' in sts else 'partial' if 'partial' in sts else 'unknown')
            rows.append(dict(capability=name, status=st, checks=checks, reference=name in refs))
        met = [r['capability'] for r in rows if r['status'] == 'met']
        if met and not gaps:
            verdict = 'met'
        elif not rows:
            gaps.append('machine: no open machine with the figures this tier needs')
            verdict = 'gap'
        else:
            verdict = 'gap'
        out.append(dict(tier=t['name'], label=t['label'], use=t['use'], gaps=gaps, machines=rows, met_by=met,
                        verdict=verdict))
    return out


# ---- reference machines: outside designs (no capability, openmachines selftest 16), cited figures only -------------

FAST = 'other:fast-open-hot-sheet-press'
_SRC_FAST = 'https://pmc.ncbi.nlm.nih.gov/articles/PMC11647965/ (read 2026-12-22)'
_SRC_FAST_EPMC = 'Europe PMC full text of PMC11647965 (read 2026-12-22)'
#: Derived: the stand-alone jack's stated "4 tons (3628 kg)" x standard gravity = 35.58 kN.
FAST_FORCE_KN = 3628.0 * G0 / 1000.0


def _ref(project, group, key, value=None, unit='', text='', source='', basis='cited', notes=''):
    return dict(name='%s:%s:%s' % (project, group, key), capability_ref=project, group=group, key=key,
                kind='text' if text else 'value', value=value, unit=unit, text_value=text, basis=basis,
                source=source, notes=notes, reference=True)


#: The FAST press (HardwareX 2024;19:e00566), stand-alone 4-ton bottle-jack build. A polymer press, never tested on
#: metal powders; no vacuum or inert atmosphere is stated. The low end of its range is "Room Temperature", not held.
REFERENCE_LIMITS = [
    _ref(FAST, 'scale', 'max_platen_temperature', 350.0, 'C',
         source=_SRC_FAST + ': Table 1 "PID control, Room Temperature \u2013 350 \u00b0C"'),
    _ref(FAST, 'dimension', 'platen_area', 929.0, 'cm2',
         source=_SRC_FAST + ': Table 1 "12in x 12in (929 cm2) pressing surface"'),
    _ref(FAST, 'force-torque', 'platen_pressure', 0.38, 'MPa',
         source=_SRC_FAST_EPMC + ': 6.1.2 "Pressures up to 0.38 MPa are reached in the standalone press."'),
    _ref(FAST, 'force-torque', 'press_force', round(FAST_FORCE_KN, 2), 'kN', basis='derived',
         source='derived from ' + _SRC_FAST + ': Table 1 "4 tons (3628 kg), bottle jack limiting as an independent '
                'machine"',
         notes='3628 kg x 9.80665 m/s2 = 35.58 kN; over 929 cm2 = 0.383 MPa, matching the stated 0.38 MPa.'),
    _ref(FAST, 'material', 'heating', text='heated platens',
         source=_SRC_FAST + ': "four 125 W Mica insulated steel strip heaters"'),
]
REFERENCE_MACHINES = [dict(name=FAST, reference=True)]


def from_seed():
    from openmachines import openmachines_seed as s
    return coverage(s.SEED_OPEN_CAPABILITIES + s.SEED_OSE4_CAPABILITIES + REFERENCE_MACHINES,
                    s.SEED_OPEN_LIMITS + s.SEED_OSE4_LIMITS + REFERENCE_LIMITS)


def from_manager(manager):
    t = getattr(manager, 'objectTables', None) or {}

    def rows(cls):
        v = t.get(cls) or {}
        return list(v.values()) if isinstance(v, dict) else list(v)
    return coverage(rows('ManufacturingCapability') + REFERENCE_MACHINES, rows('ManufacturingLimit') + REFERENCE_LIMITS)


if __name__ == '__main__':
    for t in from_seed():
        print('%-40s %-5s met_by=%s' % (t['tier'], t['verdict'], t['met_by']))
        for g in t['gaps']:
            print('    gap', g)
        for m in t['machines']:
            print('    %-32s %-8s %s' % (m['capability'], m['status'],
                                       '; '.join('%s:%s' % (k, c['status']) for k, c in m['checks'].items())))
