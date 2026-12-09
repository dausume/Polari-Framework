"""
@module mech.custom.mech_gantry

arc mgt engine: check a MechGantryDefinition. Per axis it resolves the mechanical guide and mechanical drive kinds,
the catalogue part families and size keys, and derives the travel per motor revolution:
  belt-linear   pulley teeth x belt pitch (GT2 pitch 2 mm from the belt-gt2 family)
  lead / ball screw   the lead from the screw family's dimension table
Rules:
  - a speed reducer (planetary, cycloidal ...) is not a linear drive: refused as an axis drive (pair it with one)
  - coupled-belt layouts (CoreXY, H-bot) allow only belt drives on X and Y
  - a drive of 'none' makes the axis mech-guide-only (stated, not an error)
  - travel + carriage length must fit the guide family's length rule
  - a guide kind's stated gaps (e.g. no V-wheel family) are carried as gaps
"""
import json

from mech.mech_physics_equations_seed import mech_eq


def _rows(manager, cls):
    return list(getattr(manager, 'objectTables', {}).get(cls, {}).values())


def _named(manager, cls, name):
    return next((r for r in _rows(manager, cls) if getattr(r, 'name', '') == name), None)


def _j(row, field, default):
    try:
        return json.loads(getattr(row, field, '') or json.dumps(default))
    except (TypeError, ValueError):
        return default


def _dims(manager, family, size_key):
    fam = _named(manager, 'MechPartFamily', family)
    if fam is None:
        return None, 'no MechPartFamily %r' % family
    table = _j(fam, 'dimension_table_json', {})
    if size_key not in table:
        return None, '%s has no size %r (has %s)' % (family, size_key, sorted(table))
    return table[size_key], ''


def _check_axis(manager, ax, layout):
    errors, gaps, notes, out = [], [], [], {'axis': ax.get('axis')}
    guide = _named(manager, 'MechLinearGuideKind', ax.get('guide_ref', ''))
    drive = _named(manager, 'MechDriveKind', ax.get('drive_ref', ''))
    if guide is None:
        errors.append('unknown mechanical guide %r' % ax.get('guide_ref'))
    if drive is None:
        errors.append('unknown mechanical drive %r' % ax.get('drive_ref'))
    if errors:
        return out, errors, gaps, notes
    out.update(mech_guide=guide.name, mech_drive=drive.name, mech_drive_function=drive.mech_function)
    gaps += _j(guide, 'gaps_json', [])
    # guide part
    gfam = ax.get('guide_family', '')
    allowed_g = _j(guide, 'part_family_refs_json', [])
    if gfam:
        if allowed_g and gfam not in allowed_g:
            errors.append('guide family %s is not a %s family (%s)' % (gfam, guide.name, allowed_g))
        size_ok_key = ax.get('guide_size_key', '')
        if gfam == 'rod':
            d, err = _dims(manager, 'rod', size_ok_key)
        else:
            d, err = _dims(manager, gfam, size_ok_key)
        if err:
            errors.append('guide: ' + err)
        else:
            out['guide_dims'] = d
            fam = _named(manager, 'MechPartFamily', gfam)
            rule = _j(fam, 'length_rule_json', {})
            carriage = float(d.get('carriage_L', 0) or 0)
            need = float(ax.get('travel_mm', 0)) + carriage
            if rule.get('max') and need > float(rule['max']):
                errors.append('travel %s + carriage %s = %s mm exceeds the %s length limit %s mm' % (
                    ax.get('travel_mm'), carriage, need, gfam, rule['max']))
            out['guide_length_needed_mm'] = need
    elif guide.name != 'mech-guide:plain-slide':
        gaps.append('no guide part family chosen for axis %s' % ax.get('axis'))
    # drive
    fn = drive.mech_function
    if fn == 'mech-speed-reduction':
        errors.append('%s is a mechanical speed reducer, not a linear drive: drive the axis with a rotary-to-linear '
                      'mechanical drive (belt, lead screw, ball screw, rack and pinion) and put the reducer before '
                      'it' % drive.name)
    elif fn == 'mech-none':
        notes.append('axis %s is mech-guide-only (no mechanical drive): moved by hand or by something else'
                     % ax.get('axis'))
        if int(ax.get('motor_count', 0) or 0):
            errors.append('a mech-guide-only axis cannot have motors')
    elif fn == 'mech-direct-linear':
        notes.append('linear motor: no mechanical transmission')
    else:
        dfam, dkey = ax.get('drive_family', ''), ax.get('drive_size_key', '')
        allowed_d = _j(drive, 'part_family_refs_json', [])
        if allowed_d and dfam not in allowed_d:
            errors.append('drive family %r is not a %s family (%s)' % (dfam, drive.name, allowed_d))
        d, err = _dims(manager, dfam, dkey) if dfam else (None, 'no drive part family chosen')
        if err:
            (errors if dfam else gaps).append('drive: ' + err)
        elif drive.name == 'mech-drive:belt-linear':
            belt, err2 = _dims(manager, 'belt-gt2', '6')
            pitch = belt['pitch'] if belt else None
            if pitch is None:
                gaps.append('belt pitch: ' + err2)
            else:
                out['mech_travel_per_motor_rev_mm'] = mech_eq('eq-mech-pulley-travel-per-rev', manager,
                                                              z=d['teeth'], p=pitch)
                out['travel_basis'] = 'derived (eq-mech-pulley-travel-per-rev): %d teeth x %s mm pitch' % (
                    d['teeth'], pitch)
        elif drive.name in ('mech-drive:lead-screw', 'mech-drive:ball-screw'):
            out['mech_travel_per_motor_rev_mm'] = d['lead']
            out['travel_basis'] = 'the screw lead (%s)' % dkey
            out['drive_dims'] = d
        elif drive.name == 'mech-drive:rack-pinion':
            gaps.append('rack and pinion: no catalogue rack/pinion family yet (gears module types only)')
    # layout coupling
    allowed = _j(layout, 'allowed_xy_drives_json', [])
    if ax.get('axis') in ('x', 'y') and allowed and drive.name not in allowed:
        errors.append('%s allows only %s on X / Y, not %s' % (layout.name, allowed, drive.name))
    if ax.get('axis') == 'y' and layout.name == 'mech-layout:bridge-dual-y' and int(ax.get('motor_count', 0)) < 2:
        notes.append('bridge Y with one motor needs a cross shaft to keep both sides together')
    out['guide_count'] = ax.get('guide_count')
    out['motor_count'] = ax.get('motor_count')
    out['travel_mm'] = ax.get('travel_mm')
    return out, errors, gaps, notes


