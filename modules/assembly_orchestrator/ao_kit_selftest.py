"""Selftest of assembly_orchestrator.custom.ao_kit: labels, a kit in its dock, and a job that does not start without it.
Codes, counts and times are selftest choices.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_kit_selftest
"""
import itertools
import os
import sys
import tempfile

from assembly_orchestrator.custom import ao_cameras as CM
from assembly_orchestrator.custom import ao_job as JB
from assembly_orchestrator.custom import ao_kit as K

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


# ---- labels
free = [c for c in K.ALPHABET if c not in K.CONFUSED]
codes = ['SHF1-%s%s' % (a, b) for a, b in itertools.product(free, free)]
made = [K.label(c) for c in codes if K.check_character(c) not in K.CONFUSED]
caught = all(K.read_label(t[:i] + x + t[i + 1:])[0] is None for t in made[::37] for i in range(len(t)) if t[i] != '-' for x in K.ALPHABET if x != t[i])
check('LABELS: the check character is ISO 7064 MOD 37,36 (the standard\'s use in the GRid code A1-2425G-ABC1234002 gives M: %s); %d of %d '
      'codes give a printable label, all read back; EVERY single wrong character in %d of them is caught; I and O are refused'
      % (K.check_character('A1-2425G-ABC1234002'), len(made), len(codes), len(made[::37])),
      K.check_character('A1-2425G-ABC1234002') == 'M' and caught and len(made) > 900 and all(K.read_label(t)[0] == t[:-2] for t in made)
      and 'no I or O' in bad(lambda: K.label('SIDE-1')), (caught, len(made)))

# ---- one kit, complete, then everything that can be wrong with it
SLOTS = dict(A=K.slot('SHF1-S1', 'left side', 1, 'part'), B=K.slot('SHF1-S3', 'right side', 1, 'part'), C=K.slot('SHF1-M8', 'M8 screw', 6, 'bin'))
T = {c: K.label(c) for c in ('KT-2', 'SHF1-S1', 'SHF1-S3', 'SHF1-M8', 'SHF1-B2')}


def seen(**change):
    r = lambda place, code, cam='c1', t=99.0: dict(place=place, text=T[code], camera=cam, at_s=t)
    return dict(dict(dock=dict(seated=True, latched=True, at_s=99.5), kit=[dict(text=T['KT-2'], camera='c1', at_s=99.0)],
                     reads=[r('A', 'SHF1-S1'), r('B', 'SHF1-S3'), r('C', 'SHF1-M8')],
                     counts=dict(C=dict(at_least=6, at_most=6, how='weight', at_s=99.0))), **change)


acc = lambda s, views=1: K.account('KT-2', SLOTS, s, 100.0, 5.0, views)
kinds = lambda a: sorted((p['place'], p['kind']) for p in a['problems'])
full = seen()
swap = seen(reads=[dict(full['reads'][0], text=T['SHF1-S3']), dict(full['reads'][1], text=T['SHF1-S1']), full['reads'][2]])
cases = {
    'latch open': (seen(dock=dict(seated=True, latched=False, at_s=99.5)), [('dock', 'not loaded')]),
    'latch not stated': (seen(dock=dict(seated=True, at_s=99.5)), [('dock', 'not loaded')]),
    'dock silent': (seen(dock=dict(seated=True, latched=True, at_s=90.0)), [('dock', 'not looked at')]),
    'another kit': (seen(kit=[dict(text=T['SHF1-B2'], camera='c1', at_s=99.0)]), [('kit', 'wrong part')]),
    'two parts swapped': (swap, [('A', 'wrong part'), ('B', 'wrong part')]),
    'one place empty': (seen(reads=[full['reads'][0], full['reads'][2], dict(place='B', text=None, camera='c1', at_s=99.0)]), [('B', 'not read')]),
    'one place never looked at': (seen(reads=[full['reads'][0], full['reads'][2]]), [('B', 'not looked at')]),
    'an old reading': (seen(reads=[full['reads'][0], dict(full['reads'][1], at_s=80.0), full['reads'][2]]), [('B', 'not looked at')]),
    'a reading from the future': (seen(reads=[full['reads'][0], dict(full['reads'][1], at_s=101.0), full['reads'][2]]), [('B', 'not looked at')]),
    'a misread label': (seen(reads=[full['reads'][0], dict(full['reads'][1], text='SHF1-53-' + T['SHF1-S3'][-1]), full['reads'][2]]), [('B', 'not read')]),
    'bin not counted': (seen(counts={}), [('C', 'not counted')]),
    'five screws of six': (seen(counts=dict(C=dict(at_least=5, at_most=5, how='weight', at_s=99.0))), [('C', 'too few')]),
    'five or six': (seen(counts=dict(C=dict(at_least=5, at_most=6, how='weight', at_s=99.0))), [('C', 'too few or not sure')]),
    'a part where none belongs': (seen(reads=full['reads'] + [dict(place='floor', text=T['SHF1-B2'], camera='c1', at_s=99.0)]), [('floor', 'not a place')]),
}
got = {n: kinds(acc(s)) for n, (s, _) in cases.items()}
check('THE KIT IS ACCOUNTED FOR: complete, it passes; each of %d faults alone stops it and is named (%s). A bin\'s label alone is not enough: '
      'its screws must be counted' % (len(cases), ', '.join(cases)), acc(full)['ok'] and all(got[n] == w for n, (_, w) in cases.items()),
      {n: g for n, g in got.items() if g != cases[n][1]})
