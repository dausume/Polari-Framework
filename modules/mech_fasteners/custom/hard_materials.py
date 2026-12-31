"""
@module mech_fasteners.custom.hard_materials

Hard bodies that can be made from abundant elements in a small workshop (Dustin 2026-12-30: "we need to try and find
feasible localizable hardened balls and pin materials"): core materials with their hardened CONDITIONS, contributed to the
one material model (materialsScience) by section and value rows.

What is cited and what is carried over:
  hardness, heat treatment, composition   NBS Monograph 88 (1966), tables 3 and 7, per steel type
  contact limits                          measured by NASA on 440C at Rockwell C 58 to 62 and drawn there as one curve
                                          "440C/52100". For plain carbon steels of the same hardness nobody's open
                                          measurement was found: the figure is CARRIED OVER BY HARDNESS and marked prior.
                                          A ball pressed on a pin at our own bench replaces it.
"""
import json

from materialsScience.material_view import section_seed_rows

PROV = 'mfn-1'
TAG = 'hard-contact-candidate'
M88 = 'NBS Monograph 88, Heat Treatment and Properties of Iron and Steel (1966), US government work: '
NASA15 = ('NASA/TM, DellaCorte et al., Load Capacity and Durability of 60NiTi bearings (NTRS 20150004049), US government '
          'work: ')
NASA18 = 'NASA, DellaCorte, NiTi for Space (2018-01-24, NTRS 20180002168), US government work: '
CARRIED = ('CARRIED OVER BY HARDNESS from 440C at Rockwell C 58 to 62 (NASA draws 440C and 52100 as one curve); not '
           'measured for this steel. Replace with a ball pressed on a pin of our own')
F = lambda f: round((f - 32) / 1.8)


def _v(prop, value=None, *, low=None, high=None, source='', prior=False, note='', basis='cited', direction=''):
    d = dict(property=prop, source=source, is_prior=prior, notes=note, basis=basis, direction=direction)
    return dict(d, kind='range', low=low, high=high) if low is not None else dict(d, kind='value', value=value)


def _hard_contact(prior):
    """the contact limits of bearing steel at Rockwell C 58 to 62. Peak = 1.5 x mean pressure of a round contact"""
    n = (' ' + CARRIED) if prior else ''
    b = 'derived' if prior else 'cited'
    return [
        _v('dentFreePressure', 2.5e9, source=NASA18 + 'plot "Dent Depth vs. Hertz Contact Stress", first 440C point: no '
           'dent at 1.67 GPa mean', prior=prior, basis=b, note='read off the plot; peak = 1.5 x 1.67 GPa. The next point, '
           '2.1 GPa mean, has a dent of 0.15 um.' + n),
        _v('dentLimitPressure', 3.45e9, source=NASA18 + 'table "60NiTi Properties Comparison", Indent Stress Limit 2.3 GPa '
           '(mean) for 440C; 2.4 in the text and 2.5 in table 3 of NTRS 20150004049', prior=prior, basis=b,
           note='peak = 1.5 x 2.3 GPa, the lowest of the three figures; dent of 0.00005 x the ball diameter.' + n),
        _v('yieldStrength', 2.0e9, source=NASA18 + 'plot "Conventional Metals: Elastic Behavior", 440C/52100: straight '
           'to 2 GPa', prior=prior, basis=b, note='read off the plot: the last point on the straight line.' + n)]


A3153 = ('A-A-3153A, Bit, Screwdriver, Male Shank, Hexagonal Tip (US General Services Administration 2002), US government work: '
         'section 3.6 (50 to 64 HRc) and table 2 (torsional loads)')


def _tempered_bit():
    """what a hardened bit must stand: the proof torques of hexagons from 5/32 to 1/2 in. are 994 to 1016 MPa of shear over the
    whole section yielding (T = 0.2887 s^3 x shear yield), so 994 x sqrt 3 in tension"""
    return [_v('yieldStrength', 1720e6, source=A3153, prior=True, basis='derived', note='IMPLIED by the proof torque of the '
               'specification for bits of this hardness (50 HRc is its lower limit), not measured on this steel: the low side, '
               'as a bit passes the proof with something to spare')]


def _iron(comp):
    """composition windows, mass %, with the balance as iron"""
    rest_hi, rest_lo = 100 - sum(c[1] for c in comp), 100 - sum(c[2] for c in comp)
    src = M88 + 'table 3'
    return [('composition', '', '', [_v('massFraction', low=lo, high=hi, source=src, direction=el) if hi > lo else
                                     _v('massFraction', lo, source=src, direction=el) for el, lo, hi in comp]
             + [_v('massFraction', low=rest_lo, high=rest_hi, source=src, direction='Fe', basis='derived',
                   note='the balance; incidental elements of the heat not listed')])]


