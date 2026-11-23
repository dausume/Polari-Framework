"""Run with optional isolated mesh dependencies; no live runtime."""
import hashlib
from pathlib import Path
import tempfile
import unittest
import numpy as np
import trimesh
from mesh_contact import load_stl, intersection, rigid_matrix


class MeshContactTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'box.stl'
        self.mesh=trimesh.creation.box(extents=[2,2,2])
        self.write(self.mesh)
    def write(self,mesh):
        self.path.write_bytes(mesh.export(file_type='stl'))
        self.sha=hashlib.sha256(self.path.read_bytes()).hexdigest()
    def load(self,**kw):
        args=dict(sha256=self.sha,units='mm',coordinates='box-local');args.update(kw)
        return load_stl(self.path,**args)
    def test_actual_overlap_and_separation(self):
        body=self.load();identity=np.eye(4);pose=np.eye(4);pose[0,3]=1
        hit=intersection(body,body,a_to_common=identity,b_to_common=pose,common_frame='study')
        self.assertAlmostEqual(hit['mesh_overlap_volume_mm3'],4,places=10)
        self.assertFalse(hit['fit_approved']);self.assertIsNone(hit['clearance_mm'])
        pose[0,3]=3
        miss=intersection(body,body,a_to_common=identity,b_to_common=pose,common_frame='study')
        self.assertTrue(miss['mesh_intersection_empty']);self.assertEqual(miss['mesh_overlap_volume_mm3'],0)
        self.assertEqual(body.solid.volume(),8)
    def test_hash_units_frame_refusal(self):
        for kw in [dict(sha256='0'*64),dict(units='m'),dict(coordinates='')]:
            with self.assertRaises(ValueError):self.load(**kw)
    def test_open_mesh_refusal(self):
        self.write(trimesh.Trimesh(vertices=self.mesh.vertices,faces=self.mesh.faces[:-1],process=False))
        with self.assertRaises(ValueError):self.load()
    def test_inverted_winding_refusal(self):
        mesh=self.mesh.copy();mesh.invert();self.write(mesh)
        with self.assertRaises(ValueError):self.load()
    def test_transform_refusal_and_rotation(self):
        for value in [float('nan'),2,-1]:
            matrix=np.eye(4);matrix[0,0]=value
            with self.assertRaises(ValueError):rigid_matrix(matrix)
        matrix=np.eye(4);matrix[:2,:2]=[[0,-1],[1,0]]
        self.assertTrue(np.array_equal(rigid_matrix(matrix),matrix))
    def test_nonfinite_vertices_refused(self):
        data=bytearray(self.path.read_bytes());data[96:100]=np.float32(float('nan')).tobytes()
        self.path.write_bytes(data);self.sha=hashlib.sha256(data).hexdigest()
        with self.assertRaises(ValueError):self.load()


if __name__=='__main__':unittest.main()
