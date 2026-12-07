"""mat-2 parity and mat-7 behaviour of mech's contribution to the one material model.

  PYTHONPATH=<framework>:<framework>/modules python3 -m mech.custom.material_core_selftest
"""
import json
import unittest
from types import SimpleNamespace

from materialsScience import material_view as mv
from materialsScience.material_vocabulary import canonical
from mech.custom import material_core as mc
from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS as OPTIONS


def _manager():
    tables = {}
    for cls, rows in mc.core_seed_rows(OPTIONS).items():
        tables[cls] = {r['name']: SimpleNamespace(**r) for r in rows}
    tables['MechMaterialOption'] = {o['name']: SimpleNamespace(**o) for o in OPTIONS}
    return SimpleNamespace(objectTables=tables)


M = _manager()


class Parity(unittest.TestCase):
    def test_every_option_points_at_its_core_row(self):
        for o in OPTIONS:
            self.assertEqual(o['msci_material_ref'], mc.CORE_NAMES[o['name']], o['name'])
            self.assertEqual(mv.resolve(M, o['name'])._name if False else mv.resolve(M, o['name']).name, mc.CORE_NAMES[o['name']])

    def test_every_numeric_property_reads_back_converted(self):
        checked = 0
        for o in OPTIONS:
            for key, entry in json.loads(o['properties_json']).items():
                raw = entry['value']
                c = canonical(key)
                got = mv.value(M, o['name'], key)
                if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                    if raw == -1:
                        self.assertIsNone(got, (o['name'], key))           # 'no number held' stays absent
                        continue
                    self.assertIsNotNone(got, (o['name'], key))
                    self.assertAlmostEqual(got['value'], raw * c[2], delta=abs(raw * c[2]) * 1e-12, msg=(o['name'], key))
                    self.assertEqual(got['unit'], c[3])
                else:
                    self.assertEqual(got['text'], raw if isinstance(raw, str) else json.dumps(raw, sort_keys=True))
                checked += 1
        self.assertGreater(checked, 250)

    def test_sections_load_separately(self):
        v = mv.view(M, 'al_6063', sections=['elastic'])
        self.assertEqual(set(v['sections']), {'elastic'})
        self.assertEqual(v['sections']['elastic']['']['values']['youngsModulus']['value'], 68.9e9)
        full = mv.view(M, 'aluminium-6063')
        self.assertTrue({'physical', 'elastic', 'strength', 'tribology', 'environment', 'sourcing', 'process'} <= set(full['sections']))
        self.assertEqual(set(full['sections']['strength']), {'', 'T6'})

    def test_aliases_from_other_tables_resolve(self):
        for alias, core in (('aluminum-6061', 'aluminium-6061-t6'), ('stainless_a2_a4', 'stainless-304'), ('a2', 'stainless-304'),
                            ('brass', 'brass-leaded'), ('opt-ndfeb', 'ndfeb'), ('1.4404', 'stainless-316l')):
            self.assertEqual(mv.resolve(M, alias).name, core, alias)


class NewMaterials(unittest.TestCase):
    def test_wood_pp_uses_its_flexural_modulus_and_names_it(self):
        e = mv.fem_elastic(M, 'item-kh-8')
        self.assertEqual((e['ok'], e['model'], e['E'], e['nu']), (True, 'isotropic', 6.2e9, 0.3))
        self.assertIn('flexuralModulus', e['basis']['E'])
        self.assertIn('knob', e['basis']['nu'])
        a = mv.value(M, 'kh-8', 'baseColorSrgb', condition='anthracite')
        self.assertEqual(a['condition'], 'anthracite')
        cte = mv.value(M, 'kh-8', 'thermalExpansion', direction='2')
        self.assertEqual((cte['low'], cte['high']), (20e-6, 70e-6))

    def test_wood_pe_refuses_fem_naming_the_gap(self):
        e = mv.fem_elastic(M, 'wfc-8')
        self.assertFalse(e['ok'])
        self.assertIn('youngsModulus', e['missing'])
        self.assertEqual(mv.require(M, 'wfc-8', ['youngsModulus'])[0]['section'], 'elastic')
        self.assertAlmostEqual(mv.value(M, 'wfc-8', 'density')['value'], 1302.9, places=1)

    def test_frp_is_orthotropic_from_its_constituents(self):
        e = mv.fem_elastic(M, '8020-frp')
        self.assertEqual((e['ok'], e['model']), (True, 'orthotropic'))
        vf = (0.8 / 2540) / (0.8 / 2540 + 0.2 / 1150)
        self.assertAlmostEqual(e['E1'], vf * 72e9 + (1 - vf) * 3.0e9, delta=1e3)
        self.assertAlmostEqual(e['E2'], 1 / (vf / 72e9 + (1 - vf) / 3.0e9), delta=1e3)
        self.assertGreater(e['E1'] / e['E2'], 5)
        self.assertTrue(all(b.startswith('derived') for b in e['basis'].values()))
        d = mv.derive(M, 'glass-pu-pultruded')['derived']
        self.assertAlmostEqual(d['density']['value'], vf * 2540 + (1 - vf) * 1150, places=6)

    def test_conditions_and_short_fibres(self):
        self.assertEqual(mv.fem_elastic(M, 'pa6-gf30', condition='conditioned')['E'], 6.2e9)
        self.assertEqual(mv.fem_elastic(M, 'pa6-gf30', condition='dry')['E'], 9.5e9)
        hd = mv.derive(M, 'pa6-gf30')['derived']['youngsModulus']
        self.assertTrue(2.6e9 < hd['value'] < 15e9 and 'Halpin-Tsai' in hd['source'])
        z, xy = (mv.fem_elastic(M, 'pla', condition=c)['E'] for c in ('printed-Z', 'printed-XY'))
        # cite-1 (PRINTED_MATERIAL_DATA_R1): the knob priors 3.5e9 x 0.80 / x 0.95 are replaced by cited values:
        # printed-Z = Bambu PLA Basic TDS V2.0 "Young's Modulus (Z) 2160 +- 90 MPa" -> 2.16e9 Pa;
        # printed-XY = Prusament PLA TDS v1.1 "Tensile Modulus Horizontal 2.3 +- 0.1 GPa" -> 2.3e9 Pa
        self.assertAlmostEqual(z, 2.16e9)
        self.assertAlmostEqual(xy, 2.3e9)
        self.assertEqual(mv.value(M, 'aluminium-6060', 'yieldStrength', condition='T5')['value'], 120e6)
        # cite-1: the T66 row is now cited (EN 1999-1-1 Table 3.2b / EN 755-2 Table 37 via Gitter 2008: EP 3 < t <= 25
        # f_o 150 N/mm2, same number as the prior), so it is no longer a prior
        self.assertFalse(mv.value(M, 'aluminium-6060', 'yieldStrength', condition='T66')['is_prior'])

    def test_every_value_states_its_basis(self):
        for r in M.objectTables['MaterialPropertyValue'].values():
            self.assertIn(r.basis, ('cited', 'measured', 'derived', 'knob', 'undetermined'), r.name)
            if r.basis == 'cited':
                self.assertTrue(r.source, r.name)