def _steel():
    return [('physical', '', '', [_v('density', 7850.0, source='as carbon-steel (textbook prior)', prior=True, basis='derived')]),
            ('elastic', '', 'isotropic', [
                _v('youngsModulus', 200e9, source=M88 + 'section 11.1: about 29,000,000 psi at room temperature, the same '
                   'for all heat treatments'),
                _v('poissonsRatio', 0.29, source='as carbon-steel (textbook prior)', prior=True, basis='derived')])]


def _hrc(value, table, note):
    return _v('hardnessHRC', value, source=M88 + table, note=note)


#: name, display, aliases, what it is, sections. Every hardened state is a CONDITION of the one material.
MATERIALS = [
    dict(name='tool-steel-w1', display_name='Plain high-carbon steel, water hardening (AISI W1)', aliases=['w1', 'silver-steel-plain'],
         tags=['steel', TAG, 'driver-bit-candidate'],
         description='Iron with 0.60 to 1.40 %% carbon and nothing else on purpose. Heated to %d to %d C, quenched in brine or '
                     'water, tempered at %d to %d C. Hard all through in small sections; quench cracks and rust are its risks.'
                     % (F(1400), F(1500), F(350), F(650)),
         sections=_iron([('C', 0.60, 1.40)]) + _steel() + [
             ('tribology', 'annealed', '', [_v('hardnessHB', low=159, high=202, source=M88 + 'table 7, W1, annealing')]),
             ('tribology', 'quenched-tempered-175C', '', [_hrc(64.0, 'table 7, W1: tempered 350/650 F, Rockwell C 64/50',
                                                               'the hard end of the range, tempered at 350 F (177 C)')]),
             ('strength', 'quenched-tempered-175C', '', _hard_contact(True)),
             ('strength', 'quenched-tempered-343C', '', _tempered_bit()),
             ('tribology', 'quenched-tempered-343C', '', [_hrc(50.0, 'table 7, W1: tempered 350/650 F, Rockwell C 64/50',
                                                               'the soft end of the range, tempered at 650 F (343 C)')])]),
    dict(name='carburizing-steel-p1', display_name='Low-carbon steel, charcoal carburized (AISI P1)', aliases=['p1', 'case-hardening-steel'],
         tags=['steel', TAG],
         description='Iron with 0.10 %% carbon, packed in charcoal and carbonate in a closed box at %d to %d C until carbon has '
                     'gone in, then hardened from %d to %d C in water or brine and tempered at %d to %d C: a hard skin on a '
                     'tough core, so it does not crack through.' % (F(1650), F(1700), F(1450), F(1475), F(350), F(500)),
         sections=_iron([('C', 0.10, 0.10)]) + _steel() + [
             ('tribology', 'annealed', '', [_v('hardnessHB', low=81, high=100, source=M88 + 'table 7 continued, P1, annealing')]),
             ('tribology', 'carburized-quenched-175C', '', [_hrc(64.0, 'table 7 continued, P1: tempered 350/500 F, Rockwell C '
                                                                 'of case 64/58', 'the case only; tempered at 350 F (177 C)')]),
             ('strength', 'carburized-quenched-175C', '', [
                 dict(x, notes=x['notes'] + ' Of the case, where the contact lies well inside it.')
                 for x in _hard_contact(True) if x['property'] != 'yieldStrength']
              + [_v('caseDepth', low=0.030 * 0.0254, high=0.050 * 0.0254, source=M88 + 'section 5.6a: a carburized depth of '
                    'about 0.030 to 0.050 in. in about 4 hr at 1,700 F, depending on the carburizing agent',
                    note='a rough indication in the source\'s own words')])]),
    dict(name='tool-steel-s4', display_name='Silicon-manganese steel, shock resisting (AISI S4)', aliases=['s4'],
         tags=['steel', TAG, 'driver-bit-candidate'],
         description='Iron with 0.55 %% carbon, 0.80 %% manganese and 2.00 %% silicon: a shock-resisting tool steel with no '
                     'chromium, molybdenum, tungsten or vanadium. Water or brine from %d to %d C, or oil from %d to %d C; '
                     'tempered at %d to %d C.' % (F(1600), F(1700), F(1650), F(1750), F(350), F(800)),
         sections=_iron([('C', 0.55, 0.55), ('Mn', 0.80, 0.80), ('Si', 2.00, 2.00)]) + _steel() + [
             ('tribology', 'annealed', '', [_v('hardnessHB', low=192, high=229, source=M88 + 'table 7, S4, annealing')]),
             ('tribology', 'quenched-tempered-175C', '', [_hrc(60.0, 'table 7, S4: tempered 350/800 F, Rockwell C 60/50',
                                                               'the hard end of the range, tempered at 350 F (177 C)')]),
             ('strength', 'quenched-tempered-175C', '', _hard_contact(True)),
             ('strength', 'quenched-tempered-427C', '', _tempered_bit()),
             ('tribology', 'quenched-tempered-427C', '', [_hrc(50.0, 'table 7, S4: tempered 350/800 F, Rockwell C 60/50',
                                                               'the soft end of the range, tempered at 800 F (427 C)')])]),
    dict(name='silicon-nitride', display_name='Silicon nitride, sintered (bearing grade)', aliases=['si3n4'],
         tags=['ceramic', TAG],
         description='A hard, light ceramic from silicon and nitrogen, sintered near 1700 to 1800 C with an oxide that melts '
                     'between the grains (magnesia and alumina will do; yttria is common and not abundant). Balls are ground '
                     'with diamond. Breaks instead of denting, so its limit is a breaking load, and none is stated here.',
         sections=[('composition', '', '', [_v('massFraction', 60.1, source='Si3N4 stoichiometry', basis='derived', direction='Si'),
                                            _v('massFraction', 39.9, source='Si3N4 stoichiometry', basis='derived', direction='N',
                                               note='sintering oxides (some percent) not counted')]),
                   ('physical', '', '', [_v('density', 3200.0, source=NASA15 + 'table 1')]),
                   ('elastic', '', 'isotropic', [_v('youngsModulus', 310e9, source=NASA15 + 'table 1'),
                                                 _v('poissonsRatio', 0.27, source=NASA15 + 'table 1')]),
                   ('strength', '', '', [_v('flexuralStrength', low=600e6, high=1200e6, source=NASA15 + 'table 1')]),
                   ('tribology', '', '', [_v('hardnessHV', low=1300, high=1500, source=NASA15 + 'table 1')])]),
]

