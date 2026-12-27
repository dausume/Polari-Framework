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
hal, macros = CB.hal_part(b)
c_text = CB.render_c(PROG, b, macros)
code = re.sub(r'/\*.*?\*/|#include[^\n]*|#error[^\n]*', '', c_text, flags=re.S)
check('the generated hw_binding.c is integers only (no float, no double, no division), names the stated sources, and '
      'names NO register: the ADC through hal.h, the duty and the direction pin through generated HAL units',
      not re.search(r'\b(float|double)\b|/|%', code) and 'selftest premise: 300 degrees' in c_text
      and not re.search(r'\b(OCR\w+|PORT\w|DDR\w|ADMUX|ADCSRA|TCCR\w+)\b', code)
      and 'hal_adc_read(ADC_CHANNEL)' in code and 'HAL_PWM_SET_DUTY(' in code and 'HAL_GPIO_SET_LOW_PD7()' in code, code[:300])
check('what the binding REQUIRES of the HAL is exactly the direction pin\'s three units on its pin; a drive with no '
      'direction pin requires nothing',
      [u['key'] for u in hal['units']] and {u['operation'] for u in hal['units']} == set(CB.DIR_OPS)
      and {u['pin'] for u in hal['units']} == {'PD7'}
      and CB.hal_part(CB.compile_binding(prog_of(rows(out=(0.0, 3.0))), SENSOR,
                                         {k: v for k, v in DRIVE.items() if k != 'direction_pin'})) == (None, {}), hal['units'])
rp = CB.compile_binding(PROG, dict(kind='replay', counts=[5, None, -7], source='selftest table'), dict(kind='none', source='selftest'))
check('a replay sensor (tests, bench replays) reads a table and no pin, a "none" drive drives nothing: no board knob is '
      'fixed and nothing is required of the HAL',
      CB.knobs(rp) == {} and CB.hal_part(rp) == (None, {}) and 'hal_adc_read' not in CB.render_c(PROG, rp, {})
      and 'HAL_PWM' not in CB.render_c(PROG, rp, {})
      and 'whole numbers' in bad(lambda: CB.compile_binding(PROG, dict(kind='replay', counts=[1.5], source='x'), DRIVE)))

# ---- as a variant of the board module's template: `pol board gen uno --variant uno-control-loop`
from board.custom import gen as G, variants as V
from controlspace.custom import control_device as DV
from controlspace.custom import control_firmware as FW
BIND = row(B.ControlBinding, name='pot-pos-on-uno', design_name='pot-pos', loop_name='axis', device_id=4,
           board='arduino-uno-r3', sensor_json=json.dumps(SENSOR), drive_json=json.dumps(DRIVE))
