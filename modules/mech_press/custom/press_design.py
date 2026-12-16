"""
@module mech_press.custom.press_design

arc mfd, slice mfd-4 (MECH_FAULT_DERIVATION_PLAN section 6, D-mfd-5, Dustin 2026-12-11: "both electric and by hand
solutions that can solve large press cases"): a heated hydraulic panel press for binderless plant composites, checked
(press_check) or generated as a family over panel sizes and drives (press_family). Every number is a datasheet row
(MechPressComponent), a core material value, a cited limit (_shared.LIMITS) or a stated knob (_shared.KNOBS); anything
else is a named gap and its check reads unknown, never a pass.

Force       F = p X Y (N, MPa x mm^2). Stacked openings share the same force through one frame.
Cylinders   p_sys = F / (n A); passes when p_sys x relief_margin <= rated (room for a relief above working).
Relief      set (stated, or the pump's own) <= the lowest-rated part (Enerpac L4215) and >= p_sys x relief_margin.
Hose        working rating >= relief set (burst = 4 x working by construction). Gauge: p_sys <= 0.75 full scale.
Hand drive  handle force at p_sys = rated effort x p_sys / rated pressure (lever pump: linear) <= 200 N; strokes =
            A_total x travel / displacement per stage (approach on stage 1, compaction on stage 2) <= the strokes knob;
            oil moved <= the pump's usable oil.
Electric    time = oil volume / flow (approach on the low-pressure flow, compaction on the flow at rated pressure,
            conservative); 50 Hz flow = 5/6 of 60 Hz (the sheet's own statement); duty cycle not published: unknown.
Oil heat    trapped oil (rigid bound, 17 bar/K): relief opens after (set - p_sys) / 17 K of warming; a hand drive with
            no top-up drops below the process minimum after (p_sys - p_min) / 17 K of cooling. Oil temperature over
            the hold is not modelled: needs-check with the condition stated.
Frame       tie rods: sigma = F / (n A_s), A_s = pi/4 (d - 0.9382 P)^2 (ISO 898-1) <= yield / rod_yield_factor
            (knob); rod fatigue: no detail category for threaded rods held -> unknown. Crosshead: solid plate B x h
            over the rod span L, F spread over the panel X (Roark, jig_generation merge_press.caul_beam): sigma <=
            yield, and <= the AASHTO category A threshold (infinite life, long-term limits are hard), deflection <=
            0.15 mm/m x L (bed norm) for platen parallelism. Cylinder point loads are spread uniformly here (stated).
Heat path   insulation board max continuous temperature >= platen; board stress = p (board at least the panel) <= its
            hot compressive strength at a temperature >= the platen's; the cylinder side must shed q = lambda (T - 65)
            / t per m^2 to stay <= 65 C (Enerpac): with no cooling stated this is unknown, with cooling needs-check.
Safety      platen guidance (unguided: the tilt goes into cylinders with no published side-load capacity: fails;
            guided: the guides' moment F e is not held: needs-check); stop bars (a cylinder is never a spacer:
            without bars, fails); degassing >= 30 s and opening >= 5 s, needs-check above a 560 mm panel (steam
            pressure grows with panel size, no degas time held there).
"""
import math

from polariNoCode.analysis_calls import read_only

from mech_press.objects.press._shared import ISO_COARSE_PITCH, KNOBS, LIMITS, VERDICTS

_FIELDS = ('panel_x_mm', 'panel_y_mm', 'pressure_MPa', 'pressure_min_MPa', 'temperature_C', 'hold_min', 'openings',
           'drive', 'pump_ref', 'cylinder_ref', 'cylinder_count', 'relief_set_bar', 'hose_working_bar',
           'gauge_full_scale_bar', 'approach_mm', 'compaction_mm', 'mains_hz', 'frame_material', 'rod_count',
           'rod_d_mm', 'rod_pitch_mm', 'rod_span_x_mm', 'crosshead_width_mm', 'crosshead_h_mm', 'insulation_ref',
           'insulation_mm', 'cylinder_side_cooling', 'guided', 'eccentricity_mm', 'stop_bars', 'degas_s', 'open_s',
           'heater_W_cm2', 'cycles_per_day')
