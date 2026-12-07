"""
@module shopprofiles.shopprofiles_selftest

dma-6 with the REAL seeds: voron's Voron / SV08 capability rows, this module's Nova Labs fleet and profiles, and
mech's `mech-part-feasibility-for-profile`. The part is a FIXTURE (no seeded variant is a 1200 mm beam): a 1200 mm
shelf beam of the lattice system p30-s8, section 30 x 30 mm, material pla.

PRINT ORIENTATION FIRST (print-orientation slice, EMBEDDED_PLAN_SET_REVIEW_R1 §8). The beam is the seeded profile
30-4 (p30-s8, a t-slot on every face; its fixture source beam row names it). mech-part-feasibility now judges each
orientation for envelope AND print rules (mech-lattice-print-rules). No seeded machine states scale:max_overhang_deg
or dimension:max_bridge_length (no source read states one), so lying flat is NOT EVALUATED on any of them (named);
standing needs no such limit (a prism: no downward surface, no bridge; thickness 2.0 mm >= 2 x 0.4 passes), so the
chosen orientation is STANDING, the maximum piece is build_z and the bending condition is printed-Z:
  starter-voron-0.2, now: Voron 0.2, build_z 120 -> ceil(1200 / 120) = 10 pieces of 120 mm       [envelope only: 9]
  dustin, now: MINI z 180 -> ceil(6.667) = 7; MK3S z 210 -> ceil(5.714) = 6; MK4S z 220 -> ceil(5.455) = 6;
      CORE One z 270 -> ceil(4.444) = 5 pieces of 240 mm  -> best now: CORE One, 5            [envelope only: 4]
  dustin, after-sign-offs: Prusa XL z 360 -> ceil(3.333) = 4 pieces of 300 mm                 [envelope only: 3]
      the resin Mega 8K S / M7 Max state no nozzle (the lattice rule set reads scale:nozzle_diameter for the
      thickness check), so no orientation can be judged on them: undetermined, named, not counted [envelope only: 4]
  dustin, once-built: SV08 z 345 -> ceil(3.478) = 4 pieces of 300 mm, ties the XL -> makerspace-first picks the
      owned SV08; the Voron 0.2 kit 10.  By scenario: 5, 4, 4, 4, 4                              [envelope only: 4, 3, 3, 3, 3]
The envelope-only rule below (orientation_mode='envelope-only', v1, labelled) is kept and still checked by hand.

WHICH LIMIT IS THE MAXIMUM PIECE LENGTH, AND WHY (ENVELOPE ONLY, v1). No seeded machine states
dimension:max_piece_length (no maker page states one), so the analysis DERIVES it: the longest 30 x 30 piece that
passes the same envelope test a whole part must pass (part_feasibility: each axis vertical, axis-aligned, or flat on
the bed diagonal with the width counted). A piece cut to that length is exactly what the single-piece check would
accept, so the count is the fewest equal pieces each of which that check accepts. Hand arithmetic
(sqrt 2 = 1.41421356):

  starter-voron-0.2, now: Voron 0.2, 120 x 120 x 120 (VoronDesign README "120x120x120 build volume")
      standing 120, lying 120, diagonal 120 x 1.41421356 - 30 = 169.706 - 30 = 139.706 mm  -> max piece 139.706
      1200 / 139.706 = 8.589 -> 9 pieces of 1200 / 9 = 133.333 mm
  dustin, now: SV08 state not stated (unconfirmed) and the Voron 0.2 is a kit, so only Nova Labs machines under
      FDM 101: MINI 180^3, MK3S 250 x 210 x 210, MK4S 250 x 210 x 220, CORE One 250 x 220 x 270.
      MINI: 180 x 1.41421356 - 30 = 224.558 -> ceil(5.344) = 6.
      CORE One, bed 250 x 220 (not square): at the longest L both box sides touch the walls,
          L cos t + w sin t = X,  L sin t + w cos t = Y   =>   ((X + Y) / (L + w))^2 + ((X - Y) / (L - w))^2 = 2,
          X = 250, Y = 220, w = 30:  f(L) = (470 / (L + 30))^2 + (30 / (L - 30))^2
          f(303)   = (470 / 333)^2 + (30 / 273)^2     = 1.992081 + 0.012076 = 2.004157 >= 2  (fits)
          f(303.5) = (470 / 333.5)^2 + (30 / 273.5)^2 = 1.986113 + 0.012032 = 1.998145 <  2  (does not)
          so 303 < max piece < 303.5 (longer than standing 270 and lying 250); 1200 / 303.5 = 3.954 and
          1200 / 303 = 3.960 -> 4 pieces of 300 mm; f(300) = 2.028466 + 0.012346 = 2.040812 >= 2, they fit.
      MK4S / MK3S, bed 250 x 210: f(L) = (460 / (L + 30))^2 + (40 / (L - 30))^2;
          f(296) = 1.991042 + 0.022613 = 2.013655 (fits), f(297) = 1.978883 + 0.022444 = 2.001327 (fits),
          f(298) = 1.966835 + 0.022277 = 1.989112 (not) -> 297 < max < 298 -> ceil(1200 / 297.x) = 5.
      Best now: CORE One, 4 pieces (fewest).  4 != 9: the two profiles differ.
  dustin, after-sign-offs: + Prusa XL 360^3 (sign-off 3D_S02, prerequisite FDM 101 held):
      360 x 1.41421356 - 30 = 509.117 - 30 = 479.117 -> 1200 / 479.117 = 2.505 -> 3 pieces of 400 mm.
      (+ resin Mega 8K S 330 x 185 x 300 and M7 Max 298 x 164 x 300 under the SLA sign-off: at most 4 pieces,
       since even their bed diagonals sqrt(330^2 + 185^2) = 378.3 and sqrt(298^2 + 164^2) = 340.1 are < 400.)
  dustin, once-built: + SV08 350 x 350 x 345: 494.975 - 30 = 464.975 -> 3 pieces; equal to the XL, so the route
      policy (makerspace-first: on equal pieces the owned machine) picks the SV08; the Voron 0.2 kit (9) joins.

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m shopprofiles.shopprofiles_selftest
"""
import contextlib
import importlib
import io
import json
import math
import sys
import types

