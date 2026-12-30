"""
@module mech_pulleys.objects.wire.MechWireFeed

Row class MechWireFeed of the mech_pulleys module, one class per file. Arc mpl (Dustin 2026-12-29: "the loom itself
should be able to be mounted on the gantry so we do not have weight and threaded over a pulley system ... with the
ability to cut the wire and strip it when needed"; "a kind of arm attachement or series of arm attachements that get
composed"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechWireFeed(treeObject):
    """A WIRE FED FROM THE GANTRY ALONG AN ARM TO ITS END: the spool and its feed rest on the gantry, so the arm
    carries only the wire in transit and the guides; the wire is led over idlers at the bends and through eyelets at
    the twists to a guide at the end, where composed attachments (robot_mounts heads) place, cut and strip it. Holds
    the line as laid out, how its length in the arm changes with the pose (what the gantry side must take up and
    give), the bends it is led round against what the wire stands, and the stations still to be designed."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', arm_ref='', routing_ref='', wire_ref='',
                 wire_diameter_mm=None, knobs_json='{}', line_json='{}', check_json='{}', stations_json='[]', gantry_json='{}',
                 sample_set_ref='', status='', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.description = description
        self.arm_ref = arm_ref
        #: the MechPulleyRouting that laid the line out, with the knob values used.
        self.routing_ref = routing_ref
        self.knobs_json = knobs_json
        #: the MechWireKind fed and its diameter.
        self.wire_ref = wire_ref
        self.wire_diameter_mm = wire_diameter_mm
        #: the line: its start on the gantry, every idler and eyelet, its end guide.
        self.line_json = line_json
        #: {poses, poses_valid, length in the arm, take-up, wraps, bend radius against the wire}.
        self.check_json = check_json
        #: [{station, place 'gantry' | 'end of arm', status, note}]: spool, feed, take-up, cutter, stripper.
        self.stations_json = stations_json
        #: the gantry stations sized for this feed (mech-wire-feed-gantry).
        self.gantry_json = gantry_json
        self.sample_set_ref = sample_set_ref
        #: 'valid' | 'not-valid' (the line at every pose); the bend judgement is in check_json.
        self.status = status
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
