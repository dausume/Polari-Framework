"""
@module mech_fasteners.objects.fastener.MechBitHolder

Row class MechBitHolder of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechBitHolder(treeObject):
    """A DEVICE THAT HOLDS A BIT: what shanks it takes, how it grips them, and what is known of how hard. Dustin 2026-12-30: "we
    also need the opposite, which is ways to grab these bits in devices. So we need to define the devices that hold these bits
    and use them as well." A robot's head, a hand driver and a milling spindle each name one of these."""

    @treeObjectInit
    def __init__(self, name='', display_name='', grips='', tightened_by='', takes_json='[]', depth_mm=None,
                 clamp_json='{}', friction=None, measured_json='[]', material_ref='', material_condition='',
                 runout_mm=None, uses_json='[]', changed_by_machine='', dim_sources_json='{}',
                 not_stated_json='[]', source='', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: form (flats in a socket) | friction (jaws, collet) | set-screw | key
        self.grips = grips
        #: how a person or a machine closes it, in words: 'push in', 'chuck key', 'nut and two wrenches'
        self.tightened_by = tightened_by
        #: [{shape, min_mm, max_mm, needs: groove | flat | keyway | empty}]
        self.takes_json = takes_json
        #: how deep it grips the shank, mm
        self.depth_mm = depth_mm
        #: what closes it: radial_n (sum of the radial forces); or nut_torque_nm (or key_torque_nm, key_ratio,
        #: key_efficiency) with nut_d_mm, nut_pitch_mm, nut_face_mean_d_mm, taper_half_deg; screw_force_n, or
        #: screw_torque_nm with screw_d_mm, screw_pitch_mm, screw_point_mean_d_mm; detent_n (axial, of a ball, ring or magnet)
        self.clamp_json = clamp_json
        #: between shank and jaws; None = not stated
        self.friction = friction
        #: [{shape, size_mm, torque_nm, pull_n, basis}]: grips measured by someone; they go before anything worked out
        self.measured_json = measured_json
        self.material_ref = material_ref
        self.material_condition = material_condition
        #: how far the bit's axis may be off, mm
        self.runout_mm = runout_mm
        #: what it is used for, in words
        self.uses_json = uses_json
        #: yes | no | unknown: can a robot or a tool changer swap the bit without a hand
        self.changed_by_machine = changed_by_machine
        self.dim_sources_json = dim_sources_json
        self.not_stated_json = not_stated_json
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
