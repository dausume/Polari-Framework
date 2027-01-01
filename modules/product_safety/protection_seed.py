"""
@module product_safety.protection_seed

Machines and methods for handling safely what the loop already holds (Dustin 2027-01-01). Reports behind it: dust and powder;
gases, fire, chemicals, alarms. Everything is on paper.
"""
import json

PROV = 'safe-3'
LOOP = 'economic-loop-round-3'
J = json.dumps
POW, LIQ, GAS, DUST, FGAS, FSOL, SKIN = ('breathing, powder', 'breathing, liquid', 'breathing, gas', 'dust', 'fire, gas', 'fire, solid', 'skin and eyes')
DRY = ['lime:powder', 'timet:powder', 'waste-metal-dust:powder']
LIGHT = ['timet:powder', 'waste-metal-dust:powder', 'magmet:solid', 'calmet:solid', 'sodium:solid']
SOUR = ['waste-cl2:gas', 'waste-so2:gas', 'waste-h2s:gas', 'waste-nox:gas', 'waste-biogas:gas']


def _p(rank, name, title, layer, groups, thing, docs, first='', gap='', only=(), without=(), state='', notes=''):
    return dict(name=name, title=title, layer=layer, groups_json=J(groups), only_json=J(list(only)), not_json=J(list(without)),
                thing_ref='%s:%s' % (LOOP, thing) if thing else '', state=state or ('documented' if docs else 'idea'), rank=rank,
                first_calculation=first, gap=gap, documents_json=J(['us-' + d for d in docs]), provenance_id=PROV, notes=notes)


