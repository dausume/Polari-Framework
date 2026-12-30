"""
@module motors.motor_build_data

Arc srx (srx-7): hand-build assemblies with jigs for the radial 6/4 SRM (rsrm-6s4r-lam05-mild) and the first hybrid,
the radial DSPM 6/4 (dspm-6s4r-sintered-lam05-mild), in the clock builds' form (motors.clock_build_data, arc cjg):
parts made or bought, jigs and fixtures (JigStrategy rows with a hand route and a machine route, D-plw-12), the
assembly tree and its ordered steps (one fit step before and one remove step after every step a jig aligns), and
feasibility for one person vs an assembly microfactory.

The two machines share everything but the stator: the DSPM's yoke is split by two magnet slots, so its stator stack
is two half-stacks with a magnet in each joint. The SRM's stator is one ring.

Numbers the build analysis (motors.custom.motor_build) derives from the design row, never restated here: sheet count
(stack / gauge x stacking factor), turns per coil, wire length, rated current. No step time is cited anywhere, so only
the winding time is derived (from the stated crank rate knob).

@consumers motors.custom.motor_build, jig_generation.motor_jig_seed, motors.motor_build_selftest
"""
from motors.clock_build_data import ACTORS as _CLOCK_ACTORS, MACHINES as _CLOCK_MACHINES, _bought, _jig, _made, _s

PROV = 'srx-build'
BUILDS = {'rsrm': 'rsrm-6s4r-lam05-mild', 'dspm': 'dspm-6s4r-sintered-lam05-mild'}

MACHINES = dict(_CLOCK_MACHINES, **{
    'sheet-nibbler': 'hand sheet nibbler or aviation snips for 0.5 mm steel sheet, plus files',
    'fiber-laser': 'fibre laser or waterjet sheet cutter (lamination profiles from the drawing)',
    'magnetiser': 'a pulse magnetiser for ferrite blocks (none open is held)',
})
#: the clock actors, plus the hand nibbler as a hand tool for one person (knob). Neither actor is stated to have a sheet
#: laser or a magnetiser: those are routes (a shared machine or a bought part), never silent passes.
ACTORS = {k: dict(v, has=list(v['has']) + ['sheet-nibbler']) for k, v in _CLOCK_ACTORS.items()}

