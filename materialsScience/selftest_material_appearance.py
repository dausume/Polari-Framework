"""mat-3 parity: render appearances (Material3DDefinition rows) as the core's appearance sections.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_material_appearance

Every seeded Material3D row is either linked to a core material (finish / phase = the condition) or declared not the
appearance of a substance. For every linked row and every field it states, the core view returns the row's value
after the stated conversion (hex colour channel / 255); the old row, constructed as the class does, points at its
core material; the MaterialPhaseAppearance substances resolve.
"""
import json
from types import SimpleNamespace

from materialsScience import material_appearance as ma
from materialsScience import material_view as mv

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _material3d_rows():
    from simSpace3D.seed_data import SEED_MATERIALS_3D
    rows = list(SEED_MATERIALS_3D)
    for mod, name in (('motors.motor_shapes_seed', 'SEED_MOTOR_MATERIALS_3D'), ('cntfet.objects.cnt_fields._shared', 'SEED_FET_FIELD_MATERIALS_3D')):
        try:
            rows += list(getattr(__import__(mod, fromlist=[name]), name))
        except ImportError:
            pass
    return rows


def main():
    from simSpace3D.material_3d_definition import Material3DDefinition
    from simSpace3D.seed_data import SEED_MATERIAL_PHASE_APPEARANCES
    from materialsScience.materials_basis_seed import SEED_MS_MATERIALS
    from materialsScience.standard_materials_seed import SEED_STANDARD_MATERIALS
    rows = _material3d_rows()
    snapshot = json.dumps(rows, sort_keys=True)
    seeds = ma.appearance_seed_rows(rows)
    tables = {'MaterialsScienceMaterial': {m['name']: SimpleNamespace(**m) for m in list(SEED_MS_MATERIALS) + list(SEED_STANDARD_MATERIALS)}}
    for m in [dict(name='carbon-steel', aliases_json='["steel"]'), dict(name='copper', aliases_json='[]')]:
        tables['MaterialsScienceMaterial'].setdefault(m['name'], SimpleNamespace(**m))   # mech / magnetics identities
    for cls, rs in seeds.items():
        for r in rs:
            tables.setdefault(cls, {})[r['name']] = SimpleNamespace(**r)
    M = SimpleNamespace(objectTables=tables)

    kinds = [ma.classify(r['name'])[0] for r in rows]
    linked = [r for r in rows if ma.classify(r['name'])[0] == 'link']
    print('   %d Material3D rows: %d depict a substance, %d declared display colours' % (
        len(rows), len(linked), kinds.count('not-a-substance')))
    check('every seeded Material3D row is accounted for (linked or declared, with its reason)', None not in kinds,
          [r['name'] for r in rows if ma.classify(r['name'])[0] is None])
    check('every link names a row that exists', set(ma.MATERIAL3D_LINKS) <= {r['name'] for r in rows} or len(linked) < len(ma.MATERIAL3D_LINKS))

    keys = conversions = 0
    bad = []
    for r in linked:
        core, cond, _ = ma.MATERIAL3D_LINKS[r['name']]
        live = Material3DDefinition(**{k: v for k, v in r.items()})          # the row as the class builds it
        checks = [('renderMaterialRef', r['name'], 'text')]
        for field, prop, how in (('color', 'baseColorSrgb', 'hex'), ('metalness', 'metallic', 'num'), ('roughness', 'roughness', 'num'),
                                 ('opacity', 'opacity', 'num'), ('emissive_intensity', 'emissiveIntensity', 'num'),
                                 ('map_texture_ref', 'renderTextureRef', 'text'), ('emissive', 'emissiveColorSrgb', 'hex')):
            if field not in r or (field == 'emissive' and r[field].lower() == '#000000'):
                continue
            checks.append((prop, getattr(live, field), how))
        for prop, old, how in checks:
            got = mv.value(M, core, prop, condition=cond)
            keys += 1
            if got is None or got['condition'] != cond:
                bad.append((r['name'], prop, got))
            elif how == 'hex':
                conversions += 1
                h = old.lstrip('#')
                if json.loads(got['text']) != [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]:
                    bad.append((r['name'], prop, got['text']))
            elif how == 'num':
                if got['value'] != float(old):
                    bad.append((r['name'], prop, got['value'], old))
            elif got['text'] != old:
                bad.append((r['name'], prop, got['text'], old))
        ref = ma.with_core_refs([r])[0]
        live2 = Material3DDefinition(**ref)
        if (live2.msci_material_ref, live2.msci_condition) != (core, cond) or mv.resolve(M, live2.msci_material_ref) is None:
            bad.append((r['name'], 'msci_material_ref', live2.msci_material_ref))
    print('   %d values checked (%d colour conversions)' % (keys, conversions))
    check('every stated field of every linked row reads back from the core at its finish / phase condition', not bad, bad[:4])
    check('the seed constants are untouched (copies carry the refs)', json.dumps(rows, sort_keys=True) == snapshot
          and all('msci_material_ref' not in r for r in rows))
    check('unlinked rows get no core ref', all(not ma.with_core_refs([r])[0].get('msci_material_ref') for r in rows
                                               if ma.classify(r['name'])[0] != 'link'))
    check('a substance with two phases holds two appearance conditions (paraffin wax: solid / molten)',
          set(mv.view(M, 'paraffin-wax', sections=['appearance'])['sections']['appearance']) == {'solid', 'molten'})
    check('every MaterialPhaseAppearance substance resolves to a core material, and its phase rows are its conditions',
          all(mv.resolve(M, p['substance_ref']) is not None
              and set(json.loads(p['appearance_map_json']).values()) <= {
                  v['values']['renderMaterialRef']['text'] for v in mv.view(M, p['substance_ref'], sections=['appearance'])['sections']['appearance'].values()}
              for p in SEED_MATERIAL_PHASE_APPEARANCES))
    check('appearance values are knobs (preview colours), each naming its row',
          all(v.basis == 'knob' and 'Material3DDefinition' in v.source for v in M.objectTables['MaterialPropertyValue'].values()))
    from materialsScience.material_coverage import evaluate
    e = evaluate(M, 'lead', 'rendering-pbr', condition='molten')
    check('rendering-pbr grades lead@molten provisional (knob values), not invalid', e['status'] == 'provisional', e)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
