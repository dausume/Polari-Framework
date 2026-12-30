"""Selftest of ao_surfaces: work surfaces with hole grids on the floor and on chosen sides, what is bolted to them
(jigs, FIXED arms), what each bolt carries, and the same assembly screened against several mixes of options (no
gantry, a top gantry, side gantries). Host only. Every number is a selftest choice worked by hand.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_surfaces_selftest
"""
import sys

from assembly_orchestrator.custom import ao_regions as R
from assembly_orchestrator.custom import ao_surfaces as SF

ok = []
G = 9.80665


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
        return ''
    except ValueError as exc:
        return str(exc)


FLOOR = SF.surface('floor', [0, 0, 0], [1, 0, 0], [0, 1, 0], 10, 10, 50.0, 'threaded', 'M6', 1000.0, 500.0, 'selftest choice')
WALL = SF.surface('wall-x-', [0, 0, 50], [0, 1, 0], [0, 0, 1], 10, 8, 50.0, 'through', 'M6', 1000.0, 500.0, 'selftest choice')
SQUARE = [(0, 0), (2, 0), (0, 2), (2, 2)]
ARM = SF.mount('wall-arm', 'arm', 'wall-x-', (2, 2), SQUARE)
JIG = SF.mount('jig-1', 'jig', 'floor', (5, 2), [(0, 0), (1, 0)], quarter_turns=1)
lay = SF.layout([FLOOR, WALL], [ARM, JIG])
check('a surface is a hole grid with a mounting side: the floor faces up, the side surface faces into the space (%s); hole '
      '(4, 4) of the side is at %s mm. A mount takes holes by its bolt pattern: the arm\'s square sits on %s with its centre '
      'at %s, and the jig\'s two-hole pattern turned a quarter turn runs along the other grid direction %s'
      % (WALL['normal'], SF.hole_mm(WALL, 4, 4), lay['placed']['wall-arm']['holes'], lay['placed']['wall-arm']['centre_mm'],
         lay['placed']['jig-1']['holes']),
      FLOOR['face'] == 'floor' and WALL['face'] == 'wall' and WALL['normal'] == [1.0, 0.0, 0.0]
      and SF.hole_mm(WALL, 4, 4) == [0.0, 200.0, 250.0] and lay['ok']
      and lay['placed']['wall-arm']['holes'] == [(2, 2), (4, 2), (2, 4), (4, 4)] and lay['placed']['wall-arm']['centre_mm'] == [0.0, 150.0, 200.0]
      and lay['placed']['jig-1']['holes'] == [(5, 2), (5, 3)], lay)
clash = SF.layout([FLOOR, WALL], [ARM, SF.mount('cam', 'camera', 'wall-x-', (4, 4), [(0, 0)]),
                                  SF.mount('far', 'jig', 'floor', (9, 9), SQUARE), SF.mount('lost', 'sensor', 'roof', (0, 0), [(0, 0)])])
check('what does not fit is said and the rest is still placed: a hole another mount uses, a pattern running off the grid, a '
      'surface the cell does not have',
      not clash['ok'] and len(clash['conflicts']) == 3 and "which 'wall-arm' uses" in clash['conflicts'][0]
      and 'off the 10 x 10 grid' in clash['conflicts'][1] and 'does not have' in clash['conflicts'][2]
      and list(clash['placed']) == ['wall-arm'], clash['conflicts'])

