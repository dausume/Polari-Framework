"""@module mech_faults.objects.faults._shared - the words the mech_faults rows share (arc mfd)."""
import json

PROV = 'mfd-1'
#: what a rule is evaluated on: the network's source drivetrain, its latest simulated move, a network element of the
#: rule's kind, one fitted guard, or one guarded load path
SUBJECT_KINDS = ('drivetrain', 'network-sim', 'network-element', 'guard', 'load-path', 'press-design',
                 'thermal-schematic')
#: a candidate's status at the STATED duty: occurs (the condition is met), near (inside the design margin but not yet
#: met), clear (beyond the margin), unknown (not evaluable: the gaps say why; never a pass)
STATUSES = ('occurs', 'near', 'clear', 'unknown')
STATUS_RANK = {s: i for i, s in enumerate(STATUSES[:2] + ('unknown', 'clear'))}
#: consequence class, worst first (D-mfd-3: ranked by margin + consequence, never a guessed score)
CONSEQUENCES = ('injury', 'damage-machine', 'damage-work', 'stops-machine', 'degrades', 'nuisance')
CONSEQUENCE_RANK = {c: i for i, c in enumerate(CONSEQUENCES)}
#: what a revision (mfd-3) may do to remove a fault
REVISION_KINDS = ('change-ratio', 'swap-motor', 'swap-part', 'reduce-duty', 'add-brake', 'add-counterweight',
                  'self-locking-drive', 'add-guard', 'add-damper', 'stiffen-member', 'add-support', 'shorten-span',
                  'change-material', 'state-missing-value', 'add-heater', 'add-cooling', 'change-clearance')
#: sensing channels a rule's fault can be seen on (mfd-2 turns them into suggested detection)
SENSING = ('encoder', 'current-sense', 'load-cell', 'pressure-sensor', 'temperature', 'limit-switch', 'accelerometer',
           'home-check', 'stroke-sensor', 'guard-channel')


def loads(text, default):
    if isinstance(text, (list, dict)):
        return text
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default