# ---- parts --------------------------------------------------------------------------------------------------------
_COMMON = [
    _made('stator-lamination', 'Stator lamination (6-tooth ring, low-carbon sheet 0.5 mm)', 'cut-sheet',
          'sheet-nibbler', 'low-carbon steel sheet 0.5 mm', qty='derived: sheets = stack / gauge x stacking factor',
          note='hand route: scribe round the profile template, nibble, file to the template; machine route: '
               'laser / waterjet from the drawing (the template is the drawing printed)'),
    _made('rotor-lamination', 'Rotor lamination (4-pole, same sheet; cut from the stator ring\'s centre)',
          'cut-sheet', 'sheet-nibbler', 'low-carbon steel sheet 0.5 mm', qty='derived: as the stator'),
    _bought('lamination-insulation', 'Insulating coat between sheets (electrical varnish)', 'commodity varnish',
            note='GAP: no varnish row; the 0.90 stacking factor is a knob (rsrm_seed), unmeasured'),
    _bought('stack-adhesive', 'Two-part epoxy for the stacks (wicked into the clamped stack)',
            'epoxy (the 832C TDS row)'),
    _made('coil-bobbin', 'Coil bobbin, half-slot sector, PLA', 'fdm-print', 'fdm-printer', 'pla', qty=6,
          shape={'kind': 'spool', 'note': 'sector bobbin to the half-slot window (the card\'s coil window)'}),
    _bought('magnet-wire', 'Magnet wire AWG 24 (0.51 mm)', 'enamelled copper AWG 24',
            note='length = 6 coils x turns x mean turn; the build analysis states it'),
    _made('slot-wedge', 'Slot wedge (closes each slot opening, holds the coils), PLA', 'fdm-print', 'fdm-printer',
          'pla', qty=6),
    _bought('shaft', 'Shaft, 8 mm silver-steel rod (cut, one end knurled for the rotor bond)', '8 mm silver-steel rod'),
    _bought('bearing', 'Deep-groove ball bearing 608 (8 x 22 x 7 mm)', 'commodity 608 bearing', qty=2,
            note='commercial: no open bearing route is held (D-mbl-7 class)'),
    _made('case-sleeve', 'Case sleeve (6 mm wall round the stator OD), PLA', 'fdm-print', 'fdm-printer', 'pla'),
    _made('end-cap', 'End cap with bearing seat and shim windows, PLA', 'fdm-print', 'fdm-printer', 'pla', qty=2),
    _bought('tie-rod', 'M3 threaded rod through both end caps, outside the stator', 'steel M3 rod (catalogue)', qty=4),
    _bought('tie-nut', 'M3 nut', 'steel M3 nut (catalogue)', qty=8),
    _made('encoder-disc', 'Encoder disc (4 windows, one per rotor pole), PLA', 'fdm-print', 'fdm-printer', 'pla'),
    _bought('position-sensor', 'Slotted optical interrupter', 'commodity slotted opto sensor', qty=3,
            note='three sensors 30 deg apart (the stroke) give the phase to fire'),
    _bought('sensor-board', 'Perfboard for the sensors', 'commodity board'),
    _bought('controller', 'Commutation controller (a microcontroller board: an SRM needs angle-timed phases)',
            'commodity microcontroller board',
            note='unlike the clocks, a rotating SRM / DSPM needs a controller (angle -> phase, current chop)'),
    _bought('hookup-wire', 'Hook-up wire', 'commodity wire'),
]
RSRM_PARTS = _COMMON + [
    _bought('converter', 'SRM converter: 3 asymmetric half bridges (2 switches + 2 diodes per phase)',
            'commodity MOSFET / diode parts on perfboard, or bought driver boards'),
]
DSPM_PARTS = [p for p in _COMMON if p['name'] != 'stator-lamination'] + [
    _made('stator-lamination', 'Stator half-lamination (three teeth, low-carbon sheet 0.5 mm; the ring split at the '
          'two magnet slots)', 'cut-sheet', 'sheet-nibbler', 'low-carbon steel sheet 0.5 mm',
          qty='derived: 2 x sheets'),
    _bought('stator-magnet', 'Stator magnet, sintered hexaferrite block (yoke depth x stack x 6 mm), magnetised '
            'along its 6 mm', 'opt-sintered-hexaferrite (commercial-order)', qty=2,
            note='abundant Sr/Ba-Fe oxide; bought magnetised (no open magnetiser held); the local pressed + sintered '
                 'route is the named experiment of local_route.PROMOTABLE', item='opt-sintered-hexaferrite'),
    _bought('converter', 'Bipolar converter: 3 full H-bridges (the DSPM needs both current directions)',
            'commodity H-bridge boards'),
]

# ---- jigs -----------------------------------------------------------------------------------------------------------
JIG_TEMPLATE = _jig(
    'motor-lamination-template', 'place',
    'a printed profile template for each sheet shape (stator ring with six teeth, or the half-ring; the four-pole '
    'rotor) with a centre pin and a tooth-index notch, clamped on the sheet to scribe and file against',
    'the centre pin through a pilot hole; the index notch on the first tooth',
    'clamp the template on the sheet, scribe, nibble outside the line, file to the template edge',
    'not used: the laser / waterjet cuts from the drawing directly (the template becomes the go / no-go gauge)',
    'mount:clamp-edge', ['template plates (PLA, one per shape)', 'centre pin (bought 3 mm rod)'],
    ['the template is the drawing at 1:1 (generated from the design geometry: radii, arcs)',
     'GAP: filing to a printed edge sits in the FDM 0.15-0.20 mm band; the 0.5 mm air gap budget is not yet '
     'split between sheet error, stacking and bearing play',
     'a tooth arc filed under the arc rule (beta_s >= the 30 deg stroke) is a reject: checked on the template'],
    machine_class='fiber-laser')
