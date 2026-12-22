"""
@cross-cutting
@module polariFiles.jinja_script

jinja-script (Isle-Mesh embed-jinja; Polari's port: suite pol-build/embed-jinja-file-processor.sh + render.py) for the
framework, in Python: the framework cannot call the suite's bash. An ANNOTATED WORKING FILE is the source of truth: an
ordinary file of its kind (compose YAML, MJCF XML ...) that carries Jinja logic inside its own native comments, so the
file stays valid as it is. extract() turns it into a Jinja2 template exactly as the bash processor does (the selftest
compares the two byte for byte); render() renders it with pol-build's settings.

Comment schema by file name (the processor's lists):
  hash   *.py *.sh Dockerfile(.*) docker-compose(.*) *.yml *.yaml *.env *.ini *.conf *.txt (and anything else)
         blocks '# jinja-start' .. '# jinja-end' (also start-jinja / end-jinja; case and spaces ignored);
         inside: '##' lines dropped (author notes), ONE leading '# ' stripped (indent kept)
  slash  *.js *.ts *.java *.go *.c *.cpp *.h *.hpp *.proto: '// jinja-start' .. '// jinja-end'; '///' dropped; '// '
  tag    *.html *.htm *.xml *.vue *.svelte: a line holding '<!-- jinja-start -->' / '<!-- jinja-end -->' opens / closes;
         inside: a line holding '<!-- ##' is dropped; a line that is wholly '<!-- # X -->' becomes X (its indent kept)
Every other line passes through unchanged; each output line ends in one newline.

Polari's notation for variations (BUILD_SYSTEM_PLAN): every conditional branch carries a '## variation: <name>' author
line (stripped from the template, kept in the source).

  extract(text, filename) -> template text           schema_for(filename) -> 'hash' | 'slash' | 'tag'
  has_markers(text, filename) -> bool                render(template_text, ctx, sandboxed=False) -> text

A template that reaches the renderer through DATA (a row naming it, an upload) is rendered SANDBOXED
(jinja2.sandbox.SandboxedEnvironment: no attribute access to Python internals), because a Jinja2 template can
otherwise run code; repository build files may use the plain environment, as pol-build does.
"""
import fnmatch
import hashlib
import os
import re

import jinja2
import jinja2.sandbox

HASH_FILE_TYPES = ('*.py', '*.sh', 'Dockerfile', 'Dockerfile.*', 'docker-compose', 'docker-compose.*', '*.yml', '*.yaml',
                   '*.env', '*.ini', '*.conf', '*.txt')
SLASH_FILE_TYPES = ('*.js', '*.ts', '*.java', '*.go', '*.c', '*.cpp', '*.h', '*.hpp', '*.proto')
TAG_FILE_TYPES = ('*.html', '*.htm', '*.xml', '*.vue', '*.svelte')

_TAG_START = re.compile(r'<!--\s*(start-jinja|jinja-start)\s*-->')
_TAG_END = re.compile(r'<!--\s*(end-jinja|jinja-end)\s*-->')
_TAG_NOTE = re.compile(r'<!--\s*##')
_TAG_LINE = re.compile(r'^(\s*)<!--\s*#\s*(.*)\s*-->\s*$')
_HASH_LINE = re.compile(r'^(\s*)# (.*)$')
_SLASH_LINE = re.compile(r'^(\s*)// (.*)$')


def _match(name, globs):
    for g in globs:
        if any(c in g for c in '*?['):
            if fnmatch.fnmatchcase(name, g):
                return True
        elif name == g or name.rsplit('.', 1)[-1] == g:
            return True
    return False


def schema_for(filename):
    name = os.path.basename(filename)
    if _match(name, SLASH_FILE_TYPES):
        return 'slash'
    if _match(name, TAG_FILE_TYPES):
        return 'tag'
    return 'hash'


def _norm(line):
    return ''.join(line.lower().split())


def has_markers(text, filename):
    """the detector's question: does this file carry a jinja-start marker of its schema?"""
    sc = schema_for(filename)
    for line in text.splitlines():
        if sc == 'tag':
            if re.search(r'<!--\s*(start-jinja|jinja-start)\s*-->', line, re.I):
                return True
        elif _norm(line) in (('#start-jinja', '#jinja-start') if sc == 'hash' else ('//start-jinja', '//jinja-start')):
            return True
    return False


def extract(text, filename):
    """The template of an annotated working file (module doc), as embed-jinja-file-processor.sh writes it."""
    sc = schema_for(filename)
    inside, out = False, []
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()                              # the file's final newline ends its last line
    for line in lines:
        if sc in ('hash', 'slash'):
            p = '#' if sc == 'hash' else '//'
            n = _norm(line)
            if n in (p + 'start-jinja', p + 'jinja-start'):
                inside = True
                continue
            if n in (p + 'end-jinja', p + 'jinja-end'):
                inside = False
                continue
            if inside:
                if re.match(r'^\s*' + ('##' if sc == 'hash' else '///'), line):
                    continue
                m = (_HASH_LINE if sc == 'hash' else _SLASH_LINE).match(line)
                out.append(m.group(1) + m.group(2) if m else line)
            else:
                out.append(line)
            continue
        if _TAG_START.search(line):
            inside = True
            continue
        if _TAG_END.search(line):
            inside = False
            continue
        if inside:
            if _TAG_NOTE.search(line):
                continue
            m = _TAG_LINE.match(line)
            out.append(m.group(1) + m.group(2) if m else line)
        else:
            out.append(line)
    return ''.join(x + '\n' for x in out)


def environment(loader=None, sandboxed=False):
    """pol-build render.py's Jinja2 settings (StrictUndefined: a missing key fails by name); sandboxed for data"""
    cls = jinja2.sandbox.SandboxedEnvironment if sandboxed else jinja2.Environment
    return cls(loader=loader, trim_blocks=True, lstrip_blocks=False, keep_trailing_newline=True,
               undefined=jinja2.StrictUndefined, autoescape=False)


def render(template_text, ctx, sandboxed=False):
    """the template rendered over ctx; a key the template needs and ctx lacks raises jinja2.UndefinedError; a
    sandboxed render that reaches for Python internals raises jinja2.exceptions.SecurityError"""
    return environment(sandboxed=sandboxed).from_string(template_text).render(**ctx)


def sha256(text):
    return hashlib.sha256(text.encode() if isinstance(text, str) else text).hexdigest()


def provenance():
    return dict(template_generator='jinja2 %s' % jinja2.__version__, processor='polariFiles.jinja_script (a port of '
                'pol-build/embed-jinja-file-processor.sh, byte-checked)')
