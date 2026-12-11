"""Fixed-geometry material screening on the saved three-spool design.
Uses existing thermal network and nonlinear axisymmetric solver; no candidate properties invented.
"""
import copy
import hashlib
import json
from pathlib import Path


def compare(plan, field=True):
    from materialsScience import solenoid_geometry as sg, solenoid_multispool as msp
    from materialsScience.solenoid_viability import force_over_stroke, ALPHA_CU
    c=plan['build']['compose'];spec=sg.case_spec(c['gen'])
    ambient=spec['thermal']['T_amb_K'];drive=spec['drive'];voltage=drive['value'];duty=drive['on_s']/drive['period_s'];r20=c['R_ohm_20C']
    rows=[]
    for fill in [None,'epoxy-832c']:
        net=msp.thermal_network(c,spec['thermal'],gap_fill=fill)
        st=net.steady(lambda tw:duty*voltage**2/(r20*(1+ALPHA_CU*(tw-293.15))),ambient)
        if st is None:raise ValueError('No steady thermal result')
        current=voltage/(r20*(1+ALPHA_CU*(st['T_w']-293.15)))
        for core in ['low-carbon-steel','electrical-steel']:
            row=dict(id=core+':'+(fill or 'air'),core=core,case_gap_fill=fill or 'air',hotspot_C=st['T_hot']-273.15,
                     hot_current_A=current,average_copper_power_W=duty*voltage*current,force_min_N=None,
                     force_samples=[],status='screening only',qualification='unknown',
                     material_basis=next(x['source'] for x in spec['cores'] if x['name']==core))
            if field:
                result=force_over_stroke(spec,core,current,coils=c['coils'])
                if result['ok']:
                    row['force_samples']=result['points'];row['force_min_N']=min(x['force_N'] for x in result['points'])
                else:row['status']='solver refused';row['error']=result['error']
            rows.append(row)
    return dict(schema='polari.solenoid-material-comparison.v1',source_plan=plan['name'],
        source_sha256=hashlib.sha256(json.dumps(plan,sort_keys=True).encode()).hexdigest(),
        operating_point=dict(voltage_V=voltage,duty=duty,period_s=drive['period_s'],ambient_C=ambient-273.15,
                             stroke_mm=1000*c['design']['stroke_m'],series_resistance_20C_ohm=r20),
        comparisons=rows,certified=False,
        limitations=['Saved closed-hole geometry, not the unintegrated open-groove revision',
          'Fixed winding, geometry and inter-shell thermal layers; only winding-to-case gap fill varies',
          'Thermal network steady state, nonlinear static force at 0/50/100% stroke',
          'Not a transient pull-in or week-long lifetime result; static hot current neglects L/R current rise',
          'Low-carbon steel B-H curve is an assumed comparator, not measured scrap',
          'Electrical steel uses M400-50A B-H; solid geometry here is not a validated lamination assembly',
          'No mount load path, housing buckling, enamel abrasion or printed support creep qualification',
          'Epoxy thermal benefit does not establish adhesion, cure compatibility or local manufacturing'],
        blocked_candidates=[dict(material=m,reason=r) for m,r in [
          ('aluminosilicate-ceramic','Need exact fired recipe, shrinkage, strength, dielectric and thermal data plus manufacturable geometry'),
          ('geopolymer-silica-insulation','Need humidity-dependent dielectric/creep and thermal properties'),
          ('iron-mineral-composites','Need own-formulation B-H curve, conductivity and mechanical properties'),
          ('soft-ferrite-ceramic','Need exact grade B-H(T), losses and impact-qualified plunger design'),
          ('aluminium-winding','Requires conductor-grade properties, insulation, terminations and coil-pack redesign; copper engine constants cannot be reused')]])


def saved_comparison(manager=None, **_):
    path=Path(__file__).parent/'data'/'solenoid_material_comparison.json'
    if not path.exists():
        thermal=path.with_name('solenoid_thermal_alternatives.json')
        return {'ok':True,'comparisons':[],'blocked_candidates':[],
                'thermal_alternatives':json.loads(thermal.read_text()) if thermal.exists() else [],
                'limitations':['Nonlinear field comparison is still running; thermal rows are conductivity-only sensitivity.']}
    result=json.loads(path.read_text())
    thermal=path.with_name('solenoid_thermal_alternatives.json')
    result['thermal_alternatives']=json.loads(thermal.read_text()) if thermal.exists() else []
    cooler=path.with_name('solenoid_cooler_candidate.json')
    result['cooler_candidate']=[]
    if cooler.exists():
        row=json.loads(cooler.read_text())
        if row['source_sha256']==result['source_sha256']:
            result['cooler_candidate']=[{**row,**row['thermal']}]
        else:
            result['limitations'].append('Cooler candidate omitted: source plan differs from comparison')
    return {'ok':True,**result}

