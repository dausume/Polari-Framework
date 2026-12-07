"""Opt-in M3x35 button screw engineering study, outside pinned ISO size range.

No canonical seed update, standard certification, manufactured thread extent or
installed quantity. Head underside z0; tip z-35; assumed b18 threads z-17..-35.
"""
import copy
import hashlib
import json
import math
from pathlib import Path
from .. import catalog_import as catalog

TABLE_SHA256='74fe0a67ba1a049c20e4e0bb4b0fcf20563a477c9fdad147368ddcde75782f48'
FAMILY='study-button-m3-long'
VARIANT='study-button-M3x35-b18'
NOTE=('Engineering length exception: pinned ISO7380-1 M3 range6..30 excludes35. '
      'Head/pitch dimensions borrowed from pinned table; b18 partial thread is '
      'an explicit study assumption, not a measured source screw or standard product. '
      'No fit, strength, material, torque or manufacturing certification.')


def candidate_rows(*,source_table_path,existing_rows=None):
    path=Path(source_table_path)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=TABLE_SHA256:raise ValueError('Pinned screw table hash mismatch')
    sections=catalog.parse_fs_csv(str(path));table=catalog._table_by_size(sections['ISO7380-1def'])
    limits=catalog._range_table(sections['ISO7380-1range'])['M3'];row=table['M3']
    if list(limits)!=[6,30] or row['P']!=.5 or row['b']!=18:raise ValueError('Source range/dimension mismatch')
    features=[catalog._feature(VARIANT,'thread','thread','M3x0.5','male',(0,0,-17),(0,0,-1),18,
        {'pitch':.5,'d':3,'thread_length':18,'engagement_available_mm':-1,'L':35},('rz',),basis='knob',notes=NOTE),
        catalog._plane(VARIANT,'head-seat',(0,0,0),(0,0,-1),{'dk':row['dk'],'k':row['k']},notes=NOTE)]
    fam=catalog._family(FAMILY,'M3 long button screw study','fastener','at-screw','',
        ['thread','nominal_length','thread_extent'],'<thread>x<nominal_length>',{'M3':row},
        {'kind':'stepped','series':[35],'per_size':{'M3':[35,35]}},[],
        'fasteners-wb:iso7380def.csv','screw',notes=NOTE)
    for field in ['material_default_ids_json','material_alternative_ids_json','material_legacy_ids_json']:fam[field]='[]'
    dims=dict(row,d=3,L=35)
    variant=catalog._variant(VARIANT,FAMILY,'M3','M3x35 button head engineering study (b18)',
        {'thread':'M3','nominal_length':35,'head_form':'button','drive':'hex socket','thread_extent':'partial','thread_extent_basis':'study assumption'},dims,35,features,notes=NOTE)
    rows={'MechPartFamily':[fam],'MechPartVariant':[variant],'MechFeature':features}
    from mech.mech_catalog_seed import SEED_PART_FAMILIES,SEED_PART_VARIANTS,SEED_FEATURES,SEED_DIMENSION_SOURCES
    seed={'MechPartFamily':SEED_PART_FAMILIES,'MechPartVariant':SEED_PART_VARIANTS,'MechFeature':SEED_FEATURES}
    for cls,items in rows.items():
        occupied={r['name'] for r in seed[cls]+(existing_rows or {}).get(cls,[])}
        if any(r['name'] in occupied for r in items):raise ValueError('Identity collision')
    source=next(r for r in SEED_DIMENSION_SOURCES if r['name']=='fasteners-wb:iso7380def.csv')
    return {'schema':'polari.long-fastener-study.v1','rows':rows,'existing_dependencies':{'DimensionSource':[copy.deepcopy(source)]},
        'table_sha256':TABLE_SHA256,'manual_requirement':{'pages':[70,73,76,79,81,84,85,86],'designation':'M3x35 BHCS','thread_extent_specified':False},
        'qualification':{'pinned_standard_range_contains_length':False,'thread_extent_measured':False,'native_geometry_generated':False,'source_stack_grip_verified':False,'fit_certified':False},
        'unresolved_alternatives':['Fully threaded M3x35 product possible; manual does not choose full versus partial. Source CAD plain shank cannot determine manufactured thread extent.'],
        'installed_instances':[],'quantity_rows':[],'limits':NOTE}


def receiver_interval_check(*,receiver_near_mm,receiver_far_mm,units):
    """Nominal axial interval only, measured from underhead along -Z.

    Passing means within the assumed threaded region, not fit or engagement
    approval. Both near/far must be positive finite and ordered.
    """
    if units!='mm':raise ValueError('Expected explicit mm units')
    values=[receiver_near_mm,receiver_far_mm]
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in values):raise ValueError('Finite numeric interval required')
    near,far=values
    if not 0<=near<far:raise ValueError('Ordered nonnegative receiver interval required')
    overlap=max(0,min(far,35)-max(near,17))
    return {'nominal_threaded_overlap_mm':overlap,'receiver_entirely_in_assumed_thread':near>=17 and far<=35,
            'fit_approved':False,'clearance_unknown':True,'thread_region_from_underhead_mm':[17,35],'basis':'b18 study assumption; no runout/chamfer allowance'}
