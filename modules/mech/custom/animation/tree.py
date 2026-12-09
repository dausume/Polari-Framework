"""
@module mech.custom.animation.tree

Run a motion script end to end into the per-node directory tree, and aggregate any selection of it.

Layout (outside the repo):
  <out>/store/{meshes,assets,jobs,results}/      content-addressed; shared by every run and every host
  <out>/<assembly>@<rev12>/index.json             the tree: nodes, parents, children, instances, videos
  <out>/<assembly>@<rev12>/node.json + video.mp4 + segments/NN-<kind>-<id>.mp4 + stills/    (root node)
  <out>/<assembly>@<rev12>/children/<child>/...   the same per sub-assembly, recursively
A node's video holds only its own segments. A node whose segment jobs are unchanged (node hash = sha256 of its
ordered job ids) is not rebuilt; a segment whose job already has a verified result is not rendered.
"""
import datetime
import hashlib
import json
import os
import shutil
from pathlib import Path

from mech.custom.animation import mp4
from mech.custom.animation import panels
from mech.custom.animation import script as sc
from mech.custom.animation import timeline as tlm
from mech.custom.animation.executor import LocalExecutor, result_dir, run_jobs, blender_path
from mech.custom.animation.plan import Planner, canon

DEFAULT_OUT = Path('/tmp/claude-1000/-home-dausume/25cc2314-3f48-4e1c-81e6-8d3daa50155b/scratchpad/animation')


class AggregateError(ValueError):
    def __init__(self, code, detail=''):
        self.code = code
        super().__init__('%s: %s' % (code, detail) if detail else code)


def _link(src, dst):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def safe(x):
    return str(x).replace('/', '_').replace(':', '-').replace('\\', '_')


def node_dirs(nodes, root):
    out = {}

    def walk(nid, d):
        out[nid] = d
        for c in nodes[nid]['children']:
            if not nodes[c].get('same_as'):
                walk(c, d / 'children' / safe(c))
    walk('main', Path(root))
    return out


