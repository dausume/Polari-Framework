"""
@module jig_generation.custom.slab_mould

A mould of wax composite for a plain slab of mortar or geopolymer with long straight holes (Dustin, 2026-12-30: cast in a wax mould, through-holes instead of threads,
the moulds milled or printed from the wax composites already defined).

An open tray, milled from above by one flat cutter and one pass a groove, or printed as it stands. Rods of the same wax lie in grooves of the two end walls and leave the
holes; saddles close the grooves above them. Holes through the thickness (through_at) are loose pins of the same wax, each standing in a blind hole of the tray's floor and out of the pour above. Rods are drawn or melted out first, then the slab comes out of the tray, or the tray is melted too. Wax goes back into the pot.

Which wax holds is judged by the casting module's own rows and its measured curing heat. Solids for the CAD worker, mm. MODEL, NOT CAST yet.
"""
import json
import math
from types import SimpleNamespace

from polariNoCode.analysis_calls import read_only

VERSION = 'jgn-slab-1'
SLAB = dict(wall_mm=12.0, floor_mm=10.0, cutter_mm=6.0, bore_play_mm=0.15, rod_out_mm=10.0, grain_mm=2.0, grains_round_a_hole=2.5, grains_in_thickness=3.0, allow_mpa_share=0.25, margin_c=10.0, saddle_play_mm=0.2, pin_foot_mm=5.0, pin_out_mm=5.0,
            routes={'cnc': ['cnc'], 'print': ['auger-pellet-print', 'fdm-voron']})


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def knobs(manager):
    for r in (((getattr(manager, 'objectTables', None) or {}).get('JigKnobSet') or {}).values() if manager else []):
        g = (lambda k, r=r: r.get(k) if isinstance(r, dict) else getattr(r, k, None))
        if g('name') == 'knobs:SLAB@' + VERSION:
            return dict(SLAB, **json.loads(g('knobs_json') or '{}'))
    return dict(SLAB)


def _box(x0, x1, y0, y1, z0, z1):
    return dict(kind='box', origin=[round(v, 5) for v in (x0, y0, z0)], size=[round(v, 5) for v in (x1 - x0, y1 - y0, z1 - z0)])


def _cyl(r, z0, h, x=0.0, y=0.0):
    return dict(kind='cylinder', r=round(r, 5), h=round(h, 5), origin=[round(x, 5), round(y, 5), round(z0, 5)])


def _fuse(q):
    out = q[0]
    for s in q[1:]:
        out = dict(kind='fuse', base=out, tool=s)
    return out


def waxes(manager, mix, cure_c, k):
    """Every mould material the casting module holds, with its routes and how it stands the heat of the curing mix."""
    from casting.custom.pour_loading import exotherm_check
    rows = list(((getattr(manager, 'objectTables', None) or {}).get('MasterFeedstockDefinition') or {}).values()) if manager else []
    if not rows:
        from casting.casting_seed import SEED_MASTER_FEEDSTOCKS as rows
    out = []
    for r in rows:
        r = SimpleNamespace(**r) if isinstance(r, dict) else r
        if 'wax' not in (getattr(r, 'material_kind', '') or ''):
            continue
        routes = json.loads(getattr(r, 'make_routes_json', '') or '[]')
        if mix == 'geopolymer':
            e = exotherm_check(r, cure_c)
            m, why = e.get('marginC'), e.get('refusal') or e.get('blocker') or e.get('finding') or ''
            verdict = 'unknown' if m is None else 'fails' if m <= 0 else 'thin' if m < k['margin_c'] else 'holds'
        else:
            m, verdict, why = None, 'unknown', 'no curing heat of a cement mortar is held; a slab this thin warms little: put a thermometer in the first one'
        out.append(dict(wax=r.name, routes=[a for a, b in k['routes'].items() if set(b) & set(routes)], softens_c=r.soften_temp_c, melt_out_c=r.removal_temp_c, spare_c=m, verdict=verdict, why=why))
    order = ('holds', 'thin', 'unknown', 'fails')
    return sorted(out, key=lambda w: (order.index(w['verdict']), -(w['spare_c'] if w['spare_c'] is not None else w['softens_c'])))


