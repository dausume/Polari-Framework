"""
@module mech.objects.mech_network._shared

arc mns (Dustin 2026-12-08): MECHANICAL NETWORKS, the circuit-diagram equivalent for mechanical systems. Rulings:
  - combine the notations as recommended: rows typed by bond-graph role (so a network IS a state-space model), drawn
    with kinematic-diagram style symbols, generated from the gantry / drivetrain rows (never drawn by hand);
  - "multiple reference plane views, each from above, so we can split the diagram into multiple levels";
  - "we should be able to tell the angle they are at in the z-axis despite it being flat and/or shortened due to
    angle in the planar view".
Everything mech-prefixed (mech-prefix naming rule).
"""
import json

PROV = 'mns-0'
BOND_ROLES = ('I', 'C', 'R', 'Se', 'Sf', 'TF', 'GY', 'constraint', 'ground')
NODE_DOMAINS = ('mech-rotary', 'mech-translational', 'electrical', 'ground')
#: an element or axis steeper than this (deg) is drawn as dashed + labelled with its z-angle and true length
MECH_SCHEMATIC_ANGLE_LABEL_MIN_DEG = 1.0
#: a vector whose plan (top-view) length is below this fraction of its true length is drawn end-on (up / down mark)
MECH_SCHEMATIC_END_ON_FRACTION = 0.02


#: kinds of mechanical part a drawing can be filtered to (key -> display, description)
MECH_PART_GROUPS = [
    ('motors', 'Motors', 'electric motors and their rotors'),
    ('reducers', 'Reducers', 'mechanical speed reducers: planetary, cycloidal, strain-wave, spur, worm, belt, capstan'),
    ('linear-drives', 'Linear drives', 'rotary-to-linear drives: belts on pulleys, lead and ball screws, CoreXY coupler'),
    ('transmission', 'Whole transmission', 'every transformer between the motor and the load (reducers + linear drives)'),
    ('inertias', 'Inertias', 'everything with mass or rotational inertia'),
    ('compliances', 'Compliances', 'what stretches: belts, screws (springs)'),
    ('losses', 'Losses and friction', 'friction / damping elements'),
    ('guides', 'Guides', 'linear guides (constraints)'),
    ('loads', 'Loads', 'the moved mass and gravity'),
    ('sources', 'Sources', 'what puts effort in: motor torque, gravity'),
]
_GROUPS = {
    'stepper-motor': ['motors', 'sources'], 'rotor-inertia': ['motors', 'inertias'],
    'belt-pulley': ['linear-drives', 'transmission'], 'lead-screw': ['linear-drives', 'transmission'],
    'ball-screw': ['linear-drives', 'transmission'], 'corexy-coupler': ['linear-drives', 'transmission'],
    'belt-stretch': ['compliances'], 'screw-stretch': ['compliances'], 'mass': ['inertias', 'loads'],
    'guide-friction': ['losses'], 'linear-guide': ['guides'], 'gravity': ['loads', 'sources'], 'ground': [],
}


def _kind(key, display, role, symbol, domain, drive='', params=None):
    return dict(name='mech-el:' + key, display_name=display, bond_role=role, symbol_key=symbol, domain=domain,
                mech_drive_ref=drive, params_doc_json=json.dumps(params or {}),
                part_groups_json=json.dumps(_GROUPS.get(key, ['reducers', 'transmission'])), is_prior=True,
                provenance_id=PROV)


