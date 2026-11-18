"""Package source geometry, candidate fastener and evidence for Blender.

Usage: python -m mech.custom.chassis.package_corner --artifacts DIR
Assets retain separate source-global and procedural-local coordinate conventions.
No installed fastener or full-chassis completion is inferred from this package.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path


def build(root):
    root = Path(root)
    corner = root/'source/corner'
    datum = json.loads((corner/'DATUMS.json').read_text())
    def asset(path):
        return {'path': str(path.relative_to(root)),
                'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
    objects = []
    for row in datum['source_objects']:
        objects.append(dict(instance_ref='voron-v02-source-corner-'+row['name'],
                            label=row['label'], mesh=asset(corner/(row['name']+'.stl')),
                            mesh_coordinates='source-whole-printer-global-mm',
                            final_pose={'origin_mm':[0,0,0], 'quaternion_wxyz':[1,0,0,0]},
                            status='source-geometry-snapshot', animation_offset=None))
    candidate = dict(id='candidate-iso7380-1-M3x10', installed_instance_ref=None,
                     mesh=asset(root/'fasteners/iso7380-1-M3x10.stl'),
                     mesh_coordinates='local-mm; underhead z=0; shank toward -z',
                     final_pose={'origin_mm': datum['provisional_screw_placement']['underhead_axis_point_mm'],
                                 'quaternion_wxyz':[math.sqrt(.5), 0, math.sqrt(.5), 0]},
                     status='derived-candidate-not-installed',
                     placement_basis=datum['provisional_screw_placement'],
                     thread_field_binding='threads/examples/m3-external-rh-basic.json',
                     thread_field_relation='Basic mathematical reference differs from manufactured workbench profile; align datum and phase explicitly before comparison.')
    recipe = dict(schema='polari.assembly-process.v1', assembly_ref='voron-v02-source-corner',
                  part_refs=[o['instance_ref'] for o in objects],
                  initial_facts={'source_snapshot_loaded':True, 'screw_installed':False,
                                 'tapped_end_verified':False, 'head_slot_fit_verified':False},
                  operations=[dict(id='inspect-source-corner', kind='inspect', requires=[],
                    part_refs=[o['instance_ref'] for o in objects],
                    preconditions={'source_snapshot_loaded':True}, effects={'source_corner_inspected':True},
                    evidence=[{'kind':'source-datum', **asset(corner/'DATUMS.json')}]),
                    dict(id='review-driver-access-with-screw-absent', kind='inspect',
                    requires=['inspect-source-corner'], part_refs=[o['instance_ref'] for o in objects],
                    preconditions={'screw_installed':False}, effects={'shaft_access_reviewed':True},
                    evidence=[{'kind':'BRep-envelope', **asset(root/'tool-access/TOOL_ACCESS.json')}])],
                  pending_operations=[
                    {'manual_pages':[27], 'action':'prepare tapped B end and loosely fit M3x10',
                     'blocked_on':['threaded beam-end geometry','fit/runout/entry and engagement measurement']},
                    {'manual_pages':[54,55], 'action':'slide E side member over prepared screw head',
                     'blocked_on':['head-slot fit','manual approach direction and full swept clearance']},
                    {'manual_pages':[56,57], 'action':'fit rear upright, position and tighten joints',
                     'blocked_on':['reserved nuts accounted','all fastening instances','contact and tightening model']}])
    from .process import validate
    from .corner_rows import resolve_part_refs
    validate(recipe)
    resolve_part_refs(recipe, json.loads((root/'assembly/ROWS.json').read_text()))
    return dict(schema='polari.chassis-scene.v1', assembly_ref=recipe['assembly_ref'],
                units={'geometry':'mm', 'blender_scale':.001, 'rotation':'rad'},
                transforms='Rigid active quaternion wxyz; translation mm. Apply source-global mesh pose identity. Animation offsets never overwrite final_pose.',
                objects=objects, candidates=[candidate], process=recipe,
                evidence=[asset(corner/'DATUMS.json'),asset(root/'fasteners/REPORT.json'),
                          asset(root/'tool-access/TOOL_ACCESS.json')],
                physical_status='Source geometry and shaft-envelope checks only; no completed assembly or contact dynamics.',
                manual_sha256='69f989092ea63b60a15407ce1c4b4f9e260702330ae00416a059eb705d5170fe')


def main():
    p=argparse.ArgumentParser();p.add_argument('--artifacts',required=True);a=p.parse_args()
    root=Path(a.artifacts);out=root/'assembly';out.mkdir(exist_ok=True)
    (out/'SCENE.json').write_text(json.dumps(build(root),indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main()
