"""
@module magnetics.custom.hybrid_bound

pms-1 (2026-12-22): the CEILING of an aligned hard-soft (exchange-spring) magnet, next to what has been measured.

A hard phase (a MagneticMaterialOption with b_sat_t and k1_mj_m3) and a soft phase (a B-H curve in engines/bh_curves,
its J_s) mixed at soft volume fraction f, both fully exchange-coupled and fully aligned:

  J_s(f)  = (1 - f) J_s,hard + f J_s,soft                 volume-averaged polarisation
  H_N(f)  = 2 (1 - f) K_1,hard / J_s(f)                   nucleation field with K_1,soft taken as 0
  J_r     = J_s(f) x density_fraction x alignment         the remanence a real part keeps (1 x 1 = ideal)
  H_c     = H_N(f) x coercivity_fraction                  the share of the ideal a real microstructure reaches
  (BH)max = J_r^2 / (4 mu0)          when H_c >= J_r / (2 mu0)     (straight recoil line, mu_rec = 1)
          = H_c (J_r - mu0 H_c)       otherwise                      (the knee cuts it)

At f = 0 the H_N line returns the hard phase's anisotropy field 2 K_1 / J_s, which checks the inputs against the cited
H_A. K_1,soft = 0 keeps H_N a LOWER bound on the ideal nucleation field (iron's own anisotropy is not held here). The
mixing and nucleation forms are those of Skomski & Coey, Phys. Rev. B 48, 15812 (1993): not an open source, so they
are stated as a model with their basis and the open restatement owed.

Regime edge: the coupling holds only when the soft regions are no thicker than about twice the hard phase's domain
wall width, pi sqrt(A / K_1). The exchange stiffness A is not held for any phase here, so that length is UNKNOWN and
every bound row says so. The measured counterpoint (opt-sfo-fe-dipolar-bonded: +2.8 % remanence, -34 % coercivity,
no exchange coupling) is reported alongside.
"""
import json
import math

MU0 = 4e-7 * math.pi
VERSION = 'pms-1'


def _props_of(manager, ref):
    """the properties_json of a MagneticMaterialOption, live row first, else the seed row: (props, None) | (None, why)"""
    from magnetics.custom.magnetic_composite import _named
    row = _named(manager, 'MagneticMaterialOption', ref) if manager is not None else None
    if row is None:
        from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS
        row = next((r for r in SEED_MATERIAL_OPTIONS if r['name'] == ref), None)
    if row is None:
        return None, 'no MagneticMaterialOption %r' % ref
    pj = row.get('properties_json') if isinstance(row, dict) else getattr(row, 'properties_json', '')
    return (json.loads(pj) if isinstance(pj, str) and pj else (pj or {})), None


def _v(props, key):
    e = (props or {}).get(key)
    return float(e['value']) if isinstance(e, dict) and e.get('value') is not None else None


def _floats(text, what):
    try:
        out = [float(x) for x in str(text).replace(';', ',').split(',') if str(x).strip()]
    except ValueError:
        return None, '%s is not a list of numbers: %r' % (what, text)
    return (out, None) if out else (None, '%s is empty' % what)


def _one(text, what, lo, hi):
    try:
        x = float(text)
    except (TypeError, ValueError):
        return None, '%s is not a number: %r' % (what, text)
    return (x, None) if lo <= x <= hi else (None, '%s %g is outside %g..%g' % (what, x, lo, hi))


def bh_max(j_r, h_c):
    """(BH)max J/m3 of a straight recoil line (mu_rec = 1) from J_r (T), cut at the knee H_c (A/m)"""
    if h_c >= j_r / (2 * MU0):
        return j_r ** 2 / (4 * MU0)
    return h_c * (j_r - MU0 * h_c)


