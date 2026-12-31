"""Selftest of the simulated device (cs-3b): a control loop behind the same bytes a real board speaks. Host only.
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_device_selftest"""
import json
import struct
import sys
import zlib
from types import SimpleNamespace

from controlspace.custom import control_device as DV
from controlspace.custom import control_sim as CS
from controlspace.custom import control_state as ST
from grpcbridge.custom import wire_ref

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def node(name, kind, params=None, inputs=()):
    return SimpleNamespace(name=name, design_name='d', kind=kind, params_json=json.dumps(params or {}),
                           inputs_json=json.dumps(list(inputs)))


M = SimpleNamespace(objectTables={
    'ControlDesign': {'d': SimpleNamespace(name='d', period_s=0.01)},
    'ControlNode': {n.name: n for n in [
        node('sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad')), node('y', 'measurement', dict(unit='rad')),
        node('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
        node('pid', 'pid', dict(kp=5.0, ki=20.0, kd=0.0, out_min=-10.0, out_max=10.0), ['err']),
        node('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])]}})
design = CS.design_specs(M, 'd')
spec = DV.wire_spec()


def device(boot=7):
    return DV.SimDevice(design, 'axis', boot, 'sp', 'y', 'drive', design_rev=3, spec=spec)


# ---- the format is the framework's
check('the wire spec is the framework\'s own, built from the class: 15 fields behind a presence mask, the two word '
      'fields (status, last_command_result) carried as one byte each',
      spec['class'] == 'ControlLoopState' and spec['field_count'] == 15 and spec['presence'] == 'mask'
      and set(spec['enums']) == {'status', 'last_command_result'}
      and spec['enums']['last_command_result'] == ['applied', 'rejected-invalid', 'rejected-busy'], spec['enums'])
cmd = ST.command('axis', 1, setpoint=0.25, enable=True)
down = DV.command_frame(spec, 1, cmd)
fr = wire_ref.parse_frames(down)
ix, present, vals = wire_ref.decode(spec, fr[0][4])
check('a command is one standard frame (magic 0x504C, CRC32) carrying ONLY the fields set: command_id, enable, '
      'setpoint; the setpoint is an 8-byte SI double, bit for bit',
      len(fr) == 1 and down[:2] == b'\x4c\x50' and sorted(present) == ['command_id', 'enable', 'setpoint']
      and vals == dict(command_id=1, enable=True, setpoint=0.25)
      and struct.unpack('<I', down[-4:])[0] == zlib.crc32(down[:-4]) & 0xFFFFFFFF, (present, vals))

# ---- down and up
dev, rx = device(), DV.new_parser()
u0, up0 = dev.tick(0.0)
r0 = DV.read_reports(rx, spec, up0)[0]
check('before any command the device reports every field: idle, disabled, output 0, nothing answered (the result '
      'reads as the wire\'s "unknown")',
      set(r0) == set(ST.FIELD_NAMES) and r0['status'] == 'idle' and r0['enable'] is False and r0['output'] == 0.0
      and r0['last_command_id'] == 0 and r0['last_command_result'] == 'unknown' and r0['design'] == 'd'
      and r0['design_rev'] == 3 and r0['boot_session'] == 7 and r0['name'] == 'axis', r0)
check('the device answers the command frame; the next report confirms it by number from the same start',
      dev.receive(down) == 1 and ST.confirmed(DV.read_reports(rx, spec, dev.tick(0.0)[1])[0], 1, 7) is True)

# the loop through frames gives exactly the same numbers as the loop run directly on dicts
dev = device()
step, read = CS.first_order(1.0, 0.2)
ctl = CS.Controller(design)
st = ST.new_state('axis', 'd', 3, 7)
step2, read2 = CS.first_order(1.0, 0.2)
same, rx = True, DV.new_parser()
for i in range(300):
    if i == 5:
        dev.receive(DV.command_frame(spec, 1, ST.command('axis', 1, setpoint=0.700013, enable=True)))
        st = ST.apply_command(st, ST.command('axis', 1, setpoint=0.700013, enable=True), ST.setpoint_limits(design))
    u, up = dev.tick(read())
    step(u, 0.01)
    st, u2 = ST.loop_tick(st, ctl, read2(), 'sp', 'y', 'drive')
    step2(u2, 0.01)
    rep = DV.read_reports(rx, spec, up)[0]
    # the one translation the wire makes: 'nothing answered yet' ('' on the board) reads as the enum's 'unknown'
    same = same and u == u2 and all((rep[f] if rep[f] != 'unknown' else '') == st[f] for f in ST.FIELD_NAMES
                                    if f != 'command_id')
check('300 periods through frames equal the same loop run directly, every reported field bit for bit (a double '
      'crosses the wire unchanged); the control-plant settles on the setpoint',
      same and abs(read() - 0.700013) < 1e-4 and rep['setpoint'] == 0.700013, (rep, st))
check('the board does not report the command number it was sent, only the one it answered',
      rep['command_id'] == 0 and rep['last_command_id'] == 1)

# ---- the link is not clean
dev = device()
dev.receive(b'\x00\x13garbage\x4c' + DV.command_frame(spec, 1, ST.command('axis', 1, enable=True)) + b'\xff\xff')
check('noise around a frame is skipped and the frame is still answered', dev.state['last_command_id'] == 1
      and dev.state['enable'] is True and dev.parser.skipped > 0)
bad = bytearray(DV.command_frame(spec, 2, ST.command('axis', 2, setpoint=0.5)))
bad[-6] ^= 0x01
dev.receive(bytes(bad))
check('a frame with a flipped bit fails its CRC: no answer at all, the setpoint unchanged',
      dev.state['last_command_id'] == 1 and dev.state['setpoint'] == 0.0 and dev.parser.bad_crc >= 1)
whole = DV.command_frame(spec, 2, ST.command('axis', 2, setpoint=0.5))
dev.receive(whole[:9])
mid = dev.state['last_command_id']
dev.receive(whole[9:])
check('a frame that arrives in two pieces is answered once it is whole', mid == 1 and dev.state['last_command_id'] == 2
      and dev.state['setpoint'] == 0.5)
dev.receive(whole)
dev.receive(DV.command_frame(spec, 9, ST.command('axis', 2, setpoint=0.9)))
check('the same command number again is not applied twice, whatever it now says', dev.state['setpoint'] == 0.5)
full = wire_ref.parse_frames(DV.command_frame(spec, 3, ST.command('axis', 3, setpoint=0.1)))[0][4]
cut = wire_ref.frame(DV.MSG_TYPE, 0, 3, bytes(full)[:spec['prelude_bytes'] + 3], version=spec['wire_version'])
dev.receive(cut)
check('a good CRC around a payload that ends mid-field: rejected-invalid, the last answered number left alone',
      dev.state['last_command_result'] == 'rejected-invalid' and dev.state['last_command_id'] == 2
      and dev.state['setpoint'] == 0.5 and dev.undecodable == 1, dev.state)
dev.receive(DV.command_frame(spec, 4, ST.command('axis', 4, setpoint=1.5)))
check('a setpoint beyond the design\'s limit is refused at the device, by number',
      dev.state['last_command_id'] == 4 and dev.state['last_command_result'] == 'rejected-invalid'
      and dev.state['setpoint'] == 0.5)
dev.receive(DV.command_frame(spec, 5, dict(name='axis', command_id=5, output=3.0)))
check('a frame that tries to set a report field (output) is refused: an agent sends setpoints, never raw output',
      dev.state['last_command_id'] == 5 and dev.state['last_command_result'] == 'rejected-invalid')
dev.receive(DV.command_frame(spec, 6, ST.command('axis', 6, setpoint=0.2)))
check('and the next good command is applied', dev.state['last_command_result'] == 'applied' and dev.state['setpoint'] == 0.2)

# ---- restart
rx = DV.new_parser()
before = DV.read_reports(rx, spec, dev.tick(0.0)[1])[0]
dev.restart(8)
after = DV.read_reports(rx, spec, dev.tick(0.0)[1])[0]
check('after a device restart a command sent into the old start is "not known", never "done"; the loop is off',
      ST.confirmed(before, 6, 7) is True and ST.confirmed(after, 6, 7) is None and after['enable'] is False
      and after['boot_session'] == 8 and after['seq'] == 1)
u, up = dev.tick(None)
check('a missing measurement: the device reports fault with output 0',
      u == 0.0 and DV.read_reports(rx, spec, up)[0]['status'] == 'fault')
check('a report is %d bytes on the wire' % len(up), 12 + spec['prelude_bytes'] + 4 < len(up) < 160, len(up))

# ---- the model of the fixed-point firmware (the generated firmware is compared with it on the AVR twin)
from controlspace.custom import control_fixed as FX
prog = FX.compile_design(design, 16)
fd, sd = DV.FixedDevice(prog, 'axis', 7, 5, design_rev=3, spec=spec), device()
(s1, r1), (s2, r2) = CS.first_order(1.0, 0.2), CS.first_order(1.0, 0.2)
go = DV.command_frame(spec, 1, ST.command('axis', 1, setpoint=0.700013, enable=True))
fd.receive(go)
sd.receive(go)
rx_f, n_frames, worst = DV.new_parser(), 0, 0.0
for i in range(400):
    u, fr = fd.tick(FX.rha(r1() * 2 ** 16))
    s1(u * prog['lsb'], 0.01)
    u2, _ = sd.tick(r2())
    s2(u2, 0.01)
    worst = max(worst, abs(r1() - r2()))
    if fr:
        n_frames += 1
        rep_f = DV.read_reports(rx_f, spec, fr)[0]
check('the fixed-point device model reports every 5th period (80 frames in 400 periods) with the same fields, and '
      'its control-plant stays within 2 counts of the float device\'s',
      n_frames == 80 and set(rep_f) == set(ST.FIELD_NAMES) - {'command_id'} and worst <= 2 * prog['lsb']
      and ST.confirmed(rep_f, 1, 7) is True, (n_frames, worst / prog['lsb']))
check('the setpoint it reports back is the commanded one rounded to a count (within half a count), as a 4-byte float',
      abs(rep_f['setpoint'] - 0.700013) <= prog['lsb'] / 2 and rep_f['setpoint'] == FX.f32_value(FX.f32_bits(rep_f['setpoint'])))

# ---- a host that starts again: where its numbers begin (next_command_id)
hd, hrx = device(), DV.new_parser()
hd.receive(DV.command_frame(spec, 1, ST.command('axis', 1, setpoint=0.5, enable=True)))     # the old host's command 1
h_old = DV.read_reports(hrx, spec, hd.tick(0.0)[1])[0]
hd.receive(DV.command_frame(spec, 1, ST.command('axis', 1, setpoint=-0.2, enable=True)))    # a new host, numbering from 1 again
h_trap = DV.read_reports(hrx, spec, hd.tick(0.0)[1])[0]
h_next = ST.next_command_id(h_trap)
hd.receive(DV.command_frame(spec, 1, ST.command('axis', h_next, setpoint=-0.2, enable=True)))
h_new = DV.read_reports(hrx, spec, hd.tick(0.0)[1])[0]


def h_refused(last):
    try:
        ST.next_command_id(dict(h_trap, last_command_id=last))
    except ValueError as exc:
        return str(exc)
    except Exception:                    # a crash on a wrong number is not a refusal that says why
        return ''
    return ''


h_wrap = (ST.next_command_id(dict(h_trap, last_command_id=0)), ST.next_command_id(dict(h_trap, last_command_id=41)),
          ST.next_command_id(dict(h_trap, last_command_id=ST.COMMAND_ID_MAX)))
h_bad = [h_refused(x) for x in (-1, ST.COMMAND_ID_MAX + 1, 2.0, True, None, '3')]    # selftest choice: each kind of wrong number
check('a host that starts again and numbers from 1: its command 1 (setpoint -0.2) after the old host\'s command 1 is a repeat '
      'and NOT applied (setpoint stays %.2f), yet the report reads as confirming it (confirmed %s), as the protocol states; a host '
      'taking its first number from next_command_id (%d) IS applied (%r, setpoint %.2f, confirmed %s); after 0, 41 and 65535 the '
      'next is %s; a last_command_id of -1, 65536, 2.0, True, None or \'3\' is refused (%d of 6)'
      % (h_trap['setpoint'], ST.confirmed(h_trap, 1, 7), h_next, h_new['last_command_result'], h_new['setpoint'],
         ST.confirmed(h_new, h_next, 7), h_wrap, sum(1 for x in h_bad if 'last_command_id' in x)),
      h_old['setpoint'] == 0.5 and h_trap['setpoint'] == 0.5 and ST.confirmed(h_trap, 1, 7) is True
      and h_next == 2 and h_new['last_command_id'] == 2 and h_new['last_command_result'] == 'applied'
      and h_new['setpoint'] == -0.2 and ST.confirmed(h_new, h_next, 7) is True
      and h_wrap == (1, 42, 1) and all('last_command_id' in x for x in h_bad), (h_trap, h_new, h_wrap, h_bad))


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
