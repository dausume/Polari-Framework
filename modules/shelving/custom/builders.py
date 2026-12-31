"""
@module shelving.custom.builders

The shelf variants a parameter search may call, all in one way: BUILDERS[name](order) -> answer. An order and an answer are those of plywood_cabinet.build; another variant joins only when it takes the same
order (a height and a load for each drawer) and gives the same answer, and only with materials and tools we hold (Dustin 2026-12-31).

  names()                what may be called;  WAITING: designs that exist but do not take such orders yet, and what each lacks
  compare(order)         every builder's answer to one order: [dict(name, fits, why_not, outer_mm, empty_kg, sheet_m2, margins)], those that fit first, lightest first
"""
from shelving.custom import plywood_cabinet as PC

ANSWER = ('fits', 'why_not', 'floors', 'not_checked')              # in every answer; when it fits also these
FITTING = ('outer_mm', 'foot_mm', 'blanks', 'sheet_m2', 'empty_kg', 'margins')


def _plywood(order):
    return PC.build(order, dict(PC.KNOBS, bed_mm=PC.laser('fabulaser-mini-laser')))


BUILDERS = {'plywood-cabinet': _plywood}
WAITING = {'metal_unit': 'one height for all drawers, load counted as solid steel', 'bar_unit': 'one height for all drawers, load counted as solid steel; no saw for bars among our tools',
           'angle_unit': 'one height for all drawers, load counted as solid steel; no saw for bars among our tools', 'printed_unit': 'one height for all drawers, load counted as solid steel; strength after years not held',
           'wire_unit': 'first sizes only, no pieces'}


def names():
    return sorted(BUILDERS)


def compare(order):
    out = []
    for n in names():
        a = BUILDERS[n](order)
        lacks = [k for k in ANSWER + (FITTING if a.get('fits') else ()) if k not in a]
        if lacks:
            raise ValueError('builders: %s leaves out %s' % (n, ', '.join(lacks)))
        out.append(dict(name=n, **{k: a.get(k) for k in ('fits', 'why_not', 'outer_mm', 'empty_kg', 'sheet_m2', 'margins')}))
    return sorted(out, key=lambda r: (not r['fits'], r['empty_kg'] or 0.0))
