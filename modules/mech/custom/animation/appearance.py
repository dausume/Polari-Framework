"""
@module mech.custom.animation.appearance

Display colour of a body from its CORE material's 'appearance' section (MaterialPropertyValue rows, property
baseColorSrgb; mat-2 core seeds and mat-3 finishes, the same rows RenderingMaterial / rendering_materials map to).
With a manager, its MaterialPropertyValue table is read; otherwise the seed rows. A material with no appearance
section gets a NAMED neutral display colour by role (stated in the output, never presented as the material's colour).
"""
import json

NEUTRAL = {'structure': (0.72, 0.75, 0.79), 'panel': (0.85, 0.82, 0.76), 'fastener': (0.50, 0.53, 0.57),
           'subassembly': (0.70, 0.74, 0.80), None: (0.66, 0.71, 0.76)}
HIGHLIGHT = (0.95, 0.55, 0.16)      # moving bodies of the current step
FAILED = (0.84, 0.16, 0.16)
FAILED_REST = (0.91, 0.63, 0.63)
UNREACHED = (0.56, 0.64, 0.75)
TOOL = (0.60, 0.33, 0.85)          # tools / jigs only: used for nothing else
GROUND = (0.95, 0.93, 0.88)       # bench / floor plane: plain matte, a little darker than the background
RISER = (0.20, 0.62, 0.66)        # riser blocks (temporary tools under the work): a second tool shade, teal
TOOL_INSERT = (0.80, 0.66, 0.95)   # a tool nested in another tool (an insert in a jig): lighter, so both read as separate
BACKGROUND = (0.93, 0.945, 0.957)
OUTLINE = (0.12, 0.14, 0.17)
_SEED = None


def _seed_rows():
    global _SEED
    if _SEED is None:
        rows = []
        try:
            from mech.custom.material_core import core_seed_pairs
            from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS
            for n, _, rs in core_seed_pairs(SEED_MECH_MATERIAL_OPTIONS):
                if n == 'MaterialPropertyValue':
                    rows += [r for r in rs if r.get('section') == 'appearance']
            from mech.custom.material_appearance import appearance_seed_rows
            rows += [r for r in appearance_seed_rows()['MaterialPropertyValue'] if r.get('section') == 'appearance']
        except Exception:  # noqa: BLE001 - seeds unavailable: every body gets the named neutral colour
            rows = []
        _SEED = rows
    return _SEED


def resolve(material, role, manager=None):
    """(srgb (r, g, b), source text)."""
    rows = None
    if manager is not None:
        t = (getattr(manager, 'objectTables', {}) or {}).get('MaterialPropertyValue') or {}
        vals = t.values() if isinstance(t, dict) else t
        rows = [r if isinstance(r, dict) else vars(r) for r in vals]
        rows = [r for r in rows if r.get('section') == 'appearance'] or None
    rows = rows if rows is not None else _seed_rows()
    for r in rows:
        if r.get('material_name') == material and r.get('property') == 'baseColorSrgb':
            try:
                c = json.loads(r.get('text_value') or '')
                return tuple(float(x) for x in c[:3]), 'core material %s appearance (%s)' % (material, r.get('name'))
            except (ValueError, TypeError):
                pass
    key = role if role in NEUTRAL else None
    return NEUTRAL[key], 'neutral-display-%s (no appearance section for %r)' % (key or 'default', material)
