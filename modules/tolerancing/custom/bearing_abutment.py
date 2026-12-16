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
ABUTMENT = {
    '6001': dict(da_min_mm=14.0, da_max_mm={'NSK 6001DDU (contact seals)': 15.5, 'NTN 6001JRXLLBCM (sealed)': 16.0},
                 Da_max_mm=26.0, ra_max_mm=0.3,
                 sources=['tolsrc:schaeffler-6001-c-2hrs', 'tolsrc:ntn-6001jrxllbcm-5k', 'tolsrc:nsk-6001ddu']),
    '608': dict(da_min_mm=10.0, da_max_mm={}, Da_max_mm=20.0, ra_max_mm=0.3,
                sources=['tolsrc:schaeffler-608', 'tolsrc:ntn-608']),
}


def abutment(designation):
    a = ABUTMENT.get(str(designation or '').upper().replace('BALL BEARING ', '').strip())
    if a is None:
        return None
    out = dict(a, designation=designation)
    out['da_max_tightest_mm'] = min(a['da_max_mm'].values()) if a['da_max_mm'] else None
    return out
