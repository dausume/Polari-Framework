"""
@module openmachines.objects.open_design.OpenDesignFile

Row class OpenDesignFile of the openmachines module (arc ose, ose-4).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OpenDesignFile(treeObject):
    """What it is: ONE REFERENCE CAD FILE of an open design (D-ose-2: OSE's FreeCAD and CAD files are used directly
    as reference geometry, with the source recorded). A POINTER, never the bytes: where it came from (repo + commit,
    or wiki file page), its sha1 and size, its path inside the reference store, and what was measured on it (FreeCAD
    1.1.4 for FCStd: whether it opens, objects failing recompute, top-level solids, invalid shapes, bounding box;
    triangle count for STL). The store's location is a deployment setting; `store_path` is relative to it."""

    @treeObjectInit
    def __init__(self, name: str = '', project_ref: str = '', file_name: str = '', fmt: str = '', origin: str = '',
                 origin_url: str = '', repo: str = '', commit: str = '', store_path: str = '', sha1: str = '',
                 bytes: int = -1, licence: str = '', assess_state: str = '', objects: int = -1,
                 error_objects: int = -1, top_solids: int = -1, invalid_shapes: int = -1, bbox_mm_json: str = '[]',
                 triangles: int = -1, measured_with: str = '', is_prior: bool = False, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name                  #: 'odf:<sha1 first 16>'
        self.project_ref = project_ref    #: OpenDesignProject name ('' = not yet placed)
        self.file_name = file_name
        self.fmt = fmt                    #: one of FILE_FORMATS
        self.origin = origin              #: one of FILE_ORIGINS
        self.origin_url = origin_url      #: wiki file page, or the repo blob URL at `commit`
        self.repo = repo
        self.commit = commit
        self.store_path = store_path      #: relative to the reference store root
        self.sha1 = sha1
        self.bytes = bytes
        self.licence = licence
        self.assess_state = assess_state  #: one of ASSESS_STATES
        self.objects = objects            #: -1 = not measured
        self.error_objects = error_objects
        self.top_solids = top_solids
        self.invalid_shapes = invalid_shapes
        self.bbox_mm_json = bbox_mm_json
        self.triangles = triangles
        self.measured_with = measured_with  #: 'FreeCAD 1.1.4' ...
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
