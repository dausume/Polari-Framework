"""
@module openmachines.openmachines_modules

mpm-2 (arc mpm, D-mpm-2): shared module groups. custom/module_uses.json holds quoted "machine uses module" facts
(verified by ~/mech-app/ose-tools/merge_modules.py: exact page quotes, variants in the quote's own words, curation
with reasons). This builds MachineModuleUse rows, one MachineModuleGroup per module, and the project -> groups map
that MachinePriority's `shared` component reads.
"""
import json

PROV = 'mpm-2'
#: module -> (title, the OSE project that documents the module itself; '' = none)
MODULE_PROJECTS = {
    'power-cube': ('Power Cube', 'ose:power-cube'),
    'quick-attach': ('Quick Attach plate', 'ose:quick-attach-plate'),
    'hydraulic-motor': ('Hydraulic motor', 'ose:hydraulic-motor'),
    'hydraulic-cylinder': ('Hydraulic cylinder', ''),
    'hydraulic-pump': ('Hydraulic pump', ''),
    'universal-rotor': ('Universal Rotor', 'ose:universal-rotor'),
    'universal-axis': ('Universal Axis', 'ose:universal-axis'),
    'universal-power-supply': ('Universal Power Supply', 'ose:universal-power-supply'),
    'wheel-unit': ('Modular wheel unit', 'ose:modular-wheel-unit'),
    'tube-frame': ('Tube frame', ''),
}
COUNTED = ('achieved', 'design', 'target')


def module_rows(uses, project_names):
    """-> (SEED_MODULE_GROUPS, SEED_MODULE_USES, groups_by_project). Unknown projects are skipped (counted in notes
    of nothing: the merge already refuses them)."""
    use_rows, members, mentioned = [], {}, {}
    for u in uses:
        if u['project_ref'] not in project_names:
            continue
        g = 'mgrp:' + u['module']
        use_rows.append(dict(name=u['name'], project_ref=u['project_ref'], group_ref=g, module=u['module'],
                             relation=u['relation'], variant=u['variant'], quantity=u['quantity'], status=u['status'],
                             source=u['source'], quote=u['quote'], is_prior=True, provenance_id=PROV,
                             notes=u.get('notes', '')))
        (members if u['status'] in COUNTED else mentioned).setdefault(g, set()).add(u['project_ref'])
    groups = []
    for g in sorted(set(members) | set(mentioned)):
        mod = g[5:]
        title, mp = MODULE_PROJECTS.get(mod, (mod.split(':', 1)[-1].replace('-', ' ').capitalize(), ''))
        mem = sorted(members.get(g, ()))
        groups.append(dict(name=g, module=mod, title=title, module_project_ref=mp if mp in project_names else '',
                           member_count=len(mem), mentioned_count=len(mentioned.get(g, set()) - set(mem)),
                           members_json=json.dumps(mem), is_prior=True, provenance_id=PROV,
                           notes='' if mp in project_names or not mp else 'module project %s not seeded' % mp))
    by_project = {}
    for g in groups:
        for m in json.loads(g['members_json']):
            by_project.setdefault(m, []).append(g['name'])
        if g['module_project_ref'] and g['member_count']:
            by_project.setdefault(g['module_project_ref'], []).append(g['name'] + ' (is the module)')
    return groups, sorted(use_rows, key=lambda r: r['name']), {k: sorted(set(v)) for k, v in by_project.items()}
