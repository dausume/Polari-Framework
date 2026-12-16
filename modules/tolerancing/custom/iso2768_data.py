"""
@module tolerancing.custom.iso2768_data

General tolerances (features without an individual tolerance): IS 2102-1:1993 (= ISO 2768-1:1989) Tables 1-3 and
IS 2102-2:1993 (= ISO 2768-2:1989) Tables 1-4, read off the free copies (TolSource tolsrc:is-2102-1-1993 /
tolsrc:is-2102-2-1993) and restated as numbers. Millimetres; angles in minutes of arc. None = the table prints a
dash. They apply only when a drawing or specification refers to ISO 2768 (IS 2102-1 clause 2): here, a
TolGeneralTolerance row that declares the class.
"""

SOURCE_1, SOURCE_2 = 'tolsrc:is-2102-1-1993', 'tolsrc:is-2102-2-1993'

#: Part 1 Table 1, linear dimensions except broken edges: upper edges of the size ranges (first from 0.5, then over)
LINEAR_EDGES = (3, 6, 30, 120, 400, 1000, 2000, 4000)
LINEAR = {
    'f': (0.05, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, None),
    'm': (0.1, 0.1, 0.2, 0.3, 0.5, 0.8, 1.2, 2),
    'c': (0.2, 0.3, 0.5, 0.8, 1.2, 2, 3, 4),
    'v': (None, 0.5, 1, 1.5, 2.5, 4, 6, 8),
}
#: Part 1 Table 2, broken edges (external radii, chamfer heights): 0.5 up to 3, over 3 up to 6, over 6
BROKEN_EDGES = (3, 6, None)
BROKEN = {'f': (0.2, 0.5, 1), 'm': (0.2, 0.5, 1), 'c': (0.4, 1, 2), 'v': (0.4, 1, 2)}
#: Part 1 Table 3, angular dimensions by the shorter side: up to 10, 50, 120, 400, over 400; minutes of arc
ANGULAR_EDGES = (10, 50, 120, 400, None)
ANGULAR_MIN = {'f': (60, 30, 20, 10, 5), 'm': (60, 30, 20, 10, 5), 'c': (90, 60, 30, 15, 10), 'v': (180, 120, 60, 30, 20)}

#: Part 2 Table 1, straightness and flatness by nominal length: up to 10, 30, 100, 300, 1000, 3000
FLAT_EDGES = (10, 30, 100, 300, 1000, 3000)
FLATNESS = {'H': (0.02, 0.05, 0.1, 0.2, 0.3, 0.4), 'K': (0.05, 0.1, 0.2, 0.4, 0.6, 0.8),
            'L': (0.1, 0.2, 0.4, 0.8, 1.2, 1.6)}
#: Part 2 Table 2, perpendicularity by the shorter side; Table 3, symmetry by length: up to 100, 300, 1000, 3000
REL_EDGES = (100, 300, 1000, 3000)
PERPENDICULARITY = {'H': (0.2, 0.3, 0.4, 0.5), 'K': (0.4, 0.6, 0.8, 1), 'L': (0.6, 1, 1.5, 2)}
SYMMETRY = {'H': (0.5, 0.5, 0.5, 0.5), 'K': (0.6, 0.6, 0.8, 1), 'L': (0.6, 1, 1.5, 2)}
#: Part 2 Table 4, circular run-out (radial, axial, any surface of revolution)
RUNOUT = {'H': 0.1, 'K': 0.2, 'L': 0.5}

CITE_1 = 'IS 2102-1:1993 (= ISO 2768-1:1989) Tables 1-3 (p.2)'
CITE_2 = 'IS 2102-2:1993 (= ISO 2768-2:1989) Tables 1-4 (pp.2-3)'
