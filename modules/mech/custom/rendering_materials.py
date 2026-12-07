"""Resolve rendering links without manufacturing FEM inputs from shader values."""
import math

STRUCTURAL_PROPERTIES=('density_kg_m3','youngs_modulus_gpa','poisson_ratio')

def validate_rendering_links(config, catalog):
    if set(config['assignments']) != set(config['physical_assignments']):
        raise ValueError('physical and rendering assignment coverage differs')
    for key,render in config['materials'].items():
        ref=render.get('material_option_ref')
        if ref and ref not in catalog:raise ValueError('unknown Polari material '+ref)
        finish=render.get('finish_material_ref')
        if finish and finish not in catalog:raise ValueError('unknown finish material '+finish)
        if render['color_origin'] not in ('intrinsic','bulk-formulation','surface-coating','visual-preview'):
            raise ValueError('unknown color origin '+key)
    for ref,assignment in config['assignments'].items():
        render=config['materials'][assignment['appearance_ref']]
        physical=config['physical_assignments'][ref]
        if physical.get('material_option_ref') != render.get('material_option_ref'):
            raise ValueError('physical/render material mismatch '+ref)
        if physical.get('formulation_ref') != render.get('formulation_ref'):
            raise ValueError('physical/render formulation mismatch '+ref)
    return True

def physics_material_input(assignment, catalog):
    """Inspect structural inputs; never declare an FEM model validated.

    Caller must also validate loads, constitutive law, temperature, manufacturing
    state and geometry. Existing material priors remain priors. A changed colored
    formulation cannot silently inherit neat-resin properties as qualified data.
    """
    ref=assignment.get('material_option_ref');row=catalog.get(ref)
    blockers=[]
    if row is None: return {'material_option_ref':ref,'properties':{},'blockers':['physical material unresolved'],'ready':False}
    properties=row['properties']
    if assignment.get('status')!='confirmed':blockers.append('part material selection unconfirmed')
    for key in STRUCTURAL_PROPERTIES:
        prop=properties.get(key,{});value=prop.get('value')
        valid=isinstance(value,(float,int)) and not isinstance(value,bool) and math.isfinite(value)
        valid=valid and (-1<value<.5 if key=='poisson_ratio' else value>0)
        if not valid:blockers.append('missing or invalid '+key)
        elif prop.get('provenance') not in ('measured','vendor'):
            blockers.append('unqualified prior '+key)
    if assignment.get('bulk_color_or_filler') and (not assignment.get('formulation_ref') or not assignment.get('formulation_properties_qualified')):
        blockers.append('colored/composite formulation properties unqualified')
    if assignment.get('manufacturing_process')=='FDM' and not assignment.get('process_properties_qualified'):
        blockers.append('print orientation, process and anisotropy unqualified')
    return {'material_option_ref':ref,'properties':properties,'blockers':blockers,'ready':not blockers,
            'scope':'material-input screening only; not FEM or physical assembly validation'}

def rendering_rows(config):
    """Adapt the assembly document to RenderingMaterial constructor records."""
    import json
    for name,spec in config['materials'].items():
        surface={k:spec[k] for k in ('base_color_srgb','metallic','roughness','transmission','ior')}
        yield {'name':name,'material_option_ref':spec.get('material_option_ref') or '',
               'formulation_ref':spec.get('formulation_ref') or '',
               'finish_material_ref':spec.get('finish_material_ref') or '',
               'color_origin':spec['color_origin'],
               'optical_properties_json':json.dumps({'provenance':spec['optical_provenance']}),
               'blender_surface_json':json.dumps(surface),
               'provenance_id':config['source_bindings_sha256'],'qualification':spec['qualification']}
