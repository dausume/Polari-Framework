"""
@module mech_axis_specs.objects.axis.MechMotionSpec

Row class MechMotionSpec of the mech_axis_specs module (arc mas-1), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechMotionSpec(treeObject):
    """What it is:
    WHAT ONE LINEAR AXIS MUST MOVE, AS RANGES, before any part is chosen (Dustin 2026-12-12: "define abstract
    schematics of linear rails and pulleys and belts meant to move particular things with particular ranges of
    forces"). Every load is a {min, max} range: the moving mass (kg), the process force along the axis (N; negative
    assists the motion), the force pressing across the guide (N), and the guide friction coefficient (blank max = a
    stated gap, never a default). incline_deg is 0 for horizontal and 90 for vertical. com_offset_mm_json is where
    the payload's centre of mass sits from the carriage centre: along the axis, lateral, and height above the guide.
    Motion: travel, peak speed and peak acceleration. duty_json: strokes per minute (one stroke = there and back) and
    hours per day. life_h must be at least the one-week continuous bar (168 h). Read by mas-derive."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', what_moves: str = '', mass_kg_json: str = '{}',
                 process_force_N_json: str = '{}', normal_force_N_json: str = '{}', guide_friction_json: str = '{}',
                 incline_deg: float = 0.0, com_offset_mm_json: str = '{}', travel_mm: float = 0.0,
                 speed_max_mm_s: float = 0.0, accel_max_m_s2: float = 0.0, duty_json: str = '{}',
                 life_h: float = 168.0, is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name
        self.display_name = display_name
        self.what_moves = what_moves
        self.mass_kg_json = mass_kg_json
        self.process_force_N_json = process_force_N_json
        self.normal_force_N_json = normal_force_N_json
        self.guide_friction_json = guide_friction_json
        self.incline_deg = incline_deg
        self.com_offset_mm_json = com_offset_mm_json
        self.travel_mm = travel_mm
        self.speed_max_mm_s = speed_max_mm_s
        self.accel_max_m_s2 = accel_max_m_s2
        self.duty_json = duty_json
        self.life_h = life_h
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
