"""
@module motors.custom.dspm_axial

Arc srx (srx-4): the AXIAL doubly-salient PM motor, the hybrid's axial variant. It is the axial 6/4 SRM
(axf_srm: two toothed stator discs, a ring of steel segments between them) with magnets set into BOTH stator back
discs at the slot centres a quarter turn either side of the A+ tooth (the radial DSPM's yoke magnets, US5304882,
moved into the discs). Each disc splits into two halves of three teeth.

Magnet sense: a phase's flux runs down through the A+ half (top disc, top teeth, gap, rotor, gap, bottom teeth),
along the bottom disc into the A- half, up and back along the top disc. So the top-disc magnets point INTO the A+
half and the bottom-disc magnets point OUT of it; the magnet flux then circulates the same loop as the coil flux and
links every phase (each phase has a tooth in each half on each disc). The opposite sense (both discs alike) would
send the two discs' magnet flux against each other through the rotor: refused here, checked in the selftest.

Model: the axial SRM's unrolled section at the mean radius (axf_srm._section), turned so the circumference runs
along y, periodic in y (the whole circumference at any rotor angle), the magnets as linear recoil regions, six air
layers in each gap. Rotor force = Maxwell-stress band force in the lower gap minus that in the upper gap (each band
gives the force on everything beyond it); torque = force x mean radius. Same mean-radius 2-D limits as the axial SRM
card (no radial variation of the arcs, no end effects).
"""
import math

import numpy as np

MM = 1e-3
MU0 = 4e-7 * math.pi
TOPOLOGY = 'axial-dspm'
KIND = 'doubly-salient-pm'
MODEL_REF = 'dspm-axial-v1'
GAP_LAYERS = 6
VALIDITY = ('MODEL, NOT MEASURED. The axial SRM\'s 2-D section at the mean radius (no radial variation of the arcs, '
            'no end or radial fringing), periodic round the circumference, phase A solved at rotor angles over one '
            'rotor pitch; phases B and C are phase A shifted by the stroke (mutual coupling not modelled); one phase '
            'on at a time, ideal bipolar commutation, at the axial SRM card\'s thermal rating; linear recoil magnets '
            'at the material row\'s remanence (no temperature derating); copper loss only.')
NEED = ('magnet_material', 'magnet_arc_deg')


def levels(g):
    """the y levels of axf_srm._section (before the turn): back discs, teeth, gaps, rotor"""
    y0 = g['margin']
    yt_lo = y0 + g['tb']
    yt_hi = yt_lo + g['ht']
    yr0 = yt_hi + g['gap']
    yr1 = yr0 + g['tr']
    yu0 = yr1 + g['gap']
    yu1 = yu0 + g['ht']
    return dict(yb_lo=y0, yt_lo=yt_lo, yt_hi=yt_hi, yr0=yr0, yr1=yr1, yu0=yu0, yu1=yu1, yb_hi=yu1 + g['tb'])


def magnets(g, P, mag, sense='loop'):
    """magnets in the unrolled (x = circumference) frame: discs y bands, centres L/4 and 3L/4 (A+ at L/2).
    sense 'loop': top disc into the A+ half, bottom disc out of it; 'same': both discs into it (the wrong sense,
    kept for the selftest's check)"""
    lv = levels(g)
    L = g['L']
    w = math.radians(float(P['magnet_arc_deg'])) * g['rm']
    out = []
    for (y0, y1), disc in (((lv['yb_lo'], lv['yt_lo']), 'bottom'), ((lv['yu1'], lv['yb_hi']), 'top')):
        for xc, into in ((L / 4, 1.0), (3 * L / 4, -1.0)):        # +x at L/4 points to the centre (A+)
            s = into if (disc == 'top' or sense == 'same') else -into
            out.append(dict(x0=xc - w / 2, x1=xc + w / 2, y0=y0, y1=y1, br_x=s * mag['br'], br_y=0.0,
                            mu_r=mag['mu_r'], sign=s, disc=disc))
    return out


def _turn(r):
    q = dict(r, x0=r['y0'], x1=r['y1'], y0=r['x0'], y1=r['x1'])
    if 'br_x' in r:
        q['br_x'], q['br_y'] = r['br_y'], r['br_x']
    return q