from polariNoCode.analysis_calls import call_analysis

passed = total = 0


def check(label, cond, extra=''):
    global passed, total
    total += 1
    passed += bool(cond)
    print('  [%s] %s %s' % ('\033[0;32mPASS\033[0m' if cond else '\033[0;31mFAIL\033[0m', label, extra if not cond else ''))


def close(a, b, tol=1e-3):
    return a is not None and abs(a - b) <= tol


def _build(pairs):
    tables = {}
    with contextlib.redirect_stdout(io.StringIO()):
        for name, cls, rows in pairs:
            t = tables.setdefault(name, {})
            for r in rows:
                t[r['name']] = types.SimpleNamespace(**r) if name in ('AnalysisDefinition', 'SolutionDefinition') \
                    else cls(**r)
    return tables


def _beam(L, series='p30-s8', w=30.0, h=30.0, profile='30-4'):
    name = 'fx-shelf-beam-%s-L%g' % (series, L)
    return types.SimpleNamespace(name=name, family_ref='tslot-extrusion-beam', size_key='%s-L%g' % (series, L),
                                 designation=name, length_mm=float(L), axis_values_json=json.dumps({'series': series}),
                                 dims_json=json.dumps({'L': float(L), 'width': w, 'height': h, 'process': 'printed'}),
                                 source_kind='generated', source_ref='MechExtrusionBeam:fx-src-%s-L%g' % (profile, L))


def _src(beam, profile='30-4'):
    """The fixture source beam row (one profile segment): what the print rules read to find the profile."""
    return types.SimpleNamespace(name=beam.source_ref.split(':', 1)[1], beam_json=json.dumps(
        {'units': 'mm', 'process': 'printed', 'segments': [{'profile_ref': profile, 'length_mm': beam.length_mm}]}))


