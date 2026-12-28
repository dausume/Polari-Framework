"""
@module gears.gear_rating_seed

GearRatingBasis rows (arc mdu, mdu-2): what the planetary stage check (gears.custom.gear_strength) rates against.

@consumers mech_gearbox.mech_gearbox_seed (seeds them), gears.custom.gear_strength
"""
import json

PROV = 'mdu-2'

SEED_GEAR_RATING_BASES = [
    dict(name='grb-medium-carbon-steel-proxy', display_name='Medium-carbon steel, not hardened (proxy for 45 steel)',
         kind='tooth-material', standing='proxy',
         props_json=json.dumps(dict(e_mpa=205000.0, nu=0.3, bending_fatigue_limit_mpa=260.0, stress_ratio=-1.0,
                                    cycles=1e7, density_kg_m3=7832.0)),
         source='Materials 2021, 14(15):4318 (CC BY 4.0): 0.6 % C pearlitic wheel steel, UTS 910 MPa; fatigue limit '
                'at R = -1 is 400-410 MPa in rotating bending and 260-270 MPa in ultrasonic push-pull. The LOWER end '
                'of the lower one is used. E and nu: textbook prior for carbon steel. '
                'Density: plain carbon steel AISI 1010 at 300 K, as materialsScience.engines.winding_thermal holds it.',
         notes='PROXY, not 45 steel: that steel holds more carbon. Hardening should raise the limit, but the drawings '
               'give no hardness, so no credit is taken. The root fillet stress concentration is not in the check.'),
    dict(name='grb-lube-50cp', display_name='Gear lubricant, 50 cP (assumed)', kind='lubricant', standing='knob',
         props_json=json.dumps(dict(viscosity_cp=50.0)),
         source='the design-example oil of NASA TP-1622 (1980), table III: 0.05 N s/m2',
         notes='KNOB: YHorizon-JM states no lubricant. A greased actuator is probably boundary lubricated.'),
]
for _r in SEED_GEAR_RATING_BASES:
    _r.update(is_prior=True, provenance_id=PROV)