def run(script_path, out_root=None, settings=None, workers=2, blender=None, manager=None, executor=None, only_nodes=None):
    """Plan, render missing segments, assemble node videos. Returns the index dict."""
    s, folder = sc.load(script_path)
    out_root = Path(out_root or DEFAULT_OUT)
    pl = Planner(s, folder, out_root, settings, script_path=script_path, manager=manager)
    plan = pl.plan(only_nodes)
    rev = str(s.get('revision') or 'norev')[:12]
    root = out_root / ('%s@%s' % (s['assembly'], rev))
    dirs = node_dirs(pl.nodes, root)
    jobs = [seg['job'] for nd in plan.values() for seg in nd['segments']]
    if executor is None:
        if not blender_path(blender, manager=manager):
            from resources.custom.tool_lookup import not_here
            raise RuntimeError(('Blender not found at %s. ' % blender if blender else '') + not_here('blender'))
        executor = LocalExecutor(pl.store, workers=workers, blender=blender, manager=manager)
    rr = run_jobs(pl.store, jobs, executor)
    if rr['failed']:
        raise RuntimeError('render jobs failed: %s' % rr['failed'])
    built, reused = [], []
    for nid, nd in plan.items():
        d = dirs[nid]
        h = hashlib.sha256(canon([seg['job'] for seg in nd['segments']]).encode()).hexdigest()
        old = d / 'node.json'
        if old.exists() and (d / 'video.mp4').exists():
            try:
                o = json.loads(old.read_text())
                if o.get('node_sha256') == h and mp4.sha(d / 'video.mp4') == o.get('video', {}).get('sha256'):
                    reused.append(nid)
                    continue
            except ValueError:
                pass
        segdir = d / 'segments'
        if segdir.exists():
            shutil.rmtree(segdir)
        if (d / 'stills').exists():
            shutil.rmtree(d / 'stills')                # stills of an earlier render of this node must not linger
        (d / 'stills').mkdir(parents=True, exist_ok=True)
        seg_files, seg_meta = [], []
        for i, seg in enumerate(nd['segments']):
            rd = result_dir(pl.store, seg['job'])
            name = '%02d-%s-%s.mp4' % (i, seg['kind'], safe(seg['id']))
            _link(rd / 'segment.mp4', segdir / name)
            res = json.loads((rd / 'result.json').read_text())
            for k in res['files']:
                if k.startswith('stills/'):
                    _link(rd / k, d / 'stills' / ('%02d-%s%s.png' % (i, safe(seg['id']), '' if len(res['files']) <= 2 else '-' + k.split('_')[-1][:-4])))
            inf = mp4.info(segdir / name)
            seg_files.append(segdir / name)
            seg_meta.append(dict({k: v for k, v in seg.items() if k not in ('last_cam',)}, file='segments/' + name,
                                 frames=inf['n_frames'], duration_s=inf['duration_s'], bytes=inf['bytes'],
                                 render=rr['stats'].get(seg['job'], dict(reused=True)), result_sha256=res['files']['segment.mp4']['sha256']))
        vinfo = mp4.concat(seg_files, d / 'video.mp4')
        node = dict(schema='assembly-animation-node/1', id=nid, title=nd['title'], parent=nd['parent'], children=nd['children'],
                    copies=nd['copies'], instances=nd['instances'], members=nd['members'], steps=nd['steps'], grade=nd['grade'],
                    node_sha256=h, settings=pl.cfg, timeline=nd['timeline'], segments=seg_meta,
                    video=dict(vinfo, file='video.mp4', sha256=mp4.sha(d / 'video.mp4')),
                    fonts=panels.font_sha(), display_note='display meshes only; proofs are on the B-rep solids')
        (d / 'node.json').write_text(json.dumps(node, indent=1, default=str))
        # the same timeline the video was rendered from, for an interactive player (keys: [t, x, y, z, qw, qx, qy, qz])
        (d / 'timeline.json').write_text(json.dumps(nd['_tl'], separators=(',', ':'), default=str))
        built.append(nid)
    # a node directory left from an earlier version of the script (no longer in the tree) is removed
    keep = {Path(p).resolve() for p in dirs.values()}
    for p in sorted(root.rglob('node.json'), key=lambda q: len(q.parts)):
        if p.exists() and p.parent.resolve() not in keep:
            shutil.rmtree(p.parent)
    index = dict(schema='assembly-animation-index/1', assembly=s['assembly'], revision=s.get('revision'), script=str(script_path),
                 root=str(root), store=str(pl.store), nodes={nid: dict(dir=str(dirs[nid].relative_to(root)) or '.', title=pl.nodes[nid]['title'],
                                                                         parent=pl.nodes[nid]['parent'], children=pl.nodes[nid]['children'],
                                                                         copies=pl.nodes[nid]['copies'], instances=pl.nodes[nid]['instances'],
                                                                         steps=pl.nodes[nid]['steps']) for nid in plan},
                 same_as={nid: dict(video_of=n['same_as'], steps_not_rendered=n['steps'], parent=n['parent'])
                          for nid, n in pl.nodes.items() if n.get('same_as')},
                 order=dfs_order(pl.nodes, s), nodes_built=built, nodes_reused=reused,
                 jobs=dict(total=len(set(jobs)), rendered=len(rr['rendered']), reused=len(rr['reused']), wall_s=rr['wall_s']),
                 render_stats=rr['stats'], settings=pl.cfg)
    (root / 'index.json').write_text(json.dumps(index, indent=1, default=str))
    return index


