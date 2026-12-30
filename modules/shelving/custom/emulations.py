"""
@module shelving.custom.emulations

What a ShelvingEmulation row still owes. A printed shelf that stands in for plywood, extrusion or formed steel is not finished until a
partner is designed, simulated and built in the real material (Dustin 2026-12-30). Pure.
"""
import json

PRINTED_STATES = ('planned', 'drawn', 'printed', 'tested')
REAL = (('real_design_ref', 'a design in the real material'), ('real_simulation_ref', 'a simulation in the real material'),
        ('real_build_ref', 'one built in the real material'))


def _g(row, key):
    return row.get(key) if isinstance(row, dict) else getattr(row, key, None)


def owed(row):
    """-> dict(printed [words], real [words], gaps [words], finished). `finished` is about the PAIR: printed and tested, and the real partner
    designed, simulated and built. The order holds: a build without a simulation, or a simulation without a design, is refused."""
    name, state = _g(row, 'name'), _g(row, 'printed_state')
    if state not in PRINTED_STATES:
        raise ValueError("emulation '%s': printed_state is one of %s (got %r)" % (name, ', '.join(PRINTED_STATES), state))
    if not _g(row, 'emulates') or not _g(row, 'real_stock'):
        raise ValueError("emulation '%s': say what it emulates and what stock the real partner is made from" % name)
    if state != 'planned' and not _g(row, 'printed_design_ref'):
        raise ValueError("emulation '%s': '%s', but no printed design is named" % (name, state))
    have = [bool(_g(row, k)) for k, _ in REAL]
    if have != sorted(have, reverse=True):
        raise ValueError("emulation '%s': the real partner is designed, then simulated, then built" % name)
    steps = json.loads(_g(row, 'real_steps_json') or '[]')
    printed = [w for w in ('drawn', 'printed', 'tested') if PRINTED_STATES.index(w) > PRINTED_STATES.index(state)]
    real = [w for (k, w), h in zip(REAL, have) if not h]
    gaps = ['%s: %s' % (s['step'], s['gap']) for s in steps if s.get('gap')]
    if not steps:
        gaps.append('no way of making the real partner is stated')
    if not _g(row, 'real_material_ref'):
        gaps.append('the real material is not chosen')
    return dict(printed=printed, real=real, gaps=gaps, finished=not printed and not real)
