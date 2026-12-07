"""Configurable extrusion profiles: lattice math, requirements, Matrix/MathShapes parity, and the row operations.

  PYTHONPATH=<framework>:<framework>/modules python3 -m mech.custom.extrusion_rows_selftest
"""
import json
import math
import random
import unittest
from types import SimpleNamespace

from mech.custom import extrusion_rows as ops
from mech.custom.families import extrusion_lattice as el


def _stub():
    return SimpleNamespace(objectTables={})


def _row(m, cls, name):
    return m.objectTables[cls][name]


class LatticeMath(unittest.TestCase):
    def test_presets_are_valid_and_match_catalogue_slot_counts(self):
        expect = {'30-1-slot': 1, '30-2-adjacent': 2, '30-2-opposite': 2, '30-3-adjacent': 3, '30-4': 4, '30x60-6': 6,
                  '60x60-8': 8, '120x30-s6': 10, '120x120-s8-hollow': 12}
        ps = el.presets()
        for k, n in expect.items():
            tree, f, _ = el.profile_tree(ps[k]['spec'])
            self.assertEqual(len(f['slots']), n, k)
        hollow = ps['120x120-s8-hollow']['spec']
        self.assertEqual(len(el.profile_tree(hollow)[1]['bores']), 8)
        self.assertTrue(all(v == 'smooth' for k, v in hollow['sides'].items()
                            if (int(k.split(',')[0]) + el.OUT[k[-1]][0], int(k.split(',')[1]) + el.OUT[k[-1]][1]) == (1, 1)))

    def test_section_area_against_closed_form(self):
        # solid cell, smooth sides: p^2 - bore - 4 corner roundings (r^2 - pi r^2 / 4)
        spec = el.default_spec('p30-s8', side='smooth', support='solid')
        s = el.section_properties(*el.profile_tree(spec)[::2], step_mm=0.02)
        sysd = el.SYSTEMS['p30-s8']
        r = sysd['corner_radius_mm']
        exact = 30 * 30 - math.pi * (sysd['bore_mm'] / 2) ** 2 - 4 * (r * r - math.pi * r * r / 4)
        self.assertAlmostEqual(s['area_mm2'], exact, delta=exact * 0.001)
        # square minus bore minus the four corner spandrels (area r^2(1 - pi/4), centroid r(10 - 3 pi)/(12 - 3 pi) in from each edge)
        a = r * r * (1 - math.pi / 4)
        yc = 15 - r * (10 - 3 * math.pi) / (12 - 3 * math.pi)
        ixx = 30 ** 4 / 12 - math.pi * (sysd['bore_mm'] / 2) ** 4 / 4 - 4 * a * yc ** 2
        self.assertAlmostEqual(s['ixx_mm4'], ixx, delta=ixx * 0.001)
        self.assertEqual(s['centroid_mm'], [0.0, 0.0])

    def test_matrix_and_mathshapes_agree_with_numpy(self):
        from mech.custom.families.source_features_selftest import inside
        rnd = random.Random(7)
        for key in ('30-2-adjacent', '30x60-6'):
            spec = el.presets()[key]['spec']
            d = el.build(el.FAMILY, spec)
            tree, _, b = el.profile_tree(spec)
            for _ in range(40):
                x, y = rnd.uniform(b[0], b[1]), rnd.uniform(b[2], b[3])
                import numpy as np
                want = bool(el.evaluate(tree, np.array([x]), np.array([y]))[0])
                # inside() asserts Matrix == MathShapes itself; here it must also equal the numpy field
                self.assertEqual(inside(d, [x, y, 500.0]), want, (key, x, y))

    def test_requirements_name_the_element(self):
        spec = el.default_spec('p30-s8', 2, 1)
        spec['cells']['1,0'] = 'plus-webs'                    # boundary stays hollow -> refused
        problems = el.check(spec)
        self.assertEqual([p['rule'] for p in problems], ['hollow-needs-x-ties'])
        self.assertEqual(problems[0]['element'], 'boundary 0,0,E')
        spec = el.default_spec('p30-s8', 3, 1)
        spec['cells']['1,0'] = 'open'
        self.assertIn('connected', [p['rule'] for p in el.check(el.complete(spec))])
        with self.assertRaises(ValueError):
            el.normalize(dict(units='mm', system='p30-s8', nx=9, ny=1))
        with self.assertRaises(ValueError):
            el.normalize(dict(units='mm', system='nope', nx=1, ny=1))

    def test_open_centre_exposes_inner_faces(self):
        spec = el.default_spec('p40-s8', 3, 3)
        spec['cells']['1,1'] = 'open'
        spec = el.complete(spec)
        self.assertIn('1,0,N', spec['sides'])                # face toward the void is a side now
        self.assertNotIn('0,0,E', spec['sides'])
        self.assertEqual(len(spec['sides']), 16)


