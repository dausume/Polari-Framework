"""
@module motors.clock_build_data

Arc cjg (Dustin 2026-12-22): "make the full assemblies for both the lavet and solenoid clocks with all needed jigs and
fixtures while also accounting for feasibility for both individual humans and microfactories assembling them manually,
and how long they would last using the 3.5 volt batteries directly"; the drive is discrete logic with no
microcontroller (motors.clock_power_data).

What is here, as data the build analysis (motors.custom.clock_build) turns into rows:
  TRAINS        the printable gear trains (module 1.0, FDM) for the Lavet movement and the shared 12:1 motion work,
                as GearTrainDefinition / GearDefinition / GearMeshDefinition / ShaftNodeDefinition rows. The M0 train
                (module 0.3, a 180 mm 600-tooth wheel) is not hand-buildable, so a new one is stated.
  BUILDS        per clock: the parts (made or bought, with the route and the machine each needs), the jigs and
                fixtures (each a JigStrategy row with a hand route AND a machine route, D-plw-12, and a mount), the
                assembly tree and its ordered steps (every jig gets one fit step before and one remove step after the
                step it aligns, nut-jig-rule), and what each step needs of the person doing it.
  ACTORS        the two ways a clock gets built by hand: one person at home, and a microfactory (an assembly bench
                with shared machines). Each process names the machine; whether an actor has it is a stated knob, not
                a finding.

No step time is cited anywhere in the repo, so times are not invented: a step states what it needs (hands, fixture,
skill, machine) and a time only where it derives from a stated rate (the winder's turns per crank).

@consumers motors.custom.clock_build, motors.stepper_seed (seed pairs), motors.clock_build_selftest
"""
import json

from gears.clock_build_gear_seed import (  # noqa: F401  the trains live with the gears module
    FACE, LT, M, MODULE_BASIS, MW, PROV, SEED_GEARS, SEED_MESHES, SEED_SHAFTS, SEED_TRAINS, SHIFTS)


# ---- the chosen motors ---------------------------------------------------------------------------------------------
#: campaign picks (exp:lavet-clock-3v5 lav-3 run 2026-12-22): the AWG 40 coil (the sturdiest wire of the three, the
#: hand-winding choice), 3164 turns, fired-ferrite stator, bought sintered rotor; pulse 15.625 ms on the drive's Q10
#: (7.8125 ms on Q9 is a jumper once the rotor-dynamics review validates it)
LAVET_PICK = dict(name='clock-lavet-3v5-h2', campaign='exp:lavet-clock-3v5', key_15ms='9b573b69cc',
                  key_7ms='bc410acf87',
                  design=dict(wire_awg=40, coil_traverse_mm=12.0, coil_build_mm=3.0, gap_asym_mm=0.2,
                              pulse_ms=15.625, stator_material='opt-fired-ferrite-ceramic',
                              rotor_material='opt-sintered-hexaferrite', driver='drv:lavet-hc-hbridge'),
                  why='the AWG 40 (0.08 mm) coil of the 21 designs that step at all 8 corners on the cited cell: the '
                      'sturdiest wire to wind by hand, load margin 2.85x; AWG 42 lasts about twice as long and is '
                      'kept as the variant pick (16ed70b0c3)')
LAVET_VARIANT = dict(name='clock-lavet-3v5-h3', key='16ed70b0c3',
                     design=dict(wire_awg=42, coil_traverse_mm=12.0, coil_build_mm=3.0, gap_asym_mm=0.2,
                                 pulse_ms=7.8125, stator_material='opt-fired-ferrite-ceramic',
                                 rotor_material='opt-sintered-hexaferrite', driver='drv:lavet-hc-hbridge'),
                     why='the longest-lived design of the run (4422 turns of 0.063 mm wire, 7.8 ms pulse): finer wire, '
                         'harder by hand')

# ---- actors ---------------------------------------------------------------------------------------------------------
#: who builds it by hand; `has` = which machine classes the actor is stated to have (a knob per actor, the worksites
#: module holds real ones). A machine an actor lacks makes that process a route step (buy the part, or use a shared
#: machine), never a silent pass.
ACTORS = {
    'person': dict(display='One person at home', hands=2,
                   has=['fdm-printer', 'soldering-iron', 'hand-tools', 'hand-drill', 'bench-vice', 'multimeter'],
                   basis='knob: a maker with a desktop FDM printer, a soldering iron and hand tools (the maker-kit '
                         'destination \'maker\'); a kiln is NOT assumed'),
    'microfactory': dict(display='An assembly microfactory (shared bench, manual assembly)', hands=2,
                         has=['fdm-printer', 'soldering-iron', 'hand-tools', 'hand-drill', 'bench-vice', 'multimeter',
                              'kiln-cone-10', 'drill-press', 'arbor-press', 'coil-winder-motor', 'oscilloscope'],
                         basis='knob: the maker-kit destination \'assembly-microfactory\' with a kiln, a drill press, '
                               'an arbor press and a motor winder; people still assemble by hand'),
}

