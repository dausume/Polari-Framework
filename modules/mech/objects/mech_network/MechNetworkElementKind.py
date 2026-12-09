"""
@module mech.objects.mech_network.MechNetworkElementKind
Row class MechNetworkElementKind of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechNetworkElementKind(treeObject):
    """A kind of element in a MECHANICAL NETWORK (arc mns, Dustin 2026-12-08: a circuit-diagram equivalent for
    mechanical systems). Each kind carries its bond-graph role, so every network converts to a state-space model:
      I   inertia (mass, rotor)             C   compliance (belt / screw stretch, spring)
      R   resistance (friction, losses)     Se  effort source (motor torque, gravity)
      TF  transformer (reducer, belt, screw, CoreXY coupler: v_out = sum gain x v_in)
      GY  gyrator (the motor's electrical -> mechanical link)
      constraint  a guide (keeps the node on its axis; no equation)    ground  the frame
    symbol_key names the drawn symbol; a mech drive kind maps to it through mech_drive_ref."""

    @treeObjectInit
    def __init__(self, name='', display_name='', bond_role='', symbol_key='', domain='', mech_drive_ref='', params_doc_json='{}', part_groups_json='[]', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: I | C | R | Se | Sf | TF | GY | constraint | ground
        self.bond_role = bond_role
        self.symbol_key = symbol_key
        #: mech-rotary | mech-translational | electrical | any
        self.domain = domain
        #: the MechDriveKind this element draws (reducers, belts, screws), '' otherwise
        self.mech_drive_ref = mech_drive_ref
        self.params_doc_json = params_doc_json
        #: the MechNetworkPartGroup keys this kind belongs to (the drawing's part filter dims everything else)
        self.part_groups_json = part_groups_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
