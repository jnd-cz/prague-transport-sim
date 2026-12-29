# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check the generated street car surfaces and their three levels. python -P -E tools/test_car_models.py"""
from collections import Counter
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import car_models as cars  # noqa: E402
from test_cartypes import PACK, Model, car_types, read_glb  # noqa: E402


def values(pack, index):
    doc, data = pack
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    dtype = np.dtype({5126: "<f4", 5123: "<u2", 5122: "<i2", 5121: "u1", 5120: "i1"}[acc["componentType"]])
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc["type"]]
    arr = np.ndarray((acc["count"], width), dtype, data, view["byteOffset"],
                     (view.get("byteStride", width*dtype.itemsize), dtype.itemsize))
    if not np.isfinite(arr).all():
        raise ValueError(f"non-finite accessor {index}")
    return arr/np.iinfo(dtype).max if acc.get("normalized") else arr


def rim(triangles):
    # Distinct materials cannot share indices. Match the actual exported edges.
    edges = Counter()
    for triangle in triangles:
        a, b, c = map(tuple, triangle)
        for pair in ((a, b), (b, c), (c, a)):
            edges[tuple(sorted(pair))] += 1
    return {edge for edge, count in edges.items() if count == 1}


class StreetMeshes(unittest.TestCase):
    def check_lamps(self, model, lights):
        for lens in ("headlamp", "brake"):
            if lens == "brake" and model in ("box", "truck"):
                continue  # Separate rectangular lights below the load bed.
            for indicator in ("indicator_left", "indicator_right"):
                with self.subTest(lens=lens, indicator=indicator):
                    seam = lights[lens] & lights[indicator]
                    # The indicator joins the lens across the end panel AND
                    # around the wing, even in the coarsest mesh.
                    self.assertGreaterEqual(len(seam), 6)
                    span = np.ptp(np.array(list(seam)).reshape(-1, 3), axis=0)
                    self.assertGreater(min(span[0], span[2]), .055)

    def test_patch(self):
        mesh = cars.Mesh()
        p = [(0, 0, 0), (1, 0, 0)]
        mesh.grid(cars.TRIM, [p, p])
        with self.assertRaisesRegex(ValueError, "degenerate"):
            mesh.geometry(cars.TRIM)

    def test_levels(self):
        # Compare the shipped pack to a new bake and to the same geometry
        # without integer rounding, including transforms of reused parts.
        shipped = read_glb(PACK)
        doc, data = shipped
        types = car_types()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "traffic.glb"
            path.write_bytes(cars.pack(types))
            fresh = read_glb(path)
            path.write_bytes(cars.pack(types, quantized=False))
            floating = read_glb(path)
        self.assertEqual(doc["extensionsRequired"], ["KHR_mesh_quantization"])
        self.assertEqual(doc["extensionsUsed"], doc["extensionsRequired"])
        self.assertEqual(len(doc["materials"]), 11)
        self.assertEqual(len({m["name"] for m in doc["materials"]}), 11)
        self.assertNotIn("textures", doc)
        views = doc["bufferViews"]
        self.assertEqual(len({data[v["byteOffset"]:v["byteOffset"]+v["byteLength"]] for v in views}), len(views))
        for key in ("meshes", "materials", "nodes", "bufferViews", "scenes", "accessors"):
            self.assertEqual(doc[key], fresh[0][key])
        for i in range(len(doc["accessors"])):
            np.testing.assert_allclose(values(shipped, i), values(fresh, i), atol=1e-6)

        shared = {}
        for t in types:
            previous = None
            for level in cars.LEVELS:
                name = f"{t['id']}--{level}"
                with self.subTest(model=name):
                    model = Model(shipped, name)
                    lights = {}
                    count = 0
                    for i, mat, points in model.prims:
                        node = doc["nodes"][i]
                        mid = node["mesh"]
                        mesh = doc["meshes"][mid]
                        prim, = mesh["primitives"]
                        attrs = {k: values(shipped, a) for k, a in prim["attributes"].items()}
                        idx = values(shipped, prim["indices"]).reshape(-1, 3)
                        count += len(idx)
                        for key, component in (("POSITION", 5122), ("NORMAL", 5120)):
                            a = doc["accessors"][prim["attributes"][key]]
                            self.assertEqual(a["componentType"], component)
                            self.assertTrue(a["normalized"])
                            self.assertEqual(views[a["bufferView"]]["byteStride"] % 4, 0)
                        other = floating[0]["meshes"][floating[0]["nodes"][i]["mesh"]]["primitives"][0]
                        ref = {k: values(floating, a) for k, a in other["attributes"].items()}
                        np.testing.assert_array_equal(idx, values(floating, other["indices"]).reshape(-1, 3))
                        p, n = attrs["POSITION"], attrs["NORMAL"]
                        np.testing.assert_allclose(p*32767/cars.GRID, ref["POSITION"], atol=.000067)
                        np.testing.assert_allclose(n, ref["NORMAL"], atol=.004)
                        np.testing.assert_allclose(np.linalg.norm(n, axis=1), 1, atol=.007)
                        a, b, c = p[idx].transpose(1, 0, 2)
                        face = np.cross(b-a, c-a)
                        self.assertTrue(((n[idx] * face[:, None, :]).sum(axis=2) > 0).all(), mat)
                        world = np.asarray(points)
                        if level == "far":
                            role = attrs["_ROLE"].ravel()
                            self.assertEqual(set(role), set(range(7 if t["id"] in ("box", "truck") else 8)))
                            self.assertTrue((role[idx] == role[idx[:, :1]]).all())
                            for code, light in enumerate(cars.LIGHTS, 3):
                                lights[light] = rim(world[idx[role[idx[:, 0]] == code]])
                        elif mat in cars.LIGHTS:
                            lights[mat] = rim(world[idx])
                        if mat in (cars.PLATE, cars.GLASS, "headlamp"):
                            self.assertTrue((np.ptp(attrs["TEXCOORD_0"], axis=0) > .9).all())
                        if mat == cars.PLATE:
                            # Both instances read left to right with the blue band on the left.
                            u, v = attrs["TEXCOORD_0"].T
                            self.assertTrue(((u > .5) == (world[:, 0]*world[:, 2] < 0)).all())
                            self.assertGreater(world[v > .5, 1].min(), world[v < .5, 1].max())
                        if mat in (cars.PLATE, "mirror_cap", "wheel_vertex", *cars.LIGHTS):
                            shared.setdefault(mat, set()).add(mid)
                    self.check_lamps(t["id"], lights)
                    if previous is not None:
                        self.assertLess(count, previous)
                    previous = count
        self.assertEqual(len(shared["wheel_vertex"]), 6)
        self.assertEqual(len(shared["mirror_cap"]), 1)
        self.assertEqual(len(shared[cars.PLATE]), 1)
        # The dark commercial mirror caps share a mesh under the trim material.
        uses = Counter(node["mesh"] for node in doc["nodes"] if "mesh" in node)
        self.assertEqual(sorted(n for i, n in uses.items() if doc["meshes"][i]["name"] == cars.TRIM and n > 1), [20])
        for mat in cars.LIGHTS[:4]:
            self.assertLessEqual(len(shared[mat]), len(types))


if __name__ == "__main__":
    unittest.main()