MACHINES = {
    'fdm-printer': 'desktop FDM printer (PLA), 0.4 mm nozzle, 0.2 mm layers',
    'kiln-cone-10': 'ceramic kiln to cone 8-10 (the M0b stator firing, product_routes_seed build_requirements)',
    'soldering-iron': 'temperature-controlled soldering iron (through-hole)',
    'hand-tools': 'flush cutters, tweezers, small screwdrivers, a file, a pin vice',
    'hand-drill': 'hand drill or pin vice with 1.5 / 3 mm bits',
    'drill-press': 'bench drill press',
    'bench-vice': 'bench vice (also the hand press for the press fixture)',
    'arbor-press': 'small arbor press',
    'coil-winder-motor': 'motor-driven coil winder with a turn counter',
    'multimeter': 'multimeter (coil resistance, continuity, cell voltage)',
    'oscilloscope': 'oscilloscope (pulse length and polarity check)',
}

# ---- parts ------------------------------------------------------------------------------------------------------------
#: a part: how it is MADE (process + machine) or BOUGHT (commercial-order, with the open-alternative note), qty, the
#: shape it is drawn from (a gear row, or a primitive the analysis generates), and what proves it


def _made(name, display, process, machine, material, qty=1, shape=None, note='', life=None):
    return dict(name=name, display=display, route='made', process=process, machine=machine, material=material,
                qty=qty, shape=shape or {}, note=note, life=life or {})


def _bought(name, display, what, qty=1, note='', item=''):
    return dict(name=name, display=display, route='bought', process='buy', machine='', material=what, qty=qty,
                shape={}, note=note, item=item, life={})


_GEARS_L = [g['name'] for g in SEED_GEARS if g['train_ref'] == LT]
_GEARS_M = [g['name'] for g in SEED_GEARS if g['train_ref'] == MW]

_COMMON_PARTS = [
    _made('back-plate', 'Back plate (arbor holes from the solved centre distances)', 'fdm-print', 'fdm-printer',
          'pla', shape={'kind': 'plate', 'thickness_mm': 4.0}),
    _made('front-plate', 'Front plate (same holes; carries the motion stud)', 'fdm-print', 'fdm-printer', 'pla',
          shape={'kind': 'plate', 'thickness_mm': 4.0}),
    _made('pillar', 'Pillar (plate spacer, M3 through)', 'fdm-print', 'fdm-printer', 'pla', qty=4,
          shape={'kind': 'pillar', 'length_mm': 14.0, 'od_mm': 7.0}),
    _bought('pillar-screw', 'M3 screw, 25 mm (pillar through-bolt)', 'steel M3 screw (catalogue)', qty=4),
    _bought('pillar-nut', 'M3 nut', 'steel M3 nut (catalogue)', qty=4),
    _made('dial', 'Dial (minute ring; seconds subdial on the Lavet)', 'fdm-print', 'fdm-printer', 'pla',
          shape={'kind': 'dial', 'thickness_mm': 1.6}),
    _made('minute-hand', 'Minute hand (70 mm)', 'fdm-print', 'fdm-printer', 'pla',
          shape={'kind': 'hand', 'length_mm': 70.0, 'tail_mm': 10.0, 'width_mm': 3.0, 'thickness_mm': 1.0}),
    _made('hour-hand', 'Hour hand (45 mm)', 'fdm-print', 'fdm-printer', 'pla',
          shape={'kind': 'hand', 'length_mm': 45.0, 'tail_mm': 8.0, 'width_mm': 4.0, 'thickness_mm': 1.0}),
    _bought('motion-stud', 'Motion-wheel stud (1.5 mm steel pin pressed in the front plate)',
            '1.5 mm silver-steel rod, cut', qty=1),
    _bought('cell', 'AA lithium thionyl chloride cell (cell:er14505-bobbin)', 'ClockCellDefinition '
            'cell:er14505-bobbin', note='primary cell: no open alternative (source licence rule, D-mbl-7 class)'),
    _bought('cell-holder', 'AA cell holder with leads', 'commodity holder'),
    _bought('perfboard', 'Perfboard, 0.1 in pitch, about 50 x 70 mm', 'commodity board'),
    _bought('hookup-wire', 'Hook-up wire', 'commodity wire'),
]

LAVET_PARTS = _COMMON_PARTS + [
    _made('spool', 'Coil spool (PLA, square bore on the stator core, 12 mm traverse, 3 mm build)', 'fdm-print',
          'fdm-printer', 'pla', shape={'kind': 'spool'}),
    _bought('magnet-wire', 'Magnet wire AWG 40 (0.08 mm), length from the build analysis (about 100 m)', 'enamelled copper AWG 40',
            note='length = turns x mean turn; the build analysis states it'),
    _made('stator', 'Stator plate, fired ferrite ceramic (M0 v2 geometry, 0.2 mm notch side)', 'cast-and-fire',
          'kiln-cone-10', 'opt-fired-ferrite-ceramic',
          note='the M0b product stator route: cast in a printed mould, dried, kiln-fired (cone 8-10)',
          life={'part': 'lavet-v2-stator', 'years': 10.0}),
    _bought('rotor-magnet', 'Rotor magnet, sintered hexaferrite disc 6 x 2 mm, diametric',
            'opt-sintered-hexaferrite (commercial-order)', note='abundant Sr/Ba-Fe oxide; the local pressed + sintered '
            'SrFe12O19 route is the named experiment of local_route.PROMOTABLE',
            item='opt-sintered-hexaferrite'),
    _bought('arbor-rod', 'Arbors: 1.5 mm silver-steel rod, cut to 5 lengths', '1.5 mm silver-steel rod', qty=5),
    _made('seconds-hand', 'Seconds hand (30 mm, subdial)', 'fdm-print', 'fdm-printer', 'pla',
          shape={'kind': 'hand', 'length_mm': 30.0, 'tail_mm': 6.0, 'width_mm': 1.5, 'thickness_mm': 0.8}),
    _made('seconds-counterweight', 'Seconds-hand counterweight (on the tail)', 'fdm-print', 'fdm-printer', 'pla',
          shape={'kind': 'counterweight', 'for': 'seconds-hand', 'r_mm': 5.0}),
    _bought('rotor-adhesive', 'Two-part epoxy (rotor magnet and pinion to the arbor)', 'epoxy (the 832C TDS row)'),
] + [_made(g, next(x['display_name'] for x in SEED_GEARS if x['name'] == g), 'fdm-print', 'fdm-printer', 'pla',
           shape={'kind': 'gear', 'gear_ref': g}) for g in _GEARS_L + _GEARS_M]

