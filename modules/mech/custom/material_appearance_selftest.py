"""mat-3 parity: mech's finishes and property profiles (material_finish_binding) and RenderingMaterial rows in the
one material model.

  PYTHONPATH=<framework>:<framework>/modules python3 -m mech.custom.material_appearance_selftest
"""
import json
from types import SimpleNamespace

from materialsScience import material_view as mv
from mech.custom import material_appearance as app
from mech.custom import material_core as mc
from mech.custom.material_finish_binding import PROFILES, binding, resolve_render
from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS as OPTIONS

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _manager():
    tables = {}
    for rows in (mc.core_seed_rows(OPTIONS), app.appearance_seed_rows()):
        for cls, rs in rows.items():
            for r in rs:
                tables.setdefault(cls, {})[r['name']] = SimpleNamespace(**r)
    tables['MechMaterialOption'] = {o['name']: SimpleNamespace(**o) for o in OPTIONS}
    return SimpleNamespace(objectTables=tables)


def main():
    M = _manager()
    before = {(o, f): json.dumps(resolve_render(o, f), sort_keys=True) for o, f in app.FINISHES}
    keys = conversions = 0
    bad = []
    for option, finish in app.FINISHES:
        r = resolve_render(option, finish)
        m = r['material']
        for prop, old in (('baseColorSrgb', m['color']), ('metallic', m['metalness']), ('roughness', m['roughness'])) + (
                (('renderTextureRef', r['texture']['name']),) if r['texture'] else ()):
            got = mv.value(M, option, prop, condition=finish)                 # the old option id, the finish as condition
            keys += 1
            if got is None or got['condition'] != finish or got['basis'] != 'knob':
                bad.append((option, finish, prop, got))
            elif prop == 'baseColorSrgb':
                conversions += 1
                h = old.lstrip('#')
                if json.loads(got['text']) != [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]:
                    bad.append((option, finish, prop, got['text'], old))
            elif prop == 'renderTextureRef':
                if got['text'] != old:
                    bad.append((option, finish, prop))
            elif got['value'] != float(old):
                bad.append((option, finish, prop, got['value'], old))
    print('   %d finishes, %d values (%d colour conversions)' % (len(app.FINISHES), keys, conversions))
    check('every finish value reads back from the core at condition = the finish', not bad, bad[:4])
    check('resolve_render is unchanged by the migration (its digests feed the binding revisions)',
          all(json.dumps(resolve_render(o, f), sort_keys=True) == before[(o, f)] for o, f in app.FINISHES))
    check('anodised-black is a 6061 finish only, and names its coating registry row in the notes',
          (mv.value(M, 'stainless_a2_a4', 'roughness', condition='anodised-black') or {}).get('condition', '') == ''
          and 'anodise' in M.objectTables['MaterialPropertyValue']['aluminium-6061-t6#appearance@anodised-black:roughness'].notes)
    check('one substance, several finishes: aluminium-6061-t6 appearance conditions',
          {'brushed', 'polished', 'anodised-black'} <= set(mv.view(M, 'aluminium-6061-t6', sections=['appearance'])['sections']['appearance']))

    pk = 0
    bad = []
    for ref, p in PROFILES.items():
        for prop, key in (('density', 'density_kg_m3'), ('youngsModulus', 'youngs_modulus_pa'), ('poissonsRatio', 'poisson_ratio'),
                          ('thermalExpansion', 'alpha_per_k')):
            got = mv.value(M, p['material_option_ref'], prop, condition=ref)
            pk += 1
            if got is None or got['condition'] != ref or got['value'] != p[key] or got['source'] != p['sources'][key] or got['basis'] != 'cited':
                bad.append((ref, prop, got))
    print('   %d property profiles, %d cited values' % (len(PROFILES), pk))
    check('every profile value reads back at condition = the profile id, with its own cited source', not bad, bad[:3])
    check("the registry prior in the default state is not overwritten (the binding's rule)",
          mv.value(M, 'al_6061', 'density')['condition'] == '' and mv.value(M, 'al_6061', 'density')['source'].startswith('mech registry'))
    e = mv.fem_elastic(M, 'al_6061', condition='al6061-t6-reference')
    check('fem_elastic reads the NBS 61 profile when asked for it', e['ok'] and e['E'] == 68.9e9 and e['nu'] == 0.35, e)
    sha = 'a' * 64
    b = binding(sha, 'al_6061', 'al6061-t6-reference', 'brushed', {})
    check('the binding itself still builds (same physical and render payloads)', b['physical']['youngs_modulus_pa'] == 68.9e9
          and b['render']['material']['roughness'] == 0.4)

    rm = dict(name='orange-petg', material_option_ref='petg', formulation_ref='', color_origin='bulk-formulation',
              blender_surface_json=json.dumps({'base_color_srgb': [1, .2, 0, 1], 'metallic': 0.0, 'roughness': .5, 'transmission': 0.0, 'ior': 1.5}),
              qualification='preview')
    core, srow, vrows = app.rendering_material_sections(rm)
    check('a RenderingMaterial row maps to its core (through MechMaterialOption) with condition = its name',
          core == 'petg' and srow['name'] == 'petg#appearance@orange-petg' and len(vrows) == 5)
    check('an unresolved RenderingMaterial (no material_option_ref) is not made a material',
          app.rendering_material_sections(dict(rm, material_option_ref='')) is None)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
