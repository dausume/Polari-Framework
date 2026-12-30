"""Selftest of the drive unit gateway on an EMULATED CAN BUS (cs-11): the gateway opens a CAN socket on a Linux virtual
CAN interface exactly as it would on a real adapter's interface, and the simulated drive units sit on the same bus through
a second CAN socket. No hardware. From modules/:

    PYTHONPATH=.:.. python3 -m controlspace.control_vcan_selftest            (interface vcan0)
    CONTROLSPACE_CAN_IF=vcan1 PYTHONPATH=.:.. python3 -m controlspace.control_vcan_selftest

NEEDS a virtual CAN interface, which only an administrator can make (it is not made here):

    sudo modprobe vcan
    sudo ip link add dev vcan0 type vcan
    sudo ip link set up vcan0

Without one nothing is opened and the selftest says it did not run (exit 2). It refuses an interface that is not a
VIRTUAL CAN interface: it sends frames, and frames on a real bus would reach real drive units.

It builds on the rows of control_gateway_selftest (which builds on control_drive_unit_selftest) and requires both to pass.
"""
import contextlib
import io
import os
import sys
import time

IFACE = os.environ.get('CONTROLSPACE_CAN_IF', 'vcan0')
ARPHRD_CAN = 280                      # linux/if_arp.h


def interface_kind(name):
    """'' if there is no such interface; else 'vcan', 'can' (a real or other CAN interface) or 'other'."""
    base = '/sys/class/net/%s' % name
    if '/' in name or not os.path.isdir(base):
        return ''
    try:
        with open(base + '/type') as fh:
            if int(fh.read().strip()) != ARPHRD_CAN:
                return 'other'
    except (OSError, ValueError):
        return 'other'
    # a virtual interface has no device behind it and sits under /sys/devices/virtual
    virtual = '/devices/virtual/' in os.path.realpath(base) and not os.path.exists(base + '/device')
    return 'vcan' if virtual else 'can'


def main():
    kind = interface_kind(IFACE)
    if kind != 'vcan':
        print('NOT RUN: %s' % ('there is no interface %s' % IFACE if not kind else
                               'interface %s is not a VIRTUAL CAN interface (%s); this selftest sends frames and '
                               'is only run on an emulated bus' % (IFACE, kind)))
        print('  to make one: sudo modprobe vcan; sudo ip link add dev vcan0 type vcan; sudo ip link set up vcan0')
        return 2
    with contextlib.redirect_stdout(io.StringIO()):
        from controlspace import control_gateway_selftest as G
    from controlspace.custom import control_can_bus as BUS
    from controlspace.custom import control_can_motor as CAN
    from controlspace.custom import control_device as DEV
    from controlspace.custom import control_gateway as GW
    from controlspace.custom import control_state as ST
    from grpcbridge.custom import wire_ref
    ok = []

    def check(label, cond, extra=''):
        ok.append(bool(cond))
        print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))

    check('the selftests this builds on pass (%d drive unit, %d gateway checks)' % (len(G.J.ok), len(G.ok)), all(G.J.ok) and all(G.ok))
    M, SEND, NAMES = G.M, G.SEND, G.NAMES
    near, far = BUS.open_can(IFACE), BUS.open_can(IFACE)
    try:
        for _ in range(3):                                   # frames another program left on the bus are not ours
            time.sleep(0.01)
            near.recv(), far.recv()
        stale = (near.received, far.received)
        near.received = far.received = 0
        gw = GW.gateway_from_bindings(M, NAMES, near, boot_session=21)
        seg = GW.twin_segment(M, NAMES, far)
        jt = {j.node: j for j in seg.drive_units}
        parser, reports = DEV.new_parser(), {3: [], 4: []}

        def up(data):
            for _mt, dev, _seq, payload, _ver in parser.feed(data):
                reports[dev].append(wire_ref.decode(gw.spec, payload)[2])

        # the kernel carries the frames; simulated time moves one send period per gateway period
        go = lambda seconds: GW.run(gw, seconds=seconds, up=up, sleep=lambda w: (time.sleep(w), seg.pump(SEND)))
        hold = gw.stop_all
        gw.stop_all = lambda: True                           # between the runs below the drive units are left as they are
        r0 = go(0.2)
        f = gw.facts()
        check('on %s the gateway opens a CAN socket as it would on an adapter\'s interface, the simulated drive units a '
              'second one; each link asks its drive unit what it is through the kernel\'s CAN layer and comes ready '
              '(firmware %s, torque exponent %s); no frame failed to send' % (IFACE, f['drive_units'][3]['firmware'], f['drive_units'][3]['torque_exp']),
              all(f['drive_units'][d]['phase'] == 'ready' and f['drive_units'][d]['firmware'] == (1, 8) for d in (3, 4))
              and near.tx_failed == far.tx_failed == 0 and near.errors == 0, f)
        gw.receive(DEV.command_frame(gw.spec, 1, ST.command('elbow', 1, setpoint=0.5, enable=True), device_id=4))
        r1 = go(1.0)
        e, s = reports[4][-1], reports[3][-1]
        check('a command for the elbow, sent as the standing frame, moves the elbow only: it reports %.4f rad, '
              'confirmed, active; the shoulder on the same bus stays idle at %.4f rad. %d of %d periods were late '
              'on this machine' % (e['measurement'], s['measurement'], r1['late'], r1['periods']),
              ST.confirmed(e, 1, 21) is True and abs(e['measurement'] - 0.5) <= 1.5e-4 and e['status'] == 'active'
              and s['status'] == 'idle' and abs(s['measurement']) < 1e-4 and jt[6].bridge and not jt[5].bridge, (e, s, r1))
        check('a socket on a CAN bus does not hear its own frames: the gateway received only what the drive units sent '
              '(%d) and the drive units only what the gateway sent (%d)' % (near.received, far.received),
              near.received <= far.sent and far.received <= near.sent and far.received > 200, (near.counts(), far.counts()))
        for _ in range(60):                                  # the gateway is gone; the drive units go on
            seg.pump(SEND)
        got = [CAN.parse(fr) for fr in near.recv()]
        timeouts = [m for m in got if m and m['kind'] == 'status' and m['node'] == 6]
        check('with the gateway silent the elbow\'s lease runs out and its status frame, sent unasked, is on the bus '
              'for whoever listens (fault command-timeout); its bridge opens after the stop',
              len(timeouts) == 1 and timeouts[0]['faults'] == ['command-timeout'] and jt[6].bridge is False, got[-3:])
        gw.stop_all = hold
        gw.stop_all()
        seg.pump(SEND)
        check('the broadcast DISABLE crosses the emulated bus too', far.received > 0 and not jt[5].bridge and not jt[6].bridge)
        print('  (frames already on %s before the run, not ours: %d read by the gateway\'s socket, %d by the drive units\')'
              % (IFACE, stale[0], stale[1]))
    finally:
        near.close()
        far.close()
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
