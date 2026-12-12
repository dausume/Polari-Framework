"""
@module maker_kits.objects.kit.KitGripOption

Row class KitGripOption of the maker_kits module (arc kit-1e), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class KitGripOption(treeObject):
    """What it is:
    A GRIP FEATURE A KIT CONTAINER CAN CARRY so robot and human hands can take it (D-kit-7): a front hook slot for a
    side drawer, a pinch block or a bail for a top-lift tray, and a fiducial face with lead-ins on every container.
    access_mode says which access it serves (D-kit-9: side-drawer | top-lift | all); dims_json the design dimensions;
    handlers_json, per KitHandler, whether that handler can use it (yes | no | unknown, from finger size and jaw span);
    status says it is proposed, not yet printed or tested."""

    @treeObjectInit
    def __init__(self, name: str = '', label: str = '', access_mode: str = '', use: str = '', dims_json: str = '{}',
                 needs_json: str = '{}', handlers_json: str = '{}', basis: str = '', status: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: grip-<slug>
        self.label = label
        self.access_mode = access_mode
        self.use = use
        self.dims_json = dims_json
        self.needs_json = needs_json
        self.handlers_json = handlers_json
        self.basis = basis
        self.status = status
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
