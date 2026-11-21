"""First-class commanded motion for an assembly approach, never a solver result."""
from dataclasses import dataclass
import math
from . import rail_carriage_interface as interface
from .checklist import digest
from .process import require

SCHEMA = 'polari.prescribed-motion.v1'


@dataclass(frozen=True)
class PrescribedMotion:
    name: str
    interface_revision: str
    workflow_step_ref: str
    plan_sha256: str
    moving_instance_ref: str
    fixed_instance_ref: str
    # (seconds, commanded rail-local displacement in mm); holds repeat q.
    waypoints: tuple
    study_interval_mm: tuple
    time_law: str = 'smoothstep'

    def validate(self, definition, plan):
        interface.validate(definition)
        require(self.interface_revision == definition['revision'], 'stale interface revision')
        require(self.plan_sha256 == digest(plan), 'stale workflow plan')
        require(self.workflow_step_ref in {s['id'] for s in plan['steps']}, 'unknown workflow step')
        m = definition['slider']['source_measurement']
        require(self.moving_instance_ref == m['carriage']['instance_ref'] and
                self.fixed_instance_ref == m['rail']['instance_ref'], 'motion identity mismatch')
        require(self.name and self.time_law == 'smoothstep', 'unsupported command time law')
        lo, hi = self.study_interval_mm
        bounds = definition['slider']['axial_containment_interval_mm']
        require(all(math.isfinite(x) for x in (lo, hi)) and bounds[0] <= lo <= hi <= bounds[1],
                'study interval outside geometric containment')
        require(len(self.waypoints) >= 2 and self.waypoints[0][0] == 0, 'time sequence must start at zero')
        previous = -1
        for t, q in self.waypoints:
            require(all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in (t, q)), 'finite times/displacements required')
            require(t > previous and lo <= q <= hi, 'unordered times or command outside study interval')
            previous = t
        return self

    def displacement(self, seconds):
        require(isinstance(seconds, (float, int)) and math.isfinite(seconds) and
                0 <= seconds <= self.waypoints[-1][0], 'time outside prescribed motion')
        for (ta, qa), (tb, qb) in zip(self.waypoints, self.waypoints[1:]):
            if seconds <= tb:
                u = (seconds - ta) / (tb - ta)
                return qa + (qb - qa) * u * u * (3 - 2 * u)
        return self.waypoints[-1][1]

    def evaluate(self, definition, plan, seconds):
        self.validate(definition, plan)
        q = self.displacement(seconds)
        return {'q_mm': q, 'moving_world_matrix': interface.pose(definition, q),
                'evaluation_kind': 'prescribed-motion', 'solver_result': False}

    def record(self):
        return {'schema': SCHEMA, 'object_type': 'PrescribedMotion', 'name': self.name,
                'interface_revision': self.interface_revision, 'workflow_step_ref': self.workflow_step_ref,
                'plan_sha256': self.plan_sha256, 'moving_instance_ref': self.moving_instance_ref,
                'fixed_instance_ref': self.fixed_instance_ref, 'waypoints': [list(p) for p in self.waypoints],
                'study_interval_mm': list(self.study_interval_mm), 'time_law': self.time_law,
                'coordinate_rule': 'T_C(q)=T_R*TransZ(q)*inverse(T_R)*T_C(0)',
                'units': {'time': 's', 'displacement': 'mm'},
                'operating_limits_mm': None, 'simulation_result_ref': None,
                'qualifies_physical_step_completion': False}

    @classmethod
    def from_record(cls, data):
        require(data['schema'] == SCHEMA and data['object_type'] == 'PrescribedMotion', 'not a prescribed motion object')
        obj = cls(**{k: data[k] for k in ('name', 'interface_revision', 'workflow_step_ref', 'plan_sha256',
                                        'moving_instance_ref', 'fixed_instance_ref', 'time_law')},
                  waypoints=tuple(tuple(p) for p in data['waypoints']), study_interval_mm=tuple(data['study_interval_mm']))
        require(obj.record() == data, 'prescribed motion cannot be relabeled as physical simulation')
        return obj


def validate_approach(approach, motions, plan):
    """A review approach references commanded motions without physical effects."""
    require(approach['schema'] == 'polari.assembly-approach.v1' and approach['motion_type'] == 'PrescribedMotion',
            'unsupported assembly approach')
    require(approach['plan_sha256'] == digest(plan), 'stale approach plan')
    require(approach['workflow_step_ref'] in {s['id'] for s in plan['steps']}, 'unknown approach workflow step')
    refs = approach['motion_refs']
    require(bool(refs) and len(refs) == len(set(refs)), 'unique motion references required')
    by_name = {m.name: m for m in motions}
    require(len(by_name) == len(motions) and set(refs) <= set(by_name), 'missing or duplicate motion objects')
    require(all(by_name[r].workflow_step_ref == approach['workflow_step_ref'] and
                by_name[r].plan_sha256 == approach['plan_sha256'] for r in refs), 'approach/motion workflow mismatch')
    require(approach['physical_step_completion_effects'] == {} and approach['simulation_result_refs'] == [],
            'prescribed review does not produce physical effects or simulation evidence')
    return approach