class CoresAndJunctions(unittest.TestCase):
    def test_core_kinds_change_the_centre(self):
        import numpy as np
        base = el.default_spec('p30-s8')
        area = {}
        for kind in el.CORE_KINDS:
            spec = el.normalize(dict(base, cores={'0,0': kind}))
            tree, feats, b = el.profile_tree(spec)
            area[kind] = el.section_properties(tree, b)['area_mm2']
            centre = bool(el.evaluate(tree, np.array([0.0]), np.array([0.0]))[0])
            self.assertEqual(centre, kind in ('solid', 'none'), kind)          # solid core, or the ties crossing where no core is
            self.assertEqual(len(feats['bores']), 1 if kind in ('tapped-bore', 'screw-port') else 0, kind)
        self.assertGreater(area['solid'], area['tapped-bore'])
        self.assertGreater(area['tapped-bore'], area['hollow-tube'])
        self.assertNotEqual(area['tapped-bore'], area['none'])        # no core is not automatically lighter: the X crossing stays

    def test_junction_tube_needs_tying_in(self):
        spec = el.default_spec('p30-s8', 2, 2)
        self.assertEqual(spec['junctions'], {'1,1': 'open'})
        tube = el.normalize(dict(spec, junctions={'1,1': 'tube'}))
        self.assertEqual([b['id'] for b in el.profile_tree(tube)[1]['bores']][-1], 'junction-bore-1-1')
        webs = el.default_spec('p30-s8', 2, 2, support='plus-webs')         # webs reach faces, not corners; boundaries hollow? no: wall
        webs = el.complete(dict(webs, boundaries={k: 'wall' for k in webs['boundaries']}))
        self.assertEqual(el.check(dict(webs, junctions={'1,1': 'tube'})), [])          # a wall meets the vertex
        loose = el.default_spec('p30-s8', 2, 2, support='solid')
        loose = dict(el.complete(loose), boundaries={k: 'hollow' for k in loose['boundaries']})
        rules = {p['rule'] for p in el.check(dict(loose, junctions={'1,1': 'tube'}))}
        self.assertIn('junction-tied', rules)


class Beams(unittest.TestCase):
    def setUp(self):
        from mech.custom.families import extrusion_beam as eb
        self.eb = eb
        self.full = el.default_spec('p30-s8', 2, 2)

    def test_machined_cell_keeps_continuity_and_stock_rule(self):
        beam = dict(units='mm', process='machined-from-stock', segments=[
            dict(length_mm=200, profile=self.full), dict(length_mm=300, machined={'from': 1, 'remove_cells': ['1,1']}),
            dict(length_mm=200, profile=self.full)])
        a = self.eb.analyse(beam)
        self.assertEqual(a['problems'], [])
        self.assertEqual(a['stock_segment'], 1)
        self.assertEqual(a['through_cells'], ['0,0', '0,1', '1,0'])
        self.assertEqual(a['transitions'][0]['changes'], ['machined away: cell 1,1'])
        self.assertEqual(a['transitions'][0]['overlap_fraction'], 1.0)
        cut = [r for r in a['slot_runs'] if r['side'] == '1,1,E']
        self.assertEqual([r['ends'] for r in cut], ['start open', 'end open'])
        d = self.eb.build(self.eb.FAMILY, beam, emit_equations=False)
        self.assertLess(d['sections'][1]['area_mm2'], d['sections'][0]['area_mm2'])
        self.assertEqual(d['governing']['min_ixx_mm4'], d['sections'][1]['ixx_mm4'])

    def test_opening_a_cell_is_not_machining(self):
        opened = el.complete(dict(self.full, cells=dict(self.full['cells'], **{'1,1': 'open'})))
        beam = dict(units='mm', process='machined-from-stock',
                    segments=[dict(length_mm=100, profile=self.full), dict(length_mm=100, profile=opened)])
        self.assertEqual([p['rule'] for p in self.eb.analyse(beam)['problems']], ['machined-stock'])
        beam['process'] = 'printed'                    # printed / joined: new slot walls are allowed
        self.assertEqual(self.eb.analyse(beam)['problems'], [])

    def test_continuity_needs_one_shared_cell(self):
        left = el.complete(dict(el.default_spec('p30-s8', 2, 1), cells={'0,0': 'x-ties', '1,0': 'open'}))
        right = el.complete(dict(el.default_spec('p30-s8', 2, 1), cells={'0,0': 'open', '1,0': 'x-ties'}))
        beam = dict(units='mm', segments=[dict(length_mm=100, profile=left), dict(length_mm=100, profile=right)])
        self.assertEqual([(p['rule'], p['element']) for p in self.eb.analyse(beam)['problems']], [('continuity', 'transition 1')])
        other = el.default_spec('p30-s8', 3, 1)
        beam = dict(units='mm', segments=[dict(length_mm=100, profile=left), dict(length_mm=100, profile=other)])
        self.assertEqual([p['rule'] for p in self.eb.analyse(beam)['problems']], ['same-lattice'])