tables = dict(rows(), ControlBinding=[BIND], EnumMapping=[dict(r_) for r_ in S.SEED_CONTROL_ENUM_MAPPINGS])
tmp = tempfile.mkdtemp(prefix='ctl-bind-')
try:
    r = FW.generate(mgr(tables), 'pot-pos-on-uno', os.path.join(tmp, 'w1'))
    files = sorted(os.listdir(r['project_dir']))
    TEMPLATE = {'Makefile', 'hal.c', 'hal.h', 'main.c'}
    BOARD_GEN = {'board_config.h', 'controlloopstate_packets.h', 'polari_hal_atmega328p.h'}
    COMPILED = {'control_loop_cfg.h', 'ctl_edge.h', 'hw_binding.c', 'pot_pos_ctl.h'}
    tpl = os.path.join(os.path.dirname(G.__file__), 'firmware', 'uno')
    check('the project is the board template\'s (%s), what the board module generates for every variant (%s) and the '
          'part compiled from the design\'s rows (%s), in one folder' % tuple(', '.join(sorted(x)) for x in (TEMPLATE, BOARD_GEN, COMPILED)),
          set(files) == TEMPLATE | BOARD_GEN | COMPILED and r['variant'] == 'uno-control-loop' and r['state'] == 'generated'
          and open(os.path.join(r['project_dir'], 'main.c')).read() == open(os.path.join(tpl, 'apps', 'control_loop.c')).read()
          and open(os.path.join(r['project_dir'], 'hal.c')).read() == open(os.path.join(tpl, 'hal.c')).read(), files)
    cfg = open(os.path.join(r['project_dir'], 'board_config.h')).read()
    hh = open(os.path.join(r['project_dir'], 'polari_hal_atmega328p.h')).read()
    check('the rows fix the board\'s knobs: the loop\'s name and device id, the pot\'s channel, the drive\'s pin; only the '
          'features this loop uses are on',
          '#define RIG_NAME     "axis"' in cfg and '#define DEVICE_ID    4u' in cfg and '#define PWM_PIN      6' in cfg
          and '#define ADC_CHANNEL  0' in cfg and '#define FEATURE_LED  0' in cfg and '#define FEATURE_ADC  1' in cfg
          and '#define RX_RING 128' in cfg, cfg)
    units = set(re.findall(r'^/\* (\w+\.\w+) on', hh, re.M))
    check('the ONE generated HAL header holds what this build uses and nothing else: the serial link, the tick, the ADC, '
          'the PWM output on D6 and the direction pin on D7; no LED, no button, no interrupt-pin unit (%d kinds of unit)'
          % len(units),
          {'gpio.set_high', 'gpio.set_low', 'pwm.set_duty', 'adc.result', 'uart.write', 'timer.init_ctc'} <= units
          and not any(u.startswith('int.') or u == 'gpio.pull_up' for u in units) and 'PB5' not in hh
          and 'HAL_GPIO_SET_LOW_PD7' in hh and 'HAL_PWM_SET_DUTY_PD6' in hh, sorted(units))
    cls = json.loads(r['classes_json'])
    rep = json.load(open(os.path.join(tmp, 'w1', 'pot_pos_ctl_report.json')))
    repro = json.loads(r['repro_json'])
    comp_in = [x for x in repro['inputs'] if x['label'].startswith('compiled by controlspace-loop')]
    check('the build record is the board module\'s own: the class from its pinned contract with the same wire hash the '
          'model uses, every compiled file listed as an input by hash with the rows it came from, the knobs that name '
          'those rows; the compile report sits beside the project with the binding\'s sources',
          [(c['class'], c['source']) for c in cls] == [('ControlLoopState', 'pinned')]
          and cls[0]['hash_v2'] == DV.wire_spec()['hash_v2']
          and {x['path'] for x in comp_in} == {'project/' + f for f in COMPILED}
          and 'binding_name=pot-pos-on-uno' in comp_in[0]['label']
          and repro['knobs']['control_design'] == 'pot-pos' and repro['knobs']['control_binding'] == 'pot-pos-on-uno'
          and rep['binding']['sensor']['source'].startswith('selftest premise') and rep['loop_name'] == 'axis', (cls, comp_in[:1]))
    pin = json.load(open(os.path.join(os.path.dirname(G.__file__), 'contracts', 'ControlLoopState.v1.json')))
    from grpcbridge.custom import proto_gen
    from controlspace.custom import control_state as ST
    check('the contract pinned in the board module is the class\'s own: same field map, same hash as the framework '
          'derives from the class now',
          pin['field_map'] == DV.field_map() and pin['contract_hash'] == proto_gen.contract_hash(ST.field_snapshot())
          and V.APP_CLASSES['control_loop'] == ('ControlLoopState',))

    def refused(fn):
        try:
            fn()
            return ''
        except (G.GenRefused, ValueError) as e:
            return str(e)
    seedv = [dict(v) for v in S.SEED_CONTROL_VARIANTS]
    no_enum = {k: v for k, v in tables.items() if k != 'EnumMapping'}
    m_off = mgr(tables)
    m_off.objectTables['GraphCompilerDefinition'] = {'controlspace-loop': SimpleNamespace(
        **dict(next(r_ for n, c, rs in S.CONTROLSPACE_SEED_PAIRS if n == 'GraphCompilerDefinition' for r_ in rs), enabled=False))}
    g = lambda m, **k: G.gen('uno', work=os.path.join(tmp, 'wx'), variant='uno-control-loop', manager=m, variant_rows=seedv, **k)
    both = dict(control_design='pot-pos', control_binding='pot-pos-on-uno')
    check('gen refuses, naming why: the variant with no design or binding stated; no rows to read; an unknown binding; a '
          'knob that contradicts the rows; a compiler row switched off; a server whose word-to-byte mappings differ '
          'from the ones the firmware\'s model uses',
          'state the knob(s) control_binding, control_design' in refused(lambda: g(mgr(tables)))
          and 'pass --rows' in refused(lambda: g(None, **both))
          and 'no ControlBinding' in refused(lambda: g(mgr(tables), control_design='pot-pos', control_binding='nope'))
          and 'change the rows, not the knob' in refused(lambda: g(mgr(tables), pwm_pin=5, **both))
          and 'disabled' in refused(lambda: g(m_off, **both))
          and 'wire hash' in refused(lambda: g(mgr(no_enum), **both)),
          [refused(lambda: g(mgr(tables))), refused(lambda: g(None, **both)), refused(lambda: g(mgr(tables), pwm_pin=5, **both)),
           refused(lambda: g(m_off, **both)), refused(lambda: g(mgr(no_enum), **both))])
    # the command line, as `pol board gen uno ...` runs it on a machine with no server
    rf = os.path.join(tmp, 'rows.json')
    json.dump(FW.export_rows(mgr(tables), 'pot-pos-on-uno'), open(rf, 'w'))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = G.main(['uno', '--variant', 'uno-control-loop', '--knob', 'control_design=pot-pos', '--knob',
                     'control_binding=pot-pos-on-uno', '--rows', rf, '--out', os.path.join(tmp, 'w2')])
        rc2 = G.main(['uno', '--variant', 'uno-control-loop', '--knob', 'control_design=pot-pos', '--knob',
                      'control_binding=pot-pos-on-uno', '--out', os.path.join(tmp, 'w3')])
    text = out.getvalue()
    check('the command line: `pol board gen uno --variant uno-control-loop --knob control_design=... --knob '
          'control_binding=... --rows <export>` makes the same project (same source hash) from an export of the rows; '
          'without the export it is refused',
          rc == 0 and rc2 == 1 and G.read_record(os.path.join(tmp, 'w2'))['source_sha'] == r['source_sha'], text[-500:])
    r0 = G.gen('uno', None, os.path.join(tmp, 'w4'))
    check('every other variant is as before: the default still generates, with no compiled part in its record',
          r0['variant'] == 'uno-sim-rig' and r0['state'] == 'generated' and 'compiled by' not in r0['repro_json']
          and V.APP_COMPILED == {'control_loop': V.APP_COMPILED['control_loop']})
finally:
    shutil.rmtree(tmp, ignore_errors=True)


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