# ---- jigs and fixtures --------------------------------------------------------------------------------------------
#: one JigStrategy row each (family jig-family:clock-build). hand / machine: the two routes (D-plw-12); mount: how it
#: holds to the bench (JigMountInterface); parts: what it is made of; checks: what proves it (named, some open)


def _jig(jid, stage, what, datums, hand, machine, mount, parts, checks, machine_class='', basis='own design (arc '
         'cjg)', time=None):
    return dict(id=jid, stage=stage, what=what, datums=datums, hand=hand, machine=machine, mount=mount, parts=parts,
                checks=checks, machine_class=machine_class, basis=basis, time=time or {})


JIG_WIND = _jig(
    'clock-coil-winding-arbor', 'place',
    'a square mandrel the spool bore slides on, a tail plate that locks it, a crank shaft with a 1:N printed gear '
    'counter (one counter tooth per turn), a felt tension pad and a guide eye on a traverse bar so each layer lies '
    'side by side; the lead start is clamped under a screw head on the tail plate',
    'the spool bore on the mandrel (square, so it cannot slip); the traverse bar parallel to the mandrel',
    'hand crank on the mandrel through the counter; the free hand guides the wire across the traverse',
    'the same mandrel in a motor winder (coil-winder-motor) at a set speed with its turn counter',
    'mount:clamp-edge', ['mandrel (PLA)', 'tail plate (PLA)', 'crank + counter gears (PLA)', 'felt pad (bought)',
                         'guide eye (PLA)'],
    ['the mandrel fits the spool bore (bore = core side + 2 x wall, from the campaign row)',
     'tension under the PLA tube limit (materialsScience.wire_mechanics: about 8 % of the maker maximum)',
     'turn count = the design turns (counter), resistance checked against R20 after winding'],
    machine_class='coil-winder-motor',
    time={'kind': 'derived-from-knob', 'turns_per_crank': 1, 'crank_rpm_hand': 60, 'winder_rpm_machine': 600,
          'basis': 'knob: about one crank turn per second by hand; 600 rpm a slow motor winder setting for 0.08 mm '
                   'wire; time = turns / rate (no cited winding rate)'})
JIG_MOULD = _jig(
    'clock-stator-cast-mould', 'place',
    'a two-part printed mould for the stator plate, its cavity enlarged by the fired shrinkage, with a pour gate; and '
    'a flat refractory setter the cast plate dries and fires on so it stays flat',
    'the mould halves on two printed dowels outside the cavity; the setter face',
    'mix, pour, vibrate by tapping, dry, demould, fire on the setter in a kiln',
    'the same in a microfactory kiln with a programmed firing schedule',
    'mount:clamp-edge', ['mould halves (PLA)', 'dowels (PLA)', 'kiln setter (bought refractory)'],
    ['GAP: no fired-shrinkage row for the ferrite ceramic, so the cavity enlargement is not derived',
     'GAP: the 0.2 mm notch side is a cast-and-fired feature; its fired tolerance is not stated',
     'the stator passes fatigue in fired ferrite (part life gate, SF 36.9 vs 4.0)'],
    machine_class='kiln-cone-10')
JIG_ROTOR = _jig(
    'clock-rotor-bond-fixture', 'fasten',
    'a printed V-block that holds the arbor vertical, a centring collar for the 6 mm magnet and a depth stop for the '
    'pinion, so magnet and pinion are bonded concentric at the stated heights while the epoxy cures',
    'the arbor in the V; the magnet outer diameter in the collar; the stop face',
    'place, bond with two-part epoxy, leave in the fixture for the cure',
    'the same fixture in a bench vice or an arbor press holding the stack while it cures',
    'mount:clamp-edge', ['V-block (PLA)', 'centring collar (PLA)', 'depth stop (PLA)'],
    ['the magnet is bonded, not pressed: sintered hexaferrite is brittle (failure_class brittle on the material row)',
     'concentric: the collar bore = the magnet OD + the FDM clearance band',
     'GAP: the cure time comes from the epoxy row; a fixture hold time is not otherwise stated'],
    machine_class='bench-vice')
