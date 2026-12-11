"""@module jig_generation.objects.jig._shared - vocabularies the jig rows share (arc jgn).

A jig is a temporary tool part generated from math definitions (D-plw-14: "we already have defined autogeneratable
jigs ... as math definitions we should continue to build on"). Every jig strategy has a hand route and a machine route
(D-plw-12: "possible by hand with a jig as well as by a machine with a jig"). Knob values are stated knobs unless a row
says otherwise; a knob change makes a new knob-set version and so new design hashes.
"""
import json

STAGES = ('load', 'fasten', 'fold', 'join', 'merge', 'place', 'thread', 'support')
#: what holds a jig or a part during assembly (Dustin 2026-12-10: jigs must clamp to a table or a stand; the stands that
#: prop things up belong with the jigs)
SUPPORT_KINDS = ('bench', 'sawhorse', 'assembly-stand', 'roller-stand')
MOUNT_KINDS = ('clamp-edge', 'bolt-pattern', 'dog-holes', 't-track')
ROUTES = ('hand', 'machine')
#: how far a strategy is: 'built' = its generator exists and is proven on a build; 'designed' = generator exists, not
#: yet used on a build; 'not-built' = a named gap; 'no-jig' = the strategy is to use no jig (friction fallback)
BUILD_STATUSES = ('built', 'designed', 'not-built', 'no-jig')
VERDICTS = ('fails', 'refused', 'unknown', 'needs-check', 'passes')
PROV = 'jgn-1'


def loads(text, default):
    """lenient JSON: '' / None / garbage -> default."""
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text or '')
    except (TypeError, ValueError):
        return default
