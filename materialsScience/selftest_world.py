"""
@module materialsScience.selftest_world

The core-material world the mfr selftests check against, built from the same seed lists the boot seeds (no server):
core materials (+ the names only a live DB holds), material lineage, feedstocks, relations and refinement rows.
Shared by selftest_refinement_processes and selftest_route_chains so they cannot drift apart.
"""
from types import SimpleNamespace

#: names a live instance holds that no seed list here carries (pinned, as in selftest_material_families)
LIVE_ONLY = ['aluminium', 'borosilicate-glass', 'lead', 'polysilicon-doped', 'silica-flour', 'silicon-dioxide-thermal',
             'tool-steel', 'tpu', 'tungsten', 'zinc-metal', 'alumina-ceramic']


def core_materials():
    from materialsScience.material_families_seed import SEED_FAMILY_MATERIALS
    from materialsScience.materials_basis_seed import SEED_MS_MATERIALS
    from materialsScience.standard_materials_seed import SEED_STANDARD_MATERIALS
    from materialsScience.dielectric_optics_seed import SEED_DIELECTRIC_MATERIALS
    from materialsScience.bio_alloys_seed import SEED_BIO_ALLOY_MATERIALS
    from aquaponics.pot_materials_seed import SEED_POT_MATERIALS
    from mech.custom.material_core import core_seed_rows
    from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS
    from magnetics.custom.material_core import core_seed_rows as mag_core_rows
    from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS as MAG_OPTIONS
    mats = {}
    for r in (SEED_MS_MATERIALS + SEED_STANDARD_MATERIALS + SEED_POT_MATERIALS + SEED_DIELECTRIC_MATERIALS
              + SEED_BIO_ALLOY_MATERIALS + core_seed_rows(SEED_MECH_MATERIAL_OPTIONS)['MaterialsScienceMaterial']
              + mag_core_rows(MAG_OPTIONS)['MaterialsScienceMaterial'] + SEED_FAMILY_MATERIALS
              + [{'name': n} for n in LIVE_ONLY]):
        mats.setdefault(r['name'], dict({'aliases_json': '[]', 'tags_json': '[]'}, **r))
    return mats


def tables(refinement=False, relations=False, routes=False):
    """{class: {name: row}} for a SimpleNamespace manager."""
    from materialsScience.material_families_seed import SEED_MATERIAL_LINEAGE
    from materialsScience.material_feedstocks_seed import SEED_MATERIAL_FEEDSTOCKS
    from materialsScience.gear_materials_seed import SEED_GEAR_FEEDSTOCKS
    ns = lambda rows: {r['name']: SimpleNamespace(**{k: v for k, v in r.items() if k != '_converge'})  # noqa: E731
                       for r in rows}
    t = {'MaterialsScienceMaterial': ns(core_materials().values()),
         'MaterialLineage': ns(SEED_MATERIAL_LINEAGE),
         #: the boot seeds both lists into MaterialFeedstock (polariServer seed pairs)
         'MaterialFeedstock': ns(SEED_MATERIAL_FEEDSTOCKS + SEED_GEAR_FEEDSTOCKS)}
    if relations:
        from materialsScience.material_relations_seed import SEED_MATERIAL_RELATIONS
        t['MaterialRelation'] = ns(SEED_MATERIAL_RELATIONS)
    if refinement:
        from materialsScience.refinement_processes_seed import refinement_seed_rows
        ph, pr, im = refinement_seed_rows()
        t['RefinementPhysics'], t['RefinementProcess'], t['RefinementImplementation'] = ns(ph), ns(pr), ns(im)
    if routes:
        from materialsScience.material_routes_seed import SEED_LOCALIZABLE_CANDIDATES, SEED_MATERIAL_ROUTES
        t['LocalizableMaterialCandidate'], t['MaterialRoute'] = ns(SEED_LOCALIZABLE_CANDIDATES), ns(SEED_MATERIAL_ROUTES)
    return t


def manager(**kw):
    return SimpleNamespace(objectTables=tables(**kw))
