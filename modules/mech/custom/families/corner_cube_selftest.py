"""Corner cube family: configurations, Matrix/MathShapes agreement, size rules and refusals.

  PYTHONPATH=<framework>:<framework>/modules python3 -m mech.custom.families.corner_cube_selftest
"""
import unittest

from .corner_cube import FAMILY, SOURCE_ROWS, build, configurations, derive_configuration, normalize
from .source_features_selftest import inside


def _probe_points(d):
    c = d['configuration']
    h = c['profile_mm'] / 2
    seat = h - c['seat_wall_mm']
    rh = c['clearance_mm'] / 2
    return {
        'cavity centre': ([0, 0, 0], False),
        'beyond both seats': ([h - 0.4, h - 0.4, 0], True),
        'bevel corner': ([-h + 0.3, -h + 0.3, 0], False),
        'slot key': ([h + 1, -h + 2, 0], True),
        'beside the key': ([h + 1, -h + 2, h - 1], False),
        'face pocket': ([1, 1, h - 0.3], False),
        'square pad': ([h - 2, h - 2, h - 0.3], True),
        'chevron pad': ([-h + 3, h - 3, h - 0.3], True),
        'clearance hole': ([(seat + h) / 2, 0, 0], False),
        'seat wall': ([(seat + h) / 2, 0, rh + c['hole_chamfer_mm'] + 0.3], True),
    }


class CornerCubeTests(unittest.TestCase):
    def test_every_configuration_builds_and_field_agrees(self):
        for key in configurations():
            with self.subTest(configuration=key):
                d = build(FAMILY, dict(units='mm', configuration=key))
                self.assertTrue(d['math_bundle']['rows']['MatrixEquationDefinition'])
                for name, (point, expected) in _probe_points(d).items():
                    # inside() raises if the Matrix field and MathShapes disagree
                    self.assertEqual(inside(d, point), expected, '%s %s' % (key, name))

    def test_blend_removes_the_groin_and_keeps_the_pillar(self):
        d = build(FAMILY, dict(units='mm', configuration='3030'))
        # reference STEP: blend surface crosses the diagonal at u = 8.685 at z = 0 (counterbore r 7.0)
        self.assertFalse(inside(d, [8.2, 8.2, 0]))
        self.assertTrue(inside(d, [9.3, 9.3, 0]))
        self.assertTrue(inside(d, [10.0, 1.0, 7.3]))           # counterbore wall outside the contact wedge stays

    def test_rules_reproduce_the_sources_where_they_apply(self):
        for key, screw in (('2020', 'M6'), ('3030', 'M8')):
            src = SOURCE_ROWS[key]
            der = derive_configuration(src['profile_mm'], src['slot_width_mm'], screw)
            for item in ('clearance_mm', 'hole_chamfer_mm', 'bevel_xy_mm', 'pad_gap_mm', 'pad_diagonal_mm',
                         'pad_corner_mm', 'seat_wall_mm', 'mouth_depth_mm'):
                self.assertAlmostEqual(der[item], src[item], places=3, msg='%s %s' % (key, item))
        # the counterbore rule is deliberately not the source: ISO button head dk max + 1.0
        self.assertEqual(derive_configuration(30, 8, 'M8')['counterbore_mm'], 15.0)

    def test_vendor_families_are_separate_rows(self):
        rows = configurations()
        self.assertEqual((rows['4040-item-8']['slot_width_mm'], rows['4040-item-8']['screw']), (8.0, 'M8'))
        self.assertEqual((rows['4040-misumi-hfs8']['slot_width_mm'], rows['4040-misumi-hfs8']['screw']), (10.0, 'M12'))
        for key, r in rows.items():
            self.assertEqual(r['status'] == 'source-measured', key in SOURCE_ROWS)
            self.assertLessEqual(r['bevel_xy_mm'], r['counterbore_mm'], key)

    def test_refusals(self):
        bad = [dict(units='in', configuration='2020'), dict(units='mm', configuration='9090'),
               dict(units='mm', configuration='2020', extra=1),
               dict(units='mm', configuration='2020', overrides=dict(colour=1)),
               dict(units='mm', configuration='2020', overrides=dict(counterbore_mm=7.0)),
               dict(units='mm', configuration='2020', overrides=dict(bevel_xy_mm=13)),
               dict(units='mm', configuration='2020', overrides=dict(seat_wall_mm=0.5)),
               dict(units='mm', configuration='3030', overrides=dict(screw_length_mm=8))]
        for p in bad:
            with self.subTest(parameters=p), self.assertRaises(ValueError):
                normalize(p)

    def test_override_is_a_new_design(self):
        base = build(FAMILY, dict(units='mm', configuration='2020'))
        edited = build(FAMILY, dict(units='mm', configuration='2020', overrides=dict(counterbore_mm=13.5)))
        self.assertEqual(edited['configuration']['status'], 'edited source-measured')
        self.assertNotEqual(base['math_bundle']['shape_ref'], edited['math_bundle']['shape_ref'])
        self.assertEqual(base['features'][0]['fastener']['part'], 'separate')


if __name__ == '__main__':
    unittest.main()
