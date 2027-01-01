"""
@module shelving.custom.case_studies

STRUCTURAL SHELVING: small shelves of one size and one task, made in many materials and ways, kept as CASE STUDIES (Dustin 2026-12-30: "a sampling for how different materials behave and can be used at
different sampling sizes ... proofing for how different techniques like die-formed parts, anisotropic properties, etc, and used for establishing our appropriate structural parameter searches").

  case_rows()        StructuralCaseStudy   one shelf in one material and way, with what is predicted, what limits it and what is measured
  sample_rows()      StructuralSample      one test piece: its size, its direction, what we expect to read, what was read
  range_rows()       StructuralParameterRange   where a search for that material has to look: from what is needed at a span up to what our tools can work
  source_rows()      StructuralSourceStudy     published tests, what they teach, and what does NOT carry over to our drawer floor
  strip_load(...), modulus_from(...)       a strip on two supports: the weight for a wanted sag; the stiffness a measured sag shows
  strength_from(bars, share)               ten broken bars -> the strength to plan with (then USE on top)
  thickness(...)     the least floor thickness for a span; compare(sample) how far a measurement lies from its prediction

Every predicted figure is computed here from the design modules when the rows are made, none is typed in. A material figure that is not held stays None and is said to be open. mm, N, MPa; pure.
"""
import json
import math

from polariNoCode.analysis_calls import read_only
from shelving.custom import angle_unit as A
from shelving.custom import bar_unit as B
from shelving.custom import metal_unit as M
from shelving.custom import plywood_drawer as D
from shelving.custom import plywood_unit as W
from shelving.custom import printed_unit as P
from shelving.custom import scale_transfer as T
from shelving.custom import wire_unit as S

G = 9.80665
STATES = ('planned', 'sized', 'drawn', 'made', 'tested')
USE = 0.75                                # share of a strength figure that may be used (Dustin 2026-12-30)
#: e, yield MPa, density kg/m3: None = not held. Typical figures, not of our own sheets: that is what the samples are for
STOCK = {
    'plywood along': dict(ref='birch-plywood', e=14750.0, limit=None, kg_m3=650.0, src='birch plywood, outer grain along the span: cited by econ 2026-12-30; density 630 to 680'),
    'plywood across': dict(ref='birch-plywood', e=1300.0, limit=None, kg_m3=650.0, src='birch plywood, outer grain across the span: cited by econ 2026-12-30'),
    'aluminium': dict(ref='al-5052', e=70000.0, limit=193.0, kg_m3=2680.0, src='5052-H32: 28 ksi yield (onlinemetals.com), 70 GPa (smithmetal.com), 2.68 g/cm3; typical'),
    'steel': dict(ref='steel-dc01', e=210000.0, limit=140.0, kg_m3=7850.0, src='DC01: 140 MPa is the low end ArcelorMittal states; 210 GPa and 7850 kg/m3 usual for steel'),
    'geopolymer': dict(ref='geopolymer-mortar', e=None, limit=3.1, kg_m3=None, grain=2.0, cure='near 20 C', limit_if_cured=(('at 40 to 50 C', 2.76),), src='mortar, sand to 2 mm, CURED NEAR 20 C, bending strength 3.1 to 6.2 MPa at 28 days, low end taken (Abdelmalek 2025, 10.1590/MOAN1380, read by econ); cured at 40 to 50 C published values are 2.76 to 3.01 MPa (Lopes et al. 2023, 10.3390/ma16237460, read by isle): plan with 2.76 then; brittle: means of small bars, their scatter NOT allowed for'),
    'fired-clay': dict(ref='ceramic', e=None, limit=3.4, kg_m3=None, src='pressed, 950 to 1050 C, bending strength 3.4 to 29.8 MPa, low end taken (Brito 2026, 10.1590/HTQQ9140, read by econ); brittle: means of small bars, their scatter NOT allowed for'),
}


def brittle_limit(key, cured=''):
    """the strength to plan a cast part with, for the way it was cured; a way no figure is held for is refused, never taken as the usual one"""
    m = STOCK[key]
    held = dict(m.get('limit_if_cured', ()), **{m.get('cure', ''): m['limit']})
    cured = cured or m.get('cure', '')
    if cured not in held:
        raise ValueError('no strength of %s is held for curing %s; held: %s' % (key, cured, ', '.join(sorted(held))))
    return held[cured]


SPANS = (50.0, 82.4, 150.0, 300.0)      # the sampling sizes: a floor this wide


def strip_load(e, wide, t, span, sag):
    """grams in the middle of a strip on two supports that make it sag so far"""
    return 48.0 * e * wide * t ** 3 / 12.0 * sag / span ** 3 / G * 1000.0


def modulus_from(grams, sag, wide, t, span):
    if min(grams, sag, wide, t, span) <= 0:
        raise ValueError('modulus_from: every measurement is above 0')
    return grams / 1000.0 * G * span ** 3 / (48.0 * wide * t ** 3 / 12.0 * sag)


#: k for a one-sided lower tolerance limit at 95 % confidence: NIST/SEMATECH e-Handbook 7.2.6.3, by the noncentral t (econ 2026-12-30, computed again here). {share of parts stronger: {bars: k}}
TOLERANCE_K = {0.95: {5: 4.203, 10: 2.911, 20: 2.396, 30: 2.220}, 0.99: {5: 5.741, 10: 3.981, 20: 3.295, 30: 3.064}}


def strength_from(bars, share):
    """bars: broken pieces of the PART'S OWN size, thickness and span, not small bars (econ 2026-12-30: scatter among bars explains 7 % of what a plate loses, 48 % was measured).
    mean - k x standard deviation of their strengths, MPa: with 95 % confidence `share` of all such parts are stronger. Between the counts in the table the smaller one's k is taken. It assumes
    normally spread strengths, and parts no larger than the bars: brittle parts grow weaker with size, so make the bars as thick as the part and in the same way."""
    if share not in TOLERANCE_K or len(bars) < 5 or min(bars) <= 0:
        raise ValueError('strength_from: share 0.95 or 0.99, and five bars or more, each above 0')
    n = len(bars)
    mean = sum(bars) / n
    s = math.sqrt(sum((x - mean) ** 2 for x in bars) / (n - 1))
    k = TOLERANCE_K[share][max(c for c in TOLERANCE_K[share] if c <= n)]
    return dict(mean=mean, spread=s, k=k, use=max(0.0, mean - k * s))


