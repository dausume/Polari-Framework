"""
@module motors.custom.material_recipe

ONE material recipe format for motor / actuator parts (task 2026-12-15). A recipe is a part ROLE made of a stock in a
process state; every property carries a status (measured | cited | model | proxy | derived | missing) and a source,
so the solver gets exactly what is known and the ranking knows what it may claim.

  part_role        plunger | pole | return-yoke-tube | return-yoke-plate | stator-tooth | back-disc | rotor-segment |
                   back-iron | magnet | winding-insulation | former | potting | case-contact | cooling
  stock / grade    the material as bought or made, its B-H curve name (engines/bh_curves) and model mu_ri
  process_state    as-drawn / annealed / machined ...; heat_treatment stated, never implied
  lamination       None (solid) or {gauge_mm, planes_contain: [flux directions lying IN the insulated sheets / wires],
                   coating, stack_factor, stack_basis}. The solver law follows from it (bh_curves stack): flux must lie
                   in planes_contain for the part's flux direction, else the recipe is REFUSED for that part (flux
                   across the insulation is a series gap; the SRM's radial-normal sheets are not copied onto a
                   solenoid whose plunger and tube carry axial flux and whose plates carry radial flux)
  resistivity, thermal (k in-plane / through, cp, density), loss_fit {domain f, B, source}, provenance
  availability     local-stock | local-make | commercial-order | unavailable

Winding insulation, former, potting, case contact and cooling are SEPARATE recipes (separate roles), never folded into
the steel. qualify(): 'not-local' when unavailable (not a locally reproducible candidate), 'screening' when any
property the solve uses is a model / proxy / missing, else 'qualified'. A screening recipe supports a LABELLED
screening ranking only.
"""
import copy

VERSION = 'mrc-1'
ROLES = ('plunger', 'pole', 'return-yoke-tube', 'return-yoke-plate', 'stator-tooth', 'back-disc', 'rotor-segment',
         'back-iron', 'magnet', 'winding-insulation', 'former', 'potting', 'case-contact', 'cooling')
MAGNETIC_ROLES = ROLES[:9]
AVAILABILITY = ('local-stock', 'local-make', 'commercial-order', 'unavailable')
STATUS_OK = ('measured', 'cited')

_LC_K = dict(value_w_mk=52.0, status='proxy', source='Carollo et al., Materials 12:2579 (2019), CC BY: AISI 1045 '
                                                     '(no open value for 1010 / 1018) - motors/custom/axf_thermal')
_LC_RHO = dict(status='cited', source='engines/bh_curves frohlich-iron resistivity (as axf_srm RHO_STATUS)')