JIG_STACK = _jig(
    'motor-lamination-stacking-jig', 'fasten',
    'a printed base with a keyed centre mandrel and six (stator) or four (rotor) tooth combs, so every sheet drops '
    'on in register; a top clamp plate and four bolts press the stack to its height while the epoxy cures',
    'the bore on the mandrel, each tooth in its comb slot (registered on the teeth, not the outside)',
    'drop the sheets on by hand, clamp, wick epoxy in round the outside, cure',
    'the same jig under an arbor press holding the clamp load while it cures',
    'mount:clamp-edge', ['base + mandrel (PLA)', 'stator combs and rotor combs (PLA)', 'clamp plate (PLA)',
                         'M5 clamp bolts (bought)'],
    ['stack height = the design stack (30 mm): the sheet count is derived from it and the stacking factor',
     'GAP: the stacking factor 0.90 is a knob; the measured stack height is the check that replaces it',
     'the clamp load is stated by the bolts; GAP: no clamp-load row (adhesive line thickness unknown)'],
    machine_class='arbor-press')
JIG_WIND = _jig(
    'motor-coil-winding-arbor', 'place',
    'a sector mandrel the bobbin slides on, a tail plate that locks it, a crank with a 1:1 printed turn counter, a '
    'felt tension pad and a guide eye on a traverse bar so each layer of AWG 24 lies side by side',
    'the bobbin bore on the sector mandrel (it cannot rotate on it)',
    'crank by hand through the counter; the free hand guides the wire',
    'the same mandrel in a motor winder (coil-winder-motor) with its counter',
    'mount:clamp-edge', ['sector mandrel (PLA)', 'tail plate (PLA)', 'crank + counter (PLA)', 'felt pad (bought)'],
    ['turns = the design turns (counter); resistance checked against the card\'s R20 per coil',
     'all six coils wound the same sense; the phase polarity comes from the connection (phase_layout), not the wind'],
    machine_class='coil-winder-motor',
    time={'kind': 'derived-from-knob', 'turns_per_crank': 1, 'crank_rpm_hand': 60, 'winder_rpm_machine': 300,
          'basis': 'knob: about one crank turn per second by hand; 300 rpm a slow winder setting for AWG 24; '
                   'time = turns / rate (no cited winding rate)'})
JIG_ROTOR = _jig(
    'motor-rotor-shaft-fixture', 'fasten',
    'a printed V-block holding the shaft vertical with a collar that centres the rotor stack on it and a depth stop '
    'that sets the stack axially between the bearing seats, while the epoxy on the knurled length cures',
    'the shaft in the V; the rotor bore on the collar; the stop face',
    'slide the stack on over the epoxied knurl, hold in the fixture for the cure',
    'the same fixture under an arbor press (a light press fit on the knurl, then the cure)',
    'mount:clamp-edge', ['V-block (PLA)', 'centring collar (PLA)', 'depth stop (PLA)'],
    ['concentric: the collar bore = the rotor OD + the FDM clearance band',
     'GAP: the rotor runout budget (part of the 0.5 mm gap) is not stated'],
    machine_class='arbor-press')
JIG_BEARING = _jig(
    'motor-bearing-press-fixture', 'fasten',
    'a printed pusher the size of the 608 outer ring and a backing ring for the end cap, so the bearing goes in '
    'square, pressed on its outer ring only',
    'the end cap face on the backing ring; the pusher on the bearing outer ring',
    'press in a bench vice', 'the same in an arbor press',
    'mount:clamp-edge', ['pusher (PLA)', 'backing ring (PLA)'],
    ['the load goes through the outer ring only (never through the balls)',
     'GAP: the printed seat\'s interference and its creep in PLA are not stated (PLA creep data owed)'],
    machine_class='bench-vice')