def gantry_check(manager, gantry=''):
    """Check one MechGantryDefinition (layout x per-axis mechanical guide x mechanical drive)."""
    g = _named(manager, 'MechGantryDefinition', gantry)
    if g is None:
        return {'ok': False, 'error': 'no MechGantryDefinition %r (known: %s)' % (
            gantry, sorted(r.name for r in _rows(manager, 'MechGantryDefinition')))}
    layout = _named(manager, 'MechGantryLayoutKind', g.layout_ref)
    if layout is None:
        return {'ok': False, 'error': 'unknown mechanical gantry layout %r' % g.layout_ref}
    axes, errors, gaps, notes = [], [], [], []
    for ax in _j(g, 'axes_json', []):
        a, e, gp, n = _check_axis(manager, ax, layout)
        axes.append(a)
        errors += ['%s: %s' % (ax.get('axis'), x) for x in e]
        gaps += ['%s: %s' % (ax.get('axis'), x) for x in gp]
        notes += n
    motors = sum(int(a.get('motor_count') or 0) for a in axes)
    if layout.mech_coupling == 'mech-coupled-belt':
        xy = [a for a in axes if a['axis'] in ('x', 'y')]
        motors_xy = sum(int(a.get('motor_count') or 0) for a in xy)
        if motors_xy != layout.xy_motor_count:
            errors.append('%s drives X and Y with %d motors together; the axes list %d' % (
                layout.name, layout.xy_motor_count, motors_xy))
        notes.append('coupled belts: each motor moves both X and Y; per-axis travel per rev is the belt travel')
    verdict = 'refused' if errors else ('consistent with gaps' if gaps else 'consistent')
    return {'ok': True, 'gantry': g.name, 'display_name': g.display_name, 'mech_layout': layout.name,
            'verdict': verdict, 'motor_total': motors, 'axes': axes, 'errors': errors, 'gaps': gaps, 'notes': notes,
            'scope': 'kinematic / catalogue consistency only: no stiffness, load, speed or accuracy check yet'}


def all_gantries(manager):
    return {'ok': True, 'gantries': [gantry_check(manager, r.name) for r in _rows(manager, 'MechGantryDefinition')]}