def solve(g, P, mag, turns, current, phi, iron, refine=3, with_magnets=True, sense='loop'):
    from materialsScience.engines.fem_planar_magnetostatic_nl import solve_planar_magnetostatic_nl as S
    from motors.custom import axf_srm as SR
    s = SR._section(g, None, iron, phi)
    lv = levels(g)
    regs = list(s['regions'])
    for lo, hi in ((lv['yt_hi'], lv['yr0']), (lv['yr1'], lv['yu0'])):
        for k in range(GAP_LAYERS):
            regs.append(dict(x0=0.0, x1=g['L'], y0=lo + (hi - lo) * k / GAP_LAYERS,
                             y1=lo + (hi - lo) * (k + 1) / GAP_LAYERS, mu_r=1.0))
    mg = magnets(g, P, mag, sense) if with_magnets else []
    coils = [_turn(dict(c, turns=turns)) for c in s['coils']]
    bands = [(lv['yt_hi'], lv['yr0'], 1.0), (lv['yr1'], lv['yu0'], -1.0)]
    r1 = S(s['height'], s['width'], s['depth'], coils=coils, regions=[_turn(q) for q in regs],
           magnets=[_turn(m) for m in mg], turns=turns, current=current, refine=max(int(refine), 1) * 4,
           periodic_y=True, torque_band=bands, include_field=True, mesh_focus={'cell_m': 0.5 * MM})
    if not r1.get('ok'):
        return None, r1.get('error', 'solve refused')
    F = r1.pop('field')
    # on the rotor alone (lower band - upper band). The turned section is a reflection (x <-> y), which flips the
    # sense of the band's force: the sign is fixed against the energy method (selftest: (I/2) dpsi/dphi at linear
    # iron, 0.2 % at refine 3)
    force = -float(r1['bandForceN'])
    P_, T_ = np.asarray(F['points']), np.asarray(F['triangles'])
    c = P_[T_].mean(axis=1)
    B = np.asarray(F['B_xy_cell'])
    h_min = None
    for m in mg:
        t = _turn(m)
        sel = (c[:, 0] > t['x0']) & (c[:, 0] < t['x1']) & (c[:, 1] > t['y0']) & (c[:, 1] < t['y1'])
        if sel.any():
            b_par = B[sel, 1] * m['sign']                 # B along the magnetisation (the circumference: turned y)
            h_par = (b_par - mag['br']) / (MU0 * mag['mu_r'])
            h_min = float(h_par.min()) if h_min is None else min(h_min, float(h_par.min()))
    rm_ = r1.get('regionMeanBT') or []
    bvol = [(float(b), (q['x1'] - q['x0']) * (q['y1'] - q['y0']) * s['depth']) for b, q in zip(rm_, regs)
            if b is not None and (q.get('bh') or q.get('mu_r', 1.0) != 1.0)]
    return dict(torque=force * g['rm'], psi=float(r1['fluxLinkageWb']), peak_b=r1['peakBT'], h_min=h_min,
                yoke_b=rm_[0] if rm_ else None, bvol=bvol), None


def magnet_volume(g, P):
    return 4 * math.radians(float(P['magnet_arc_deg'])) * g['rm'] * g['tb'] * g['depth']


def steel_volume(g):
    ns, nr = g['ns'], g['nr']
    return (2 * ns * g['bs'] / 2 * (g['ro'] ** 2 - g['ri'] ** 2) * g['ht']
            + 2 * math.pi * (g['ro'] ** 2 - max(g['ri'] - 3 * MM, 0) ** 2) * g['tb']
            + nr * g['br'] / 2 * (g['ro'] ** 2 - g['ri'] ** 2) * g['tr'])


def rotor_J_per_density(g):
    """the steel segments only (the printed hub is not counted): nr sectors of arc br, thickness tr"""
    return g['nr'] * g['br'] * g['tr'] * (g['ro'] ** 4 - g['ri'] ** 4) / 4


def envelope(g, P):
    od = float(P.get('stator_d_mm') or (2 * g['ro'] / MM + 10))
    return od, (2 * (g['tb'] + g['ht'] + g['gap']) + g['tr']) / MM


def thickest(g):
    return max(g['tb'], g['ht'], g['tr'], g['bs'] * g['rm'])
