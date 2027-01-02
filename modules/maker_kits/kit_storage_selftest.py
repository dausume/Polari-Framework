"""
@module maker_kits.kit_storage_selftest

    PYTHONPATH=.:modules python3 -m maker_kits.kit_storage_selftest
"""
import json
import math
import sys
from types import SimpleNamespace

from maker_kits import maker_kits_seed as S
from maker_kits.custom import kit_storage as K

_r = []


def check(what, ok, got=''):
    _r.append(bool(ok))
    print('  [%s] %s%s' % ('PASS' if ok else 'FAIL', what, '' if ok else ' :: %s' % (got,)))


_HK = dict(K.KNOBS, materials=K.rows_held(None, 'KitSheetMaterial'), arms=K.rows_held(None, 'KitBenchArm'))
M = SimpleNamespace(objectTables={'KitPartsList': {r['name']: r for r in S.SEED_KIT_PARTS_LISTS}, 'KitStorageKnobs': {r['name']: r for r in S.SEED_KIT_STORAGE_KNOBS}})
V = json.loads(S.SEED_KIT_PARTS_LISTS[0]['parts_json'])
ORDER = json.loads(S.SEED_KIT_PARTS_LISTS[0]['order_json'])


def apart(cells):
    """no two cells of one floor overlap"""
    b = [(c['at_mm'][0], c['at_mm'][1], c['at_mm'][0] + c['size_mm'][0], c['at_mm'][1] + c['size_mm'][1]) for c in cells]
    return all(p[2] <= q[0] + .11 or q[2] <= p[0] + .11 or p[3] <= q[1] + .11 or q[3] <= p[1] + .11 for i, p in enumerate(b) for q in b[i + 1:])


def inside(cells, L, W):
    return all(min(c['at_mm']) >= 0 and c['at_mm'][0] + c['size_mm'][0] <= L + .11 and c['at_mm'][1] + c['size_mm'][1] <= W + .11 for c in cells)


def drawers(r):
    return [(d, max(u['inside_mm']), min(u['inside_mm'])) for u in r['best']['units'] for c in u['drawers'] for d in c]


def count(r):
    """every piece that has a place, by name: loose in drawers and inside the trays that lie in them"""
    n, tr = {}, {t['name']: t for t in r['part_kits']}
    for d, _, _ in drawers(r):
        for c in d['cells']:
            for h in c['holds']:
                t = tr.get(h['part'].rsplit(' #', 1)[0])
                for a, m in ([(x['part'], x['pieces']) for q in t['cells'] for x in q['holds']] if t else [(h['part'], h['pieces'])]):
                    n[a] = n.get(a, 0) + m
    return n


def asked(parts, kits):
    n = {}
    for p in parts:
        n[p['name']] = n.get(p['name'], 0) + p['count'] * kits
    return n


print('\n== 1. the Voron 0.2 list ==')
check('every part states size, weight, its basis and its section, and the sections add up', all(len(p['size_mm']) == 3 and p['g'] >= 0 and p['mass_basis'] and sum(p['sections'].values()) == p['count'] for p in V))
check('every section stands in the build order', {s for p in V for s in p['sections']} == set(ORDER), ORDER)

SH = {(s['name'],) + tuple(s['size_mm']): s for s in json.loads(S.SEED_KIT_PARTS_LISTS[0]['shapes_json'])['shapes']}
KITTED = [p for p in V if p['need'] not in ('flat', 'long')]
bare = sorted(p['name'] for p in KITTED if (p['name'],) + tuple(p['size_mm']) not in SH)
check('every part of a part kit has a shape, but for the two coiled belts', bare == ['A Belt (coiled)', 'B Belt (coiled)'], bare)
check('a shape fits its part: no wider than the box is across, no higher than it is long, and it stands', all(max(s['box_mm'] + [s['high_mm']]) <= (sum(x * x for x in s['size_mm'])) ** .5 + .5 and s['tips_at_deg'] > 0 and len(s['outline_mm']) >= 3 for s in SH.values()))
check('the M3 nut lies flat and is taken over its flats: 5.5 wide in three directions', [round(g['opens_mm'], 1) for g in SH[('M3 Hexnut', 6.3, 6.3, 2.4)]['grips']] == [5.6] * 3)
check('all 15 kinds of screw say shank, head and length', sum('screw' in p for p in V) == 15 and all(p['screw']['head_mm'] > p['screw']['shank_mm'] for p in V if 'screw' in p))
check('the shapes carry the licence of their CAD', json.loads(S.SEED_KIT_PARTS_LISTS[0]['shapes_json'])['licence'] == 'GPL-3.0')

print('\n== 2. one, two and five printers ==')
R = {n: K.storage_search(M, parts_list='voron-0.2', kits=n) for n in (1, 2, 5)}
check('one and two are carried, five become a bench', [R[n]['form'] for n in (1, 2, 5)] == ['kit', 'kit', 'bench'], {n: R[n]['form'] for n in R})
for n, r in R.items():
    check('%d: every piece asked for has a place, none twice' % n, count(r) == asked(V, n), {a: (b, count(r).get(a)) for a, b in asked(V, n).items() if count(r).get(a) != b})
    check('%d: nothing overlaps or sticks out, in drawers and in trays' % n, all(apart(d['cells']) and inside(d['cells'], L, W) for d, L, W in drawers(r)) and all(apart(t['cells']) and inside(t['cells'], t['size_mm'][0], t['size_mm'][1]) for t in r['part_kits']))
check('each carried box stays under the lifting limit; the limit itself: 23 kg only at 25 cm, falling with depth', all(u['total_kg'] <= u['lift_limit_kg'] + .05 for n in (1, 2) for u in R[n]['best']['units'])
      and K.lift_limit(100, K.KNOBS) > K.lift_limit(300, K.KNOBS) and abs(K.lift_limit(100, dict(K.KNOBS, lift_from_mm=750, lift_by_mm=250, coupling=1)) - 23) < 1e-9)
check('five: the drawers fit under the top, the top is larger than the printer, and why no kit is said', R[5]['best']['units'][0]['top']['size_mm'][0] > 243 and R[5]['nearest_kit']['heaviest_box_kg'] > 13, R[5]['nearest_kit'])
check('trays are printed in one piece and there is one for every section and printer', all(t['size_mm'][0] <= 240 and t['size_mm'][1] <= 200 and t['how_many'] == 5 for t in R[5]['part_kits']) and {t['section'] for t in R[5]['part_kits']} == set(ORDER))
check('no floor passes its planning stress or sags more than 1/150', all(d['floor_sag_mm'] <= W / 150 + .01 for r in R.values() for d, L, W in drawers(r)))

check('plywood keeps to what the laser cuts in one piece: 559 in one column, 267 in two, 336 deep, sides of 590', all(u['material'] != 'plywood' or u['inside_mm'][0] <= {1: 559, 2: 267}.get(u['columns'], 169.7) and u['inside_mm'][1] <= 336 for r in R.values() for u in r['best']['units'])
      and not K.unit([dict(d) for d in K.fill(K.clean([dict(name='a', size_mm=[90, 50, 20], g=5, count=9)], 1)[0], 560., 300., K.KNOBS)[0]], 560., 300., 1, 'plywood', _HK['materials']['plywood'], _HK, 'kit', {})['ok'])
