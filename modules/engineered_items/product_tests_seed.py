"""
@module engineered_items.product_tests_seed

What can be tested of the shelves, and the tests planned (Dustin 2026-12-30: tracked now, most of them done much later, and none of strength before
the shelf has been built once). No readings: nobody has tested anything yet.
"""
import json

PROV = 'eit-test-1'
BUILT = 'the shelf has been built once'
ISLE = 'isle (the shelf\'s layout), 2026-12-30'


#: products by the names isle seeds them under (EngineeredItem): the design; a particular printed example is named in each reading
PANEL, FRAMED, TSLOT = 'item:polari:panel-shelf-2x2', 'item:polari:framed-six-drawer-shelf', 'item:polari:t-slot-shelf-2x2'

#: the arm's hand driven by our own motor, with worm and dragging disc; no EngineeredItem row is seeded for it yet
GRIPPER = 'item:polari:own-motor-gripper'


def _metric(name, item, display, aspect, unit, means, least=None, most=None, limit='', predicted=None, basis='', notes='', ref=''):
    return dict(name='eim-' + name, display_name=display, item_ref=item, aspect=aspect, means=means, unit=unit, least=least, most=most, limit_basis=limit, predicted=predicted, predicted_basis=basis, predicted_ref=ref, is_prior=True,
                provenance_id=PROV, notes=notes)


