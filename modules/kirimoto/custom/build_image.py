"""
@module kirimoto.custom.build_image

Build the Kiri:Moto image from the pinned commit: refuses while the pin is
'<PIN ME>'. Returns (command, refusals) — the caller (pol / Jenkins) runs it.
Also the two images `printing_suite.custom.slicers` slices in: the Kiri:Moto runner
(the image above plus what slicing with no screen needs) and PrusaSlicer.
"""
import os

from kirimoto.kirimoto_basis import KIRIMOTO_UPSTREAM, KIRIMOTO_IMAGE, KIRIMOTO_RUNNER_IMAGE, PRUSASLICER_UPSTREAM, PRUSASLICER_IMAGE


def build_command():
    if KIRIMOTO_UPSTREAM['commit'] == '<PIN ME>':
        return [], ['kirimoto upstream commit is <PIN ME> — pin it in kirimoto_basis.KIRIMOTO_UPSTREAM after the licence gate']
    here = os.path.dirname(os.path.abspath(__file__))
    return ['docker', 'build', '--build-arg', 'KIRIMOTO_COMMIT=%s' % KIRIMOTO_UPSTREAM['commit'], '-t', KIRIMOTO_IMAGE, here], []


def runner_build_command():
    """The runner image on top of the built Kiri:Moto image (build that one first)."""
    command, refusals = build_command()
    if refusals:
        return [], refusals
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'runner')
    return ['docker', 'build', '--build-arg', 'KIRIMOTO_IMAGE=%s' % KIRIMOTO_IMAGE, '-t', KIRIMOTO_RUNNER_IMAGE, here], []


def prusaslicer_build_command():
    """The PrusaSlicer image from the distribution's own package (a download from the distribution's mirrors)."""
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'prusaslicer')
    return ['docker', 'build', '--build-arg', 'PRUSASLICER_VERSION=%s' % PRUSASLICER_UPSTREAM['version'], '-t', PRUSASLICER_IMAGE, here], []