def thickness(span, q, e, limit, sag):
    """-> (least thickness, what sets it) of a floor held at two sides under q N/mm2"""
    if e is None:
        return math.sqrt(6.0 * q * span ** 2 / 8.0 / (USE * limit)), 'strength; sag open'
    by_sag = (5.0 * q * span ** 4 * 12.0 / (384.0 * e * sag)) ** (1 / 3.0)
    if limit is None:
        return by_sag, 'sag; strength open'
    by_stress = math.sqrt(6.0 * q * span ** 2 / 8.0 / (USE * limit))
    return (by_sag, 'sag') if by_sag >= by_stress else (by_stress, 'strength')


def after_crack(q, span, thick, cover, wire, spacing, allow):
    """a cast plate with one wire mesh near its pulled face, once it has cracked: the mesh alone holds the pull. -> dict(mpa in the wires, used: share of `allow`, room_mm: cover left over the crossing wires on
    the other side). The pressed zone is taken as the upper fifth of the depth to the wire: a usual first guess, checked by the test."""
    depth = thick - cover - wire / 2.0
    room = thick - cover - 2 * wire
    if room <= 0 or spacing <= wire:
        raise ValueError('after_crack: the mesh does not go into the plate')
    pull = q * span ** 2 / 8.0 / (0.9 * depth)
    mpa = pull / (math.pi * wire ** 2 / 4.0 / spacing)
    return dict(mpa=mpa, used=mpa / allow, room_mm=room)


#: a mesh to try first: wire and spacing are this plan's, cover one grain of 2 mm sand; the sand must pass the openings (econ: 2.7 mm or more)
MESH = dict(cover=2.0, wire=0.8, spacing=10.0)


def compare(row):
    """-> dict(ratio, off_percent, passed) of a sample with a measurement, or None while there is none. passed: at least what was asked, for a sample with a pass value"""
    g = row.get if isinstance(row, dict) else lambda k, d=None: getattr(row, k, d)
    if g('measured_value') in (None, ''):
        return None
    m, p, need = float(g('measured_value')), g('predicted_value'), g('pass_value')
    return dict(ratio=m / p if p else None, off_percent=100.0 * (m / p - 1) if p else None, passed=None if need is None else m >= need)


#: the load every shelf here is planned for: a drawer filled solid with steel; nothing usual weighs more in that room
PLANNED = dict(kg=7850.0 * 82.4 * 69.0 * 44.0 * 1e-9, inside_mm=(82.4, 69.0, 44.0), columns=2, levels=2)


def capacity(predicted, size_mm, material, unproven):
    """what a case shelf holds at the most, from its computed figures. Stress and sag grow in step with the load, and so does the pull that tips it, so each figure says how many times the planned load it allows.
    unproven: words, the part that gives first if no strength of it is held ('' = none such). PLA's limit is what BROKE it, so three quarters of it here.
    -> dict(planned_kg, times: {what: times the planned load}, first (what allows least), each_kg by strength or None, each_all_out_kg, total_all_out_kg, total_one_out_kg (None = not known), drawers, inside_l, outside_l,
    share, unproven)"""
    n, kg = PLANNED['columns'] * PLANNED['levels'], PLANNED['kg']
    times, tips = {}, None
    for q in predicted:
        if q['value'] is None or not q['limit']:
            continue
        if q['what'].startswith('stands, all four full and out'):
            tips = q['value'] / q['limit']
        elif q['what'].startswith(('stress in', 'sag of')):
            times[q['what']] = q['limit'] * (USE if material == 'pla' and q['unit'] == 'MPa' else 1.0) / q['value']
    first = min(times, key=times.get) if times else None
    each = kg * times[first] if first else None
    together = lambda many: None if tips is None else n * min([kg * tips * many] + ([each] if each else []))      # with one drawer out only a quarter of the pull is there
    vol = lambda v: v[0] * v[1] * v[2] * 1e-6
    inside, outside = n * vol(PLANNED['inside_mm']), vol(size_mm) if size_mm else None
    return dict(planned_kg=kg, times=times, first=first, each_kg=each, tips_times=tips, each_all_out_kg=None if tips is None else together(1) / n, total_all_out_kg=together(1), total_one_out_kg=together(n) if each else None,
                drawers=n, inside_l=inside, outside_l=outside, share=inside / outside if outside else None, unproven=unproven)


#: the part that gives first, where nobody has measured it yet
UNPROVEN = {'case-shelf-printed-solid': 'PLA sags on under a load that stays', 'case-shelf-printed-hollow': 'PLA sags on under a load that stays', 'case-shelf-printed-hollow-foot': 'PLA sags on under a load that stays', 'case-shelf-plywood-layers': 'the drawers\' corner joints',
            'case-shelf-plywood-folded': 'the glued folds', 'case-shelf-aluminium-bent': 'the rivets', 'case-shelf-steel-bent': 'the rivets', 'case-shelf-steel-wire': 'the wire joints', 'case-shelf-t-slot-metal': 'the slot nuts',
            'case-shelf-t-slot-printed': 'the slot nuts', 'case-shelf-v-slot-metal': 'the slot nuts', 'case-shelf-v-slot-printed': 'the slot nuts', 'case-shelf-angle-printed': 'PLA sags on under a load that stays',
            'case-floor-ferrocement': 'a knock'}