_SC = 'mech-printed-screw: MODEL, its long-time figures borrowed from another PLA'
SEED_METRICS = [
    _metric('panel-thread-gap', PANEL, 'Best thread gap', 'fit', 'mm', 'With which gap a printed M6 screw turns freely in its nut without wobbling, on this printer and filament.', predicted=0.3, basis='KNOB of the printed screw rule'),
    _metric('panel-nut-push', PANEL, 'Push to seat a nut', 'fit', 'N', 'How hard a square nut goes into its slot past the rib.', most=20.0, limit='what a thumb or the arm\'s stick is counted on for', predicted=19.3, basis='jgn-nut-loader: 6.4 to 19.3 over the printing error'),
    _metric('panel-screw-torque', PANEL, 'Torque that breaks a screw', 'structural', 'N m', 'How far a screw of this shelf is from breaking when it is tightened.', least=0.30, limit='twice the 0.15 N m it is tightened to', predicted=0.40, basis=_SC),
    _metric('panel-screw-years', PANEL, 'Pull a screw joint holds for ten years', 'endurance', 'N', 'What the worst screw under the sole may be asked for without giving way in ten years.', least=4.1, limit=ISLE + ': one drawer full of solid steel left out', predicted=41.7,
            basis=_SC + '; breaking, before margin 2'),
    _metric('panel-filament-life', PANEL, 'Days the filament holds 15 MPa', 'endurance', 'days', 'How the filament this shelf is printed in bears a lasting stress; all ten-year figures of the shelf hang on it.', predicted=6.0, basis='Molina et al. 2018, another PLA, at 30 C'),
    _metric('panel-drawer-load', PANEL, 'Load on a drawer pulled right out', 'structural', 'N', 'What one open drawer carries at its front before anything gives way.', least=40.0, limit='twice a drawer full of solid steel, about 20 N with itself (isle)'),
    _metric('panel-floor-sag', PANEL, 'Sag of a full drawer\'s floor', 'endurance', 'mm', 'In the middle of the floor. More than the air under it, and it scrapes on the drawer below.', most=0.6, limit=ISLE + ': the air between two drawers, pitch 49.0 less 48.4',
            predicted=0.12, basis='isle: strip across 82.4 mm, 4.4 thick, 1.96 kg of solid steel, 2300 MPa (Prusament, lowest in-plane figure held): for MINUTES; for years nothing is predicted', ref='floor sag'),
    _metric('panel-floor-stiffness', PANEL, 'Stiffness the floor keeps under long load', 'endurance', 'MPa', 'A floor stays within its 0.6 mm only while the filament keeps this much of its stiffness.', least=477.0, limit='isle: 0.6 mm of sag under a drawer full of solid steel'),
    _metric('panel-layer-life', PANEL, 'Days the filament holds 5 MPa across its layers', 'endurance', 'days', 'The uprights stand: their weakest pull is from layer to layer.', notes='No test of this was found anywhere, so nothing is predicted.'),
    _metric('panel-tipping', PANEL, 'Weight at the front that tips the shelf', 'safety', 'N', 'With all drawers pulled out the shelf must not fall on anybody.', least=0.0, limit='it must stand with all full drawers out and nothing holding it: any extra weight carried counts',
            ref='stands, all out', notes='isle reckons that, with the foot of 40, what holds is 3.29 times what pulls with all four full drawers out, about 7.1 with one of each column or both of one, the load heaped to the front; Dustin\'s design target is 2.5, below 1 it tips; a hand pressing on a drawer is not in it.'),
    _metric('panel-slide', PANEL, 'Pull to open a full drawer', 'performance', 'N', 'Whether a full drawer runs easily on its printed runners, to the end of its way.', most=22.2, limit='the most that accessible use allows (isle, 2026-12-30)', predicted=13.8, basis='isle: a full drawer at the end of its way'),
    _metric('framed-floor-sag', FRAMED, 'Sag of a full drawer\'s floor', 'endurance', 'mm', 'In the middle of the floor. More than the air under it, and it scrapes on the drawer below.', most=0.6, limit=ISLE + ': the air between two drawers', predicted=0.12, basis='as the panel shelf\'s, for minutes', ref='floor sag'),
    _metric('framed-tipping', FRAMED, 'Weight at the front that tips the shelf', 'safety', 'N', 'With all drawers pulled out the shelf must not fall on anybody.', least=0.0, limit='it must stand with all full drawers out and nothing holding it: any extra weight carried counts', ref='stands, all out',
            notes='isle reckons 2.56 times with all six full drawers out, foot 32; Dustin\'s design target is 2.5, below 1 it tips.'),
    _metric('framed-handle', FRAMED, 'Pull a drawer handle stands', 'structural', 'N', 'Before the front plate leaves its dovetail rail.', least=50.0, limit='declared by isle: more than twice what anyone should need (accessible use 22.2 N at most, fingers 18 N by MIL-STD-1472F)', predicted=88.0, basis='isle: the slim bar, the full one 197; margin 2 and a quarter of room already taken off'),
    _metric('panel-lift', PANEL, 'Load the top holds when the shelf is lifted by it', 'safety', 'N', 'Somebody will lift the full shelf by its top.', least=200.0, limit='twice the weight of the shelf with four drawers of steel, 10.1 kg (isle\'s masses)', predicted=580.0,
            basis=_SC + '; two of the four screws carrying, minutes'),
    _metric('panel-drive-time', PANEL, 'Seconds to drive a screw', 'performance', 's', 'Whether dock and sleeve make building the shelf quicker by hand.'),
    _metric('framed-screw-years', FRAMED, 'Pull a screw joint holds for ten years', 'endurance', 'N', 'What the worst screw under the sole may be asked for without giving way in ten years.', least=3.7, limit=ISLE, predicted=41.7, basis=_SC + '; breaking, before margin 2'),
    _metric('tslot-stud-years', TSLOT, 'Pull a post stud holds for ten years', 'endurance', 'N', 'A drawer left out pushes the top up at the rear; the stud holds it down.', least=24.0, limit=ISLE + ': one drawer of a column full of solid steel left fully out', predicted=77.5, basis=_SC + '; breaking, before margin 2'),
    _metric('tslot-slot-pull', TSLOT, 'Pull a bar nut holds in the slot', 'structural', 'N', 'What a rail screw stands when a hand pulls a drawer askew.', least=70.0, limit='isle\'s guess: 50 N sideways on one rail at a drawer fully out', predicted=397.0, basis='mech-slot-joint: MODEL, minutes, before margin and room'),
    _metric('gripper-hold', GRIPPER, 'Grip each finger keeps with the power off', 'safety', 'N', 'Whether a held part stays held when the power fails. Until this is checked the control counts a part as NOT held with the power off (isle, 2027-01-01).', least=16.0,
            limit='what the heaviest tray asks of each finger (econ, sums)', predicted=31.0, basis='sums: worm module 1.25, 22 across, with a dragging disc of 0.10 N m, tip 102 mm from its pivot, down to a worm friction of 0.03; the friction itself is ASSUMED, 0.08 to 0.12'),
    _metric('gripper-drag', GRIPPER, 'Drag of the disc on the worm shaft', 'endurance', 'N m', 'The disc wears and its drag falls; below the limit it is tightened at its nut or renewed.', least=0.05,
            limit='sums: what holds the 16 N a finger that are needed, tip 102 mm from its pivot, down to a worm friction of 0.03', predicted=0.10, basis='as set with the nut; how fast it wears is not known')]