_GAUGES = (100.0, 160.0, 250.0, 400.0, 600.0, 1000.0, 1600.0)   # EN 837-1 range series (bar)


def _g(r, k, d=''):
    v = r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)
    return d if v is None else v


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v > 0 else None


def _yes(x):
    return x in (True, 1, '1', 'true', 'True', 'yes')


def _rows(manager, cls):
    # the seed components only offline or where the node has no MechPressComponent table; an emptied table stays empty
    tables = getattr(manager, 'objectTables', None) if manager is not None else None
    if cls != 'MechPressComponent' or (tables is not None and cls in tables):
        return list(((tables or {}).get(cls) or {}).values())
    from mech_press.mech_press_components import SEED_PRESS_COMPONENTS
    return SEED_PRESS_COMPONENTS


def _part(manager, name):
    return next((r for r in _rows(manager, 'MechPressComponent') if _g(r, 'name') == name), None)


def _worst(vs):
    return min(vs, key=VERDICTS.index) if vs else 'unknown'


def _c(verdict, **kw):
    return dict(verdict=verdict, **{k: v for k, v in kw.items() if v is not None})


class _Led:
    """thin wrapper over mech's Ledger: limits and knobs recorded with their sources."""

    def __init__(self):
        from mech.custom.beam_strategy_study import Ledger
        self.led = Ledger()

    def lim(self, key):
        v, unit, src = LIMITS[key]
        return self.led.read('limit.' + key, v, unit, 'cited', src)

    def knob(self, key):
        v, unit, why = KNOBS[key]
        return self.led.knob('knob.' + key, v, unit, why)


def _material(manager, L, mat, prop):
    if manager is None or not mat:
        return L.led.gap('frame.' + prop, 'no manager or no frame_material')
    from mech.custom.beam_strategy_study import read_material
    return read_material(manager, L.led, 'frame', mat, prop)


def _fatigue_A(manager, L, mat):
    """AASHTO category A threshold (MPa) held on the frame material, exact condition only (clinch_cframe pattern)."""
    if manager is None or not mat:
        return None
    from materialsScience import material_view as mv
    cond = 'aashto-detail-A'
    t_ = mv.value(manager, mat, 'fatigueThreshold', condition=cond)
    if not (t_ and t_.get('condition') == cond and t_.get('value')):
        L.led.gap('frame.fatigueThreshold@A', '%s holds no AASHTO category A threshold' % mat, required=False)
        return None
    return L.led.read('frame.fatigueThreshold@A', t_['value'] / 1e6, 'MPa', t_.get('basis'), t_.get('source'),
                      material=mat, prop='fatigueThreshold', condition=cond)


def _stress_area(d, P):
    return math.pi / 4.0 * (d - 0.9382 * P) ** 2


def _crosshead(F, L_mm, X, B, h, E):
    from jig_generation.custom.merge_press import caul_beam
    I = B * h ** 3 / 12.0
    return caul_beam(F, L_mm, min(X, L_mm), E, I, h / 2.0)