def in_words(row):
    """capacity() as the page shows it"""
    pred, shelf = json.loads(row['predicted_json']), row['name'].startswith('case-shelf')
    if not pred:
        return dict(stress_text='not worked out yet', holds_each='not known', holds_all='not known', compartments='planned: 4 drawers, 2 columns of 2', storage_text='planned: %.1f l inside' % (4 * 0.0824 * 0.069 * 0.044 * 1000))
    c = capacity(pred, json.loads(row['size_mm_json']), row['material_ref'], UNPROVEN.get(row['name'], ''))
    rest = '; not proven: %s' % c['unproven'] if c['unproven'] else ''
    of = next((q for q in pred if q['what'] == c['first']), None)
    slots = 'slot' in row['name']                                   # its bars are hardly loaded: what counts are nuts nobody has pulled yet
    stress = '%s: %.3g of %.3g %s, %.1f times the planned load' % (c['first'], of['value'], of['value'] * c['times'][c['first']], of['unit'], c['times'][c['first']]) if of else 'not known%s' % rest
    each = 'not known%s' % rest if slots or not of else '%.1f kg%s (planned %.1f)%s' % (c['each_kg'], ' by sag alone' if c['first'].startswith('sag') else '', c['planned_kg'], rest)
    if not shelf:
        return dict(stress_text=stress, holds_each=each, holds_all='one floor, no shelf', compartments='1 drawer floor', storage_text='one drawer: %.2f l' % (c['inside_l'] / c['drawers']))
    if c['tips_times'] is None:
        whole = 'not known: its feet are sized, not weighed'
    else:
        whole = '%.1f kg with all four full and out at once%s' % (c['total_all_out_kg'], '' if c['tips_times'] >= 1 else ', LESS THAN PLANNED: it tips')
        whole += '' if c['unproven'] or not of or c['total_one_out_kg'] <= c['total_all_out_kg'] + 0.05 else '; %.1f kg with one out at a time' % c['total_one_out_kg']
    return dict(stress_text=stress, holds_each=each, holds_all=whole, compartments='4 drawers, 2 columns of 2', storage_text='%.1f l inside%s' % (c['inside_l'], '' if c['outside_l'] is None else ' of %.1f l taken up, %.0f %%' % (c['outside_l'], 100 * c['share'])))


def _p(what, value, unit, limit=None, basis='computed'):
    return dict(what=what, value=None if value is None else round(value, 3), unit=unit, limit=limit, basis=basis)


def _case(name, label, material, stock, techniques, state, design, teaches, weakest, predicted, open_, tools, size=None, tags=(), files='', twin='', twin_note='', needs='shelf-2x2-steel-filled'):
    words = [label, material, stock, state, teaches, weakest] + list(techniques) + list(tags) + list(open_)
    twin, twin_note = (twin, twin_note) if twin or twin_note else TWINS.get(name, ('', ''))
    return dict(name=name, display_name=label, structure='shelf, 2 columns of 2 drawers', material_ref=material, stock=stock, techniques_json=json.dumps(list(techniques)), state=state, design_ref=design,
                requirement=needs, teaches=teaches, weakest=weakest, size_mm_json=json.dumps(size), predicted_json=json.dumps(predicted), measured_json='[]', open_json=json.dumps(list(open_)), our_tools_only=tools,
                tags=', '.join(tags), files_ref=files, twin_ref=twin, twin_note=twin_note, search_text=' '.join(str(w) for w in words if w).lower(), is_prior=True, provenance_id='structural-shelving', notes='')


REQUIREMENT = 'four drawers of 82.4 x 69 x 44 mm inside, each filled solid with steel (1.96 kg); a full drawer right out stays in; the shelf stands 2.5 times over with all four full and out; a floor sags 0.6 mm at most; no part above 0.75 of its strength figure'


#: which printed shelf stands beside which real one, and where no printed copy is made and why (Dustin 2026-12-30: both, "for the parts where it makes sense")
TWINS = {
    'case-shelf-printed-hollow': ('case-shelf-plywood-layers', 'as the solid print, lighter'),
    'case-shelf-printed-solid': ('case-shelf-plywood-layers', 'the same boards and grooves, printed'),
    'case-shelf-plywood-layers': ('case-shelf-printed-solid', 'the same boards and grooves, printed'),
    'case-shelf-plywood-folded': ('case-shelf-printed-solid', 'a printed drawer cannot stand for a glued fold: the shelf around it can'),
    'case-shelf-aluminium-bent': ('', 'no printed copy: a 1 mm sheet bent and riveted, printed, would be neither bent nor riveted'),
    'case-shelf-steel-bent': ('', 'no printed copy: a 1 mm sheet bent and riveted, printed, would be neither bent nor riveted'),
    'case-shelf-steel-wire': ('', 'no printed copy: a printed rod of 2 mm says nothing about drawn wire'),
    'case-shelf-steel-die-formed': ('', 'no printed copy of the drawer; a printed DIE for thin sheet would be worth a study'),
    'case-shelf-concrete-cast': ('', 'no printed copy: the printed part here is the mould'),
    'case-shelf-ceramic': ('', 'no printed copy: the printed part here is the mould'),
}


