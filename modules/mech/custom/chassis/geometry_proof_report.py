"""Emit scoped final-pose reports without modifying physical build journals."""
import json,hashlib,sys
from pathlib import Path
try:
 from .geometry_proof_gate import assess
 from .staged_assembly import validate
except ImportError:
 from geometry_proof_gate import assess
 from staged_assembly import validate

def read(p):return json.loads(p.read_text())
def write(p,value):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value,indent=2)+'\n')
def generate(package):
 p=Path(package);validate(p);index=read(p/'index.json');source=(p/index['source_package_ref']).resolve()
 audit=read(p/'proofing/FINAL-POSE-AUDIT.json');inputs=read(p/'proofing/geometry-inputs.json')['occurrences']
 bindings=read(p/index['occurrences_ref']);source_hash=hashlib.sha256((source/'model.json').read_bytes()).hexdigest()
 for ref,binding in bindings.items():
  source_binding=source/binding['source_binding_ref'];provenance=inputs[ref]['native_provenance']
  if 'binding_sha256' in provenance:
   if hashlib.sha256(source_binding.read_bytes()).hexdigest()!=provenance['binding_sha256']:raise ValueError('stale native binding '+ref)
   definition=read(source_binding);native=next(r for r in definition['representations'] if r['kind']=='native-cad')
   if hashlib.sha256((source/native['asset']['path']).read_bytes()).hexdigest()!=provenance['native_asset_sha256']:raise ValueError('stale native asset '+ref)
 gate=assess(audit,source_hash,len(bindings),index.get('source_coverage')=='full-pinned-CAD-display')
 write(p/'proofing/GATE.json',gate)
 between=[f for f in audit['unresolved_interferences'] if f['left']!=f['right']]
 internal=[f for f in audit['unresolved_interferences'] if f['left']==f['right']]
 stage_reports=[]
 for ref,path in index['stage_index'].items():
  stage=read(p/path);scope=set(stage['output_instance_refs'])
  findings=[f for f in audit['unresolved_interferences'] if f['left'] in scope and f['right'] in scope]
  errors=[f for f in audit['kernel_errors'] if f['left'] in scope and f['right'] in scope]
  invalid=[f for f in audit['input_failures'] if f['instance_ref'] in scope]
  stage_reports.append({'stage_ref':ref,'units':len(scope),'intersections':len(findings),'kernel_errors':len(errors),'input_findings':len(invalid),
    'nominal_geometry_status':'blocked' if findings or errors or invalid or not scope else 'passed-within-scoped-audit',
    'source_coverage_only':True,'physical_method_validated':False})
 write(p/'proofing/stage-results.json',stage_reports)
 summary={'display_units':audit['occurrences'],'native_solids':audit['solids'],
          'candidate_pairs_checked':audit['narrow_phase_pairs'],
          'unresolved_between_unit_intersections':len(between),'unresolved_internal_intersections':len(internal),
          'kernel_errors':len(audit['kernel_errors']),'input_findings':len(audit['input_failures']),
          'gate':gate,'pose_verification':read(p/'demos/VERIFICATION.json')}
 write(p/'assessments/current.json',summary)
 lines=['FULL PINNED CAD — FINAL-POSE PROOF',gate['final_pose_geometry_status'].upper(),'',
        f"{audit['occurrences']} display units / {audit['solids']} native solids.",
        f"{audit['narrow_phase_pairs']} candidate solid pairs checked after bounding-box screening.",
        f"{len(between)} between-unit and {len(internal)} within-unit positive-volume intersections remain unresolved.",
        f"{len(audit['kernel_errors'])} kernel checks inconclusive; {len(audit['input_failures'])} input checks require investigation.",'',
        'These are geometric findings, not blanket declarations of physical defects.',
        'Intended fits, simplified envelopes, embedded materials and loaded-state geometry',
        'need explicit disposition. No intersections have been silently waived.',
        'Numeric volume screening is not a material or manufacturing tolerance.',
        'Animation paths are deliberately phased and excluded from this final-pose test.',
        'Physical assembly validation and build checklist completion remain false.','',
        'Largest between-unit findings:']
 for item in sorted(between,key=lambda f:-f['intersection_volume_mm3'])[:25]:
  lines.extend([f"{item['intersection_volume_mm3']:.6f} mm3",'  '+inputs[item['left']]['label'],'  '+inputs[item['right']]['label']])
 (p/'proofing/REPORT.txt').write_text('\n'.join(lines)+'\n')
 return summary
if __name__=='__main__':print(json.dumps(generate(sys.argv[1]),indent=2))