def main():
    from shopprofiles import shopprofiles_seed as S
    check('importing the shopprofiles seed imports neither mech nor voron (rows reference them by name)',
          not any(k.split('.')[0] in ('mech', 'voron') for k in sys.modules))
    from mech.mech_access_seed import access_seed_pairs
    from mech.mech_route_seed import route_seed_pairs
    from mech.custom.capability_coverage import capability_coverage
    from mech.custom.part_feasibility import longest_on_diagonal
    voron = importlib.import_module('voron.voron_capability_seed')   # the REAL voron seeds, by module name

    analyses = [p for p in list(route_seed_pairs()) + list(access_seed_pairs())
                if p[0] in ('AnalysisDefinition', 'SolutionDefinition')]
    from mech.custom import extrusion_rows as ops
    beam = _beam(1200)
    with contextlib.redirect_stdout(io.StringIO()):
        x = types.SimpleNamespace(objectTables={}, idList=[])
        ops.extrusion_refresh(x)                 # the seeded lattice presets (30-4), as mech-extrusion-refresh writes them

    def mgr(with_voron=True):
        tables = _build(analyses + (voron.voron_capability_seed_pairs() if with_voron else [])
                        + S.shopprofiles_seed_pairs())
        tables['MechPartVariant'] = {beam.name: beam}
        tables.update({k: dict(v) for k, v in x.objectTables.items()})
        tables['MechExtrusionBeam'] = {_src(beam).name: _src(beam)}
        return types.SimpleNamespace(idList=[], objectTables=tables)

    M = mgr()

    def run(profile, m=M, **kw):
        return call_analysis(m, 'mech-part-feasibility-for-profile',
                             dict({'variant': beam.name, 'profile': profile, 'material': 'pla'}, **kw))

    print('== rows ==')
    check('3 profiles: dustin, starter-voron-0.2, makerspace-member',
          sorted(M.objectTables['AccessProfile']) == ['dustin', 'makerspace-member', 'starter-voron-0.2'])
    caps = M.objectTables['ManufacturingCapability']
    check('13 capabilities: 5 from voron + 8 Nova Labs (5 Prusa FDM, 3 resin)', len(caps) == 13, str(sorted(caps)))
    acc = M.objectTables['ToolAccess']
    check('dustin owns exactly the SV08 kit and the Voron 0.2 kit, both in-parts (Dustin 2026-11-28)',
          sorted((a.capability_ref, a.state) for a in acc.values() if a.profile_ref == 'dustin' and a.access_kind == 'owned')
          == [('sovol-sv08-fdm', 'in-parts'), ('voron-0.2-fdm', 'in-parts')])
    check('dustin holds only FDM 101', json.loads(M.objectTables['AccessProfile']['dustin'].held_signoffs_json) == [S.SO_FDM])
    fdm101 = sorted(a.capability_ref for a in acc.values() if a.profile_ref == 'dustin' and a.signoff_required == S.SO_FDM)
    check('FDM 101 unlocks the MINI, MK3S, MK4S and CORE One; the XL needs 3D_S02 after FDM 101; resin needs SLA-LCD',
          fdm101 == sorted([S.MINI, S.MK3S, S.MK4S, S.CORE])
          and acc['dustin:' + S.XL].signoff_required == S.SO_XL
          and json.loads(acc['dustin:' + S.XL].prerequisite_signoffs_json) == [S.SO_FDM]
          and all(acc['dustin:' + c].signoff_required == S.SO_SLA for c in (S.MEGA, S.M7, S.SONIC4K)))

    print('== the 1200 mm shelf beam: starter-voron-0.2 ==')
    st = run('starter-voron-0.2')
    sb = st['by_scenario']['now']['best']
    d0 = 120 * math.sqrt(2) - 30
    print('     Voron 0.2: standing max piece = build_z 120 mm; ceil(1200 / 120) = %d  (envelope only: 120 sqrt 2 - 30 '
          '= %.3f mm, ceil(%.3f) = %d)' % (math.ceil(1200 / 120), d0, 1200 / d0, math.ceil(1200 / d0)))
    check('now: voron-0.2-fdm, 10 pieces of 120 mm standing (max piece = build_z 120 mm, derived), printed-Z',
          sb['capability'] == 'voron-0.2-fdm' and sb['pieces'] == 10 and '120.000' in sb['pieces_how']
          and 'build_z 120' in sb['pieces_how'] and sb['max_piece_length_basis'] == 'derived'
          and sb['orientation'] == 'standing' and sb['material_condition'] == 'printed-Z', str(sb))
    check('voron states no material list: verdict undetermined, grade invalid, the material gap named (geometry 10)',
          sb['verdict'] == 'undetermined' and sb['grade'] == 'invalid' and sb['geometry'] == 'feasible-in-10-pieces'
          and any('material' in g for g in sb['gaps']), str(sb.get('gaps')))
    vc = next(c for c in st['capabilities'] if c['capability'] == 'voron-0.2-fdm')
    check('voron seeds no overhang / bridge limit: lying flat is not evaluated, each lying face named with '
          'scale:max_overhang_deg (standing needs none, so the answer is not undetermined on that account)',
          sum(x.startswith('print rules lying-') and 'max_overhang_deg' in x for x in vc['print_rule_notes']) == 4
          and not any('print rules' in g for g in vc['gaps']), str(vc.get('print_rule_notes')))
    se = run('starter-voron-0.2', orientation_mode='envelope-only')['by_scenario']['now']['best']
    check('ENVELOPE ONLY (v1, labelled): 9 pieces of 133.333 mm (max piece 139.706 mm on the diagonal)',
          se['pieces'] == 9 and '133.333' in se['pieces_how'] and '139.706' in se['pieces_how'], str(se))

    print('== the same beam: dustin ==')
    dr = run('dustin')
    by = dr['by_scenario']
    now = by['now']['best']
    core = next(c for c in dr['capabilities'] if c['capability'] == S.CORE)
    f = lambda L, X, Y, w=30.0: ((X + Y) / (L + w)) ** 2 + ((X - Y) / (L - w)) ** 2   # noqa: E731
    lc = longest_on_diagonal(30, 250, 220)
    print('     CORE One 250 x 220: f(303) = %.6f, f(303.5) = %.6f; bisected max piece %.3f mm; ceil(1200 / %.3f) = %d'
          % (f(303, 250, 220), f(303.5, 250, 220), lc, lc, math.ceil(1200 / lc)))
    check('hand bracket: f(303) >= 2 > f(303.5), and the analysis max piece lies in (303, 303.5)',
          f(303, 250, 220) >= 2 > f(303.5, 250, 220) and 303 < lc < 303.5, str(lc))
    check('now: Prusa CORE One at Nova Labs, 5 pieces of 240 mm standing (ceil(1200 / 270) = 5), feasible-in-5-pieces',
          now['capability'] == S.CORE and now['pieces'] == 5 and '240.000' in now['pieces_how']
          and now['verdict'] == 'feasible-in-5-pieces' and now['access_kind'] == 'shared-access'
          and now['orientation'] == 'standing' and now['material_condition'] == 'printed-Z', str(now))
    check('the CORE One answer is valid: every limit it used is cited', now['grade'] == 'valid', str(now.get('uncited')))
    lm = longest_on_diagonal(30, 250, 210)
    mk4s = next(c for c in dr['capabilities'] if c['capability'] == S.MK4S)
    mini = next(c for c in dr['capabilities'] if c['capability'] == S.MINI)
    mk3s = next(c for c in dr['capabilities'] if c['capability'] == S.MK3S)
    check('the others now, standing: MK4S z 220 -> ceil(5.455) = 6, MK3S z 210 -> ceil(5.714) = 6, MINI z 180 -> '
          'ceil(6.667) = 7 (envelope-only diagonal bracket for MK4S still %.3f in (297, 298))' % lm,
          297 < lm < 298 and mk4s['pieces'] == 6 and mk3s['pieces'] == 6 and mini['pieces'] == 7 and core['pieces'] == 5)
    check('now admits neither the SV08 (in parts) nor the Voron 0.2 kit nor the XL',
          not {'sovol-sv08-fdm', 'voron-0.2-fdm', S.XL} & set(by['now']['admitted']))
    check('dustin (5) and starter-voron-0.2 (10) give different piece counts for the same beam', now['pieces'] != sb['pieces'])

    aso = by['after-sign-offs']['best']
    dx = 360 * math.sqrt(2) - 30
    print('     Prusa XL: standing max piece = build_z 360 mm; ceil(1200 / 360) = %d  (envelope only: 360 sqrt 2 - 30 '
          '= %.3f mm, ceil(%.3f) = %d)' % (math.ceil(1200 / 360), dx, 1200 / dx, math.ceil(1200 / dx)))
    check("after-sign-offs: the Prusa XL, 4 pieces of 300 mm standing, naming sign-off '%s' (and not FDM 101, held)"
          % S.SO_XL,
          aso['capability'] == S.XL and aso['pieces'] == 4 and '300.000' in aso['pieces_how']
          and len(aso['needs']) == 1 and S.SO_XL in aso['needs'][0] and S.SO_FDM not in aso['needs'][0], str(aso))
    check('the XL answer is provisional: its nozzle 0.4 mm is uncited (listed)',
          aso['grade'] == 'provisional' and [u['limit'] for u in aso['uncited']] == ['scale:nozzle_diameter'],
          str(aso.get('uncited')))
    resin = [c for c in dr['capabilities'] if c['capability'] in (S.MEGA, S.M7)]
    check('resin machines join after-sign-offs with the SLA-LCD sign-off; they state no nozzle, so the lattice print '
          'rules cannot judge any orientation: undetermined, named, not counted (envelope only they were 4 each)',
          len(resin) == 2 and all(c['scenario'] == 'after-sign-offs' and c['status'] == 'undetermined'
                                  and c['pieces'] is None and 'nozzle_diameter' in c['reason'] for c in resin),
          str([(c['capability'], c['status'], c.get('reason', '')[:120]) for c in resin]))
    sonic = next(c for c in dr['capabilities'] if c['capability'] == S.SONIC4K)
    check('the Sonic 4K (no limits seeded) cannot be judged and says why', sonic['status'] == 'cannot-make'
          and 'envelope not evaluated' in sonic['reason'], str(sonic))
    ob = by['once-built']
    check('once-built: the SV08 and the Voron 0.2 kit appear first here',
          sorted(ob['newly_admitted']) == ['sovol-sv08-fdm', 'voron-0.2-fdm'])
    check('once-built: SV08 4 pieces standing (build_z 345: ceil(3.478) = 4) ties the XL; makerspace-first picks the '
          'owned SV08',
          ob['best']['capability'] == 'sovol-sv08-fdm' and ob['best']['pieces'] == 4
          and 'build_z 345' in ob['best']['pieces_how'] and 'in-parts' in ob['best']['needs'][0], str(ob['best']))
    check('piece counts by scenario for dustin: 5, 4, 4, 4, 4 (nothing to buy or make)',
          [e['best']['pieces'] for e in dr['scenarios']] == [5, 4, 4, 4, 4])
    de = run('dustin', orientation_mode='envelope-only')
    check('ENVELOPE ONLY (v1, labelled): dustin 4, 3, 3, 3, 3 (lying flat, print rules not applied)',
          [e['best']['pieces'] for e in de['scenarios']] == [4, 3, 3, 3, 3])

    print('== makerspace-member (template, no sign-off held) ==')
    mm = run('makerspace-member')['by_scenario']
    check('now: no tool can make it (nothing held, nothing owned)', mm['now']['best'] is None)
    check('after-sign-offs: the XL, 4 pieces (standing), naming both FDM 101 and the XL sign-off',
          mm['after-sign-offs']['best']['capability'] == S.XL and mm['after-sign-offs']['best']['pieces'] == 4
          and len(mm['after-sign-offs']['best']['needs']) == 2)

    print('== sources: every seeded limit has a source or grades provisional ==')
    lims = list(M.objectTables['ManufacturingLimit'].values())
    cited = [l for l in lims if l.basis == 'cited' and l.source and not l.is_prior]
    uncited = [l for l in lims if l not in cited]
    print('     limits seeded: %d (voron %d + shopprofiles %d); cited %d, uncited %d: %s'
          % (len(lims), len(voron.SEED_VORON_LIMITS), len(S.SEED_SHOP_LIMITS), len(cited), len(uncited),
             ', '.join(sorted(l.name for l in uncited))))
    check('63 limits = 23 voron + 40 shopprofiles; split 61 cited / 2 uncited (MK3S and XL nozzle)',
          len(lims) == 63 and len(cited) == 61
          and sorted(l.name for l in uncited) == sorted([S.MK3S + ':scale:nozzle_diameter', S.XL + ':scale:nozzle_diameter']))
    check('every cited limit names a URL and the date read 2026-11-28',
          all(l.source.startswith('https://') and '(read 2026-11-28)' in l.source for l in cited))
    check('every uncited limit is basis knob with no source and a note saying why',
          all(l.basis == 'knob' and not l.source and 'UNCITED' in l.notes for l in uncited))
    grades = {c: capability_coverage(M, capability=c)['status'] for c in caps
              if any(l.capability_ref == c for l in lims)}
    with_uncited = {l.capability_ref for l in uncited}
    check('coverage: the 2 capabilities with an uncited limit grade provisional, the 10 others valid',
          all(grades[c] == 'provisional' for c in with_uncited) and
          all(g == 'valid' for c, g in grades.items() if c not in with_uncited) and len(grades) == 12, str(grades))
    check('no tolerance limit is seeded (no source read states one)', not any(l.group == 'tolerance' for l in lims))

    print('== independence ==')
    nv = run('dustin', m=mgr(with_voron=False))
    check('without voron: dustin still runs on Nova Labs (now: CORE One, 5) and names the missing SV08 / Voron rows',
          nv['ok'] and nv['by_scenario']['now']['best']['pieces'] == 5
          and any('sovol-sv08-fdm' in g for g in nv['gaps']) and any('voron-0.2-fdm' in g for g in nv['gaps']), str(nv.get('gaps')))
    print('\n%d/%d checks passed' % (passed, total))
    return 0 if passed == total else 1


if __name__ == '__main__':
    sys.exit(main())
