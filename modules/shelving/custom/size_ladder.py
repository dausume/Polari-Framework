"""
@module shelving.custom.size_ladder

THE SAMPLE SHELVES GROWN STEP BY STEP (Dustin 2026-12-31): the small ones of case_studies, each drawer filled solid with steel, are the lower bound; from there one size at a time grows, the drawer's width, its depth, the
number of levels, by the same rule and with the same calculators, to see which limit takes over where.

  point(family, wide, deep, levels, stock)   one shelf at one size with one thickness: its feet found anew (it must stand 2.5 times over), and for every limit how many times the planned load it allows
  step(family, wide, deep, levels)           the same twice: `stretched`, with the small shelf's own thickness, and `fitted`, the lightest of our stocks that holds, its drawer floors plain or with ribs under them, or why none does
  ladder(family)                             the three ways up from the small shelf, one size changed at a time
  turns(rows)                                where the governing limit changes along a way

times: 1.0 = just what the rule allows: sag 0.6 mm, three quarters of a strength figure, plywood after ten years, ten times the load before a frame without a back leans over by itself (sway.SAFE). Below 1 it fails. A limit nobody has a figure for is listed in `unknown` with what is asked of it.
All computed, none built. mm, kg, N, MPa.
"""
import math

from shelving.custom import angle_unit as A
from shelving.custom import bar_unit as B
from shelving.custom import case_studies as C
from shelving.custom import floors as F
from shelving.custom import metal_unit as M
from shelving.custom import plywood_cabinet as PC
from shelving.custom import plywood_drawer as D
from shelving.custom import plywood_unit as W
from shelving.custom import printed_unit as P
from shelving.custom import sway as Y
from shelving.custom import wire_unit as S

SAG, STANDS, FEET_MOST = 0.6, P.STANDS, 450
WIDE = (82.4, 100.0, 125.0, 150.0, 200.0, 250.0, 300.0, 400.0, 500.0, 600.0)          # small, mid (to 300), large
DEEP = (69.0, 85.0, 100.0, 125.0, 150.0, 200.0, 250.0, 300.0, 400.0, 500.0)
LEVELS = (2, 3, 4, 6, 8, 12, 16)
BASE = dict(wide=82.4, deep=69.0, levels=2)
WAYS = dict(wider=('wide', WIDE), deeper=('deep', DEEP), higher=('levels', LEVELS))
#: thicknesses of our stock, the small shelf's own first
STOCKS = {'plywood': (3.0, 6.0), 'aluminium sheet': (1.0, 1.5, 2.0, 3.0), 'steel sheet': (1.0, 1.5, 2.0, 3.0), 'steel wire': (1.6, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0), 'T-slot aluminium': (20.0,), 'V-slot aluminium': (20.0,),
          'steel angle': (1.5, 2.0, 3.0), 'printed PLA': (4.4,)}
LONG = PC.LASTS / PC.SAFETY


def _feet(solve_):
    """the shortest foot that does, whole mm; solve_(foot) -> margin"""
    def solve(foot):
        try:
            return solve_(foot)
        except ZeroDivisionError:                                  # a foot as long as a drawer comes out: nothing pulls it over
            return math.inf
    lo, hi = 1, FEET_MOST
    if solve(hi) < STANDS:
        return None
    while lo < hi:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if solve(mid) >= STANDS else (mid + 1, hi)
    return lo


def _tip(g, own_kg, foot, wide, thick):
    """MPa in a plate foot, every drawer full and out and the whole shelf's weight on its front edge"""
    on = 9.80665 * (own_kg + 2 * g['drawers'] * 7850.0 * g['inside_w'] * g['inside_d'] * 44.0 * 1e-9)
    return on * foot / (wide * thick ** 2 / 6.0)


def _sways(frames):
    """what sway.judge says, as a limit and as what is asked of every corner; for the frames without a back"""
    j = Y.judge(frames)
    return {'leaning over, %s' % ('sideways' if j['way'] == 'sideways' else 'front to back'): j['times']}, {'stiffness of every corner against leaning over, N m a radian': j['corner_nm_rad'] if j['corner_nm_rad'] else 'no corner is stiff enough'}


RIBS, PITCHES = (5.0, 10.0, 15.0, 20.0, 30.0), (25.0, 50.0, 100.0)
Q = 7850.0 * 44.0 * 1e-9 * P.G                                          # N/mm2 under solid steel as high as a drawer


