"""
@module mech_fasteners.mech_fasteners_grain_seed

Materials by their strength in each direction, and the advice on a screw's geometry that follows from it (arc mfn, mfn-4; Dustin
2026-12-30: universal across anisotropic materials, "geometries suggested based on the kind of screw we want to apply and at what
angle and load it is meant to be bearing").
"""
import json
import math

PROV = 'mfn-4'
WOOD = ('USDA Forest Products Laboratory, Wood Handbook FPL-GTR-282 (2021), chapter 5, table 5-3a, at 12 % moisture, small clear '
        'pieces (US government work)')
BAMBOO = 'core material of the same name (laminated and scrimber bamboo, mech.custom.material_plants, with its source there)'
PRINTS = 'core material of the same name (mech.custom.material_printing: the maker\'s tests along and across the layers)'
_WOOD_LONG = ('Wood Handbook ch. 5, "Duration of load": under steady bending for 10 years "only 60% (or perhaps less)" of a test of a few '
              'minutes; time under load adds up over loadings')


def _grain(name, display, ref, kind, shaping, T, source, cond='', borrowed=(), long=None, long_basis='', notch=(1.0, 1.0), notch_basis='',
           prior=False, notes=''):
    return dict(name='mgr-' + name, display_name=display, material_ref=ref, material_condition=cond, kind=kind, shaping=shaping,
                strengths_json=json.dumps(T), borrowed_json=json.dumps(list(borrowed)), long_share=long, long_basis=long_basis,
                notch_along=notch[0], notch_across=notch[1], notch_basis=notch_basis, source=source, is_prior=prior, provenance_id=PROV,
                notes=notes)


def _same(y):
    s = y / math.sqrt(3.0)
    return dict(along=y, across=y, layers=y, shear_in=s, shear_between=s)


def _wood(rupture, shear, across):
    return dict(along=rupture, across=across, layers=across, shear_in=shear, shear_between=shear, shear_cross=0.18 * shear)


_WN = ('along: bending strength, which the handbook calls a low estimate of the pull along the grain; shear_cross: rolling shear, 18 to 28 % '
       'of shear along the grain, the low end')
_THREAD = 'KNOB: no test of wooden or bamboo threads is held; taken as a printed screw\'s'
_METAL = 'yield; a ductile metal evens out the thread\'s notch before it breaks (steady load, not repeated)'
SEED_GRAINS = [
    _grain('steel', 'Carbon steel', 'carbon-steel', 'none', 'any', _same(370.0), 'core material carbon-steel: yield', long=1.0,
           long_basis='a metal at room temperature does not creep at its yield margin', notch_basis=_METAL),
    _grain('aluminium-6061', 'Aluminium 6061-T6', 'aluminium-6061-t6', 'none', 'any', _same(276.0), 'core material aluminium-6061-t6: yield',
           long=1.0, long_basis='as steel, at room temperature', notch_basis=_METAL),
    _grain('aluminium-6063', 'Aluminium 6063 (extrusions)', 'aluminium-6063', 'none', 'any', _same(145.0), 'core material aluminium-6063: yield, its lower temper',
           long=1.0, long_basis='as steel, at room temperature', notch_basis=_METAL),
    _grain('pla-printed', 'PLA, printed', 'pla', 'strands-in-layers', 'printed', {}, 'MechPrintedPlastic and MechPrintedScrewRule rows',
           notes='Strengths, steady share and notch come from those rows (print_layout.limits).'),
    _grain('yellow-birch', 'Yellow birch', 'birch-yellow', 'fibre', 'cut', _wood(114.0, 13.0, 6.3), WOOD, borrowed=[_WN], long=0.6,
           long_basis=_WOOD_LONG, notch=(1.2, 3.0), notch_basis=_THREAD),
    _grain('loblolly-pine', 'Loblolly pine', 'pine-loblolly', 'fibre', 'cut', _wood(88.0, 9.6, 3.2), WOOD, borrowed=[_WN], long=0.6,
           long_basis=_WOOD_LONG, notch=(1.2, 3.0), notch_basis=_THREAD),
    _grain('bamboo-laminated', 'Laminated bamboo', 'bamboo-laminated', 'fibre', 'cut', dict(along=90.0, across=2.0, layers=2.0, shear_in=16.0,
                                                                                          shear_between=16.0), BAMBOO,
           borrowed=['layers and shear_between: taken as the other weak direction\'s'], notch=(1.2, 3.0), notch_basis=_THREAD),
    _grain('bamboo-scrimber', 'Scrimber bamboo', 'bamboo-scrimber', 'fibre', 'cut', dict(along=120.0, across=3.0, layers=3.0, shear_in=15.0,
                                                                                       shear_between=15.0), BAMBOO,
           borrowed=['layers and shear_between: taken as the other weak direction\'s'], notch=(1.2, 3.0), notch_basis=_THREAD)] + [
    _grain('%s-printed' % n, '%s, printed' % n.upper(), n, 'strands-in-layers', 'printed',
           dict(along=xy, across=xy * 35.8 / 47.7, layers=min(z, xy * 35.8 / 47.7), shear_in=min(z, xy * 35.8 / 47.7) * 25.5 / 30.7,
                shear_between=min(z, xy * 35.8 / 47.7) * 14.5 / 26.1), PRINTS,
           borrowed=['across, shear_in, shear_between: PLA\'s ratios to the strengths along and across the layers (MechPrintedPlastic)'],
           notch=(1.2, 3.0), notch_basis='KNOB: as PLA', prior=True)
    for n, xy, z in (('petg', 47.0, 39.0), ('abs', 33.4, 29.7), ('asa', 42.0, 32.0))]


