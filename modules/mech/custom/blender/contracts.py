"""Read-only adapters for source exports and existing Polari catalogue rows.

Animation output is an opt-in presentation artifact, never a second BOM.
All source data remains millimetres; only the Blender boundary converts to m.
"""
import hashlib
import json
import math
from pathlib import Path
import runpy


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def verified(root, relative, digest):
    root = Path(root).resolve()
    path = (root / relative).resolve()
    if root not in path.parents or sha(path) != digest:
        raise ValueError('Source path/hash mismatch: ' + str(relative))
    return path


def bounds_check(actual, expected, tolerance=.05):
    if len(actual) != 6 or len(expected) != 6 or any(not math.isfinite(x) for x in actual + expected):
        raise ValueError('Invalid geometry bounds')
    error = max(abs(a-b) for a, b in zip(actual, expected))
    if error > tolerance:
        raise ValueError('Geometry bounds/units mismatch: %.9g mm' % error)
    return error


def beam_assets(root):
    root = Path(root)
    native = read(root/'native/ASSETS.json')
    if native.get('schema') != 'polari.beam-assets/1':
        raise ValueError('Unsupported native schema')
    out = []
    for row in native['assets']:
        if row['frame'] != 'mm, section center at end0, +z':
            raise ValueError('Unsupported units or frame')
        paths = {k: verified(root/'native', v, row['sha256'][k]) for k,v in row['files'].items()}
        profile = read(paths['profile.json'])
        if profile['schema'] != 'polari.profile-spec.v1' or profile['dimensions_mm']['L'] != row['length_mm']:
            raise ValueError('Profile length/schema mismatch')
        rows = read(paths['rows.json'])
        # The exported row dictionary supplies the authoritative variant identity.
        variants = rows['MechPartVariant']
        if len(variants) != 1:
            raise ValueError('Expected one beam variant')
        L = row['length_mm']
        out.append(dict(id='nop-L'+str(L), family='nop', length_mm=L,
            path=str(paths['stl']), mesh_sha256=row['sha256']['stl'],
            bounds_mm=[-7.5,-7.5,0,7.5,7.5,L], area_mm2=row['section_area_mm2'],
            source=profile['source'], row_ref='MechPartVariant:'+variants[0]['name'],
            profile_sha256=row['sha256']['profile.json'], rows_sha256=row['sha256']['rows.json']))
    hashes = read(root/'review/SHA256.json')
    vpath = verified(root/'review','voron-profile/VALIDATION.json',hashes['voron-profile/VALIDATION.json'])
    voron = read(vpath)
    if voron['axis'] != [0,0,1] or voron['profile_loop_count'] != 6:
        raise ValueError('Unsupported reference profile/axis')
    for row in voron['results']:
        rel = 'voron-profile/'+row['artifacts']['stl']
        path = verified(root/'review',rel,hashes[rel])
        L = row['length_mm']
        out.append(dict(id='voron-L'+str(L),family='voron',length_mm=L,path=str(path),
            mesh_sha256=hashes[rel],bounds_mm=sum(row['bounds_mm'],[]),area_mm2=row['area_mm2'],
            source=voron['source'],row_ref='',validation_sha256=sha(vpath)))
    if len(out) != 6 or {(r['family'],r['length_mm']) for r in out} != {(f,l) for f in ('nop','voron') for l in (80,100,200)}:
        raise ValueError('Expected both families and all three lengths')
    return out