check('a bench says that it needs base rails as deep as its top, and that the cabinets alone fall over', 'falls over' in R[5]['best']['stands'] and R[5]['best']['units'][0]['top']['rails_mm'][2] == 665 and R[5]['best']['units'][0]['top']['margin_without_rails'] < 1, R[5]['best']['stands'])
print('\n== 3. arrangement, retrieval, several products ==')
mixed = K.storage_search(M, parts_list='voron-0.2', kits=5, arrangement='mixed')
easy = K.storage_search(M, parts_list='voron-0.2', kits=2, rank='retrieval')
check('mixed drawers cost less than part kits and hold the same pieces', mixed['best']['sheet_usd'] < R[5]['best']['sheet_usd'] and count(mixed) == asked(V, 5))
check('ranked by retrieval no more drawers are opened than ranked by cost', easy['best']['handling']['Voron 0.2']['drawers_opened'] <= R[2]['best']['handling']['Voron 0.2']['drawers_opened'])
bolt = dict(name='M6 x 18', size_mm=[24, 10, 10], g=6, count=20, sections={'a': 12, 'b': 8})
bar = dict(name='bar', size_mm=[180, 20, 20], g=190, count=4, sections={'a': 4})
two = K.storage_search(None, products_json=[dict(name='cart', kits=3, parts=[bolt, bar], product=dict(size_mm=[300, 300, 300])), dict(name='box', kits=2, parts=[dict(bar, count=2, sections={'x': 2})], product=dict(size_mm=[200, 200, 200]))])
check('two products: the bar they share is one stock, 3 x 4 + 2 x 2', two['ok'] and two['shared_stock'] == ['bar'] and count(two) == {'M6 x 18': 60, 'bar': 16}, (two.get('error'), two.get('best') and count(two)))
common = K.storage_search(None, parts_json=[bolt, bar], knobs_json=dict(stock_if_sections=2), form='kit')
check('a small part used in two sections goes to common stock when asked', common['arrangement'] == 'by need' and not common['part_kits'] and count(common)['M6 x 18'] == 20, common.get('error'))

print('\n== 4. refused, not guessed ==')
check('a missing weight, size or count is named', 'g (weight of one)' in K.storage_search(None, parts_json=[dict(name='x', size_mm=[1, 2, 3], count=1)])['error'] and 'size_mm' in K.storage_search(None, parts_json=[dict(name='x', g=1, count=1)])['error'] and 'count' in K.storage_search(None, parts_json=[dict(name='x', g=1, size_mm=[1, 2, 3], count=1.5)])['error'])
big = K.storage_search(None, parts_json=[dict(name='Voron 2.4 panel', size_mm=[503, 483, 3], g=870, count=1)], form='kit')
check('a panel too large for our laser gives no answer and says why', big['verdict'] == 'none' and any('blank' in w or 'does not go' in w for w in big['refused']), big['refused'])
check('it says which gate decided: the quick model, by the blank, and that this holds for the small bed only', [(d['form'], d['gate']) for d in big['decided']] == [('kit', 'the quick model')] and all('blank' in x for x in big['decided'][0]['reasons']) and '600 x 400' in big['decided'][0]['holds_only_for'], big['decided'])
_lot = dict(parts_json=[dict(name='block', size_mm=[150, 150, 150], g=900, count=160)], product_json=dict(size_mm=[300, 300, 300]), form='bench', materials_json=['plywood'])
_open, _cap = K.storage_search(None, **_lot), K.storage_search(None, **dict(_lot, knobs_json=dict(cabinets=[1, 2])))
check('a bench takes as many cabinets as its parts need: no limit of our own', _open['verdict'] == 'found' and _open['best']['cabinets'] > 4 and _open['decided'] == [], (_open.get('error'), _open.get('decided')))
_d = (_cap.get('decided') or [{}])[0]
check('held to two it fails, says by how much, that the knob ended it, and does not call that proven', _cap['verdict'] == 'none' and _d['at_the_end_of_knobs'] == ['cabinets'] and not _d['proven'] and _d['nearest']['too_tall_mm'] > 0 and _d['nearest']['cabinets'] == 2 and '600 x 400' in _d['holds_only_for'], _cap.get('decided'))
check('unknown list, knob, form, material, product count', not any(K.storage_search(M, **a)['ok'] for a in (dict(parts_list='no'), dict(parts_list='voron-0.2', knobs_json={'x': 1}), dict(parts_list='voron-0.2', form='x'), dict(parts_list='voron-0.2', materials_json=['gold']), dict(parts_list='voron-0.2', kits=0))))
check('part kits without sections are refused', not K.storage_search(None, parts_json=[dict(name='b', size_mm=[9, 9, 9], g=1, count=3)], arrangement='part kits')['ok'])
check('a knob row is what the search uses', K.storage_search(SimpleNamespace(objectTables={'KitStorageKnobs': {'a': dict(name='knobs:' + K.VERSION, knobs_json='{"drawer_kg_most": 7}')}}), parts_json=[bar])['knobs']['drawer_kg_most'] == 7)

print('\n== 5. the cabinet builder has the last word ==')
asked_, real_call = [], K.call_analysis


def fake(manager, name, params):
    """stands in for shelving's builder: no drawer deeper than 240, sheets by size; stands only with one drawer out"""
    o = json.loads(params['order_json'])
    asked_.append((name, params['builder'], o))
    W, D = o['inside_mm']
    high = sum(d['high_mm'] + 12 for d in o['columns'][0]) + 24
    if D > 240 or o['form'] == 'kit' and o['open_rule'] == 'all':
        return dict(ok=True, fits=False, why_not=['too deep' if D > 240 else 'falls over'], floors=[], not_checked=[])
    return dict(ok=True, fits=True, why_not=[], outer_mm=[W + 31, D + 54, high], foot_mm=0.0, tail_mm=30.0, floors=[], blanks=[], sheets_used={'6': dict(count=9, m2=2.16)}, empty_kg=5.0, margins=dict(one_out=3.0, all_out=.5), not_checked=['glue'])


J = SimpleNamespace(objectTables=dict(M.objectTables, AnalysisDefinition={'a': dict(name='shelving-cabinet-build')}))
K.call_analysis = fake
b1, b5 = (K.storage_search(J, parts_list='voron-0.2', kits=n) for n in (1, 5))
K.call_analysis = real_call
check('asked by name for the plywood cabinet, every drawer with height, load and heaviest cell, every drawer out first', all(a[0] == 'shelving-cabinet-build' and a[1] == 'plywood-cabinet' for a in asked_) and asked_[0][2]['open_rule'] == 'all'
      and all(set(d) == {'high_mm', 'kg', 'heaviest'} for a in asked_ for c in a[2]['columns'] for d in c))
