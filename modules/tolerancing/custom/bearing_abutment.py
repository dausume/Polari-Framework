"""
@module tolerancing.custom.bearing_abutment

Abutment (shoulder) diameters of radial ball bearings, from the makers' published technical data (TolSource rows
tolsrc:schaeffler-*, tolsrc:ntn-*, tolsrc:nsk-*; read and cited, never copied into the repository). ISO 15 gives the
boundary dimensions only; where the shaft and housing shoulders may sit is the makers' data.

  da_min   the smallest shaft shoulder (or collar / spacer face) that still bears on the inner ring
  da_max   the largest one that stays clear of the seal or shield (sealed bearings; an open bearing gives none)
  Da_max   the largest housing shoulder bore that still bears on the outer ring
  ra_max   the largest shaft or housing fillet radius (the bearing's chamfer clears it)
A value the makers disagree on is kept as each maker's number; a check takes the most restrictive.

  abutment(designation)   dict or None
"""
from tolerancing.custom import tol_tables as T

TABLE = 'toltab:bearing-abutment'


def abutment(designation):
    a = T.value(TABLE, str(designation or '').upper().replace('BALL BEARING ', '').strip())
    if a is None:
        return None
    out = dict(a, designation=designation)
    out['da_max_tightest_mm'] = min(a['da_max_mm'].values()) if a['da_max_mm'] else None
    return out