two = seen(reads=full['reads'] + [dict(r, camera='c2') for r in full['reads']], kit=full['kit'] + [dict(full['kit'][0], camera='c2')])
split = seen(reads=two['reads'][:-3] + [dict(two['reads'][0], camera='c2', text=T['SHF1-S3'])] + two['reads'][-2:], kit=two['kit'])
check('TWO CAMERAS ASKED FOR: one camera reading twice is not two; two that agree pass; two that disagree do not',
      not acc(seen(reads=full['reads'] * 2, kit=full['kit'] * 2), 2)['ok'] and acc(two, 2)['ok'] and ('A', 'wrong part') in kinds(acc(split, 2)), acc(split, 2))

# ---- the gate: the plan and the kit belong together; what is built in is no longer looked for
USES = {'place left': dict(A=1), 'place right': dict(B=1), 'screws 1': dict(C=4), 'screws 2': dict(C=2)}
PLAN = list(USES)
eyes = dict(now=full)
G = K.gate('KT-2', SLOTS, USES, lambda: eyes['now'], lambda: 100.0, 5.0, 1)
eyes['now'] = seen(reads=[full['reads'][2]], counts=dict(C=dict(at_least=2, at_most=2, how='weight', at_s=99.0)))
half = (G(PLAN, ['place left', 'place right', 'screws 1']), G(PLAN, ['place left']))
check('PART WAY THROUGH: with both sides and four screws built in, two screws in the bin are enough; with only the left side in, the right one and '
      'four screws are missing. A plan that takes other parts than the kit holds is refused, and so is one without a step the kit names',
      half[0]['ok'] and kinds(half[1]) == [('B', 'not looked at'), ('C', 'too few')]
      and 'something else' in bad(lambda: K.gate('KT-2', SLOTS, dict(USES, **{'screws 2': dict(C=1)}), None, None, 5.0, 1))
      and 'no step' in bad(lambda: G(PLAN[:2], [])), half)

# ---- a job does not start without its kit
from assembly_orchestrator import ao_job_selftest as J  # noqa: E402  (its cell and stated choices; it runs its own checks)

with tempfile.TemporaryDirectory() as tmp:
    ck, recs = os.path.join(tmp, 'job.checkpoint.json'), os.path.join(tmp, 'runs.jsonl')
    ts, w, db = J.cell(201)
    slots, uses = dict(A=K.slot('SHF1-M8', 'M8 screw', 1, 'part')), {'drive screw': dict(A=1)}
    r0 = dict(place='A', text=T['SHF1-M8'], camera='c1')
    now = ts.arm.now
    here = dict(yes=False)

    def look():
        t = now()
        return dict(dock=dict(seated=True, latched=here['yes'], at_s=t), kit=[dict(text=T['KT-2'], camera='c1', at_s=t)], reads=[dict(r0, at_s=t)], counts={})

    g = K.gate('KT-2', slots, uses, look, now, 5.0, 1)
    t0, q0 = w.t, dict(ts.arm.measured()) if hasattr(ts.arm, 'measured') else None
    no = JB.run_job('no kit', J.STEPS, {'arm': ts}, J.stated(ts, kit=g), ts.step, now, ck, recs)
    stood = w.t == t0 and not os.path.exists(ck)
    here['yes'] = True
    yes = JB.run_job('kit loaded', J.STEPS, {'arm': ts}, J.stated(ts, kit=g), ts.step, now, ck, recs)
    kept = JB.records(recs)[0]
    check('NO KIT, NO JOB: with the dock\'s latch open run_job runs no step (the world\'s clock did not move), and keeps the refusal with its reason ("%s"); '
          'latched, the same job runs to its end. The check must be callable or None'
          % kept[0]['kit']['problems'][0]['words'],
          no['result'] == 'kit not complete' and stood and len(no['left']) == len(J.STEPS) and yes['result'] == 'complete'
          and [k['result'] for k in kept] == ['kit not complete', 'complete']
          and 'ao_kit.gate' in bad(lambda: JB.run_job('x', J.STEPS, {'arm': ts}, J.stated(ts, kit=True), ts.step, now, ck, recs)), (no['result'], stood, yes['result']))

# ---- how large a character is in the picture
cam = CM.camera('c', 'fixed', CM.view([0, 0, 500], [0, 0, -1]), None, 30, (100, 900), pixels_across=1000)
px = K.char_pixels(cam, [0, 0, 0], [0, 0, 1], 5.0)
check('CHARACTER SIZE IN THE PICTURE: 5 mm at 500 mm, 1000 pixels over 60 degrees: %.2f pixels (by hand 1000 x 5 / 577.35); half of it on a face turned 60 '
      'degrees, none on a face looking away, unknown without a pixel count' % px,
      abs(px - 1000 * 5 / 577.350269) < 1e-6 and abs(K.char_pixels(cam, [0, 0, 0], [3 ** .5, 0, 1], 5.0) - px / 2) < 1e-9
      and K.char_pixels(cam, [0, 0, 0], [0, 0, -1], 5.0) == 0 and K.char_pixels(dict(cam, pixels_across=None), [0, 0, 0], [0, 0, 1], 5.0) is None, px)

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