def bound(manager, hard, soft_curve, fractions, density_fraction, alignment, coercivity_fraction, measured=''):
    """the hybrid ceiling over soft fractions; every input is a parameter or a row, nothing assumed silently"""
    from materialsScience.engines.bh_curves import CURVES
    props, why = _props_of(manager, hard)
    if props is None:
        return dict(ok=False, error=why)
    j_h, k1 = _v(props, 'b_sat_t'), _v(props, 'k1_mj_m3')
    miss = [k for k, x in (('b_sat_t', j_h), ('k1_mj_m3', k1)) if x is None]
    if miss:
        return dict(ok=False, error='%s holds no %s: the bound needs both' % (hard, miss))
    k1 *= 1e6
    soft = CURVES.get(soft_curve)
    if not soft or not soft.get('J_s_T'):
        return dict(ok=False, error='no B-H curve %r with a J_s (engines/bh_curves: %s)' % (
            soft_curve, ', '.join(k for k, c in CURVES.items() if c.get('J_s_T'))))
    j_s = float(soft['J_s_T'])
    fs, err = _floats(fractions, 'fractions')
    if err:
        return dict(ok=False, error=err)
    if any(not 0 <= f < 1 for f in fs):
        return dict(ok=False, error='every soft fraction must lie in 0..1 (exclusive of 1): %s' % fs)
    knobs = {}
    for name, text in (('density_fraction', density_fraction), ('alignment', alignment),
                       ('coercivity_fraction', coercivity_fraction)):
        knobs[name], err = _one(text, name, 0.0, 1.0)
        if err:
            return dict(ok=False, error=err)
    rows = []
    for f in fs:
        js = (1 - f) * j_h + f * j_s
        h_n = 2 * (1 - f) * k1 / js
        j_r = js * knobs['density_fraction'] * knobs['alignment']
        h_c = h_n * knobs['coercivity_fraction']
        rows.append(dict(soft_fraction=f, j_s_t=round(js, 4), h_n_ka_m=round(h_n / 1e3, 1),
                         j_r_t=round(j_r, 4), h_c_ka_m=round(h_c / 1e3, 1),
                         bh_max_kj_m3=round(bh_max(j_r, h_c) / 1e3, 2),
                         knee_limited=h_c < j_r / (2 * MU0)))
    base = next((r for r in rows if r['soft_fraction'] == 0), None)
    if base:
        for r in rows:
            r['gain_over_pure'] = round(r['bh_max_kj_m3'] / base['bh_max_kj_m3'], 3) if base['bh_max_kj_m3'] else None
    out = dict(ok=True, version=VERSION, hard=hard, soft_curve=soft_curve, soft_material=soft.get('material'),
               inputs=dict(j_s_hard_t=j_h, k1_hard_j_m3=k1, j_s_soft_t=j_s, **knobs,
                           sources=dict(hard={k: (props.get(k) or {}).get('note') for k in ('b_sat_t', 'k1_mj_m3')},
                                        soft=soft.get('source'))),
               anisotropy_field_check_ka_m=round(2 * k1 / j_h / 1e3, 1),
               rows=rows,
               regime=dict(
                   holds_when='soft regions no thicker than ~2 x the hard domain-wall width pi sqrt(A/K1), in direct '
                              'atomic contact with the hard grains, both phases aligned',
                   wall_width='UNKNOWN: the exchange stiffness A is not held for %s' % hard,
                   k1_soft='taken as 0 (not held): H_N is a lower bound on the ideal nucleation field',
                   recoil='mu_rec = 1 (straight recoil line) assumed for the energy product'),
               based_on=dict(document='Skomski & Coey, Phys. Rev. B 48, 15812 (1993)',
                             where='the volume-averaged polarisation and the nucleation field of an aligned '
                                   'exchange-coupled hard-soft composite',
                             source='non-open paper: the equations are used, no text or data copied',
                             assumptions='ideal coupling, K_1,soft = 0, mu_rec = 1, the knobs given',
                             why_estimate='no open restatement of the two-phase nucleation field is held',
                             replace_with='an open (CC BY) restatement, or a micromagnetic run on the planar engine',
                             statement='a ceiling, never a prediction: what the physics allows when the microstructure '
                                       'is perfect'))
    if measured:
        mp, why = _props_of(manager, measured)
        out['measured'] = dict(option=measured, j_r_t=_v(mp, 'b_r_t'), h_c_ka_m=_v(mp, 'h_c_ka_m'),
                               bh_max_kj_m3=(round(bh_max(_v(mp, 'b_r_t'), _v(mp, 'h_c_ka_m') * 1e3) / 1e3, 2)
                                             if mp and _v(mp, 'b_r_t') and _v(mp, 'h_c_ka_m') else None),
                               basis='the row as measured (bh_max: the same straight-line formula on its J_r and H_c)'
                               ) if mp else dict(option=measured, error=why)
    return out


def hybrid_bound_analysis(manager=None, hard='', soft_curve='', fractions='', density_fraction='',
                          alignment='', coercivity_fraction='', measured='', **_):
    """AnalysisDefinition entry: every parameter is required (rows and knobs, no hidden defaults)"""
    missing = [k for k, v in (('hard', hard), ('soft_curve', soft_curve), ('fractions', fractions),
                              ('density_fraction', density_fraction), ('alignment', alignment),
                              ('coercivity_fraction', coercivity_fraction)) if v in ('', None)]
    if missing:
        return dict(ok=False, error='missing parameter(s): %s' % ', '.join(missing))
    return bound(manager, hard, soft_curve, fractions, density_fraction, alignment, coercivity_fraction, measured)


SEED_HYBRID_ANALYSES = [dict(
    name='magnetics-hybrid-bound', domain='magnetics',
    callable_ref='magnetics.custom.hybrid_bound:hybrid_bound_analysis',
    description='The ceiling of an aligned, exchange-coupled hard-soft magnet over soft-phase fractions (Skomski-Coey '
                'mixing + nucleation, K_1,soft = 0), with real-part knobs and the measured hybrid alongside.',
    params_json=json.dumps({
        'hard': 'MagneticMaterialOption with b_sat_t + k1_mj_m3 (e.g. opt-srfe12o19)',
        'soft_curve': 'engines/bh_curves curve with J_s (e.g. frohlich-fe-pure)',
        'fractions': 'comma list of soft volume fractions 0..1 (include 0 for the gain column)',
        'density_fraction': '0..1, 1 = fully dense', 'alignment': '0..1 (M_r/M_s), 1 = fully aligned',
        'coercivity_fraction': '0..1 of the ideal nucleation field a real microstructure reaches',
        'measured': "optional MagneticMaterialOption to report alongside (e.g. opt-sfo-fe-dipolar-bonded)"}),
    enabled=True, is_prior=True, provenance_id=VERSION,
    notes='pms-1 2026-12-22: Dustin asked to hybridise SRM and PM materials, aligned, with nanocomposite properties')]
