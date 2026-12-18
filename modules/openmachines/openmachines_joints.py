"""
@module openmachines.openmachines_joints

join-5: the first real OSE joints, as composition JoinRequirement rows. Only what a source states is filled in: no
material, weld, load or life is guessed. Composition's join-rank then lists what is missing.

@consumers openmachines.openmachines_seed
"""
import json

PROV = 'join-5'
FEMALE = 'https://wiki.opensourceecology.org/wiki/File:Bobcat-QA-female.FCStd'
CEB_CYL = 'https://wiki.opensourceecology.org/wiki/CEB_Cylinder'
IN = 25.4


def _row(name, title, source, notes, **k):
    return dict(dict(name=name, display_name=title, interface_ref='', joint_form='', geometry_json='{}',
                     fit_up_json='{}', material_group_a='', material_group_b='', material_facts_json='{}',
                     process_refs_json='[]', governing_source_refs_json='[]', required_life_json='{}', duty_json='{}',
                     weld_details_json='[]', consequence='', source=source, notes=notes, is_prior=True,
                     provenance_id=PROV), **k)


JOINTS = [
    _row('ose:quick-attach-plate:joint:end-plate-to-bent-plate',
         'Quick Attach, female side: end plate to bent plate (two of them)', FEMALE + ' (sha1 1c3da765c4)',
         'From the CAD: each 9.525 mm end plate is built outward from the cut end of the 9.525 mm bent plate, so the bent '
         'plate\'s end meets the end plate\'s face. The file holds the three only as one fused solid: no weld is drawn, '
         'and nothing says how they are joined. They are judged as a weld only because welds are the only joining rows so '
         'far; the Quick Attach page\'s own aim is "Minimize welds, main attachment method bolting". How '
         'far the two outlines overlap was not measured, so a corner joint is not excluded (the same limits apply). '
         'Not stated anywhere read: material, weld size or type, loads, cycles, required life.',
         joint_form='fillet-t', geometry_json=json.dumps({'t_a_mm': 9.525, 't_b_mm': 9.525})),
    _row('ose:ceb-press:joint:cylinder-rod-to-piston',
         'CEB press cylinder (open source design): rod to piston', CEB_CYL,
         'The page: "The OSE CEB press requires a custom cylinder - 5x8x2.5 inch, but with 3.5\" of rod sticking out and '
         'no rod end" and, of the design by Aidan, "The Rod is welded to the Piston in my version." So there is no rod '
         'eye to join; the welded joint is rod to piston. Rod diameter is the 2.5 in of the first quote, in mm. How the '
         'rod meets the piston (through a bore, or end on) is not stated, so the joint form is left open; the CAD file '
         '(Universal Cylinder Builder ADW.FCStd) was not read. The design\'s own example table uses a 1.5 in rod and a '
         '1 in piston: an example, not this cylinder. Press force is stated elsewhere (2300 psi on 19.6 in^2), but '
         'whether the weld or a shoulder carries it is not, so no duty is entered. Not stated: material, required life.',
         geometry_json=json.dumps({'rod_diameter_mm': 2.5 * IN})),
]


def joint_seed_pairs(by_name):
    """The pair, or [] when composition is not enabled on this instance (its class would not exist)."""
    try:
        from polariApiServer.module_gating import module_enabled
        if not module_enabled('composition'):
            return []
    except Exception:                                       # noqa: BLE001 - gating absent: treat as all modules on
        pass
    return [('JoinRequirement', by_name('composition.joining_basis:JoinRequirement'), JOINTS)]