JIG_GAP = _jig(
    'motor-air-gap-shims', 'place',
    'four strips of 0.5 mm shim stock (the design air gap) slid into the gap at 90 deg through windows in the end caps, '
    'so the rotor is centred in the bore while the end caps and tie rods are tightened, then pulled out',
    'the rotor pole faces and the stator tooth faces',
    'slide the shims in through the end-cap windows, tighten the tie rods evenly, pull the shims out',
    'the same (a placement by hand at a microfactory bench)',
    'mount:clamp-edge', ['shims 0.5 mm (bought feeler stock)'],
    ['the gauge is bought shim: a 0.5 mm printed feature is near the FDM 0.15-0.20 mm band',
     'go / no-go: all four pull out and the rotor turns free'],
    machine_class='hand-tools')
JIG_SENSOR = _jig(
    'motor-sensor-timing-fixture', 'place',
    'a printed ring that keys onto stator tooth A through the bore and onto the shaft, holding the rotor aligned '
    'with tooth A while the sensor board is set so the first sensor\'s edge sits at the turn-on angle',
    'tooth A\'s faces; the rotor pole aligned to it',
    'key the ring in, set the board, tighten, remove the ring',
    'the same; or set the timing in software by a stated offset after a measured alignment',
    'mount:clamp-edge', ['timing ring (PLA)'],
    ['the commutation angle is set against tooth A (the controller\'s turn-on / turn-off angles are measured from '
     'alignment)', 'GAP: the timing tolerance and its torque cost are not stated'],
    machine_class='hand-tools')
JIG_MAGNET = _jig(
    'motor-magnet-insertion-fixture', 'place',
    'a printed guide that clamps the two stator half-stacks at their joint spacing and a non-magnetic (PLA) pusher '
    'that slides each magnetised block into its slot with the pole marking on the side the build sheet names, so the '
    'block cannot jump across to the steel or flip',
    'the two half-stacks on the base mandrel; the slot faces',
    'mark the blocks\' poles with a compass, set the half-stacks, push each block in, bond it, cure in the guide',
    'the same; an arbor press drives the pusher',
    'mount:clamp-edge', ['guide (PLA)', 'pusher (PLA)', 'compass (bought)'],
    ['magnet sense: both magnets point INTO the half that carries tooth A+ (dspm.magnets: top +theta, bottom '
     '-theta); a reversed magnet cancels the magnet flux linking each phase',
     'sintered ferrite is brittle: guided, never hammered',
     'GAP: no open magnetiser is held, so the bonded (local) magnet route cannot be magnetised in place yet'],
    machine_class='arbor-press')
JIG_BOARD = _jig(
    'motor-board-holder', 'support',
    'a clamp-on stand that holds a perfboard component side up, then flips it for soldering',
    'the board edges in two slots', 'solder by hand', 'the same at a microfactory soldering station',
    'mount:clamp-edge', ['stand (PLA)'], ['the converter is the parts list of its topology (asymmetric or full bridge)'])

RSRM_JIGS = [JIG_TEMPLATE, JIG_STACK, JIG_WIND, JIG_ROTOR, JIG_BEARING, JIG_GAP, JIG_SENSOR, JIG_BOARD]
DSPM_JIGS = RSRM_JIGS + [JIG_MAGNET]

