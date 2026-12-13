"""
@module mech_axis_specs.objects.axis.MechLockKind

Row class MechLockKind of the mech_axis_specs module (arc mas-7), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechLockKind(treeObject):
    """What it is:
    ONE KIND OF LOCK THAT HOLDS A LIFTED LOAD SO THE ACTUATOR CARRIES NOTHING (D-mas-9, Dustin 2026-12-12: "locking
    mechanisms allow them to hold it and use less expensive systems to move it horizontally"). holds_by is form
    (a pin, pawl or hook takes the load by its shape) or friction (a brake, wedge or self-locking thread). fail_safe
    says how the kind is made to engage with no power (D-mas-10). checks lists what mas-lock-check derives for it
    and derivation is 'derived' or 'owed'. geometry_keys names the geometry_json keys a MechLockDesign of this kind
    must give."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', holds_by: str = 'form', fail_safe: str = '',
                 checks_json: str = '[]', geometry_keys_json: str = '[]', derivation: str = 'owed',
                 failure_modes_json: str = '[]', is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name
        self.display_name = display_name
        self.holds_by = holds_by
        self.fail_safe = fail_safe
        self.checks_json = checks_json
        self.geometry_keys_json = geometry_keys_json
        self.derivation = derivation
        self.failure_modes_json = failure_modes_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