check('what the builder refuses is not chosen; its reasons are counted', all(u['inside_mm'][1] <= 240 for r in (b1, b5) for u in r['best']['units']) and b1['judged']['kit']['tried'] >= b1['judged']['kit']['fit'] > 0 and b1['built_by'].startswith('shelving'), b1['judged'])
check('a kit that stands with one drawer only says so', 'one drawer at a time' in b1['best']['stands'] and b1['best']['units'][0]['open_rule'] == 'one', b1['best']['stands'])
check('the price is whole sheets without the waste already in the price: 2.16 m2 of 6 mm at 12 / 1.3', abs(b1['best']['units'][0]['sheet_usd'] - 2.16 * 12 / 1.3) < .06, b1['best']['units'][0]['sheet_usd'])
t5 = b5['best']['units'][0]['top']
check('a bench keeps 2.5 with every drawer out, its cabinets as far forward as that allows, and names the gap under the top', b5['form'] == 'bench' and t5['margin_all_out'] >= 2.5 and t5['drawer_clear_mm'] == b5['best']['inside_mm'][1] - t5['cabinet_behind_edge_mm'] > 0 and t5['riser_mm'] >= 0, t5)
check('every piece still has its place', count(b5) == asked(V, 5) and count(b1) == asked(V, 1))

print('\n== 6. a bench with arms, in shelving\'s frame ==')
frames, tops = [], []


def fake2(manager, name, params):
    if name == 'shelving-bench-top':
        o = json.loads(params['order_json'])
        tops.append(o)
        return dict(fits=True, why_not='', layers=5, thick_mm=30.0, kg=12.0, sheets_used={'6': dict(count=18, m2=4.32)}, not_checked=[])
    if name != 'shelving-bench-frame':
        return fake(manager, name, params)
    o = json.loads(params['order_json'])
    frames.append(o)
    hard = max([m['jam_n'] for m in o['machines']] or [0]) > 300
    slot = dict(kind='slotted bar', kg=10.0, bar_m=14.0, sway_mm=2.0, top_bar_high_mm=30.0)
    return dict(ok=True, best=slot, others=[dict(kind='plywood bar', kg=24.0, bar_m=14.0, sway_mm=2.5, top_bar_high_mm=80.0 if hard else 48.0, sheets_used={'6': dict(count=34, m2=8.16)})], ruled_out=[], not_checked=['a lapped corner'])


JF = SimpleNamespace(objectTables=dict(M.objectTables, AnalysisDefinition={'a': dict(name='shelving-cabinet-build'), 'b': dict(name='shelving-bench-frame')}))
K.call_analysis = fake2
hand, own, own_heavy, sold = (K.storage_search(JF, parts_list='voron-0.2', kits=5, **a) for a in (dict(), dict(arms=1), dict(arms=1, arm='openarm-own-b7'), dict(arms=1, arm='openarm-published')))
small = K.storage_search(JF, parts_list='voron-0.2', kits=1, arms=1)
K.call_analysis = lambda m, n, p: fake(m, n, p) if 'cabinet' in n else dict(ok=False, error='the order is not right')
wrong = K.storage_search(JF, parts_list='voron-0.2', kits=5)
K.call_analysis = real_call
check('an order the frame cannot read is an error, not a bench that does not fit', not wrong['ok'] and 'shelving-bench-frame' in wrong['error'], wrong)
check('every field of a frame order holds a number, but for hz_least', all(isinstance(o[x], (int, float)) for o in frames for x in ('deep_mm', 'high_mm', 'lift_mm', 'top_kg', 'press_n', 'push_n', 'sway_mm', 'sag_mm', 'load_factor', 'place_mm')))
th, to = (r['best']['units'][0]['top'] for r in (hand, own_heavy))
check('a bench with the seven-joint arm says that this arm is not ready; ours of four joints says nothing', '39 kg' in own_heavy['arm'].get('not_yet', '') and 'not_yet' not in own['arm'])
check('with arms and no name it is our own arm with our own drives; the bought one only when named', own['arm']['name'] == 'openarm-own-a' and own['arm']['motors'].startswith('our own in the joints') and 'HAND still has a bought one' in own['arm']['motors'] and sold['arm']['motors'].startswith('bought') and hand['arm'] is None)
check('an arm asks for a bench even for one printer', small['form'] == 'bench' and small['best']['units'][0]['arms'])
check('the frame is asked for person and arm; the stuck arm at the nearest contact: 115 x 648 / 330', all(o['press_n'] == 1000 and o['push_n'] == 200 for o in frames) and {m['jam_n'] for o in frames for m in o['machines'] if m['name'].startswith('openarm-own-a')} == {225.8})
check('only laser-cut bars are taken, though slotted ones were lighter', th['frame']['kind'] == 'plywood bar' and abs(th['frame']['usd'] - 8.16 * 12 / 1.3) < .1 and th['riser_mm'] == 0)
JB = SimpleNamespace(objectTables=dict(M.objectTables, AnalysisDefinition={i: dict(name=n) for i, n in enumerate(('shelving-cabinet-build', 'shelving-bench-frame', 'shelving-bench-top'))}))
K.call_analysis = fake2
tb_ = K.storage_search(JB, parts_list='voron-0.2', kits=5)
_nf, _nt = len(frames), len(tops)
cr_ = K.storage_search(JB, parts_list='voron-0.2', kits=5, cradle='yes')
_cf, _ct = frames[_nf:], tops[_nt:]
cr_kit = K.storage_search(JB, parts_list='voron-0.2', kits=1, form='kit', cradle='yes')
K.call_analysis = real_call
tt = tb_['best']['units'][0]['top'] if tb_.get('best') else {}
check('the top comes from its own builder: layers, thickness, sheets; the bay it spans is the one of the frame', tt.get('layers') == 5 and tt['size_mm'][2] == 30.0 and abs(tt['usd'] - 4.32 * 12 / 1.3) < .1 and tops and tops[_nt - 1]['press_n'] == 1000 and all(isinstance(v, (int, float)) for v in tops[_nt - 1].values()), tb_.get('error') or tt)
check('higher top bars push the cabinets down: asked again with 80', to['frame']['top_bar_high_mm'] == 80 and to['frame']['lift_mm'] == th['frame']['lift_mm'] - 32, (to['frame'], th['frame']))
_u = cr_['best']['units'][0] if cr_.get('best') else {}
_o, _f = (_u.get('top') or {}).get('cradle') or {}, _cf[-1] if _cf else {}
check('a cradle gets a bay of its own: 330 clear, no cabinet in it, only the cradle and the printer on the rails; bars and bays fill the top', _o and _f['bays_mm'].count(330.0) == 1 and _f['cabinet_kg'][_f['bays_mm'].index(330.0)] == 7.7
      and len(_f['cabinet_kg']) == _u['cabinets'] + 1 and abs(sum(_f['bays_mm']) + (len(_f['bays_mm']) + 1) * 48 - _u['outer_mm'][0]) < 0.6, cr_.get('refused') or cr_.get('error') or _f)
