"""
@module robot_mounts.custom.mount_control

From the mount rows to the controller: the joints that share ONE drive unit through a selector
(RoboticSwitchedJointMount rows naming one drive_unit_instance) become a controlspace SharedUnit on a gateway, so
that what the rows say is shared is what the gateway enforces (one joint engaged, the others locked and refusing
commands; controlspace.custom.control_shared).

A mount says which loop is its joint's by its `binding_ref` (a ControlBinding row). Nothing is guessed: a mount with
no binding, a binding the gateway does not carry, a joint with no lock (lock_kind none: it cannot be left), a
selector not given, a settle tolerance not stated, are refused before anything is held.

The selector (anything with act / report, see control_shared) speaks in LOOP names; `outputs` in the answer says
which place on the selector each loop's joint has in the rows. A loop of a joint measures the unit's OUTPUT SHAFT, so
a settle tolerance stated at the axis (rad) is `ratio` times that at the loop.

Stated limit: the gateway still wants one bus node per loop. A real shared unit is ONE node behind several joints;
that (one link serving the engaged joint, each joint's angle kept while it is locked) is not built yet.
"""
from robot_mounts.custom import mount_map as MM


def shared_groups(manager, arm_ref):
    """{unit instance: [mounts]} of one arm, each group checked and shared by two joints or more."""
    names = sorted(MM._g(r, 'name') for r in MM._rows(manager, 'RoboticJointMount') if MM._g(r, 'arm_ref') == arm_ref and arm_ref)
    if not names:
        raise ValueError("no RoboticJointMount states arm_ref '%s'" % arm_ref)
    groups = MM.shared_units([MM.read(manager, n) for n in names])
    for inst, ms in groups.items():
        if len(ms) < 2:
            raise ValueError("drive unit '%s' is behind a selector with one joint on it: nothing is shared" % inst)
    return groups


def share_on_gateway(manager, gateway, arm_ref, selectors, settle_rad, settle_periods, confirm_periods):
    """Every shared drive unit of arm `arm_ref` put on `gateway` as a SharedUnit named by its drive_unit_instance.

    selectors        {unit instance: the selector of that unit}
    settle_rad       {axis: how close, at the AXIS, a joint must rest at its setpoint before the unit may leave it}
    settle_periods, confirm_periods   whole numbers of gateway periods (control_shared), stated

    -> {unit instance: dict(unit (the SharedUnit), loops {axis: loop}, outputs {loop: place on the selector},
                            ratio {loop: shaft turns per axis turn}, hazards [words], unknown [words])}"""
    from controlspace.custom import control_gateway as GW
    from controlspace.custom import control_shared as SH
    groups = shared_groups(manager, arm_ref)
    if not groups:
        raise ValueError("arm '%s' has no drive unit shared through a selector" % arm_ref)
    by_loop = {ln.state['name']: (dev, ln) for dev, ln in gateway.links.items()}
    todo = []
    for inst, ms in sorted(groups.items()):
        if inst in gateway.shared:
            raise ValueError("the gateway already has a shared unit named '%s'" % inst)
        if inst not in (selectors or {}):
            raise ValueError("no selector is given for drive unit '%s'" % inst)
        links, loops, outputs, ratio, settle, hazards, unknown = {}, {}, {}, {}, {}, [], []
        for m in ms:
            t = MM.transmission(m)
            sw = t['switched']
            if sw['lock'] == 'none':
                raise ValueError("axis '%s' (mount '%s') has no lock: a joint that nothing holds cannot be left by its "
                                 "drive unit, so it cannot share one" % (m['axis'], m['name']))
            if not m['binding']:
                raise ValueError("mount '%s' names no binding_ref: which loop is axis '%s' is not known" % (m['name'], m['axis']))
            b = GW.read_binding(manager, m['binding'])
            have = by_loop.get(b['loop_name'])
            if have is None or have[0] != b['device_id']:
                raise ValueError("mount '%s': the loop '%s' of binding '%s' (device %d) is not on this gateway"
                                 % (m['name'], b['loop_name'], m['binding'], b['device_id']))
            if b['loop_name'] in links:
                raise ValueError("two mounts of drive unit '%s' name the loop '%s'" % (inst, b['loop_name']))
            if m['axis'] not in (settle_rad or {}):
                raise ValueError("settle_rad is not stated for axis '%s'" % m['axis'])
            loop = b['loop_name']
            links[loop], loops[m['axis']], outputs[loop], ratio[loop] = have[1], loop, sw['output'], t['ratio']
            settle[loop] = MM._pos("settle_rad of axis '%s'" % m['axis'], settle_rad[m['axis']]) * t['ratio']
            hazards += sw['hazards']
            unknown += t['unknown']
        todo.append((inst, links, settle, dict(loops=loops, outputs=outputs, ratio=ratio, hazards=sorted(set(hazards)),
                                               unknown=sorted(set(unknown)))))
    taken = {id(ln) for su in gateway.shared.values() for ln in su.links.values()}
    seen = set()
    for inst, links, _s, _f in todo:
        ids = {id(ln) for ln in links.values()}
        if ids & taken or ids & seen:
            raise ValueError("a loop of drive unit '%s' is already behind another shared unit" % inst)
        seen |= ids
    SH._count('settle_periods', settle_periods)
    SH._count('confirm_periods', confirm_periods)
    out = {}
    for inst, links, settle, facts in todo:            # everything is checked: only now is any loop held
        unit = SH.SharedUnit(inst, links, selectors[inst], settle, settle_periods, confirm_periods)
        gateway.share(unit)
        out[inst] = dict(facts, unit=unit)
    return out