JIG_GAP = _jig(
    'clock-gap-gauge', 'place',
    'feeler-gauge shim stock (0.8 mm for the base gap, 0.2 mm for the notch side) in a printed holder that presents '
    'both at the rotor bore, so the stator is screwed down on a gauged gap',
    'the rotor magnet surface and the stator pole faces',
    'slide the shims in, push the stator onto them, tighten its screws, slide the shims out',
    'the same (a placement by hand at a microfactory bench)',
    'mount:clamp-edge', ['shims 0.8 and 0.2 mm (bought feeler stock)', 'holder (PLA)'],
    ['the gauge is bought shim, not printed: a 0.2 mm printed feature is inside the FDM 0.15-0.20 mm band',
     'go / no-go: both shims slide out without moving the rotor'],
    machine_class='hand-tools')
JIG_PLATE = _jig(
    'clock-plate-drill-jig', 'place',
    'a printed corner fence the back and front plates are stacked in, with drill-guide bushings at every arbor centre '
    'and the motion stud, so both plates get the same holes in one pass (the arbors stand square to both plates)',
    'two plate edges against the fence corner (registered on outside edges, never through a fastening hole)',
    'drill each guide by hand drill or pin vice (1.5 mm arbors, 3.2 mm pillar holes)',
    'the same jig on a drill press table',
    'mount:clamp-edge', ['fence (PLA)', 'guide bushings (bought 1.5 mm ID brass tube, or printed)'],
    ['hole centres = the solved centre distances (the build analysis lays them out and checks every wheel clears '
     'every other arbor)', 'GAP: printed bushings wear; brass tube is the stated option'],
    machine_class='drill-press')
JIG_CRADLE = _jig(
    'clock-movement-cradle', 'support',
    'an assembly stand that holds the back plate level, pillars up, with a slot each wheel arbor drops into so the '
    'train can be stacked with both hands free, then the front plate lowered onto the pillars',
    'the back plate outer edge in the cradle rim',
    'lay arbors in by hand, lower the front plate, check every arbor turns free before the screws',
    'the same at a microfactory bench',
    'mount:clamp-edge', ['cradle (PLA)'],
    ['every arbor seats in both plates (end shake > 0)', 'the train turns free by hand before the motor goes on'])
JIG_HANDS = _jig(
    'clock-hand-setting-fixture', 'place',
    'a ring over the dial with a 12 o\'clock index, so the hour and minute hands are pressed on aligned together, '
    'and a pin that steadies the hand pipe while it is pressed',
    'the dial edge in the ring; the 12 index',
    'turn the train to the hour, press the hour hand, then the minute hand, at the index',
    'the same',
    'mount:clamp-edge', ['setting ring (PLA)'], ['hands point the same hour; friction fit holds'])
JIG_BOARD = _jig(
    'clock-board-holder', 'support',
    'a clamp-on stand that holds the perfboard at an angle, component side up, then flips it for soldering',
    'the board edges in two slots', 'solder by hand', 'the same at a microfactory soldering station',
    'mount:clamp-edge', ['stand (PLA)'], ['no microcontroller: the board is the drive row\'s parts list'])

LAVET_JIGS = [JIG_WIND, JIG_MOULD, JIG_ROTOR, JIG_GAP, JIG_PLATE, JIG_CRADLE, JIG_HANDS, JIG_BOARD]

# ---- the assembly: units and steps --------------------------------------------------------------------------------
#: a unit: (id, kind, parent, bodies, base). kind as the shelf / swa trees: base, unit, preload (a jig unit)
#: a step: (unit, kind, title, text, needs) with needs = {hands, fixture (jig id), machine, skill, process}

LAVET_UNITS = [
    ('clock', 'base', None, ['movement', 'dial', 'electronics'], 'movement'),
    ('movement', 'unit', 'clock', ['back-plate', 'front-plate', 'pillar'], 'back-plate'),
    ('coil', 'unit', 'stator-coil', ['spool', 'magnet-wire'], 'spool'),
    ('stator-coil', 'unit', 'movement', ['stator', 'coil'], 'stator'),
    ('rotor', 'unit', 'movement', ['arbor-rod', 'rotor-magnet', 'h1-rotor-pinion'], 'arbor-rod'),
    ('arbor-a', 'unit', 'movement', ['arbor-rod', 'h1-wheel-a', 'h1-pinion-a'], 'arbor-rod'),
    ('arbor-second', 'unit', 'movement', ['arbor-rod', 'h1-second-wheel', 'h1-second-pinion'], 'arbor-rod'),
    ('arbor-b', 'unit', 'movement', ['arbor-rod', 'h1-wheel-b', 'h1-pinion-b'], 'arbor-rod'),
    ('arbor-minute', 'unit', 'movement', ['arbor-rod', 'h1-minute-wheel'], 'arbor-rod'),
    ('motion-work', 'unit', 'clock', ['h1-cannon-pinion', 'h1-motion-wheel', 'h1-motion-pinion', 'h1-hour-wheel',
                                      'motion-stud'], 'front-plate'),
    ('dial-hands', 'unit', 'clock', ['dial', 'hour-hand', 'minute-hand', 'seconds-hand', 'seconds-counterweight'],
     'dial'),
    ('electronics', 'unit', 'clock', ['perfboard', 'cell-holder', 'hookup-wire'], 'perfboard'),
]


def _s(unit, kind, title, text, hands=1, fixture='', machine='hand-tools', skill='basic', process='assemble',
       optional=False):
    return dict(unit=unit, kind=kind, title=title, text=text, hands=hands, fixture=fixture, machine=machine,
                skill=skill, process=process, optional=optional)


