"""
@module materialsScience.magnet_wire

Enamelled round copper wire: the cited dimension table and enamel thermal classes (mpe-17 V1). Every row carries
its source; sizes outside the table are REFUSED (no interpolated OD).

Sources (copies + text extractions: agent fetch 2026-12-06, scratchpad wire/; to be re-homed with the citation rows)
  IEC60317    IEC 60317-0-1 Ed. 4.0 (2013-10) Table 1 (free iTeh preview); Ed. 3.0 (2008) identical values.
              https://cdn.standards.iteh.ai/samples/19380/2f816e5d0b0646b28145013404837b5c/IEC-60317-0-1-2013.pdf
              (Ed. 4.2 2026-02 with AMD2 exists; not checked for changed values.)
  ELEKTRISOLA Elektrisola "Enamelled Copper Wire - Manufacturing Program and Technical Data" EUE10/2024
              https://www.elektrisola.com/Download/Enamelled%20wire_eng.pdf  (R40 sizes 0.150 / 0.300; matches IEC
              on spot-checked R20 rows)
  SHW         SynFlex / Schwering & Hasse "SHWire - Die Welt des Lackdrahtes" 2019-02 (enamel classes)
  IEC-46      IEC 60317-46 scope (webstore.iec.ch/publication/1426): class 240 aromatic polyimide
Not found: IEC Annex A R40 rows 0.60 / 0.75 / 0.85 / 0.95 mm; NEMA MW 1000.
Resistance: the Elektrisola / Farnell nominal R x area gives 0.01709 ohm mm^2/m (1/58.5), 0.9 % below the
IEC 60028 1/58 the layout uses (layout R is therefore up to 0.9 % HIGH: conservative for current, stated).
"""

SRC_IEC = 'IEC 60317-0-1 Ed. 4.0 (2013) Table 1'
SRC_ELEK = 'Elektrisola EUE10/2024 (R40 size)'

# d_nom_mm: (tol_mm, grade1_max_od_mm, grade2_max_od_mm, grade3_max_od_mm, source)
TABLE = {
    0.100: (0.003, 0.117, 0.125, 0.132, SRC_IEC),
    0.112: (0.003, 0.130, 0.139, 0.147, SRC_IEC),
    0.125: (0.003, 0.144, 0.154, 0.163, SRC_IEC),
    0.140: (0.003, 0.160, 0.171, 0.181, SRC_IEC),
    0.150: (0.003, 0.171, 0.182, 0.193, SRC_ELEK),
    0.160: (0.003, 0.182, 0.194, 0.205, SRC_IEC),
    0.180: (0.003, 0.204, 0.217, 0.229, SRC_IEC),
    0.200: (0.003, 0.226, 0.239, 0.252, SRC_IEC),
    0.224: (0.003, 0.252, 0.266, 0.280, SRC_IEC),
    0.250: (0.004, 0.281, 0.297, 0.312, SRC_IEC),
    0.280: (0.004, 0.312, 0.329, 0.345, SRC_IEC),
    0.300: (0.004, 0.334, 0.352, 0.369, SRC_ELEK),
    0.315: (0.004, 0.349, 0.367, 0.384, SRC_IEC),
    0.355: (0.004, 0.392, 0.411, 0.428, SRC_IEC),
    0.400: (0.005, 0.439, 0.459, 0.478, SRC_IEC),
    0.450: (0.005, 0.491, 0.513, 0.533, SRC_IEC),
    0.500: (0.005, 0.544, 0.566, 0.587, SRC_IEC),
    0.560: (0.006, 0.606, 0.630, 0.653, SRC_IEC),
    0.630: (0.006, 0.679, 0.704, 0.728, SRC_IEC),
    0.710: (0.007, 0.762, 0.789, 0.814, SRC_IEC),
    0.800: (0.008, 0.855, 0.884, 0.911, SRC_IEC),
    0.900: (0.009, 0.959, 0.989, 1.018, SRC_IEC),
    1.000: (0.010, 1.062, 1.094, 1.124, SRC_IEC),
}

#: enamel -> (IEC 60317 part, thermal class C, source)
ENAMELS = {
    'polyurethane-155': ('60317-20', 155.0, 'IEC 60317-20 title "class 155"; SHW SHSold V155'),
    'polyurethane-180': ('60317-51', 180.0, 'SHW SHSold V180 "Polyurethan Klasse 180"; Elektrisola P180'),
    'polyesterimide-180': ('60317-8 / -23', 180.0, 'SHW SHTherm V180 / 200 "Klasse 180"'),
    'polyesterimide-pai-200': ('60317-13', 200.0, 'SHW SHTherm 210 "Klasse 200"; Elektrisola AI210'),
    'polyamideimide-220': ('60317-26', 220.0, 'SHW SHTherm 220 "Polyamidimid Klasse 220"'),
    'polyimide-240': ('60317-46 / -7', 240.0, 'IEC 60317-46 scope "class 240"; Elektrisola ML240'),
}

#: default grade (a knob, labelled): Grade 1 is the thinnest build; the MAXIMUM OD is used for fit (conservative)
DEFAULT_GRADE = 1
DEFAULT_ENAMEL = 'polyurethane-155'


def sizes_mm():
    return sorted(TABLE)


def grade_od_m(wire_d_m, grade=DEFAULT_GRADE):
    """-> (max overall diameter m, source) for a tabled nominal diameter, or (None, why)."""
    d = round(float(wire_d_m) * 1e3, 3)
    row = TABLE.get(d)
    if row is None:
        return None, 'nominal %.3f mm is not in the cited IEC 60317-0-1 table (sizes %s mm): no guessed OD' % (
            d, ', '.join('%.3f' % s for s in sizes_mm()))
    if grade not in (1, 2, 3):
        return None, 'grade must be 1, 2 or 3'
    return row[grade] * 1e-3, '%s, grade %d maximum' % (row[4], grade)


def enamel_class(name=DEFAULT_ENAMEL):
    part, cls, src = ENAMELS[name]
    return {'enamel': name, 'iec_part': part, 'class_C': cls, 'source': src}