class Fittings(unittest.TestCase):
    def setUp(self):
        from mech.custom.families import extrusion_fittings as ef
        self.ef = ef

    def test_published_plates_reproduced_from_the_rules(self):
        def corner(r, theta):
            return r * r * (1 / math.tan(theta / 2) - (math.pi - theta) / 2)
        q, e = math.pi / 2, 3 * math.pi / 4
        # closed forms from the reference dimensions (8020parts 40-43xx.scad, openbuildsParts connectors.scad)
        expect = {
            'openbuilds-20-90deg': (60 * 60 - 40 * 40 / 2 - 5 * math.pi * 2.65 ** 2, 5),
            '8020-40-4351': (120 * 120 - 80 * 80 / 2 - 3 * corner(2, q) - 2 * corner(2, e) - 5 * math.pi * 4.15 ** 2, 5),
            '8020-40-4328': (160 * 160 - 80 * 80 / 2 - 3 * corner(2, q) - 2 * corner(2, e) - 12 * math.pi * 4.15 ** 2, 12),
            '8020-40-4350': (80 * 120 - 40 * 80 / 2 - 3 * corner(2, q) - corner(2, math.pi - math.atan(2))
                             - corner(2, q + math.atan(0.5)) - 4 * math.pi * 4.15 ** 2, 4),
        }
        p = self.ef.presets()
        for key, (area, holes) in expect.items():
            f = self.ef.build(self.ef.FAMILY, p[key]['cfg'], emit_equations=False)['fitting']
            self.assertAlmostEqual(f['area_mm2'], area, delta=area * 5e-4, msg=key)
            self.assertEqual(len(f['holes_mm']), holes, key)
        _, holes, _, _ = self.ef.plate_tree(dict(p['8020-40-4328']['cfg']))
        self.assertEqual(sorted(holes), sorted((20.0 + 40 * i, 20.0 + 40 * j) for i, j in
                                               [(0, 0), (1, 0), (2, 0), (3, 0), (0, 1), (1, 1), (2, 1), (3, 1), (0, 2), (1, 2), (0, 3), (1, 3)]))

    def test_rules(self):
        base = dict(kind='plate', system='p40-s10', shape='straight', a=3, material='steel', fit='medium', head='countersunk')
        with self.assertRaises(ValueError):                      # 3.2 mm steel cannot hold an M8 countersunk head
            self.ef.build(self.ef.FAMILY, base, emit_equations=False)
        f = self.ef.build(self.ef.FAMILY, dict(base, material='aluminium'), emit_equations=False)['fitting']
        self.assertEqual((f['thickness_mm'], f['hole_mm'], f['screw']), (6.0, 9.0, 'M8'))
        cap = self.ef.build(self.ef.FAMILY, dict(kind='end-cap', profile=el.default_spec('p30-s8', 1, 2)), emit_equations=False)['fitting']
        self.assertEqual((cap['keys'], cap['screws']), (6, 2))
        cov = self.ef.build(self.ef.FAMILY, dict(kind='slot-cover', system='p20-s6', length_mm=250), emit_equations=False)['fitting']
        self.assertAlmostEqual(cov['volume_mm3'], cov['section_mm2'] * 250, places=0)


