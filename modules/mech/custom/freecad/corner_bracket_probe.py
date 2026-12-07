"""@module mech.custom.freecad.corner_bracket_probe
~/opt/freecad/bin/freecadcmd this.py   (BRACKET_OUT=dir to also write STEP files; the record is always rewritten)

FreeCAD B-rep proof for the corner-bracket recipe (parametric_parts 'corner-bracket', a NEW design; the numbers are
custom/frame_brackets.design for each lattice size the open frame uses, without and with a slot tab):
  1 the bracket (the recipe's own MathShapeDefinition CSG rows, read by the existing corner_cube.native_shape
    interpreter) is one valid solid, and its volume equals parametric_parts.closed_form_volume;
  2 it sits in the inside corner of a post and a rail of that lattice profile (extrusion_lattice.build, 80 mm,
    read by the same interpreter): post / rail / bracket pairwise common() = 0 (faces touch, nothing overlaps);
  3 four ISO 7380-1 screws (catalogue dk, k, d; head = cylinder dk x k on the leg's inner face, shank = cylinder d x L
    along the hole into the slot) at the LONGEST catalogue length whose tip stays off the slot floor
    (L <= t + slot depth): pairwise common() and gap, common() with the bracket (0: the hole is ISO 273 medium
    clearance), common() with the post and the rail (0: the shank passes the slot opening into the channel);
  4 driver access: per screw, a hex key cylinder of the circumscribed diameter 2 s / sqrt 3 from the head socket
    straight out 100 mm, and the screw's insertion sweep from outside to its seat, against the bracket, the other
    three screws and both beams;
  5 with a tab: each tab against its beam (0: tab width = opening - 0.4, depth <= lip) and its B-rep gap.
Zero means < TOL_MM3 (boolean noise). Writes custom/families/corner_bracket_probe.py (RECORD, the record
mech_bracket_frame_selftest asserts). The selftest never imports FreeCAD.
"""
import copy
import datetime
import hashlib
import json
import math
import os
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import FreeCAD as A
import Part

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parents[3]
sys.path.insert(0, str(FRAMEWORK))
sys.path.insert(0, str(FRAMEWORK / 'modules'))
from mech.custom import frame_brackets as fb  # noqa: E402
from mech.custom import parametric_parts as pp  # noqa: E402
from mech.custom.families import corner_cube as cc  # noqa: E402
from mech.custom.families import extrusion_lattice as el  # noqa: E402
from mech.custom.fit_checks import SLOT_THREADS  # noqa: E402
from mech.mech_catalog_seed import SEED_PART_VARIANTS  # noqa: E402

TOL_MM3 = 1e-6
KEY_REACH_OUT_MM = 100.0
BEAM_LENGTH_MM = 80.0
#: lattice size -> system (furniture_frames.PROFILES: 30 -> 30-4 = p30-s8, 20 -> 20x20-4 = p20-s6)
SIZES = {'30': 'p30-s8', '20': 'p20-s6'}
CATALOGUE = NS(objectTables={'MechPartVariant': {v['name']: NS(**copy.deepcopy(v)) for v in SEED_PART_VARIANTS}})


def vol(a, b):
    return a.common(b).Volume


def recipe_for(size, tab):
    sysd = dict(el.SYSTEMS[SIZES[size]], name=SIZES[size])
    allowed = SLOT_THREADS[fb.slot_threads_key(sysd)]
    thread = max(allowed, key=lambda s: float(s[1:]))
    head = fb.screw_head(CATALOGUE, thread)
    recipe, derivation = fb.design(int(size), sysd, head, tab)
    return recipe, derivation, sysd, head