def _floor(g, t, kind, ribs, wall_t=None):
    """a drawer's floor, held by all four walls (floors.fit) -> (times, unknown, kg more a drawer, the ribs or None). kind: plywood, a sheet of STOCK, or printed: that at its very best, as stiff as the filament is sold and with
    none of its yielding on under load: below 1 it surely fails, above 1 nothing is shown yet"""
    if kind == 'plywood':
        p = PC.PLIES[3 if t < 5 else 5]
        ea, eb = (v / (1.0 + PC.SAGS_ON) for v in p['e'])               # as it stands after ten years
        ua, ub, rho = p['bend'][0] * LONG, p['bend'][1] * LONG, 600.0
    elif kind == 'printed':
        ea = eb = P.PLA_FRESH_E
        ua = ub = C.USE * P.BREAKS_MPA
        rho = P.PLA_KG_M3
    else:
        ea = eb = C.STOCK[kind]['e']
        ua = ub = C.USE * C.STOCK[kind]['limit']
        rho = C.STOCK[kind]['kg_m3']
    x = F.fit(dict(q=Q, a=g['inside_w'], b=g['inside_d'], t=t, wall_t=wall_t or t, high=44.0, ea=ea, eb=eb, use_a=ua, use_b=ub, sag=SAG, turn=True, heights=RIBS if ribs else (), pitches=PITCHES))
    what = 'the printed floor of %g mm, fresh PLA at its best' % t if kind == 'printed' else 'a drawer floor'
    times, unknown = {'sag of ' + what: x['times_sag'], 'bending of ' + what: x['times_bend']}, {}
    if x['rib'] and kind == 'plywood':
        times['glue of a rib'] = p['between'] * LONG * t / x['flow']
    elif x['rib'] and kind != 'printed':
        unknown['a rib hands on to the floor, N a mm'] = x['flow']
    return times, unknown, x['area_share'] * g['inside_w'] * g['inside_d'] * rho * 1e-9, x['rib']


def _each_n(g, kg):
    """N a drawer place carries down the posts: a full drawer and its share of the shelf"""
    n = 2 * g['drawers']
    return 9.80665 * (7850.0 * g['inside_w'] * g['inside_d'] * 44.0 * 1e-9 + kg / n)


def _plywood(g, t, ribs):
    body = 6.0 if t < 5 else 9.0                                    # a drawer of 6 wants a runner too thick for a groove in 6: layers of 6 and 3 glued
    make = lambda foot: W.design(dict(W.FIRST, **g, drawer_t=t, body_t=body, foot=foot))
    rho = dict(body=600.0, drawer=600.0)
    foot = _feet(lambda f: W.stands(make(f), rho)['margin'])
    if foot is None:
        return None
    d = make(foot)
    q, st, ply = D.demands(d['u'], t, C.STOCK['plywood along']['e']), W.stands(d, rho), PC.PLIES[3 if t < 5 else 5]
    fl, ask, more, rib = _floor(g, t, 'plywood', ribs)
    times = {**fl, 'bending of a drawer side': ply['bend'][0] * LONG / q['side_bending_mpa'],
             'glue of a runner': ply['between'] * LONG / q['runner_glue_mpa'],
             'bending of the foot': PC.PLIES[5]['bend'][0] * LONG / _tip(g, st['kg'], foot, d['width'], 2.0 * body)}
    return dict(foot=foot, kg=st['kg'], stands=st['margin'], size=(d['width'], d['depth'] + foot, d['height']), times=times, unknown={**ask, 'corner joint, N a mm': q['fold_n_per_mm']}, more=more, rib=rib)


def _sheet(key):
    def run(g, t, ribs):
        m = C.STOCK[key]
        # a thicker sheet is bent round a radius of its own thickness, and the gap the ledge stands in grows with both
        make = lambda foot: M.design(dict(M.FIRST, **g, t=t, r=t, gap=M.FIRST['gap'] + 2.0 * (t - 1.0), foot=foot))
        foot = _feet(lambda f: M.stands(make(f), m['kg_m3'])['margin'])
        if foot is None:
            return None
        d = make(foot)
        q, st, may = M.demands(d, m['e']), M.stands(d, m['kg_m3']), C.USE * m['limit']
        fl, ask, more, rib = _floor(g, t, key, ribs)
        times = {**fl, 'the ledge a drawer hangs on': may / q['ledge_mpa'], 'bending of the foot': may / q['foot_mpa']}
        return dict(foot=foot, kg=st['kg'], stands=st['margin'], size=(d['width'], d['depth'] + foot, d['height']), times=times, unknown={**ask, 'a rivet, N': q['rivet_n']}, more=more, rib=rib)
    return run