def check_design(manager, d):
    """the checks of one press design dict (see the module doc) -> dict(verdict, checks, force, gaps ...)."""
    L = _Led()
    n = lambda k: _num(_g(d, k))                            # noqa: E731
    X, Y, p = n('panel_x_mm'), n('panel_y_mm'), n('pressure_MPa')
    if not (X and Y and p):
        return dict(ok=False, error='panel_x_mm, panel_y_mm and pressure_MPa are needed')
    F = p * X * Y
    ch = {}
    margin, defl_norm = L.lim('relief_margin'), L.lim('crosshead_defl_mm_per_m')
    cyl, pump = _part(manager, _g(d, 'cylinder_ref')), _part(manager, _g(d, 'pump_ref'))
    nc = int(n('cylinder_count') or 0)
    A_cm2 = p_sys = None
    # -- cylinders
    if cyl is None or not nc or not _num(_g(cyl, 'area_cm2')):
        ch['cylinders'] = _c('unknown', why='no cylinder row / count / area')
    else:
        A_cm2 = nc * _num(_g(cyl, 'area_cm2'))
        p_sys = F / (A_cm2 * 100.0) * 10.0                  # bar
        rated = _num(_g(cyl, 'max_bar'))
        v = 'passes' if p_sys * margin <= rated else ('needs-check' if p_sys <= rated else 'fails')
        ch['cylinders'] = _c(v, count=nc, total_area_cm2=round(A_cm2, 1), p_sys_bar=round(p_sys, 1),
                             rated_bar=rated, capacity_kN=round(A_cm2 * rated / 100.0, 1),
                             why=None if v == 'passes' else 'working pressure leaves no room for a relief below the '
                                                             'rating' if v == 'needs-check' else 'over the rating')
    # -- relief, hose, gauge
    rated_parts = [x for x in (_num(_g(cyl, 'max_bar')) if cyl else None, _num(_g(pump, 'max_bar')) if pump else None,
                               n('hose_working_bar')) if x]
    lowest = min(rated_parts) if rated_parts else None
    rset = n('relief_set_bar') or (_num(_g(pump, 'relief_bar')) if pump else None)
    if p_sys is None:
        ch['relief'] = _c('unknown', why='no working pressure (cylinders unknown)')
    elif not rset:
        ch['relief'] = _c('fails', why='no relief stated: nothing limits the pressure (over-pressure unguarded)')
    else:
        v = ('fails' if (lowest and rset > lowest) or rset < p_sys else
             'needs-check' if rset < p_sys * margin else 'passes')
        ch['relief'] = _c(v, set_bar=rset, p_sys_bar=round(p_sys, 1), lowest_rated_bar=lowest,
                          why={'fails': 'set above the lowest-rated part, or below working',
                               'needs-check': 'set within 10 % of working: may crack in normal running'}.get(v))
    hw = n('hose_working_bar')
    if not hw or not rset:
        ch['hose'] = _c('unknown', why='hose working rating or relief set not stated')
    else:
        ch['hose'] = _c('passes' if hw >= rset else 'fails', working_bar=hw, burst_bar=hw * L.lim('hose_burst_ratio'),
                        relief_bar=rset)
    fs = n('gauge_full_scale_bar')
    if not fs or p_sys is None:
        ch['gauge'] = _c('unknown', why='no gauge full scale stated')
    else:
        v = 'passes' if p_sys <= L.lim('gauge_max_fraction') * fs and (not rset or fs >= rset) else 'needs-check'
        ch['gauge'] = _c(v, full_scale_bar=fs, p_sys_bar=round(p_sys, 1))
    # -- drive
    drive = _g(d, 'drive')
    appr, comp = n('approach_mm'), n('compaction_mm')
    if drive == 'hand':
        if pump is None or _g(pump, 'kind') != 'hand-pump':
            ch['hand_force'] = _c('unknown', why='no hand-pump row')
        elif p_sys is None:
            ch['hand_force'] = _c('unknown', why='no working pressure')
        else:
            fmax, prat, frat = L.lim('hand_force_max_N'), _num(_g(pump, 'max_bar')), _num(_g(pump, 'handle_force_N'))
            if not (prat and frat):
                ch['hand_force'] = _c('unknown', why='pump row states no handle effort')
            else:
                f = frat * p_sys / prat
                ch['hand_force'] = _c('passes' if f <= fmax else 'fails', handle_N=round(f, 1), limit_N=fmax,
                                      p_at_limit_bar=round(prat * fmax / frat, 1))
        if pump is None or A_cm2 is None or not (appr and comp):
            ch['hand_strokes'] = _c('unknown', why='needs the pump, cylinders, approach_mm and compaction_mm')
        else:
            lp, hp = _num(_g(pump, 'lp_disp_cm3')), _num(_g(pump, 'hp_disp_cm3'))
            s_lp = A_cm2 * appr / 10.0 / lp if lp else None
            s_hp = A_cm2 * comp / 10.0 / hp if hp else None
            if s_lp is None or s_hp is None:
                ch['hand_strokes'] = _c('unknown', why='pump row states no stage displacement')
            else:
                k = L.knob('hand_strokes_max')
                tot = s_lp + s_hp
                ch['hand_strokes'] = _c('passes' if tot <= k else 'needs-check', total_strokes=math.ceil(s_lp) + math.ceil(s_hp),
                                        approach_strokes=math.ceil(s_lp),
                                        compaction_strokes=math.ceil(s_hp), knob_max=k,
                                        why=None if tot <= k else 'more strokes than the practical knob: possible, '
                                                                  'not practical')
    elif drive == 'electric':
        if pump is None or _g(pump, 'kind') != 'electric-pump' or A_cm2 is None or not (appr and comp):
            ch['electric_drive'] = _c('unknown', why='needs an electric-pump row, cylinders, approach_mm, '
                                                      'compaction_mm')
        else:
            hz, phz = n('mains_hz'), _num(_g(pump, 'flow_hz'))
            f = 5.0 / 6.0 if (hz == 50 and phz == 60) else 1.0
            lpf, hpf = (_num(_g(pump, 'flow_lp_l_min')) or 0) * f, (_num(_g(pump, 'flow_hp_l_min')) or 0) * f
            if not (lpf and hpf):
                ch['electric_drive'] = _c('unknown', why='pump row states no flows')
            else:
                ch['electric_drive'] = _c('passes', approach_min=round(A_cm2 * appr / 1e4 / lpf, 2),
                                          compaction_min=round(A_cm2 * comp / 1e4 / hpf, 2), motor_kW=_g(pump, 'motor_kW'),
                                          mains_hz=hz or phz, note=None if hz else 'mains frequency not stated: the '
                                                                                   'sheet\'s 60 Hz flows used')
        ch['pump_duty'] = _c('unknown', why='the pump maker publishes no duty cycle (ZE: none; PU: "intermittent")')
    else:
        ch['drive'] = _c('unknown', why='drive must be hand or electric')
    if pump is not None and A_cm2 is not None and appr and comp and _num(_g(pump, 'usable_oil_cm3')):
        oil = A_cm2 * (appr + comp) / 10.0
        ch['reservoir'] = _c('passes' if oil <= _num(_g(pump, 'usable_oil_cm3')) else 'fails', oil_cm3=round(oil),
                             usable_cm3=_g(pump, 'usable_oil_cm3'))
    # -- trapped oil temperature during the hold
    if p_sys is not None and rset:
        k = L.lim('oil_dpdt_bar_K')
        out = dict(warming_K_to_relief=round((rset - p_sys) / k, 2))
        pmin = n('pressure_min_MPa')
        if drive == 'hand':
            if pmin:
                out['cooling_K_to_process_min'] = round(p_sys * (1 - pmin / p) / k, 2)
            else:
                out['why'] = 'no pressure_min_MPa: the decay limit of a hand-held hold is not known'
        ch['oil_thermal'] = _c('needs-check' if (drive != 'hand' or pmin) else 'unknown',
                               note='rigid trapped-oil bound; the oil temperature over the hold is not modelled',
                               **out)
    # -- frame
    mat = _g(d, 'frame_material')
    E, fy = _material(manager, L, mat, 'youngsModulus'), _material(manager, L, mat, 'yieldStrength')
    nr, dr = int(n('rod_count') or 0), n('rod_d_mm')
    if not (nr and dr) or fy is None:
        ch['rods'] = _c('unknown', why='rod count / diameter or frame yield not known')
    else:
        P = n('rod_pitch_mm') or ISO_COARSE_PITCH.get(int(dr))
        if not P:
            ch['rods'] = _c('unknown', why='no thread pitch for %g mm' % dr)
        else:
            s = F / (nr * _stress_area(dr, P))
            lim = fy / L.knob('rod_yield_factor')
            ch['rods'] = _c('passes' if s <= lim else 'fails', stress_MPa=round(s, 1), limit_MPa=round(lim, 1),
                            rods=nr, d_mm=dr, pitch_mm=P)
    ch['rod_fatigue'] = _c('unknown', why='no AASHTO detail category for threaded rods in tension is held')
    Lx, B, h = n('rod_span_x_mm'), n('crosshead_width_mm'), n('crosshead_h_mm')
    thA = _fatigue_A(manager, L, mat)
    if not (Lx and B and h) or E is None or fy is None:
        ch['crosshead'] = _c('unknown', why='crosshead span / width / depth or frame E / yield not known')
    else:
        b = _crosshead(F, Lx, X, B, h, E)
        dl = defl_norm * Lx / 1000.0
        clim = fy / L.knob('crosshead_yield_factor')
        v = 'passes' if b['sigma_MPa'] <= clim and b['delta_mm'] <= dl else 'fails'
        ch['crosshead'] = _c(v, stress_MPa=round(b['sigma_MPa'], 1), yield_MPa=fy, limit_MPa=round(clim, 1),
                             deflection_mm=round(b['delta_mm'], 3),
                             deflection_limit_mm=round(dl, 3), note='cylinder point loads spread over the panel')
        ch['crosshead_fatigue'] = (_c('unknown', why='no category A threshold held on %s' % mat) if thA is None else
                                   _c('passes' if b['sigma_MPa'] <= thA else 'fails',
                                      stress_range_MPa=round(b['sigma_MPa'], 1), threshold_MPa=round(thA, 1),
                                      note='0 -> F each cycle; infinite life below the threshold'))
    # -- heat path
    T = n('temperature_C')
    ins, ti = _part(manager, _g(d, 'insulation_ref')), n('insulation_mm')
    if ins is None or not T:
        ch['insulation_temp'] = _c('unknown', why='no insulation row or platen temperature')
        ch['insulation_strength'] = _c('unknown', why='no insulation row or platen temperature')
    else:
        tmax = _num(_g(ins, 'max_temp_C'))
        ch['insulation_temp'] = (_c('unknown', why='board states no max temperature') if not tmax else
                                 _c('passes' if T <= tmax else 'fails', platen_C=T, board_max_C=tmax))
        cs, at = _num(_g(ins, 'compressive_hot_MPa')), _num(_g(ins, 'compressive_at_C'))
        if not cs:
            ch['insulation_strength'] = _c('unknown', why='no hot compressive strength held for the board')
        elif at and at < T:
            ch['insulation_strength'] = _c('needs-check', stress_MPa=p, strength_MPa=cs, at_C=at,
                                           why='strength held only at %g C, below the platen' % at)
        else:
            ch['insulation_strength'] = _c('passes' if p <= cs else 'fails', stress_MPa=p, strength_MPa=cs, at_C=at)
    lam = _num(_g(ins, 'conductivity_W_mK')) if ins is not None else None
    if not (T and ti and lam):
        ch['hydraulic_side_temp'] = _c('unknown', why='board conductivity, thickness or platen temperature not known')
    else:
        lim = L.lim('oil_limit_C')
        q = lam * (T - lim) / (ti / 1000.0)
        Q = q * X * Y / 1e6
        cool = _g(d, 'cylinder_side_cooling') or 'none'
        ch['hydraulic_side_temp'] = _c('unknown' if cool == 'none' else 'needs-check', flux_W_m2=round(q),
                                       heat_W=round(Q, 1), cooling=cool, oil_limit_C=lim,
                                       why='the cylinder side must shed this heat to stay <= %g C; %s' % (
                                           lim, 'no cooling stated' if cool == 'none' else 'cooling not modelled'))
    hw2 = n('heater_W_cm2')
    if hw2:
        ch['heaters'] = _c('passes', W_per_platen=round(hw2 * X * Y / 100.0),
                           W_total=round(hw2 * X * Y / 100.0 * 2 * int(n('openings') or 1)),
                           note='two heated faces per opening; heat-up time not modelled')
    # -- safety practice
    e = n('eccentricity_mm') or 0.0
    ch['eccentric_load'] = (_c('needs-check', moment_kNm=round(F * e / 1e6, 2),
                               why='the guides\' moment capacity is not held') if _yes(_g(d, 'guided')) else
                            _c('fails', why='unguided platen: any tilt goes into cylinders that publish no side-load '
                                            'capacity (Enerpac RC)'))
    ch['over_closure'] = (_c('passes', note='stop bars set the thickness') if _yes(_g(d, 'stop_bars')) else
                          _c('fails', why='no stop bars: the cylinder would be the thickness stop (never a spacer, '
                                          'Enerpac L4215)'))
    dg, op = n('degas_s') or 0.0, n('open_s') or 0.0
    if dg < L.lim('degas_min_s') or op < L.lim('open_min_s'):
        ch['steam'] = _c('fails', degas_s=dg, open_s=op, why='degassing or slow opening shorter than the cited minimum')
    elif max(X, Y) > L.lim('steam_ref_panel_mm'):
        ch['steam'] = _c('needs-check', degas_s=dg, open_s=op,
                         why='panel larger than the steam reference; peak steam pressure grows with size (Cai 2009)')
    else:
        ch['steam'] = _c('passes', degas_s=dg, open_s=op)
    gaps = L.led.gaps()
    return dict(ok=True, verdict=_worst([c['verdict'] for c in ch.values()]), force_kN=round(F / 1000.0, 1),
                force_tf=round(F / 9806.65, 1), checks=ch, gaps=gaps)


