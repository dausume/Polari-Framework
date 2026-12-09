"""
@module mech.objects.mech_network.MechNetworkSimRun
Row class MechNetworkSimRun of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechNetworkSimRun(treeObject):
    """One TIME-DOMAIN SIMULATION of a mechanical network (arc mns-3): a commanded move of the load, the stepper(s)
    driving the network's state-space model x' = A x + B u through their torque-angle law, limited by the published
    pull-out curve. Kept result (derived, never hand-edited): the move, the summary (following error in full steps,
    lost synchronism, settle time, ringing, joules per move), a decimated time series, and its plot as SVG (svg_text,
    so the page's generic SVG panel lists it)."""

    @treeObjectInit
    def __init__(self, name='', network_ref='', drivetrain_ref='', label='', move_json='{}', summary_json='{}',
                 series_json='{}', verdict='', gaps_json='[]', svg_text='', is_prior=False, provenance_id='', notes='',
                 manager=None):
        self.name = name
        self.network_ref = network_ref
        self.drivetrain_ref = drivetrain_ref
        self.label = label
        #: the commanded move: target node, distance, max speed, acceleration, settle window, knobs
        self.move_json = move_json
        #: results: max following error (full steps), lost sync, final error, settle time, ringing, energy (J)
        self.summary_json = summary_json
        #: decimated series: t, commanded and actual load position, following error, torque, available torque
        self.series_json = series_json
        #: 'follows' | 'follows, rings' | 'loses steps' | 'refused: ...'
        self.verdict = verdict
        self.gaps_json = gaps_json
        self.svg_text = svg_text
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
