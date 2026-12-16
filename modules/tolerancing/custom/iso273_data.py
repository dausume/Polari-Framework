"""
@module tolerancing.custom.iso273_data

Clearance holes for bolts and screws: the table of IS 1821:1987 (identical to ISO 273:1979), read off the free copy
(TolSource tolsrc:is-1821-1987, clause 2, p.3) and restated as numbers. Thread diameter d and hole d_h in millimetres.

The standard gives three series and, "for information only, for use where it is desirable to specify tolerances",
one tolerance field per series (fine H12, medium H13, coarse H14). Those fields are informative: a hole is held to
one only when its drawing or a tolerancing row says so.
"""

SOURCE = 'tolsrc:is-1821-1987'

#: clause 2 table: thread diameter d -> (fine, medium, coarse) clearance hole d_h, mm
CLEARANCE = {
    1: (1.1, 1.2, 1.3), 1.2: (1.3, 1.4, 1.5), 1.4: (1.5, 1.6, 1.8),
    1.6: (1.7, 1.8, 2), 1.8: (2, 2.1, 2.2), 2: (2.2, 2.4, 2.6),
    2.5: (2.7, 2.9, 3.1), 3: (3.2, 3.4, 3.6), 3.5: (3.7, 3.9, 4.2),
    4: (4.3, 4.5, 4.8), 4.5: (4.8, 5, 5.3), 5: (5.3, 5.5, 5.8),
    6: (6.4, 6.6, 7), 7: (7.4, 7.6, 8), 8: (8.4, 9, 10),
    10: (10.5, 11, 12), 12: (13, 13.5, 14.5), 14: (15, 15.5, 16.5),
    16: (17, 17.5, 18.5), 18: (19, 20, 21), 20: (21, 22, 24),
    22: (23, 24, 26), 24: (25, 26, 28), 27: (28, 30, 32),
    30: (31, 33, 35), 33: (34, 36, 38), 36: (37, 39, 42), 39: (40, 42, 45),
    42: (43, 45, 48), 45: (46, 48, 52), 48: (50, 52, 56),
    52: (54, 56, 62), 56: (58, 62, 66), 60: (62, 66, 70),
    64: (66, 70, 74), 68: (70, 74, 78), 72: (74, 78, 82),
    76: (78, 82, 86), 80: (82, 86, 91), 85: (87, 91, 96),
    90: (93, 96, 101), 95: (98, 101, 107), 100: (104, 107, 112),
    105: (109, 112, 117), 110: (114, 117, 122), 115: (119, 122, 127),
    120: (124, 127, 132), 125: (129, 132, 137), 130: (134, 137, 144),
    140: (144, 147, 155), 150: (155, 158, 165),
}

SERIES = ('fine', 'medium', 'coarse')

#: clause 2 note: the tolerance fields given for information only
TOLERANCE_FIELD = {'fine': 'H12', 'medium': 'H13', 'coarse': 'H14'}

CITE = 'IS 1821:1987 (= ISO 273:1979) clause 2 table (p.3)'