# ---- what each bolt carries: an arm on the wall holding 2 kg, 0.5 m out
W = 2.0 * G
b = SF.bolt_loads(WALL, lay['placed']['wall-arm'], [0, 0, -W], [0, 0.5 * W, 0])
top = [x for x in b['bolts'] if x['hole'][1] == 4]
low = [x for x in b['bolts'] if x['hole'][1] == 2]
check('bolt loads, by hand: 2 kg held 0.5 m out from a wall is %.2f N down and %.3f N m about the horizontal grid direction. '
      'Four bolts on a 100 mm square: the moment gives +/- M x 0.05 / (4 x 0.05^2) = %.2f N, pulling the two top bolts and '
      'pressing the two lower ones; the weight is shared as %.3f N of shear each. Within the stated 1000 N and 500 N'
      % (W, 0.5 * W, top[0]['tension_n'], top[0]['shear_n']),
      b['verdict'] == 'ok' and all(abs(x['tension_n'] - 0.5 * W * 0.05 / 0.01) < 1e-9 for x in top)
      and all(abs(x['tension_n'] + 0.5 * W * 0.05 / 0.01) < 1e-9 for x in low)
      and all(abs(x['shear_n'] - W / 4) < 1e-9 for x in b['bolts']) and abs(b['worst_tension_n'] - 49.03325) < 1e-4
      and len(b['not_modelled']) == 3, b)
line = SF.layout([WALL], [SF.mount('strip', 'arm', 'wall-x-', (2, 2), [(0, 0), (2, 0)])])['placed']['strip']
twist = SF.bolt_loads(WALL, lay['placed']['wall-arm'], [0, 0, 0], [10.0, 0, 0])
check('and its limits: bolts in one horizontal line cannot carry that moment (%r); a surface that does not state what a bolt '
      'may carry gives unknown, never ok; a weaker bolt is overloaded with the worst bolt named; a twist about the normal '
      'of 10 N m is shear of 10 / (4 x 0.0707) = %.2f N on each bolt'
      % (SF.bolt_loads(WALL, line, [0, 0, -W], [0, 0.5 * W, 0])['why'], twist['bolts'][0]['shear_n']),
      SF.bolt_loads(WALL, line, [0, 0, -W], [0, 0.5 * W, 0])['verdict'] == 'cannot'
      and SF.bolt_loads(dict(WALL, bolt_tension_n=None), lay['placed']['wall-arm'], [0, 0, -W], [0, 0.5 * W, 0])['verdict'] == 'unknown'
      and SF.bolt_loads(dict(WALL, bolt_tension_n=40.0), lay['placed']['wall-arm'], [0, 0, -W], [0, 0.5 * W, 0])['verdict'] == 'overloaded'
      and all(abs(x['shear_n'] - 10.0 / (4 * 0.05 * 2 ** 0.5)) < 1e-9 and abs(x['tension_n']) < 1e-9 for x in twist['bolts']), twist)

# ---- mixes of options, one assembly
ARMS = {'wall-arm': dict(shoulder_offset_mm=100.0, r_out_mm=400.0, pitch_rating_nm=10.0, basis='selftest choice')}
FIX = {'jig-1': dict(size_mm=(100.0, 60.0, 80.0), basis='selftest choice')}
TOP = [R.gantry('top-gantry', [0, 0, 0], [450, 450, 400], 500.0, basis='selftest choice')]
SIDE = [R.arm('track-arm', [-50, 225, 200], 400.0, 10.0, basis='selftest choice')]
bare = SF.cell('surfaces-only', [FLOOR, WALL], [ARM, JIG])
topped = SF.cell('with-top-gantry', [FLOOR, WALL], [ARM, JIG], top_gantry=TOP)
ringed = SF.cell('full-side-gantry', [FLOOR], [JIG], side_gantries={s: SIDE for s in SF.SIDES})
partial = SF.cell('one-side-gantry', [FLOOR, WALL], [JIG], side_gantries={'x-': SIDE})
crowded = SF.cell('does-not-fit', [FLOOR], [JIG, SF.mount('jig-2', 'jig', 'floor', (5, 3), [(0, 0)])])
e = SF.elements(bare, ARMS, FIX)
arm_el = next(x for x in e['elements'] if x['name'] == 'wall-arm')
jig_el = next(x for x in e['elements'] if x['name'] == 'jig-1')
check('a cell is a mix of options and becomes elements for the feasibility ladder: the arm fixed on the side surface is an '
      'arm whose shoulder is 100 mm out of that surface at its mount (%s); the jig is a box on its holes (%s to %s). The '
      'summary says what the mix is: side gantry none / partial / full, top gantry or not, which arms are fixed'
      % (arm_el['region']['center_mm'], jig_el['region']['lo_mm'], jig_el['region']['hi_mm']),
      arm_el['kind'] == 'arm' and arm_el['region']['center_mm'] == [100.0, 150.0, 200.0] and jig_el['kind'] == 'jig'
      and jig_el['region']['lo_mm'] == [200.0, 95.0, 0.0] and jig_el['region']['hi_mm'] == [300.0, 155.0, 80.0]
      and e['summary']['side_gantry'] == 'none' and e['summary']['top_gantry'] is False and e['summary']['fixed_arms'] == ['wall-arm']
      and SF.elements(ringed, {}, FIX)['summary']['side_gantry'] == 'full' and SF.elements(partial, {}, FIX)['summary']['side_gantry'] == 'partial'
      and SF.elements(topped, ARMS, FIX)['summary']['top_gantry'] is True, (arm_el, jig_el, e['summary']))