class RowOperations(unittest.TestCase):
    def test_refresh_copy_configure_and_download(self):
        m = _stub()
        out = ops.extrusion_refresh(m)
        self.assertEqual(out['valid'], out['presets'])
        self.assertEqual(_row(m, 'MechExtrusionProfile', '30-4')['status'], 'valid')
        self.assertEqual(ops.extrusion_set_parameter(m, profile='30-4', key='nx', value=2)['status'], 409)
        new = ops.extrusion_copy(m, profile='30-4')['profile']
        self.assertEqual(new, 'custom-1')
        self.assertEqual(ops.extrusion_set_parameter(m, profile=new, key='nx', value=3)['status'], 'valid')
        row = _row(m, 'MechExtrusionProfile', new)
        self.assertEqual((row['nx'], row['slot_count']), (3, 8))
        listed = [r for r in m.objectTables['MechExtrusionElement'].values() if r['listed_under'] == new + ':boundary']
        self.assertEqual(len(listed), 2)
        # plus-webs next to a hollow boundary is kept but refused, naming the boundary
        out = ops.extrusion_set_kind(m, profile=new, element='cell:1,0', kind='plus-webs')
        self.assertEqual(out['status'], 'refused')
        self.assertTrue(all(p['rule'] == 'hollow-needs-x-ties' for p in out['problems']))
        out = ops.extrusion_set_kind(m, profile=new, element='boundary:0,0,E', kind='boundary-wall')
        out = ops.extrusion_set_kind(m, profile=new, element='boundary:1,0,E', kind='wall')
        self.assertEqual(out['status'], 'valid')
        out = ops.extrusion_set_kind(m, profile=new, element='side:0,0,N', kind='smooth')
        self.assertEqual((out['status'], _row(m, 'MechExtrusionProfile', new)['slot_count']), ('valid', 7))
        self.assertEqual(ops.extrusion_set_kind(m, profile=new, element='side:0,0,N', kind='x-ties')['status'], 400)
        # shrinking unlists elements instead of deleting them
        ops.extrusion_set_parameter(m, profile=new, key='nx', value=1)
        gone = _row(m, 'MechExtrusionElement', new + '|cell:2,0')
        self.assertEqual((gone['listed'], gone['listed_under']), ('no', ''))
        pkg = json.loads(ops.extrusion_definition(m, profile=new)['text'])
        self.assertEqual(pkg['schema'], 'polari.family-math-definition.v1')
        self.assertTrue(pkg['math_bundle']['rows']['MatrixEquationDefinition'])
        self.assertTrue(ops.extrusion_drawing(m, profile=new)['text'].startswith('<svg'))

    def test_beam_rows(self):
        m = _stub()
        ops.extrusion_refresh(m)
        b = ops.beam_new(m, profile='60x60-8')['beam']
        self.assertEqual(_row(m, 'MechExtrusionBeam', b)['status'], 'valid')
        self.assertEqual(ops.beam_machine(m, beam=b, segment=b + '|01')['status'], 'valid')
        out = ops.beam_toggle_cell(m, beam=b, segment=2, cell='1,1')
        self.assertEqual(out['status'], 'valid')
        cell = _row(m, 'MechExtrusionSegmentCell', b + '|02|1,1')
        self.assertEqual(cell['state'], 'machined away')
        ops.beam_append(m, beam=b, profile='60x60-8')
        ops.beam_set_process(m, beam=b, process='process-machined-from-stock')
        row = _row(m, 'MechExtrusionBeam', b)
        self.assertEqual((row['status'], row['stock_segment'], row['segment_count']), ('valid', 1, 3))
        self.assertEqual(row['through_cells'], '0,0 0,1 1,0')
        t = _row(m, 'MechExtrusionTransition', b + '|t01')
        self.assertEqual((t['ok'], t['continuous_cells']), ('yes', '0,0 0,1 1,0'))
        self.assertEqual(ops.beam_remove_segment(m, beam=b, segment=1)['status'], 409)     # stock of segment 2
        self.assertEqual(ops.beam_set_length(m, beam=b, segment=2, value=250)['status'], 'valid')
        self.assertEqual(_row(m, 'MechExtrusionBeam', b)['length_mm'], 1000 + 250 + 100)
        pkg = json.loads(ops.beam_definition(m, beam=b)['text'])
        self.assertEqual(len(pkg['sections']), 3)

    def test_fitting_rows(self):
        m = _stub()
        out = ops.extrusion_refresh(m)
        self.assertEqual(out['fittings'], len(m.objectTables['MechExtrusionFitting']))
        f = ops.fitting_copy(m, fitting='x-plate-40')['fitting']
        self.assertEqual(ops.fitting_set_choice(m, fitting=f, choice='plate-head-countersunk')['status'], 'refused')
        self.assertEqual(ops.fitting_set_choice(m, fitting=f, choice='plate-material-aluminium')['status'], 'valid')
        self.assertEqual(ops.fitting_set_parameter(m, fitting=f, key='a', value=2)['status'], 'valid')
        self.assertEqual(_row(m, 'MechExtrusionFitting', f)['hole_count'], 9)
        self.assertEqual(ops.fitting_set_choice(m, fitting='x-plate-40', choice='plate-hull-yes')['status'], 409)
        b = ops.beam_new(m, profile='30-2-opposite')['beam']
        out = ops.beam_fittings(m, beam=b)
        kinds = sorted(_row(m, 'MechExtrusionFitting', n)['kind'] for n in m.objectTables['MechExtrusionFitting'] if n.startswith(b + '|'))
        self.assertEqual(kinds, ['end-cap', 'end-cap', 'slot-cover', 'slot-cover'])
        self.assertEqual(out['valid'], 4)
        self.assertIn('MathShapeDefinition', json.loads(ops.fitting_definition(m, fitting=f)['text'])['math_bundle']['rows'])

    def test_any_core_material(self):
        from types import SimpleNamespace as NS
        from mech.custom.material_core_selftest import M as CORE
        from materialsScience.materials_basis_seed import SEED_MS_MATERIALS
        from materialsScience.bio_alloys_seed import SEED_BIO_ALLOY_MATERIALS
        m = _stub()
        for cls, rows in CORE.objectTables.items():
            m.objectTables[cls] = dict(rows)
        for r in SEED_MS_MATERIALS + SEED_BIO_ALLOY_MATERIALS:          # waxes, bio-steel: identities from materialsScience
            m.objectTables['MaterialsScienceMaterial'][r['name']] = NS(**dict(dict(aliases_json='[]'), **r))
        ops.extrusion_refresh(m)
        row = _row(m, 'MechExtrusionProfile', '30-4')
        self.assertAlmostEqual(row['mass_kg_per_m'], row['area_mm2'] * 2700 / 1e6, places=3)
        self.assertAlmostEqual(row['ei_x_nm2'], 69.5e9 * row['ixx_mm4'] * 1e-12, places=0)
        p = ops.extrusion_copy(m, profile='30-4')['profile']
        ops.extrusion_set_material(m, profile=p, material='kh-8')
        row = _row(m, 'MechExtrusionProfile', p)
        self.assertEqual((row['material_ref'], row['e_axial_gpa']), ('wood-pp-composite', 6.2))
        self.assertIn('flexural', row['material_status'])
        ops.extrusion_set_material(m, profile=p, material='wfc-8')
        row = _row(m, 'MechExtrusionProfile', p)
        self.assertEqual(row['ei_x_nm2'], -1.0)
        self.assertIn('stiffness unassessed', row['material_status'])
        self.assertGreater(row['mass_kg_per_m'], 0)
        ops.extrusion_set_material(m, profile=p, material='8020-frp')
        st = _row(m, 'MechExtrusionProfile', p)['material_status']
        self.assertIn('extrusion not applicable to glass-pu-pultruded: made by pultrusion', st)
        self.assertIn('no extrusion route', st)
        ops.extrusion_set_process(m, profile=p, process='profile-process-pultrusion')
        row = _row(m, 'MechExtrusionProfile', p)
        self.assertNotIn('route', row['material_status'])
        self.assertIn('orthotropic', row['material_status'])
        self.assertTrue(45 < row['e_axial_gpa'] < 50)
        ops.extrusion_set_material(m, profile=p, material='beeswax')
        row = _row(m, 'MechExtrusionProfile', p)
        self.assertEqual((row['material_ref'], row['mass_kg_per_m']), ('beeswax', -1.0))
        self.assertIn('density not held', row['material_status'])
        b = ops.beam_new(m, profile=p)['beam']
        out = ops.beam_set_material(m, beam=b, material='plain-bio-steel')
        self.assertEqual(out['status'], 'valid')
        self.assertIn('unassessed', _row(m, 'MechExtrusionBeam', b)['material_status'])
        self.assertEqual(ops.beam_set_material(m, beam=b, material='unobtainium')['status'], 404)
        f = ops.fitting_copy(m, fitting='8020-40-4351')['fitting']
        ops.fitting_set_material(m, fitting=f, material='stainless-316l')
        fr = _row(m, 'MechExtrusionFitting', f)
        self.assertAlmostEqual(fr['mass_g'], fr['volume_mm3'] * 8000 / 1e6, places=1)

    def test_seed_contract(self):
        from mech import mech_extrusion_seed as seed
        names = {c for c, _, _ in seed.extrusion_seed_pairs()}
        self.assertTrue(set(seed.EXTRUSION_CLASSES) <= names)
        sols = {s['name'] for s in seed.SEED_EXTRUSION_SOLUTIONS}
        self.assertIn('mech-run-extrusion-set-kind', sols)
        from mech.mech_extrusion_page import SEED_MECH_EXTRUSION_PAGE_DISPLAYS as pages
        text = pages[0]['definition']
        for s in sols:
            if s != 'mech-run-extrusion-refresh' or 'Refresh catalogue' in text:
                self.assertIn(s, text, s)


if __name__ == '__main__':
    unittest.main()
