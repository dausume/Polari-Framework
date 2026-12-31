"""
@module controlspace.custom.control_state

cs-1 (CONTROL_SPACE_PLAN): an agent's CONTROL INPUT IS A STATE OBJECT (Dustin 2026-12-24: "their control inputs should
be state-objects that go directly to firmware and be formatted like all other objects we format to go to firmware").

ControlLoopState follows the standing firmware pattern (board.LightStateV2): ONE class, the same object down and up.
  DOWN (command)    what the agent or a person sets: the setpoint, enable, and a command number
  UP (telemetry)    what the loop reports: measurement, output, error, saturation, and which command it last
                    answered and how
A command counts as done only when a report names its number from the same board start it was sent into
(`boot_session`); a restart in between means "not known, send again", never "done".

FIELDS is the field map (name, type, direction) the wire contract is generated from: snake_case attribute names,
`name` the Push match key, as grpcbridge's proto_gen / c_twin expect. The row class, its GrpcExposure and its pinned
contract are cs-2 (they register with the server); the SEMANTICS are fixed here, as a reference both the firmware
build and the twin are tested against:

  apply_command(state, limits)   what a board does with a command it receives
  loop_tick(state, controller, measurement, ...)   one control period on the board

Gains are NOT in the state object: they belong to the ControlDesign the firmware was built from (`design` and
`design_rev` say which), so a command cannot silently retune a loop.

Pure: dicts in, dicts out.
"""
import math

RESULTS = ('applied', 'rejected-invalid', 'rejected-busy')     # LightStateV2's vocabulary
STATUS = ('idle', 'active', 'saturated', 'fault')
COMMAND_ID_MAX = 65535
#: string fields carried as one byte on the wire (the standing EnumMapping idea; 0 = none of these)
ENUMS = {'status': list(STATUS), 'last_command_result': list(RESULTS)}

#: (field, type, direction, meaning). direction: key | command | telemetry | both
FIELDS = (
    ('name', 'str', 'key', 'the Push match key: the loop\'s name on its board'),
    ('seq', 'int', 'telemetry', 'wire frame counter'),
    ('boot_session', 'int', 'telemetry', 'picked anew at every board start'),
    ('design', 'str', 'telemetry', 'the ControlDesign the firmware was built from'),
    ('design_rev', 'int', 'telemetry', 'that design\'s revision'),
    ('enable', 'bool', 'both', 'the loop drives its actuator; set to command, reported back'),
    ('setpoint', 'float', 'both', 'the commanded value, in the setpoint node\'s unit; set to command, reported back'),
    ('command_id', 'int', 'command', 'DOWN only: the number of the command being sent (1..65535, 0 = none)'),
    ('measurement', 'float', 'telemetry', 'the value the loop measured this period'),
    ('output', 'float', 'telemetry', 'what the loop sent to its actuator this period'),
    ('error', 'float', 'telemetry', 'setpoint - measurement, as the loop computed it'),
    ('saturated', 'bool', 'telemetry', 'the output is at a limit'),
    ('last_command_id', 'int', 'telemetry', 'the number of the last command answered (0 = none since start)'),
    ('last_command_result', 'str', 'telemetry', 'applied | rejected-invalid | rejected-busy'),
    ('status', 'str', 'telemetry', 'idle | active | saturated | fault'),
)
FIELD_NAMES = tuple(f[0] for f in FIELDS)
COMMAND_FIELDS = tuple(f[0] for f in FIELDS if f[2] in ('command', 'both'))


def field_snapshot():
    """FIELDS as the field snapshot the framework's own contract rules read (grpcbridge proto_gen.merge_field_map):
    the wire contract is GENERATED from the Polari class by the standing automation, never written by hand here."""
    kind = {'str': dict(dominantType='str', dominantAffinity='TEXT'), 'int': dict(dominantType='int', dominantAffinity='INTEGER'),
            'float': dict(dominantType='float', dominantAffinity='REAL'), 'bool': dict(dominantType='bool', dominantAffinity='TEXT')}
    return {f[0]: dict(kind[f[1]]) for f in FIELDS}


def new_state(name, design, design_rev, boot_session):
    """A board's loop at start: disabled, nothing answered."""
    return dict(name=name, seq=0, boot_session=boot_session, design=design, design_rev=design_rev, enable=False,
                setpoint=0.0, command_id=0, measurement=0.0, output=0.0, error=0.0, saturated=False,
                last_command_id=0, last_command_result='', status='idle')