# ---- units and steps ------------------------------------------------------------------------------------------------
_UNITS = [
    ('motor', 'base', None, ['case', 'stator-assembly', 'rotor-assembly', 'sensing', 'electronics'], 'case'),
    ('stator-stack', 'unit', 'stator-assembly', ['stator-lamination', 'lamination-insulation', 'stack-adhesive'],
     'stator-lamination'),
    ('coils', 'unit', 'stator-assembly', ['coil-bobbin', 'magnet-wire'], 'coil-bobbin'),
    ('stator-assembly', 'unit', 'motor', ['stator-stack', 'coils', 'slot-wedge'], 'stator-stack'),
    ('rotor-stack', 'unit', 'rotor-assembly', ['rotor-lamination', 'lamination-insulation', 'stack-adhesive'],
     'rotor-lamination'),
    ('rotor-assembly', 'unit', 'motor', ['shaft', 'rotor-stack', 'encoder-disc'], 'shaft'),
    ('case', 'unit', 'motor', ['case-sleeve', 'end-cap', 'bearing', 'tie-rod', 'tie-nut'], 'case-sleeve'),
    ('sensing', 'unit', 'motor', ['sensor-board', 'position-sensor'], 'sensor-board'),
    ('electronics', 'unit', 'motor', ['converter', 'controller', 'hookup-wire'], 'converter'),
]
RSRM_UNITS = list(_UNITS)
DSPM_UNITS = [u if u[0] != 'stator-stack' else
              ('stator-stack', 'unit', 'stator-assembly', ['stator-lamination', 'lamination-insulation',
                                                           'stack-adhesive', 'stator-magnet'], 'stator-lamination')
              for u in _UNITS]

