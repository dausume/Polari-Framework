import copy
import tempfile
import unittest
from pathlib import Path
from contracts import sha
from chassis_contracts import validate_loose_bound

class BoundValidation(unittest.TestCase):
    def test_corrupt_evidence_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);report=dict(schema='polari.blender-loose-tool-bound/1',passed=True,shaft_length_mm=25.,cases=[])
            for key,path in [('study_sha256','assembly/LOOSE-STUDY.json'),('source_sha256','source/corner/Source_rear_right_blind_corner.FCStd'),('screw_sha256','joint-fit/WB_M3x10_loose_insertion_common_frame.step')]:
                f=root/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(path);report[key]=sha(f)
            for name in ['outside-roll-bound','complete-translation','wrong-roll-negative']:
                contacts=[dict(object=n,overlap_mm3=0.,distance_mm=.1) for n in ['Part__Feature011','Part__Feature010','Part__Feature001','candidate-screw']]
                if name=='wrong-roll-negative':contacts[-1].update(overlap_mm3=.2,distance_mm=0.)
                report['cases'].append(dict(case=name,contacts=contacts,total_overlap_mm3=sum(c['overlap_mm3'] for c in contacts)))
            validate_loose_bound(root,report)
            def reject(mutator):
                bad=copy.deepcopy(report);mutator(bad)
                with self.assertRaises(ValueError):validate_loose_bound(root,bad)
            for key in ['study_sha256','source_sha256','screw_sha256']:reject(lambda r,k=key:r.update({k:'0'*64}))
            reject(lambda r:r['cases'][0]['contacts'][0].update(distance_mm=float('nan')))
            reject(lambda r:r['cases'][0]['contacts'][0].update(overlap_mm3=-1))
            reject(lambda r:r['cases'][0].update(total_overlap_mm3=.1))
            reject(lambda r:r['cases'][1]['contacts'].pop())
            reject(lambda r:r['cases'].append(r['cases'][0]))
            reject(lambda r:r.update(passed=False))
            reject(lambda r:r.update(shaft_length_mm=50))
if __name__=='__main__':unittest.main()
