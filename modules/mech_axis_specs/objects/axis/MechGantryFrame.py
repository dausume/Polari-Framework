"""
@module mech_axis_specs.objects.axis.MechGantryFrame

Row class MechGantryFrame of the mech_axis_specs module (gan-2), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechGantryFrame(treeObject):
    """What it is:
    THE COLUMN AN ARM RIDES UP AND DOWN ON, and what carries that column along a bench. layout: 'hung' (the column hangs from
    a beam overhead, the beam lies on posts) or 'standing' (the column stands on a carriage on floor rails, its foot taken as
    fixed). The gantry moves, locks, and only then the arm works (Dustin 2026-12-31), so it is judged LOCKED, with the arm
    working: how far the hand gives way when it pulls a drawer and when the arm swings its own weight from one side to the
    other, and whether column, beam and posts bear an arm that sticks and pushes with all it has.
    column_json / beam_json / post_json: square closed boxes {outer_mm, wall_mm (what counts), made_wall_mm (what is glued up,
    for the weight)}; beam and posts only when hung. geometry_json: {shoulder_low_mm, shoulder_high_mm, beam_z_mm, posts_apart_mm,
    hand_below_mm (hung: how far below the shoulder the hand pulls), wheels_along_mm (hung: between the carriage's wheels on the beam), posts_held_mm (hung, may be left
    out: up to this height the bench's frame holds the posts), block_along_mm, block_across_mm}. material_json: {e_mpa, g_mpa, bend_mpa, shear_mpa, kg_m3, basis}. loads_json: {pull_n,
    stuck_n, swing_nm, reach_mm, lifted_kg, counterweight_kg, basis}. give_mm: how far the hand may give way at most.
    mas-gantry-frame writes status and result_json."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', layout: str = 'hung', lift_spec_ref: str = '', lock_ref: str = '',
                 column_json: str = '{}', beam_json: str = '{}', post_json: str = '{}', geometry_json: str = '{}', material_json: str = '{}',
                 loads_json: str = '{}', give_mm: float = 3.0, status: str = 'unchecked', result_json: str = '{}', is_prior: bool = True,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.layout = layout
        self.lift_spec_ref = lift_spec_ref
        self.lock_ref = lock_ref
        self.column_json = column_json
        self.beam_json = beam_json
        self.post_json = post_json
        self.geometry_json = geometry_json
        self.material_json = material_json
        self.loads_json = loads_json
        self.give_mm = give_mm
        self.status = status
        self.result_json = result_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
