"""
@module robot_mounts.robot_mounts_basis

The INDEX of robot_mounts rows.

@consumers robot_mounts.robot_mounts_seed, robot_mounts.custom.mount_map (reads the rows by table), polariServer
"""
from robot_mounts.objects.mounts import (RoboticJointMount, JointMechanicalDriveMount,  # noqa: F401
                                         RoboticCableBoxJointMount, RoboticSwitchedJointMount, RoboticArmState,
                                         SwitchedJointSleeveMechanism, RoboticArmController,
                                         RoboticToolCoupling, RoboticToolHead, RoboticToolStation)

ROBOT_MOUNTS_CLASSES = [RoboticJointMount, JointMechanicalDriveMount, RoboticCableBoxJointMount, RoboticSwitchedJointMount,
                        RoboticArmState, SwitchedJointSleeveMechanism,
                        RoboticArmController, RoboticToolCoupling, RoboticToolHead, RoboticToolStation]