def _bars():
    """three frames of standard bars, each in metal and printed from one drawing"""
    out = []
    for slot, word, teaches in (('t-slot', 'T-slot', 'a frame held together by friction in its slots, that can be taken apart and changed'), ('v-slot', 'V-slot', 'as the T-slot, and its sloped groove centres what slides in it')):
        for m, stuff, stock, tech in (('metal', 'aluminium', '20 x 20 bars, bought or extruded', ['extruded bar', 'sawn', 'bolted']), ('printed', 'printed', 'PLA filament, bars of the same outline', ['3D printed', 'bolted'])):
            q = B.MATERIALS[m]
            d = B.design(dict(B.FIRST, slot=slot, foot=B.FEET[slot, m]))
            st, w, j = B.stands(d, m), B.demands(d, m), B.joints(d)
            limit = USE * q['yield_mpa'] if q['yield_mpa'] else None
            out.append(_case('case-shelf-%s-%s' % (slot, m), 'Shelf of %s bars, %s' % (word, stuff), q['ref'], stock, tech, 'drawn', 'shelving.custom.bar_unit:FIRST', teaches, 'slip of a slot nut or an end screw, not the bars',
                             [_p('weight', st['kg'], 'kg'), _p('stands, all four full and out', st['margin'], 'times', P.STANDS), _p('stress in the foot bar', w['foot_mpa'], 'MPa', limit), _p('what the joint of a front bar must hold', w['slip_n'], 'N'),
                              _p('slot nuts', j['slot_nuts'], 'pieces'), _p('end screws', j['end_screws'], 'pieces')],
                             ['at what force a slot nut slips'] + (['no saw for metal bar is held as a tool'] if m == 'metal' else ['stiffness of printed PLA after months under load', 'bars up to 176 mm, printed standing: the CORE One, not the Voron 0.2']), m == 'printed',
                             (d['width'], d['depth'] + d['given']['foot'], d['height']), ('frame', 'standard bars', 'bolted', 'pair'), '', 'case-shelf-%s-%s' % (slot, 'printed' if m == 'metal' else 'metal'), 'same drawing, other material'))
    for m, stuff, stock, tech in (('metal', 'steel', 'steel angle 25 x 25 x 1.5 with punched holes', ['bought or folded angle', 'punched', 'sawn', 'bolted']), ('printed', 'printed', 'PLA filament, the same angle with a 4 mm wall', ['3D printed', 'bolted'])):
        q = A.MATERIALS[m]
        d = A.design(dict(A.FIRST, t=q['t'], foot=A.FEET[m]))
        st, w = A.stands(d, m), A.demands(d, m)
        limit = USE * q['yield_mpa'] if q['yield_mpa'] else P.BREAKS_MPA
        out.append(_case('case-shelf-angle-%s' % m, 'Shelf of punched L-shaped angle, %s' % stuff, q['ref'], stock, tech, 'drawn', 'shelving.custom.angle_unit:FIRST',
                         'an open L is stiff in bending and soft in twisting, and its holes take a fifth of its strength', 'the free lip of the rail a drawer slides on',
                         [_p('weight', st['kg'], 'kg'), _p('stands, all four full and out', st['margin'], 'times', P.STANDS), _p('stress in the lip of a rail', w['lip_mpa'], 'MPa', limit, 'computed' if m == 'metal' else 'computed; the limit is what broke PLA within hours'),
                          _p('stress in a foot', w['foot_mpa'], 'MPa', limit), _p('pull on the bolt that holds a drawer in', w['bolt_up_n'], 'N')],
                         ['how far the angle twists', 'the hole pattern of the angle bought'] + (['no saw for metal bar is held as a tool'] if m == 'metal' else ['creep of the rail lip: more than half of the stress that breaks PLA in hours, so not for a load that stays', 'the ties, 268 mm, must be printed in two']), m == 'printed',
                         (d['width'], d['depth'] + d['given']['foot'], d['height']), ('frame', 'standard bars', 'bolted', 'pair', 'creep' if m == 'printed' else 'ductile'), '', 'case-shelf-angle-%s' % ('printed' if m == 'metal' else 'metal'), 'same layout; the printed wall is 4 mm, not 1.5'))
    return out


def _printed(foot, share=None):
    u = P.unit(**dict(P.FIRST, foot=foot))
    return u, P.tipping(u, 2, share=share)['margin'], sum(k * (u['columns'] if n != 'drawer' else u['columns'] * u['drawers']) for n, k in P.masses(u, share).items())


def case_rows():
    return [dict(r, **in_words(r)) for r in _case_rows()]