SEED_MECH_NETWORK_ELEMENT_KINDS = [
    _kind('stepper-motor', 'Stepper motor (electrical -> rotary)', 'GY', 'motor', 'mech-rotary',
          params={'torque': "'input': the pull-out curve of motor_ref is the torque limit"}),
    _kind('rotor-inertia', 'Rotor inertia', 'I', 'rotor', 'mech-rotary', params={'J_kg_m2': 'rotor inertia'}),
    _kind('planetary', 'Planetary reducer', 'TF', 'reducer-planetary', 'mech-rotary', 'mech-drive:planetary',
          params={'ratio': 'in / out speed', 'efficiency': 'power out / in'}),
    _kind('cycloidal', 'Cycloidal reducer', 'TF', 'reducer-cycloidal', 'mech-rotary', 'mech-drive:cycloidal'),
    _kind('strain-wave', 'Strain-wave reducer', 'TF', 'reducer-strain-wave', 'mech-rotary', 'mech-drive:strain-wave'),
    _kind('spur-gear-train', 'Spur / helical gear train', 'TF', 'reducer-spur', 'mech-rotary',
          'mech-drive:spur-gear-train'),
    _kind('worm', 'Worm reducer', 'TF', 'reducer-worm', 'mech-rotary', 'mech-drive:worm'),
    _kind('belt-reduction', 'Belt reduction', 'TF', 'reducer-belt', 'mech-rotary', 'mech-drive:belt-reduction'),
    _kind('capstan', 'Capstan reduction', 'TF', 'reducer-capstan', 'mech-rotary', 'mech-drive:capstan'),
    _kind('belt-pulley', 'Timing belt on a pulley (rotary -> linear)', 'TF', 'pulley-belt', 'mech-translational',
          'mech-drive:belt-linear', {'terms': 'belt speed = (teeth x pitch / 2 pi) x shaft speed'}),
    _kind('lead-screw', 'Lead screw (rotary -> linear)', 'TF', 'screw-lead', 'mech-translational',
          'mech-drive:lead-screw', {'terms': 'nut speed = (lead / 2 pi) x shaft speed'}),
    _kind('ball-screw', 'Ball screw (rotary -> linear)', 'TF', 'screw-ball', 'mech-translational',
          'mech-drive:ball-screw'),
    _kind('corexy-coupler', 'CoreXY belt coupler (two belts -> X and Y)', 'TF', 'coupler-corexy',
          'mech-translational', params={'terms': 'x = (a + b) / 2, y = (a - b) / 2'}),
    _kind('belt-stretch', 'Belt stretch (compliance)', 'C', 'spring', 'mech-translational', params={'k_n_m': ''}),
    _kind('screw-stretch', 'Screw axial stretch (compliance)', 'C', 'spring', 'mech-translational',
          params={'k_n_m': 'E A / L at the root diameter'}),
    _kind('mass', 'Moving mass', 'I', 'mass', 'mech-translational', params={'m_kg': ''}),
    _kind('guide-friction', 'Guide friction', 'R', 'damper', 'mech-translational', params={'c_n_s_m': ''}),
    _kind('linear-guide', 'Linear guide (constraint)', 'constraint', 'guide', 'mech-translational',
          params={'guide_ref': 'MechLinearGuideKind'}),
    _kind('gravity', 'Gravity load', 'Se', 'gravity', 'mech-translational', params={'force_n': '-m g along +z'}),
    _kind('ground', 'Frame (ground)', 'ground', 'ground', 'any'),
]

SEED_MECH_PART_GROUPS = [dict(name='mech-part:' + k, display_name=d, description=t, order=i, is_prior=True,
                              provenance_id=PROV) for i, (k, d, t) in enumerate(
    [('all', 'Everything', 'no filter: every element at full strength')] + MECH_PART_GROUPS)]

#: behaviour views (key, display, what it shows)
MECH_SCHEMATIC_VIEW_KINDS = [
    ('structure', 'Structure', 'what is connected to what: the kinematic symbols, levels and z-angles'),
    ('motion', 'Motion', 'how far each node moves for one motor revolution (the speed ratios through every '
                         'transformer), compliances taken as rigid'),
    ('force-flow', 'Force flow', 'the torque / force each node carries at the motor\'s lowest-speed pull-out torque, '
                                 'after each transformer\'s efficiency; line weight grows with it'),
    ('inertia', 'Inertia', 'where the moving inertia sits, every mass and rotor reflected to the motor shaft, as a '
                           'share of the total'),
    ('modes', 'Stiffness and modes', 'the springs with their stiffness, the natural frequencies, and the lowest '
                                     'mode\'s shape (how far each coordinate moves, scaled to the largest)'),
    ('losses-loads', 'Losses and loads', 'efficiencies of every transformer and the chain product, friction, gravity '
                                         'and the moved mass'),
    ('basis', 'Value basis', 'where every value came from: cited, measured, derived, stated, knob, estimate or '
                             'undetermined (a gap)'),
]
SEED_MECH_SCHEMATIC_VIEW_KINDS = [dict(name='mech-view-kind:' + k, display_name=d, description=t, order=i,
                                       is_prior=True, provenance_id=PROV)
                                  for i, (k, d, t) in enumerate(MECH_SCHEMATIC_VIEW_KINDS)]
