import copy
import unittest
from . import rail_carriage_interface as interface
from . import source_slider
from .source_slider_selftest import measurement


def fixture():
    d = source_slider.build(measurement())
    names = ['Carriage Screw', 'Carriage Screw (1)', 'Carriage Screw (2)',
             'Carriage Screw (3)', 'Rail End', 'Bearing Return', 'Rail End (1)',
             'Bearing Return (1)', 'Carriage Body']
    cs = [dict(solid_index=i, step_entity=100+i, source_name=name,
               identity_face_signature_sha256='c'*64, identity_original_face_signature_sha256='c'*64,
               identity_volume_delta_mm3=0, volume_mm3=1,
               local_bounds_mm=[[0, 1]]*3, rail_frame_bounds_mm=[[0, 1]]*3,
               overlap_mm3=.003 if name.startswith('Rail End') else 0,
               faces_near_rail=[]) for i, name in enumerate(names)]
    o = dict(slider_revision=d['revision'], rail_pd=1,
             source_pins=[dict(sha256='a'*64)]*2, components=cs,
             rail_faces=[dict(face_index=1, surface='Cylinder', axis=[0, 0, 1],
                              center=[0, 0, 0], radius=.8)],
             samples=[dict(q_mm=q, contained=True,
                           frame_residual=dict(transverse_mm=0, axial_error_mm=0, rotation_max=0),
                           components=[dict(solid_index=i, overlap_mm3=cs[i]['overlap_mm3'], distance_mm=0)
                                       for i in range(9)]) for q in [-25, 0, 95]])
    return d, o


class InterfaceTests(unittest.TestCase):
    def test_prescribed_pose_and_physical_refusal(self):
        d, o = fixture(); model = interface.build(d, o)
        self.assertEqual(interface.pose(model, 10), source_slider.pose(d, 10))
        for mode in ['physical', 'contact', 'collision-free', 'retained']:
            with self.assertRaises(ValueError): interface.pose(model, 10, mode=mode)
        self.assertIsNone(model['operating_limits_mm'])
        self.assertFalse(model['qualification']['physical_fit'])
        self.assertEqual(model['components'][4]['overlap_mm3'], .003)

    def test_stale_missing_and_misidentified_native_evidence(self):
        for edit in [lambda o: o.update(slider_revision='stale'),
                     lambda o: o['source_pins'][0].update(sha256='b'*64),
                     lambda o: o['components'].pop(),
                     lambda o: o['components'][4].update(source_name='Seal'),
                     lambda o: o['components'][4].update(identity_volume_delta_mm3=.001),
                     lambda o: o['components'][4].update(identity_face_signature_sha256='b'*64),
                     lambda o: o['samples'].pop(),
                     lambda o: o['samples'][0]['components'].pop(),
                     lambda o: o['samples'][1]['components'][4].update(overlap_mm3=0),
                     lambda o: o['samples'][0]['frame_residual'].update(axial_error_mm=.01)]:
            d, o = fixture(); edit(o)
            with self.assertRaises(ValueError): interface.build(d, o)

    def test_tampering_does_not_upgrade_qualification(self):
        model = interface.build(*fixture())
        for key, value in [('operating_limits_mm', [-25, 95]),
                           ('qualification', {'physical_fit': True}),
                           ('revision', 'fake')]:
            changed = copy.deepcopy(model); changed[key] = value
            with self.assertRaises(ValueError): interface.pose(changed, 0)

    def test_margin_intervals_are_not_travel_approval(self):
        model = interface.build(*fixture())
        interval = interface.study_interval(model, 2, 3)
        self.assertEqual(interval['interval_mm'], [-23, 92])
        self.assertIsNone(interval['operating_limits_mm'])
        self.assertFalse(interval['retention_verified'])
        for a, b in [(-1, 0), (True, 0), (float('nan'), 0), (100, 30)]:
            with self.assertRaises(ValueError): interface.study_interval(model, a, b)


if __name__ == '__main__': unittest.main()
