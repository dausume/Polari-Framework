"""
@module robot_mounts.objects.mounts.RoboticArmController

Row class RoboticArmController of the robot_mounts module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class RoboticArmController(treeObject):
    """What it is: ONE WAY OF CONTROLLING AN ARM FOR ONE KIND OF TASK (Dustin 2026-12-28): which axes it commands,
    which traditional loop design each of them runs, the ACTIONS it offers, and the state that is its own. Several
    such rows for one arm are swapped at run time (a precise small-move controller, a shoulder-only one, a
    three-joint one); a row whose scope is every axis and that offers every action is the single large controller
    they are compared with. The arm's state (RoboticArmState: what is sensed, where each joint is against where it is
    wanted) is the SAME object under every controller; only this changes.

    Fields: `arm_ref` the arm. `axes_json` the axes it commands, a list; the others are left as they stand.
    `designs_json` {axis: ControlDesign name}: the loop design each of its axes runs while it is active.
    `rates_json` {axis: the most that axis's setpoint may move per second, in its loop's unit} and
    `tolerance_json` {axis: how close counts as there}: this controller's way of moving.
    `actions_json` a list of defined actions, each: `name`, `description`, `params` {param: {unit, lo, hi}},
    `moves` {axis: {param: loop units per unit of that param}} (a linear map: the change of each axis's desired
    place), optionally `valid_at` {axis: [lo, hi]} (the part of the travel where that map holds; outside it the action
    is refused), optionally `adds` {state key: param} and `source` (where the map came from: every action states it).
    `state_json` {key: {unit, value, description}}: the state that is this controller's own, with its starting
    values; it is kept while another controller is active and given back when this one returns.
    `source` says where the row's numbers came from.

    Related concepts: RoboticArmState, RoboticJointMount; controlspace.ControlDesign;
    robot_mounts.custom.arm_controllers (reading, switching, turning an action into goals).
    """

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', arm_ref: str = '', axes_json: str = '[]',
                 designs_json: str = '{}', rates_json: str = '{}', tolerance_json: str = '{}', actions_json: str = '[]',
                 state_json: str = '{}', source: str = '', notes: str = '', is_prior: bool = False,
                 provenance_id: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.arm_ref = arm_ref
        self.axes_json = axes_json
        self.designs_json = designs_json
        self.rates_json = rates_json
        self.tolerance_json = tolerance_json
        self.actions_json = actions_json
        self.state_json = state_json
        self.source = source
        self.notes = notes
        self.is_prior = is_prior
        self.provenance_id = provenance_id