_PREPARE = [
    _s('motor', 'prepare', 'Print the printed parts', 'Print the bobbins, slot wedges, case sleeve, end caps, encoder '
       'disc and every printed jig (PLA, 0.2 mm layers)', machine='fdm-printer', process='fdm-print'),
    _s('motor', 'jig-fit', 'Clamp the profile template on the sheet', 'Clamp the stator template on the 0.5 mm sheet '
       'over its pilot hole', hands=2, fixture='motor-lamination-template', machine='bench-vice'),
    _s('motor', 'prepare', 'Cut the laminations', 'Scribe round the template, nibble outside the line and file to '
       'the template; cut the rotor sheet from the ring\'s centre with the rotor template; repeat for every sheet', hands=2,
       fixture='motor-lamination-template', machine='sheet-nibbler', skill='sheet-metal cutting and filing',
       process='cut-sheet'),
    _s('motor', 'jig-remove', 'Unclamp the template', 'Unclamp; keep the template as the go / no-go gauge',
       fixture='motor-lamination-template'),
    _s('motor', 'prepare', 'Deburr and insulate the sheets', 'Deburr every edge, coat both faces with varnish, dry',
       hands=2, process='coat'),
    _s('motor', 'prepare', 'Cut and knurl the shaft', 'Cut the 8 mm rod to length, knurl the rotor length with a '
       'file across it, file the ends square', hands=2, machine='bench-vice', process='cut-and-file'),
]
_STATOR_SRM = [
    _s('stator-stack', 'jig-fit', 'Set up the stacking jig (stator combs)', 'Fit the stator combs and the mandrel '
       'key', fixture='motor-lamination-stacking-jig'),
    _s('stator-stack', 'place', 'Stack the stator sheets', 'Drop the sheets on, every tooth in its comb, to the '
       'design stack height', hands=2, fixture='motor-lamination-stacking-jig'),
    _s('stator-stack', 'fasten', 'Clamp and bond the stator stack', 'Clamp to height, wick epoxy round the outside, '
       'cure in the jig', hands=2, fixture='motor-lamination-stacking-jig', machine='bench-vice'),
    _s('stator-stack', 'jig-remove', 'Take the stator stack out', 'Unclamp and lift the stack off the mandrel',
       fixture='motor-lamination-stacking-jig'),
    _s('stator-stack', 'inspect', 'Measure the stack height', 'Stack height against the design stack; it replaces '
       'the stacking-factor knob', machine='hand-tools'),
]
_STATOR_DSPM = [
    _s('stator-stack', 'jig-fit', 'Set up the stacking jig (stator combs, split key)', 'Fit the stator combs and the '
       'split key that keeps the two half-stacks at the magnet-slot spacing', fixture='motor-lamination-stacking-jig'),
    _s('stator-stack', 'place', 'Stack both half-stacks', 'Drop the half-sheets on, every tooth in its comb, to the '
       'design stack height', hands=2, fixture='motor-lamination-stacking-jig'),
    _s('stator-stack', 'fasten', 'Clamp and bond the half-stacks', 'Clamp to height, wick epoxy round the outside, '
       'cure; keep the magnet slots clear of epoxy', hands=2, fixture='motor-lamination-stacking-jig',
       machine='bench-vice'),
    _s('stator-stack', 'jig-remove', 'Take the half-stacks out', 'Unclamp and lift both half-stacks off',
       fixture='motor-lamination-stacking-jig'),
    _s('stator-stack', 'inspect', 'Measure the stack heights', 'Both half-stacks against the design stack',
       machine='hand-tools'),
    _s('stator-stack', 'jig-fit', 'Set the half-stacks in the magnet guide', 'Clamp the two half-stacks in the guide '
       'at their joint spacing', hands=2, fixture='motor-magnet-insertion-fixture'),
    _s('stator-stack', 'place', 'Mark and insert the magnets', 'Mark each block\'s pole with a compass, push it into '
       'its slot with the PLA pusher, pole to the side the build sheet names (both into the A+ half)', hands=2,
       fixture='motor-magnet-insertion-fixture', skill='magnet handling (brittle ferrite)'),
    _s('stator-stack', 'fasten', 'Bond the magnets', 'Epoxy the blocks in their slots, cure in the guide', hands=2,
       fixture='motor-magnet-insertion-fixture'),
    _s('stator-stack', 'jig-remove', 'Take the stator out of the magnet guide', 'Unclamp the guide',
       fixture='motor-magnet-insertion-fixture'),
    _s('stator-stack', 'inspect', 'Check the magnet sense', 'A compass at tooth A+ and at tooth A- reads opposite '
       'poles (both magnets into the A+ half)', machine='hand-tools'),
]
_REST = [
    _s('coils', 'jig-fit', 'Fit a bobbin on the winding arbor', 'Slide a bobbin onto the sector mandrel, lock the '
       'tail plate, clamp the lead start', fixture='motor-coil-winding-arbor'),
    _s('coils', 'place', 'Wind the six coils', 'Wind the design turns of AWG 24 on each bobbin, same sense every '
       'coil, counting on the counter; swap bobbins between coils', hands=2, fixture='motor-coil-winding-arbor',
       skill='coil winding (AWG 24)', process='wind'),
    _s('coils', 'jig-remove', 'Take the last bobbin off the arbor', 'Unlock the tail plate and slide it off',
       fixture='motor-coil-winding-arbor'),
    _s('coils', 'inspect', 'Measure each coil', 'Resistance of each coil against the card\'s R20 per coil',
       machine='multimeter'),
    _s('stator-assembly', 'place-unit', 'Slide the coils onto the teeth', 'Slide each bobbin onto its tooth from '
       'the bore side'),
    _s('stator-assembly', 'fasten', 'Fit the slot wedges', 'Push a printed wedge into each slot opening to hold the '
       'coils'),
    _s('stator-assembly', 'fasten', 'Connect the phases', 'Join the two coils of each phase in series by the '
       'phase layout (opposite teeth, opposite polarity); solder and sleeve the joints', hands=2,
       machine='soldering-iron', skill='soldering'),
    _s('stator-assembly', 'inspect', 'Check the phases', 'Each phase resistance = 2 x the coil R20; no phase to '
       'stack continuity', machine='multimeter'),
    _s('rotor-stack', 'jig-fit', 'Set up the stacking jig (rotor combs)', 'Fit the rotor combs and mandrel',
       fixture='motor-lamination-stacking-jig'),
    _s('rotor-stack', 'place', 'Stack the rotor sheets', 'Drop the rotor sheets on, every pole in its comb', hands=2,
       fixture='motor-lamination-stacking-jig'),
    _s('rotor-stack', 'fasten', 'Clamp and bond the rotor stack', 'Clamp to height, wick epoxy, cure', hands=2,
       fixture='motor-lamination-stacking-jig', machine='bench-vice'),
    _s('rotor-stack', 'jig-remove', 'Take the rotor stack out', 'Unclamp and lift it off',
       fixture='motor-lamination-stacking-jig'),
    _s('rotor-assembly', 'jig-fit', 'Set shaft and rotor stack in the fixture', 'Shaft in the V-block, collar and '
       'depth stop set', fixture='motor-rotor-shaft-fixture'),
    _s('rotor-assembly', 'fasten', 'Bond the rotor stack to the shaft', 'Epoxy the knurl, slide the stack on to the '
       'stop, cure in the fixture', hands=2, fixture='motor-rotor-shaft-fixture', machine='bench-vice'),
    _s('rotor-assembly', 'jig-remove', 'Take the rotor out of the fixture', 'Lift the rotor out',
       fixture='motor-rotor-shaft-fixture'),
    _s('rotor-assembly', 'fasten', 'Fit the encoder disc', 'Press the encoder disc on the shaft, a window centred on '
       'a rotor pole'),
    _s('case', 'jig-fit', 'Set an end cap in the bearing fixture', 'End cap on the backing ring, pusher on the '
       'bearing', fixture='motor-bearing-press-fixture'),
    _s('case', 'fasten', 'Press in both bearings', 'Press each 608 into its end cap on the outer ring', hands=2,
       fixture='motor-bearing-press-fixture', machine='bench-vice'),
    _s('case', 'jig-remove', 'Take the end caps out of the fixture', 'Remove the pusher and backing ring',
       fixture='motor-bearing-press-fixture'),
    _s('motor', 'place-unit', 'Slide the stator into the case sleeve', 'Push the wound stator into the sleeve, leads '
       'out through the lead slot', hands=2),
    _s('motor', 'place-unit', 'Fit the rear end cap and the rotor', 'Rear cap on the sleeve, rotor shaft into its '
       'bearing, rotor inside the bore', hands=2),
    _s('motor', 'jig-fit', 'Slide in the air-gap shims', 'Four 0.5 mm shims into the gap at 90 deg through the cap '
       'windows', hands=2, fixture='motor-air-gap-shims'),
    _s('motor', 'fasten', 'Close the case', 'Front cap on, tie rods through, tighten the nuts evenly against the '
       'shims', hands=2, fixture='motor-air-gap-shims'),
    _s('motor', 'jig-remove', 'Pull out the shims', 'Pull all four shims out; the rotor turns free by hand',
       fixture='motor-air-gap-shims'),
    _s('sensing', 'jig-fit', 'Key the timing ring', 'Key the timing ring onto tooth A and the shaft (rotor aligned '
       'to tooth A)', fixture='motor-sensor-timing-fixture'),
    _s('sensing', 'fasten', 'Set the sensor board', 'Fix the sensor board so sensor 1\'s edge sits at the turn-on '
       'angle; sensors 2 and 3 follow at 30 deg', hands=2, fixture='motor-sensor-timing-fixture'),
    _s('sensing', 'jig-remove', 'Remove the timing ring', 'Slide the ring out', fixture='motor-sensor-timing-fixture'),
    _s('electronics', 'jig-fit', 'Set the converter board in the holder', 'Board in the stand',
       fixture='motor-board-holder'),
    _s('electronics', 'fasten', 'Build the converter', 'Solder the converter (the topology\'s parts list) and the '
       'controller connections', hands=2, fixture='motor-board-holder', machine='soldering-iron', skill='soldering'),
    _s('electronics', 'jig-remove', 'Take the board out', 'Remove it from the stand', fixture='motor-board-holder'),
    _s('motor', 'inspect', 'First run at a current limit', 'Power at a low current limit, check each phase pulls the '
       'rotor to its tooth, then run', machine='multimeter'),
]
RSRM_STEPS = _PREPARE + _STATOR_SRM + _REST
DSPM_STEPS = _PREPARE + _STATOR_DSPM + _REST
