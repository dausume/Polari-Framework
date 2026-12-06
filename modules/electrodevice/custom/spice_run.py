"""
@module electrodevice.custom.spice_run

ngspice circuit tests (capability-honest: absence of the binary is a
named refusal, never a fake result). The first circuit is the one the
FPGA actually drives: each lit pixel of the 4x4 grid is an FPGA pin
at VDD pushing current through the material-derived resistor into an
LED — 16 branches, currents and verdicts per pin.

The pixels input can come STRAIGHT from the live LedMatrix4x4State
row, so the circuit test evaluates the grid's CURRENT commanded
state: object -> FPGA pins -> (simulated) silicon -> SPICE currents.

@consumers
  - electrodevice.device_api (circuit-test knob act)
  - electrodevice.electrodevice_selftest
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import types
from datetime import datetime, timezone

from electrodevice.custom.device_derive import render_card, subckt_name

#: Generic indicator-LED compact model (~2 V forward at mA currents).
LED_MODEL = '.model polari_led D(Is=1e-18 N=1.8 Rs=2)'

#: Honest current window for a small indicator LED.
LED_MIN_A, LED_MAX_A = 1e-3, 20e-3


def ngspice_bin():
    env = os.environ.get('NGSPICE_BIN')
    if env and os.path.exists(env):
        return env
    found = shutil.which('ngspice')
    if found:
        return found
    home = os.path.expanduser('~/tools/ngspice/bin/ngspice')
    return home if os.path.exists(home) else None


#: the name the board engines know this engine by (board.custom.board_engines.ENGINES)
BOARD_ENGINE = 'ngspice'


def ngspice_where():
    """Where a batch deck WOULD run -> {'how': 'local-binary' | 'local-image' | 'remote' | 'refused', 'where', 'why'}.

    This device's own ngspice comes first, exactly as before (NGSPICE_BIN, the PATH, ~/tools/ngspice), so nothing
    changes where one is installed. Only without one are the board engines asked - their image on this docker, else
    their worker (board.custom.board_engines.resolve, the ladder the compilers and the twin already use): the image
    carries ngspice since 2026-12-06, so a device that holds the image needs no ngspice of its own."""
    binary = ngspice_bin()
    if binary:
        return {'how': 'local-binary', 'where': binary, 'why': 'on this device'}
    try:
        from board.custom import board_engines
    except ImportError:
        return {'how': 'refused', 'where': '',
                'why': 'no ngspice binary on this device, and the board module (whose engines image holds one) is not in this tree'}
    where = board_engines.resolve(BOARD_ENGINE)
    if where['how'] == 'local-image' and not _image_holds_ngspice(board_engines.local_image()):
        return {'how': 'refused', 'where': where['where'],
                'why': 'no ngspice binary on this device, and its board engines image %s holds none (it was built before 2026-12-06): build it again '
                       '(docker compose -f polari-rf-node/docker-compose.board-engines.yml build)' % where['where']}
    return {'how': where['how'], 'where': where['where'], 'why': where['why']}


#: image id -> does it hold ngspice (asked once per image per process: an image never changes under its id)
_IMAGE_HOLDS = {}


def _image_holds_ngspice(image_id):
    if image_id not in _IMAGE_HOLDS:
        from board.custom import engine_run
        try:   # through the engines seam (the same `docker run` every board engine gets), never a second way to start a container
            _IMAGE_HOLDS[image_id] = engine_run.run(BOARD_ENGINE, ['--version'], timeout=60).get('returncode') == 0
        except Exception:  # noqa: BLE001
            return False
    return _IMAGE_HOLDS[image_id]


def ngspice_available():
    return ngspice_where()['how'] != 'refused'


def run_deck(netlist, name='deck.cir', timeout=120):
    """Run ONE deck in batch mode (`ngspice -b`) where ngspice_where() says -> what subprocess.run gives (returncode,
    stdout, stderr) plus how / where. With no engine nothing runs: returncode None and the reason in stderr."""
    where = ngspice_where()
    how, at = where['how'], where['where']
    if how == 'refused':
        return types.SimpleNamespace(returncode=None, stdout='', stderr=where['why'], how=how, where=at)
    if how == 'local-binary':
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, name)
            with open(path, 'w') as fh:
                fh.write(netlist)
            proc = subprocess.run([at, '-b', path], capture_output=True, text=True, timeout=timeout, cwd=td)
        return types.SimpleNamespace(returncode=proc.returncode, stdout=proc.stdout, stderr=proc.stderr, how=how, where=at)
    from board.custom import engine_run
    name = re.sub(r'[^A-Za-z0-9._-]', '-', os.path.basename(name)) or 'deck.cir'   # an engine's job takes plain basenames
    try:
        res = engine_run.run(BOARD_ENGINE, ['-b', name], files={name: netlist.encode()}, timeout=timeout)
    except engine_run.EngineRefused as exc:
        return types.SimpleNamespace(returncode=None, stdout='', stderr=str(exc), how='refused', where=at)
    return types.SimpleNamespace(returncode=res.get('returncode'), stdout=res.get('stdout') or '', stderr=res.get('stderr') or '',
                                 how=res['how'], where=res['where'])


def capability():
    binary = ngspice_bin()
    where = ngspice_where()
    available = where['how'] != 'refused'
    return {'ok': True, 'engine': 'ngspice',
            'available': available,
            'binary': binary or '',
            'how': where['how'], 'where': where['where'],
            'suggestion': None if available else {
                'knob': 'NGSPICE_BIN env var',
                'how': 'build ngspice --with-x=no into ~/tools/'
                       'ngspice (no sudo needed) or point '
                       'NGSPICE_BIN at an existing binary; or let the board engines serve it - %s' % where['why']}}


def render_led_grid_netlist(device, pixels, vdd=3.3, pins=16):
    """One branch per pin: Vpin -> device subckt -> LED -> gnd."""
    card = render_card(device)
    if card is None:
        return None
    sub = subckt_name(device)
    lines = [f'* Polari fpga-pin-led grid test — {device.name}, '
             f'pixels=0x{pixels:04X}, vdd={vdd}',
             card, LED_MODEL]
    for pin in range(pins):
        lit = (pixels >> pin) & 1
        volts = vdd if lit else 0.0
        lines += [
            f'Vpin{pin} pin{pin} 0 DC {volts}',
            f'X{pin} pin{pin} mid{pin} {sub}',
            f'D{pin} mid{pin} 0 polari_led',
        ]
    lines += ['.control', 'op']
    # One print per line: multi-variable print emits a table the
    # name=value parser can't read.
    lines += [f'print i(vpin{pin})' for pin in range(pins)]
    lines += ['quit', '.endc', '.end', '']
    return '\n'.join(lines)


def _parse_currents(stdout, pins):
    """ngspice op output: lines like 'i(vpin3) = -5.23e-03' (source
    convention: current INTO the branch is negative at the source)."""
    currents = {}
    for match in re.finditer(
            r'i\(vpin(\d+)\)\s*=\s*([-+0-9.eE]+)', stdout):
        currents[int(match.group(1))] = -float(match.group(2))
    return [currents.get(pin, 0.0) for pin in range(pins)]


def render_switch_netlist(nfet_switch, pfet, nfet, resistor,
                          pin_v, vdd=3.3):
    """The proof-of-concept micro-circuit — two DIGITAL SEGMENTS
    from material-derived CNT FETs:
      segment 1: complementary inverter (p-CNT pull-up, n-CNT
                 pull-down), input = the FPGA pin;
      segment 2: n-CNT low-side switch, gate = the inverter output,
                 load = the LED + the CNT sol-gel resistor.
    LED truth table: pin LOW -> inverter HIGH -> switch ON -> lit."""
    from electrodevice.custom.device_derive import render_card
    cards = []
    for dev in (nfet_switch, pfet, nfet, resistor):
        card = render_card(dev)
        if card is None:
            return None
        if card not in cards:
            cards.append(card)
    sw, pf, nf, res = (subckt_name(d) for d in
                       (nfet_switch, pfet, nfet, resistor))
    return '\n'.join(
        [f'* Polari cnt-inverter-led-switch — pin={pin_v} V'] + cards
        + [LED_MODEL,
           f'Vdd vdd 0 DC {vdd}',
           f'Vpin pin 0 DC {pin_v}',
           '* segment 1: complementary CNT inverter '
           '(subckt ports: d g s)',
           f'Xpu inv pin vdd {pf}',
           f'Xpd inv pin 0 {nf}',
           '* segment 2: low-side switch driving the LED branch',
           f'Xr vdd anode {res}',
           'Dled anode drain polari_led',
           f'Xsw drain inv 0 {sw}',
           '.control', 'op',
           'print i(vdd)', 'print v(inv)', 'print v(drain)',
           'quit', '.endc', '.end', ''])


def run_led_switch(manager, nfet_switch, pfet, nfet, resistor,
                   vdd=3.3, result_factory=None):
    """Both logic states -> the truth table + honest verdict."""
    if not ngspice_available():
        return {'ok': False,
                'error': 'ngspice not available on this node',
                'capability': capability()}
    states = {}
    for label, pin_v in (('pin-low', 0.0), ('pin-high', vdd)):
        netlist = render_switch_netlist(nfet_switch, pfet, nfet,
                                        resistor, pin_v, vdd)
        if netlist is None:
            return {'ok': False,
                    'error': 'a device in the circuit has never '
                             'been derived'}
        proc = run_deck(netlist, 'sw.cir', timeout=120)
        supply = re.search(r'i\(vdd\)\s*=\s*([-+0-9.eE]+)',
                           proc.stdout)
        inv = re.search(r'v\(inv\)\s*=\s*([-+0-9.eE]+)',
                        proc.stdout)
        states[label] = {
            'ledCurrent_mA': round(-float(supply.group(1)) * 1e3, 4)
            if supply else None,
            'inverterOut_V': round(float(inv.group(1)), 3)
            if inv else None,
        }
    on = states['pin-low']['ledCurrent_mA'] or 0.0
    off = states['pin-high']['ledCurrent_mA'] or 0.0
    works = (LED_MIN_A * 1e3 <= on <= LED_MAX_A * 1e3
             and abs(off) < 0.01)
    verdict = 'switch-works' if works else 'switch-broken'
    outputs = {'truthTable': states,
               'onOffCurrentRatio':
                   round(on / off, 1) if off else 'inf',
               'logic': 'LED = NOT(pin) — one inverting segment '
                        'before the switch'}
    if result_factory is None:
        from electrodevice.device_basis import CircuitRunResult
        result_factory = CircuitRunResult
    stamp = datetime.now(timezone.utc).isoformat()
    row = result_factory(
        name=f'{nfet_switch.name}-swrun-'
             f'{stamp[11:19].replace(":", "")}',
        device_name=nfet_switch.name,
        circuit='cnt-inverter-led-switch',
        inputs_json=json.dumps({'vdd': vdd,
                                'devices': [nfet_switch.name,
                                            pfet.name, nfet.name,
                                            resistor.name]}),
        outputs_json=json.dumps(outputs), verdict=verdict,
        engine=f'ngspice ({os.path.basename(proc.where) if proc.how == "local-binary" else proc.how + " " + proc.where})',
        ran_at=stamp, notes='', manager=manager)
    try:
        db = getattr(manager, 'db', None)
        if db is not None:
            db.saveInstanceInDB(row)
    except Exception:
        pass
    return {'ok': True, 'verdict': verdict, 'outputs': outputs,
            'resultRow': row.name}


def run_led_grid(manager, device, pixels, vdd=3.3,
                 result_factory=None):
    if not ngspice_available():
        return {'ok': False,
                'error': 'ngspice not available on this node',
                'capability': capability()}
    netlist = render_led_grid_netlist(device, pixels, vdd)
    if netlist is None:
        return {'ok': False,
                'error': f'device "{device.name}" has never been '
                         'derived — POST {"action": "derive"} first'}
    proc = run_deck(netlist, 'grid.cir', timeout=120)
    currents = _parse_currents(proc.stdout, 16)
    lit = [(pixels >> pin) & 1 for pin in range(16)]
    per_pin = []
    ok_count = 0
    for pin in range(16):
        amps = currents[pin]
        if lit[pin]:
            in_range = LED_MIN_A <= amps <= LED_MAX_A
            ok_count += in_range
            per_pin.append({'pin': pin, 'lit': True,
                            'current_mA': round(amps * 1e3, 4),
                            'inRange': in_range})
        else:
            per_pin.append({'pin': pin, 'lit': False,
                            'current_mA': round(amps * 1e3, 6)})
    lit_count = sum(lit)
    verdict = ('no-pixels-lit' if lit_count == 0 else
               'all-leds-in-range' if ok_count == lit_count else
               'current-out-of-range')
    suggestion = None
    if verdict == 'current-out-of-range' and lit_count:
        sample = next(p for p in per_pin if p['lit'])
        direction = ('raise' if sample['current_mA'] < LED_MIN_A * 1e3
                     else 'lower')
        suggestion = {
            'knob': f'/api/electrodevice/devices/{device.name} '
                    'geometry (length_m / cross_section_m2) or the '
                    'sim model volumeFraction',
            'why': f'lit-pin current {sample["current_mA"]} mA is '
                   f'outside {LED_MIN_A * 1e3:.0f}-'
                   f'{LED_MAX_A * 1e3:.0f} mA',
            'how': f'{direction} conductance: adjust geometry and '
                   'POST {"action": "derive"} again',
        }
    outputs = {'perPin': per_pin, 'litCount': lit_count,
               'inRangeCount': ok_count,
               'totalCurrent_mA': round(sum(
                   c for c, l in zip(currents, lit) if l) * 1e3, 3)}
    if result_factory is None:
        from electrodevice.device_basis import CircuitRunResult
        result_factory = CircuitRunResult
    stamp = datetime.now(timezone.utc).isoformat()
    row = result_factory(
        name=f'{device.name}-run-{stamp[11:19].replace(":", "")}',
        device_name=device.name, circuit='fpga-pin-led',
        inputs_json=json.dumps({'pixels': pixels, 'vdd': vdd,
                                'resistance_ohm':
                                    device.resistance_ohm}),
        outputs_json=json.dumps(outputs), verdict=verdict,
        engine=f'ngspice ({os.path.basename(proc.where) if proc.how == "local-binary" else proc.how + " " + proc.where})',
        ran_at=stamp, notes='', manager=manager)
    try:
        db = getattr(manager, 'db', None)
        if db is not None:
            db.saveInstanceInDB(row)
    except Exception:
        pass
    report = {'ok': True, 'device': device.name, 'verdict': verdict,
              'outputs': outputs, 'resultRow': row.name}
    if suggestion:
        report['suggestion'] = suggestion
    return report
