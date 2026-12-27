"""Selftest of the sensor and drive binding (cs-4b) and of the door through the board module's `pol board gen`.
Host only. From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_binding_selftest"""
import contextlib
import inspect
import io
import json
import math
import os
import re
import shutil
import sys
import tempfile
from types import SimpleNamespace

from controlspace import controlspace_basis as B, controlspace_seed as S
from controlspace.custom import control_binding as CB
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_sim as CS

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
        return ''
    except ValueError as e:
        return str(e)


def row(cls, **k):
    d = {p.name: p.default for p in inspect.signature(getattr(cls.__init__, '__wrapped__', cls.__init__)).parameters.values()
         if p.name not in ('self', 'manager')}
    d.update(k)
    return d


TRAVEL = math.radians(300.0)     # selftest premise: a single-turn pot with 300 degrees of electrical travel
SENSOR = dict(kind='potentiometer', adc_channel=0, value_at_gnd=0.0, value_at_ref=TRAVEL,
              source='selftest premise: 300 degrees of electrical travel, wiper at GND = 0 rad')
DRIVE = dict(kind='pwm', pwm_pin=6, value_at_full_duty=5.0, direction_pin=7,
             source='selftest premise: a drive that gives 5 V at full duty')


def rows(name='pot-pos', out=(-3.0, 3.0), **design):
    N = lambda n, kind, params=None, inputs=(): row(B.ControlNode, name='%s-%s' % (name, n), design_name=name, kind=kind,
                                                    params_json=json.dumps(params or {}),
                                                    inputs_json=json.dumps(['%s-%s' % (name, i) for i in inputs]))
    o = dict(actuator='drive', unit='V')
    if out is not None:
        o.update(lo=out[0], hi=out[1])
    d = dict(period_s=0.01, frac_bits=16, report_every=5, revision=1)
    d.update(design)
    return {'ControlDesign': [row(B.ControlDesign, name=name, **d)],
            'ControlNode': [N('sp', 'setpoint', dict(lo=0.0, hi=5.0, unit='rad')), N('y', 'measurement', dict(unit='rad')),
                            N('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
                            N('pid', 'pid', dict(kp=2.0, ki=0.0, kd=0.0, out_min=(out or (-3.0, 3.0))[0],
                                                 out_max=(out or (-3.0, 3.0))[1]), ['err']),
                            N('out', 'output', o, ['pid'])]}


def mgr(tables):
    return SimpleNamespace(objectTables={c: {r['name']: SimpleNamespace(**r) for r in rs} for c, rs in tables.items()})


def prog_of(tables, name='pot-pos'):
    return FX.compile_design(CS.design_specs(mgr(tables), name), 16)


PROG = prog_of(rows())
b = CB.compile_binding(PROG, SENSOR, DRIVE)

# ---- the sensor
worst = max(abs(CB.read_count(b, c) * PROG['lsb'] - TRAVEL * c / 1024.0) for c in range(1024))
check('every ADC code reads as value_at_gnd + travel x code / 1024 (the ADC\'s own rule) within half a count: worst '
      '%.2g rad against a count of %.2g' % (worst, PROG['lsb']), worst <= 0.5 * PROG['lsb'] + 1e-12, worst)
check('the binding states what it costs: one ADC step is %.4f rad (%.0f counts), the top reading is one step short of '
      'the full travel, and a conversion takes 104 us (13 clocks at 125 kHz), 1 %% of the 10 ms period'
      % (b['facts']['sensor_step'], b['facts']['sensor_step_counts']),
      abs(b['facts']['sensor_step'] - TRAVEL / 1024) < 1e-12 and abs(b['facts']['sensor_top'] - TRAVEL * 1023 / 1024) < 1e-12
      and b['facts']['adc_us'] == 104.0 and b['facts']['adc_first_us'] == 200.0
      and abs(b['facts']['adc_share_of_period'] - 0.0104) < 1e-9 and b['facts']['pwm_hz'] == 976.5625, b['facts'])
check('an ideal pot at a value gives the code whose reading is at or just below it (never above, never more than a '
      'step below); beyond the travel it stays at the end codes',
      all(0 <= v - CB.read_count(b, CB.code_for(b, v)) * PROG['lsb'] <= b['facts']['sensor_step'] + PROG['lsb']
          for v in (0.0, 0.3, 1.0, 2.5, 5.0)) and CB.code_for(b, -1.0) == 0 and CB.code_for(b, 9.0) == 1023)
rev = CB.compile_binding(PROG, dict(SENSOR, value_at_gnd=TRAVEL, value_at_ref=0.0), DRIVE)
check('a pot wired the other way round (value falls as the voltage rises) reads correctly too',
      abs(CB.read_count(rev, 256) * PROG['lsb'] - TRAVEL * 0.75) <= 0.5 * PROG['lsb'] + 1e-12)

# ---- the drive
cnt = lambda v: FX.rha(v * 2 ** 16)
check('the drive: 5 V is duty 255, 2.5 V duty 128 (127.5 rounds away from zero), 0 is 0; the sign goes to the '
      'direction pin (high for positive); an output below half a step is duty 0',
      CB.write_duty(b, cnt(5.0)) == (255, 1) and CB.write_duty(b, cnt(2.5)) == (128, 1) and CB.write_duty(b, 0) == (0, 1)
      and CB.write_duty(b, cnt(-2.5)) == (128, 0) and CB.write_duty(b, cnt(0.009)) == (0, 1)
      and CB.write_duty(b, cnt(0.0099)) == (1, 1), [CB.write_duty(b, cnt(v)) for v in (5.0, 2.5, -2.5, 0.009, 0.0099)])
check('duty never passes 255, whatever count arrives', CB.write_duty(b, FX.I32_MAX) == (255, 1) and CB.write_duty(b, -FX.I32_MAX) == (255, 0))

# ---- refusals
check('nothing is assumed: a sensor without its source, its channel or an end value is refused by name',
      'source' in bad(lambda: CB.compile_binding(PROG, {k: v for k, v in SENSOR.items() if k != 'source'}, DRIVE))
      and 'value_at_ref' in bad(lambda: CB.compile_binding(PROG, {k: v for k, v in SENSOR.items() if k != 'value_at_ref'}, DRIVE))
      and 'not one of' in bad(lambda: CB.compile_binding(PROG, dict(SENSOR, kind='encoder'), DRIVE)))
check('pins are checked against the board\'s own rows: A6 does not exist, D3 is not offered for PWM (Timer2 is the '
      'tick), the direction pin cannot be the PWM pin or the serial line',
      'A0..A5' in bad(lambda: CB.compile_binding(PROG, dict(SENSOR, adc_channel=6), DRIVE))
      and 'Timer2' in bad(lambda: CB.compile_binding(PROG, SENSOR, dict(DRIVE, pwm_pin=3)))
      and 'direction_pin' in bad(lambda: CB.compile_binding(PROG, SENSOR, dict(DRIVE, direction_pin=6)))
      and 'direction_pin' in bad(lambda: CB.compile_binding(PROG, SENSOR, dict(DRIVE, direction_pin=1))))
check('a design whose output can go negative is refused with no direction pin; one that only pushes one way is not',
      'no direction_pin' in bad(lambda: CB.compile_binding(PROG, SENSOR, {k: v for k, v in DRIVE.items() if k != 'direction_pin'}))
      and CB.compile_binding(prog_of(rows(out=(0.0, 3.0))), SENSOR, {k: v for k, v in DRIVE.items() if k != 'direction_pin'})
      ['drive']['direction_pin'] is None)
check('a drive smaller than the design\'s output limit is refused (it would be flat out while the loop believes it is '
      'not); a design whose output states no limit is refused too',
      'flat out' in bad(lambda: CB.compile_binding(PROG, SENSOR, dict(DRIVE, value_at_full_duty=2.0)))
      and 'states no lo / hi' in bad(lambda: CB.compile_binding(prog_of(rows(out=None)), SENSOR, DRIVE)))
c_text = CB.render_c(PROG, b)
code = re.sub(r'/\*.*?\*/|#include[^\n]*', '', c_text, flags=re.S)
check('the generated hw_binding.c is integers only (no float, no double, no division) and names the stated sources',
      not re.search(r'\b(float|double)\b|/|%', code) and 'selftest premise: 300 degrees' in c_text
      and 'OCR0A' in code and 'PORTD' in code, code[:300])
check('D9 uses Timer1 in the same 8-bit fast mode', 'TCCR1A' in CB.render_c(PROG, CB.compile_binding(PROG, SENSOR, dict(DRIVE, pwm_pin=9))))

# ---- through the registered compiler and the board module's gen
from board.custom import gen as G
BIND = row(B.ControlBinding, name='pot-pos-on-uno', design_name='pot-pos', loop_name='axis', device_id=4,
           board='arduino-uno-r3', sensor_json=json.dumps(SENSOR), drive_json=json.dumps(DRIVE))
tables = dict(rows(), ControlBinding=[BIND])
tmp = tempfile.mkdtemp(prefix='ctl-bind-')
try:
    r = G.gen_compiled('uno', 'controlspace-loop', dict(design_name='pot-pos', binding_name='pot-pos-on-uno'),
                       os.path.join(tmp, 'w1'), mgr(tables))
    files = sorted(os.listdir(r['project_dir']))
    check('`pol board gen` with the control space\'s compiler writes the whole project where `pol board build` looks: %s'
          % ', '.join(files),
          files == ['control_loop_cfg.h', 'controlloopstate_packets.h', 'ctl_edge.h', 'hw_binding.c', 'main.c', 'pot_pos_ctl.h']
          and r['state'] == 'generated' and r['variant'] == 'compiled:controlspace-loop'
          and G.read_record(os.path.join(tmp, 'w1'))['source_sha'] == r['source_sha'], files)
    cls = json.loads(r['classes_json'])
    rep = json.load(open(os.path.join(tmp, 'w1', 'pot_pos_ctl_report.json')))
    check('the build record names the class the firmware speaks, with its contract and wire hashes and the hash of the '
          'header in the project; the compile report (beside the project, not in it) carries the binding with its '
          'sources; the record has every field a FirmwareBuild row takes',
          [c['class'] for c in cls] == ['ControlLoopState'] and cls[0]['hash_v2'] and cls[0]['contract_hash']
          and cls[0]['header_sha256'] == G.sha256(open(os.path.join(r['project_dir'], 'controlloopstate_packets.h')).read())
          and rep['binding']['sensor']['source'].startswith('selftest premise') and rep['loop_name'] == 'axis'
          and 'CTL_DEVICE_ID 4u' in open(os.path.join(r['project_dir'], 'control_loop_cfg.h')).read()
          and set(G.row_fields(r)) >= {'name', 'variant', 'classes_json', 'source_sha', 'repro_json'}, cls)

    def refused(params, t=None, m=None):
        try:
            G.gen_compiled('uno', 'controlspace-loop', params, os.path.join(tmp, 'wx'), m or mgr(t or tables))
            return ''
        except G.GenRefused as e:
            return str(e)
    check('a project with no sensor and drive is refused here (it would not build); so are an unknown binding, a '
          'binding of another design, and a compiler that does not exist',
          'does not link' in refused(dict(design_name='pot-pos', loop_name='axis'))
          and 'no ControlBinding' in refused(dict(design_name='pot-pos', binding_name='nope'))
          and "is for design 'other'" in refused(dict(design_name='pot-pos', binding_name='pot-pos-on-uno'),
                                                  dict(tables, ControlBinding=[dict(BIND, design_name='other')]))
          )
    try:
        G.gen_compiled('uno', 'no-such-compiler', {}, os.path.join(tmp, 'wx'), mgr(tables))
        nc = ''
    except G.GenRefused as e:
        nc = str(e)
    m2 = mgr(tables)
    m2.objectTables['GraphCompilerDefinition'] = {'controlspace-loop': SimpleNamespace(
        **dict(next(r_ for n, c, rs in S.CONTROLSPACE_SEED_PAIRS if n == 'GraphCompilerDefinition' for r_ in rs), enabled=False))}
    check('a compiler nobody registered is refused by name; on a server whose compiler row is switched off, the door is closed',
          'no graph compiler' in nc and 'disabled' in refused(dict(design_name='pot-pos', binding_name='pot-pos-on-uno'), m=m2),
          (nc, refused(dict(design_name='pot-pos', binding_name='pot-pos-on-uno'), m=m2)))
    # the command line, as `pol board gen uno --compiler ...` runs it
    rf = os.path.join(tmp, 'rows.json')
    json.dump(tables, open(rf, 'w'))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = G.main(['uno', '--compiler', 'controlspace-loop', '--param', 'design_name=pot-pos', '--param',
                     'binding_name=pot-pos-on-uno', '--rows', rf, '--out', os.path.join(tmp, 'w2')])
        rc2 = G.main(['uno', '--compiler', 'controlspace-loop', '--param', 'design_name=pot-pos', '--out', os.path.join(tmp, 'w3')])
    text = out.getvalue()
    check('the command line: `pol board gen uno --compiler controlspace-loop --param ... --rows <export>` makes the '
          'same project (same source hash); without rows it refuses and says what to pass',
          rc == 0 and rc2 == 1 and 'pass --rows' in text
          and G.read_record(os.path.join(tmp, 'w2'))['source_sha'] == r['source_sha'], text[-400:])
    r0 = G.gen('uno', None, os.path.join(tmp, 'w4'))
    check('the board module\'s own template path is untouched: the default variant still generates',
          r0['variant'] == 'uno-sim-rig' and r0['state'] == 'generated')
finally:
    shutil.rmtree(tmp, ignore_errors=True)


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
