"""Register generated part definitions and build a draft for the ordinary Assembly Bench compiler."""

import math
import hashlib
import json
from .bench_catalog import Catalog, part_feature
from .bench_design import compile_design, process_plan


def revision(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()[:20]


class ParametricAssembly:
    def __init__(self, name, title):
        self.design = dict(id=name, name=title, parts=[], steps=[])
        self.variants = {}
        self.interfaces = {}

    def part(
        self,
        occurrence,
        family,
        dimensions,
        source,
        placement=(0, 0, 0),
        existing=None,
        rotation_deg=0,
    ):
        part = existing or family + "~" + revision([source, dimensions])
        if not existing:
            self.variants[part] = dict(
                family=family, dimensions=dimensions, source=source
            )
        angle = math.radians(rotation_deg) / 2
        pose = dict(
            origin=list(placement), rotation=[math.cos(angle), 0, 0, math.sin(angle)]
        )
        self.design["parts"].append(dict(id=occurrence, part=part, placement=pose))
        return part

    def feature(self, variant, tag, kind, key, role):
        feature = part_feature(variant, tag, kind, key, role)
        self.interfaces[feature["name"]] = feature
        return feature["name"]

    def join(self, name, first, second, method, first_feature, second_feature):
        self.design["steps"].append(
            dict(
                id=name,
                a=first,
                b=second,
                method=method,
                fa=first_feature,
                fb=second_feature,
            )
        )

    def register(self, catalog):
        for part, spec in self.variants.items():
            catalog.add_part(
                part,
                spec["family"].replace("-", " ").capitalize(),
                spec["family"],
                spec["dimensions"],
                spec["source"],
            )
        catalog.features.update(self.interfaces)

    def compile(self, manager=None):
        catalog = Catalog(manager)
        self.register(catalog)
        rows = compile_design(catalog, self.design)
        return dict(design=self.design, objects=rows, process=process_plan(rows))

    def save_copy(self, manager, design_id):
        """Publish the generator's immutable parts and features with the new Bench snapshot."""
        from mech.bench_api import save_design

        catalog = Catalog(manager)
        self.register(catalog)
        definitions = [
            ("MechPartVariant", catalog.parts[part]) for part in self.variants
        ]
        definitions.extend(
            ("MechFeature", feature) for feature in self.interfaces.values()
        )
        design = dict(self.design, id=design_id)
        return dict(design=design, **save_design(catalog, design, 0, definitions, manager=manager))