class Coverage(unittest.TestCase):
    def setUp(self):
        from materialsScience import material_coverage as mc_
        self.c = mc_

    def test_statuses(self):
        ev = self.c.evaluate
        self.assertEqual(ev(M, 'stainless-316l', 'linear-elastic')['status'], 'valid')
        kh = ev(M, 'kh-8', 'linear-elastic')
        self.assertEqual(kh['status'], 'provisional')
        self.assertTrue(any('stand-in: flexuralModulus' in p['why'] for p in kh['provisional']))
        wfc = ev(M, 'wfc-8', 'linear-elastic')
        self.assertEqual(wfc['status'], 'invalid')
        self.assertEqual(wfc['missing'][0]['property'], 'youngsModulus')
        frp = ev(M, '8020-frp', 'linear-elastic-orthotropic')
        self.assertEqual(frp['status'], 'provisional')
        self.assertTrue(all(p['why'].startswith('derived') for p in frp['provisional']))
        self.assertEqual(ev(M, '8020-frp', 'casting')['status'], 'excluded')
        self.assertEqual(ev(M, 'anodise', 'linear-elastic')['status'], 'excluded')
        iso = ev(M, 'aluminium-6061-t6', 'linear-elastic-orthotropic')
        self.assertNotEqual(iso['status'], 'invalid')
        self.assertTrue(any('isotropic' in p['why'] for p in iso['provisional']))
        self.assertEqual(ev(M, 'pla', 'casting')['status'], 'invalid')               # no casting route recorded: a gap, not n/a

    def test_programs_get_refusals_and_validity(self):
        r = self.c.assert_valid(M, 'wfc-8', 'linear-elastic')
        self.assertFalse(r['ok'])
        self.assertIn('youngsModulus', r['error'])
        self.assertFalse(self.c.assert_valid(M, 'kh-8', 'linear-elastic', allow_provisional=False)['ok'])
        self.assertTrue(self.c.assert_valid(M, 'kh-8', 'linear-elastic')['ok'])
        self.assertEqual(mv.fem_elastic(M, 'kh-8')['validity']['status'], 'provisional')
        self.assertFalse(mv.fem_elastic(M, 'anodise')['ok'])

    def test_every_property_is_accounted_for_or_listed(self):
        from materialsScience.material_vocabulary import VOCAB
        for name in M.objectTables['MaterialsScienceMaterial']:
            g = self.c.gaps(M, name)
            listed = sum(len(v) for v in g['unaccounted'].values())
            self.assertEqual(g['held'] + g['not_applicable'] + listed, len(VOCAB), name)
        g = self.c.gaps(M, 'anodise')
        self.assertNotIn('elastic', g['unaccounted'])                                 # declared n/a, not a gap
        self.assertIn('youngsModulus', self.c.gaps(M, 'wfc-8')['unaccounted']['elastic'])

    def test_refresh_writes_rows(self):
        out = self.c.refresh_coverage(M, material='kh-8')
        self.assertTrue(out['ok'])
        rows = M.objectTables['MaterialCoverage']
        self.assertEqual(rows['wood-pp-composite@linear-elastic']['status'], 'provisional')
        self.assertEqual(rows['wood-pp-composite@*']['status'], 'partial')
        self.assertGreater(rows['wood-pp-composite@*']['unaccounted_count'], 0)


if __name__ == '__main__':
    unittest.main()