def probe(size, tab):
    recipe, derivation, sysd, head = recipe_for(size, tab)
    c = pp.compile_recipe(recipe)
    p = c['recipe']['parameters']
    P, t, lip, depth = float(size), p['thickness_mm'], sysd['slot_lip_mm'], sysd['slot_depth_mm']
    bracket = cc.native_shape(dict(math_bundle=dict(rows=c['rows'], shape_ref=c['shape_ref'])))
    bb = bracket.BoundBox
    closed = pp.closed_form_volume(recipe)
    out = dict(revision=c['revision'][:24], recipe=c['recipe'], derivation=derivation, valid=bracket.isValid(),
               solids=len(bracket.Solids), volume_mm3=round(bracket.Volume, 4), closed_form_mm3=round(closed, 4),
               bbox_mm=[round(v, 4) for v in (bb.XMin, bb.XMax, bb.YMin, bb.YMax, bb.ZMin, bb.ZMax)])
    # beams in the bracket's own frame: the post behind the leg-a mount face (Y < 0), axis +Z, from Z = -P;
    # the rail under the leg-b mount face (Z < 0), axis +Y, its end face on the post face Y = 0
    bdef = el.build(el.FAMILY, el.default_spec(SIZES[size], length_mm=BEAM_LENGTH_MM), emit_equations=False)
    beam0 = cc.native_shape(bdef)
    post = beam0.copy()
    post.Placement = A.Placement(A.Vector(0, -P / 2, -P), A.Rotation())
    rail = beam0.copy()
    rail.Placement = A.Placement(A.Vector(0, 0, -P / 2), A.Rotation(A.Vector(1, 0, 0), -90))
    out['beams'] = dict(system=SIZES[size], length_mm=BEAM_LENGTH_MM, valid=beam0.isValid(),
                        post_vs_rail_mm3=vol(post, rail), bracket_vs_post_mm3=vol(bracket, post),
                        bracket_vs_rail_mm3=vol(bracket, rail))
    L = max(x for x in head['lengths'] if x <= t + depth + 1e-9)
    out['screw'] = dict(size=head['size'], L=L, dk=head['dk'], k=head['k'], d=head['d'], s=head['s'],
                        rule='longest ISO 7380-1 length <= t + slot depth = %g + %g = %g' % (t, depth, t + depth),
                        tip_depth_mm=L - t)
    screws, sweeps, keys = {}, {}, {}
    e = 2 * head['s'] / math.sqrt(3)
    for hid, origin, axis in pp.corner_bracket_holes(p):
        n = A.Vector(*axis)                          # mount face normal: into the beam
        mount = A.Vector(*origin)
        seat = mount - n * t                         # head bearing face on the leg's inner face
        hd = Part.makeCylinder(head['dk'] / 2, head['k'], seat, n * -1)
        shank = Part.makeCylinder(head['d'] / 2, L, seat, n)
        screws[hid] = hd.fuse(shank).removeSplitter()
        far = seat - n * (head['k'] + KEY_REACH_OUT_MM)
        keys[hid] = Part.makeCylinder(e / 2, KEY_REACH_OUT_MM, seat - n * head['k'], n * -1)
        sweeps[hid] = Part.makeCylinder(head['dk'] / 2, (seat - far).Length, far, n).fuse(
            Part.makeCylinder(head['d'] / 2, (seat - far).Length + L, far, n))
    ids = sorted(screws)
    out['screw_pairs'] = {'%s|%s' % (a, b): dict(common_mm3=vol(screws[a], screws[b]),
                                                 gap_mm=round(screws[a].distToShape(screws[b])[0], 4))
                          for i, a in enumerate(ids) for b in ids[i + 1:]}
    out['screw_vs_bracket_mm3'] = {a: vol(screws[a], bracket) for a in ids}
    out['screw_vs_beams_mm3'] = {a: dict(post=vol(screws[a], post), rail=vol(screws[a], rail)) for a in ids}
    out['access'] = {a: dict(hex_key_diameter_mm=round(e, 4), key_vs_bracket_mm3=vol(keys[a], bracket),
                             key_vs_other_screws_mm3=sum(vol(keys[a], screws[b]) for b in ids if b != a),
                             key_vs_beams_mm3=vol(keys[a], post) + vol(keys[a], rail),
                             sweep_vs_bracket_mm3=vol(sweeps[a], bracket),
                             sweep_vs_other_screws_mm3=sum(vol(sweeps[a], screws[b]) for b in ids if b != a),
                             sweep_vs_beams_mm3=vol(sweeps[a], post) + vol(sweeps[a], rail)) for a in ids}
    tabs = {}
    if tab:
        for tid, beam in (('tab-a', post), ('tab-b', rail)):
            ts = cc.native_shape(dict(math_bundle=dict(rows=c['rows'], shape_ref=c['shape_ref'] + '-' + tid)))
            tabs[tid] = dict(width_mm=p['tab_width_mm'], depth_mm=p['tab_depth_mm'],
                             slot_opening_mm=sysd['slot_opening_mm'], lip_mm=lip, vs_beam_mm3=vol(ts, beam),
                             brep_gap_mm=round(ts.distToShape(beam)[0], 4))
    out['tabs'] = tabs
    if os.environ.get('BRACKET_OUT'):
        o = Path(os.environ['BRACKET_OUT'])
        o.mkdir(parents=True, exist_ok=True)
        bracket.exportStep(str(o / ('corner-bracket-%s%s.step' % (size, '-tab' if tab else ''))))
    return out


