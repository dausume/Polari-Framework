"""
@module maker_kits.custom.shared_features

The list of things that can be configured to work for people AND robots, with how and why (Dustin 2026-12-30), and the ones that do not. Handles are not
judged by hand here: their standing comes out of maker_kits.custom.handles each time.

  FEATURES                 the rows of KitSharedFeature        allowed(kind)     the names that may be used, best shown first
  refuse_unless_shared(name)   raises for anything not on the list or marked 'do not use' (a round knob)
"""
import json

from maker_kits.custom import handles as H

STANDINGS = ('use', 'use, robots open', 'do not use')
#: the pull that starts a printed drawer full of steel (shelving.custom.printed_unit, friction 0.12): 2.4 N; the last of its way takes 13.8 N
START_N = 2.4


def _row(name, label, kind, configured_by, options, people, robots, standing, evidence, limits='', arms=None, notes=''):
    return dict(name=name, label=label, kind=kind, configured_by=configured_by, options_json=json.dumps(options), people_how=people[0], people_why=people[1], robots_how=robots[0],
                robots_why=robots[1], robots_json=json.dumps(arms or {}, sort_keys=True), limits=limits, standing=standing, tried='', evidence=evidence, is_prior=True,
                provenance_id='kit-shared-1', notes=notes)


_HANDLE_WORDS = {
    'thick bar pull': (('two or more fingers hook behind the bar and pull', 'nothing is pinched or twisted: 32 mm behind it and 65 mm along it take two fingers'),
                       ('a jaw closes on the 20 mm bar, or a finger hooks behind it', '20 mm lies inside every jaw opening the makers state; the bar\'s shape carries the pull, not the squeeze')),
    'bar pull': (('as the thick bar', 'the same room for fingers'), ('a finger hooks behind it, or a jaw that closes to 12 mm', 'too thin for a jaw that stops at 20 mm (OpenManipulator-X)')),
    'hook slot in the front': (('fingers reach into the slot and pull', 'nothing to pinch, nothing stands out to catch on'),
                               ('one jaw finger goes into the slot and pulls', 'no squeeze needed: a finger up to 32 mm thick goes in and the edge carries the pull')),
    'round knob': (('pinched between finger and thumb', 'it must be pinched, which accessible use rules out'), ('a jaw closes on a ball', 'flat jaws touch a ball at two points')),
    'knob with two flats': (('pinched between finger and thumb', 'it must be pinched, which accessible use rules out'), ('a jaw closes on the flats', 'better held than a ball')),
    'flat tab': (('pinched', 'too little room behind it for fingers, and pinching is ruled out'), ('a jaw closes on it', 'held by squeeze alone')),
}


def _handles():
    out = []
    for h in H.PROPOSED:
        r, w = H.who(h, START_N), _HANDLE_WORDS[h['name']]
        good = r['people']['verdict'] == 'yes' and r['accessible']
        out.append(_row('shared-handle-' + h['name'].replace(' ', '-'), h['name'][0].upper() + h['name'][1:], 'handle', 'maker_kits.custom.handles.handle(...)',
                        ['size', 'place on the front'], w[0], w[1], ('use' if r['sure'] else 'use, robots open') if good else 'do not use',
                        'MIL-STD-1472F; 2010 ADA 309.4 ("shall not require tight grasping, pinching, or twisting of the wrist"); arms: kit_handlers',
                        limits='the last of the way of a drawer full of steel takes 13.8 N: more than the one arm whose pull is stated (SO-101, 3 N)',
                        arms={n: g['verdict'] for n, g in r['robots'].items()}, notes='Dustin 2026-12-30: no knobs.' if 'knob' in h['name'] else ''))
    return out


FEATURES = _handles() + [
    _row('shared-label', 'Printed text with a check character', 'label', 'mathshapes.custom.surface_relief (text, depth, surface); assembly_orchestrator.custom.ao_kit.label',
         ['text', 'raised or sunk', 'depth', 'letter height', 'picture beside it', 'second colour on faces that lie up'],
         ('reads the name and sees the picture', 'plain words, and can be felt'), ('a camera reads the code', 'its last character shows any single misread character; no I or O to confuse'),
         'use, robots open', 'ISO/IEC 7064 MOD 37,36', limits='no camera has read a printed one yet: letter height, light and colour are open'),
    _row('shared-stop', 'Drawer stop', 'drawer', 'shelving.custom.printed_unit: stop = fixed | none', ['fixed', 'none'],
         ('pulls until it stops', 'a full drawer cannot fall on hands or feet'), ('pulls until the way or the force says stop', 'the end of the way is the same every time, so a pull needs no aim there'),
         'use, robots open', 'solids checked in FreeCAD; not printed', limits='what a hard pull or a jerk does to the stop is not worked out; with a fixed stop the drawer comes out only from behind'),
    _row('shared-screw', 'Hexagon-socket screw with one flat', 'fastening', 'shelving.custom.printed_screw: size, length', ['M6', 'M8', 'M10', 'M12', 'M16'],
         ('a hexagon key', 'a common tool; needs little force: 0.15 N m for the M6'), ('a powered driver with the same hexagon bit and a clutch', 'the hexagon drives without being pushed hard, and the clutch keeps to the torque'),
         'use, robots open', 'econ, planning figures, 2026-12-30', limits='torque limit 0.20 N m on the M6: a person can pass it easily by hand'),
    _row('shared-kit-dock', 'One marked place a kit is loaded into', 'place', 'assembly_orchestrator.custom.ao_kit: slots, dock', ['places', 'what belongs in each', 'how it is counted'],
         ('sets the kit where it is marked, until it latches', 'one place, one way round'), ('checks seat, latch, labels and counts before it starts', 'everything is where the program looks for it'),
         'use, robots open', 'ao_kit selftest', limits='the dock itself is not designed'),
    _row('shared-doorway', 'Doorway in the cell', 'reach', 'assembly_orchestrator.custom.ao_gantries.doorway: width, height, place', ['width', 'height', 'side'],
         ('reaches in through a 600 x 400 mm opening', 'larger than the least for both arms (500 x 125 mm)'), ('park beside it, locked and still, before it may open', 'their parking places are part of the layout'),
         'use, robots open', 'MIL-STD-1472F Figure 39; 2010 ADA 308.2', limits='sizes to start from; no cell is built'),
]


def allowed(kind=None):
    rank = {s: i for i, s in enumerate(STANDINGS)}
    return [f['name'] for f in sorted(FEATURES, key=lambda f: rank[f['standing']]) if f['standing'] != 'do not use' and kind in (None, f['kind'])]


def refuse_unless_shared(name):
    f = next((f for f in FEATURES if f['name'] == name), None)
    if f is None:
        raise ValueError("'%s' is not on the list of what works for people and robots: judge it and add it first" % name)
    if f['standing'] == 'do not use':
        raise ValueError("'%s' is not used: people: %s; robots: %s. Use %s" % (f['label'], f['people_why'], f['robots_why'], ' or '.join(allowed(f['kind'])) or 'nothing yet'))
    return f