def _slot(slot):
    def run(g, _, ribs):
        make = lambda foot: B.design(dict(B.FIRST, **g, slot=slot, foot=foot))
        foot = _feet(lambda f: B.stands(make(f), 'metal')['margin'])
        if foot is None:
            return None
        d = make(foot)
        q, st, may = B.demands(d, 'metal'), B.stands(d, 'metal'), C.USE * B.MATERIALS['metal']['yield_mpa']
        fl, _, more, rib = _floor(g, d['u']['drawer_floor'], 'printed', ribs, min(d['u']['drawer_wall'], d['u']['drawer_front']))
        lean, ask = _sways(Y.bars(d, _each_n(g, st['kg']), B.section(slot), B.MATERIALS['metal']['e']))
        return dict(foot=foot, kg=st['kg'], stands=st['margin'], size=(d['width'], d['depth'] + foot, d['height']), times=dict({'the front bar': may / q['cross_mpa'], 'the rail': may / q['rail_mpa'], 'bending of the foot': may / q['foot_mpa']}, **lean, **fl),
                    unknown={**ask, 'slip of a front joint, N': q['slip_n'], 'sag of the printed drawer floors: stiffness of PLA after months': None}, more=more, rib=rib)
    return run


def _angle(g, t, ribs):
    make = lambda foot: A.design(dict(A.FIRST, **g, t=t, foot=foot))
    foot = _feet(lambda f: A.stands(make(f), 'metal')['margin'])
    if foot is None:
        return None
    d = make(foot)
    q, st, may = A.demands(d, 'metal'), A.stands(d, 'metal'), C.USE * A.MATERIALS['metal']['yield_mpa']
    fl, _, more, rib = _floor(g, d['u']['drawer_floor'], 'printed', ribs, min(d['u']['drawer_wall'], d['u']['drawer_front']))
    lean, ask = _sways(Y.angles(d, _each_n(g, st['kg']), A.section(d['given']), A.MATERIALS['metal']['e']))
    return dict(foot=foot, kg=st['kg'], stands=st['margin'], size=(d['width'], d['depth'] + foot, d['height']), times=dict({'the lip a drawer slides on': may / q['lip_mpa'], 'the rail': may / q['rail_mpa'], 'bending of the foot': may / q['foot_mpa']}, **lean, **fl),
                unknown={**ask, 'a front bolt pulled up, N': q['bolt_up_n'], 'sag of the printed drawer floors: stiffness of PLA after months': None}, more=more, rib=rib)


def _printed(g, _, ribs):
    make = lambda foot: P.unit(**dict(P.FIRST, **g, foot=foot))
    lev = g['drawers']
    foot = _feet(lambda f: P.tipping(make(f), lev)['margin'])
    if foot is None:
        return None
    u = make(foot)
    s = P.sizes(u)
    kg = sum(k * (u['columns'] if n != 'drawer' else u['columns'] * lev) for n, k in P.masses(u).items())
    fl, _, more, rib = _floor(g, u['drawer_floor'], 'printed', ribs, min(u['drawer_wall'], u['drawer_front']))
    return dict(foot=foot, kg=kg, stands=P.tipping(u, lev)['margin'], size=(s['width'] + s['box_w'] + 2 * u['play_side'], s['depth'] + foot, s['height']),
                times={'bending of the foot': C.USE * P.BREAKS_MPA / _tip(g, kg, foot, s['width'] + s['box_w'] + 2 * u['play_side'], u['sole_t']), **fl},
                unknown={'sag of the printed drawer floors: stiffness of PLA after months': None}, more=more, rib=rib)