PREPARE_STEPS = [
    _s('clock', 'prepare', 'Print the printed parts', 'Print the plates, pillars, spool, dial, hands, all gears and '
       'every printed jig (PLA, 0.2 mm layers)', machine='fdm-printer', process='fdm-print'),
    _s('clock', 'prepare', 'Cast and fire the stator', 'Cast the ferrite slurry in the stator mould, dry it on the '
       'setter, demould and fire to cone 8-10 on the setter', hands=2, fixture='clock-stator-cast-mould',
       machine='kiln-cone-10', skill='ceramic casting and kiln firing', process='cast-and-fire'),
    _s('clock', 'prepare', 'Cut the arbors', 'Cut five 1.5 mm silver-steel arbors to length; file the ends square',
       hands=2, machine='bench-vice', process='cut-and-file'),
    _s('clock', 'prepare', 'Drill the plates', 'Stack both plates in the drill jig and drill every arbor, stud and '
       'pillar hole through the guides', hands=2, fixture='clock-plate-drill-jig', machine='hand-drill',
       process='drill'),
]

LAVET_STEPS = PREPARE_STEPS + [
    _s('coil', 'jig-fit', 'Fit the spool on the winding arbor', 'Slide the spool onto the square mandrel, lock the '
       'tail plate, clamp the lead start under its screw', fixture='clock-coil-winding-arbor'),
    _s('coil', 'place', 'Wind the coil', 'Wind the design turns of AWG 40 side by side, layer on layer, under the felt '
       'pad, counting on the counter', hands=2, fixture='clock-coil-winding-arbor', machine='hand-tools',
       skill='fine-wire winding (0.08 mm)', process='wind'),
    _s('coil', 'fasten', 'Secure the leads', 'Tape the last layer, twist and tin both leads, measure the resistance '
       'against R20', machine='multimeter', skill='soldering'),
    _s('coil', 'jig-remove', 'Take the spool off the arbor', 'Unlock the tail plate and slide the wound spool off',
       fixture='clock-coil-winding-arbor'),
    _s('stator-coil', 'place-unit', 'Slide the coil onto the stator core', 'Slide the wound spool onto the stator '
       'core leg (square bore on the square core)'),
    _s('rotor', 'jig-fit', 'Set the rotor parts in the bond fixture', 'Arbor in the V-block, magnet in the centring '
       'collar, pinion on the depth stop', fixture='clock-rotor-bond-fixture'),
    _s('rotor', 'fasten', 'Bond magnet and pinion', 'Mix the epoxy, bond the magnet and the pinion to the arbor, leave '
       'for the cure', hands=2, fixture='clock-rotor-bond-fixture', machine='bench-vice', skill='basic',
       process='bond'),
    _s('rotor', 'jig-remove', 'Take the rotor out of the fixture', 'After the cure, lift the rotor out',
       fixture='clock-rotor-bond-fixture'),
] + [
    _s(u, 'fasten', 'Fit the gears on the %s' % u, 'Push the printed %s onto the arbor at the stated heights (printed '
       'bores are a press fit; a drop of epoxy if loose)' % ' and '.join(parts), hands=2)
    for u, parts in (('arbor-a', ['first wheel', 'first pinion']), ('arbor-second', ['seconds wheel', 'pinion']),
                     ('arbor-b', ['third wheel', 'pinion']), ('arbor-minute', ['minute wheel']))
] + [
    _s('movement', 'jig-fit', 'Set the back plate in the cradle', 'Back plate level in the cradle rim, pillars '
       'standing in their holes', fixture='clock-movement-cradle'),
    _s('movement', 'place-unit', 'Lay the arbors in', 'Drop the minute, third, seconds and first arbors into their '
       'back-plate holes in that order, then the rotor', hands=2, fixture='clock-movement-cradle'),
    _s('movement', 'place', 'Lower the front plate', 'Lower the front plate over the pillars, guiding each arbor tip '
       'into its hole', hands=2, fixture='clock-movement-cradle', skill='careful alignment'),
    _s('movement', 'fasten', 'Bolt the plates', 'Four M3 screws through the pillars; check the whole train turns free '
       'by hand', hands=2, fixture='clock-movement-cradle'),
    _s('movement', 'jig-remove', 'Lift the movement out of the cradle', 'Lift the bolted movement out',
       fixture='clock-movement-cradle'),
    _s('stator-coil', 'jig-fit', 'Set the gap gauge', 'Slide the 0.8 mm and 0.2 mm shims round the rotor magnet in '
       'their holder', fixture='clock-gap-gauge'),
    _s('stator-coil', 'fasten', 'Screw the stator down on the gauge', 'Push the stator onto the shims and tighten its '
       'two screws to the back plate', hands=2, fixture='clock-gap-gauge', skill='careful alignment'),
    _s('stator-coil', 'jig-remove', 'Slide the shims out', 'Slide both shims out; the rotor must turn free',
       fixture='clock-gap-gauge'),
    _s('motion-work', 'place', 'Fit the motion work', 'Press the stud in the front plate; cannon pinion (friction fit) '
       'on the minute arbor; motion wheel and pinion on the stud; hour wheel on the cannon', hands=2),
    _s('electronics', 'jig-fit', 'Set the board in its holder', 'Perfboard in the holder', fixture='clock-board-holder'),
    _s('electronics', 'fasten', 'Build the drive board', 'Place and solder the crystal, HC4060, two 74HC74, 74HC00, '
       'four transistors, resistors and capacitors per the drive row; no microcontroller', hands=2,
       fixture='clock-board-holder', machine='soldering-iron', skill='through-hole soldering', process='solder'),
    _s('electronics', 'jig-remove', 'Take the board out of the holder', 'Lift the board out',
       fixture='clock-board-holder'),
    _s('clock', 'fasten', 'Wire coil, board and cell holder', 'Solder the coil leads to the bridge, the cell holder '
       'to the supply; mount the board on the back plate', hands=2, machine='soldering-iron', skill='soldering'),
    _s('dial-hands', 'place', 'Fit the dial', 'Dial onto the front plate over the hour pipe and the seconds arbor'),
    _s('dial-hands', 'jig-fit', 'Set the hand-setting ring', 'Ring over the dial, 12 index up',
       fixture='clock-hand-setting-fixture'),
    _s('dial-hands', 'fasten', 'Press the hands on', 'Hour hand on the hour pipe, minute hand on the cannon, both at '
       '12; seconds hand with its counterweight on the seconds arbor', hands=2, fixture='clock-hand-setting-fixture'),
    _s('dial-hands', 'jig-remove', 'Lift the ring off', 'Lift the setting ring off',
       fixture='clock-hand-setting-fixture'),
    _s('clock', 'inspect', 'Start and check', 'Insert the cell; the seconds hand steps once a second; check the pulse '
       'polarity alternates (meter or scope)', machine='multimeter', process='inspect'),
]

