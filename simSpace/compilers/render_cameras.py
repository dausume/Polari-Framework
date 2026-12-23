"""
@module simSpace.compilers.render_cameras

mj-12 (Dustin 2026-12-22: "either single-camera selected per time step or choosing/swapping cameras while stepping"):
the camera sets a snapshot carries, so the 3D viewer can show a run through the SAME cameras an offline render uses.

A camera set is one RenderSession bound to the run (mech render rows, read by class name; this module imports no
mech code):
  - a session whose simulation_ref is the run, or
  - a session whose model_ref is the model the run's rows came from (their model_ref field),
with its enabled RenderCamera rows (session_ref) and its camera_schedule_json ([{t0_s, t1_s, camera}], half-open
ranges, the last one holding its own end: the rule mech.custom.animation.multibody_job applies to the offline job).

Camera poses are in the world frame of the rows (metres). They are turned into the view frame with the same rule as
the scene's bindings (compile_3d._to_view_frame): when every 3D binding of the emitted classes names one frame, it is
used; when they disagree, the cameras are not converted and a warning says so.

Lens: the offline render (blender_job) fits a 36 mm sensor HORIZONTALLY (animation.director.SENSOR_MM), so the
horizontal field of view is 2 atan(18 / lens_mm); the viewer derives its vertical angle from its own aspect, which
keeps the horizontal framing the render's.
"""
import json
import math
from typing import Dict, List, Optional

#: The offline render's sensor width and fit (mech.custom.animation.director.SENSOR_MM, blender_job: sensor_fit
#: 'HORIZONTAL'). Mirrored here so simSpace imports no mech code; a selftest checks the two agree.
SENSOR_MM = 36.0


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def hfov_deg(lens_mm: float, sensor_mm: float = SENSOR_MM) -> float:
    return math.degrees(2.0 * math.atan(sensor_mm / 2.0 / float(lens_mm)))


def _frames_of(manager, class_names, iter_bindings, parse_json_safe) -> List[Optional[str]]:
    frames = set()
    for b in iter_bindings(manager, '3d'):
        if getattr(b, 'class_name', '') in class_names:
            cfg = parse_json_safe(getattr(b, 'binding_json', '') or '{}', {}) or {}
            frames.add(cfg.get('frame') or None)
    return sorted(frames, key=lambda f: f or '')


def camera_sets(manager, run: Optional[str], objects: List[Dict], warnings: List[str]) -> List[Dict]:
    """[{session, fps, width, height, frame, sensorMm, cameras: [{name, position, target, up, lensMm, hfovDeg}],
    schedule: [{camera, t0, t1}]}] for the run; [] without a run or a bound session."""
    if not run:
        return []
    from simSpace.compilers.common import iter_bindings, parse_json_safe
    from simSpace.compilers.compile_3d import _to_view_frame
    classes = {((o.get('classRef') or {}).get('className')) for o in objects} - {None}
    models = set()
    for cls in classes:
        for r in _rows(manager, cls):
            if getattr(r, 'simulation_run_ref', None) == run and getattr(r, 'model_ref', ''):
                models.add(r.model_ref)
    sessions = [s for s in _rows(manager, 'RenderSession') if getattr(s, 'enabled', True)
                and (getattr(s, 'simulation_ref', '') == run or (getattr(s, 'model_ref', '') in models))]
    if not sessions:
        return []
    frames = _frames_of(manager, classes, iter_bindings, parse_json_safe)
    frame = frames[0] if len(frames) == 1 else None
    if len(frames) > 1:
        warnings.append('render cameras: the bound classes use different frames (%s); camera poses are left in '
                        'their own frame' % ', '.join(str(f) for f in frames))
    cams_by_session: Dict[str, List] = {}
    for c in _rows(manager, 'RenderCamera'):
        if getattr(c, 'enabled', True):
            cams_by_session.setdefault(getattr(c, 'session_ref', ''), []).append(c)
    out = []
    for s in sorted(sessions, key=lambda r: getattr(r, 'name', '')):
        cams = []
        for c in sorted(cams_by_session.get(s.name, []), key=lambda r: getattr(r, 'name', '')):
            pos, _ = _to_view_frame(frame, [float(c.x_m), float(c.y_m), float(c.z_m)], None)
            tgt, _ = _to_view_frame(frame, [float(c.target_x_m), float(c.target_y_m), float(c.target_z_m)], None)
            up, _ = _to_view_frame(frame, [0.0, 0.0, 1.0] if frame == 'z-up' else [0.0, 1.0, 0.0], None)
            cams.append(dict(name=c.name, position=[round(v, 9) for v in pos], target=[round(v, 9) for v in tgt],
                             up=[round(v, 9) for v in up], lensMm=float(c.lens_mm),
                             hfovDeg=round(hfov_deg(c.lens_mm), 9)))
        try:
            sched = json.loads(getattr(s, 'camera_schedule_json', '') or '[]')
        except ValueError:
            sched, _ = [], warnings.append('render cameras: session %s has malformed camera_schedule_json' % s.name)
        names = {c['name'] for c in cams}
        bad = [e.get('camera') for e in sched if e.get('camera') not in names]
        if bad:
            warnings.append('render cameras: session %s schedules cameras it has no enabled RenderCamera for: %s'
                            % (s.name, ', '.join(map(str, bad))))
        out.append(dict(session=s.name, fps=float(getattr(s, 'fps', 0) or 0), width=int(getattr(s, 'width', 0) or 0),
                        height=int(getattr(s, 'height', 0) or 0), frame=frame, sensorMm=SENSOR_MM, cameras=cams,
                        schedule=[dict(camera=e['camera'], t0=float(e['t0_s']), t1=float(e['t1_s']))
                                  for e in sched if e.get('camera') in names]))
    return out