def _case_rows():
    out = []
    u, margin, kg = _printed(P.FIRST['foot'])
    s = P.sizes(u)
    out.append(_case('case-shelf-printed-solid', 'Printed PLA shelf, solid', 'pla', 'PLA filament', ['3D printed', 'printed screws and nuts'], 'drawn', 'shelving.custom.printed_unit:FIRST',
                     'layers: a printed part is weaker across its layers than along them, and creeps under a load that stays', 'creep of the drawer floors and grooves',
                     [_p('weight', kg, 'kg'), _p('stands, all four full and out', margin, 'times', P.STANDS), _p('sag of a drawer floor', None, 'mm', 0.6, 'open: no stiffness after long load is held')],
                     ['stiffness of printed PLA after months under load'], True, (s['width'] + s['box_w'] + 2 * u['play_side'], s['depth'] + u['foot'], s['height']), ('anisotropic', 'creep', 'baseline'),
                     '~/work/printed-unit-parts'))
    left = {'drawer': .5, 'sides': .5, 'top': .5, 'front_sole': .5, 'rear_sole': .5, 'back': .5}
    out.append(_case('case-shelf-printed-hollow', 'Printed PLA shelf, hollow fill', 'pla', 'PLA filament', ['3D printed', 'hollow fill'], 'sized', 'shelving.custom.printed_unit:FIRST',
                     'weight is part of the structure: a lighter print saves plastic and falls over sooner. Kept although it fails', 'tipping',
                     [_p('stands, all four full and out, if every part kept half its weight', _printed(P.FIRST['foot'], left)[1], 'times', P.STANDS, 'computed for a stated half; the slicer\'s own shares differ')],
                     ['its twin with a longer foot stands: case-shelf-printed-hollow-foot'], True, None, ('failed design', 'infill')))
    longer = next(f for f in range(int(P.FIRST['foot']), 80) if _printed(f, left)[1] >= P.STANDS)
    v, stands_, own = _printed(longer, left)
    z = P.sizes(v)
    out.append(_case('case-shelf-printed-hollow-foot', 'Printed PLA shelf, hollow fill, longer foot', 'pla', 'PLA filament', ['3D printed', 'hollow fill'], 'sized', 'shelving.custom.printed_unit:FIRST',
                     'reach against weight: %d mm more foot make up for half the plastic taken out' % (longer - P.FIRST['foot']), 'creep of the drawer floors and grooves',
                     [_p('weight', own, 'kg', None, 'computed for a stated half; the slicer\'s own shares differ'), _p('stands, all four full and out', stands_, 'times', P.STANDS, 'computed for a stated half; the slicer\'s own shares differ'),
                      _p('foot', longer, 'mm')],
                     ['stiffness of printed PLA after months under load'], True, (z['width'] + z['box_w'] + 2 * v['play_side'], z['depth'] + longer, z['height']), ('infill', 'creep', 'pair'), '', 'case-shelf-printed-hollow', 'the same shelf with the short foot, which tips'))
    d = W.design(dict(W.FIRST))
    q, lo, hi = D.demands(d['u'], W.FIRST['drawer_t'], STOCK['plywood along']['e']), *[W.stands(d, dict(body=k, drawer=k)) for k in (600.0, 700.0)]
    size = (d['width'], d['depth'] + W.FIRST['foot'], d['height'])
    body = [_p('weight', lo['kg'], 'kg', None, 'at 600 kg/m3'), _p('stands, all four full and out', lo['margin'], 'times', P.STANDS, 'at 600 kg/m3'), _p('the same, heavy sheet', hi['margin'], 'times', P.STANDS, 'at 700 kg/m3'),
            _p('sag of a drawer floor, grain left to right', q['floor_sag_mm'], 'mm', 0.6), _p('sag if the floor were cut the other way', D.demands(d['u'], W.FIRST['drawer_t'], STOCK['plywood across']['e'])['floor_sag_mm'], 'mm', 0.6),
            _p('load on a corner joint', q['fold_n_per_mm'], 'N/mm')]
    out.append(_case('case-shelf-plywood-layers', 'Plywood shelf, glued laser-cut layers, finger-jointed drawers', 'birch-plywood', 'birch plywood 6 and 3 mm', ['laser cut', 'glued layers', 'finger joint'], 'drawn',
                     'shelving.custom.plywood_unit:FIRST', 'grain: the same sheet is about eleven times stiffer along its outer grain than across it, so how a piece is laid on the sheet decides if it works', 'corner joints of the drawers',
                     body, ['strength of a finger joint in 3 mm plywood', 'kerf and cutting speed of our laser'], True, size, ('anisotropic', 'wood', 'grain', 'laser'), '~/work/plywood-shelf'))
    out.append(_case('case-shelf-plywood-folded', 'Plywood shelf, drawers folded from one piece', 'birch-plywood', 'birch plywood 6 and 3 mm', ['V-groove fold', 'tape hinge', 'glued', 'CNC'], 'drawn', 'shelving.custom.plywood_drawer:net',
                     'folding: one piece and four glued mitres against five pieces with fingers, in the same shelf', 'glued mitre of a fold', body, ['strength of a glued V fold in 3 mm plywood'], True, size,
                     ('industrial origami', 'anisotropic', 'grain', 'wood', 'fold'), '~/work/plywood-shelf'))
    for key, name, label, foot, tag in (('aluminium', 'case-shelf-aluminium-bent', 'Aluminium sheet shelf, bent and riveted', M.FIRST['foot'], 'milled'), ('steel', 'case-shelf-steel-bent', 'Steel sheet shelf, bent and riveted', M.STEEL_FOOT, 'sheared')):
        m = STOCK[key]
        e = M.design(dict(M.FIRST, foot=foot))
        st, dm = M.stands(e, m['kg_m3']), M.demands(e, m['e'])
        out.append(_case(name, label, m['ref'], '%s sheet %.1f mm' % (key, M.FIRST['t']), ['bent on a leaf', 'blind rivets', tag], 'drawn', 'shelving.custom.metal_unit:FIRST',
                         'the same drawing in two metals: steel is three times as stiff and heavy, yet the softer steel yields before the aluminium does', 'the ledge a drawer hangs on',
                         [_p('weight', st['kg'], 'kg'), _p('stands, all four full and out', st['margin'], 'times', P.STANDS), _p('sag of a drawer floor', dm['floor_sag_mm'], 'mm', 0.6),
                          _p('stress in the ledge', dm['ledge_mpa'], 'MPa', USE * m['limit']), _p('stress in the foot', dm['foot_mpa'], 'MPa', USE * m['limit']), _p('load on a ledge end', dm['front_n'] / 2.0, 'N')],
                         ['springback', 'K factor', 'strength of a 3.2 mm blind rivet in this sheet'], True, (e['width'], e['depth'] + foot, e['height']), ('sheet metal', 'bending', 'ductile', 'isotropic'), '~/work/metal-shelf'))
    basket = S.search(S.need(55.0, 4), (1.6, 2.0, 2.5, 3.0, 4.0, 5.0), (5.0, 8.0, 10.0, 15.0, 20.0), STOCK['steel']['e'], USE * STOCK['steel']['limit'])['floor']['kg']
    long_, fr, _, _ = S.solve_foot(P.STANDS, 4, basket, (1.6, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0), 3.0, STOCK['steel']['e'], USE * STOCK['steel']['limit'])
    k = S.need(float(long_), 4)
    r = S.search(k, (1.6, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0), (5.0, 8.0, 10.0, 15.0, 20.0), STOCK['steel']['e'], USE * STOCK['steel']['limit'])
    out.append(_case('case-shelf-steel-wire', 'Shelf of nothing but steel wire', 'steel-low-carbon-wire', 'low-carbon steel wire', ['wire bending', 'hooked and wrapped joints'], 'sized', 'shelving.custom.wire_unit:search',
                     'a frame: thin bars where the load is and nothing between them; wire size and spacing are traded against one another', 'the joints, and the feet',
                     [_p('weight', fr['kg'], 'kg', None, 'computed, joints not weighed'), _p('stands, all four full and out', fr['margin'], 'times', P.STANDS), _p('floor wire', r['floor']['d'], 'mm'), _p('floor wire spacing', r['floor']['pitch'], 'mm'), _p('sag of a floor wire', r['floor']['sag'], 'mm', 0.6), _p('stress in a floor wire', r['floor']['mpa'], 'MPa', USE * 140.0),
                      _p('one basket', r['floor']['kg'], 'kg'), _p('rail wire', r['rail'] and r['rail']['d'], 'mm'), _p('foot wire, four feet of %d mm' % long_, r['foot'] and r['foot']['d'], 'mm'),
                      _p('or a rail of two 2 mm wires 10 mm apart: pull in each', S.pair(S.moments(k)['rail'], 2.0, 10.0)['pull_n'], 'N'), _p('or a foot bent as a triangle of 2 mm wire, 15 mm high: pull in it', S.pair(S.moments(k)['foot'], 2.0, 15.0)['pull_n'], 'N')],
                     ['strength of a joint of two wires', 'how the joints are made: hooks and wraps first, no open spot welder is held', 'an open wire bender exists as drawings (desktop-wire-bender, CERN-OHL-S-2.0, not built); it suits 2 to 2.5 mm wire, so thick rails and feet become pairs or triangles of thin wire', 'yield point of the wire: that of soft DC01 sheet is used, drawn wire is stronger', 'its foot: not solved until it is drawn'],
                     False, fr['size_mm'], ('frame', 'wire', 'mesh', 'basket')))
    out += _bars()
    load = P.loads(P.unit(**P.FIRST))
    q, t = load['contents_n'] / (P.FIRST['inside_w'] * P.FIRST['inside_d']), T.least_thickness(STOCK['geopolymer']['grain'])
    m = after_crack(q, P.FIRST['inside_w'], t, allow=USE * STOCK['steel']['limit'], **MESH)
    out.append(_case('case-floor-ferrocement', 'Cast drawer floor with steel wire mesh (ferrocement)', 'geopolymer-mortar', 'geopolymer mortar with sand to 2 mm, steel wire mesh', ['cast by hand in two layers', 'wire mesh laid in'], 'sized',
                     'shelving.custom.case_studies:after_crack', 'a brittle plate that holds together after it cracks: the mortar gives stiffness, the wire keeps the pieces', 'knocks, and cracks from drying; not the load',
                     [_p('stress in the uncracked plate', 6 * q * P.FIRST['inside_w'] ** 2 / 8 / t ** 2, 'MPa', USE * brittle_limit('geopolymer')), _p('thickness', t, 'mm'),
                      _p('stress in the wires once it has cracked', m['mpa'], 'MPa', USE * STOCK['steel']['limit']), _p('mortar over the mesh', m['room_mm'], 'mm')],
                     ['whether the mesh bonds to the mortar', 'rust and the alkaline mix over years', 'how much a knock it takes', 'its flat position while casting: the mould has no spacers'], False, None,
                     ('brittle', 'reinforced', 'mesh', 'wire', 'ferrocement'), '', '', 'no printed copy: the printed part here is the mould'))
    for name, label, ref, stock, tech, teaches, weak, open_ in (
            ('case-shelf-concrete-cast', 'Cast concrete or geopolymer shelf', 'concrete', 'fine-grained concrete, cast', ['cast in a printed mould'], 'strong when pressed, weak when pulled: sizes follow from the pulled side', 'bending of thin slabs',
             ['bending strength of our own mix, and its scatter', 'its stiffness', 'whether 6 mm, three grains of 2 mm sand, can be cast sound', 'the strength used holds for curing near 20 C; cured at 40 to 50 C a lower one is published (2.76 MPa), and 60 C and over is not looked up', 'if aluminium is ever cast in: alkaline mixes attack bare aluminium and give off hydrogen, so test and coat first']),
            ('case-shelf-ceramic', 'Ceramic shelf', 'ceramic', 'clay body, pressed or slip cast, fired', ['pressed or slip cast', 'fired'], 'brittle, and it shrinks when fired: sizes must be planned ahead', 'a sudden crack from a small flaw',
             ['shrinkage', 'bending strength of our own clay: published ones differ ninefold', 'no kiln is chosen']),
            ('case-shelf-steel-die-formed', 'Steel shelf with die-formed drawers', 'steel-dc01', 'steel sheet', ['die formed', 'drawn in a press'], 'forming: the sheet thins in the corners and hardens where it is worked, so the part is not the sheet it came from', 'thinned corners',
             ['how deep this sheet can be drawn in one step', 'press force', 'the die itself'])):
        out.append(_case(name, label, ref, stock, tech, 'planned', '', teaches, weak, [], open_, False, None, ('press', 'forming', 'ductile') if 'die' in name else ('brittle',)))
    return out