check('the top is asked for an opening right over that bay, a strip before and behind; it is not called judged by a builder that knows none', _ct[-1]['opening']['wide_mm'] == 330.0 and abs(_ct[-1]['opening']['x_mm'] - (sum(_f['bays_mm'][:_o['bay'] - 1]) + _o['bay'] * 48)) < 0.6
      and _ct[-1]['opening']['y_mm'] * 2 + 485 == _u['outer_mm'][1] and str(_o['judged']).startswith('NOT judged') and all('opening' not in o for o in tops[:_nt]), _o)
check('every drawer stays as it was, every piece in its place; the bench is longer by the bay; no cradle in a carried kit', count(cr_) == asked(V, 5) and _u['outer_mm'][0] > tb_['best']['units'][0]['outer_mm'][0] and not cr_kit['ok'])
p_ = own['best']['units'][0]['pushed']
check('with empty drawers a stuck arm of ours tips it, a person alone does not: it says fasten and with what', p_['by_a_person']['margin'] > 1 > p_['with_an_arm_stuck']['margin'] and p_['with_an_arm_stuck']['fasten'] and p_['with_an_arm_stuck']['pull_n'] > 0 and 'fastened to the floor' in own['best']['stands'], p_)
h0, h4 = (K.held_down(64.0, 665.0, 900.0, 200.0, dict(K.KNOBS, arm_shoulder_mm=x), 380.0) for x in (0.0, 400.0))
check('by hand: 64 kg on 665, 200 N at 900 and 380 at 1300: margin 0.31, and more pull on the anchors than with the arm at the top', abs(h4['margin'] - 64 * 9.81 * 332.5 / (200 * 900 + 380 * 1300)) < .006 and h4['pull_n'] > h0['pull_n'] * 1.3, (h0, h4))
_u4 = dict(outer_mm=[2000, 600, 900], top=dict(size_mm=[2000, 600, 20]), drawers=[[dict(high=100), dict(high=100)] for _ in range(4)])
_r4 = [K.drawers_reached(_u4, dict(reach_mm=x), n, K.KNOBS) for x, n in ((648, 1), (600, 1), (400, 1), (648, 2))]
check('reach by hand: the top front lies hypot(300, 420) = 516 away, the next 612; 250 along the bench makes 574 and 661: one arm gets 2 of 8, on a rail 8; an arm of 600 gets 2 and 4, of 400 none; two arms get 4', [(q['at_best'], q['at_best_on_a_rail']) for q in _r4] == [(2, 8), (2, 4), (0, 0), (4, 8)], _r4)
check('arms on a carried kit, half an arm and an unknown arm are refused', not any(K.storage_search(M, parts_list='voron-0.2', **a)['ok'] for a in (dict(arms=1, form='kit'), dict(arms=.5), dict(arms=1, arm='x'))))
check('without the frame analysis the arm is said to be unchecked', 'NOT CHECKED' in K.storage_search(M, parts_list='voron-0.2', kits=5, arms=1)['arm']['borne_by'])

print('\n== 7. trays set out for a robot ==')
wants = []


def fake3(manager, name, params):
    if name != 'shelving-part-trays':
        return fake2(manager, name, params)
    os_ = json.loads(params['order_json'])
    wants.extend(os_)
    each = [posed_one(o) for o in os_]
    return dict(ok=True, fits=all(e['fits'] for e in each), orders=each, sheets_used={'3': dict(count=8, m2=1.92), '6': dict(count=8, m2=1.92)} if params['made'] == 'laser' else {})


def posed_one(o):
    if o['drawer_mm'][2] < 70:
        return dict(ok=True, fits=False, why_not=['too high'], trays=[], not_checked=[])
    pl = [dict(part=p['name'], no=i, at_mm=[0, 0], turned=0, size_mm=p['size_mm'], grip=None if 'Belt' in p['name'] else dict(width_mm=5)) for p in o['parts'] for i in range(p['count'])]
    return dict(ok=True, fits=True, why_not=[], not_checked=[], trays=[dict(outer_mm=[200.0, 318.0, 60.0], kg=.4, full_kg=.4 + sum(p['g'] * p['count'] for p in o['parts']) / 1000, stacks_mm=58, handles=[], places=pl, cells=[])])


JT = SimpleNamespace(objectTables=dict(M.objectTables, AnalysisDefinition={i: dict(name=n) for i, n in enumerate(('shelving-cabinet-build', 'shelving-bench-frame', 'shelving-part-trays'))}))
wide = {'cabinets': [2, 3, 4, 5, 6], 'posed_deep_mm': [240]}
K.call_analysis = fake3
one, every, none = (K.storage_search(JT, parts_list='voron-0.2', kits=3, arms=1, knobs_json=wide, **a) for a in (dict(), dict(robot_ready=3), dict(robot_ready=0)))
K.call_analysis = real_call
check('one arm: one printer set out, two poured, every piece in its place once', one['robot_ready']['products'] == 1 and count(one) == asked(V, 3) and {t.get('how_many') for t in one['part_kits'] if t.get('posed')} == {1} and {t['how_many'] for t in one['part_kits'] if not t.get('posed')} == {2}, one.get('error') or one['robot_ready'])
check('all three set out, and none: nothing lost either way', count(every) == asked(V, 3) == count(none) and all(t.get('posed') for t in every['part_kits']) and none['robot_ready'] is None, every.get('error'))
check('the tray builder gets shapes, screws, our narrow tips and each section once a size', all(('shape' in p) != bool(p['screw']) or 'Belt' in p['name'] for o in wants for p in o['parts']) and all(o['jaw']['wide_mm'] == 12 for o in wants) and one['robot_ready']['by_hand'] == ['A Belt (coiled)', 'B Belt (coiled)'])
check('a build finds its trays: eleven lifted, set out or poured', all(r['best']['handling']['Voron 0.2']['trays_lifted'] == 11 for r in (one, every, none)), [r['best']['handling'] for r in (one, every, none)])

check('laser trays are priced by whole sheets: 1.92 m2 of 3 and of 6 mm at 12 / 1.3 a m2 of 6', one['trays_made'] == 'laser' and abs(one['tray_usd'] - (sum(t['tray_kg'] * t['how_many'] for t in one['part_kits'] if not t.get('posed')) * 20 + 1.92 * (9 / 6) * 12 / 1.3)) < .3, one['tray_usd'])

print('\n== 8. a second real product: the OpenArm with our own drives ==')
OA = json.loads(S.SEED_KIT_PARTS_LISTS[1]['parts_json'])
heavy = [p for p in OA if p['need'] == 'heavy']
check('seven drives of ours, no joint motor of the maker\'s; about 26 kg an arm, the units weighed whole', len(heavy) == 7 and all('MechArmJointDrive' in p['mass_basis'] or 'majd-openarm-b7' in p['mass_basis'] for p in heavy) and not any(p['name'].startswith('DM') for p in OA) and 25 < sum(p['g'] * p['count'] for p in OA) / 1000 < 28)
both = K.storage_search(M, products_json=[dict(parts_list='voron-0.2', kits=2), dict(parts_list='openarm-own-b7', kits=1)], form='bench')
held_ = [d for d, _, _ in drawers(both)] if both.get('best') else []
both_n = asked(V, 2)
for a, b in asked(OA, 1).items():
    both_n[a] = both_n.get(a, 0) + b
