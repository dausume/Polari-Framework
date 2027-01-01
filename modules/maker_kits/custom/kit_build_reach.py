"""
@module maker_kits.custom.kit_build_reach

CAN THIS ARM BUILD THE SUB-ASSEMBLY OF kit_build FROM THE TRAY? Every pick, every way through the air and every placing asked of assembly_orchestrator.custom.ao_build_reach (isle): arm, finger tips and the piece in them
clear of bench, tray, holder, what stands there and the robot itself. NEEDS MUJOCO and the arm's model; kit_build does not. Nothing here is a control, a time or a force of contact.

  Builder(arm, root, base)    base: dict(x_mm, y_mm of the robot's middle on the bench, faces_deg (0 = along +x), foot_z_mm: the height its model's floor lies at)
  Builder.build(s, tray_at, nest_at, tray, place, top)   -> dict(steps [...], done, of, missed), and every pose for a picture

The arm's model stands on a pedestal of its own; its moving parts are kept clear of that too. foot_z_mm under the top means: this arm would hang on a shorter post here, and that post is not designed.
"""
import numpy as np

from maker_kits.custom import kit_build as KB

AIR = 0.0005


class Builder:
    def __init__(self, arm, root, base, seed=5):
        from assembly_orchestrator.custom import ao_build_reach as BR
        from materialsScience import arm_models as A
        self.BR, self.base, self.name = BR, base, arm
        self.side = 'right' if 'right' in arm else 'left'
        sg = -1 if self.side == 'right' else 1
        self.arm = A.load(arm, root, spare_boxes=60)
        self.hand = BR.Hand(self.arm, [0, 1, 0], seed, longer_mm=BR.TIPS['longer_mm'], aside_mm=sg * BR.TIPS['aside_mm'])
        self.around = BR.Around(self.arm, 'openarm_%s_' % self.side, {'openarm_%s_finger_joint%d' % (self.side, i): sg * 0.35 for i in (1, 2)})
        self.rng = np.random.default_rng(seed)
        a = np.radians(base['faces_deg'])
        self.R = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1.0]])
        self.o = np.array([base['x_mm'], base['y_mm'], base['foot_z_mm']]) / 1000.0

    def to_robot(self, p_mm):
        return self.R.T @ (np.asarray(p_mm, float) / 1000.0 - self.o)

    def box(self, label, lo, hi, less=0.0):
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        return label, self.to_robot((lo + hi) / 2), np.maximum((hi - lo) / 2000.0 - less, 1e-4), self.R.T

    def way(self, name, at, kg, from_over_mm, to_over_mm=0.0, n=7):
        """straight down to the working point `at`, from so far over it to so far over it"""
        jaw = self.R.T @ np.array([1.0, 0, 0])
        return dict(step=name, mass_kg=kg, points=[(self.to_robot((at[0], at[1], at[2] + h)), np.array([0, 0, -1.0]), jaw) for h in np.linspace(from_over_mm, to_over_mm, n)])

    def reaches(self, sts, over=60.0, tries=6):
        """the quick question, nothing in the way: can it point straight down at every pick and place?"""
        return [all(any(self.hand.solve(self.way('', at, 0, h)['points'][0], self.rng.uniform(self.hand.lo, self.hand.hi) if t else (self.hand.lo + self.hand.hi) / 2) is not None for t in range(tries)) for h in (0.0, over)) for q in sts for at in (q['pick'], q['place'])]

    def build(self, s, tray_at, nest_at, tray, top_mm, tries=40, k=KB.KNOBS):
        """tray: dict(at (x, y, z of the big tray's left front corner), size_mm (along, across, wall)); top_mm: (along, across, height)"""
        ar, h, BR = self.around, self.hand, self.BR
        st, holder = KB.stand(s, k), KB.nest(s, k)[0]
        add = lambda b, o: [(l, [x + y for x, y in zip(lo, o)], [x + y for x, y in zip(hi, o)]) for l, lo, hi in b]
        (tx, ty, tz), (w, d, wall) = tray['at'], tray['size_mm']
        fixed = [('the top', (0, 0, top_mm[2] - 24), top_mm), ('the tray', (tx, ty, tz - 6), (tx + w, ty + d, tz))]
        fixed += [('the tray\'s wall', lo, hi) for lo, hi in (((tx, ty, tz), (tx + w, ty + 6, tz + wall)), ((tx, ty + d - 6, tz), (tx + w, ty + d, tz + wall)), ((tx, ty, tz), (tx + 6, ty + d, tz + wall)), ((tx + w - 6, ty, tz), (tx + w, ty + d, tz + wall)))]
        fixed += add(st['boxes'], tray_at) + add(holder, nest_at)
        sts, out, placed, q_now = KB.steps(s, tray_at, nest_at, k), [], [], None
        left = {p['piece']: p for p in s['pieces']}

        def standing(but=None):
            b = list(fixed)
            for n, p in left.items():
                if n != but:
                    (x0, x1), (y0, y1), (z0, z1) = p['box_mm']
                    a = [u + v for u, v in zip(tray_at, st['at'][n])]
                    b.append((n + ' in the tray', (a[0] - (x1 - x0) / 2, a[1] - (y1 - y0) / 2, a[2]), (a[0] + (x1 - x0) / 2, a[1] + (y1 - y0) / 2, a[2] + z1 - z0)))
            for n in placed:
                b += add([(n + ' in the holder', lo, hi) for lo, hi in KB.solid_of(s, n)], nest_at)
            return b
        for q in sts:
            p, g, r = left[q['piece']], q['grip'], dict(step=q['step'], piece=q['piece'], opens_mm=q['grip']['opens_mm'])
            size = [b - a for a, b in p['box_mm']]
            bars = BR.finger_bars(g['opens_mm'])
            ar.holds(None), ar.carries(h, bars)
            # the piece itself is what the tips close on: it is not in their way
            ar.boxes([self.box(*b, less=AIR if b[0].startswith('what') else 0.0) for b in standing(q['piece'])])
            pick = drop = place = None
            for t in range(4):
                pick = h.follow(self.way('pick', q['pick'], q['kg'], k['way_mm']), tries, ar.clear)
                if pick is None:
                    r['missed'] = 'taking it: ' + h.met
                    break
                # in place: as low as the tips get, else let go a little over it
                half, mid = np.array(size) / 2000.0, np.array(q['foot_at_pick']) + [0, 0, size[2] / 2]
                for drop in k['let_go_mm']:
                    ar.holds(None)
                    place = h.follow(self.way('place', q['place'], q['kg'], k['way_mm'] + drop + 15.0, drop, 9), tries, ar.clear)
                    if place is not None:
                        break
                    met = h.met
                    r.setdefault('lower_met', met)
                if place is None:
                    r['missed'] = 'placing it: ' + met
                    break
                ar.holds(h, pick[-1], self.to_robot(mid), np.maximum(half - AIR, 1e-4), self.R.T, True)
                # through the air with the piece held, first straight up out of the tray
                up = pick[::-1]
                ar.part = ar.part[:5] + (False,)
                hit = next((x for x in map(ar.clear, up[1:] + place) if x), '')
                ar.part = ar.part[:5] + (True,)
                air = BR.carry(h, ar, up[-1], place[0], self.rng) if not hit else None
                ar.holds(None)
                back = None if q_now is None else BR.carry(h, ar, q_now, pick[0], self.rng)
                if air is not None and (q_now is None or back is not None):
                    r.pop('missed', None)
                    break
                r['missed'] = 'the way through the air: ' + (hit or 'none found')
            if 'missed' not in r:
                r.update(let_go_over_mm=drop, strength='UNKNOWN: the model is OpenArm v2 with its maker\'s motors and lends its shape only; our own drives for seven joints are not laid out (Dustin 2027-01-01: only our own open motors, nowhere a closed one)', clear_with_our_motor_boxes='UNKNOWN', path=dict(to_pick=(back or []) + pick, carry=up + air + place, away=place[::-1]))
                if not drop:
                    r.pop('lower_met', None)
                q_now = place[0]
            out.append(r)
            left.pop(q['piece']), placed.append(q['piece'])                                         # a step that is missed: the next are still asked as if it had been done
        return dict(steps=out, done=sum('missed' not in r for r in out), of=len(out), missed={r['step']: r['missed'] for r in out if 'missed' in r})