@read_only
def press_check(manager=None, design='', **inline):
    """mpress-check: one MechPressDesign row (by name), or the fields given inline."""
    row = next((r for r in _rows(manager, 'MechPressDesign') if _g(r, 'name') == design), None) if design else None
    if design and row is None:
        return dict(ok=False, error='no MechPressDesign %r' % design)
    d = {k: _g(row, k) for k in _FIELDS} if row is not None else {k: v for k, v in inline.items() if k in _FIELDS}
    out = check_design(manager, d)
    if out.get('ok'):
        out['design'] = design or 'inline'
    return out


# ---------------------------------------------------------------- the family generator
#: what the generator states when the caller does not (each reported with its reason)
GEN = dict(approach_mm=(30.0, 'stated travel before the mat takes load'),
           compaction_mm=(20.0, 'stated compaction travel (research notes example)'),
           insulation_mm=(25.0, 'board thickness used in the research notes heat estimate'),
           degas_s=(60.0, 'inside the 30-120 s degassing band of the research notes'),
           open_s=(10.0, 'slow opening 5-10 s (US6849322)'),
           heater_W_cm2=(1.25, 'inside the 1.0-1.5 W/cm2 estimate for 160-220 C (notes section 5)'),
           cylinder_side_cooling=('water-cooled-bolster', 'notes section 4: insulation alone does not hold 65 C'),
           guided=(True, 'a guided moving platen'), stop_bars=(True, 'thickness bars'),
           close_time_max_min=(5.0, 'KNOB: pick the smallest electric pump compacting within this time'))