SEED_PROTECTIONS = [
    _p(1, 'loop-stop', 'Safety loop: spring-shut valves, no software', 'stop', [GAS, FGAS], 'safeloop', ['2126587'], 'gas left between valve and furnace; seconds to '
       'close'),
    _p(1, 'alarms', 'Bought gas alarms', 'detect', [GAS, FGAS], 'gasalarm', [], 'where to hang each one, by weight of the gas', state='bought', gap='no alarm '
       'chosen for nitrogen oxides and sulfur dioxide', without=['waste-nox:gas', 'waste-so2:gas', 'waste-organic-fumes:gas'],
       notes='nitrogen, argon and carbon dioxide are seen as missing oxygen'),
    _p(2, 'wet-route', 'Wet milling, pastes, pellets and beads', 'avoid', [POW, DUST], 'granpan', ['2876491'], 'water and drying energy per kg', without=DRY),
    _p(2, 'solid-forms', 'Buying and keeping it as lumps, rods and blocks', 'avoid', [POW, DUST], '', [], 'which powders can be skipped', only=DRY),
    _p(3, 'glove-cabinet', 'Glove cabinet under slight suction', 'enclose', [POW, LIQ], 'glovecab', ['3354616', '4450964'], 'flow at a lost glove'),
    _p(4, 'fine-filter', 'Deep fine filter, changed into a bag', 'catch', [POW, LIQ, DUST], 'finefilt', ['3354616', '4450964'], 'fiber depth for 99.9 % at 0.3 '
       'micrometer', gap='own filter unproven: bought paper behind it', without=['waste-metal-dust:powder', 'timet:powder']),
    _p(4, 'water-bench', 'Water grinding benches, steel and light metal apart', 'catch', [DUST, POW], 'wetbench', ['2373330', '5762663'], 'slot length, fan, hydrogen per '
       'shift', gap='current fire code for metal dust not read', only=['waste-metal-dust:powder', 'timet:powder', 'waste-mineral-dust:powder']),
    _p(5, 'arresters', 'Water flame arresters, liquid vents, flare', 'vent', [FGAS, GAS], 'arrester', ['1955679', '4773441', '4741691'], 'water depth, vent width',
       without=['waste-cl2:gas', 'waste-so2:gas', 'waste-nox:gas'], gap='not for hydrogen with oxygen; gap size for wood gas unknown'),
    _p(5, 'hydrogen-drum', 'Detonation drum for hydrogen with oxygen', 'vent', [FGAS], 'h2drum', ['4374649'], 'nozzle spacing, wall stress', only=['waste-h2-waste:gas']),
    _p(5, 'room-air', 'Room fan and pit blower', 'vent', [GAS], 'ventfan', [], 'air changes by room', only=['nitro:gas', 'argonown:gas', 'waste-co2-rich:gas',
       'waste-organic-fumes:gas'], gap='not designed'),
    _p(6, 'eye-wash', 'Eye wash, then shower', 'wash', [SKIN], 'eyewash', ['4012798', '4363146'], 'nozzle and tank height', gap='1,100 liters of water for the shower'),
    _p(7, 'sour-gas-washer', 'Gas washer', 'vent', [GAS], 'scrub', ['4411846'], 'liquid per kg of gas', only=SOUR),
    _p(7, 'lye-tank', 'Standing lye tank for chlorine', 'neutralize', [GAS], 'clemerg', [], 'lye mass, warming, back pressure', only=['waste-cl2:gas'], gap='our idea, no '
       'source'),
    _p(8, 'purge', 'Purge before lighting, flame guard', 'stop', [FGAS], 'purge', ['3574495', '2126587'], 'four volumes by fan flow'),
    _p(9, 'metal-fire-set', 'Dry salt powder, scoop, smothering pan', 'put out', [FSOL], 'metfire', ['4356869', '4149976', '2937990'], 'sodium volume against pan',
       only=LIGHT, gap='caustic smoke'),
    _p(9, 'water-and-lid', 'Water, lid or blanket for ordinary fires', 'put out', [FSOL], '', [], '', without=LIGHT, notes='general knowledge; never on metal'),
    _p(10, 'fume-hood', 'Cover and suction over acid tanks', 'enclose', [LIQ], 'ventfan', [], 'air speed at the opening', only=['hclown:liquid'], gap='not designed'),
    _p(10, 'drip-trays', 'Drip trays and neutralizing tank', 'neutralize', [LIQ, SKIN], 'neutank', [], 'volume of the largest tank', gap='not designed'),
    _p(11, 'sealed-vacuum', 'Sealed vacuum cleaner and wiping wet', 'clean up', [POW, DUST], 'sealvac', ['4581050'], 'pressure budget', without=['waste-metal-dust:powder',
       'timet:powder']),
    _p(11, 'soft-brush', 'Brass scoop and soft brush into a lidded steel can', 'clean up', [DUST, POW], '', [], '', only=['waste-metal-dust:powder', 'timet:powder'],
       notes='general practice, source not read'),
    _p(12, 'docking', 'Docking valves and closed sack opener', 'enclose', [POW], 'dockvalve', ['3106223', '5150735', '5222511'], 'seal gap and force'),
    # ---- dangers without a satisfying answer
    _p(1, 'open-chlorine-room', 'Chlorine loose in the room with the power out', 'neutralize', [GAS], '', [], only=['waste-cl2:gas'], state='open', gap='nothing found that works '
       'without a fan: keep the cell outdoors and store no chlorine'),
    _p(1, 'open-mixed-waste', 'Acid poured into chlorine or sulfide waste', 'avoid', [], '', [], state='open', gap='gives poison gas: separate colored cans and a written rule first'),
    _p(2, 'open-crossover', 'Oxygen leaking into the hydrogen line', 'detect', [FGAS], '', [], only=['waste-h2-waste:gas'], state='open', gap='no sensor chosen'),
    _p(2, 'open-battery', 'A whole sodium-sulfur battery burning', 'vent', [GAS], '', [], only=['waste-so2:gas'], state='open', gap='more sulfur dioxide than a washer takes: outdoors only'),
    _p(3, 'open-machine-fire', 'Light-metal fire inside a machine tool', 'put out', [FSOL], '', [], only=['waste-metal-dust:powder'], state='open', gap='no design'),
    _p(3, 'open-oxygen', 'Cleaning parts for oxygen-rich gas', 'avoid', [FGAS], '', [], only=['waste-oxygen-rich:gas'], state='open', gap='no primary rules read'),
]
SEED_PROTECTION_ANALYSES = [dict(
    name=n, domain='product_safety', callable_ref='product_safety.custom.protection_checks:' + fn, description=d, params_json=J(p), enabled=True,
    is_prior=True, provenance_id=PROV, notes='') for n, fn, p, d in (
    ('protection-coverage', 'protection_coverage', {'material': "material_ref or ''"}, 'What protects people from each material, and what is left uncovered.'),
    ('protection-order', 'protection_order', {}, 'Which protection to work out first.'))]