def _sample(name, label, case, material, technique, direction, size, how, predicted, unit, gives, need=None, state='planned', files='', basis='computed'):
    words = (label, material, technique, direction, how, gives, state)
    return dict(name=name, display_name=label, case_ref=case, material_ref=material, technique=technique, direction=direction, size_mm_json=json.dumps(size), how=how, predicted_value=None if predicted is None else round(predicted, 3),
                pass_value=need, measured_value=None, unit=unit, gives=gives, state=state, files_ref=files, basis=basis, search_text=' '.join(w for w in words if w).lower(), is_prior=True,
                provenance_id='structural-shelving', notes='')


def sample_rows():
    out, span, wide, sag = [], 300.0, 50.0, 3.0
    for key, t, case, tech, way in (('plywood along', 3.0, 'case-shelf-plywood-layers', 'laser cut', 'outer grain along the strip'), ('plywood across', 3.0, 'case-shelf-plywood-layers', 'laser cut', 'outer grain across the strip'),
                                    ('aluminium', 1.0, 'case-shelf-aluminium-bent', 'milled', 'along the rolling direction'), ('aluminium', 1.0, 'case-shelf-aluminium-bent', 'milled', 'across the rolling direction'),
                                    ('steel', 1.0, 'case-shelf-steel-bent', 'sheared', 'along the rolling direction'), ('steel', 1.0, 'case-shelf-steel-bent', 'sheared', 'across the rolling direction')):
        m = STOCK[key]
        out.append(_sample('sample-strip-%s' % (key.replace(' ', '-') if ' ' in key else '%s-%s' % (key, way.split()[0])), 'Bending strip, %s, %s' % (key.split()[0], way), case, m['ref'], tech, way, (340.0, wide, t),
                           'lay it on two supports %.0f mm apart and add weight in the middle until it sags %.0f mm; write down the weight' % (span, sag), strip_load(m['e'], wide, t, span, sag), 'g',
                           'stiffness, by modulus_from(weight, sag, width, measured thickness, span)', basis=m['src']))
    corner = 7.5
    for name, label, case, ref, tech, files in (
            ('sample-corner-finger', 'Corner of 3 mm plywood, finger joint, glued', 'case-shelf-plywood-layers', 'birch-plywood', 'finger joint', 'corner_test_3mm_sheet_1.dxf'),
            ('sample-corner-v-fold', 'Corner of 3 mm plywood, V fold, glued', 'case-shelf-plywood-folded', 'birch-plywood', 'V-groove fold', 'folded_corner_test_3mm_cnc.dxf'),
            ('sample-corner-aluminium-plain', 'Corner of 1 mm aluminium, plain bend', 'case-shelf-aluminium-bent', 'al-5052', 'bent on a leaf', 'bend_test.dxf'),
            ('sample-corner-aluminium-slots', 'Corner of 1 mm aluminium, slotted fold', 'case-shelf-aluminium-bent', 'al-5052', 'slotted fold (industrial origami)', ''),
            ('sample-corner-steel-plain', 'Corner of 1 mm steel, plain bend', 'case-shelf-steel-bent', 'steel-dc01', 'bent on a leaf', 'bend_test.dxf')):
        out.append(_sample(name, label, case, ref, tech, 'load opens the corner', (50.0, 65.0, 65.0), 'hold the upright leg, hang weight 50 mm from the corner until it breaks or stays bent; at least 7.5 N (0.77 kg)', None, 'N',
                           'strength of the corner; pass at four times what a drawer\'s corner bears', corner, 'drawn' if files else 'planned', files))
    for key in ('aluminium', 'steel'):
        out.append(_sample('sample-springback-%s' % key, 'Test bend, %s 1 mm, inside radius 1' % key, 'case-shelf-%s-bent' % key, STOCK[key]['ref'], 'bent on a leaf', 'across the rolling direction', (50.0, 65.0, 65.0),
                           'measure the blank, bend it to the 90 degree stop, let go, measure the angle and both legs', None, 'degrees', 'springback, and the K factor by material_origami.custom.bend_allowance.k_from_test', None, 'drawn', 'bend_test.dxf'))
    r = 2.0
    out.append(_sample('sample-wire-bending', 'Bending test of one 2 mm wire', 'case-shelf-steel-wire', 'steel-low-carbon-wire', 'straight wire', 'along the wire', (340.0, r), 'on two supports 300 mm apart, weight in the middle until it sags 3 mm',
                       48.0 * 210000.0 * math.pi * r ** 4 / 64.0 * sag / span ** 3 / G * 1000.0, 'g', 'stiffness of the wire; go on until it stays bent for its yield point', basis=STOCK['steel']['src']))
    out.append(_sample('sample-wire-joint', 'Joint of two crossed 2 mm wires', 'case-shelf-steel-wire', 'steel-low-carbon-wire', 'wrapped, brazed or welded', 'along one of the wires', (50.0, 50.0), 'hold one wire, pull the other along itself until it slips',
                       None, 'N', 'which way of joining wire can carry a basket'))
    for name, label, case in (('sample-tip-aluminium', 'Tipping test, aluminium shelf', 'case-shelf-aluminium-bent'), ('sample-tip-plywood', 'Tipping test, plywood shelf', 'case-shelf-plywood-layers'), ('sample-tip-printed', 'Tipping test, printed shelf', 'case-shelf-printed-solid')):
        c = next(x for x in case_rows() if x['name'] == case)
        v = next(x['value'] for x in json.loads(c['predicted_json']) if x['what'].startswith('stands, all four'))
        out.append(_sample(name, label, case, c['material_ref'], 'whole shelf', 'to the front', json.loads(c['size_mm_json']), 'all drawers right out, load them evenly, heaped to the front, until the rear lifts; divide by what four drawers full of steel pull', v, 'times',
                           'whether the tipping formula holds', P.STANDS))
    for m, case, stuff in (('metal', 'case-shelf-t-slot-metal', 'aluminium-6063'), ('printed', 'case-shelf-t-slot-printed', 'pla')):
        w = B.demands(B.design(dict(B.FIRST, foot=B.FEET['t-slot', m])), m)
        out.append(_sample('sample-slip-t-slot-%s' % m, 'Slip of a slot nut, %s bar' % ('aluminium' if m == 'metal' else 'printed'), case, stuff, 'slot nut and M5 screw', 'along the slot', (100.0, 20.0, 20.0),
                           'bolt a strip to 100 mm of bar with one nut, write down how tight, pull the strip along the slot until it slips', None, 'N', 'what one nut holds; pass at four times what a front joint must hold', round(4 * w['slip_n'], 1)))
    out.append(_sample('sample-angle-twist', 'Twist of 300 mm of punched angle', 'case-shelf-angle-metal', 'steel-s235', 'punched angle', 'about its length', (300.0, 25.0, 25.0, 1.5), 'clamp one end, hang weight from an arm on the other, measure the angle it turns', None, 'degrees',
                       'its real stiffness against twisting, holes and all'))
    out.append(_sample('sample-angle-lip-printed', 'Lip of a printed rail under a load that stays', 'case-shelf-angle-printed', 'pla', '3D printed', 'across the leg', (50.0, 25.0, 25.0, 4.0), 'bolt 50 mm of printed angle down by one leg, hang 28 N (2.9 kg) from the free edge of the other, measure the sag every day for a month',
                       None, 'mm', 'whether the printed lip creeps or breaks; the steel one is loaded alike'))
    for key, tech, case in (('geopolymer', 'cast in a printed mould', 'case-shelf-concrete-cast'), ('fired-clay', 'pressed and fired', 'case-shelf-ceramic')):
        m, b, near = STOCK[key], float(P.FIRST['inside_d']), P.FIRST['inside_w']      # a plate as the floor itself: small bars of the same mix can bear twice as much (Le Chi and Louda 2019)
        t = T.least_thickness(m['grain']) if m.get('grain') else 3.0      # as thick as the floor it stands for
        out.append(_sample('sample-plate-%s' % key, 'Plate of a drawer floor\'s size broken in bending, %s; make ten alike' % key.replace('-', ' '), case, m['ref'], tech, 'one direction; for clay also across the pressing', (near + 30.0, b, t),
                           'on two supports 82.4 mm apart, add weight along the middle until it breaks; ten plates, because brittle ones scatter; made just like the part: a small bar would look too strong%s' % ('; cure them as the part will be, %s here, and write the temperature down' % m['cure'] if m.get('cure') else ''), m['limit'] * b * t ** 2 / 6.0 * 4.0 / near / G * 1000.0, 'g', 'the strength to plan with, by strength_from(ten strengths, 0.95 or 0.99)', basis=m['src']))
    for w, word in (('plain', 'without mesh'), ('mesh', 'with steel wire mesh')):
        size = (P.FIRST['inside_w'] + 30.0, float(P.FIRST['inside_d']), 6.0)
        out.append(_sample('sample-knock-%s' % w, 'Knock on a cast plate %s; make five' % word, 'case-floor-ferrocement', 'geopolymer-mortar', 'cast' if w == 'plain' else 'cast, wire mesh', 'onto the middle, from above', size,
                           'on two supports 82.4 mm apart, drop a 100 g steel weight down a tube onto the middle, 10 mm higher each time; write down the height of the first crack and that at which it falls apart', None, 'mm',
                           'what the mesh is for: how far the two heights lie apart'))
    m = STOCK['geopolymer']
    for t in (12.0, 24.0):
        out.append(_sample('sample-plate-geopolymer-%g' % t, 'The same plate, %g mm thick; make ten alike' % t, 'case-shelf-concrete-cast', m['ref'], 'cast in a printed mould', 'one direction', (t * P.FIRST['inside_w'] / 6.0 + 30.0, float(P.FIRST['inside_d']), t),
                           'as the 6 mm plate, on supports %.0f mm apart, so that all are of one shape seen from the side; cured alike' % (t * P.FIRST['inside_w'] / 6.0), None, 'g', 'how strength changes with thickness, by scale_transfer.size_fit of all three', basis='no published figure is taken over: see the sources'))
    return out


