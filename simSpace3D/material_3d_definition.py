"""
@cross-cutting
@module simSpace3D.material_3d_definition
@tags @xc:render-3d, @xc:bindings

A reusable 3D material: MeshStandardMaterial parameters (emissive PBR)
plus an optional albedo TEXTURE via `map_texture_ref` →
Texture3DDefinition (procedural-first; image/GLTF materials remain the
follow-up knob).

@consumers
  - polariServer.defClassList
  - ThreeSimSpaceRenderer (resolves materialRef → this row)
@impact-on-edit
  Field names must stay aligned with the frontend Material3DDef interface.
@see /OVERLAP_MAP.md
"""

from objectTreeDecorators import treeObject, treeObjectInit


class Material3DDefinition(treeObject):
    @treeObjectInit
    def __init__(
        self,
        name: str = '',
        description: str = '',
        # 'basic' | 'lambert' | 'phong' | 'standard' | 'physical'
        material_type: str = 'standard',
        # CSS color string for the diffuse / albedo.
        color: str = '#1976d2',
        # Emissive color + intensity.
        emissive: str = '#000000',
        emissive_intensity: float = 0.0,
        # PBR knobs (standard / physical materials).
        metalness: float = 0.0,
        roughness: float = 0.5,
        # Transparency.
        opacity: float = 1.0,
        transparent: bool = False,
        # Whether to draw both sides (useful for planes).
        double_sided: bool = False,
        # Flat shading toggles per-face normals.
        flat_shading: bool = False,
        # Wireframe debug mode.
        wireframe: bool = False,
        # Optional albedo/color map: a Texture3DDefinition name ('' =
        # untextured — plain PBR color, the pre-texture behavior).
        # NOTE (migration): added 2026-07-06; existing volumes gain the
        # column via the boot schema sync (managedDB._syncTableColumns).
        map_texture_ref: str = '',
        # mat-3 (MATERIALS_UNIFICATION_PLAN): the core MaterialsScienceMaterial this render material depicts, and the
        # appearance condition (finish / phase) it is in the core ('' = not a substance's appearance, e.g. a
        # force-arrow or field-band colour). The core's appearance section holds the same values.
        msci_material_ref: str = '',
        msci_condition: str = '',
        manager=None,
    ):
        self.name = name
        self.description = description
        self.material_type = material_type
        self.color = color
        self.emissive = emissive
        self.emissive_intensity = emissive_intensity
        self.metalness = metalness
        self.roughness = roughness
        self.opacity = opacity
        self.transparent = transparent
        self.double_sided = double_sided
        self.flat_shading = flat_shading
        self.wireframe = wireframe
        self.map_texture_ref = map_texture_ref
        self.msci_material_ref = msci_material_ref
        self.msci_condition = msci_condition
