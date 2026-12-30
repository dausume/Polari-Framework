"""
@module mech_pulleys.objects.arm.MechArmDefinition

Row class MechArmDefinition of the mech_pulleys module, one class per file. Arc mpl (Dustin 2026-12-28: "arm-samplings
of the arm at all angles it is meant to be capable of"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechArmDefinition(treeObject):
    """THE MECHANICAL SKELETON OF ONE ARM, as far as statics needs it: a chain of turning joints (where each sits on
    the link before it, the axis it turns about, how far it turns) and the links between them (mass and where the
    mass sits). Enough to place every link at a set of joint angles and to work out what weight puts on each joint.
    It is NOT the robot model: control, collision shapes, dynamics and simulation belong to the robotics side (isle),
    which may replace the samples made from this row with its own."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', joints_json='[]', links_json='[]', tip_json='{}',
                 gravity_json='{}', payload_json='{}', source_json='{}', is_prior=True, provenance_id='', notes='',
                 manager=None):
        #: 'mecharm-<maker>-<model>'.
        self.name = name
        self.display_name = display_name
        self.description = description
        #: base to tip: [{name, parent, child, origin_m [x, y, z] and rpy_rad in the parent link's frame, axis
        #: [x, y, z], lower_rad, upper_rad, effort_nm, velocity_rad_s}].
        self.joints_json = joints_json
        #: [{name, mass_kg, com_m [x, y, z] in the link's own frame}]; mass None = the source states none.
        self.links_json = links_json
        #: {link, at_m [x, y, z], basis}: where a carried load hangs.
        self.tip_json = tip_json
        #: {direction [x, y, z] in the base frame, g_m_s2, basis}: which way is down for this arm as mounted.
        self.gravity_json = gravity_json
        #: {kg, basis}: the load carried at the tip when a sample asks for none (kg None = not stated).
        self.payload_json = payload_json
        #: {repo, commit, licence, files, read}.
        self.source_json = source_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