#: hardened conditions of materials other modules hold (compared with, not proposed)
EXTRA = {'stainless-440c': [
    ('elastic', '', 'isotropic', [_v('youngsModulus', 200e9, source=NASA15 + 'table 1'),
                                  _v('poissonsRatio', 0.3, source=NASA15 + 'table 1')]),
    ('tribology', 'hardened', '', [_v('hardnessHRC', low=58, high=62, source=NASA15 + 'table 1')]),
    ('strength', 'hardened', '', _hard_contact(False))]}

#: (material, condition) judged for a seat when none are named: every hardened state above
SEAT_CANDIDATES = [('tool-steel-w1', 'quenched-tempered-175C'), ('carburizing-steel-p1', 'carburized-quenched-175C'),
                   ('tool-steel-s4', 'quenched-tempered-175C'), ('silicon-nitride', ''), ('stainless-440c', 'hardened')]


def rows():
    out = {'MaterialsScienceMaterial': [], 'MaterialSection': [], 'MaterialPropertyValue': []}

    def add(name, sections):
        for section, condition, model, values in sections:
            s, v = section_seed_rows(name, section, values, condition=condition, model=model, contributed_by='mech_fasteners',
                                     provenance_id=PROV)
            out['MaterialSection'].append(s)
            out['MaterialPropertyValue'] += v
    for m in MATERIALS:
        out['MaterialsScienceMaterial'].append(dict(
            name=m['name'], display_name=m['display_name'], description=m['description'], material_kind='pure',
            category='structural', tags_json=json.dumps(sorted(m['tags'])), aliases_json=json.dumps(m['aliases']),
            provenance_id=PROV))
        add(m['name'], m['sections'])
    for name, secs in EXTRA.items():
        add(name, secs)
    return out


def seed_pairs():
    from materialsScience.material_sections import MaterialPropertyValue, MaterialSection
    from materialsScience.materials_basis import MaterialsScienceMaterial
    r = rows()
    return [('MaterialsScienceMaterial', MaterialsScienceMaterial, r['MaterialsScienceMaterial']),
            ('MaterialSection', MaterialSection, r['MaterialSection']),
            ('MaterialPropertyValue', MaterialPropertyValue, r['MaterialPropertyValue'])]
