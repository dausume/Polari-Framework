"""
@module tolerancing.custom.iso492_data

Radial rolling bearings, tolerances: the Normal and class 6 tables of IS 5692:1988 ("in full conformity with
ISO 492-1986"), read off the free copy (TolSource tolsrc:is-5692-1988, clause 4.1.1 Tables 1-2 p.3-4 and 4.1.2
Tables 3-4 p.5) and restated as numbers. Diameters in millimetres, every tolerance in micrometres. None = the table
prints a dash (no value established; never guessed). Classes 5, 4 and 2, tapered bores and tapered roller bearings
(out of the standard's scope, clause 1.3) are not restated.

The first row of each table includes its lower diameter (the * of the tables); every other row is over / including.
The high deviation of the mean bore (delta_dmp), mean outside diameter (delta_Dmp) and ring width is 0 in every row.
"""

SOURCE = 'tolsrc:is-5692-1988'

#: inner ring: (over, including, delta_dmp low, V_dp max for diameter series (7,8,9), (0,1), (2,3,4), V_dmp max,
#: K_ia max, delta_Bs low normal, delta_Bs low modified (paired / stack-mounted rings), V_Bs max)
INNER = {
    'Normal': (
        (0.6, 2.5, -8, 10, 8, 6, 6, 10, -40, None, 12),
        (2.5, 10, -8, 10, 8, 6, 6, 10, -120, -250, 15),
        (10, 18, -8, 10, 8, 6, 6, 10, -120, -250, 20),
        (18, 30, -10, 13, 10, 8, 8, 13, -120, -250, 20),
        (30, 50, -12, 15, 12, 9, 9, 15, -120, -250, 20),
        (50, 80, -15, 19, 19, 11, 11, 20, -150, -380, 25),
        (80, 120, -20, 25, 25, 15, 15, 25, -200, -380, 25),
        (120, 180, -25, 31, 31, 19, 19, 30, -250, -500, 30),
        (180, 250, -30, 38, 38, 23, 23, 40, -300, -500, 30),
        (250, 315, -35, 44, 44, 26, 26, 50, -350, -500, 35),
        (315, 400, -40, 50, 50, 30, 30, 60, -400, -630, 40),
        (400, 500, -45, 56, 56, 34, 34, 65, -450, None, 50),
        (500, 630, -50, 63, 63, 38, 38, 70, -500, None, 60),
        (630, 800, -75, None, None, None, None, 80, -750, None, 70),
        (800, 1000, -100, None, None, None, None, 90, -1000, None, 80),
        (1000, 1250, -125, None, None, None, None, 100, -1250, None, 100),
        (1250, 1600, -160, None, None, None, None, 120, -1600, None, 120),
        (1600, 2000, -200, None, None, None, None, 140, -2000, None, 140),
    ),
    '6': (
        (0.6, 2.5, -7, 9, 7, 5, 5, 5, -40, None, 12),
        (2.5, 10, -7, 9, 7, 5, 5, 6, -120, -250, 15),
        (10, 18, -7, 9, 7, 5, 5, 7, -120, -250, 20),
        (18, 30, -8, 10, 8, 6, 6, 8, -120, -250, 20),
        (30, 50, -10, 13, 10, 8, 8, 10, -120, -250, 20),
        (50, 80, -12, 15, 15, 9, 9, 10, -150, -380, 25),
        (80, 120, -15, 19, 19, 11, 11, 13, -200, -380, 25),
        (120, 180, -18, 23, 23, 14, 14, 18, -250, -500, 30),
        (180, 250, -22, 28, 28, 17, 17, 20, -300, -500, 30),
        (250, 315, -25, 31, 31, 19, 19, 25, -350, -500, 35),
        (315, 400, -30, 38, 38, 23, 23, 30, -400, -630, 40),
        (400, 500, -35, 44, 44, 26, 26, 35, -450, None, 45),
        (500, 630, -40, 50, 50, 30, 30, 40, -500, None, 50),
    ),
}

#: outer ring: (over, including, delta_Dmp low, V_Dp max open bearings for diameter series (7,8,9), (0,1), (2,3,4),
#: V_Dp max capped bearings (Normal: series 2,3,4; class 6: series 0..4), V_Dmp max, K_ea max).
#: delta_Cs / V_Cs are identical to delta_Bs / V_Bs of the inner ring of the same bearing (Tables 2 and 4).
OUTER = {
    'Normal': (
        (2.5, 6, -8, 10, 8, 6, 10, 6, 15),
        (6, 18, -8, 10, 8, 6, 10, 6, 15),
        (18, 30, -9, 12, 9, 7, 12, 7, 15),
        (30, 50, -11, 14, 11, 8, 16, 8, 20),
        (50, 80, -13, 16, 13, 10, 20, 10, 25),
        (80, 120, -15, 19, 19, 11, 26, 11, 35),
        (120, 150, -18, 23, 23, 14, 30, 14, 40),
        (150, 180, -25, 31, 31, 19, 38, 19, 45),
        (180, 250, -30, 38, 38, 23, None, 23, 50),
        (250, 315, -35, 44, 44, 26, None, 26, 60),
        (315, 400, -40, 50, 50, 30, None, 30, 70),
        (400, 500, -45, 56, 56, 34, None, 34, 80),
        (500, 630, -50, 63, 63, 38, None, 38, 100),
        (630, 800, -75, 94, 94, 55, None, 55, 120),
        (800, 1000, -100, 125, 125, 75, None, 75, 140),
        (1000, 1250, -125, None, None, None, None, None, 160),
        (1250, 1600, -160, None, None, None, None, None, 190),
        (1600, 2000, -200, None, None, None, None, None, 220),
        (2000, 2500, -250, None, None, None, None, None, 250),
    ),
    '6': (
        (2.5, 6, -7, 9, 7, 5, 9, 5, 8),
        (6, 18, -7, 9, 7, 5, 9, 5, 8),
        (18, 30, -8, 10, 8, 6, 10, 6, 9),
        (30, 50, -9, 11, 9, 7, 13, 7, 10),
        (50, 80, -11, 14, 11, 8, 16, 8, 13),
        (80, 120, -13, 16, 16, 10, 20, 10, 18),
        (120, 150, -15, 19, 19, 11, 25, 11, 20),
        (150, 180, -18, 23, 23, 14, 30, 14, 23),
        (180, 250, -20, 25, 25, 15, None, 15, 25),
        (250, 315, -25, 31, 31, 19, None, 19, 30),
        (315, 400, -28, 35, 35, 21, None, 21, 35),
        (400, 500, -33, 41, 41, 25, None, 25, 40),
        (500, 630, -38, 48, 48, 29, None, 29, 50),
        (630, 800, -45, 56, 56, 34, None, 34, 60),
        (800, 1000, -60, 75, 75, 45, None, 45, 75),
    ),
}

CLASSES = ('Normal', '6')
SERIES_COLUMN = {'7': 0, '8': 0, '9': 0, '0': 1, '1': 1, '2': 2, '3': 2, '4': 2}

CITE = {'Normal': 'IS 5692:1988 (= ISO 492-1986) clause 4.1.1, Tables 1-2 (pp.3-4)',
        '6': 'IS 5692:1988 (= ISO 492-1986) clause 4.1.2, Tables 3-4 (p.5)'}