def thermal_alternatives(plan, target_C=40.0):
    """Conductivity-only sensitivity at unchanged geometry. Target is a screening knob, not a service rating."""
    from materialsScience import solenoid_geometry as sg, solenoid_multispool as msp
    from materialsScience.standard_materials_seed import SEED_STANDARD_SCALE_DEFINITIONS
    from materialsScience.solenoid_viability import ALPHA_CU
    c=plan['build']['compose'];spec=sg.case_spec(c['gen']);r=c['R_ohm_20C'];v=spec['drive']['value']
    ambient=spec['thermal']['T_amb_K'];base_duty=spec['drive']['on_s']/spec['drive']['period_s']
    if not ambient-273.15 < target_C < 100:raise ValueError('screening target must exceed ambient and be below 100 C')
    alumina=next(x for x in SEED_STANDARD_SCALE_DEFINITIONS if x['name']=='alumina-ceramic@L0')
    k_al=json.loads(alumina['parameters_json'])['thermalConductivity_WmK']
    geopolymer=next(x for x in SEED_STANDARD_SCALE_DEFINITIONS if x['name']=='geopolymer@L0')
    k_geo=json.loads(geopolymer['parameters_json'])['thermalConductivity_WmK']
    k_ep,ep_source=msp.cited_k('epoxy-832c')
    variants=[('current-air',None,False,None),('case-potting',None,False,'epoxy-832c'),
              ('all-gap-potting',None,True,'epoxy-832c'),
              ('geopolymer-shells-low-k',k_geo[0],True,'epoxy-832c'),
              ('geopolymer-shells-high-k',k_geo[1],True,'epoxy-832c'),
              ('dense-alumina-shells',k_al,True,'epoxy-832c')]
    results=[]
    for name,k_shell,fill_internal,case_fill in variants:
        cc=copy.deepcopy(c)
        for layer in cc['thermalLayers']:
            if fill_internal and layer['role'].startswith('gap '):layer['k_W_mK']=k_ep
            if k_shell is not None and layer['role'].startswith('shell '):layer['k_W_mK']=k_shell
        net=msp.thermal_network(cc,spec['thermal'],gap_fill=case_fill)
        def steady(duty):
            return net.steady(lambda tw:duty*v*v/(r*(1+ALPHA_CU*(tw-293.15))),ambient)
        original=steady(base_duty);lo=0.;hi=1.
        for _ in range(32):
            mid=(lo+hi)/2;st=steady(mid)
            if st is None or st['T_hot']-273.15>target_C:hi=mid
            else:lo=mid
        selected=steady(lo)
        results.append(dict(id=name,hotspot_at_original_duty_C=original['T_hot']-273.15,
          screening_target_C=target_C,duty_at_target=lo,hot_current_at_target_A=v/(r*(1+ALPHA_CU*(selected['T_w']-293.15))),
          average_power_at_target_W=selected['P_W'],shell_conductivity_W_mK=k_shell,
          shell_property_basis=(geopolymer['notes'] if name.startswith('geopolymer') else alumina['notes']) if k_shell else 'unchanged PLA shell thermal layers',
          gap_property_basis=ep_source if fill_internal or case_fill else 'unchanged air',
          qualification='unknown: conductivity sensitivity only; no ceramic manufacturing or lifetime proof'))
    return results


def cooler_candidate(plan):
    """Static force potential at a conservative geopolymer conductivity bound.
    The short pulse still requires an electrical/mechanical transient solve.
    """
    from materialsScience import solenoid_geometry as sg
    from materialsScience.solenoid_viability import force_over_stroke
    thermal=next(r for r in thermal_alternatives(plan) if r['id']=='geopolymer-shells-low-k')
    c=plan['build']['compose'];spec=sg.case_spec(c['gen'])
    force=force_over_stroke(spec,'electrical-steel',thermal['hot_current_at_target_A'],coils=c['coils'])
    return dict(schema='polari.solenoid-cooler-candidate.v1',source_plan=plan['name'],
        source_sha256=hashlib.sha256(json.dumps(plan,sort_keys=True).encode()).hexdigest(),
        id='electrical-steel-geopolymer-potted',core='electrical-steel',thermal=thermal,
        pulse_ms=1000*spec['drive']['period_s']*thermal['duty_at_target'],
        force_samples=force.get('points',[]),
        static_force_min_N=min(p['force_N'] for p in force['points']) if force.get('ok') else None,
        solver_ok=force['ok'],solver_error=force.get('error'),qualification='unknown',
        limitations=['Static force at thermal-model current; not force achieved in the proposed pulse',
          'Duty selected for a 40 C steady hotspot screening target, not a certified service limit',
          'Geopolymer conductivity is a literature bound, not a tested recipe',
          'All gaps modeled filled with epoxy; epoxy localizability is unresolved',
          'Electrical steel grade and processing, dielectric/moisture behavior, tolerances and creep need qualification',
          'Saved closed-hole geometry; no open-groove assembly qualification'])


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('plan');p.add_argument('output');p.add_argument('--thermal-only',action='store_true');a=p.parse_args()
    result=compare(json.loads(Path(a.plan).read_text()),not a.thermal_only)
    Path(a.output).with_name('solenoid_thermal_alternatives.json').write_text(json.dumps(thermal_alternatives(json.loads(Path(a.plan).read_text())),indent=2,allow_nan=False)+'\n')
    Path(a.output).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    for r in result['comparisons']:print(r['id'],r['hotspot_C'],r['force_min_N'],flush=True)