def _say(order, name, when, geometry, how, because):
    return dict(name='msa-' + name, order=order, when_json=json.dumps(when), geometry=geometry, how=how, because=because, is_prior=False,
                provenance_id=PROV, notes='')


SEED_ADVICE = [
    _say(1, 'too-small', {'sizes_enough': False}, 'no size tried is enough', 'More screws, a larger size, or let the parts bear on each other '
         'and keep the screw for holding them together.', 'every size uses more than its share at the best angle'),
    _say(2, 'no-grain', {'grain_pull': [None, 1.1]}, 'any angle, plain headed screw', 'No flat, slots or special angle are needed for strength; '
         'make it whichever way is easiest.', 'the material is as strong every way'),
    _say(3, 'along', {'grain_pull': [1.1, None], 'best_lean_deg': [0, 15]}, 'axis along the strong direction', 'Give the screw its axis along the '
         'strands or fibres.', 'a pull is carried there best'),
    _say(4, 'cut-blank', {'grain_pull': [1.1, None], 'shaping': 'cut', 'best_lean_deg': [0, 15]}, 'turn it from a blank split along its grain',
         'Split, do not saw, the blank so that the fibres run its whole length; cut the thread last.', 'a fibre that runs out of the side carries '
         'nothing past there'),
    _say(5, 'bed-flat', {'grain_pull': [1.1, None], 'shaping': 'printed', 'best_lean_deg': [0, 15], 'kind': ['headed', 'stud']}, 'one flat along head and '
         'thread', 'Lay the flat on the bed: no supports, the core stays whole, and the flat shows where the layers lie (mech-printed-screw, '
         'bed_flat).', 'the strong way to print it is lying, where a round head would hold the shank off the bed'),
    _say(6, 'tilt-limit', {'grain_pull': [1.1, None], 'best_lean_deg': [0, 15]}, 'if it must be made at an angle: 30 degrees at most', 'Go up a '
         'size as well.', 'strength falls quickly past 30 degrees and is that of the weak direction from about 60'),
    _say(7, 'two-slots', {'grain_turn': [1.1, None], 'side_share': [0.3, None], 'nut_can_turn': True}, 'two slots in the head, two pegs, tighten the nut',
         'Set the slots to the holes so that the strong plane faces the load, peg them, then tighten the nut (mech-screw-clocking).', 'a sideways '
         'load is carried better one way round than the other'),
    _say(8, 'turn-marked', {'grain_turn': [1.1, None], 'side_share': [0.3, None], 'nut_can_turn': False}, 'count on the weak way round', 'The screw '
         'stops where its thread lets it, so its turn cannot be relied on; the figures given are for the worst turn. Make the nut reachable to '
         'gain the rest.', 'its turn matters and cannot be set'),
    _say(9, 'pin', {'side_share': [0.7, None], 'kind': ['headed', 'stud']}, 'let a plain pin or a shoulder take the push', 'A pin of the same size without a '
         'thread, or parts that bear on each other; keep the screw only to hold them together.', 'a thread\'s root takes a quarter to a third '
         'of the area away where the push cuts it'),
    _say(10, 'years', {'for_years': True, 'grain_pull': [1.1, None]}, 'do not count on clamp force', 'Let the parts bear on each other.', 'plastics '
         'and wood creep and let the clamp go'),
    _say(11, 'head-up', {'axis_from_vertical_deg': [0, 45], 'kind': ['headed', 'stud']}, 'head at the upper end', 'Put the head on top and the nut below.', 'should '
         'the nut work loose, gravity keeps the screw in its hole instead of dropping it'),
    _say(12, 'peg-lock', {'for_years': True, 'nut_can_turn': True, 'kind': ['headed', 'stud']}, 'lock it against working loose', 'Pegs in the head\'s rim, and a '
         'stop or second nut on the nut.', 'warm and cold days turn printed screws back little by little (Eraliev 2022)')]

SEEDS = {'MechMaterialGrain': SEED_GRAINS, 'MechScrewAdvice': SEED_ADVICE}
ANALYSES = [('mech-screw-suggest', 'screw_suggest:screw_suggest', {
    'grain': 'MechMaterialGrain: what the screw is made of', 'kind': 'headed (default) | stud | pin (no thread, sideways only)',
    'load_n': 'the load on one screw', 'load_angle_deg': 'between the load and the screw\'s axis: 0 pulls along it, 90 pushes sideways',
    'axis_from_vertical_deg': 'instead, or as well: how the screw stands to gravity. With no load_angle_deg the load is taken as a weight, so '
    'this is its angle', 'lever_mm': 'how far from its support a sideways load acts (0)', 'years': 'how long it stays on (0 = minutes)',
    'nut_can_turn': 'yes | no (default): can the nut be reached and turned', 'sizes': 'JSON list of sizes tried (blank = 6 to 16)',
    'compare': 'yes: the same load in every material held', 'rule': 'MechPrintedScrewRule (margins, room)'},
    'For a screw of a kind, in a material, under a load at an angle: which way its grain should run, the smallest size with room, what each '
    'other angle costs, and the geometry suggested (flat, slots, pin, blank, head up), from the strengths by direction alone.')]
