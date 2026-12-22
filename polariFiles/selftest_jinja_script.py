"""
selftest for polariFiles.jinja_script: hand-written expected templates, then BYTE PARITY with the suite's
pol-build/embed-jinja-file-processor.sh (the bash processor it ports) on a corpus of awkward lines in all three comment
schemas. The bash processor is found at $POL_BUILD_DIR, else ../pol-build beside the framework's suite checkout; when
neither exists the parity part is reported NOT RUN, never passed.

  PYTHONPATH=.:modules python3 -m polariFiles.selftest_jinja_script
"""
import os
import subprocess
import sys
import tempfile

import jinja2

from polariFiles import jinja_script as js

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


MJCF = '''<mujoco model="demo">
  <!-- a plain comment stays -->
  <worldbody>
    <geom name="floor" type="plane" size="1 1 0.1"/>
    <!-- jinja-start -->
    <!-- ## variation: every body of the assembly (author note, stripped) -->
    <!-- # {% for b in bodies %} -->
    <!-- # <body name="{{ b.name }}" pos="{{ b.pos }}"><geom type="box" size="0.01 0.01 0.01"/></body> -->
    <!-- # {% endfor %} -->
    <!-- jinja-end -->
  </worldbody>
</mujoco>
'''
MJCF_T = '''<mujoco model="demo">
  <!-- a plain comment stays -->
  <worldbody>
    <geom name="floor" type="plane" size="1 1 0.1"/>
    {% for b in bodies %} 
    <body name="{{ b.name }}" pos="{{ b.pos }}"><geom type="box" size="0.01 0.01 0.01"/></body> 
    {% endfor %} 
  </worldbody>
</mujoco>
'''
# (the space before each '-->' stays at the line's end: the bash processor keeps it, so the port does; checked below)
print('== the tag schema (MJCF) ==')
check('schema by name: .xml -> tag, .yml -> hash, .ts -> slash, Dockerfile.dev -> hash, unknown -> hash',
      [js.schema_for(n) for n in ('w.xml', 'c.yml', 'a.ts', 'Dockerfile.dev', 'x.weird')] == ['tag', 'hash', 'slash', 'hash', 'hash'])
t = js.extract(MJCF, 'scene.xml')
check('an annotated MJCF becomes its template: markers and author notes gone, logic surfaced with its indent, every '
      'other line as it was', t == MJCF_T, extra=repr(t))
check('the annotated file itself is valid XML as it stands (MuJoCo would load it: comments are ignored)',
      __import__('xml.etree.ElementTree', fromlist=['x']).fromstring(MJCF).tag == 'mujoco')
r = js.render(t, dict(bodies=[dict(name='a', pos='0 0 0.1'), dict(name='b', pos='0 0 0.2')]))
check('it renders: two bodies, trim_blocks removes the {% %} lines',
      r.count('<body ') == 2 and '{%' not in r and 'pos="0 0 0.2"' in r and r.endswith('</mujoco>\n'))
try:
    js.render(t, {})
    strict = False
except jinja2.UndefinedError as e:
    strict = 'bodies' in str(e)
check('StrictUndefined: a context key the template needs and was not given fails by name (bodies)', strict)
try:
    js.render("{{ ''.__class__.__mro__[1].__subclasses__() }}", {}, sandboxed=True)
    sand = False
except jinja2.exceptions.SecurityError:
    sand = True
check('a sandboxed render refuses a template reaching for Python internals (SecurityError); the same template '
      'renders the MJCF above unchanged when sandboxed',
      sand and js.render(t, dict(bodies=[dict(name='a', pos='0 0 0.1'), dict(name='b', pos='0 0 0.2')]), sandboxed=True) == r)
check('has_markers finds the tag start (case-insensitive, like the detector) and nothing in a plain file',
      js.has_markers(MJCF.replace('jinja-start', 'JINJA-START'), 'w.xml') and not js.has_markers('<a/>\n', 'w.xml'))

print('\n== parity with pol-build/embed-jinja-file-processor.sh ==')
CORPUS = {
    'svc.yml': '''services:
  # jinja-start
  ## variation: dev | lan
  # {% if dev %}
  #   ports: ["127.0.0.1:{{ p }}:{{ p }}"]
  #not-stripped-no-space
  plain inside
	# tab-indented
  # {% endif %}
  #  Jinja-End
after: 1''',
    'a.ts': '''const a = 1;
// Start-Jinja
/// note
// {% if x %}export const x = {{ x }};{% endif %}
//no space
   // indented
// jinja-end
''',
    'w.xml': '''<mujoco>
<!-- jinja-start -->
  <!--##note-->
  <!-- # {% for g in gs %} -->
    <!--#<geom name="{{ g }}"/>-->
  <!-- #   spaced inside   -->
  <!-- # a --> trailing text
  <geom name="plain-inside"/>
  <!-- # {% endfor %} -->
<!--   end-jinja   -->
<!-- # outside stays -->
</mujoco>''',
    'Dockerfile.dev': '''FROM x
# jinja-start
# RUN echo {{ v }}
# jinja-end
''',
    'page.html': '<p>\n<!-- jinja-start --><!-- # {{ x }} -->\n<!-- # {{ y }} -->\n<!-- jinja-end -->\n</p>\n',
}
here = os.path.dirname(os.path.abspath(__file__))
cands = [os.environ.get('POL_BUILD_DIR', ''), os.path.normpath(os.path.join(here, '..', '..', 'pol-build')),
         os.path.expanduser('~/work/suite-holiday/pol-build'), os.path.expanduser('~/polari-suite/pol-build')]
proc = next((os.path.join(c, 'embed-jinja-file-processor.sh') for c in cands
             if c and os.path.exists(os.path.join(c, 'embed-jinja-file-processor.sh'))), None)
if not proc:
    print('NOT RUN: pol-build/embed-jinja-file-processor.sh not found (set POL_BUILD_DIR)')
else:
    d = tempfile.mkdtemp()
    bad = []
    for name, text in CORPUS.items():
        with open(os.path.join(d, name), 'w') as f:
            f.write(text)
        subprocess.run(['bash', proc, d, os.path.join(d, name)], check=True, capture_output=True)
        with open(os.path.join(d, 'jinja-templates', name + '.j2')) as f:
            want = f.read()
        got = js.extract(text, name)
        if got != want:
            bad.append((name, want, got))
    check('byte parity with the bash processor (%s) on %d awkward files, all three schemas' % (proc, len(CORPUS)),
          not bad, extra='; '.join('%s: bash %r vs python %r' % b for b in bad[:2]))

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
