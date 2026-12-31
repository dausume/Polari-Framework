"""Selftest of ao_bridge on the host, without MuJoCo: two small stand-in worlds with the methods the Bridge uses (ids,
actuators, set_ctrl, step, readings, sample). What needs the engine itself is in ao_bridge_selftest (a capped container).
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_bridge_host_selftest"""
import sys

from assembly_orchestrator.custom.ao_bridge import Bridge

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


class World:
    """One drive 'a' pushing one body 'box' along x at ctrl m/s; a control input beyond `lim` is refused (a drive model
    with that limit). tells_ctrl: whether its readings say what each drive holds (the MuJoCo World's do)."""

    def __init__(self, lim, tells_ctrl=True):
        self.ids, self.ctrl, self.t, self.x, self.lim, self.tells = ['box'], {'a': 0.0}, 0.0, 0.0, lim, tells_ctrl

    def actuators(self):
        return ['a']

    def set_ctrl(self, c):
        if any(k not in self.ctrl for k in c):
            return dict(ok=False, error='no actuator %s' % sorted(set(c) - set(self.ctrl)))
        if any(not abs(v) <= self.lim for v in c.values()):
            return dict(ok=False, error='beyond %g' % self.lim)
        self.ctrl.update(c)
        return dict(ok=True)

    def step(self):
        self.t += 0.001                               # selftest choice: a 1 ms physics step
        self.x += self.ctrl['a'] * 0.001

    def readings(self):
        return dict(time_s=self.t, drives={k: dict(dict(ctrl=v) if self.tells else {}, force=v) for k, v in self.ctrl.items()})

    def sample(self):
        return [[self.t], [self.x, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0]]


TOL = dict(position_m=1e-3, ratio=0.1, force_floor=0.01)    # selftest choices


def pair(tells_ctrl):
    real, twin = World(10.0, tells_ctrl), World(5.0, tells_ctrl)    # the twin's drive model has the lower limit
    br = Bridge(real, twin, 10, tolerance=TOL)
    first = br.tick({'a': 2.0})                                    # one both take, so the stand-ins are seen to work
    return real, twin, br, first


real, twin, br, first = pair(True)
first_x = (real.x, twin.x)
refused = br.tick({'a': 8.0})                                      # selftest choice: within the real limit, beyond the twin's
held = [br.tick() for _ in range(3)]
check('an input both worlds take is applied to both (ok %s, x %.4f / %.4f m, no events); an input the twin refuses is '
      'refused (%r) and the real side is put back to what it held (%.1f, not 8.0), so three held ticks later the two '
      'still agree (x %.4f / %.4f m, events %s)'
      % (first['ok'], first_x[0], first_x[1], refused.get('error'), real.ctrl['a'], real.x, twin.x,
         [e['subject'] for h in held for e in h['events']]),
      first['ok'] is True and first['events'] == [] and first_x[0] == first_x[1] > 0 and refused['ok'] is False and 'twin refused' in refused['error']
      and 'KEEPS THE NEW INPUT' not in refused['error'] and real.ctrl['a'] == 2.0 and twin.ctrl['a'] == 2.0
      and all(h['ok'] and h['events'] == [] for h in held) and abs(real.x - twin.x) < 1e-12, (refused, held, real.ctrl))

real2, twin2, br2, _ = pair(False)
refused2 = br2.tick({'a': 8.0})
check('when the real side\'s readings do not say what it held, the refusal says in capitals that the real side keeps the '
      'new input (%r; real %.1f, twin %.1f): never a silent divergence'
      % (refused2.get('error'), real2.ctrl['a'], twin2.ctrl['a']),
      refused2['ok'] is False and 'THE REAL SIDE KEEPS THE NEW INPUT' in refused2['error'] and real2.ctrl['a'] == 8.0
      and twin2.ctrl['a'] == 2.0, (refused2, real2.ctrl))

print('%d/%d' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