_MAX_CYL = 9


def _gauge(p_sys, rset):
    return next((fs for fs in _GAUGES if fs >= rset and p_sys <= LIMITS['gauge_max_fraction'][0] * fs), _GAUGES[-1])


def generate(manager, X, Y, p, drive, T=200.0, openings=1, frame_material='steel-s355', pressure_min_MPa=0.0):
    """size one press: cylinders and pump from the rows, relief / hose / gauge from the rating, tie rods and crosshead
    from the frame material; returns the design dict (or an error naming what could not be sized)."""
    F = p * X * Y
    cyls = [c for c in _rows(manager, 'MechPressComponent') if _g(c, 'kind') == 'cylinder']
    pumps = [q for q in _rows(manager, 'MechPressComponent') if _g(q, 'kind') == ('hand-pump' if drive == 'hand'
                                                                                 else 'electric-pump')]
    fmax = LIMITS['hand_force_max_N'][0]
    need_c = ('max_bar', 'area_cm2')
    need_q = ('max_bar', 'handle_force_N', 'lp_disp_cm3', 'hp_disp_cm3') if drive == 'hand' else \
        ('max_bar', 'flow_hp_l_min', 'motor_kW')
    skipped = ['%s (no %s)' % (_g(x, 'name'), ', '.join(k for k in keys if not _num(_g(x, k))))
               for rows_, keys in ((cyls, need_c), (pumps, need_q)) for x in rows_
               if not all(_num(_g(x, k)) for k in keys)]
    cyls = [c for c in cyls if all(_num(_g(c, k)) for k in need_c)]
    pumps = [q for q in pumps if all(_num(_g(q, k)) for k in need_q)]
    best = None
    for c in cyls:
        for q in pumps:
            pa = min(_num(_g(c, 'max_bar')), _num(_g(q, 'max_bar'))) / LIMITS['relief_margin'][0]
            if drive == 'hand':
                pa = min(pa, _num(_g(q, 'max_bar')) * fmax / _num(_g(q, 'handle_force_N')))
            nc = math.ceil(F / (_num(_g(c, 'area_cm2')) * 100.0 * pa / 10.0))
            A = nc * _num(_g(c, 'area_cm2'))
            if drive == 'hand':
                cost = A * GEN['approach_mm'][0] / 10 / _num(_g(q, 'lp_disp_cm3')) + \
                    A * GEN['compaction_mm'][0] / 10 / _num(_g(q, 'hp_disp_cm3'))
            else:
                t = A * GEN['compaction_mm'][0] / 1e4 / _num(_g(q, 'flow_hp_l_min'))
                cost = _num(_g(q, 'motor_kW')) + (1000.0 if t > GEN['close_time_max_min'][0] else 0.0)
            key = (nc > _MAX_CYL, cost, nc)
            if best is None or key < best[0]:
                best = (key, c, q, nc)
    if best is None:
        return dict(ok=False, error='no cylinder / %s pump rows' % drive + (
            '; skipped for missing numbers: %s' % '; '.join(skipped) if skipped else ''))
    (_, c, q, nc) = best
    rset = min(_num(_g(c, 'max_bar')), _num(_g(q, 'max_bar')))
    p_sys = F / (nc * _num(_g(c, 'area_cm2')) * 100.0) * 10.0
    # frame: four tie rods, smallest ISO size within yield / factor; crosshead depth by stress, fatigue, deflection
    L = _Led()
    E, fy = _material(manager, L, frame_material, 'youngsModulus'), _material(manager, L, frame_material,
                                                                              'yieldStrength')
    d = dict(panel_x_mm=X, panel_y_mm=Y, pressure_MPa=p, pressure_min_MPa=pressure_min_MPa, temperature_C=T,
             openings=openings, drive=drive, pump_ref=_g(q, 'name'), cylinder_ref=_g(c, 'name'), cylinder_count=nc,
             relief_set_bar=rset, hose_working_bar=rset, gauge_full_scale_bar=_gauge(p_sys, rset),
             frame_material=frame_material, rod_count=4, mains_hz=50.0 if drive == 'electric' else 0.0,
             insulation_ref='press-part:glastherm-ht250m' if T <= 250 else 'press-part:glastherm-ht300',
             eccentricity_mm=0.0, crosshead_width_mm=Y + 100.0)
    d.update({k: v[0] for k, v in GEN.items() if k != 'close_time_max_min'})
    if fy is None or E is None:
        return dict(ok=False, error='frame material %r holds no E / yield' % frame_material, design=d)
    lim = fy / KNOBS['rod_yield_factor'][0]
    rod = next((dd for dd in sorted(ISO_COARSE_PITCH) if F / (4 * _stress_area(dd, ISO_COARSE_PITCH[dd])) <= lim), None)
    if rod is None:
        return dict(ok=False, error='no ISO coarse rod up to M100 carries %.0f kN in four rods' % (F / 1e3), design=d)
    d.update(rod_d_mm=float(rod), rod_pitch_mm=ISO_COARSE_PITCH[rod], rod_span_x_mm=X + 2 * max(60.0, 1.5 * rod))
    thA = _fatigue_A(manager, L, frame_material)
    cy = fy / KNOBS['crosshead_yield_factor'][0]
    sig_max = min(cy, thA) if thA else cy
    dl = LIMITS['crosshead_defl_mm_per_m'][0] * d['rod_span_x_mm'] / 1000.0
    h = 20.0
    while h <= 1000.0:
        b = _crosshead(F, d['rod_span_x_mm'], X, d['crosshead_width_mm'], h, E)
        if b['sigma_MPa'] <= sig_max and b['delta_mm'] <= dl:
            break
        h += 5.0
    d['crosshead_h_mm'] = h
    return dict(ok=True, design=d, stated={k: v[1] for k, v in GEN.items()}, skipped_rows=skipped)


