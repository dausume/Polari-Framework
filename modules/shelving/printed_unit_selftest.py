"""Selftest of shelving.custom.printed_unit (the all-printed drawer unit).  From modules/: python -m shelving.printed_unit_selftest"""
import sys

from shelving.custom import printed_unit as P

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


BED = (250, 220, 270)
PLAN = dict(along_mpa=3.0, across_mpa=2.0, shear_mpa=1.0, shear_in_mpa=1.0, screw_n=35.0, use=1.0, e_long_mpa=1000.0, source='made up for this selftest')
ONE = dict(columns=1, inside_w=120, inside_d=120, inside_h=40, drawers=3, drawer_wall=4, drawer_floor=5, drawer_front=4, tail=60, flange_out=5, flange_t=8,
           bearing=15, play_side=.4, play_up=.3, side_t=14, land_t=8, top_t=12, step=5, mouth=6, back_t=5, back_play=.4, back_rim=3, end_gap=1, foot=40, foot_lap=50, sole_at=(10, 45), sole_t=12, head_d=12, head_h=6.6, head_rim=1, head_under=5, side_print='lying', stop='fixed', grip_long=0, grip_high=0, grip_strap=0, rib_t=0, rib_h=0, rib_play=0, fin_t=0, fin_h=0)
u = P.unit(**ONE)
l, s, m, t, c = P.loads(u), P.sizes(u), P.masses(u), P.tipping(u, 1), P.checks(u, 1.0, PLAN)

# the forces on one open drawer, summed here from scratch
rear_x, front_x = -(u['tail'] - u['bearing'] / 2), -u['bearing'] / 2
up, turn = (l['front_n'] - l['rear_n'] - l['contents_n'] - l['drawer_n'],
            l['front_n'] * front_x - l['rear_n'] * rear_x - l['contents_n'] * l['centre_mm'] - l['drawer_n'] * (s['drawer_l'] / 2 - u['tail']))
check('THE OPEN DRAWER IS IN BALANCE: %.2f kg of steel at most (by hand 120 x 120 x 40 mm x 7850 kg/m3 = 4.52), %.0f N on the front of the grooves, %.0f N holding '
      'the tail down; forces and moments sum to 0' % (l['contents_kg'], l['front_n'], l['rear_n']),
      abs(l['contents_kg'] - 4.5216) < 1e-6 and abs(up) < 1e-9 and abs(turn) < 1e-6, (up, turn))


def tips(u, fill, out=1):
    """balance about the foot's front edge, contents heaped to the front, part by part"""
    s_, m_, foot = P.sizes(u), P.masses(u), u['foot']
    far = u['drawer_wall'] + u['inside_d']
    x = far - fill * u['inside_d'] / 2
    parts = [(P.loads(u)['contents_kg'] * fill, x), (m_['drawer'], s_['drawer_l'] / 2 - u['tail'])] * out + [(m_['drawer'], -s_['drawer_l'] / 2)] * (u['drawers'] - out)
    parts += [(m_[k], -s_['depth'] / 2) for k in ('sides', 'top')] + [(m_['back'], -(s_['depth'] - u['back_rim'] - u['back_play'] / 2 - u['back_t'] / 2)), (m_['front_sole'], (foot - u['foot_lap']) / 2), (m_['rear_sole'], -(s_['depth'] + u['foot_lap']) / 2)]
    return sum(kg * (x_ - foot) for kg, x_ in parts)


scan = max((tips(u, i / 1000.0), i / 1000.0) for i in range(1001))
no_foot = P.unit(**dict(ONE, foot=0))
long_foot = P.unit(**dict(ONE, foot=P.tipping(u, 1)['foot_for_any_weight']))
check('STANDING WITH THE DRAWER OUT: the worst fill found by scanning (%.1f %%, heaped to the front) is the one the rule gives (%.1f %%), and the balance agrees; '
      'with a 40 mm foot it stands x %.2f, without a foot it falls (x %.2f), with a foot out to the drawer\'s front nothing pulls it over'
      % (100 * scan[1], 100 * t['worst_fill'], t['margin'], P.tipping(no_foot, 1)['margin']),
      abs(scan[1] - t['worst_fill']) <= 0.001 and abs(scan[0] - (t['need_kg_mm'] - t['have_kg_mm'])) < 0.01 and t['stands']
      and all(abs(tips(u, P.tipping(u, n)['worst_fill'], n) - (P.tipping(u, n)['need_kg_mm'] - P.tipping(u, n)['have_kg_mm'])) < 0.01 for n in (2, 3))
      and not P.tipping(no_foot, 1)['stands'] and P.tipping(long_foot, 1)['need_kg_mm'] == 0, (scan, t))

thin = P.checks(P.unit(**dict(ONE, drawer_floor=2.5)), 1.0, PLAN)
check('THE FLOOR SAGS BEFORE IT BREAKS: %.2f mm at 5 mm thick at the made-up modulus, eight times that at 2.5 mm, which is ruled out though its stress (%.1f MPa) is not'
      % (c['floor sag']['value'], thin['floor stress']['value']),
      c['floor sag']['verdict'] == 'ok' and abs(thin['floor sag']['value'] / c['floor sag']['value'] - 8) < 1e-9
      and thin['floor sag']['verdict'] == 'ruled out' and thin['floor stress']['verdict'] == 'over plan' and P.checks(u, 1.0, dict(PLAN, e_long_mpa=None))['floor sag']['verdict'] == 'open', thin)