# ==== the solenoid (minute-impulse) clock ==========================================================================
#: one pulse a minute: the plunger (1.5 mm stroke) moves a printed 4:1 lever, whose pawl advances a 60-tooth ratchet
#: on the minute arbor by one tooth; a click holds it between pulses and a banking pin is the positive overrun lock.
#: The minute arbor then drives the same motion work (MW). No seconds hand.
SOL_TASK = 'sol-task:clock-minute-tick-cell-lever4'
RATCHET = dict(teeth=60, tip_r_mm=48.0, tooth_depth_mm=1.6, face_mm=3.0, lever_ratio=4.0, plunger_stroke_mm=1.5,
               basis='knob: 48 mm tip radius (SOLENOID_IMPULSE_CLOCK_PLAN.md sic-1, about 48 mm), so one tooth '
                     '(2 pi 48 / 60 = 5.03 mm) sits inside the 6 mm pawl tick (1.5 mm x 4) with about 1 mm '
                     'overtravel, taken by the banking pin')
#: the pick: filled from the exp:sol-task-clock-minute-tick-cell-lever4-geometry run (cjg); None = no design passed
SOLENOID_PICK = None

SOL_PARTS = _COMMON_PARTS + [
    _made('sol-spool', 'Solenoid spool (PLA, the plunger liner bore)', 'fdm-print', 'fdm-printer', 'pla',
          shape={'kind': 'spool'}),
    _bought('sol-wire', 'Magnet wire (the pick\'s gauge), length from the build analysis', 'enamelled copper'),
    _bought('sol-housing', 'Housing: low-carbon steel tube, cut to the coil length', 'solid-low-carbon-as-drawn tube',
            note='the solenoid recipes are as-drawn low-carbon steel (commodity tube and bar)'),
    _made('sol-plates', 'End plates: low-carbon steel discs, centre bore', 'cut-and-drill', 'hand-drill',
          'solid-low-carbon-as-drawn', qty=2),
    _made('sol-pole', 'Pole piece: low-carbon steel bar, cut and faced', 'cut-and-file', 'bench-vice',
          'solid-low-carbon-as-drawn'),
    _made('sol-plunger', 'Plunger: low-carbon steel bar, cut, faced, cross-drilled for the lever link', 'cut-and-drill',
          'hand-drill', 'solid-low-carbon-as-drawn'),
    _bought('sol-spring', 'Return spring (compression, about 20 N/m)', 'commodity spring',
            note='no mech_springs module yet: the spring rate is the campaign knob (spring_N_m 20), not a row'),
    _made('ratchet', 'Ratchet wheel, 60 teeth, 48 mm tip radius', 'fdm-print', 'fdm-printer', 'pla',
          shape={'kind': 'ratchet'}),
    _made('lever', 'Lever 4:1 (plunger link to pawl)', 'fdm-print', 'fdm-printer', 'pla', shape={'kind': 'lever'}),
    _made('pawl', 'Driving pawl', 'fdm-print', 'fdm-printer', 'pla', shape={'kind': 'pawl'}),
    _made('click', 'Click (holding pawl)', 'fdm-print', 'fdm-printer', 'pla', shape={'kind': 'pawl'}),
    _bought('click-spring', 'Click and pawl springs (light wire springs)', 'commodity spring wire', qty=2),
    _bought('pivot-pins', 'Pivot pins: 1.5 mm silver-steel rod (lever, pawl, click, banking pin)',
            '1.5 mm silver-steel rod', qty=4),
    _bought('arbor-rod', 'Minute arbor: 1.5 mm silver-steel rod', '1.5 mm silver-steel rod', qty=1),
] + [_made(g, next(x['display_name'] for x in SEED_GEARS if x['name'] == g), 'fdm-print', 'fdm-printer', 'pla',
           shape={'kind': 'gear', 'gear_ref': g}) for g in _GEARS_M] + [
    _made('minute-wheel-hub', 'Minute-arbor hub carrying the ratchet', 'fdm-print', 'fdm-printer', 'pla',
          shape={'kind': 'hub'})]

