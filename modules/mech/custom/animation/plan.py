"""
@module mech.custom.animation.plan

Planner: motion script -> assembly tree of nodes -> segments -> self-contained render JOBS (content addressed).

One node per sub-assembly plus the root ('main'). A node's video holds only itself: title card, roll-call, its own
steps (child sub-assemblies appear as finished pieces carried in as one), summary card. Each of those is a SEGMENT,
rendered by one job (blender_job.py) with identical encoding settings, so segments join without re-encoding.

Job spec 'assembly-render-job/1' (JSON, canonical: sorted keys, no whitespace; job id = sha256 of its bytes):
  blender_min [3, 6]; size [W, H]; view [VW, H] (3-D region, left); fps; n_frames; up
  render  {engine 'BLENDER_WORKBENCH', aa, outline, outline_color, background (sRGB), lens_mm, sensor_mm, clip}
  encode  {container 'MPEG4', codec 'H264', crf, preset, gop, b_frames 0, threads}
  meshes  {mesh key: sha256 of the STL in store/meshes/}
  bodies  [[body id, mesh key]]            palette [[r, g, b] sRGB]
  frames  [{c: [camera pos, target], s: [[body index, visible, x, y, z, qw, qx, qy, qz, palette index]]} | {same: 1}]
          (s lists only bodies whose state changed; same = identical to the previous frame)
  overlays [{f0, f1, png: sha256 of store/assets/<sha>.png}]   stills [frame indices]
  meta    {node, segment, kind, ...} (descriptive; part of the hash)
Result 'assembly-render-result/1' (store/results/<job id>/result.json): job_sha256, n_frames, blender, timings,
  files {segment.mp4 | stills/still_N.png: {sha256, bytes}}.
"""
import datetime
import hashlib
import json
import math
import shutil
import struct
from pathlib import Path

import numpy as np

from mech.custom.animation import appearance as ap
from mech.custom.animation import director as dr
from mech.custom.animation import keyframes as kf
from mech.custom.animation import panels
from mech.custom.animation import timeline as tlm
from mech.custom.animation.meshes import MeshCache, write_stl

SETTINGS = dict(width=1280, height=720, fps=24, crf='LOW', preset='GOOD', gop_s=10, aa='8',
                max_node_s=180.0, repeat_speed=4.0, title_s=3.0, summary_s=4.0,
                lod_px=48, lod_cells=12, lod_min_tris=200, group_below_s=3.0, group_target_s=10.0,
                detail='compact', wide_speed=2.5,
                roll_establish_s=1.5, roll_move_s=0.5, roll_dwell_s=1.2, roll_repeat_dwell_s=0.6, roll_show_max=5, roll_max_s=25.0)
ROLE_ORDER = {'structure': 0, 'panel': 1, 'subassembly': 2, 'fastener': 4, 'tool': 5}
VERSION = 'assembly-animation-r1'
RENDERER_SHA = hashlib.sha256((Path(__file__).with_name('blender_job.py')).read_bytes()).hexdigest()   # code change = new job


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'))


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def is_riser(body):
    """A riser block (r12 'riser:<w>x<d>x<h>', r13 kit 'riser-kit:<w>x<d>x<h>': a temporary tool the work stands on)."""
    return str(body.get('variant') or '').startswith(('riser:', 'riser-kit:'))