def _wire(g, floor_most, ribs):
    """floor_most: the thickest floor wire that may be used; rails and feet as thick as they must be"""
    wires, e, may = STOCKS['steel wire'], C.STOCK['steel']['e'], C.USE * C.STOCK['steel']['limit']

    def need(foot):
        u = P.unit(**dict(P.FIRST, drawer_wall=3, drawer_floor=3, drawer_front=3, **g))
        load, n = P.loads(u), 2 * g['drawers']
        return dict(across=u['inside_w'], deep=u['inside_d'], high=u['inside_h'], q=load['contents_n'] / (u['inside_w'] * u['inside_d']), hang_n=load['contents_n'] / 2.0, rail=P.sizes(u)['drawer_l'], sag=SAG, foot=foot, feet=4,
                    front_n=n * load['contents_n'], unit=u)
    k = need(60.0)
    floor = S.search(k, tuple(w for w in wires if w <= floor_most), (5.0, 8.0, 10.0, 15.0, 20.0), e, may)['floor']
    if floor is None:
        f = S.floor(k, floor_most, floor_most + 3.4, e)              # as close as wire can be laid and still be a grid
        return dict(foot=None, kg=None, stands=None, size=None, times={'sag of a floor wire': k['sag'] / f['sag'], 'bending of a floor wire': may / f['mpa']}, unknown={})
    pick = lambda fn, kk, sag: next((d for d in wires if fn(kk, d, e)['mpa'] <= may and fn(kk, d, e)['sag'] <= sag), None)
    rail = pick(S.rail, k, k['sag'])
    times = {'sag of a floor wire': k['sag'] / floor['sag'], 'bending of a floor wire': may / floor['mpa']}
    if rail is None:
        r = S.rail(k, wires[-1], e)
        return dict(foot=None, kg=None, stands=None, size=None, times=dict(times, **{'sag of a rail': k['sag'] / r['sag'], 'bending of a rail': may / r['mpa']}), unknown={})
    # posts of 3 mm as in the small shelf; a thicker floor wire allowed also means thicker posts allowed: the thinnest that do not lean over, each with the foot it needs
    last = None
    for post in (3.0,) if floor_most <= wires[0] else tuple(w for w in wires if w >= 3.0):
        for foot in range(10, FEET_MOST):
            kk = need(float(foot))
            fw = pick(S.foot, kk, 1.0)
            fr = S.frame(kk, floor['kg'], rail, fw or wires[-1], post)
            if fr['margin'] >= STANDS:
                break
        else:
            continue
        lean, ask = _sways(Y.wires(kk, kk['high'] + S.LEVEL, kk['across'] + S.ROOM, fw or wires[-1], rail, post, _each_n(g, fr['kg']), e))
        f, r = S.foot(kk, fw or wires[-1], e), S.rail(k, rail, e)
        last = dict(foot=foot, kg=fr['kg'], stands=fr['margin'], size=fr['size_mm'], times=dict(times, **{'sag of a rail': k['sag'] / r['sag'], 'bending of a rail': may / r['mpa'], 'sag of a foot': 1.0 / f['sag'], 'bending of a foot': may / f['mpa']}, **lean),
                    unknown={**ask, 'a joint of two wires at a rail, N': k['hang_n'] / 2.0}, post_mm=post)
        if min(lean.values()) >= 1.0:
            break
    return last


RUN = {'plywood': _plywood, 'aluminium sheet': _sheet('aluminium'), 'steel sheet': _sheet('steel'), 'steel wire': _wire, 'T-slot aluminium': _slot('t-slot'), 'V-slot aluminium': _slot('v-slot'), 'steel angle': _angle, 'printed PLA': _printed}
FAMILIES = tuple(RUN)


def point(family, wide, deep, levels, stock, ribs=False):
    g = dict(inside_w=wide, inside_d=deep, drawers=levels)
    n, each, litres = 2 * levels, 7850.0 * wide * deep * 44.0 * 1e-9, wide * deep * 44.0 * 1e-6
    out = dict(family=family, wide=wide, deep=deep, levels=levels, stock_mm=stock, drawers=n, planned_kg=each, all_kg=n * each, inside_l=n * litres)
    try:
        r = RUN[family](g, stock, ribs)
    except ValueError as exc:
        return dict(out, ok=False, why='its drawing cannot be made so: %s' % exc, times={}, unknown={}, governs='', least=None, foot=None, kg=None)
    if r is None:
        return dict(out, ok=False, why='no foot up to %d mm keeps it from tipping' % FEET_MOST, times={}, unknown={}, governs='tipping', least=None, foot=None, kg=None)
    rib, more = r.get('rib'), n * r.get('more', 0.0)
    if r['kg'] is not None:
        r = dict(r, kg=r['kg'] + more, size=(r['size'][0], r['size'][1], r['size'][2] + (levels * rib['high'] if rib else 0.0)))
    governs = min(r['times'], key=r['times'].get) if r['times'] else ''
    least = r['times'].get(governs)
    bad = ['%s: %.2f of what it must bear' % (k, v) for k, v in sorted(r['times'].items(), key=lambda q: q[1]) if v < 1.0]
    size = r['size']
    vol = size[0] * size[1] * size[2] * 1e-6 if size else None
    return dict(out, rib=rib, post_mm=r.get('post_mm'), topples_empty_n=Y.topples(r['kg'], size[0], size[2]) if size else None, topples_full_n=Y.topples(r['kg'] + out['all_kg'], size[0], size[2]) if size else None, ok=not bad and r['foot'] is not None, why='; '.join(bad), governs=governs, least=least, times=r['times'], unknown=r['unknown'], foot=r['foot'], kg=r['kg'], stands=r['stands'], size_mm=size, carries_per_kg=out['all_kg'] / r['kg'] if r['kg'] else None,
                space_share=out['inside_l'] / vol if vol else None, foot_share=r['foot'] / size[1] if size else None)