check('both in one bench, every piece of both in its place', both.get('best') and count(both) == both_n, both.get('error') or both.get('refused'))
al = {(a['thread_mm'], a['long_mm']): [k['head_high_mm'] for k in a['kinds']] for a in both['screws_alike']}
check('screws of one length with other heads are pointed out, not merged: M3 x 6, 8 and 10, round heads of 2 mm against cap heads of 3', set(al) == {(3.0, 6.0), (3.0, 8.0), (3.0, 10.0)} and al[(3.0, 10.0)] == [2.0, 3.0] and not both['shared_stock'], (al, both['shared_stock']))
check('heavy drives lie alone and below what is lighter', held_ and all(d['holds'] == ['heavy'] for d in held_ if 'heavy' in d['holds']) and all(c[i]['kg'] >= c[i + 1]['kg'] - 1e-9 for u in both['best']['units'] for c in u['drawers'] for i in range(len(c) - 1)))

# the arm with four of our drives, no long cords
_oa = next(r for r in S.SEED_KIT_PARTS_LISTS if r['name'] == 'openarm-own-a')
_ap = json.loads(_oa['parts_json'])
_kg = sum(p['g'] * p['count'] for p in _ap) / 1000
check('the four-joint arm: four drives of ours with their ends, the bench carries the weight of its parts, the maker\'s motors only in the hand', sum(p['need'] == 'heavy' for p in _ap) == 4 and abs(_HK['arms']['openarm-own-a']['kg'] - _kg) < 0.2 and [p['name'] for p in _ap if 'DM4' in p['name']] == ['Hand motor DM4310'], _kg)
_one = K.storage_search(M, parts_list='openarm-own-a')
_lies = {}
for q in __import__('maker_kits.custom.kit_storage_keep', fromlist=['places']).places(_one):
    _lies[q['part']] = _lies.get(q['part'], 0) + q['pieces']
check('its parts go into boxes one person carries, every piece in its place', _one['form'] == 'kit' and _lies == {p['name']: p['count'] for p in _ap}, _one.get('refused') if not _one.get('best') else {p['name']: (p['count'], _lies.get(p['name'])) for p in _ap if p['count'] != _lies.get(p['name'])})
_hv = [K.storage_search(M, parts_list=l, arms='1', arm='openarm-own-a').get('arm') or {} for l in ('voron-0.2', 'openarm-own-a')]
check('what one arm cannot lift is named: nothing of the Voron, the four drives of the arm itself', _hv[0].get('too_heavy') == [] and [x['part'] for x in _hv[1].get('too_heavy', [])] == ['Our drive for joint%d' % i for i in (2, 1, 4, 6)], _hv)
_tn = json.loads(next(r for r in S.SEED_KIT_PARTS_LISTS if r['name'] == 'voron-0.2')['turning_json'])
check('the printer is turned over three times while it is built, all about one axis and with little torque; it ends upright', len(_tn['turns']) == 3 and sum(t['turns_deg'] for t in _tn['turns']) == 360 and max(t['torque_nm'] for t in _tn['turns']) < 1.0 and _tn['turns'][-1]['to'] == 'upright', _tn)
_cheap = [dict(r, usd_m2_mm=r['usd_m2_mm'] / 2) for r in __import__('maker_kits.maker_kits_storage_seed', fromlist=['ROWS']).ROWS['KitSheetMaterial']]
_half, _full = (K.storage_search(SimpleNamespace(objectTables=dict(M.objectTables, **t)), parts_list='voron-0.2', materials_json='["plywood"]')['best']['sheet_usd'] for t in ({'KitSheetMaterial': {r['name']: r for r in _cheap}}, {}))
check('materials and arms are rows: half the price in the row, half the cost of sheet; one arm is the default and every arm names its build', abs(_half * 2 - _full) < 0.3 and [a['is_default'] for a in _HK['arms'].values()].count(True) == 1 and all(a['build_ref'].startswith('arm-') for a in _HK['arms'].values()), (_half, _full))
# a store kept as rows
from maker_kits.custom import kit_storage_keep as KK  # noqa: E402
W = SimpleNamespace(objectTables=dict(M.objectTables))
kp = KK.keep(W, title='One Voron', parts_list='voron-0.2', kits='1', form='', arms='')
rows_ = list(W.objectTables.get('KitStoragePlace', {}).values())
lies = {}
for q in rows_:
    lies[q['part']] = lies.get(q['part'], 0) + q['pieces']
check('a kept store has a place for every piece, trays opened up', kp.get('ok') and lies == asked(V, 1) and all(q['design_ref'] == kp['current_ref'] for q in rows_) and any(q['tray'] for q in rows_) and any(not q['tray'] for q in rows_), kp)
kp2 = KK.keep(W, title='One Voron', parts_list='voron-0.2', kits='1')
kp3 = KK.keep(W, title='One Voron', parts_list='voron-0.2', kits='1', materials_json='["steel"]')
check('asked again: nothing doubled; asked otherwise under the same title: one design, a new revision, its own places', kp2['current_ref'] == kp['current_ref'] and len(W.objectTables['KitStorageDesign']) == 1 and kp3['current_ref'] != kp['current_ref']
      and sum(q['design_ref'] == kp['current_ref'] for q in W.objectTables['KitStoragePlace'].values()) == len(rows_) and W.objectTables['KitStorageDesign']['store:one-voron']['material'] == 'steel')
_posed = dict(part_kits=[dict(name='X: A posed', cells=[dict(holds=[dict(part='nut', pieces=1)])], places=[dict(part='nut', at_mm=(20.0, 10.0, 3.0), size_mm=(6.0, 4.0, 2.0), grip=dict(width_mm=4.0, along='y'))])],
              best=dict(units=[dict(drawers=[[dict(high_mm=50, cells=[dict(holds=[dict(part='X: A posed #1', pieces=1)], at_mm=[0, 0], size_mm=[100, 80])])]])]))
_pp = KK.places(_posed)
check('a piece set out for a robot keeps its own corner and where the jaw closes', len(_pp) == 1 and (_pp[0]['from_left_mm'], _pp[0]['from_front_mm'], _pp[0]['drawer'], _pp[0]['tray']) == (17.0, 8.0, 1, 'X: A posed #1')
      and json.loads(_pp[0]['robot_grip_json']) == dict(width_mm=4.0, along='y', middle_mm=[20.0, 10.0, 3.0]), _pp)
no = KK.keep(W, title='Too heavy', parts_json=json.dumps([dict(name='block', size_mm=[100, 100, 100], g=60000, count=3)]), form='kit')
check('a store that cannot be is kept with its reasons; no title or an unknown list: refused', no.get('ok') and no['verdict'] == 'nothing passes' and json.loads(W.objectTables['KitStorageDesign']['store:too-heavy']['refused_json'])
      and not KK.keep(W, parts_list='voron-0.2')['ok'] and not KK.keep(W, title='x', parts_list='nothing')['ok'], no)