JIG_WIND_ROUND = dict(JIG_WIND, id='clock-solenoid-winding-arbor',
                      what='the coil winding arbor with a round mandrel for the solenoid spool bore (the same tail '
                           'plate, crank counter, tension pad and traverse guide)',
                      datums='the spool bore on the round mandrel, keyed by a flat so it cannot slip',
                      checks=['the mandrel fits the spool bore', 'tension under the PLA tube limit',
                              'turn count = the design turns; R20 checked after winding'])
JIG_SOL_STACK = _jig(
    'clock-solenoid-stack-fixture', 'fasten',
    'a printed sleeve that holds the housing tube upright on the bottom plate, centres the wound spool in it by its '
    'flanges, and guides the pole piece and top plate down concentric with the spool bore',
    'the housing outer diameter in the sleeve; the spool bore on a centring pin the plunger diameter',
    'stack by hand, press the plates home in the bench vice',
    'the same in an arbor press',
    'mount:clamp-edge', ['sleeve (PLA)', 'centring pin (1.5 mm rod or printed)'],
    ['the plunger slides free in the liner after stacking (go / no-go by hand)',
     'GAP: the plate-to-housing fit is a press fit in steel with no stated interference'],
    machine_class='arbor-press')
JIG_STROKE = _jig(
    'clock-stroke-and-pawl-gauge', 'place',
    'a printed gauge block with a 1.5 mm step that sets the plunger rest position (stroke stop), and a tooth-form '
    'feeler that sets how deep the pawl and click drop into the ratchet teeth before their pivots are fixed',
    'the plunger face against the pole; the ratchet tooth flank',
    'set the stop screw on the step, then the pawl and click on the feeler, tighten',
    'the same',
    'mount:clamp-edge', ['gauge block (PLA)', 'tooth feeler (PLA)'],
    ['the stroke is 1.5 mm at rest (task stroke_mm)', 'one pulse advances exactly one tooth (hand-cycle the lever 60 '
     'times: the minute hand turns once)', 'GAP: the pawl / click load model (sic-2) is owed: the load is the task '
     'knob band'],
    machine_class='hand-tools')
JIG_PLATE_SOL = dict(JIG_PLATE, id='clock-solenoid-plate-drill-jig',
                     what='the plate drill jig for the solenoid clock: guides at the minute arbor, the motion stud, '
                          'the lever, pawl, click and banking pins, the solenoid bracket and the pillars')
SOL_JIGS = [JIG_WIND_ROUND, JIG_SOL_STACK, JIG_STROKE, JIG_PLATE_SOL, JIG_CRADLE, JIG_HANDS, JIG_BOARD]

SOL_UNITS = [
    ('clock', 'base', None, ['movement', 'dial', 'electronics'], 'movement'),
    ('movement', 'unit', 'clock', ['back-plate', 'front-plate', 'pillar'], 'back-plate'),
    ('sol-coil', 'unit', 'solenoid', ['sol-spool', 'sol-wire'], 'sol-spool'),
    ('solenoid', 'unit', 'movement', ['sol-housing', 'sol-plates', 'sol-pole', 'sol-plunger', 'sol-spring',
                                      'sol-coil'], 'sol-housing'),
    ('arbor-minute', 'unit', 'movement', ['arbor-rod', 'minute-wheel-hub', 'ratchet'], 'arbor-rod'),
    ('lever-pawl', 'unit', 'movement', ['lever', 'pawl', 'click', 'click-spring', 'pivot-pins'], 'lever'),
    ('motion-work', 'unit', 'clock', ['h1-cannon-pinion', 'h1-motion-wheel', 'h1-motion-pinion', 'h1-hour-wheel',
                                      'motion-stud'], 'front-plate'),
    ('dial-hands', 'unit', 'clock', ['dial', 'hour-hand', 'minute-hand'], 'dial'),
    ('electronics', 'unit', 'clock', ['perfboard', 'cell-holder', 'hookup-wire'], 'perfboard'),
]