def step(family, wide, deep, levels):
    stocks = STOCKS[family]
    if family == 'steel wire':                                      # its floor wire is chosen by the search: stretched = the small shelf's 1.6
        first, tries = point(family, wide, deep, levels, 1.6), [point(family, wide, deep, levels, w) for w in stocks]
    else:
        tries = [point(family, wide, deep, levels, t) for t in stocks]
        first = tries[0]
        tries += [q for q in (point(family, wide, deep, levels, t, True) for t in stocks) if q.get('rib')]
    good = [q for q in tries if q['ok']]
    return dict(stretched=first, fitted=min(good, key=lambda q: q['kg']) if good else None, why='' if good else max((q for q in tries if q['least'] is not None), key=lambda q: q['least'], default=tries[-1])['why'])


def ladder(family):
    out = {}
    for way, (what, sizes) in WAYS.items():
        out[way] = [dict(size=v, **step(family, **dict(BASE, **{what: v}))) for v in sizes]
    return out


def turns(rows):
    """[(size, governing limit, times)] of the stretched shelf wherever the governing limit is another than one step before, and the first size at which it fails"""
    out, last = [], None
    for r in rows:
        q = r['stretched']
        if q['governs'] != last:
            out.append((r['size'], q['governs'], q['least']))
            last = q['governs']
    return dict(changes=out, fails_at=next((r['size'] for r in rows if not r['stretched']['ok']), None), none_at=next((r['size'] for r in rows if r['fitted'] is None), None))


def rows():
    """every point as a StructuralSizePoint row; custom.structural_size_points holds them, for this takes some 20 s"""
    out = []
    for family in FAMILIES:
        for way, points in ladder(family).items():
            what = WAYS[way][0]
            for r in points:
                s, g = r['stretched'], r['fitted']
                size = '%g %s' % (r['size'], {'wide': 'mm wide', 'deep': 'mm deep', 'levels': 'levels'}[what])
                need = (g or s)['unknown']
                row = dict(name='size-%s-%s-%s' % (family.lower().replace(' ', '-'), way, ('%g' % r['size']).replace('.', '-')), display_name='%s, %s: %s' % (family, way, size), family=family, way=way, size=size, wide_mm=s['wide'],
                           deep_mm=s['deep'], levels=s['levels'], drawers=s['drawers'], planned_each_kg=round(s['planned_kg'], 2), planned_all_kg=round(s['all_kg'], 1), inside_l=round(s['inside_l'], 2), stretched_holds=s['ok'], governs=s['governs'],
                           stretched_text='%.2f times the planned load: %s' % (s['least'], s['governs']) if s['least'] is not None else s['why'],
                           fitted_text='%g mm, %s%sfoot %d mm' % (g['stock_mm'], 'posts %g mm, ' % g['post_mm'] if g['post_mm'] else '', 'ribs %g high every %g under the drawers, %s, ' % (g['rib']['high'], g['rib']['pitch'], g['rib']['way']) if g['rib'] else '', g['foot']) if g else 'none of our stocks: %s' % r['why'], fitted_governs='%.2f times: %s' % (g['least'], g['governs']) if g else '',
                           weight_text='%.2f kg' % g['kg'] if g else '', carries_text='%.1f kg for each kg of shelf' % g['carries_per_kg'] if g else '', space_text='%.0f %%' % (100 * g['space_share']) if g else '',
                           push_text='%.0f N empty, %.0f N full' % (g['topples_empty_n'], g['topples_full_n']) if g else '',
                           unknown_text='; '.join('%s: %s' % (k, 'open' if v is None else v if isinstance(v, str) else '%.3g' % v) for k, v in need.items()), is_prior=True, provenance_id='structural-shelving', notes='')
                row['search_text'] = ' '.join(str(row[k]) for k in ('display_name', 'governs', 'fitted_text', 'fitted_governs', 'unknown_text')).lower()
                out.append(row)
    return out
