"""
@module composition.objects.joining.JoinRequirement

Row class JoinRequirement of the composition module (arc join).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JoinRequirement(treeObject):
    """What it is: ONE REAL JOINT to be judged: the InterfaceDefinition it realises, its form, thicknesses, materials, the
    tolerance stacks that give its worst-case gap and mismatch, its duty, and the standards that govern it."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 interface_ref: str = '',
                 joint_form: str = '',
                 geometry_json: str = '{}',
                 fit_up_json: str = '{}',
                 material_group_a: str = '',
                 material_group_b: str = '',
                 material_facts_json: str = '{}',
                 process_refs_json: str = '[]',
                 governing_source_refs_json: str = '[]',
                 required_life_json: str = '{}',
                 duty_json: str = '{}',
                 weld_details_json: str = '[]',
                 consequence: str = '',
                 source: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.interface_ref = interface_ref  #: composition InterfaceDefinition (or empty while exploring)
        self.joint_form = joint_form  #: JOINT_FORMS
        self.geometry_json = geometry_json  #: {'t_a_mm', 't_b_mm', ...}
        self.fit_up_json = fit_up_json  #: {'gap_mm': {'low','high'} | {'stack_ref': TolStack name}, 'mismatch_mm': ..., 'peaking_deg': ...}
        self.material_group_a = material_group_a  #: MATERIAL_GROUPS
        self.material_group_b = material_group_b
        self.material_facts_json = material_facts_json  #: {'carbon_equivalent': {'value': 0.4, 'source': '...'}}
        self.process_refs_json = process_refs_json  #: processes to try; [] = all
        self.governing_source_refs_json = governing_source_refs_json  #: the standards this machine is held to; the others are still judged and shown
        self.required_life_json = required_life_json  #: this machine's own life: {'repeats': times the duty is done} or {'cycles': total}, 'basis'
        self.duty_json = duty_json  #: one pass of the duty: {'blocks': [{'n', 'max_mpa', 'min_mpa'}] (nominal stress beside the weld, tension +), 'throat_blocks': [...] (on the weld throat), 'direction': LOAD_DIRECTIONS, 'source'}
        self.weld_details_json = weld_details_json  #: the fatigue details this joint IS, e.g. ['is1024:f3']; [] = not decided
        self.consequence = consequence  #: IS 15728 Annex D category A | B | C; '' = not stated
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