def judge(rec):
    """The pass conditions; a failure is reported, never relaxed."""
    bad = []
    if not (rec['valid'] and rec['solids'] == 1):
        bad.append('bracket is not one valid solid')
    if abs(rec['volume_mm3'] - rec['closed_form_mm3']) > 1e-3:
        bad.append('volume %g != closed form %g' % (rec['volume_mm3'], rec['closed_form_mm3']))
    bad += ['%s = %g' % (k, v) for k, v in rec['beams'].items() if k.endswith('_mm3') and v > TOL_MM3]
    bad += ['screws %s overlap' % k for k, v in rec['screw_pairs'].items() if v['common_mm3'] > TOL_MM3]
    bad += ['%s overlaps the bracket' % k for k, v in rec['screw_vs_bracket_mm3'].items() if v > TOL_MM3]
    bad += ['%s overlaps the %s' % (k, b) for k, v in rec['screw_vs_beams_mm3'].items() for b, x in v.items()
            if x > TOL_MM3]
    for k, v in rec['access'].items():
        bad += ['%s: %s = %g' % (k, a, x) for a, x in v.items() if a.endswith('_mm3') and x > TOL_MM3]
    bad += ['%s overlaps its beam' % k for k, v in rec['tabs'].items() if v['vs_beam_mm3'] > TOL_MM3]
    return bad


def main():
    record = dict(engine_version='.'.join(A.Version()[:3]), engine_revision=A.Version()[3] if len(A.Version()) > 3 else '',
                  date=datetime.date.today().isoformat(), family=fb.FAMILY,
                  generator_version=pp.FAMILY_GENERATORS[fb.FAMILY], bracket_rule=fb.BRACKET_RULE,
                  tolerance_mm3=TOL_MM3,
                  script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), cases={})
    failures = []
    for size in sorted(SIZES):
        for tab in (0.0, 1.5):
            key = '%s%s' % (size, '-tab1.5' if tab else '')
            rec = probe(size, tab)
            rec['failures'] = judge(rec)
            failures += ['%s: %s' % (key, f) for f in rec['failures']]
            record['cases'][key] = rec
    record['failures'] = failures
    # a .py module, not .json: the framework .gitignore drops *.json, and the selftest must find the record
    path = FRAMEWORK / 'modules/mech/custom/families/corner_bracket_probe.py'
    text = json.dumps(record, indent=1, sort_keys=True)
    assert "'''" not in text and '\\' not in text
    path.write_text('"""@module mech.custom.families.corner_bracket_probe\n'
                    'GENERATED by custom/freecad/corner_bracket_probe.py (FreeCAD, headless); do not edit. The recorded '
                    'B-rep checks of\nthe corner-bracket recipe, asserted by mech_bracket_frame_selftest.\n"""\n'
                    'import json\n\nRECORD = json.loads(r\'\'\'\n' + text + '\n\'\'\')\n')
    print('BRACKET_PROBE', 'FAIL' if failures else 'PASS', json.dumps({k: (v['revision'], v['volume_mm3'])
                                                                      for k, v in record['cases'].items()}))
    for f in failures:
        print('  FAIL', f)


main()