stresses = {k: v for k, v in c.items() if v['unit'] == 'MPa'}
weak = P.checks(P.unit(**dict(ONE, flange_t=2.5)), 1.0, PLAN)['flange stress']
turned = P.checks(P.unit(**dict(ONE, side_print='standing')), 1.0, dict(PLAN, across_mpa=1.0))['groove stress']['verdict']
flat = P.checks(u, 1.0, dict(PLAN, across_mpa=1.0))['groove stress']['verdict']
check('NO STRESS IS EVER CALLED OK: %d stresses are within the stated plan, the highest %.0f %% of it; a flange at %.0f MPa is ruled out (15 MPa broke within hours). '
      'The land between grooves is held to the figure ACROSS the layers when the side is printed lying (%s), along them when it stands (%s)'
      % (len(stresses), 100 * max(v['of_plan'] for v in stresses.values()), weak['value'], flat, turned),
      len(stresses) == 8 and all(v['verdict'] == 'within plan' for v in stresses.values()) and weak['verdict'] == 'ruled out' and flat == 'over plan'
      and turned == 'within plan' and P.checks(u, 1.0, dict(PLAN, use=0.75))['flange shear']['verdict'] == 'within plan'
      and P.checks(u, 1.0, dict(PLAN, use=0.74))['flange shear']['verdict'] == 'over plan' and 'share' in bad(lambda: P.checks(u, 1.0, dict(PLAN, use=0))) and 'source' in bad(lambda: P.checks(u, 1.0, dict(PLAN, source=''))), stresses)
check('ONE THING RULES THIS ONE OUT: three layers all full and right out at once tip it; a drawer too wide for the printer is named; so are a head too wide for the side it sits under and a thin sole',
      [w.split(':')[0] for w in P.against(u, BED, 1.0, PLAN)] == ['stands, all out'] and any('printer' in w for w in P.against(P.unit(**dict(ONE, inside_w=240)), BED, 9.0, PLAN))
      and any('room for the head' in w for w in P.against(P.unit(**dict(ONE, head_d=16)), BED, 1.0, PLAN))
      and any('sole under' in w for w in P.against(P.unit(**dict(ONE, sole_t=9)), BED, 1.0, PLAN)), P.against(u, BED, 1.0, PLAN))
check('REFUSED: a size left out, a groove through the side plate, a flange shorter than its play, a tail with no lever, a screw past the end of its sole',
      all((bad(lambda: P.unit(**{k: v for k, v in ONE.items() if k != 'tail'})), bad(lambda: P.unit(**dict(ONE, side_t=5))),
           bad(lambda: P.unit(**dict(ONE, flange_out=.3))), bad(lambda: P.loads(P.unit(**dict(ONE, tail=15)))), bad(lambda: P.unit(**dict(ONE, sole_at=(10, 60)))), bad(lambda: P.unit(**dict(ONE, stop='maybe'))), bad(lambda: P.unit(**dict(ONE, rib_t=4, rib_h=9, rib_play=.3))))))
loose = P.checks(P.unit(**dict(ONE, stop='none')), 1.0, PLAN)
check('THE STOP IS A CHOICE: with it a drawer is held when right out; without, the check says it is not and how much would fall ("%s"), and nothing else changes'
      % loose['held when right out']['what'], c['held when right out']['verdict'] == 'ok' and loose['held when right out']['verdict'] == 'not held'
      and {k: v for k, v in loose.items() if k != 'held when right out'} == {k: v for k, v in c.items() if k != 'held when right out'}, loose)
tall = P.unit(**dict(ONE, inside_h=60, grip_long=65, grip_high=32, grip_strap=8))
gc, gs = P.checks(tall, 1.0, PLAN), P.sizes(tall)
check('SIDE GRIPS COST DEPTH: slots of 65 x 32 mm in a drawer 60 mm deep leave %.0f mm that can be filled, and the load is counted so; the straps take %.1f MPa while it is hoisted; a slot that '
      'does not go in over the runner is refused' % (gs['grip_fill_mm'], gc['grip strap stress']['value']), abs(gs['grip_fill_mm'] - 20) < 1e-9 and abs(P.loads(tall)['contents_kg'] - 120 * 120 * 20 * 7850e-9) < 1e-9
      and gc['grip strap stress']['verdict'] == 'short load' and 'does not go' in bad(lambda: P.unit(**dict(ONE, grip_long=65, grip_high=32, grip_strap=8))), gc['grip strap stress'])
print(s, '| kg of PLA, solid: %.2f' % (sum(m.values()) + m['drawer'] * (u['drawers'] - 1)))
for k, v in c.items():
    print('  %-19s %-11s %.3g %s' % (k, v['verdict'], v['value'], v['unit']))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
