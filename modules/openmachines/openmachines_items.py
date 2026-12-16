"""
@module openmachines.openmachines_items

ose-2 (OSE_MACHINES_SURVEY; Dustin 2026-12-16 "finish the remaining work"): every OSE machine, version, module
and building becomes an EngineeredItem. These are ROWS of engineered_items' classes, referenced by name: the
facet templates of four archetypes and the link rules that build the items from the ose-4 rows. engineered_items
itself is untouched. Items are BUILT by its eit-build-items analysis, never seeded.

  at-open-machine   a GVCS machine or one of its versions (the version is a child item of its family)
  at-open-building  a house / greenhouse / the Village Construction Set
  at-open-module    a module a machine is built from (Power Cube set, Universal Axis, ...)

Part libraries are not items. They appear as the mechanical/part-library facet of the machine they belong to.
The capability join uses the class-qualified tool_ref that ose-4 writes ('openmachines.OpenDesignProject:<name>').
Limits and refinement implementations follow the capability through via_rule.
"""
import json

PROV = 'ose-2'
ROOT = 'OpenDesignProject'
ITEM = 'item:open:{name}'


def _t(d, a, required=True):
    return {'discipline': d, 'aspect': a, 'required': required}


def _tmpl(arch, facets, notes):
    return dict(name='eit-template:' + arch, archetype_ref=arch, facets_json=json.dumps(facets), is_prior=True,
                provenance_id=PROV, notes=notes)


SEED_OSE2_TEMPLATES = [
    _tmpl('at-open-machine', [
        _t('mechanical', 'open-design'), _t('mechanical', 'stated-specs'), _t('mechanical', 'reference-files'),
        _t('mechanical', 'part-library', False), _t('assembly', 'modules', False),
        _t('manufacturing', 'capability', False), _t('manufacturing', 'limits', False),
        _t('material', 'refinement', False), _t('material', 'gas-streams', False)],
        'an open machine (OSE GVCS machine or one version of it), rooted on openmachines OpenDesignProject. A machine '
        'with no stated figures or no CAD in the store reads missing there; capability / limits / refinement only '
        'where the machine makes something (ose-4 rule).'),
    _tmpl('at-open-building', [
        _t('mechanical', 'open-design'), _t('mechanical', 'stated-specs'), _t('mechanical', 'reference-files', False),
        _t('assembly', 'modules', False)],
        'an open building design (Seed Eco-Home, MicroHouse, greenhouse, Village Construction Set)'),
    _tmpl('at-open-module', [
        _t('mechanical', 'open-design'), _t('mechanical', 'stated-specs', False),
        _t('mechanical', 'reference-files', False), _t('material', 'gas-streams', False)],
        'a module open machines are built from'),
]


def _rule(name, kind, discipline, aspect, target_class, **kw):
    r = dict(name=name, kind=kind, applies_to_root_class=ROOT, discipline=discipline, aspect=aspect,
             target_class=target_class, target_filter_json=json.dumps(kw.pop('filt', {})),
             target_path=kw.pop('target_path', 'name'), root_path=kw.pop('root_path', 'name'), root_transform='',
             constant_ref='', item_name_template=kw.pop('item_name', ''), archetype_template=kw.pop('archetype', ''),
             level=kw.pop('level', ''), state_rule='defined', many=kw.pop('many', False),
             basis=kw.pop('basis', 'derived'), match=kw.pop('match', 'equals'), list_key='', use_aliases=False,
             root_alias_path='', via_rule=kw.pop('via', ''), parent_template=kw.pop('parent', ''), is_prior=True,
             provenance_id=PROV, notes=kw.pop('notes', ''))
    assert not kw, kw
    return r


def link_rules(projects):
    """The rules. Modules split on whether they have a parent: a root rule's parent template has no 'if', so the
    parents are listed from the rows (a module whose parent is '' gets no parent)."""
    module_parents = sorted({p['parent'] for p in projects if p['kind'] == 'module' and p['parent']})
    root = dict(item_name=ITEM, basis='cited')
    return [
        _rule('eit-rule:open:root', 'root', 'mechanical', 'open-design', ROOT, filt={'kind': ['machine', 'building']},
              archetype='at-open-{kind}', level='product', **root),
        _rule('eit-rule:open:version', 'root', 'mechanical', 'open-design', ROOT, filt={'kind': 'machine-version'},
              archetype='at-open-machine', level='product', parent='item:open:{parent}',
              notes='a version / prototype is a child item of its family (parent)', **root),
        _rule('eit-rule:open:module', 'root', 'mechanical', 'open-design', ROOT,
              filt={'kind': 'module', 'parent': module_parents}, archetype='at-open-module', level='assembly',
              parent='item:open:{parent}', **root),
        _rule('eit-rule:open:module-free', 'root', 'mechanical', 'open-design', ROOT,
              filt={'kind': 'module', 'parent': ''}, archetype='at-open-module', level='assembly', **root),
        _rule('eit-rule:open:specs', 'join', 'mechanical', 'stated-specs', 'OpenDesignSpec', target_path='project_ref',
              many=True, basis='cited', notes='every figure the page states, with its quote'),
        _rule('eit-rule:open:files', 'join', 'mechanical', 'reference-files', 'OpenDesignFile',
              target_path='project_ref', many=True, basis='cited', notes='CAD pointers into the reference store'),
        _rule('eit-rule:open:gas-streams', 'join', 'material', 'gas-streams', 'OpenDesignGasRole',
              target_path='project_ref', many=True, basis='cited',
              notes='every gas / fuel stream the page states, with its quote (arc gas, D-gas-1)'),
        _rule('eit-rule:open:part-library', 'join', 'mechanical', 'part-library', ROOT, filt={'kind': 'part-library'},
              target_path='parent', many=True, basis='cited'),
        _rule('eit-rule:open:modules', 'join', 'assembly', 'modules', ROOT, filt={'kind': 'module'},
              target_path='parent', many=True, basis='cited'),
        _rule('eit-rule:open:capability', 'join', 'manufacturing', 'capability', 'ManufacturingCapability',
              target_path='tool_ref', match='qualified', many=True, basis='cited',
              notes="tool_ref 'openmachines.OpenDesignProject:<name>' (ose-1 / ose-4)"),
        _rule('eit-rule:open:limits', 'join', 'manufacturing', 'limits', 'ManufacturingLimit',
              via='eit-rule:open:capability', target_path='capability_ref', many=True, basis='cited'),
        _rule('eit-rule:open:refinement', 'join', 'material', 'refinement', 'RefinementImplementation',
              filt={'machine_kind': 'manufacturing-capability'}, via='eit-rule:open:capability',
              target_path='machine_ref', many=True,
              notes="materials_science refinement routes this machine implements (econ's mfr-4 rows, ose-3)"),
    ]


def ose2_seed_pairs(projects, by_name):
    """The pairs, or [] when engineered_items is not enabled on this instance (its classes would not exist)."""
    try:
        from polariApiServer.module_gating import module_enabled
        if not module_enabled('engineered_items'):
            return []
    except Exception:                                       # noqa: BLE001 - gating absent: treat as all modules on
        pass
    by = lambda c: by_name('engineered_items.engineered_items_basis:%s' % c)   # noqa: E731
    return [('EngineeredItemFacetTemplate', by('EngineeredItemFacetTemplate'), SEED_OSE2_TEMPLATES),
            ('EngineeredItemLinkRule', by('EngineeredItemLinkRule'), link_rules(projects))]