print('\n== the larger parts kept within reach ==')
from maker_kits.custom import kit_ways as KW  # noqa: E402
from shelving.custom import storage_kinds as SK  # noqa: E402
check('the search is marked as one that only reads, its helper is not', getattr(K.storage_search, 'polari_read_only', False) is True and not getattr(K.drawers_reached, 'polari_read_only', False))
JW = SimpleNamespace(objectTables=dict(M.objectTables, AnalysisDefinition={'a': dict(name=KW.LAYOUT)}))
KW.call_analysis = lambda m, n, p: SK.kinds_layout(m, **p)
acc = {a: K.storage_search(JW, parts_list='voron-0.2', form='bench', access=a) for a in ('hand', 'gripper', 'both')}
plain = K.storage_search(JW, parts_list='voron-0.2', form='bench')
check('each found, every piece in its place once, nothing in another', all(r.get('best') and count(r) == asked(V, 1) and all(apart(d['cells']) for d, _, _ in drawers(r)) for r in acc.values()), {a: r.get('error') or r.get('refused') for a, r in acc.items()})
size_ = {p['name']: sorted(p['size_mm'], reverse=True) for p in V}
spans = [(a, h['part'], d['kept'], size_[h['part']][2 if d['kept'] in ('on edge', 'standing') else 1]) for a in ('gripper', 'both') for d, _, _ in drawers(acc[a]) if d['kept'] for c in d['cells'] for h in c['holds']]
check('BY HAND: every larger part lies so that what the jaw closes over, its thickness on edge or its width lying, and 1 mm of play go into the 66 it opens', spans and all(q[3] + 1 <= 66 for q in spans if q[1] not in acc[q[0]]['access']['no_way']), [q for q in spans if q[3] + 1 > 66][:5])
check('a panel of 212 is gripped on its edge, so its drawer is taller than those tried without access', any(d['high_mm'] in K.KNOBS['reach_heights_mm'] and any(h['part'] == 'Bottom Panel' for c in d['cells'] for h in c['holds']) for d, _, _ in drawers(acc['gripper'])))
check('without access nothing changes: no way is named, no taller drawer', plain['access'] is None and not any(d['kept'] for d, _, _ in drawers(plain)) and all(d['high_mm'] in K.KNOBS['heights_mm'] for d, _, _ in drawers(plain)))
big = [dict(name='block', size_mm=[120, 110, 100], g=900, count=2, need='body'), dict(name='bar', size_mm=[200, 15, 15], g=100, count=3, need='long')]
r = K.storage_search(JW, parts_json=json.dumps(big), form='kit', access='gripper')
check('what no way makes reachable is named and still gets its place', r.get('best') and r['access']['no_way'] == ['block'] and count(r) == {'block': 2, 'bar': 3}, r.get('error') or r.get('refused'))
two = [dict(name='plate', size_mm=[150, 100, 3], g=80, count=1, need='flat'), dict(name='plate', size_mm=[120, 90, 3], g=60, count=1, need='flat')]
r = K.storage_search(JW, parts_json=json.dumps(two), form='kit', access='both')
check('two parts of one name and different sizes both get a place', r.get('best') and count(r) == {'plate': 2}, r.get('error') or r.get('refused'))
check('refused: an unknown one, mixed drawers, and access where shelving is not there', not any(q['ok'] for q in (K.storage_search(JW, parts_list='voron-0.2', access='foot'), K.storage_search(JW, parts_list='voron-0.2', access='hand', arrangement='mixed'), K.storage_search(M, parts_list='voron-0.2', access='hand'))))
_jk = dict(K.KNOBS)
def _hand_free(d, W, D):
    """written again from the drawing: a ball of 35 whose lowest point hangs 20 over the tips, over every part; whatever rises above that must be 35 away"""
    L, S = max(W, D), min(W, D)
    for x, y, up, h, p_ in d['grabs']:
        low = up - min(10, h / 2) + 20
        if d['high'] > low + 1e-9 and min(x, y, L - x, S - y) < 35:
            return (p_, 'wall')
        for c in d['cells']:
            t = max(g[2] for g in d['grabs'] if c[0] <= g[0] <= c[0] + c[2] and c[1] <= g[1] <= c[1] + c[3])
            dx, dy = max(c[0] - x, 0, x - c[0] - c[2]), max(c[1] - y, 0, y - c[1] - c[3])
            if t > low + 1e-9 and (dx or dy) and dx * dx + dy * dy < 35 * 35:
                return (p_, [a for a, _ in c[4]])
_rows_v = K.clean(V, 1)[0]
_laid = {n: KW.lay(JW, [p for p in _rows_v if p['need'] == n], [(360.0, 260.0), (560.0, 300.0)], ('jaw',), _jk)[0] for n in ('flat', 'long', 'body', 'board')}
_got = [(n, i, _hand_free(d, *i)) for n, v in _laid.items() for i, (ds, _, _) in v.items() if ds for d in ds]
check('ROOM FOR THE HAND: nothing within 35 of a part rises more than 20 over the tips, neighbour or wall', len(_got) >= 8 and not any(q[2] for q in _got), [q for q in _got if q[2]][:3])
_fl = [d for ds, _, _ in _laid['flat'].values() if ds for d in ds if d['way'] == 'on edge']
check('the strip before the closed fronts: no part to be gripped has its middle within 35 of the back', all(S_ - g[1] >= 35 for v in _laid.values() for (_, S_), (ds, _, _) in v.items() if ds for d in ds for g in d['grabs']))
check('low panels are raised: in a drawer on edge all tops are level', _fl and all(len({round(g[2], 6) for g in d['grabs']}) == 1 for d in _fl))
KW.call_analysis = real_call