def dfs_order(nodes, s):
    """Children before parents; children in the order their parent first uses them (else by first step seq)."""
    first = {}
    for st in sorted(s['steps'], key=lambda x: x['seq']):
        for m in st.get('moved_subassemblies') or []:
            first.setdefault(m, st['seq'])
        nid = tlm.step_home(st, s)
        first.setdefault(nid, st['seq'])
    out = []

    def walk(nid):
        for c in sorted(nodes[nid]['children'], key=lambda c: first.get(c, 1e18)):
            if not nodes[c].get('same_as'):
                walk(c)
        out.append(nid)
    walk('main')
    return out


def aggregate(index_path, out_path, node=None, descendants=True, steps=None, step_range=None, states=None,
              fastening_only=False, title=None, include_rollcall=True, workers=2, blender=None):
    """One video from any selection of the tree, by stream-copy of existing segments; only the generated title and
    summary cards are rendered (two tiny jobs, cached by content). Returns dict(file, info, segments, ...)."""
    root = Path(index_path).parent
    idx = json.loads(Path(index_path).read_text())
    nodes = idx['nodes']
    if node is not None and node not in nodes:
        raise AggregateError('unknown-node', str(node))
    all_steps = {sid: nid for nid, n in nodes.items() for sid in n['steps']}
    if steps is not None:
        for sid in steps:
            if sid not in all_steps:
                raise AggregateError('unknown-step', str(sid))
    order = idx['order']
    if node is not None:
        keep = {node}
        if descendants:
            stack = [node]
            while stack:
                for c in nodes[stack.pop()]['children']:
                    keep.add(c)
                    stack.append(c)
        order = [n for n in order if n in keep]
    seq_of = {}
    picked, files, cards = [], [], []
    for nid in order:
        nj = json.loads((root / nodes[nid]['dir'] / 'node.json').read_text())
        st_segs = [g for g in nj['segments'] if g['kind'] == 'step']

        def wanted(g):
            # a segment may hold several short steps; it is taken when any of its steps is selected
            # (the other steps it carries are reported as extra_steps)
            out = []
            for sid, seq, stt, fa in zip(g.get('steps', [g['id']]), g.get('seqs', [g['seq']]), g.get('states', [g['state']]),
                                         g.get('fastenings', [g.get('fastening')])):
                ok = (steps is None or sid in set(steps)) and (step_range is None or step_range[0] <= seq <= step_range[1]) \
                    and (not states or stt in set(states)) and (not fastening_only or fa)
                if ok:
                    out.append(sid)
            return out
        sel = [g for g in st_segs if wanted(g)]
        if not sel:
            continue
        chap = next(g for g in nj['segments'] if g['kind'] == 'card-title')
        files.append(root / nodes[nid]['dir'] / chap['file'])
        picked.append(dict(node=nid, kind='chapter', file=chap['file']))
        whole = len(sel) == len(st_segs)
        rc = next((g for g in nj['segments'] if g['kind'] == 'rollcall'), None)
        if rc and include_rollcall and whole:
            files.append(root / nodes[nid]['dir'] / rc['file'])
            picked.append(dict(node=nid, kind='rollcall', file=rc['file']))
        for g in sel:
            files.append(root / nodes[nid]['dir'] / g['file'])
            w = wanted(g)
            picked.append(dict(node=nid, kind='step', step=g['id'], steps=w, extra_steps=[x for x in g.get('steps', [g['id']]) if x not in w],
                               seq=g['seq'], state=g['state'], file=g['file']))
        fin = next((g for g in nj['segments'] if g['kind'] == 'final'), None)
        if fin and whole:
            files.append(root / nodes[nid]['dir'] / fin['file'])
            picked.append(dict(node=nid, kind='final', file=fin['file']))
        cards.append((nid, nj['title'], nj['grade'], sum(len(g.get('steps', [1])) for g in sel), [x for g in sel for x in g.get('states', [g['state']])]))
    if not files:
        raise AggregateError('empty-selection')
    # generated cards, rendered as tiny jobs in the same store with the same encoding
    s, folder = sc.load(idx['script'])
    pl = Planner(s, folder, Path(idx['store']).parent, idx['settings'], script_path=idx['script'])
    desc = title or ('Whole assembly' if node is None and steps is None and step_range is None and not states and not fastening_only
                     else 'Selection: ' + ', '.join(filter(None, ['node %s%s' % (node, ' + descendants' if descendants else '') if node else '',
                                                                   'steps %s' % ','.join(map(str, steps)) if steps else '',
                                                                   'seq %s-%s' % tuple(step_range) if step_range else '',
                                                                   'states %s' % ','.join(states) if states else '',
                                                                   'fastening steps' if fastening_only else ''])))
    n_steps = sum(c[3] for c in cards)
    sts = [x for c in cards for x in c[4]]
    tl = [(s['assembly'], 30, True, None), (desc, 18, False, None),
          ('Revision %s   Motion script dated %s' % (str(s.get('revision') or 'none')[:16], pl.script_date), 14, False, panels.MUTED),
          ('Overall grade (script final): %s' % (s['final'].get('grade') or 'not stated'), 18, True,
           {'valid': 'proven', 'provisional': 'provisional', 'invalid': 'failed'}.get(s['final'].get('grade'), 'not-reached')),
          ('%d nodes, %d steps in this video' % (len(cards), n_steps), 15, False, None), ('---', 0, False, None),
          (panels.REPLAY, 14, False, panels.MUTED)]
    sl = [('Summary of this video', 24, True, None),
          ('%d proven, %d provisional, %d failed, %d not reached' % tuple(sts.count(k) for k in ('proven', 'provisional', 'failed', 'not-reached')), 16, False, None)]
    for nid, t, g, k, _ in cards:
        sl.append(('%s: grade %s, %d steps shown' % (t, g, k), 14, False, None))
    ac, ah = {}, 0
    for src in s['steps']:
        js = src.get('jig_selection') if isinstance(src.get('jig_selection'), dict) else None
        if js and str(src.get('operation_kind') or '') == 'jig-fit':
            k = str(js.get('chosen') or 'not stated')
            ac[k] = ac.get(k, 0) + 1
            ah += str(js.get('clamp') or '').lower().startswith('hand')
    if ac:
        sl.append(('Jigs (optional): %s joins; %d of them held by hand.' % (
            ', '.join('%s %d' % (k.replace('-', ' '), v) for k, v in sorted(ac.items(), key=lambda kv: -kv[1])), ah), 15, False, None))
    fin = s['final']
    sl += [('---', 0, False, None), ('Final (script): mobility %s, grade %s' % (fin.get('mobility'), fin.get('grade')), 15, True, None)]
    for c in fin.get('load_checks') or []:
        if isinstance(c, dict):
            from mech.custom.animation.timeline import _check_text
            sl.append((_check_text(c), 13, False, c.get('verdict') if c.get('verdict') in panels.VERDICT_COL else None))
    from mech.custom.animation.timeline import gap_text
    for g in fin.get('gaps') or []:
        sl.append(('? GAP: ' + gap_text(g), 13, False, 'gap'))
    j1 = pl.card_job(tl, pl.cfg['title_s'], dict(node='aggregate', segment='title'))
    j2 = pl.card_job(sl, pl.cfg['summary_s'], dict(node='aggregate', segment='summary'))
    ex = LocalExecutor(pl.store, workers=workers, blender=blender)
    rr = run_jobs(pl.store, [j1, j2], ex)
    if rr['failed']:
        raise AggregateError('card-render-failed', str(rr['failed']))
    files = [result_dir(pl.store, j1) / 'segment.mp4'] + files + [result_dir(pl.store, j2) / 'segment.mp4']
    info = mp4.concat(files, out_path)
    return dict(file=str(out_path), info=info, sha256=mp4.sha(out_path), segments=picked, title=desc,
                cards_rendered=len(rr['rendered']), cards_reused=len(rr['reused']),
                parts=[str(f) for f in files])