def fastener_plan(repo, screw_ref='iso7380-1-M3x12', nut_ref='iso4032-M3',
                  driver_af_mm=2.0, spanner_af_mm=5.5, stack_mm=9.6,
                  handedness='right', starts=1):
    """Compile existing catalogue features into a nominal screw/nut motion.

    Head underside datum, screw along -Z; right-hand tightening viewed from
    the head is clockwise (-RZ). Lead = pitch * starts. Nut held stationary.
    Stack is a display knob, NOT measured Voron geometry or slot clearance.
    """
    repo = Path(repo)
    seed = repo/'modules/mech/mech_catalog_seed.py'
    data = runpy.run_path(str(seed))
    def unique(rows, key, value):
        matches = [r for r in rows if r[key] == value]
        if len(matches) != 1:
            raise ValueError('Missing/ambiguous catalogue row '+str(value))
        return matches[0]
    screw = unique(data['SEED_PART_VARIANTS'],'name',screw_ref)
    nut = unique(data['SEED_PART_VARIANTS'],'name',nut_ref)
    male = unique(data['SEED_FEATURES'],'name',screw_ref+':thread')
    female = unique(data['SEED_FEATURES'],'name',nut_ref+':thread')
    s, n = read_dims(screw), read_dims(nut)
    if male['role'] != 'male' or female['role'] != 'female' or male['key'] != female['key']:
        raise ValueError('Thread feature mismatch')
    # Do not add unsupported multi-start/left-hand semantics to source ISO rows.
    if handedness != 'right' or type(starts) is not int or starts != 1:
        raise ValueError('Source rows support only single-start right-hand playback')
    nums = [driver_af_mm,spanner_af_mm,stack_mm,s['P'],s['L'],n['m']]
    if any(type(v) not in (int,float) or not math.isfinite(v) or v <= 0 for v in nums):
        raise ValueError('Parameters must be finite and positive')
    if abs(s['P']-n['P']) > 1e-9:
        raise ValueError('Pitch mismatch')
    # s_mean is actual nominal socket table width; driver is the nominal tool.
    # 0.06 mm is an explicit visualization selection allowance, not fit proof.
    if not 0 <= s['s_mean']-driver_af_mm <= .06 or abs(n['s_nom']-spanner_af_mm) > 1e-9:
        raise ValueError('Driver or nut wrench size does not match')
    travel = s['L']-stack_mm
    thread_length = json.loads(male['dims_json'])['thread_length']
    if not 0 < travel <= min(n['m'],thread_length) + 1e-9:
        raise ValueError('Screw length/stack produces absent or unsupported engagement')
    lead = s['P']*starts
    steps = [
        dict(name='inspect-and-align', frames=[1,24], requires=[],status='illustrative'),
        dict(name='approach-driver', frames=[25,48], requires=['inspect-and-align'],status='clearance-unverified'),
        dict(name='engage-thread', frames=[49,144], requires=['approach-driver'],status='ideal-kinematics'),
        dict(name='withdraw-driver', frames=[145,168], requires=['engage-thread'],status='illustrative')]
    states=[]
    for frame in range(1,169):
        t = max(0,min(1,(frame-49)/95))
        advance = travel*t
        head_z = n['m']+s['L']-advance
        driver_gap = 6*(1-max(0,min(1,(frame-25)/23))) if frame <= 48 else 6*max(0,min(1,(frame-145)/23))
        states.append(dict(frame=frame,advance_mm=advance,head_z_mm=head_z,
                           angle_rad=-2*math.pi*advance/lead,driver_gap_mm=driver_gap))
    return dict(schema='polari.blender-assembly-playback/1',units='mm',
        row_refs={'screw':'MechPartVariant:'+screw_ref,'nut':'MechPartVariant:'+nut_ref,
                  'male':'MechFeature:'+male['name'],'female':'MechFeature:'+female['name']},
        source_rows={'screw':screw,'nut':nut,'male':male,'female':female},
        source_seed_sha256=sha(seed),screw=s,nut=n,driver_af_mm=driver_af_mm,spanner_af_mm=spanner_af_mm,
        stack_mm=stack_mm,engagement_mm=travel,turns=travel/lead,lead_mm=lead,
        handedness=handedness,starts=starts,steps=steps,states=states,
        equations={'advance':'lead * abs(theta)/(2*pi)','lead':'pitch * starts',
                   'hex_circumradius':'across_flats/sqrt(3)'},
        mathshape_reference='AnchoredOffset:demo-m5-internal-thread (helical phase convention; not reused as M3 geometry)',
        scope='Nominal M3 fastener motion study relevant to Voron manual p38. Not an installed bed-carrier joint.',
        unresolved=['slot/nut insertion clearance','printed bracket geometry','tool/hand swept clearance',
                    'thread flank contact and tolerances','material','preload','tightening torque'],
        physical_validation=False)


def read_dims(row):
    return json.loads(row['dims_json'])
