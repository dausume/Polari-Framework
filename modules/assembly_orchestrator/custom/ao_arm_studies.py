"""
@module assembly_orchestrator.custom.ao_arm_studies

ARM STUDIES ORDERED BY PRODUCT AND BY ITS SUB-ASSEMBLIES (Dustin 2027-01-01: for the Vorons, Bill the Bootstrap Mill, the Milo, our arm itself, and the shelves). One form for all: what bench does each sub-assembly need by itself, and what does joining them to the whole need.

  PRODUCTS             what is to be studied, where its parts list is, and what is missing where there is none
  one(steps, turns)    -> dict(subs [{name, kinds, kg, screws, fewest, no_change, leaves}], joining, whole). fewest: the bench with the fewest devices that lacks nothing; no_change: the smallest that never changes fingers
                       on the way; leaves: what no bench in the lists can do
  shared(studies)      the same bench for sub-assemblies of several products: which benches serve most of them, for a shop that builds more than one thing
A sub-assembly is built at a station of its own and then carried away whole (job 'set in'); turning over and lifting out belong to the joining. What ao_bench_study does not look at is not looked at here either.
"""
from assembly_orchestrator.custom import ao_bench_study as B

#: kit: name of a maker_kits parts list, or what in Polari makes the list (Dustin 2027-01-01: screws are generated from Polari's data, not read from foreign CAD); '' with why it is missing
PRODUCTS = (dict(name='voron-0.2', title='Voron 0.2', kit='voron_0_2', missing=''),
            dict(name='openarm-plan-a', title='Our arm, plan A', kit='openarm_own_a', missing=''),
            dict(name='printed-shelf-six-drawers', title='Printed shelf of six drawers', kit='generated: shelf_steps()', missing=''),
            dict(name='voron-2.4', title='Voron 2.4', kit='', missing='no parts list with sizes and weights yet'),
            dict(name='milo-v2.0', title='Milo V2.0', kit='', missing='its maker\'s list (bom.xlsx) and manual at hand, no CAD and so no sizes or weights yet'),
            dict(name='bill-bootstrap-mill', title='Bill the Bootstrap Mill', kit='', missing='CAD is SolidWorks; its only whole STEP is older than the design. A frame of 120 to 140 kg: hoist work'))



PLA = 1.24e-3                                                        # g/mm3


def shelf_steps(u, w):
    """our printed shelf from its own generator (shelving printed_unit_kit.contents): every part as it stands in its kit, its printed screws and nuts with it -> (steps, turns). The mass of a screw and a nut is not held there: taken as its whole box of PLA, more than it weighs"""
    from shelving.custom import printed_unit_kit as K
    case, drawers, kg, screws = [], [], [0.0, 0.0], 0
    for q in K.contents(u, w):
        a = sorted(q['stands_mm'], reverse=True)
        g = q['mass_kg'] * 1000.0 if q['mass_kg'] is not None else a[0] * a[1] * a[2] * PLA
        p = dict(name=q['part'], size_mm=tuple(a), g=g, count=q['count'], shape='round' if q['part'] == 'screw' else 'box', d_mm=a[1] if q['part'] == 'screw' else None, steel=False, flat_mm=None, free_below_mm=0.0,
                 lies='edge' if 'edge' in q['take'] else 'flat')
        i = q['part'] == 'drawer'
        (drawers if i else case).append(p)
        kg[i] += g * q['count'] / 1000.0
        screws += q['count'] if q['part'] == 'screw' else 0
    return [dict(name='case', parts=case, screws=screws, kg=kg[0]), dict(name='drawers', parts=drawers, screws=0, kg=kg[1])], []


def station_lists(carries_kg):
    """benches for one sub-assembly: no hoist first, then with one"""
    return dict(arms=(0, 1, 2, 3), carries_kg=tuple(carries_kg), suction=(0, 1), racks=(False, True), shaped=(False, True), driver=('', 'gantry'), hoist_kg=(0.0, 25.0), cradle=(False,))


def _short(r):
    return None if r is None else dict(bench=r['bench'], devices=r['devices'], changes=r['changes'], to_design=r['to_design'])


def _pick(s):
    ok = s['ok']
    still = [r for r in ok if r['changes'] == 0]
    return _short(ok[0] if ok else None), _short(min(still, key=lambda r: r['devices']) if still else None), [] if ok else s['best_short'][0]['lacks']


def one(steps, turns, rows, driver_kg, carries_kg, most_kg):
    """carries_kg: the arms to try; most_kg: what the hoist of the joining bench lifts"""
    subs = []
    for s in steps:
        todo = [dict(step=s['name'], job='grip', parts=s['parts'])] + ([dict(step=s['name'], job='screw', count=s['screws'])] if s['screws'] else []) + [dict(step=s['name'], job='set in', kg=s['kg'])]
        few, still, left = _pick(B.study(B.grow(**station_lists(carries_kg)), todo, rows, driver_kg))
        subs.append(dict(name=s['name'], kinds=len(s['parts']), kg=s['kg'], screws=s['screws'], fewest=few, no_change=still, leaves=left))
    whole = B.jobs(steps, turns)
    join = [j for j in whole if j['job'] in ('set in', 'turn', 'lift out')]
    lists = dict(station_lists(carries_kg), arms=(1, 2, 3), suction=(0,), racks=(False,), shaped=(False,), driver=('',), hoist_kg=(0.0, most_kg), cradle=(False, True))
    jf, _, jl = _pick(B.study(B.grow(**lists), join, rows, driver_kg))
    wf, wn, wl = _pick(B.study(B.grow(**dict(station_lists(carries_kg), hoist_kg=(0.0, most_kg), cradle=(False, True))), whole, rows, driver_kg))
    return dict(subs=subs, joining=dict(fewest=jf, leaves=jl), whole=dict(fewest=wf, no_change=wn, leaves=wl))


def words(b):
    """a bench in short words"""
    if b is None:
        return 'none'
    b = b['bench']
    out = ['%d arm%s' % (b['arms'], '' if b['arms'] == 1 else 's')] if b['arms'] else []
    return ' + '.join(out + [w for w, on in (('suction arm', b['suction']), ('racks', b['racks']), ('shaped fingers', b['shaped']), ('screwdriver', b['driver']), ('hoist', b['hoist_kg']), ('cradle', b['cradle'])) if on])


def shared(studies):
    """studies: {product: one(...)} -> [(bench in words, [product: sub-assembly, ...])], most used first, by the fewest devices"""
    use = {}
    for p, s in studies.items():
        for q in s['subs']:
            if q['fewest']:
                use.setdefault(words(q['fewest']), []).append('%s: %s' % (p, q['name']))
    return sorted(use.items(), key=lambda x: -len(x[1]))