class Planner:
    def __init__(self, script, folder, out_root, settings=None, script_path=None, manager=None):
        self.s, self.folder, self.out = script, Path(folder), Path(out_root)
        self.cfg = dict(SETTINGS, **(settings or {}))
        self.store = self.out / 'store'
        self.cache = MeshCache(folder)
        self.bodies = {b['id']: b for b in script['bodies']}
        self.nodes = tlm.node_tree(script)
        self.size = (panels.view_w(self.cfg['width']), self.cfg['height'])
        self.up = tuple(script.get('up') or (0, 0, 1))
        # r11: every sub-assembly is built resting on one bench plane; it is drawn as a matte ground surface and no
        # camera may look from below it
        bench = script.get('bench') if isinstance(script.get('bench'), dict) else {}
        self.ground_z = float(bench['plane_z']) if isinstance(bench.get('plane_z'), (int, float)) else None
        dr.GROUND_Z = self.ground_z
        self.colour, self.colour_src = {}, {}
        for b in script['bodies']:
            c, src = ap.resolve(b.get('material'), b.get('role'), manager)
            self.colour[b['id']], self.colour_src[b['id']] = c, src
        src = Path(script_path) if script_path else None
        self.script_date = (datetime.date.fromtimestamp(src.stat().st_mtime).isoformat() if src and src.exists() else 'undated')
        self.mesh_sha = {}
        for b in script['bodies']:
            if b['mesh'] in self.mesh_sha:
                continue
            m = self.cache.get(b['mesh'])
            sha = m['sha256']
            raw = Path(m['path']).read_bytes()
            binary = len(raw) >= 84 and 84 + 50 * struct.unpack('<I', raw[80:84])[0] == len(raw)
            if not binary:
                # an ASCII STL (r13 riser kit) is stored as binary: the Blender loader reads binary STL only
                (self.store / 'meshes').mkdir(parents=True, exist_ok=True)
                tmp = self.store / 'meshes' / 'ascii.tmp.stl'
                write_stl(tmp, m['tris'])
                sha = hashlib.sha256(tmp.read_bytes()).hexdigest()
                tmp.replace(self.store / 'meshes' / (sha + '.stl'))
            self.mesh_sha[b['mesh']] = sha
            dst = self.store / 'meshes' / (sha + '.stl')
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(m['path'], dst)
        self.jobs = {}
        self.seen_variants = set()
        self.lods, self.lod_stats = {}, {}
        # a tool whose final box lies inside another tool's box (an insert in a jig) gets its own lighter shade
        tb = {b['id']: self.corners(b['id'], *tlm.pose_q(b['final_pose'])) for b in script['bodies'] if b.get('role') == 'tool'}
        bx = {k: (v.min(0), v.max(0)) for k, v in tb.items()}
        grp = lambda b: (self.bodies[b].get('saddle_group') or None)
        same_jig = lambda a, c: a.startswith(c) or c.startswith(a) or (grp(a) is not None and grp(a) == grp(c))
        self.nested_tools = {a for a in bx for c in bx if a != c and not same_jig(a, c) and (bx[a][0] >= bx[c][0] - 1e-6).all()
                             and (bx[a][1] <= bx[c][1] + 1e-6).all() and np.prod(bx[a][1] - bx[a][0]) < np.prod(bx[c][1] - bx[c][0])}

    # ------------------------------------------------------------------ helpers
    def lod_mesh(self, rel):
        if rel not in self.lods:
            from mech.custom.animation.meshes import cluster_decimate, write_stl
            tris, st = cluster_decimate(self.cache.get(rel)['tris'], self.cfg['lod_cells'])
            tmp = self.store / 'meshes' / 'lod.tmp.stl'
            write_stl(tmp, tris)
            h = sha_bytes(tmp.read_bytes())
            tmp.replace(self.store / 'meshes' / (h + '.stl'))
            self.lods[rel] = h
            self.lod_stats[rel] = dict(st, sha256=h)
        return self.lods[rel]

    def corners(self, bid, pos, q):
        return dr.world_corners(self.cache, self.bodies[bid]['mesh'], pos, q)

    def base_spec(self, kind, n_frames, meta):
        c = self.cfg
        return dict(schema='assembly-render-job/1', blender_min=[3, 6], size=[c['width'], c['height']],
                    view=list(self.size), fps=c['fps'], n_frames=n_frames, up=list(self.up),
                    render=dict(engine='BLENDER_WORKBENCH', aa=c['aa'], outline=True, outline_color=list(ap.OUTLINE),
                                background=list(ap.BACKGROUND), lens_mm=dr.LENS_MM, sensor_mm=dr.SENSOR_MM, clip=[0.5, 1e6]),
                    encode=dict(container='MPEG4', codec='H264', crf=c['crf'], preset=c['preset'], gop=int(c['fps'] * c['gop_s']),
                                b_frames=0, threads=2),
                    meshes={}, bodies=[], palette=[], frames=[], overlays=[], stills=[],
                    renderer_sha256=RENDERER_SHA, meta=dict(meta, kind=kind, version=VERSION))

    def add_job(self, spec):
        data = canon(spec).encode()
        h = sha_bytes(data)
        p = self.store / 'jobs' / h / 'job.json'
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        self.jobs[h] = spec['meta']
        return h

    def card_job(self, lines, seconds, meta):
        n = max(1, int(round(seconds * self.cfg['fps'])))
        pages = panels.cards(lines, (self.cfg['width'], self.cfg['height']))
        spec = self.base_spec('card', n * len(pages), meta)
        spec['overlays'] = [dict(f0=k * n, f1=(k + 1) * n, png=panels.save(img, self.store)) for k, img in enumerate(pages)]
        spec['stills'] = [k * n for k in range(len(pages))]
        return self.add_job(spec)

    def ground(self, states, cams, z):
        """The bench / floor plane for one segment: a rectangle at height z under everything the segment shows
        (visible bodies at its first, middle and last frame and the camera targets), grown by 1.5 x its diagonal
        (at least 400 mm) so it reads as a surface, not a tile."""
        pts = []
        for k in sorted({0, len(states) // 2, len(states) - 1}):
            for b, v in states[k].items():
                if v[0]:
                    pts.append(self.corners(b, v[1], v[2])[:, :2])
            pts.append(np.asarray([cams[k][1][:2]]))
        p = np.concatenate(pts)
        lo, hi = p.min(0), p.max(0)
        g = max(1000.0, 3.0 * float(np.linalg.norm(hi - lo)))
        return dict(z=round(float(z), 3), lo=[round(float(x - g), 1) for x in lo], hi=[round(float(x + g), 1) for x in hi],
                    color=list(ap.GROUND))

    def frames_job(self, states, cams, overlays, stills, meta, ground_z=None, ground_frames=None):
        """states: per frame {body: (visible, pos, q, colour)}; cams: per frame camera."""
        spec = self.base_spec(meta['kind'], len(states), meta)
        gz = self.ground_z if ground_z is None else ground_z
        if gz is not None and states:
            spec['ground'] = self.ground(states, cams, gz)
        meta = spec['meta']
        used = sorted({b for st in states for b, v in st.items() if v[0]})
        index = {b: i for i, b in enumerate(used)}
        # level of detail: a body whose largest projected size in this segment stays under lod_px uses the
        # clustered display mesh (meshes.cluster_decimate, error bound stated there); otherwise the full display mesh
        lod = {}
        if self.cfg['lod_px']:
            for b in used:
                m = self.bodies[b]['mesh']
                if len(self.cache.get(m)['tris']) < self.cfg['lod_min_tris'] or self.bodies[b].get('role') == 'tool':
                    # tools keep their true shape in every frame (a decimated jig could close its holes)
                    continue
                px = 0.0
                for k in sorted({0, len(states) // 2, len(states) - 1}):
                    v = states[k].get(b)
                    if v and v[0]:
                        px = max(px, dr.part_px(cams[k], self.corners(b, v[1], v[2]), self.size, self.up))
                if px < self.cfg['lod_px']:
                    lod[b] = self.lod_mesh(m)
        mk = {}
        for b in used:
            key = lod.get(b) or self.mesh_sha[self.bodies[b]['mesh']]
            mk.setdefault(key, 'm%d' % len(mk))
        spec['meshes'] = {k: sha for sha, k in mk.items()}
        spec['bodies'] = [[b, mk[lod.get(b) or self.mesh_sha[self.bodies[b]['mesh']]]] for b in used]
        meta['lod_bodies'] = len(lod)
        pal, pal_i = [], {}
        last, last_cam, last_g = {}, None, 1
        frames = []
        for st, cam in zip(states, cams):
            entries = []
            for b in used:
                v = st.get(b, (False, None, None, None))
                if v[0]:
                    col = tuple(round(x, 4) for x in v[3])
                    if col not in pal_i:
                        pal_i[col] = len(pal)
                        pal.append(list(col))
                    e = [index[b], 1] + [round(x, 3) for x in v[1]] + [round(x, 6) for x in v[2]] + [pal_i[col]]
                else:
                    e = [index[b], 0, 0, 0, 0, 1, 0, 0, 0, 0]
                if last.get(b) != e and not (b not in last and not v[0]):
                    entries.append(e)
                    last[b] = e
            c = [round(x, 3) for x in cam[0]] + [round(x, 3) for x in cam[1]]
            gf = ground_frames[len(frames)] if ground_frames and 'ground' in spec else None
            if gf is not None and gf != last_g:
                entries.append(['g', gf])
                last_g = gf
            if not entries and c == last_cam:
                frames.append({'same': 1})
                continue
            fr = {'s': entries}
            if c != last_cam:
                fr['c'] = c
                last_cam = c
            frames.append(fr)
        spec['palette'] = pal
        spec['frames'] = frames
        spec['overlays'] = overlays
        spec['stills'] = stills
        return self.add_job(spec)

    def colour_for(self, bid, style, t):
        if self.bodies[bid].get('role') == 'tool':
            if is_riser(self.bodies[bid]):
                return ap.RISER
            return ap.TOOL_INSERT if bid in self.nested_tools else ap.TOOL
        if style == 'moving':
            return ap.HIGHLIGHT
        if style == 'failed':
            return ap.FAILED if int(t * 4) % 2 == 0 else self.colour[bid]
        if style == 'failed-rest':
            return ap.FAILED_REST
        if style == 'unreached':
            return ap.UNREACHED
        return self.colour[bid]

    # ------------------------------------------------------------------ node
    def node_grade(self, tl):
        st = [s['state'] for s in tl['steps']]
        if any(s['caption']['state'] == 'mismatch' for s in tl['steps']):
            return 'invalid (replay mismatch)'
        if 'failed' in st:
            return 'invalid'
        if 'provisional' in st or 'not-reached' in st or 'approximate' in st:
            return 'provisional'
        return 'valid' if st else 'no steps'

    def plan_node(self, nid):
        nd = self.nodes[nid]
        tl = tlm.build(self.s, node=nid, max_duration_s=self.cfg['max_node_s'], repeat_speed=self.cfg['repeat_speed'],
                       kind_speed=self.cfg.get('kind_speed'))
        fps = self.cfg['fps']
        if tl['pose_errors']:
            return self.refused_node(nid, nd, tl)
        tl['replay_mismatches'] = self.replay_check(tl)
        tl['bench_dips'] = self.bench_dips(tl)
        grade = self.node_grade(tl)
        state_of = {'valid': 'proven', 'provisional': 'provisional', 'invalid': 'failed'}
        segs = []
        rev = str(self.s.get('revision') or '')
        title_lines = [(self.s['assembly'], 30, True, None), (tl['title'] + (' (x %d identical copies, proven once)' % nd['copies'] if nd['copies'] > 1 else ''), 20, False, None),
                       ('Revision %s   Motion script dated %s' % (rev[:16] or 'none', self.script_date), 14, False, panels.MUTED), ('---', 0, False, None),
                       ('Grade of this node: %s' % grade, 20, True, state_of.get(grade.split(' ')[0], 'not-reached')),
                       ('%d steps: %d proven, %d provisional, %d approximately placed, %d failed, %d not reached' % ((len(tl['steps']),) + tuple(tl['summary']['counts'][k] for k in ('proven', 'provisional', 'approximate', 'failed', 'not-reached'))), 15, False, None),
                       ('---', 0, False, None), (panels.REPLAY, 14, False, panels.MUTED),
                       ('Physics along the proven path: the numbers shown are the proof records\' own; unfilled physics is listed as named gaps.', 13, False, panels.MUTED),
                       ('Display meshes only; every proof is on the B-rep solids and the proof records.', 13, False, panels.MUTED)]
        segs.append(dict(kind='card-title', id=nid + ':title', job=self.card_job(title_lines, self.cfg['title_s'], dict(node=nid, segment='title'))))
        rc = self.plan_rollcall(nid, tl)
        if rc:
            segs.append(rc)
        prev_cam = rc['last_cam'] if rc else None
        shots, pieces = [], []
        wide = self.wide_camera(tl)
        triple_cam, served_shot = self.jig_triples(tl)
        for i, st in enumerate(tl['steps']):
            shot = None
            src = next(x for x in self.s['steps'] if x['id'] == st['id'])
            if st['id'] in served_shot:
                shot = served_shot[st['id']]
            elif st['id'] in triple_cam:
                shot = self.triple_member_shot(tl, st, triple_cam[st['id']])
            small = any(self.bodies[b].get('role') in ('fastener', 'tool') for b in st['moved']) or st['caption'].get('optional')
            turned = st.get('turn_over') or (i and tl['steps'][i - 1].get('turn_over'))
            if turned:
                # orientation change: the sub-assembly visibly turns in a fresh framing of the whole swept volume,
                # and the step after it is framed anew (no camera carried across the turn)
                self._prev_dir = None
            longcarry = self.carry_from(tl, st, st['moved']) > st['t_move0'] + 1e-6
            if shot is None and wide and st['speed'] >= self.cfg['wide_speed'] and not small and not turned and not longcarry:
                # nut, screw and jig steps always get a close-up: that is where correctness is judged
                shot = self.shot_wide(tl, st, *wide)
            if shot is None:
                cont = prev_cam if (shots and shots[-1]['type'].startswith('A-focal') and not shots[-1]['cutaway'] and not turned) else None
                shot = self.shot_a(tl, st, try_cam=cont)
                if small and not shot['guarantee']['ok']:
                    # a nut / screw / jig step must be readable: re-frame instead of flagging (follow fewer parts, a
                    # later and shorter part of the path), keep the first framing that meets the guarantee
                    for follow, frm in ((3, 0.6), (1, 0.6), (1, 0.8), (1, 0.9)):
                        alt = self.shot_a(tl, st, entry_follow=follow, entry_from=frm)
                        if alt['guarantee']['ok']:
                            alt['reframed'] = 'follow %d part(s) from %d%% of the path' % (follow, frm * 100)
                            shot = alt
                            break
                    else:
                        shot['guarantee']['reason'] = 'PLANNING ERROR (no framing found): ' + shot['guarantee']['reason']
            shots.append(shot)
            n = max(1, int(round((st['t1'] - st['t0']) * fps)))
            ts = [st['t0'] + f / fps for f in range(n)]
            cams, states = [], []
            cut = prev_cam is None or dr.is_cut(prev_cam, shot['cam'])
            ta = st['t_move0'] - st['t0']
            # only the step's own bodies change during it; every other body's state is taken once (at t0)
            still = {b: v for b, v in self.states_at(tl, st['t0'], set(shot['cutaway'])).items() if b not in set(st['moved'])}
            for t in ts:
                if cut or t >= st['t_move0']:
                    cams.append(shot['cam'])
                else:
                    cams.append(dr.blend_cam(prev_cam, shot['cam'], (t - st['t0']) / max(ta, 1e-6)))
                states.append(dict(still, **self.states_at(tl, t, set(shot['cutaway']), only=st['moved'])))
            shot['transition'] = 'cut' if cut else 'smooth %.2f s' % ta
            prev_cam = shot['cam']
            prog = (i + 1) / max(1, len(tl['steps']))
            note = '' if shot['guarantee']['ok'] else 'Framing check not met: %s' % shot['guarantee']['reason']
            footer = '%s  |  step %d of %d' % (tl['title'], i + 1, len(tl['steps']))
            png = panels.save(panels.step_panel(st['caption'], (self.cfg['width'], self.cfg['height']), footer, prog,
                                                cutaway=shot['cutaway'], shot_note=note, detail=self.cfg['detail']), self.store)
            phase_ovs = None
            if st.get('phase_times'):
                # one panel per phase: the card names the phase being played
                pt = st['phase_times']
                def ph_at(t):
                    for k, (pa, pb, *_r) in enumerate(pt):
                        if t < pb:
                            return k
                    return len(pt) - 1
                pngs = []
                for k, (pa, pb, name, opt, kind) in enumerate(pt):
                    cap = dict(st['caption'], phase='Phase %d of %d: %s' % (k + 1, len(pt), name), optional=opt)
                    pngs.append(panels.save(panels.step_panel(cap, (self.cfg['width'], self.cfg['height']), footer, prog,
                                                              cutaway=shot['cutaway'], shot_note=note, detail=self.cfg['detail']), self.store))
                phase_ovs, f0 = [], 0
                ks = [ph_at(t) for t in ts]
                for f in range(1, n + 1):
                    if f == n or ks[f] != ks[f0]:
                        phase_ovs.append(dict(f0=f0, f1=f, png=pngs[ks[f0]]))
                        f0 = f
            gflag = [0 if '__bench__' in shot['cutaway'] else 1] * len(cams)
            pieces.append(dict(st=st, states=states, cams=cams, png=png, n=n, phase_ovs=phase_ovs, gflag=gflag,
                               shot={k: v for k, v in shot.items() if k not in ('focal_pts',)}))
        # short steps (sped up repeats, fitted nodes) share one segment: every segment starts with a full keyframe,
        # which dominates the size of a 1-second segment
        groups, cur = [], []
        for pc in pieces:
            short = pc['n'] < self.cfg['group_below_s'] * fps
            if cur and (not short or sum(x['n'] for x in cur) >= self.cfg['group_target_s'] * fps or len(cur) >= 24):
                groups.append(cur)
                cur = []
            if short:
                cur.append(pc)
            else:
                groups.append([pc])
        if cur:
            groups.append(cur)
        for grp in groups:
            states, cams, ovs, stills, f = [], [], [], [], 0
            gflags = []
            for pc in grp:
                states += pc['states']
                cams += pc['cams']
                gflags += pc.get('gflag') or [1] * pc['n']
                if pc.get('phase_ovs'):
                    ovs += [dict(o, f0=o['f0'] + f, f1=o['f1'] + f) for o in pc['phase_ovs']]
                else:
                    ovs.append(dict(f0=f, f1=f + pc['n'], png=pc['png']))
                f += pc['n']
                stills.append(f - 1)
            ids = [pc['st']['id'] for pc in grp]
            job = self.frames_job(states, cams, ovs, stills, dict(node=nid, segment='step', steps=ids, kind='step'),
                                  ground_frames=gflags)
            fast = [pc['st']['tool'] != 'hand' or any(m.get('kind') == 'screw' for s0 in self.s['steps'] if s0['id'] == pc['st']['id']
                                                     for m in s0.get('motions') or []) for pc in grp]
            st0 = grp[0]['st']
            segs.append(dict(kind='step', id=st0['id'] if len(grp) == 1 else '%s..%s' % (ids[0], ids[-1]), steps=ids,
                             seq=st0['seq'], seqs=[pc['st']['seq'] for pc in grp], state=st0['state'],
                             states=[pc['st']['state'] for pc in grp], tool=st0['tool'], fastening=any(fast), fastenings=fast,
                             job=job, shot=grp[0]['shot'], shots=[pc['shot'] for pc in grp]))
        fin = self.final_view(nid, tl)
        if fin:
            segs.append(fin)
        segs.append(dict(kind='card-summary', id=nid + ':summary', job=self.card_job(self.summary_lines(nid, tl, grade), self.cfg['summary_s'], dict(node=nid, segment='summary'))))
        return dict(id=nid, title=nd['title'], parent=nd['parent'], children=nd['children'], copies=nd['copies'],
                    instances=nd['instances'], members=nd['members'], steps=nd['steps'], grade=grade,
                    duration_s=sum(self.jobs_frames(s['job']) for s in segs) / fps, segments=segs,
                    timeline=dict(motion_sha256=tl['motion_sha256'], duration_s=tl['duration_s'], fit_speed=tl['fit_speed'],
                                  script_errors=tl['script_errors'], rigid_groups=tl['rigid_groups'], tolerance=tl['tolerance'],
                                  derived_poses=tl['derived_poses'], replay_mismatches=tl['replay_mismatches'], bench_dips=tl.get('bench_dips') or [],
                                  replay_check='world AABBs of the display meshes grown by %s mm must overlap a placed body (or rest on the lowest level: floor / bench); '
                                               'pairs named in joins must be within %s mm (or their stated clearance)' % (self.REPLAY_TOL_MM, self.JOIN_REACH_MM)),
                    _tl=tl)

    FINAL_S, FINAL_ORBIT_DEG, FINAL_EL = 6.0, 90.0, 25.0

    def final_view(self, nid, tl, prev_cam=None):
        """Closing shot of the main node (r12 'final_view'): the finished unit, every listed body at its final_pose,
        standing on the floor plane, a slow FINAL_ORBIT_DEG orbit over FINAL_S. Tools listed in tools_remaining are
        drawn as tools; nothing else is shown. None when the script has no final_view."""
        fv = self.s.get('final_view') if isinstance(self.s.get('final_view'), dict) else None
        if nid != 'main' or not fv or not fv.get('bodies'):
            return None
        fps = self.cfg['fps']
        show = [b for b in list(fv['bodies']) + list(fv.get('tools_remaining') or []) if b in self.bodies and self.bodies[b].get('final_pose')]
        state = {}
        for b in show:
            fp = self.bodies[b]['final_pose']
            q = kf.mat_to_quat(fp['rot'])
            state[b] = (True, list(fp['pos']), q, self.colour_for(b, 'placed', 0.0))
        pts = np.concatenate([self.corners(b, state[b][1], state[b][2]) for b in show])
        n = int(round(self.FINAL_S * fps))
        a0 = dr.DEFAULT_AZ - self.FINAL_ORBIT_DEG / 2
        cams = [dr.fit(pts, dr.direction(a0 + self.FINAL_ORBIT_DEG * k / max(1, n - 1), self.FINAL_EL), self.size, self.up) for k in range(n)]
        g = self.s.get('final') or {}
        gr = str(g.get('grade') or 'not stated')
        stt = {'valid': 'proven', 'provisional': 'provisional', 'invalid': 'failed'}.get(gr, 'not-reached')
        missing = [b for b in fv['bodies'] if b not in self.bodies or not self.bodies[b].get('final_pose')]
        cap = dict(head='Finished', chapter=tl['title'], title='The finished unit, standing on %s' % (fv.get('stands_on') or 'the floor'),
                   state=stt, grade='Script final grade: %s' % gr.upper(),
                   orientation='Every tool removed' if not fv.get('tools_remaining') else '%d tools remain' % len(fv['tools_remaining']),
                   reason=tlm.clean_text(str(fv.get('note') or '')), parts=['%d parts' % len(fv['bodies'])] +
                   (['%d listed bodies without a final pose (not drawn)' % len(missing)] if missing else []),
                   key_physics=[], gap_count=0, speed='', weakest='', jig_lines=[])
        png = panels.save(panels.step_panel(cap, (self.cfg['width'], self.cfg['height']), '%s  |  finished' % tl['title'], 1.0,
                                            detail='compact'), self.store)
        job = self.frames_job([state] * n, cams, [dict(f0=0, f1=n, png=png)], [n // 2], dict(node=nid, segment='final', kind='final'))
        rs = [dr.check_frame(c, pts, pts, self.size, self.up) for c in (cams[0], cams[n // 2], cams[-1])]
        g = dict(ok=all(r['ok'] for r in rs), inside=all(r['inside'] for r in rs), span_min=round(min(r['span'] for r in rs), 3),
                 method='closed-form fit of the whole unit per frame of the orbit; checked at its first, middle and last frame')
        return dict(kind='final', id=nid + ':final', job=job,
                    shot=dict(type='closing orbit', guarantee=g, cutaway=[], orbit_deg=self.FINAL_ORBIT_DEG, elevation_deg=self.FINAL_EL, seconds=self.FINAL_S,
                              bodies=len(show), missing_final_pose=missing))

    def jobs_frames(self, h):
        return json.loads((self.store / 'jobs' / h / 'job.json').read_text())['n_frames']

    def summary_lines(self, nid, tl, grade):
        """Plain sentences: counts by grade, failures grouped by reason (count + one example), gaps by id."""
        state_of = {'valid': 'proven', 'provisional': 'provisional', 'invalid': 'failed'}
        L = [('Summary: ' + tl['title'], 26, True, None), ('Grade of this node: %s' % grade, 20, True, state_of.get(grade.split(' ')[0], 'not-reached')),
             (panels.REPLAY + ' Every number and input in full: node.json and the motion script.', 14, False, panels.MUTED)]
        c = tl['summary']['counts']
        L.append(('%d steps: %d proven, %d provisional (path not yet proven), %d approximately placed, %d failed, %d not reached.' % (
            len(tl['steps']), c['proven'], c['provisional'], c.get('approximate', 0), c['failed'], c['not-reached']), 18, False, None))
        jc, hand = {}, 0
        for s in tl['steps']:
            src = next((x for x in self.s['steps'] if x['id'] == s['id']), {})
            js = src.get('jig_selection') if isinstance(src.get('jig_selection'), dict) else None
            if js and str(src.get('operation_kind') or '') == 'jig-fit':
                k = str(js.get('chosen') or 'not stated')
                jc[k] = jc.get(k, 0) + 1
                hand += str(src.get('held_by') or js.get('clamp') or '').lower().startswith('hand')
        if jc:
            L.append(('Jigs (optional) in this video: %s joins; %d of them held by hand (no clamp fits).' % (
                ', '.join('%s %d' % (k.replace('-', ' '), v) for k, v in sorted(jc.items(), key=lambda kv: -kv[1])), hand), 17, False, None))
        if nid == 'main':
            ac, ah = {}, 0
            for src in self.s['steps']:
                js = src.get('jig_selection') if isinstance(src.get('jig_selection'), dict) else None
                if js and str(src.get('operation_kind') or '') == 'jig-fit':
                    k = str(js.get('chosen') or 'not stated')
                    ac[k] = ac.get(k, 0) + 1
                    ah += str(src.get('held_by') or js.get('clamp') or '').lower().startswith('hand')
            if ac:
                L.append(('Jigs in the whole assembly: %s joins; %d of them held by hand.' % (
                    ', '.join('%s %d' % (k.replace('-', ' '), v) for k, v in sorted(ac.items(), key=lambda kv: -kv[1])), ah), 17, False, None))
        ex = [next((x for x in self.s['steps'] if x['id'] == s0['id']), {}).get('executor') for s0 in tl['steps']]
        ex = [e for e in ex if isinstance(e, dict)]
        if ex:
            tot = [int((e.get('hands') or {}).get('total') or 0) for e in ex]
            hh = sum(1 for e in ex for h in e.get('holds') or [] if isinstance(h, dict) and str(h.get('by')) == 'hand')
            nf = sum(1 for e in ex if e.get('needs_fixture'))
            no1 = sum(1 for e in ex if (e.get('hands') or {}).get('feasible_one_person') is False)
            L.append(('Hands: at most %d per step; %d step%s need more than 2; %d hold%s by hand; %d step%s need a fixture; '
                      '%d not feasible for one person (stated settings, unsourced).' % (
                          max(tot), sum(1 for t in tot if t > 2), '' if sum(1 for t in tot if t > 2) == 1 else 's', hh, '' if hh == 1 else 's',
                          nf, '' if nf == 1 else 's', no1), 16, False, None))
        fz = [self.bodies[b] for b in tl['motion']['tracks'] if self.bodies[b].get('role') == 'fastener']
        if fz:
            gen = sum(1 for b in fz if str(b.get('variant') or '').startswith('gen-'))
            L.append(('Fasteners: %d generated custom parts (variant names "gen-..."), %d catalogue parts.' % (gen, len(fz) - gen), 16, False, None))
        nm = sum(1 for s in tl['steps'] if s['caption']['state'] == 'mismatch')
        if nm:
            L.append(('%d step%s marked REPLAY MISMATCH: a moved part ends away from every placed part in the replay '
                      '(checked on the display meshes; the motion script and the replay disagree).' % (nm, '' if nm == 1 else 's'), 17, True, 'fail'))
        if tl.get('derived_poses'):
            L.append(('%d base pose%s derived (final pose + the sub-assembly staging offset): the script gives no placement for them.' % (
                len(tl['derived_poses']), '' if len(tl['derived_poses']) == 1 else 's'), 15, False, panels.MUTED))
        groups = {}
        for s in tl['steps']:
            if s['state'] in ('failed', 'not-reached') or s['caption']['state'] == 'mismatch':
                stt = 'failed' if s['caption']['state'] == 'mismatch' else s['state']
                k = (stt, s['caption'].get('fail_key') or s['caption']['grade'])
                groups.setdefault(k, []).append(s)
        if groups:
            L.append(('---', 0, False, None))
            L.append(('Why steps did not pass', 18, True, None))
            for (stt, why), ss in sorted(groups.items(), key=lambda kv: -len(kv[1])):
                ex = ss[0]
                nums = [x['caption']['fail_num'] for x in ss if x['caption'].get('fail_num')]
                if nums:
                    vals = [n[0] for n in nums]
                    lims = sorted({tlm.sig3(n[1]) for n in nums if isinstance(n[1], (int, float))})
                    u = nums[0][2]
                    rng = tlm.sig3(min(vals)) if min(vals) == max(vals) else '%s to %s' % (tlm.sig3(min(vals)), tlm.sig3(max(vals)))
                    req = len(nums[0]) > 3 and nums[0][3] == 'required'
                    why = '%s %s%s%s' % (why, rng, (' ' + u) if u else '', ((', %s%s required' if req else ', limit %s%s') % ('/'.join(lims), (' ' + u) if u else '')) if lims else '')
                L.append(('%s %d step%s %s: %s (e.g. step %d, %s)' % ('\u2717' if stt == 'failed' else '-', len(ss), '' if len(ss) == 1 else 's',
                                                                   'failed' if stt == 'failed' else 'not reached', why, ex['index'],
                                                                   tlm.clean_text(ex['caption']['title'])), 16, False, 'fail'))
        gaps = {}
        for s in tl['steps']:
            src = next((x for x in self.s['steps'] if x['id'] == s['id']), {})
            for g in list(src.get('gaps') or []) + list(((src.get('simulated') or {}).get('gaps')) or []):
                if isinstance(g, dict):
                    key = g.get('id') or tlm.clean_text(g.get('physics') or '')
                    text = tlm.clean_text(g.get('physics') or key)
                else:
                    key = text = tlm.clean_text(g)
                gaps.setdefault(key, [text, 0])
                gaps[key][1] += 1
        if gaps:
            L.append(('---', 0, False, None))
            L.append(('Physics not yet computed (named gaps)', 18, True, None))
            for key, (text, k) in sorted(gaps.items(), key=lambda kv: -kv[1][1]):
                lab = ('%s: ' % key) if key != text else ''
                L.append(('? %s%s (%d step%s)' % (lab, text, k, '' if k == 1 else 's'), 15, False, 'gap'))
        if nid == 'main':
            fin = self.s['final']
            L += [('---', 0, False, None),
                  ('The script grades the finished assembly %s%s.' % (fin.get('grade') or 'not stated',
                   ', mobility %s' % tlm.sig3(fin['mobility']) if isinstance(fin.get('mobility'), (int, float)) else ''), 17, True, None)]
            for lc in fin.get('load_checks') or []:
                if isinstance(lc, dict) and lc.get('name'):
                    L.append(('%s %s' % (tlm.VERDICT_WORDS.get(lc.get('verdict'), '?'), tlm.short_check(lc)), 15, False,
                              lc.get('verdict') if lc.get('verdict') in panels.VERDICT_COL else None))
        weak = {}
        for s in tl['steps']:
            for lab, lv in s['caption'].get('inputs') or []:
                if lv.split(' ')[0] in ('invalid', 'not'):
                    weak[lab] = weak.get(lab, 0) + 1
        if weak:
            L.append(('---', 0, False, None))
            L.append(('Inputs graded invalid by their source: %s.' % ', '.join(sorted(weak)), 15, False, 'gap'))
        return L

    def states_at(self, tl, t, cutaway=(), only=None):
        out = {}
        for b in (only if only is not None else tl['motion']['tracks']):
            vis, pos, q, style = tlm.body_state(tl, b, t)
            if vis and b in cutaway and style not in ('moving', 'failed', 'unreached'):
                vis = False
            out[b] = (vis, pos, q, self.colour_for(b, style, t) if vis else None)
        return out

    # ------------------------------------------------------------------ Shot A
    ENTRY_FROM = 0.6   # small-part slide-in / drop-in close-ups frame the last 40% of the path: the part entering its slot

    def jig_triples(self, tl):
        """Jig fit -> served step -> jig remove (Dustin's rule: a jig is fitted in the step before the step it serves
        and removed in the step after). Linked by 'serves_step' on the jig steps / 'jigs' on the served step when the
        script has them, else by order: a jig-fit step, the next non-jig step, then the jig-remove step that moves the
        same jig. The served step's close-up is computed over the jig's travel in all three steps, and the fit and
        remove steps reuse that camera: one continuous shot, the card changing per step.
        Returns ({fit/remove step id: camera}, {served step id: shot})."""
        src = {x['id']: x for x in self.s['steps']}
        order = [s['id'] for s in tl['steps']]
        kind = lambda sid: str(src[sid].get('operation_kind') or '').lower()
        triples = []
        for i, sid in enumerate(order):
            if kind(sid) != 'jig-fit':
                continue
            jigs = set(src[sid].get('moved') or []) | {m['body'] for m in src[sid].get('motions') or []}
            served = src[sid].get('serves_step')
            if served not in order:
                served = next((x for x in order[i + 1:] if 'jig' not in kind(x)), None)
            if served is None:
                continue
            j = order.index(served)
            rem = next((x for x in order[j + 1:] if kind(x) == 'jig-remove' and (src[x].get('serves_step') == served or
                        jigs & (set(src[x].get('moved') or []) | {m['body'] for m in src[x].get('motions') or []}))), None)
            triples.append((sid, served, rem))
        tcam, sshot = {}, {}
        for fit, served, rem in triples:
            # tight on the join: the served step's pegs / screws and the parts they meet (the nuts, the mating part);
            # the jig's own approach and retreat are not framed (it arrives from and leaves to outside the frame)
            st = next(s for s in tl['steps'] if s['id'] == served)
            shot = self.shot_a(tl, st, tools_hide=True, max_axis=55.0)
            shot['type'] += ' (jig fit / fasten / remove, one shot)'
            sshot[served] = shot
            tcam[fit] = shot
            if rem:
                tcam[rem] = shot
        return tcam, sshot

    def triple_member_shot(self, tl, st, base):
        """The fit or remove step of a jig triple: the served step's camera, unchanged (no cut). Its guarantee is
        tested on the step's small parts (pegs, pins); the jig body itself may enter or leave the frame."""
        fps = self.cfg['fps']
        tr = tl['motion']['tracks']
        small = [b for b in st['moved'] if self.bodies[b].get('role') in ('fastener',) or
                 (self.bodies[b].get('role') == 'tool' and any(k in b for k in ('pin', 'peg')))]
        ts = [st['t_move0'] + f / fps for f in range(int((st['t1'] - st['t_move0']) * fps) + 1)]
        g = dict(ok=True, inside=True, frames_checked=0, frames_failed=0, span_min=None, part_px_min=None, reason='',
                 method='jig triple: camera of the served step; the jig may enter / leave the frame')
        if small:
            mc = {t: np.concatenate([self.corners(b, *kf.sample(tr[b], t)) for b in small]) for t in ts}
            g = self.guarantee(base['cam'], {t: mc[t] for t in ts[-max(1, len(ts) // 3):]}, ts[-max(1, len(ts) // 3):],
                               np.array([base['focal_lo'], base['focal_hi']]), small, tl, st)
            g['method'] += '; jig triple: tested on the pegs / pins at the end of the step (they travel in from outside)'
            g['reason'] = '; '.join(r for r in g['reason'].split('; ') if r and not r.startswith('focal span'))
            g['ok'] = g['inside']
        g['visibility_ok'] = True
        return dict(base, type='A-focal (jig triple, continued)', guarantee=g, cutaway=base.get('cutaway', []))

    def rigid_groups(self, tl, st, moving):
        """Moving bodies grouped by the rigid motion they share over the step (same rotation and same displacement
        of the group's frame, compared at t_move0 and t_move1 to 0.05 mm / 1e-3)."""
        tr = tl['motion']['tracks']
        groups = []
        for b in moving:
            p0, q0 = kf.sample(tr[b], st['t_move0'])
            p1, q1 = kf.sample(tr[b], st['t_move1'])
            R = np.array(kf.quat_to_mat(q1)) @ np.array(kf.quat_to_mat(q0)).T
            t = np.asarray(p1) - R @ np.asarray(p0)
            for g in groups:
                if np.abs(g[0] - R).max() < 1e-3 and np.linalg.norm(g[1] - t) < 0.05:
                    g[2].append(b)
                    break
            else:
                groups.append([R, t, [b]])
        return [g[2] for g in groups]

    def moves_rigidly(self, tl, st, moving, tol=0.05):
        """True when the moving bodies keep their relative poses over the step (a carried sub-assembly: turned and
        carried from its bench slot as one piece): checked at 5 instants of the motion."""
        tr = tl['motion']['tracks']
        ids = list(moving)

        def rel(t):
            p0, q0 = kf.sample(tr[ids[0]], t)
            R0 = np.array(kf.quat_to_mat(q0))
            return [(R0.T @ (np.asarray(kf.sample(tr[b], t)[0]) - p0), R0.T @ np.array(kf.quat_to_mat(kf.sample(tr[b], t)[1]))) for b in ids]
        a = rel(st['t_move0'])
        for u in (0.25, 0.5, 0.75, 1.0):
            z = rel(st['t_move0'] + u * (st['t_move1'] - st['t_move0']))
            for (pa, ra), (pz, rz) in zip(a, z):
                if np.linalg.norm(pa - pz) > tol or np.abs(ra - rz).max() > 1e-3:
                    return False
        return True

    def bench_dips(self, tl, tol=0.5):
        """Replay check against the bench plane: the deepest any moving body's display mesh goes below the plane
        during each step's motion (8 samples). The motion is replayed as recorded (no lift is invented); a dip is
        printed on the card so a turn or carry that passes through the bench is never shown as if it did not."""
        if self.ground_z is None:
            return []
        out = []
        tr = tl['motion']['tracks']
        for st in tl['steps']:
            deep, who = 0.0, None
            for i in range(9):
                t = st['t_move0'] + (st['t_move1'] - st['t_move0']) * i / 8
                for b in st['moved']:
                    v, pos, q, _ = tlm.body_state(tl, b, t)
                    if not v:
                        continue
                    c = self.corners(b, pos, q)
                    if c[:, 2].min() >= self.ground_z - tol:
                        continue
                    vv = self._verts(self.bodies[b]['mesh'])
                    z = float((vv @ np.array(kf.quat_to_mat(q)).T + np.asarray(pos))[:, 2].min())
                    if self.ground_z - z > deep:
                        deep, who = self.ground_z - z, b
            if deep > tol:
                cap = st['caption']
                cap['dip_line'] = 'PATH DIPS %s mm INTO THE BENCH (%s, as recorded in the motion script)' % (
                    tlm.sig3(deep), who)
                out.append(dict(step=st['id'], body=who, below_mm=round(deep, 3)))
        return out

    def _verts(self, m):
        vc = self.__dict__.setdefault('_vcache', {})
        if m not in vc:
            vc[m] = np.unique(np.asarray(self.cache.get(m)['tris']).reshape(-1, 3), axis=0)
        return vc[m]

    CARRY_REACH = 3.0      # a carry is framed from where the moving group is within this x its size of its end
    CARRY_MIN_MM = 300.0

    def carry_from(self, tl, st, moving):
        """Start of the framed part of a long carry (a sub-assembly brought in from its bench slot, up to ~12 m
        away): the first time every moving body is within max(CARRY_REACH x the group's size, CARRY_MIN_MM) of its
        end position. Before that the group travels in from outside the frame, so one shot never spans two slots.
        Returns t_move0 for an ordinary step."""
        if not moving:
            return st['t_move0']
        tr = tl['motion']['tracks']
        end = {b: np.asarray(kf.sample(tr[b], st['t_move1'])[0]) for b in moving}
        ec = np.concatenate([self.corners(b, *kf.sample(tr[b], st['t_move1'])) for b in moving])
        reach = max(self.CARRY_REACH * float(np.linalg.norm(ec.max(0) - ec.min(0))), self.CARRY_MIN_MM)
        n = 48
        for i in range(n + 1):
            t = st['t_move0'] + (st['t_move1'] - st['t_move0']) * i / n
            if all(float(np.linalg.norm(np.asarray(kf.sample(tr[b], t)[0]) - end[b])) <= reach for b in moving):
                return t
        return st['t_move1']

    def shot_a(self, tl, st, try_cam=None, extra_focal=None, tools_hide=False, entry_follow=3, entry_from=None, max_axis=None):
        fps = self.cfg['fps']
        moving = st['moved']
        src = next((x for x in self.s['steps'] if x['id'] == st['id']), {})
        if not moving:
            # a step that moves nothing (e.g. jig-hold): frame what it is about: its joins, else what the
            # previous step moved (the jig just fitted), else every visible body
            tr = tl['motion']['tracks']
            js = [b for j in src.get('joins') or [] if isinstance(j, list) for b in j[:2] if isinstance(b, str) and b in tr]
            prev = [s for s in tl['steps'] if s['index'] == st['index'] - 1]
            moving = js or (prev[0]['moved'] if prev else []) or [b for b in tr if tlm.body_state(tl, b, st['t1'])[0]]
            moving = [b for b in moving if tlm.body_state(tl, b, st['t_move1'])[0]] or \
                [b for b in tr if tlm.body_state(tl, b, st['t1'])[0]]
        entry = bool(moving) and all(self.bodies[b].get('role') == 'fastener' for b in moving) and \
            bool(src.get('motions')) and all(m['kind'] == 'linear' for m in src['motions']) and st['state'] not in ('failed', 'not-reached')
        ef = self.ENTRY_FROM if entry_from is None else entry_from
        t_from = st['t_move0'] + (ef * (st['t_move1'] - st['t_move0']) if entry else 0.0)
        t_carry = self.carry_from(tl, st, moving)
        carry = t_carry > st['t_move0'] + 1e-6
        t_from = max(t_from, t_carry)
        is_turn = str(src.get('operation_kind') or '') == 'bench-turn'
        focus_note = ''
        if entry and len(moving) > 1:
            # several small parts: close up on the first one and at most ENTRY_FOLLOW - 1 others nearest to it at
            # the end (the nuts entering one slot together); the rest are counted on the card
            tr = tl['motion']['tracks']
            end = {b: np.asarray(kf.sample(tr[b], st['t_move1'])[0]) for b in moving}
            near_ = sorted(moving, key=lambda b: float(np.linalg.norm(end[b] - end[moving[0]])))
            focus = near_[:max(1, int(entry_follow))]
            focus_note = '; close-up on %s (%d of %d moved parts; the others are counted on the card)' % (', '.join(focus), len(focus), len(moving))
            moving = focus
        ts = [t_from + f / fps for f in range(int((st['t1'] - t_from) * fps) + 1)] + [t_from if (entry or carry) else st['t0']]
        mc = {t: np.concatenate([self.corners(b, *kf.sample(tl['motion']['tracks'][b], t)) for b in moving]) if moving else np.zeros((0, 3)) for t in ts}
        allc = np.concatenate(list(mc.values()))
        end = mc[ts[-2]] if len(ts) > 1 else allc
        lo, hi = end.min(0), end.max(0)
        grow = np.maximum((hi - lo) * dr.NEIGHBOUR_REACH, 3.0)
        rlo, rhi = lo - grow, hi + grow
        tm = (st['t_move0'] + st['t_move1']) / 2
        occ, neighbours, nbr_pts = [], [], []
        for b in tl['motion']['tracks']:
            if b in moving:
                continue
            vis, pos, q, style = tlm.body_state(tl, b, st['t_move1'])
            if not vis:
                continue
            wc = self.corners(b, pos, q)
            blo, bhi = np.maximum(wc.min(0), rlo), np.minimum(wc.max(0), rhi)
            if (blo <= bhi).all():
                neighbours.append(b)
                nbr_pts += [[x, y, z] for x in (blo[0], bhi[0]) for y in (blo[1], bhi[1]) for z in (blo[2], bhi[2])]
            v2, p2, q2, _ = tlm.body_state(tl, b, tm)
            if v2:
                occ.append((b, self.bodies[b]['mesh'], p2, q2))
        if is_turn:
            nbr_pts = []          # a bench turn is framed on the turning sub-assembly's swept volume only
        focal = np.concatenate([allc, np.array(nbr_pts).reshape(-1, 3)]) if len(allc) or nbr_pts else None
        if extra_focal is not None and len(extra_focal):
            focal = extra_focal if focal is None else np.concatenate([focal, extra_focal])
        if focal is None or not len(focal):
            pts = [self.corners(b, *kf.sample(tl['motion']['tracks'][b], st['t1'])) for b in tl['motion']['tracks'] if tlm.body_state(tl, b, st['t1'])[0]]
            focal = np.concatenate(pts)
        # context rule: the focal box is at least CONTEXT_PART x the moving part and CONTEXT_SCENE x the scene in
        # diagonal (grown about its centre), so a small part is shown where it goes, not floating on a blank field
        vis_end = [self.corners(b, *kf.sample(tl['motion']['tracks'][b], st['t1'])) for b in tl['motion']['tracks']
                   if b not in moving and tlm.body_state(tl, b, st['t1'])[3] == 'placed']
        scene = np.concatenate(vis_end) if vis_end else focal
        part_d = float(np.linalg.norm(end.max(0) - end.min(0))) if len(end) else 0.0
        want = min(max(dr.CONTEXT_PART * part_d, dr.CONTEXT_SCENE * float(np.linalg.norm(scene.max(0) - scene.min(0)))),
                   dr.CONTEXT_MAX * part_d)
        flo, fhi = focal.min(0), focal.max(0)
        d = float(np.linalg.norm(fhi - flo))
        if d < want and not is_turn:
            ext = np.maximum(fhi - flo, want / math.sqrt(3) * 0.25)
            ext = ext * (want / float(np.linalg.norm(ext)))
            c = (flo + fhi) / 2
            focal = np.concatenate([focal, dr.box_corners(np.array([c - ext / 2, c + ext / 2]))])
        samples = []
        for u in ((0.6, 0.7, 0.8, 0.9, 1.0) if entry else (0, .25, .5, .75, 1)):
            t = st['t_move0'] + u * (st['t_move1'] - st['t_move0'])
            t = max(t, t_carry)
            for b in moving:
                pos, q = kf.sample(tl['motion']['tracks'][b], t)
                R = np.array(kf.quat_to_mat(q))
                samples.append(self.cache.samples(self.bodies[b]['mesh'], 12) @ R.T + np.asarray(pos))
        samples = np.concatenate(samples) if samples else np.zeros((0, 3))
        axis, approach = None, None
        src = next((s0 for s0 in self.s['steps'] if s0['id'] == st['id']), {})
        mos = src.get('motions') or []
        for mo in mos[-1:]:          # the step's final (seating) motion decides the view
            d = np.subtract(mo['end_pose']['pos'], mo['start_pose']['pos'])
            if mo['kind'] == 'rotate':
                axis = mo['axis']
            elif mo['kind'] == 'screw':
                axis = mo['axis']
                approach = d / np.linalg.norm(d) if np.linalg.norm(d) > 1e-9 else None
            elif np.linalg.norm(d) > 1e-9:
                axis = approach = d / np.linalg.norm(d)
        prev = getattr(self, '_prev_dir', None)
        if try_cam is not None:
            # continuity: keep the previous close-up camera when it still frames this step (the pin-fit / hold /
            # pull-pin / drive-screw steps of one join become one continuous shot): same guarantee, same visibility rule
            g0 = self.guarantee(try_cam, mc, ts[:-1], focal, moving, tl, st)
            boxes = dr.occluder_boxes(occ, self.cache)
            sp = samples if entry else (samples[~dr.embedded(samples, boxes)] if len(samples) else samples)
            v0, _ = dr.visibility(try_cam[0], sp, occ, self.cache, boxes, True)
            if g0['ok'] and v0 >= dr.VIS_MIN:
                g0['visibility_ok'] = True
                g0['method'] += '; camera continued from the previous step'
                return dict(type='A-focal (continued)', cam=try_cam, dir=list(map(float, prev)) if prev is not None else None,
                            az=None, el=None, visibility=round(v0, 4), visibility_before_cutaway=round(v0, 4), cutaway=[],
                            neighbours=neighbours, widened=False, guarantee=g0,
                            focal_lo=[float(x) for x in focal.min(0)], focal_hi=[float(x) for x in focal.max(0)])
        no_excuse = {o[0] for o in occ if self.bodies[o[0]].get('role') == 'tool'} if tools_hide else set()
        never_cut = {b for j in src.get('joins') or [] if isinstance(j, list) for b in j[:2] if isinstance(b, str)} | \
            {o[0] for o in occ if self.bodies[o[0]].get('role') == 'fastener'}
        view = dr.choose_view(focal, samples, axis, occ, self.cache, self.size, prev, self.up, approach, entry=entry, no_excuse=no_excuse,
                              max_axis=max_axis, never_cut=never_cut)
        if max_axis is not None and view['visibility'] < dr.VIS_MIN:
            alt = dr.choose_view(focal, samples, axis, occ, self.cache, self.size, prev, self.up, approach, entry=entry, no_excuse=no_excuse,
                                 never_cut=never_cut)
            if alt['visibility'] > view['visibility']:
                view = alt
        if entry and view['visibility'] < dr.VIS_MIN:
            # no view sees the part inside its slot (e.g. a blind bore): fall back to the ordinary rule, which
            # excuses points inside the receiving part
            view = dr.choose_view(focal, samples, axis, occ, self.cache, self.size, prev, self.up, approach)
            view['entry_fallback'] = 'no view sees the part inside the receiving part; ordinary focal rule used'
        cam = view['cam']
        g = self.guarantee(cam, mc, ts[:-1], focal, moving, tl, st)
        wider = False
        if not g['ok']:
            pts = [self.corners(b, *kf.sample(tl['motion']['tracks'][b], st['t1'])) for b in tl['motion']['tracks'] if tlm.body_state(tl, b, st['t1'])[0]]
            focal2 = np.concatenate([focal] + pts)
            cam2 = dr.fit(focal2, view['dir'], self.size, self.up)
            g2 = self.guarantee(cam2, mc, ts[:-1], focal2, moving, tl, st)
            if g2['ok'] or not g['inside']:
                cam, g, focal, wider = cam2, g2, focal2, True
        self._prev_dir = np.asarray(view['dir'])
        g['visibility_ok'] = view['visibility'] >= dr.VIS_MIN
        g['ok'] = g['ok'] and g['visibility_ok']
        if not g['visibility_ok']:
            g['reason'] = (g.get('reason') + '; ' if g.get('reason') else '') + 'visibility %.2f < %.2f' % (view['visibility'], dr.VIS_MIN)
        if carry:
            g['method'] += '; long carry: framed from %.0f%% of the move (the group travels in from its bench slot outside the frame)' % (
                100 * (t_carry - st['t_move0']) / max(1e-9, st['t_move1'] - st['t_move0']))
        if entry:
            g['method'] += '; slide-in / drop-in close-up: frames from %d%% of the path (the part travels in from outside the frame before that)%s' % (int(self.ENTRY_FROM * 100), focus_note)
        return dict(type='A-focal (entry close-up)' if entry else 'A-focal', cam=cam, dir=view['dir'], az=view['az'], el=view['el'], visibility=view['visibility'],
                    visibility_before_cutaway=view['visibility_before_cutaway'], cutaway=view['cutaway'], neighbours=neighbours,
                    widened=wider, guarantee=g, focal_lo=[float(x) for x in focal.min(0)], focal_hi=[float(x) for x in focal.max(0)])

    REPLAY_TOL_MM = 1.0
    JOIN_REACH_MM = 10.0

    def replay_check(self, tl):
        """Replay consistency, on the display meshes in the renderer's own frame: at the end of each step's motion,
        every moved body must touch an already-placed body of the node, directly or through other bodies moved in
        the same step. Test: world-aligned bounding boxes of the display meshes, each grown by REPLAY_TOL_MM, overlap
        (cheap and conservative: it passes anything whose boxes touch, so it catches parts left floating, not
        small interferences). Skipped for a node's first placement (nothing placed yet), for failed / not-reached
        steps (they do not move) and for jig removal. A failing step is marked REPLAY MISMATCH whatever its grade."""
        tracks, tol, out = tl['motion']['tracks'], self.REPLAY_TOL_MM, []
        src = {x['id']: x for x in self.s['steps']}
        for st in tl['steps']:
            s0 = src[st['id']]
            if st['state'] in ('failed', 'not-reached') or not s0.get('motions'):
                continue
            if 'jig-remove' in (str(s0.get('operation') or '') + str(s0.get('operation_kind') or '')).lower() or \
                    all(self.bodies[b].get('removed_by_step') == st['id'] for b in st['moved']):
                continue
            t = st['t_move1']
            box = {}
            for b in tracks:
                vis, pos, q, style = tlm.body_state(tl, b, t)
                if vis:
                    c = self.corners(b, pos, q)
                    box[b] = (c.min(0) - tol, c.max(0) + tol)
            moved = [b for b in st['moved'] if b in box]
            placed = [b for b in box if b not in set(st['moved'])]
            touch = lambda a, b, g=0.0: bool((box[a][0] - g <= box[b][1]).all() and (box[b][0] - g <= box[a][1]).all())
            # a join is a fastened pair, not necessarily a contact pair: a T-nut and the part screwed to it sit
            # either side of the slot lip (4.3 mm on the shelf), a bracket flange further (8.3 mm); a join passes
            # within JOIN_REACH_MM, which still catches a part left floating
            joins = [j for j in s0.get('joins') or [] if isinstance(j, list) and len(j) >= 2]
            if joins:
                # the script names the pairs that must meet: test exactly those (clearance added to the tolerance)
                bad, worst_gap, worst = [], 0.0, None
                for j in joins:
                    a, b = j[0], j[1]
                    if a not in box or b not in box:
                        continue
                    cl = float(j[2]) if len(j) > 2 and isinstance(j[2], (int, float)) else 0.0
                    if not touch(a, b, max(cl, self.JOIN_REACH_MM)):
                        lo, hi = box[a]
                        g = float(np.linalg.norm(np.maximum(0, np.maximum(box[b][0] - hi, lo - box[b][1]))))
                        bad.append('%s-%s' % (a, b))
                        if g >= worst_gap:
                            worst_gap, worst = g, '%s and %s' % (a, b)
                if bad:
                    msg = '%s are %s mm apart (a join of this step)' % (worst, tlm.sig3(worst_gap))
                    st['caption'].update(state='mismatch', grade='\u2717 REPLAY MISMATCH', reason=msg + (' (+%d more)' % (len(bad) - 1) if len(bad) > 1 else ''),
                                         fail_key='replay mismatch: parts the script joins do not meet in the replay')
                    st['replay_mismatch'] = dict(joins=bad, gap_mm=round(worst_gap, 3), test='joins')
                    out.append(dict(step=st['id'], joins=bad, gap_mm=round(worst_gap, 3), test='joins'))
                continue
            if not placed:
                continue
            # resting on the floor / bench counts as placed: the lowest level of everything visible (the script's
            # 'down' is -z in the assembly frame)
            floor = min(box[x][0][2] for x in box) + tol
            ok = {b for b in moved if any(touch(b, p) for p in placed) or box[b][0][2] <= floor + tol}
            grew = True
            while grew:
                grew = False
                for b in moved:
                    if b not in ok and any(touch(b, o) for o in ok):
                        ok.add(b)
                        grew = True
            bad = [b for b in moved if b not in ok]
            if bad:
                def gap(b):
                    lo, hi = box[b]
                    return min(float(np.linalg.norm(np.maximum(0, np.maximum(box[p][0] - hi, lo - box[p][1])))) for p in placed)
                worst = max(bad, key=gap)
                msg = '%s is %s mm from any placed part' % (worst, tlm.sig3(gap(worst)))
                st['caption'].update(state='mismatch', grade='\u2717 REPLAY MISMATCH', reason=msg + (' (+%d more)' % (len(bad) - 1) if len(bad) > 1 else ''),
                                     fail_key='replay mismatch: moved part ends away from every placed part')
                st['replay_mismatch'] = dict(bodies=bad, worst=worst, gap_mm=round(gap(worst), 3))
                out.append(dict(step=st['id'], bodies=bad, gap_mm=round(gap(worst), 3)))
        return out

    def refused_node(self, nid, nd, tl):
        """A node whose script leaves a shown body without a pose is not rendered: a loud card instead."""
        L = [(tl['title'], 26, True, None), ('RENDER REFUSED: script error', 22, True, 'failed'),
             ('The motion script does not say where these parts are, so the replay would show them in the wrong place:', 17, False, None)]
        for e in tl['pose_errors'][:12]:
            L.append(('- %s: %s' % (e['body'], e['detail']), 15, False, 'fail'))
        if len(tl['pose_errors']) > 12:
            L.append(('... %d more in node.json' % (len(tl['pose_errors']) - 12), 15, False, None))
        L.append(('Fix: give each such body a placement (step placements) or a motion.', 16, False, None))
        segs = [dict(kind='card-title', id=nid + ':title', job=self.card_job(L, self.cfg['summary_s'], dict(node=nid, segment='refused'))),
                dict(kind='card-summary', id=nid + ':summary', job=self.card_job(L, 0.05, dict(node=nid, segment='refused-summary')))]
        return dict(id=nid, title=nd['title'], parent=nd['parent'], children=nd['children'], copies=nd['copies'],
                    instances=nd['instances'], members=nd['members'], steps=nd['steps'], grade='render refused (script error)',
                    duration_s=sum(self.jobs_frames(s['job']) for s in segs) / self.cfg['fps'], segments=segs,
                    timeline=dict(pose_errors=tl['pose_errors'], script_errors=tl['script_errors']), _tl=tl)

    def wide_camera(self, tl):
        """One still camera for the node's fast-forwarded steps (speed >= wide_speed): frames every body at the end
        of the node and every fast step's moving bodies at their start and end. Still camera = no cuts between
        fast steps, which is what keeps a fast-forwarded stretch small. None when the node has no fast step."""
        fast = [st for st in tl['steps'] if st['speed'] >= self.cfg['wide_speed']]
        if not fast:
            return None
        tracks = tl['motion']['tracks']
        pts = [self.corners(b, *kf.sample(tracks[b], tl['duration_s'])) for b in tracks
               if tlm.body_state(tl, b, tl['duration_s'])[0] and self.bodies[b].get('role') != 'tool']
        for st in fast:
            tc = self.carry_from(tl, st, st['moved'])
            for b in st['moved']:
                for t in ((st['t0'] if tc <= st['t_move0'] + 1e-6 else tc), st['t1']):
                    pts.append(self.corners(b, *kf.sample(tracks[b], t)))
        pts = np.concatenate(pts)
        cam = dr.fit(pts, dr.direction(dr.DEFAULT_AZ, dr.DEFAULT_EL), self.size, self.up)
        return cam, pts

    def shot_wide(self, tl, st, cam, focal):
        """Shot type 'wide': the node's still camera; same guarantee test as a focal shot, except that the smallest
        moving part may be under MIN_PART_PX (fast-forwarded parts are named and counted on the panel). Falls back
        to a focal shot (returns None) if the moving parts are not visible enough from it."""
        fps = self.cfg['fps']
        moving = st['moved']
        tracks = tl['motion']['tracks']
        ts = [st['t_move0'] + f / fps for f in range(int((st['t1'] - st['t_move0']) * fps) + 1)]
        mc = {t: np.concatenate([self.corners(b, *kf.sample(tracks[b], t)) for b in moving]) if moving else np.zeros((0, 3)) for t in ts}
        occ = []
        tm = (st['t_move0'] + st['t_move1']) / 2
        for b in tracks:
            if b in moving:
                continue
            v2, p2, q2, _ = tlm.body_state(tl, b, tm)
            if v2:
                occ.append((b, self.bodies[b]['mesh'], p2, q2))
        samples = []
        for u in (0, .5, 1):
            t = st['t_move0'] + u * (st['t_move1'] - st['t_move0'])
            for b in moving:
                pos, q = kf.sample(tracks[b], t)
                samples.append(self.cache.samples(self.bodies[b]['mesh'], 8) @ np.array(kf.quat_to_mat(q)).T + np.asarray(pos))
        samples = np.concatenate(samples) if samples else np.zeros((0, 3))
        boxes = dr.occluder_boxes(occ, self.cache)
        if len(samples):
            samples = samples[~dr.embedded(samples, boxes)]
        vis, _ = dr.visibility(cam[0], samples, occ, self.cache, boxes, True)
        if vis < dr.VIS_MIN:
            return None
        g = self.guarantee(cam, mc, ts, focal, moving, tl, st)
        g['part_px_required'] = False
        g['ok'] = g['inside'] and g['span_min'] >= dr.MIN_SPAN
        g['reason'] = '; '.join(r for r in g['reason'].split('; ') if r and not r.startswith('moving part'))
        g['visibility_ok'] = True
        return dict(type='A-wide (fast-forward, still camera)', cam=cam, dir=list(map(float, dr.direction(dr.DEFAULT_AZ, dr.DEFAULT_EL))),
                    az=dr.DEFAULT_AZ, el=dr.DEFAULT_EL, visibility=round(vis, 4), visibility_before_cutaway=round(vis, 4), cutaway=[],
                    neighbours=[], widened=False, guarantee=g, focal_lo=[float(x) for x in focal.min(0)], focal_hi=[float(x) for x in focal.max(0)])

    def guarantee(self, cam, mc, ts, focal, moving, tl, st):
        inside, span_min, px_min = True, 9.0, None
        bad = 0
        for t in ts:
            r = dr.check_frame(cam, mc[t], focal, self.size, self.up)
            inside &= r['inside']
            bad += 0 if r['ok'] else 1
            span_min = min(span_min, r['span'])
        src = next((x for x in self.s['steps'] if x['id'] == st['id']), {})
        deltas = [tuple(np.round(np.subtract(m['end_pose']['pos'], m['start_pose']['pos']), 4)) for m in src.get('motions') or []
                  if m['body'] in set(moving) and m['kind'] == 'linear']
        rigid = len(moving) > 1 and len(deltas) == len([m for m in src.get('motions') or [] if m['body'] in set(moving)]) and len(set(deltas)) == 1
        # a bench turn rotates the whole sub-assembly about one centre: it is read as one piece too
        rigid = rigid or (len(moving) > 1 and bool(st.get('turn_over')) and tlm.turn_motion(src))
        rigid = rigid or (len(moving) > 1 and self.moves_rigidly(tl, st, moving))
        if rigid:
            # a rigid carry (a rail with its pre-loaded nuts): the part to read is the carried piece as a whole
            cs = np.concatenate([self.corners(b, *kf.sample(tl['motion']['tracks'][b], st['t_move1'])) for b in moving])
            px_min = dr.part_px(cam, cs, self.size, self.up)
        elif len(moving) > 2 and len(self.rigid_groups(tl, st, moving)) < len(moving):
            # several rigid pieces (r12/r13 riser steps: the lifted sub-assembly + each riser block): each piece is
            # read as a whole
            for grp in self.rigid_groups(tl, st, moving):
                cs = np.concatenate([self.corners(b, *kf.sample(tl['motion']['tracks'][b], st['t_move1'])) for b in grp])
                px = dr.part_px(cam, cs, self.size, self.up)
                px_min = px if px_min is None else min(px_min, px)
        else:
            for b in moving:
                pos, q = kf.sample(tl['motion']['tracks'][b], st['t_move1'])
                px = dr.part_px(cam, self.corners(b, pos, q), self.size, self.up)
                px_min = px if px_min is None else min(px_min, px)
        reasons = []
        if not inside:
            reasons.append('a moving part leaves the safe area')
        if span_min < dr.MIN_SPAN:
            reasons.append('focal span %.2f < %.2f' % (span_min, dr.MIN_SPAN))
        if px_min is not None and px_min < dr.MIN_PART_PX:
            reasons.append('moving part %.0f px < %.0f px' % (px_min, dr.MIN_PART_PX))
        return dict(ok=not reasons, inside=bool(inside), frames_checked=len(ts), frames_failed=bad, span_min=round(span_min, 4),
                    part_px_min=round(px_min, 1) if px_min is not None else None, reason='; '.join(reasons),
                    method='every rendered frame of the move and hold: bounding-box corners of each moving body projected')

    # ------------------------------------------------------------------ Shot B (roll-call)
    def plan_rollcall(self, nid, tl):
        nd = self.nodes[nid]
        cfg, fps = self.cfg, self.cfg['fps']
        groups = []
        child_members = {}  # every child (copies too) is excluded from the loose parts
        for c in nd['children']:
            child_members[c] = set(self.nodes[c]['members'])
        direct = [b for b in tl['motion']['tracks'] if not any(b in m for m in child_members.values())]
        byv = {}
        for b in direct:
            # every jig / pin of the node is one roll-call group (hundreds of jig variants would otherwise each get
            # a camera move); product parts are grouped by variant
            key = ('risers' if is_riser(self.bodies[b]) else 'jigs and pins') if self.bodies[b].get('role') == 'tool' else self.bodies[b]['variant']
            byv.setdefault(key, []).append(b)
        for v, bs in byv.items():
            b0 = self.bodies[bs[0]]
            mass = b0.get('mass_g')
            groups.append(dict(kind='variant', key=v, bodies=sorted(bs), count=len(bs), role=b0.get('role'),
                               label='%d x %s%s' % (len(bs), v, (' (temporary supports, not part of the product)' if v == 'risers' else
                                                                 ' (tool / jig, not part of the product)') if b0.get('role') == 'tool' else ''),
                               detail='%s, %s%s' % (b0.get('role') or 'part', b0.get('material') or 'material not stated',
                                                     (', %s g each' % tlm.fmt(mass)) if mass is not None else '')))
        proto = {}
        for c in nd['children']:
            proto.setdefault(self.nodes[c].get('same_as') or c, []).append(c)
        for pc, cs in proto.items():
            mem = sorted(m for m in self.nodes[cs[0]]['members'] if m in tl['motion']['tracks'])
            if not mem:
                continue
            groups.append(dict(kind='subassembly', key=pc, bodies=mem, count=len(cs), role='subassembly',
                               label='%d x sub-assembly %s' % (len(cs), self.nodes[pc]['title']),
                               detail='%d parts each, built once in its own video (%s); %d identical cop%s proven once' % (
                                   len(mem), pc, self.nodes[pc]['copies'], 'y' if self.nodes[pc]['copies'] == 1 else 'ies')))
        if not groups:
            return None
        groups.sort(key=lambda g: (ROLE_ORDER.get(g['role'], 3), g['key']))
        # staging layout: each group a cell (up to roll_show_max copies side by side), cells packed in rows
        cells, x, y, row_h, row_w = [], 0.0, 0.0, 0.0, None
        def pose0(b):
            k = tl['motion']['tracks'][b]
            return kf.sample(k, k[0][0])
        sizes = []
        for g in groups:
            if g['kind'] == 'subassembly':
                show = [g['bodies']]
            else:
                show = [[b] for b in g['bodies'][:cfg['roll_show_max']]]
            items = []
            for unit in show:
                pts = np.concatenate([self.corners(b, *pose0(b)) for b in unit])
                items.append((unit, pts.min(0), pts.max(0)))
            ext = [it[2] - it[1] for it in items]
            gap = max(max(float(e.max()) for e in ext) * 0.25, 2.0)
            w = sum(float(e[0]) for e in ext) + gap * (len(ext) - 1)
            d = max(float(e[1]) for e in ext)
            sizes.append((items, ext, gap, w, d))
        total_w = sum(s[3] for s in sizes)
        row_w = max(max(s[3] for s in sizes), math.sqrt(total_w * max(s[4] for s in sizes)) * 1.6)
        layout = {}
        for g, (items, ext, gap, w, d) in zip(groups, sizes):
            if x > 0 and x + w > row_w:
                x, y, row_h = 0.0, y + row_h, 0.0
            cx = x
            for (unit, lo, hi), e in zip(items, ext):
                off = np.array([cx, y, 0.0]) - lo
                for b in unit:
                    pos, q = pose0(b)
                    layout[b] = (list(np.asarray(pos) + off), q)
                cx += float(e[0]) + gap
            g['cell'] = [[x, y, 0.0], [x + w, y + d, float(max(e[2] for e in ext))]]
            gap_row = max(d * 0.35, 2.0)
            x += w + gap
            row_h = max(row_h, d + gap_row)
        allpts = np.concatenate([self.corners(b, *layout[b]) for b in layout])
        d0 = dr.direction(dr.DEFAULT_AZ, 45.0)
        est = dr.fit(allpts, d0, self.size, self.up)
        cams, overlays, f, checks = [], [], 0, []
        n_est = int(round(cfg['roll_establish_s'] * fps))
        cams += [est] * n_est
        footer = '%s  |  roll-call' % tl['title']
        overlays.append(dict(f0=0, f1=n_est, png=panels.save(panels.rollcall_panel(tl['title'], groups, 0, (cfg['width'], cfg['height']), footer), self.store)))
        prev = est
        for i, g in enumerate(groups):
            pts = np.concatenate([self.corners(b, *layout[b]) for b in layout if any(b in u for u in [g['bodies']])])
            cam = dr.fit(pts, d0, self.size, self.up)
            repeat = g['key'] in self.seen_variants
            self.seen_variants.add(g['key'])
            # the whole roll-call stays within roll_max_s: with many groups each dwell / move is shortened (floor 0.4 s)
            per = max(0.4, min(cfg['roll_move_s'] + cfg['roll_dwell_s'], (cfg['roll_max_s'] - cfg['roll_establish_s']) / max(1, len(groups))))
            scale = per / (cfg['roll_move_s'] + cfg['roll_dwell_s'])
            nm = max(1, int(round(cfg['roll_move_s'] * scale * fps)))
            nd_ = max(1, int(round((cfg['roll_repeat_dwell_s'] if repeat else cfg['roll_dwell_s']) * scale * fps)))
            f0 = len(cams)
            cams += [dr.blend_cam(prev, cam, (k + 1) / nm) for k in range(nm)]
            cams += [cam] * nd_
            r = dr.check_frame(cam, pts, pts, self.size, self.up)
            checks.append(dict(group=g['label'], ok=r['ok'], span=round(r['span'], 3), repeat=repeat))
            overlays.append(dict(f0=f0, f1=len(cams), png=panels.save(panels.rollcall_panel(tl['title'], groups, i + 1, (cfg['width'], cfg['height']), footer), self.store)))
            prev = cam
        state = {b: (True, layout[b][0], layout[b][1], (ap.RISER if is_riser(self.bodies[b]) else ap.TOOL) if self.bodies[b].get('role') == 'tool'
                     else self.colour[b]) for b in layout}
        states = [state] * len(cams)
        job = self.frames_job(states, cams, overlays, [len(cams) - 1], dict(node=nid, segment='rollcall', kind='rollcall'),
                              ground_z=float(allpts[:, 2].min()) if self.ground_z is not None else None)
        return dict(kind='rollcall', id=nid + ':rollcall', job=job, last_cam=prev,
                    shot=dict(type='B-rollcall', groups=[{k: v for k, v in g.items() if k not in ('bodies',)} for g in groups],
                              guarantee=dict(ok=all(c['ok'] for c in checks), groups=checks,
                                             method='each group framed with the safe area; span checked on its dwell camera')))

    # ------------------------------------------------------------------ all
    def plan(self, only=None):
        out = {}
        for nid in self.nodes:
            if not self.nodes[nid].get('same_as') and (only is None or nid in only):
                out[nid] = self.plan_node(nid)
        return out