def source_rows():
    """compared with a cast drawer floor of ours: three grains thick, as wide and as far between its supports as the drawer"""
    grain = STOCK['geopolymer']['grain']
    ours = dict(thick=T.least_thickness(grain), wide=P.FIRST['inside_d'], span=P.FIRST['inside_w'], grain=grain, reinforcement='', notched=False)
    out = []
    for x in T.SOURCES:
        t = T.transfer(x, ours)
        size = [x['span'], x['wide'], x['thick']]
        out.append(dict(name=x['name'], display_name=x['label'], material=x['material'], reinforcement=x['reinforcement'] or 'none', size_mm_json=json.dumps(size if any(size) else None), loading=x['loading'], first_crack_mpa=x['first_crack'], most_mpa=x['most'],
                        scatter=x['scatter'], teaches=x['teaches'], differs_json=json.dumps(t['differs']), strength_usable=t['strength_usable'], cite=x['cite'], read=x['read'],
                        search_text=' '.join(str(x[k]) for k in ('label', 'material', 'reinforcement', 'loading', 'teaches', 'cite')).lower(), is_prior=True, provenance_id='structural-shelving', notes=''))
    return out


def range_rows():
    """floors at the sampling spans under a drawer's load, sag held to the same share of the span as in the shelf"""
    u = P.unit(**P.FIRST)
    load = P.loads(u)
    q, share, out = load['contents_n'] / (u['inside_w'] * u['inside_d']), P.sag_limit(u) / u['inside_w'], []
    top = {'plywood along': (6.0, 'one pass of our laser, about 6 mm of birch (a secondary source)'), 'plywood across': (6.0, 'one pass of our laser, about 6 mm of birch (a secondary source)'),
           'geopolymer': (None, 'open: the least and most that casts sound is not held'), 'fired-clay': (None, 'open: shrinkage and kiln not chosen'),
           'aluminium': (None, 'open: no milling figure is held for this alloy'), 'steel': (None, 'open: what our ironworker shears and notches cleanly is not held')}
    for key, m in STOCK.items():
        for span in SPANS:
            t, by = thickness(span, q, m['e'], m['limit'], share * span)
            if m.get('grain') and T.least_thickness(m['grain']) > t:
                t, by = T.least_thickness(m['grain']), 'three grains of sand, not strength'
            high, why = top[key]
            words = ('floor thickness', key, m['ref'], by, '%g mm span' % span)
            out.append(dict(name='range-floor-%s-%g' % (key.replace(' ', '-'), span), display_name='Floor thickness, %s, %g mm span' % (key, span), material_ref=m['ref'], direction=key.split()[1] + ' the outer grain' if ' ' in key else 'any',
                            parameter='floor thickness', span_mm=span, low=round(t, 3), high=high, unit='mm', set_by=by, reachable='no' if high is not None and t > high else 'yes' if high is not None else 'open',
                            basis='load %.4f N/mm2 (a drawer solid with steel, 44 deep); sag 1/%d of the span; a cast slab at least three grains thick (US Army EN5466; ACI 318-19 26.4.2.1); %s; upper end: %s' % (q, round(1 / share), m['src'], why), search_text=' '.join(words).lower(), is_prior=True,
                            provenance_id='structural-shelving', notes='held at two sides only, on the safe side'))
    return out


