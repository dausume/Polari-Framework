"""
@module material_origami.custom.folded_panel

Thin plywood folded into a hollow panel that acts like a thicker board (Dustin 2026-12-30: "origami for folding to use thinner plywood
become and act like thicker plywood parts"). Section geometry only: how stiff the folded section would be, how much wood it takes, which
solid board it stands for.

  like_solid(...)   two skins held apart by folded webs

THE CORNERS DECIDE and are not judged here: the figure holds only if every fold and seam passes the full shear between skin and web, as a
glued corner may. A plain kerfed bend does not (line-kerf-hinge: bending strength falls 77-92 %, "non-structural bends only"), and the
tightest kerfed bend measured in 3-4 mm birch is 50 mm (line-kerf-dense-linear), far rounder than the corner of a thin panel. Also not
here: skins buckling or denting between webs, the crossed plies' lower stiffness, damp. mm, pure; nothing has a default.
"""
import math

NOT_JUDGED = ('whether the folded corners pass the shear between skin and web', 'skins buckling or denting between the webs',
              'the lower stiffness of the crossed plies', 'damp')


def like_solid(sheet_mm, depth_mm, width_mm, webs):
    """sheet_mm: the thin sheet. depth_mm: of the folded panel. width_mm: of the piece. webs: how many sheet thicknesses stand between the
    skins over that width (two folded edges that meet count as two).
    -> dict(stiffness: of a solid board of the same depth, wood: the same for its material, acts_like_mm: the solid board of equal bending
    stiffness, clear_mm: the widest skin between webs if they are spread evenly, not_judged)"""
    v = (sheet_mm, depth_mm, width_mm)
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x <= 0 for x in v) or isinstance(webs, bool) or not isinstance(webs, int) or webs < 2:
        raise ValueError('like_solid: sheet, depth and width above 0, and 2 or more webs')
    inside = depth_mm - 2 * sheet_mm
    hollow = width_mm - webs * sheet_mm
    if inside <= 0 or hollow <= 0:
        raise ValueError('like_solid: a %g mm sheet leaves nothing hollow in %g x %g mm' % (sheet_mm, width_mm, depth_mm))
    stiff = 1.0 - hollow * inside ** 3 / (width_mm * depth_mm ** 3)
    return dict(stiffness=stiff, wood=1.0 - hollow * inside / (width_mm * depth_mm), acts_like_mm=depth_mm * stiff ** (1.0 / 3.0),
                clear_mm=hollow / (webs - 1.0), not_judged=list(NOT_JUDGED))