def command(name, command_id, setpoint=None, enable=None):
    """What an agent sends: ONLY command fields (the wire's presence mask carries which are set). A field left None
    is not sent and so not changed."""
    c = dict(name=name, command_id=command_id)
    if setpoint is not None:
        c['setpoint'] = setpoint
    if enable is not None:
        c['enable'] = enable
    return c


def apply_command(state, cmd, limits=None, busy=False):
    """What the board does with a command (the reference). limits: (lo, hi) of the design's setpoint node, or None.
    -> the state, with last_command_id / last_command_result set. Refusals change nothing else:
      rejected-invalid  no command number, a field that is not a command field, a setpoint that is not finite or is
                        outside the limits, nothing to change
      rejected-busy     the board cannot take it now (in a fault)
    A repeat of the last answered number is answered the same way again and NOT applied twice."""
    if cmd.get('name') != state['name']:
        return state                                       # not for this loop: no answer at all
    cid = cmd.get('command_id', 0)
    if not isinstance(cid, int) or not 1 <= cid <= COMMAND_ID_MAX:
        return dict(state, last_command_result='rejected-invalid')
    if cid == state['last_command_id']:
        return state                                       # a resend: already answered
    extra = [k for k in cmd if k not in COMMAND_FIELDS and k != 'name']
    sp = cmd.get('setpoint')
    bad = bool(extra) or ('setpoint' not in cmd and 'enable' not in cmd)
    if sp is not None:
        bad = bad or not isinstance(sp, (int, float)) or isinstance(sp, bool) or not math.isfinite(sp) or (
            limits is not None and ((limits[0] is not None and sp < limits[0])
                                    or (limits[1] is not None and sp > limits[1])))
    if 'enable' in cmd and not isinstance(cmd['enable'], bool):
        bad = True
    if bad:
        return dict(state, last_command_id=cid, last_command_result='rejected-invalid')
    if busy or state['status'] == 'fault':
        return dict(state, last_command_id=cid, last_command_result='rejected-busy')
    out = dict(state, last_command_id=cid, last_command_result='applied')
    if sp is not None:
        out['setpoint'] = float(sp)
    if 'enable' in cmd:
        out['enable'] = cmd['enable']
    return out


def loop_tick(state, controller, measurement, setpoint_node, measurement_node, actuator, extra=None):
    """One control period on the board: read, step the design, report. A disabled loop outputs 0 and keeps its
    controller reset (no integral builds up while it is off). A measurement that is missing or not finite puts the
    loop in fault with output 0: it never runs on a guessed value. -> (state, output)."""
    st = dict(state, seq=state['seq'] + 1)
    if measurement is None or not math.isfinite(measurement):
        controller.reset()
        return dict(st, output=0.0, saturated=False, status='fault', enable=False), 0.0
    st['measurement'] = float(measurement)
    if not st['enable']:
        controller.reset()
        return dict(st, output=0.0, error=st['setpoint'] - measurement, saturated=False,
                    status='fault' if state['status'] == 'fault' else 'idle'), 0.0
    ins = {setpoint_node: st['setpoint'], measurement_node: measurement}
    ins.update(extra or {})
    u = controller.step(ins)[actuator]
    sat = any(t['saturated'] for t in controller.telemetry().values())
    return dict(st, output=u, error=st['setpoint'] - measurement, saturated=sat,
                status='saturated' if sat else 'active'), u


def next_command_id(report):
    """The number a host sends NEXT, read off a report: one past the last number the board answered (1 after 65535).
    A host that has just started (again) must take its first number from here and not begin at 1: the board answers a
    repeat of its last number the same way again and does NOT apply it, so a new host's command 1 after an old host's
    command 1 would be dropped and still read as confirmed (boot_session is the BOARD's start, not the host's)."""
    last = report['last_command_id']
    if isinstance(last, bool) or not isinstance(last, int) or not 0 <= last <= COMMAND_ID_MAX:
        raise ValueError('next_command_id: the report\'s last_command_id is %r' % (last,))
    return last % COMMAND_ID_MAX + 1


def confirmed(report, command_id, boot_session_sent_into):
    """Did this report confirm that command? True only if it names the number, says applied, and comes from the
    same board start the command was sent into. None = not known (another start: send again)."""
    if report['boot_session'] != boot_session_sent_into:
        return None
    if report['last_command_id'] != command_id:
        return False
    return report['last_command_result'] == 'applied'


def setpoint_limits(design):
    """(lo, hi) of a design's single setpoint node, None where not given."""
    sps = [s for s in design['specs'].values() if s['kind'] == 'setpoint']
    if len(sps) != 1:
        raise ValueError('a loop state carries one setpoint; this design has %d setpoint nodes' % len(sps))
    return sps[0]['params'].get('lo'), sps[0]['params'].get('hi')
