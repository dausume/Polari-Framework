"""
@module maker_kits.objects.kit._shared

Vocabulary of maker_kits (arc kit; suite AI-Notes/plans/MICROFACTORY_KITS_PLAN.md).
"""
import json

PROV = 'kit-1'
#: where a kit goes once kitted (Dustin 2026-12-12): a maker builds it by hand, or an assembly microfactory ingests it
DESTINATIONS = ('maker', 'assembly-microfactory')
STATUSES = ('planned', 'kitted', 'shipped', 'ingested', 'assembled')
#: how a line travels in the kit: in a Gridfinity bin, loose in the box (too big for any bin), size not known yet
#: (a named gap, never guessed), or as a child kit (a sub-assembly kitted on its own)
PACKING = ('bin', 'loose', 'unknown-size', 'child-kit')

#: every container piece is labelled by how it was made (Dustin 2026-12-12: "each container needs labeled by it's
#: initial 3d printing process and/or engraved if it was instead made using plywood"): text printed into the part in
#: the same print, or laser-engraved on plywood / wood
LABEL_METHODS = ('printed-in', 'laser-engraved')
#: every container piece must be handled by human AND robotic hands (Dustin 2026-12-12): a grip for each, and a lid or
#: lip that keeps the parts in while it is carried
HANDLING_FEATURES = ('human-grip', 'robot-grip', 'lid-or-lip')
#: D-kit-9 (Dustin 2026-12-12): heavy / bulky parts are lifted from above out of a top tray, small ones sit in drawers
#: slotted into the sides; 'unknown' while mass or size is not held
ACCESS_MODES = ('side-drawer', 'top-lift', 'unknown')
WOOD = ('plywood', 'wood', 'birch', 'pine', 'maple', 'bamboo', 'rubberwood', 'clt', 'mdf', 'hardboard')


def loads(text, default=None):
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default