@read_only
def slab_mould(manager=None, long_mm='', wide_mm='', thick_mm='', holes_at_mm='', hole_mm='', mix='', cure_c='', through_at='', through_mm=''):
    """analysis jgn-slab-mould"""
    k = knobs(manager)
    L, W, T, d = _num(long_mm), _num(wide_mm), _num(thick_mm), _num(hole_mm) or 8.0
    mix = mix or 'geopolymer'
    try:
        ys = [float(y) for y in (json.loads(holes_at_mm) if isinstance(holes_at_mm, str) else holes_at_mm)]
    except (ValueError, TypeError):
        ys = None
    if not L or not W or not T or ys is None or min(L, W, T) <= 0:
        return dict(ok=False, error='state long_mm (the way the holes run), wide_mm, thick_mm and holes_at_mm: [y, ...] from one long edge')
    try:
        thr = [(float(x), float(y)) for x, y in (json.loads(through_at) if isinstance(through_at, str) and through_at else through_at or [])]
    except (ValueError, TypeError):
        return dict(ok=False, error='through_at is [[x, y], ...]: holes through the thickness, from the corner where the long holes begin')
    dt = _num(through_mm) or 8.0
    if mix not in ('geopolymer', 'mortar'):
        return dict(ok=False, error='mix is geopolymer or mortar')
    need = k['grain_mm'] * k['grains_round_a_hole']
    round_ = (T - d) / 2.0 if ys else min(T, W)
    beside = min([y - d / 2.0 for y in ys] + [W - y - d / 2.0 for y in ys] + [b - a - d for a, b in zip(sorted(ys), sorted(ys)[1:])] or [W])
    checks = dict(round_the_hole=dict(verdict='passes' if min(round_, beside) >= need - 1e-9 else 'fails', least_mm=min(round_, beside), need_mm=need, why='%g grains of %g mm must fit between a hole and the face' % (k['grains_round_a_hole'], k['grain_mm'])))
    if thr:
        gaps = [min(x, L - x, y, W - y) - dt / 2.0 for x, y in thr] + [abs(y - q) - (d + dt) / 2.0 for _, y in thr for q in ys] + [math.dist(p, q) - dt for i, p in enumerate(thr) for q in thr[:i]]
        checks['round_the_pins'] = dict(verdict='passes' if min(gaps) >= need - 1e-9 else 'fails', least_mm=round(min(gaps), 2), need_mm=need, why='the same grains between a pin and an edge, a long hole or the next pin')
    # largest grain at most a third of a slab's depth: US Army engineer training manual EN5466 (public domain)
    deep = k['grain_mm'] * k['grains_in_thickness']
    checks['grains_in_thickness'] = dict(verdict='passes' if T >= deep - 1e-9 else 'fails', thick_mm=T, need_mm=deep, why='a slab is at least %g times its largest grain of %g mm (US Army training manual EN5466)' % (k['grains_in_thickness'], k['grain_mm']))
    cure = _num(cure_c) or 40.0
    w = waxes(manager, mix, cure, k)
    for route in k['routes']:
        ok_ = [x for x in w if route in x['routes'] and x['verdict'] in ('holds', 'thin')]
        checks['wax_for_' + route] = dict(verdict='open' if mix != 'geopolymer' else 'passes' if ok_ else 'fails', wax=ok_[0]['wax'] if ok_ else '', spare_c=ok_[0]['spare_c'] if ok_ else None)
    a, f, r, pl = k['wall_mm'], k['floor_mm'], k['cutter_mm'] / 2.0, k['bore_play_mm']
    zc = T / 2.0
    # the pocket with the cutter's own corners: two crossing boxes and four round corners
    pocket = _fuse([_box(r, L - r, 0, W, 0, T + 1), _box(0, L, r, W - r, 0, T + 1)] + [_cyl(r, 0, T + 1, x, y) for x in (r, L - r) for y in (r, W - r)])
    slots = [_box(x0, x1, y - d / 2.0 - pl, y + d / 2.0 + pl, zc - d / 2.0 - pl, T + 1) for y in ys for x0, x1 in ((-a - 1, 0.5), (L - 0.5, L + a + 1))]
    ft, pout = k['pin_foot_mm'], k['pin_out_mm']
    feet = [_cyl(dt / 2.0 + pl, -ft, ft + 1.0, x, y) for x, y in thr]
    tray = dict(kind='cut', base=_box(-a, L + a, -a, W + a, -f, T), tool=_fuse([pocket] + slots + feet))
    pin = _cyl(dt / 2.0, 0.0, ft + T + pout)
    rod = _cyl(d / 2.0, 0.0, L + 2 * a + k['rod_out_mm'])
    p = k['saddle_play_mm']
    saddle = dict(kind='cut', base=_box(-(d / 2.0 + pl - p / 2.0), d / 2.0 + pl - p / 2.0, 0.0, T - zc, 0.0, a), tool=_cyl(d / 2.0 + pl, -1.0, a + 2))
    slab_l = (L * W * T - (4 - math.pi) * r * r * T - len(ys) * math.pi * d * d / 4.0 * L - len(thr) * math.pi * dt * dt / 4.0 * T) * 1e-6
    tray_l = ((L + 2 * a) * (W + 2 * a) * (T + f) - L * W * T) * 1e-6
    pins = ['stand the pins in the floor, %g mm of each stays above the pour to draw it by' % pout] if thr else []
    fails = [n for n, c in checks.items() if c['verdict'] == 'fails']
    return dict(ok=True, version=VERSION, verdict='fails' if fails else 'open' if any(c['verdict'] == 'open' for c in checks.values()) else 'passes', fails=fails, checks=checks, waxes=w, mix=mix, cure_c=cure if mix == 'geopolymer' else None,
                slab_litre=slab_l, tray_litre_at_most=tray_l, outer_mm=[L + 2 * a, W + 2 * a, T + f],
                parts=dict(tray=dict(spec=tray, quantity=1), rod=dict(spec=rod, quantity=len(ys)), saddle=dict(spec=saddle, quantity=2 * len(ys)), **(dict(pin=dict(spec=pin, quantity=len(thr))) if thr else {})),
                milling=dict(cutter_mm=k['cutter_mm'], reach_mm=T, set_ups=1, order=['pocket', 'grooves in the end walls'] + (['%d blind holes %g deep in the floor' % (len(thr), ft)] if thr else []), unknown='speeds and feeds: none held for this wax'),
                steps=['mill or print tray, rods and saddles', 'lay the rods in, press the saddles over them, smooth the joints with soft wax'] + pins + ['pour, tap the air out, cover against drying', 'when set, turn and draw the rods; what stays is melted out',
                       'lift the slab out, or melt the tray away', 'strain the wax and use it again'],
                not_modelled=['shrinkage and cracks', 'how firmly the wax holds the slab', 'the melt-out bath cracking a wet slab: dry it slowly first',
                              'bare aluminium in contact with the alkaline mix: it gives off hydrogen, keep it out of the mould and its tools'])