LIGHT = [R.action('place-1kg', [[300, 150, 100]], 1.0)]
HEAVY = [R.action('place-1kg', [[300, 150, 100]], 1.0), R.action('lift-20kg', [[300, 150, 100]], 20.0)]
cells = [bare, topped, crowded]
A = {c['name']: ARMS for c in cells}
F = {c['name']: dict(FIX, **{'jig-2': dict(size_mm=(40.0, 40.0, 40.0))}) for c in cells}
light = {r['cell']: r for r in SF.compare(LIGHT, cells, A, F)}
heavy = {r['cell']: r for r in SF.compare(HEAVY, cells, A, F)}
check('the same assembly screened against several mixes, every result kept: placing 1 kg within the fixed arm\'s reach is a '
      'candidate with surfaces only (%s) and with the top gantry; adding a 20 kg lift, the surfaces-only cell is %s (%s) '
      'and the one with the top gantry stays a candidate, which is why the top gantry is the lifting option. A cell whose '
      'mounts collide is not screened: its conflict is its answer'
      % (light['surfaces-only']['verdict'], heavy['surfaces-only']['verdict'], ', '.join(heavy['surfaces-only']['infeasible'])),
      light['surfaces-only']['verdict'] == 'candidate' and light['with-top-gantry']['verdict'] == 'candidate'
      and heavy['surfaces-only']['verdict'] == 'infeasible' and heavy['surfaces-only']['infeasible'] == ['lift-20kg']
      and heavy['with-top-gantry']['verdict'] == 'candidate' and heavy['does-not-fit']['verdict'] == 'does-not-fit'
      and heavy['does-not-fit']['conflicts'], (light, {k: (v['verdict'], v['infeasible'], v['unknown']) for k, v in heavy.items()}))
check('nothing is guessed: a fixed arm or a jig whose figures are not given is refused; a grid\'s directions are at right '
      'angles; a hole kind, a mount kind and a side are from their lists; a pattern names each hole once',
      "its arm's figures are not given" in bad(lambda: SF.elements(bare, {}, FIX))
      and 'does not state r_out_mm' in bad(lambda: SF.elements(bare, {'wall-arm': dict(shoulder_offset_mm=100.0)}, FIX))
      and 'its size is not given' in bad(lambda: SF.elements(bare, ARMS, {}))
      and 'not at right angles' in bad(lambda: SF.surface('s', [0, 0, 0], [1, 0, 0], [1, 1, 0], 2, 2, 50.0, 'threaded'))
      and 'hole_kind is one of' in bad(lambda: SF.surface('s', [0, 0, 0], [1, 0, 0], [0, 1, 0], 2, 2, 50.0, 'slot'))
      and 'kind is one of' in bad(lambda: SF.mount('m', 'robot', 'floor', (0, 0), [(0, 0)]))
      and 'a side is one of' in bad(lambda: SF.cell('c', side_gantries={'north': SIDE}))
      and 'each hole once' in bad(lambda: SF.mount('m', 'jig', 'floor', (0, 0), [(0, 0), (0, 0)]))
      and 'has no hole' in bad(lambda: SF.hole_mm(FLOOR, 10, 0)))


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
