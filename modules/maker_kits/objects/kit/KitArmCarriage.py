"""
@module maker_kits.objects.kit.KitArmCarriage

Row class KitArmCarriage of the maker_kits module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class KitArmCarriage(treeObject):
    """WHERE THE ARM THAT SERVES A BENCH MAY STAND: every place its plate can be LOCKED at, and which way it faces. The carriage moves, locks, and only then the arm works (Dustin 2026-12-31). kit-storage-search judges a bench from these places,
    and from no other. What carries it is a MechGantryFrame; a fixed arm is a carriage that never moves."""

    @treeObjectInit
    def __init__(self, name='', display_name='', frame_ref='', before_edge_mm=0.0, heights_from='floor', heights_mm_json='[]', along_step_mm=0.0, over_end_mm=0.0, runs='up', mountings_json='[]', cabinets_level=False, tray_json='{}', along_spec_ref='', lift_spec_ref='', lock_s=1.0, attached_to='', serves='', column_json='[]', beam_json='[]', lift_top_mm=0.0, basis='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: MechGantryFrame (mech_axis_specs) that carries it; empty = none worked out
        self.frame_ref = frame_ref
        #: the plate's middle before (+) or behind (-) the front edge of the top
        self.before_edge_mm = before_edge_mm
        #: floor | top: what the heights are measured from
        self.heights_from = heights_from
        #: JSON list: the heights of the plate's middle it can be locked at
        self.heights_mm_json = heights_mm_json
        #: a place to lock every so many mm along the bench; 0 = it does not move along, one place in the middle
        self.along_step_mm = along_step_mm
        #: how far it may run past either end of the bench
        self.over_end_mm = over_end_mm
        #: up | along: the way of the beam or column right behind the plate, which the arm must keep clear of
        self.runs = runs
        #: JSON list of [[x, y, z] the plate faces, which of the four ways round 0..3]; the first that serves most is taken, one for the whole bench
        self.mountings_json = mountings_json
        #: the cabinets stand level with the top's front edge; the bench is then fastened to the floor against open drawers
        self.cabinets_level = cabinets_level
        #: JSON: a tray that rides with the arm: at_mm = its nearest corner from the plate's middle [the way the plate faces, away from the bench, up], size_mm = [along, across, wall], most_kg it may hold, own_kg with its fork, stand = where the gantry changes a full one (levels_mm of two shelves over the floor, lift_off_mm, out_mm), or deliver = it is set on the top of the bench, on the bench's marked place (KitTrayPlace), by a fork that slides in (lift_off_mm, park_levels_mm of two shelves on the bench's end, park_beyond_end_mm, things_high_mm, slide_mm_s, slide_m_s2); {} = none, things are put down on the top
        self.tray_json = tray_json
        #: MechAxisSpec rows whose speed and acceleration the carriage runs at; empty = its way is not timed
        self.along_spec_ref = along_spec_ref
        self.lift_spec_ref = lift_spec_ref
        #: unlocking and locking again, both pins together, s
        self.lock_s = lock_s
        #: bench: fixed to the workbench itself | room: a frame of its own over one or several benches
        self.attached_to = attached_to
        #: what it is for, in words
        self.serves = serves
        #: JSON: boxes [[x, x], [y, y], [z, z]] of its own column: x the way the plate faces and y from the plate's middle, z from the floor. An open drawer must miss them
        self.column_json = column_json
        #: JSON [[y, y], [z, z]]: its beam over the arm, y before the edge of the top, z from the floor
        self.beam_json = beam_json
        #: the highest the plate's middle goes; above heights_mm only to hand trays over
        self.lift_top_mm = lift_top_mm
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