def _test(name, metric, purpose, on, display, procedure, pieces, takes, needs, breaks, status, waits='', speaks='', danger='', replaces='', row='', order=0, notes=''):
    return dict(name='eit-' + name, display_name=display, metric_ref='eim-' + metric, purpose=purpose, done_on=on, speaks_for=speaks, procedure=procedure, pieces=pieces, takes=takes, needs_json=json.dumps(needs), breaks_it=breaks, danger=danger,
                replaces=replaces, row_ref=row, status=status, waits_for=waits, order=order, is_prior=True, provenance_id=PROV, notes=notes)


_RULE = 'MechPrintedScrewRule / mpr-solid-lying'
SEED_TESTS = [
    _test('panel-gap-trial', 'panel-thread-gap', 'measure', 'part', 'Screw in three nuts', 'Turn the M6 screw into the nuts with 2, 3 and 4 notches (gaps 0.2, 0.3, 0.4). Note the smallest gap that turns freely.', 1, 'minutes', ['screw', 'three nuts'], 'no', 'ready',
          speaks='the same printer, filament and files as the shelf', replaces='the 0.3 mm gap', row=_RULE + ', gap_mm'),
    _test('panel-nut-trial', 'panel-nut-push', 'threshold', 'part', 'Nut into the slot block', 'Stand the slot block on a kitchen scale, push a nut in, note the most the scale showed (1 kg = 9.8 N). Then shake it: the nut must stay.', 3, 'minutes', ['slot block', 'square nuts', 'kitchen scale'], 'no', 'ready',
          speaks='the slot is the shelf\'s own', replaces='friction 0.3 and the rib pressed flat at 26.9 MPa'),
    _test('panel-torque', 'panel-screw-torque', 'threshold', 'joint', 'Tighten until it breaks', 'Screw and nut through a printed block. Hang a growing weight from a 100 mm arm on the key (100 g = 0.1 N m) until something gives.', 5, 'an hour', ['4 mm hexagon key', '100 mm arm', 'small weights'], 'yes', 'waiting', BUILT,
          speaks='the same screw, nut and filament', replaces='the whole model of this screw', row='MechPrintedScrewTest'),
    _test('panel-hanging-bars', 'panel-filament-life', 'measure', 'sample', 'Hanging bars', 'Hang flat bars with a 5 x 2 mm neck by one hole, 15 kg from the other. Note day and hour each breaks, and the room\'s temperature. A second set with 10 kg.', 3, 'days to weeks', ['six printed bars', '15 kg and 10 kg',
          'something firm to hang from'], 'yes', 'waiting', BUILT, speaks='the filament only, pulled along its strands: not the shelf\'s joints, layers or shape', danger='the weight drops when a bar breaks: keep feet away, something soft under it',
          replaces='the law of time to break, borrowed from another PLA', row=_RULE, notes='Dustin 2026-12-30: "something I want to wait on until I can prove I can even build it, but as a testing method it sounds good". The bar is drawn.'),
    _test('panel-hanging-bars-standing', 'panel-layer-life', 'measure', 'sample', 'Hanging bars, printed standing', 'As the hanging bars, but printed standing up and with 5 kg.', 3, 'days to weeks', ['three bars printed standing', '5 kg each'], 'yes', 'waiting', BUILT,
          speaks='the filament only, pulled from layer to layer', danger='the weight drops when a bar breaks', replaces='the halving across layers', row=_RULE),
    _test('panel-tip-over', 'panel-tipping', 'threshold', 'whole', 'All drawers out', 'Fill all drawers, pull them all out one after another with a hand ready behind the shelf. If it stands, press on the front edge with a kitchen scale and note at what push the rear lifts.', 1, 'minutes', ['the built shelf', 'weights',
          'kitchen scale'], 'no', 'waiting', BUILT, speaks='the shelf itself', danger='it may tip forward: keep hands and feet clear, do it on the floor'),
    _test('panel-slide-pull', 'panel-slide', 'threshold', 'whole', 'Pull a drawer open', 'Fill a drawer, hook a luggage scale to it, pull slowly. Note the most it shows, five times.', 5, 'minutes', ['the built shelf', 'luggage scale'], 'no', 'waiting', BUILT, speaks='the shelf\'s own runners'),
    _test('framed-handle-pull', 'framed-handle', 'threshold', 'part', 'Pull on a handle', 'Hold a drawer fast, pull its handle straight with a luggage scale to 5 kg.', 2, 'minutes', ['one drawer with its front plate', 'luggage scale'], 'maybe', 'waiting', 'the framed shelf has been built once', speaks='front plate and dovetail as in the shelf'),
    _test('panel-joint-hang', 'panel-screw-years', 'threshold', 'joint', 'A joint under load for months', 'A piece of side and sole joined by one screw and nut as in the shelf; hang 2 kg (20 N, five times the shelf\'s load) from it for as long as you like. Note if and when it gives.', 3, 'months', ['three joints', '2 kg each'], 'maybe', 'waiting',
          BUILT, speaks='the joint itself, at five times its load so that months say something about years', danger='the weight may drop', replaces='the ten-year figure of the model', notes='Enter the load as the value, "stopped" while it still hangs.'),
    _test('panel-drawer-front', 'panel-drawer-load', 'threshold', 'whole', 'Weight on an open drawer', 'Pull one empty drawer right out, load its front edge half a kilo at a time to 4 kg. Hold the shelf down. Look for cracks, rubbing, a leaning drawer.', 1, 'half an hour', ['the built shelf', '4 kg in small weights'], 'maybe', 'waiting', BUILT,
          speaks='the shelf itself', danger='the shelf may tip forward: hold it', replaces='isle\'s and my sums for groove, rail and soles'),
    _test('panel-floor-month', 'panel-floor-sag', 'threshold', 'sub-assembly', 'A full drawer for a month', 'Rest a drawer on its grooves and fill it evenly with 2 kg. Measure how far the middle of its floor hangs down at once, after a day, a week, a month. Enter the last.', 1, 'a month', ['one drawer', '2 kg', 'calliper'], 'no',
          'waiting', BUILT, speaks='the drawer itself, for a month'),
    _test('panel-bar-sag', 'panel-floor-stiffness', 'measure', 'sample', 'A bar on two rests', 'Lay a bar 110 x 10 x 4 mm, its 4 mm upright, on two rests 82 mm apart, hang 0.5 kg from its middle. Note the sag d after a minute, an hour, a day, a week, a month. Stiffness in MPa = 1056 / d (mm).', 2, 'a month', ['two bars, one printed flat, one printed on edge',
          '0.5 kg', 'calliper'], 'no', 'waiting', BUILT, speaks='the filament only, at a stress like the floor\'s', replaces='nothing held: no figure for years of load was found', order=1),
    _test('framed-floor-month', 'framed-floor-sag', 'threshold', 'sub-assembly', 'A full drawer for a month', 'As the panel shelf\'s, with a drawer of this shelf.', 1, 'a month', ['one drawer', '2 kg', 'calliper'], 'no', 'waiting', 'the framed shelf has been built once', speaks='the drawer itself, for a month'),
    _test('framed-tip-over', 'framed-tipping', 'threshold', 'whole', 'All drawers out', 'As the panel shelf\'s.', 1, 'minutes', ['the built shelf', 'weights', 'kitchen scale'], 'no', 'waiting', 'the framed shelf has been built once', speaks='the shelf itself',
          danger='it may tip forward: keep hands and feet clear, do it on the floor'),
    _test('panel-lift-full', 'panel-lift', 'threshold', 'whole', 'Lift it full by its top', 'Fill all drawers, 20 kg in all. Lift the shelf by its top just off the table, hold ten seconds, set it down. Look at the four top screws.', 1, 'minutes', ['the built shelf', 'weights', 'a second person'], 'maybe', 'waiting', BUILT,
          speaks='the shelf itself', danger='it may come apart: lift it a finger\'s breadth only, over something soft'),
    _test('panel-drive-trial', 'panel-drive-time', 'measure', 'whole', 'Free hand, sleeve, dock', 'Drive ten screws each way, ways mixed: free hand, drill sleeve in the bare socket, sleeve in the dock. Note seconds, tries, screws gone crooked.', 30, 'an hour', ['jig plate', 'dock', 'drill sleeve', 'hand drill'], 'no', 'waiting',
          'the nut test has passed and jig plate, dock and sleeve are printed', speaks='the shelf\'s own soles and screws'),
    _test('framed-joint-hang', 'framed-screw-years', 'threshold', 'joint', 'The panel shelf\'s joint test counts here too', 'The joint is the same as the panel shelf\'s: enter its result here as well.', 3, 'months', ['see eit-panel-joint-hang'], 'maybe', 'idea', BUILT, speaks='the same screw, nut and thicknesses'),
    _test('tslot-stud-hang', 'tslot-stud-years', 'threshold', 'joint', 'A stud under load for months', 'An M8 stud with a nut at each end through two short blocks; hang 5 kg (50 N, twice its load) from it. Note if and when it gives.', 3, 'months', ['three studs with nuts', '5 kg each'], 'maybe', 'idea', 'the T-slot shelf has been built once',
          speaks='the stud and its nuts', danger='the weight may drop'),
    _test('tslot-slot-pull', 'tslot-slot-pull', 'threshold', 'joint', 'Pull a bar nut out of its slot', 'A 60 mm piece of post, a bar nut, one screw; pull with a luggage scale until 10 kg.', 3, 'minutes', ['pieces of post', 'bar nuts', 'luggage scale'], 'maybe', 'idea', 'the T-slot post has been printed', speaks='post, nut and screw as in the shelf',
          replaces='the lips\' sums'),
    _test('gripper-hold-greased', 'gripper-hold', 'threshold', 'sub-assembly', 'Weight on a finger, power off, freshly greased', 'Close the fingers on nothing, switch the power off. Hang 4 kg on the tip of one finger so that it pulls the finger open; the two are geared together, so this is 20 N on each. Mark where the finger stands. After an hour see whether it moved. If it held, enter 20 and "stopped"; if not, take weight off until it holds and enter kg x 9.8 / 2. In any case go on afterwards with more weight, half a kilo at a time to 10 kg, and note the smallest at which the fingers begin to slip: it gives the worm\'s real friction, and so how far the disc may wear.', 3, 'three hours', ['the built hand', '4 kg in small weights', 'cord', 'grease'], 'no', 'waiting', 'the gripper has been built',
          speaks='the hand itself, at its most slippery', danger='the weight may drop: something soft under it', replaces='the assumed friction of the worm', order=1),
    _test('gripper-hold-shaken', 'gripper-hold', 'threshold', 'sub-assembly', 'The same, shaken', 'As the greased test, still greased. While the weight hangs, tap the hand with a rubber mallet once a second for a minute, then run the arm\'s other joints for ten minutes. Shaking is what makes a worm creep.', 3, 'an hour',
          ['the built hand', '4 kg in small weights', 'cord', 'rubber mallet'], 'no', 'waiting', 'the gripper has been built', speaks='the hand itself, shaken by hand, not by years of work', danger='the weight may drop: something soft under it', order=2),
    _test('gripper-drag-check', 'gripper-drag', 'threshold', 'part', 'Turn the worm shaft with a small weight', 'Worm out of mesh. Hang a growing weight from a 50 mm arm on the worm shaft until it turns steadily (100 g = 0.05 N m). Do it new, cold and warm, and again after every thousand grips.', 3, 'minutes', ['50 mm arm', 'small weights'], 'no',
          'waiting', 'the gripper has been built', speaks='the disc itself', replaces='the drag as reckoned from the spring')]
SEED_READINGS = []

TABLES = {'EngineeredItemMetric': SEED_METRICS, 'EngineeredItemTest': SEED_TESTS, 'EngineeredItemTestReading': SEED_READINGS}
ANALYSES = [
    ('eit-product-tests', 'product_tests', {'item': 'EngineeredItem, one product (blank = all that have metrics)', 'purpose': 'measure | threshold (blank = both)', 'status': 'idea | planned | waiting | ready | running | done | dropped'},
     'What can be tested of a product, what each metric must reach, what is only predicted, which tests measure a value and which check a limit, and how each stands.'),
    ('eit-test-card', 'test_card', {'test': 'EngineeredItemTest'}, 'One test ready to be done: its question, what to do, what it needs and what to write down; and what its results say so far.')]
