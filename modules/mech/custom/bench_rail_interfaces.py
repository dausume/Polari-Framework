"""Named Voron RC2 rail mount interfaces from the four source mounting reports.

Each triplet identifies the original rail, screw and nut STEP definitions. The
report supplies the bore datums and observed part correspondence. The screw
designation supplies nominal metric dimensions, independently of fitted travel.
"""

import json

REPORT = "voron-rail-mounting-20261121/MOUNTING.json#sha256:6383cbac333640857a0404985c311d84557e1a7add04d14117a9e2d419c8dcad"
RAIL_MOUNTS = (
    (
        (2452827, "22ba88453a817a02388738873b90535c2d980830cda74000aec0b6bf28c7b693"),
        (2452833, "5a3d7978e8828450211ff12aa2f78dac57f31366387bf34382c89a19cf28f465"),
        (2452835, "daa691227a7f778b97f7811fe771a0aa5cd5e24f7e49063f5eebbe4acf86ff20"),
    ),
    (
        (2452837, "0cb6b9bce7525dfed114507cd94ca990e4f0552b66a38a6b9093c971915a7b1e"),
        (2452843, "7087473e8ee4065126e36c7e012ebb15e173d0be29ffe39811d3574bf9116c4d"),
        (2452845, "b48102bbb3827e444a331c3b6c094936ac440a0e7bdbedcf0c4586d0389db7e2"),
    ),
    (
        (2452848, "ae1fbedf30295c634de2dc882d165e1227cf7f46ecf2c2b2c59dda475029fdfe"),
        (2452854, "8255a2663146b79f78a509e03f74e1492a2a9da4aaa03c1795235194963529eb"),
        (2452856, "c277cb410540deae9fd7720e50eda70b12c72742de166812f0227938e3453bd2"),
    ),
    (
        (2452858, "654f3fbc7bf4914829d2c1333347da376be14e10c8c05f4c7b3aebb8f5bbbaf5"),
        (2452864, "8840ff277d618c4378a2b50898540fba034681d3fa59c879afe0348855f9bdc5"),
        (2452866, "53b205d820aa44269f83f1965214fafec2f8d29c828b5826801000114c926620"),
    ),
)


def register_mounts(catalog, source_hashes):
    # Use the same sourced nominal M2 thread dimensions as the native parts catalog.
    nominal = json.loads(catalog.features["iso4762-M2x6:thread"]["dims_json"])
    for group in RAIL_MOUNTS:
        ids = [f"voron-0.2-pd-{pd}" for pd, _ in group]
        if not all(digest in source_hashes.get(part, ()) for part, (_, digest) in zip(ids, group)):
            continue
        rail, screw, nut = ids
        key = f"{rail}:M2-mount"
        for part, role in [(screw, "male"), (nut, "female")]:
            catalog.add_feature(part, "thread", key, role, d=nominal["d"], pitch=nominal["pitch"])
            catalog.features[part + ":thread"].update(
                basis="derived",
                provenance_id=REPORT,
                notes="Source mounting correspondence. Pitch comes from the nominal M2 catalog entry.",
            )
        for index in range(10):
            name = f"{rail}:mount-{index + 1:02}"
            catalog.features[name] = dict(
                name=name,
                variant_ref=rail,
                kind="hole_pattern",
                key=key,
                role="socket",
                origin_json=json.dumps([0, -2.4, 5 + 15 * index]),
                axis_json="[0,1,0]",
                dims_json=json.dumps({"d": 2.4, "count": 1}),
                basis="derived",
                provenance_id=REPORT,
                notes="Rail-local source bore. Mounting pattern and physical installation remain unverified.",
            )
