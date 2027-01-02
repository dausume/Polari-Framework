"""
@module mech.custom.material_kit_parts

Materials that parts of our kits are made of and the core table did not hold (mkw-1). Dustin 2027-01-01: "so long as we assign exact materials to the parts, which we
definitely need to, we should be able to derive the weight". Only what a named page states is given, mostly the density; strengths are absent, not guessed.
Same shape as material_core.NEW_MATERIALS.
"""


def kit_part_new_materials():
    from mech.custom.material_core import V

    def m(name, display, aliases, tags, says, density):
        return dict(name=name, display_name=display, kind='pure', category='structural', aliases=aliases, tags=sorted(tags + ['mech']), description=says, sections=[('physical', '', '', [density])])

    return [
        m('aluminium-5052', 'Aluminium 5052-H32 (sheet)', ['al-5052', '5052', '5052-h32'], ['metal', 'aluminium', 'sheet'], 'Sheet for bent parts: our arm brackets and drawers.',
          V('density', 2680.0, source='aerospacemetals.com Aluminum-5052-H32.pdf and the same table at protolabs.com: 2.68 g/cc, "AA; Typical"')),
        m('aluminium-mic6', 'Cast aluminium tooling plate MIC 6', ['mic6', 'mic-6'], ['metal', 'aluminium', 'plate', 'cast'], 'Cast and milled plate: printer beds.',
          V('density', 2796.0, prior=True, source='upmet.com MIC 6: 0.101 lb/in3, which is 2796 kg/m3', note='the same page also rounds to 2.7 g/cm3, 3.5 % less; no sheet of the maker read')),
        m('bearing-steel-100cr6', 'Bearing steel 100Cr6 (1.3505, AISI 52100)', ['100cr6', '1.3505', '52100'], ['metal', 'steel', 'bearing'], 'Balls, races and guide rails.',
          V('density', 7810.0, source='lucefin.com technical card 100Cr6: 7.81 kg/dm3', note='others read: 7.80 (Ovako), 7.83 (SIJ), 7.9 (Kipp)')),
        m('bronze-sae841', 'Sintered bronze SAE 841, oil filled', ['sae-841', 'oilite'], ['metal', 'bronze', 'bearing'], 'Porous plain bushes, about 19 % oil by volume.',
          V('density', low=6400.0, high=6800.0, source='nationalbronze.com SAE 841: 6.4 to 6.8 g/cm3')),
        m('uhpc', 'Ultra high performance concrete (UHPC), cast', ['uhpc-concrete'], ['concrete', 'cast'], 'Cast machine frames: base and gantry of Bill the Bootstrap Mill.',
          V('density', 2400.0, prior=True, source='Expatria-Technologies/bootstrap-bill-mill README, commit 8701e089: 27.75 l weigh 66.6 kg and 30.12 l weigh 72.3 kg, both 2400 kg/m3', note='what its maker reckons with for one mix; a cast piece was not weighed')),
        m('pmma-cast', 'Cast acrylic sheet (PMMA)', ['acrylic', 'pmma', 'plexiglas', 'perspex'], ['polymer', 'sheet'], 'Clear and opaque panels.',
          V('density', 1190.0, source='Plexiglas GS and Perspex cast sheet data sheets: 1.19 g/cm3, ISO 1183')),
    ]