RECIPES = {
    'solid-low-carbon-as-drawn': dict(
        title='solid low-carbon steel bar / tube / plate (1010-1018 class), as drawn, machined',
        stock='low-carbon steel (1010-1018 class)', bh='frohlich-iron', mu_ri=1000.0,
        bh_status='model', bh_source='Frohlich-Kennelly MODEL curve, mu_ri 1000 assumed (engines/bh_curves)',
        process_state='as-drawn, machined', heat_treatment='none', lamination=None,
        resistivity=_LC_RHO, thermal=dict(k_in_plane=_LC_K, k_through=_LC_K, cp=dict(status='missing')),
        loss_fit=dict(status='missing', note='no open loss fit for solid low-carbon steel: eddy from resistivity '
                                             'only, hysteresis unknown'),
        availability='local-stock', provenance=['task 2026-12-15 recipe; values from axf_thermal / bh_curves']),
    'insulated-iron-wire-bundle': dict(
        title='plunger as a bundle of insulated low-carbon (annealed binding) wires along the axis',
        stock='annealed low-carbon binding wire, oxide / varnish coated', bh='frohlich-iron', mu_ri=1000.0,
        bh_status='model', bh_source='Frohlich MODEL curve (as the solid bar); annealing NOT credited',
        process_state='drawn wire, annealed', heat_treatment='supplier anneal (binding wire), not verified',
        lamination=dict(gauge_mm=1.0, planes_contain=['axial'], coating='varnish dip', stack_factor=0.78,
                        stack_basis='KNOB: round wires pack to <= 0.907 (hexagonal); 0.78 for a hand-bundled, '
                                    'varnished bundle - to be measured by mass / volume'),
        resistivity=_LC_RHO, thermal=dict(k_in_plane=_LC_K, k_through=dict(status='missing',
                                                                           note='across the varnish: unknown')),
        loss_fit=dict(status='missing'), availability='local-stock',
        provenance=['task 2026-12-15: the feasible insulated plunger (flux axial, along the wires)']),
    'insulated-washer-stack': dict(
        title='end plate as a stack of insulated low-carbon washers (sheet planes normal to the axis)',
        stock='low-carbon steel sheet 1.0 mm, punched washers', bh='frohlich-iron', mu_ri=1000.0,
        bh_status='model', bh_source='Frohlich MODEL curve', process_state='punched, deburred',
        heat_treatment='none', lamination=dict(gauge_mm=1.0, planes_contain=['radial', 'circumferential'],
                                               coating='varnish', stack_factor=0.92,
                                               stack_basis='KNOB: 1.0 mm sheet + ~0.04 mm varnish each, pressed'),
        resistivity=_LC_RHO, thermal=dict(k_in_plane=_LC_K, k_through=dict(status='missing')),
        loss_fit=dict(status='missing'), availability='local-make',
        provenance=['task 2026-12-15: plates carry RADIAL flux: radial lies in the washer plane']),
    'insulated-strip-wound-tube': dict(
        title='return tube spiral-wound from insulated low-carbon strip (axial + circumferential in the strip)',
        stock='low-carbon strip 0.5 mm x tube length', bh='frohlich-iron', mu_ri=1000.0, bh_status='model',
        bh_source='Frohlich MODEL curve', process_state='rolled on a mandrel, varnished, clamped',
        heat_treatment='none', lamination=dict(gauge_mm=0.5, planes_contain=['axial', 'circumferential'],
                                               coating='varnish', stack_factor=0.88,
                                               stack_basis='KNOB: hand-rolled 0.5 mm strip, unmeasured'),
        resistivity=_LC_RHO, thermal=dict(k_in_plane=_LC_K, k_through=dict(status='missing')),
        loss_fit=dict(status='missing'), availability='local-make',
        provenance=['task 2026-12-15: the tube carries AXIAL flux: axial lies in the strip']),
    'mild-sheet-0.5-radial-normal': dict(
        title='low-carbon sheet 0.5 mm, sheet normal radial (the axf SRM stack)',
        stock='low-carbon sheet 0.5 mm', bh='frohlich-iron', mu_ri=1000.0, bh_status='model',
        bh_source='Frohlich MODEL curve, mu_ri 1000 assumed', process_state='sheared strips, varnished',
        heat_treatment='none', lamination=dict(gauge_mm=0.5, planes_contain=['axial', 'circumferential'],
                                               coating='varnish', stack_factor=0.90,
                                               stack_basis='KNOB as axf-srm-6s4r-lam05-mild'),
        resistivity=_LC_RHO, thermal=dict(k_in_plane=_LC_K, k_through=dict(status='missing')),
        loss_fit=dict(status='missing'), availability='local-make',
        provenance=['seeded design axf-srm-6s4r-lam05-mild']),
    'm400-50a-0.5-radial-normal': dict(
        title='non-oriented electrical steel M400-50A 0.5 mm, sheet normal radial',
        stock='M400-50A (EN 10106 grade)', bh='M400-50A', mu_ri=None, bh_status='cited',
        bh_source='pyleecan M400-50A.json (Apache-2.0)', process_state='laser / sheared, as supplied',
        heat_treatment='none (stress relief anneal not credited)',
        lamination=dict(gauge_mm=0.5, planes_contain=['axial', 'circumferential'], coating='supplier C-5 class',
                        stack_factor=0.95, stack_basis='KNOB: hand-stacked, unmeasured'),
        resistivity=dict(status='cited', source='engines/bh_curves M400-50A'),
        thermal=dict(k_in_plane=dict(value_w_mk=21.0, status='proxy', source='NREL non-oriented electrical steel '
                                                                             '(grade not stated)'),
                     k_through=dict(status='missing')),
        loss_fit=dict(status='cited', domain=dict(f_max_hz=400.0, b_max_t=1.5),
                      source='engines/steel_losses hysteresis_domain'),
        availability='commercial-order', provenance=['seeded design axf-srm-6s4r-lam05-m400']),
    'unobtainable-amorphous': dict(
        title='amorphous ribbon core (no source we can reach): kept as a row, never a local candidate',
        stock='Fe-based amorphous ribbon', bh=None, bh_status='missing', bh_source='none',
        process_state='as cast ribbon', heat_treatment='field anneal (required, not available)',
        lamination=dict(gauge_mm=0.025, planes_contain=['axial', 'circumferential'], coating='none',
                        stack_factor=0.8, stack_basis='none'),
        resistivity=dict(status='missing'), thermal=dict(k_in_plane=dict(status='missing')),
        loss_fit=dict(status='missing'), availability='unavailable', provenance=['example of an unavailable stock']),
}