SOL_STEPS = [
    PREPARE_STEPS[0],
    _s('clock', 'prepare', 'Cut and drill the steel parts', 'Cut the housing tube and the pole and plunger bar to '
       'length, face the ends, drill the end-plate bores and the plunger cross-hole', hands=2, machine='hand-drill',
       skill='metal cutting and drilling', process='cut-and-drill'),
    _s('clock', 'prepare', 'Cut the arbor and pins', 'Cut the minute arbor and four pivot pins from 1.5 mm rod', hands=2,
       machine='bench-vice', process='cut-and-file'),
    _s('clock', 'prepare', 'Drill the plates', 'Stack both plates in the drill jig and drill every hole through the '
       'guides', hands=2, fixture='clock-solenoid-plate-drill-jig', machine='hand-drill', process='drill'),
    _s('sol-coil', 'jig-fit', 'Fit the spool on the winding arbor', 'Spool onto the round mandrel, lock the tail '
       'plate, clamp the lead start', fixture='clock-solenoid-winding-arbor'),
    _s('sol-coil', 'place', 'Wind the coil', 'Wind the design turns side by side under the felt pad, counting',
       hands=2, fixture='clock-solenoid-winding-arbor', skill='fine-wire winding', process='wind'),
    _s('sol-coil', 'fasten', 'Secure the leads', 'Tape the last layer, tin both leads, measure R20',
       machine='multimeter', skill='soldering'),
    _s('sol-coil', 'jig-remove', 'Take the spool off the arbor', 'Unlock and slide the spool off',
       fixture='clock-solenoid-winding-arbor'),
    _s('solenoid', 'jig-fit', 'Set the housing in the stack fixture', 'Housing tube upright in the sleeve on the '
       'bottom plate', fixture='clock-solenoid-stack-fixture'),
    _s('solenoid', 'place-unit', 'Drop the coil in', 'Wound spool into the housing, leads out of the plate notch',
       fixture='clock-solenoid-stack-fixture'),
    _s('solenoid', 'fasten', 'Press the pole and top plate home', 'Pole piece and top plate down the guide, pressed '
       'home in the vice', hands=2, fixture='clock-solenoid-stack-fixture', machine='bench-vice', process='press'),
    _s('solenoid', 'jig-remove', 'Lift the solenoid out of the fixture', 'Lift the stacked solenoid out',
       fixture='clock-solenoid-stack-fixture'),
    _s('solenoid', 'place', 'Fit the spring and plunger', 'Spring over the plunger, plunger into the liner; it must '
       'slide free'),
    _s('arbor-minute', 'fasten', 'Fit the hub and ratchet', 'Push the hub and ratchet onto the minute arbor', hands=2),
    _s('lever-pawl', 'place', 'Assemble the lever and pawl', 'Pawl on the lever pin with its spring', hands=2),
    _s('movement', 'jig-fit', 'Set the back plate in the cradle', 'Back plate level in the cradle, pillars up',
       fixture='clock-movement-cradle'),
    _s('movement', 'place-unit', 'Mount the solenoid and minute arbor', 'Solenoid on its bracket holes; minute arbor '
       'in its hole; lever on its pin, linked to the plunger cross-hole; click on its pin', hands=2,
       fixture='clock-movement-cradle', skill='careful alignment'),
    _s('movement', 'place', 'Lower the front plate', 'Front plate over the pillars and every pin', hands=2,
       fixture='clock-movement-cradle', skill='careful alignment'),
    _s('movement', 'fasten', 'Bolt the plates', 'Four M3 screws; the ratchet turns free forwards and is held by the '
       'click backwards', hands=2, fixture='clock-movement-cradle'),
    _s('movement', 'jig-remove', 'Lift the movement out of the cradle', 'Lift the movement out',
       fixture='clock-movement-cradle'),
    _s('lever-pawl', 'jig-fit', 'Set the stroke and pawl gauge', 'Gauge step under the plunger, feeler on a tooth',
       fixture='clock-stroke-and-pawl-gauge'),
    _s('lever-pawl', 'fasten', 'Set the stroke stop and pawl depth', 'Set the stop on the 1.5 mm step and the pawl / '
       'click depth on the feeler; tighten; cycle the lever 60 times by hand', hands=2,
       fixture='clock-stroke-and-pawl-gauge', skill='careful alignment'),
    _s('lever-pawl', 'jig-remove', 'Take the gauge out', 'Remove the gauge block and feeler',
       fixture='clock-stroke-and-pawl-gauge'),
    _s('motion-work', 'place', 'Fit the motion work', 'Stud in the front plate; cannon pinion on the minute arbor; '
       'motion wheel and pinion on the stud; hour wheel on the cannon', hands=2),
    _s('electronics', 'jig-fit', 'Set the board in its holder', 'Perfboard in the holder', fixture='clock-board-holder'),
    _s('electronics', 'fasten', 'Build the drive board', 'Crystal, HC4060, 74HC74, 74HC4040, 74HC21, the pre-driver '
       'and low-side transistors, the flyback diode, resistors and capacitors per the drive row; no microcontroller',
       hands=2, fixture='clock-board-holder', machine='soldering-iron', skill='through-hole soldering',
       process='solder'),
    _s('electronics', 'jig-remove', 'Take the board out of the holder', 'Lift the board out',
       fixture='clock-board-holder'),
    _s('clock', 'fasten', 'Wire coil, board and cell holder', 'Solder the coil to the switch and the diode across it; '
       'cell holder to the supply', hands=2, machine='soldering-iron', skill='soldering'),
    _s('dial-hands', 'place', 'Fit the dial', 'Dial over the hour pipe'),
    _s('dial-hands', 'jig-fit', 'Set the hand-setting ring', 'Ring over the dial, 12 up',
       fixture='clock-hand-setting-fixture'),
    _s('dial-hands', 'fasten', 'Press the hands on', 'Hour then minute hand at 12', hands=2,
       fixture='clock-hand-setting-fixture'),
    _s('dial-hands', 'jig-remove', 'Lift the ring off', 'Lift the ring off', fixture='clock-hand-setting-fixture'),
    _s('clock', 'inspect', 'Start and check', 'Insert the cell; the minute hand advances one tooth each minute',
       machine='multimeter', process='inspect'),
]
