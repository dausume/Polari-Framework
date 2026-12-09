"""
@module materialsScience.solenoid_assembly_frame

SolenoidAssemblyFrame (swa-4): one drawn group of ONE frame of a solenoid winding-assembly replay
(materialsScience.solenoid_winding_assembly). Written by msci-solenoid-winding-assembly, never seeded.

Rows are grouped, one binding per group: 'rigid-3d' (every frame: the rigid parts as swept sectors at their poses,
the hand bobbins and the caption; display:assembly-sectors), 'coil-<k>-3d' / 'lead-<k>-3d' (wire k's wound coil and
its free ends or leads; display:wire-tube) and the 2-D section groups 'core-2d', 'shell-2d', 'liquid-2d',
'copper-<k>-2d' (display:section-polygon rings on the plane theta = 45 deg). A group gets a row only on the frames
where it changes; the viewer shows, per binding, the latest row whose time <= the scrubber time; time = the frame index. operation_ref names the RoutingOperation the frame belongs to.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class SolenoidAssemblyFrame(treeObject):
    """One group of one frame of a winding-assembly replay."""

    @treeObjectInit
    def __init__(self, name='', simulation_run_ref='', step=0, time=0.0, group='', operation_ref='', unit='',
                 caption='', display_name='', color='', x_m=0.0, y_m=0.0, z_m=0.0, section_x_m=0.0, section_y_m=0.0,
                 display_json='{}', checks_json='[]', checks_ok=True, manager=None):
        self.name = name
        #: the replay's SimulationRun (run-scope filter)
        self.simulation_run_ref = simulation_run_ref
        #: frame index; time = the same number (the scrubber)
        self.step = step
        self.time = time
        #: the drawn group (one binding each): rigid-3d, coil-<k>-3d, lead-<k>-3d, core-2d, shell-2d, liquid-2d, copper-<k>-2d
        self.group = group
        #: RoutingOperation this frame illustrates, its unit (sub-assembly) and the caption shown
        self.operation_ref = operation_ref
        self.unit = unit
        self.caption = caption
        self.display_name = display_name
        self.color = color
        #: the object's position: 0 (payloads are absolute, metres)
        self.x_m = x_m
        self.y_m = y_m
        self.z_m = z_m
        self.section_x_m = section_x_m
        self.section_y_m = section_y_m
        #: renderer payload (assemblySectors / wireTube for 3-D; sectionPolygons for 2-D)
        self.display_json = display_json
        #: the frame's wire-state checks (length, bend radius, solids, bobbins) and their verdict
        self.checks_json = checks_json
        self.checks_ok = checks_ok