print('\n== an arm on a carriage ==')
from maker_kits.custom import kit_reach as KR  # noqa: E402
import numpy as _np  # noqa: E402
from maker_kits.custom import arm_poses as AP_  # noqa: E402
cars = K.rows_held(None, 'KitArmCarriage')
check('carriages are rows, each with its basis; the gantry locks every 100 from 800 to 1300', set(cars) == {'overhead-gantry', 'bench-gantry', 'front-gantry-tray', 'front-gantry-level', 'front-gantry', 'rail-on-top', 'fixed-on-top'} and all(c['basis'] and c['mountings'] for c in cars.values()) and cars['front-gantry']['heights_mm'] == [800, 900, 1000, 1100, 1200, 1300])
check('refused: an unknown one, one without an arm, one that asks for hands only', not any(K.storage_search(JW, parts_list='voron-0.2', **q)['ok'] for q in (dict(arms=1, carriage='crane'), dict(carriage='front-gantry'), dict(arms=1, carriage='front-gantry', access='hand'))))
from mech_pulleys import mech_pulleys_seed as _PS  # noqa: E402
_arm_rows = {'MechArmBuild': _PS.SEEDS['MechArmBuild'], 'MechArmDefinition': _PS.SEED_ARMS}
_kn = {r['name']: json.loads(r['knobs_json']) for r in S.SEED_KIT_STORAGE_KNOBS}
P_, why_ = KR.poses_of(None, _HK['arms']['openarm-own-a'], lambda c: _arm_rows.get(c, []), _kn)
check('our arm is read from its rows; an arm whose shape is not held is not judged, and says so', P_ is not None and abs(P_.reach - 648) < 1 and KR.poses_of(None, _HK['arms']['so-arm-102'], lambda c: _arm_rows.get(c, []), _kn)[0] is None, why_)
_dr = lambda parts, high: dict(high=high, needs=['long'], kg=1.0, cells=[(x, y, 15.0, 100.0, [(n, 1)], .1) for x, y, n in parts], grabs=[(x + 7.5, y + 50.0, 15.0, 15.0, n) for x, y, n in parts])
_un = dict(inside_mm=[500.0, 300.0], top=dict(size_mm=[620, 665, 24], work_height_mm=900, cabinet_behind_edge_mm=0, frame=dict(lift_mm=560)), cabinets_built=[dict(outer_mm=[600, 330, 200])], drawers=[[_dr([(100, 100, 'bar'), (350, 100, 'rod')], 25.0), _dr([(240, 100, 'bar'), (60, 100, 'drive')], 25.0)]])
_w = dict(bar=100.0, rod=100.0, drive=5000.0)
_f, _x = (KR.judge(_un, P_, cars[c], 1.1, _w) for c in ('front-gantry-level', 'fixed-on-top'))
check('two drawers under a top: the gantry before the bench serves both from its lock places, an arm fixed on the top does not', _f['served'] == 2 and _f['taken'] == _f['asked'] == 6 // 2 and _x['served'] < 2 and all(p[1] in cars['front-gantry']['heights_mm'] and p[0] % 37.5 == 0 for g in _f['each'] for p in g['places']), (_f['served'], _f['taken'], _f['asked'], _x['served']))
check('what is heavier than the arm lifts is left to others and named', _f['left_to_others'] == ['drive'])
_tall = json.loads(json.dumps(_un)); _tall['drawers'][0][1]['high'] = 120.0
check('the same bar at the foot of a wall of 120 beside it is not reached', KR.judge(dict(_tall, drawers=[[dict(_tall['drawers'][0][1], cells=[[2, 2, 15, 100, [['bar', 1]], .1]], grabs=[[9.5, 52, 15, 15, 'bar']])]]), P_, cars['front-gantry-level'], 1.1, _w)['taken'] == 0)

print('\n== the fewest stops, and where things are put down ==')
_can = {(0, 1): 0b0011, (1, 1): 0b0110, (2, 1): 0b1100, (3, 1): 0b1001, (4, 1): 0b0010}
check('the fewest places: four things in two places, where taking the first that helps could need more', len(KR.fewest(_can)[0]) == 2 and KR.fewest(_can)[1] and KR.fewest({}) == ([], True))
import itertools as _it, random as _rnd  # noqa: E401, E402
_rn = _rnd.Random(7)


def _by_hand(can):
    whole = 0
    for b in can.values():
        whole |= b
    for n in range(0, len(can) + 1):
        for c in _it.combinations(can.values(), n):
            t = 0
            for b in c:
                t |= b
            if t == whole:
                return n


def _agrees(can):
    f, sure = KR.fewest(can)
    t = whole = 0
    for p in f:
        t |= can[p]
    for b in can.values():
        whole |= b
    return sure and t == whole and len(f) == _by_hand(can)


check('against every combination tried by hand on 200 random cases: the same number, nothing left out', all(_agrees({(i, 0): _rn.randrange(1, 512) & _rn.randrange(1, 512) for i in range(8)}) for _ in range(200)))
check('way from rest to rest: 2 s over 0.5 m at 0.5 m/s2 never reaching speed; 300 mm/s over 2400 takes 8 s and 0.6 s more', abs(KR.moving_s(500, 1e9, 0.5) - 2.0) < 1e-9 and abs(KR.moving_s(2400, 300, 0.5) - 8.6) < 1e-9 and KR.moving_s(0, 300, 0.5) == 0)
from mech_axis_specs import mech_axis_specs_seed as _AS  # noqa: E402
_sp = KR.speeds_of(lambda c: _AS.SEED_MAS_SPECS if c == 'MechMotionSpec' else [], cars['front-gantry-tray'])
check('the gantry runs at the speeds of its own rows; a carriage that names none is not timed', _sp == dict(along=(300.0, 0.5), up=(100.0, 0.5)) and KR.speeds_of(lambda c: _AS.SEED_MAS_SPECS, cars['rail-on-top']) is None, _sp)
_ro = {c: KR.rounds(_un, P_, cars[c], _f, 1.1, _w, _sp) for c in ('front-gantry-tray', 'front-gantry-level')}
_t, _o = _ro['front-gantry-tray'], _ro['front-gantry-level']
check('never more places than were enough before; every drawer emptied and pushed shut again', all(len(d['places']) <= g['locks'] and d['closes'] and d['grips'] == g['asked'] for q in _ro.values() for d, g in zip(q['each'], _f['each'])), _t['each'])
check('with a tray beside the arm nothing costs a trip; from these low places the top is out of reach, and each thing put there costs one or finds no place', _t['trips_to_put_down'] == _t['no_place_to_put'] == 0 and _o['trips_to_put_down'] + _o['no_place_to_put'] > 0 and _t['locks_all'] < _o['locks_all'] and _t['gantry_min'] <= _o['gantry_min'], (_t['locks_all'], _o['locks_all'], _o['trips_to_put_down']))
check('without speeds: counted, not timed; a tray says how often it fills', 'gantry_min' not in KR.rounds(_un, P_, cars['front-gantry-tray'], _f, 1.1, _w) and _t['trayfuls'] == 1 and 'trayfuls' not in _o)

_rd = KR.Riding(dict(size_mm=[300, 250, 40], most_kg=1.0))
_all = [(x * 12.5, y * 12.5) for y in range(1, 20) for x in range(1, 24)]
_got = [_rd.put((100.0, 100.0, 0.1, 'box'), 20.0, _all) for _ in range(7)]
check('six boxes of 100 find room in a tray of 300 x 250, the seventh does not; none overlap', all(_got[:6]) and _got[6] is None and all(abs(a[0] - b[0]) >= 100 or abs(a[1] - b[1]) >= 100 for a, b in _it.combinations(_got[:6], 2)), _got)
_rd = KR.Riding(dict(size_mm=[300, 250, 40], most_kg=1.0))
_hi, _lo = _rd.put((50.0, 50.0, 0.1, 'post'), 200.0, _all), _rd.put((50.0, 50.0, 0.1, 'bolt'), 10.0, _all)
check('a low thing keeps 35 from a post; what is too heavy for the tray finds no place', math.hypot(max(abs(_hi[0] - _lo[0]) - 25, 0), max(abs(_hi[1] - _lo[1]) - 25, 0)) >= 35 and _rd.put((20.0, 20.0, 0.9, 'lead'), 10.0, _all) is None, (_hi, _lo))
_big = json.loads(json.dumps(_un))
for _d in _big['drawers'][0]:
    _d.update(cells=[[x, y, 110.0, 100.0, [['bar', 1]], .1] for x in (10, 130, 250, 370) for y in (30, 150)], grabs=[[x + 55.0, y + 50.0, 15.0, 15.0, 'bar'] for x in (10, 130, 250, 370) for y in (30, 150)])
_bj = KR.judge(_big, P_, cars['front-gantry-tray'], 1.1, _w)
_br = KR.rounds(_big, P_, cars['front-gantry-tray'], _bj, 1.1, _w, _sp, keep_moves=True)
_mv = [a for d in _br['each'] for a in d['moves']]
_open, _ok = False, True
for a in _mv:
    _ok &= not (a['do'] == 'swap' and _open) and not (a['do'] == 'take' and not _open)
    _open = {'pull': True, 'push': False}.get(a['do'], _open)
check('sixteen wide bars fill more than one tray: it is changed by the gantry, never with a drawer open, and every bar is taken once', _br['tray_changes'] >= 2 and _br['trayfuls'] == _br['tray_changes'] + 1 and sum(f['things'] for f in _br['each_trayful']) == _br['grips'] == _bj['taken'] and _ok and not _open and _br['no_place_to_put'] == 0, (_br['tray_changes'], _br['trayfuls'], _br['grips'], _bj['taken']))
check('no drawer is opened only to be shut again', not any(a['do'] == 'pull' and b['do'] == 'push' for a, b in zip(_mv, _mv[1:])))
_jb = KR.jobs_of(_un, cars['front-gantry-tray'], 1.1, _w)[0][0]
_sv = lambda feet: [AP_.serve(P_, _np.array([x, 350.0, h]), AP_.turns(_np.array([1.0, 0, 0]))[1], dict(_jb, feet=[feet] * len(_jb['trays']), pull=False), _np.array([1.0, 0, 0]), _np.array([0, 0, 1.0]))['trays'].count(True) for h in (800.0, 900.0, 1000.0) for x in range(-200, 401, 75)]
check('what the arm carries must miss the gantry\'s column too: a narrow thing is lifted from some place, one 1200 wide from none', max(_sv((15.0, 100.0))) > 0 and max(_sv((1200.0, 600.0))) == 0, (max(_sv((15.0, 100.0))), max(_sv((1200.0, 600.0)))))
_wk = K.place_of_work
check('the data says what the top is for and how parts get to the assembly; what nobody stated is called so', _wk('bench', '', '', '')['top_use'] == 'workspace' and _wk('bench', '', '', '')['top_use_by'] != 'stated' and _wk('bench', 'storage only', 'a person carries it', '')['handover'] == 'a person carries it' and _wk('kit', '', '', '')['handover'] == 'not settled' and _wk('bench', '', '', '')['assembly_note'] and not K.storage_search(JW, parts_list='voron-0.2', top_use='table')['ok'])
check('whether the fetching arm could also work on the top is worked out for every lock height', [q['height_mm'] for q in _t['top_reach']] == [800, 900, 1000, 1100, 1200, 1300] and _t['top_reach'][0]['spots'] == 0, _t['top_reach'])
check('the two shelves lie where the lift gets to', all(800 <= q[1] <= 1300 for a in _mv if a['do'] == 'swap' for q in a['way']))

print('\n== the top is the workspace: trays onto one marked place ==')
_pl = K.rows_held(None, 'KitTrayPlace')['tray-place-a']
check('the place belongs to the bench: front right corner, a person may set a tray there as well as a gantry', KR.place_on(_pl, [934, 665]) == (624.0, 10.0, 300, 250) and {'person', 'overhead-gantry'} <= set(_pl['set_by']))
for _c in ('overhead-gantry', 'bench-gantry'):
    _q = KR.judge(_big, P_, cars[_c], 1.1, _w)
    _d = KR.rounds(_big, P_, cars[_c], _q, 1.1, _w, None, keep_moves=True, place=_pl)
    _dl = [a for d in _d['each'] for a in d['moves'] if a['do'] == 'deliver']
    _steps = [x for a in _dl for x in a['steps']]
    _one = all((a[:2] == b[:2]) or (a[2] == b[2]) for x in _dl for a, b in zip(x['steps'], x['steps'][1:]))
    check(_c + ': every tray comes onto the top, the last too; the arm folds clear and the lift goes high enough', len(_dl) == _d['trayfuls'] == _d['on_the_top']['delivered'] >= 2 and _d['on_the_top']['arm_folds_clear'] and _d['on_the_top']['stays_on_the_lift'] and max(x[1] for x in _steps) == 1500, _d['on_the_top'])
    check(_c + ': fork and carriage never move together; the emptied tray leaves before the full one comes', _one and len(_dl[0]['steps']) < len(_dl[1]['steps']), _dl[1]['steps'])
    _x0 = _big['top']['size_mm'][0] - sum(KR.place_on(_pl, _big['top']['size_mm'])[::2])                  # x runs from the right end
    check(_c + ': the tray lies exactly on the marked place, at the right end as one stands before the bench', abs(_x0 - 10) < 1e-6 and all(abs(x[0] + _q['mounting'][0][0] * 75 - (_x0 if _q['mounting'][0][0] > 0 else _x0 + 300)) < 1e-6 for x in _steps if x[1] > 1400), _q['mounting'])
    check(_c + ': every thing in a tray has its spot written down, inside the tray', sum(len(f['contents']) for f in _d['each_trayful']) == _d['grips'] and all(0 < c['from_left_mm'] < 300 and 0 < c['from_front_mm'] < 250 and c['from_drawer'] for f in _d['each_trayful'] for c in f['contents']))
check('without a marked place nothing is set on the top; storage only asks for none', 'on_the_top' not in KR.rounds(_big, P_, cars['overhead-gantry'], _q, 1.1, _w, None))
_wp = _wk('bench', '', 'a person carries it', '', None, _pl, [934, 665], dict(size_mm=[243, 265, 351]))
check('no gantry: the same place, a person carries the tray, and the product finds room beside it', _wp['tray_place']['name'] == 'tray-place-a' and _wp['handover'] == 'a person carries it' and _wp['tray_place']['product_finds_room'] is True and _wp['tray_place']['left_beside_mm'] == [624.0, 665], _wp)

import inspect as _in, re as _re  # noqa: E401, E402
from maker_kits.custom import kit_derive as _KD, kit_storage_keep as _KK  # noqa: E402
_named = set(_re.findall(r"_put\(manager, '(\w+)'", _in.getsource(_KK) + _in.getsource(_KD)))
check('every row class the keeping writes can be made in a live tree, not only in a stub', 'KitTrayLoad' in _named and all(_KD._cls(n).__name__ == n for n in _named), _named)

print('\n%d/%d checks passed' % (sum(_r), len(_r)))
sys.exit(0 if all(_r) else 1)