#: non-magnetic recipes kept separate (never folded into the steel)
SUPPORT_RECIPES = {
    'enamel-grade-1': dict(part_role='winding-insulation', title='polyurethane / polyester enamel, grade 1',
                           limit_c=dict(value=155.0, status='cited', source='IEC 60085 class F (as solenoid case)'),
                           availability='commercial-order'),
    'pla-former': dict(part_role='former', title='PLA printed former (Voron 0.2)',
                       limit_c=dict(value=50.0, status='cited',
                                    source='PLA glass transition 60-65 C less 10 K (axf-2 basis)'),
                       k=dict(value_w_mk=0.182, status='cited', source='axf_thermal pla'),
                       availability='local-make'),
    'epoxy-potting': dict(part_role='potting', title='epoxy potting (832C class)',
                          k=dict(value_w_mk=0.3, status='cited', source='axf_thermal epoxy'),
                          availability='commercial-order'),
    'still-air-case': dict(part_role='cooling', title='natural convection, h 10 W/m2K (stated, not measured)',
                           h=dict(value=10.0, status='model'), availability='local-stock'),
}


def recipe(name):
    r = RECIPES.get(name)
    return copy.deepcopy(dict(r, name=name)) if r else None


def qualify(rec):
    """-> dict(status: qualified | screening | not-local, why: [...])"""
    why = []
    if rec.get('availability') == 'unavailable':
        return dict(status='not-local', why=['availability unavailable: not a locally reproducible candidate'])
    if rec.get('bh_status') not in STATUS_OK:
        why.append('B-H %s (%s)' % (rec.get('bh_status'), rec.get('bh_source')))
    lam = rec.get('lamination')
    if lam and 'KNOB' in (lam.get('stack_basis') or ''):
        why.append('stack factor %.2f is a knob (unmeasured)' % lam['stack_factor'])
    if (rec.get('resistivity') or {}).get('status') not in STATUS_OK:
        why.append('resistivity %s' % (rec.get('resistivity') or {}).get('status'))
    k = ((rec.get('thermal') or {}).get('k_in_plane') or {}).get('status')
    if k not in STATUS_OK:
        why.append('thermal conductivity %s' % k)
    if (rec.get('loss_fit') or {}).get('status') not in STATUS_OK:
        why.append('loss fit %s' % (rec.get('loss_fit') or {}).get('status'))
    return dict(status='screening' if why else 'qualified', why=why,
                note='a screening recipe supports a LABELLED screening ranking only' if why else '')


def region_law(rec, flux_direction):
    """the solver's region material for this recipe in a part whose flux runs along flux_direction ('axial',
    'radial', 'circumferential'). -> (law dict, None) or (None, refusal)"""
    if not rec.get('bh'):
        return None, 'recipe %s has no B-H curve (missing): no field solve' % rec.get('name')
    law = dict(bh=rec['bh'])
    if rec.get('mu_ri'):
        law['mu_ri'] = float(rec['mu_ri'])
    lam = rec.get('lamination')
    if lam:
        if flux_direction not in lam['planes_contain']:
            return None, ('recipe %s: %s flux would cross the insulation (sheets / wires contain %s): orient the '
                          'stack along the flux, do not copy another part\'s stacking direction'
                          % (rec.get('name'), flux_direction, lam['planes_contain']))
        from materialsScience.engines.bh_curves import CURVES, stacked_curve
        if (CURVES.get(rec['bh']) or {}).get('kind') == 'table':
            law = dict(bh=stacked_curve(rec['bh'], lam['stack_factor'], 'along', source=lam['stack_basis']))
        else:
            law['stack'] = float(lam['stack_factor'])
    law['mu_r'] = 1000.0               # linear-solver placeholder (the saturating solver uses bh); never reported
    return law, None