@read_only
def strip_result(manager=None, grams=None, sag_mm=None, width_mm=None, thickness_mm=None, span_mm=300.0, sample=''):
    """the analysis shelving-strip-result: a measured strip -> its stiffness, and how far it lies from the figure our searches use"""
    try:
        e = modulus_from(*[float(x) for x in (grams, sag_mm, width_mm, thickness_mm, span_mm or 300.0)])
    except (TypeError, ValueError):
        return dict(ok=False, error='grams, sag_mm, width_mm and thickness_mm are measured numbers above 0')
    key = str(sample or '').replace('sample-strip-', '').rsplit('-', 1)[0] if 'plywood' not in str(sample) else str(sample).replace('sample-strip-', '').replace('-', ' ')
    used = STOCK.get(key, {}).get('e')
    return dict(ok=True, modulus_mpa=round(e, 1), used_in_searches_mpa=used, off_percent=None if used is None else round(100 * (e / used - 1), 1), sample=sample or None,
                note='enter the measurement on the StructuralSample row; the figure in use is a typical one until our own is taken over')


def find(rows, text='', **field):
    """rows whose words hold every word of text, and whose fields are as given: the same narrowing the page's search box does"""
    words = str(text).lower().split()
    return [r for r in rows if all(w in r['search_text'] or w in r['name'] for w in words) and all(r.get(k) == v for k, v in field.items())]