def _parse_panels(text):
    out = []
    for tok in str(text or '').replace(' ', '').split(','):
        if 'x' in tok:
            a, b = tok.split('x', 1)
            if _num(a) and _num(b):
                out.append((float(a), float(b)))
    return out


def press_family(manager=None, panels='200x200,500x500,1000x1000', pressure_MPa=5.0, drives='hand,electric',
                 temperature_C=200.0, pressure_min_MPa=0.0, frame_material='steel-s355', write='no', **_):
    """mpress-family: one generated press per panel size x drive, each checked; write='yes' stores them as
    MechPressDesign rows (press:<x>x<y>-<drive>-<p>mpa)."""
    # a solution passes '' for inputs it was not given: restore the defaults
    panels = panels or '200x200,500x500,1000x1000'
    drives = drives or 'hand,electric'
    frame_material = frame_material or 'steel-s355'
    p = _num(pressure_MPa) or 5.0
    T = _num(temperature_C) or 200.0
    pmin = _num(pressure_min_MPa) or 0.0
    res = []
    for X, Y in _parse_panels(panels):
        for dv in [x for x in str(drives).split(',') if x in ('hand', 'electric')]:
            g = generate(manager, X, Y, p, dv, T=T, frame_material=frame_material, pressure_min_MPa=pmin)
            name = 'press:%gx%g-%s-%gmpa' % (X, Y, dv, p)
            if not g.get('ok'):
                res.append(dict(name=name, ok=False, error=g.get('error')))
                continue
            chk = check_design(manager, g['design'])
            res.append(dict(name=name, ok=True, design=g['design'], verdict=chk['verdict'], force_tf=chk['force_tf'],
                            checks={k: v['verdict'] for k, v in chk['checks'].items()}, detail=chk['checks'],
                            stated=g['stated'], skipped_rows=g.get('skipped_rows', [])))
    if str(write).lower() in ('yes', 'true', '1'):
        from mech_press.objects.press.MechPressDesign import MechPressDesign
        have = {_g(r, 'name'): r for r in _rows(manager, 'MechPressDesign')}
        for r in res:
            old = have.get(r['name']) if r.get('ok') else None
            if old is not None:
                if _g(old, 'generated_by') == 'mpress-family' and not isinstance(old, dict):
                    for k, v in r['design'].items():
                        if k in _FIELDS:
                            setattr(old, k, v)
                    r['stored'] = 'updated'
                else:
                    r['stored'] = 'kept: a row of this name was not made by mpress-family'
                continue
            if r.get('ok'):
                r['stored'] = 'new'
                MechPressDesign(manager=manager, name=r['name'], display_name=r['name'].split(':', 1)[1],
                                generated_by='mpress-family', is_prior=False, provenance_id='mfd-4',
                                **{k: v for k, v in r['design'].items() if k in _FIELDS})
        try:
            from polariApiServer.persist_debounce import schedule_persist
            schedule_persist(manager, reason='mech-press-family')
        except Exception:                                  # noqa: BLE001
            pass
    return dict(ok=True, presses=[{k: r.get(k) for k in ('name', 'ok', 'error', 'verdict', 'force_tf', 'checks',
                                                    'stored')}
                                  for r in res], detail=res)
