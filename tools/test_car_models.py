# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check the generated street car surfaces and their three levels. python -P -E tools/test_car_models.py"""
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import car_models as cars  # noqa: E402
from test_cartypes import CARS, car_types, read_glb  # noqa: E402


class StreetMeshes(unittest.TestCase):
    def test_patch(self):
        mesh = cars.Mesh()
        p = [(0, 0, 0), (1, 0, 0)]
        mesh.grid(cars.TRIM, [p, p])
        with self.assertRaisesRegex(ValueError, "degenerate"):
            mesh.geometry(cars.TRIM)

    def test_levels(self):
        # Exercise the actual export. Compare decoded arrays so that small floating
        # point differences between NumPy builds do not require a different bake.
        with tempfile.TemporaryDirectory() as folder:
            for t in car_types():
                previous = None
                for level in cars.LEVELS:
                    name = f"{t['id']}-{level}.glb"
                    with self.subTest(model=name):
                        path = Path(folder) / name
                        path.write_bytes(cars.model(t, level))
                        doc, data = read_glb(path)
                        shipped, reference = read_glb(Path(CARS) / name)
                        for key in ("meshes", "materials", "nodes", "bufferViews"):
                            self.assertEqual(doc[key], shipped[key])

                        def values(index, doc=doc, data=data, reference=reference):
                            acc = doc["accessors"][index]
                            view = doc["bufferViews"][acc["bufferView"]]
                            dtype = {5126: "<f4", 5123: "<u2", 5121: "u1"}[acc["componentType"]]
                            size = view["byteLength"] // np.dtype(dtype).itemsize
                            args = (dtype, size, view["byteOffset"])
                            arr = np.frombuffer(data, *args)
                            self.assertTrue(np.isfinite(arr).all())
                            np.testing.assert_allclose(arr, np.frombuffer(reference, *args), atol=1e-6)
                            return arr.reshape(acc["count"], -1)

                        count = 0
                        for mesh in doc["meshes"]:
                            prim, = mesh["primitives"]
                            attrs = {key: values(i) for key, i in prim["attributes"].items()}
                            idx = values(prim["indices"]).reshape(-1, 3)
                            count += len(idx) * (4 if mesh["name"] == "wheel_vertex" else 1)
                            p, n = attrs["POSITION"], attrs["NORMAL"]
                            np.testing.assert_allclose(np.linalg.norm(n, axis=1), 1, atol=1e-6)
                            a, b, c = p[idx].transpose(1, 0, 2)
                            face = np.cross(b-a, c-a)
                            # Each corner normal must face the same way as its triangle.
                            self.assertTrue(((n[idx] * face[:, None, :]).sum(axis=2) > 0).all(), mesh["name"])
                            if level == "far":
                                role = attrs["_ROLE"].ravel()
                                self.assertEqual(set(role), set(range(7)))
                                self.assertTrue((role[idx] == role[idx[:, :1]]).all())
                            elif mesh["name"] in (cars.PLATE, cars.GLASS):
                                self.assertTrue((np.ptp(attrs["TEXCOORD_0"], axis=0) > .9).all())
                            if mesh["name"] == cars.PLATE:
                                # CanvasTexture has its origin at bottom left. Both plates
                                # must read left to right with the blue band on the left.
                                u, v = attrs["TEXCOORD_0"].T
                                self.assertTrue(((u > .5) == (p[:, 0] * p[:, 2] < 0)).all())
                                for side in (-1, 1):
                                    mask = p[:, 0] * side > 0
                                    self.assertTrue((p[mask & (v > .5), 1].min() > p[mask & (v < .5), 1].max()))
                        if previous is not None:
                            self.assertLess(count, previous)
                        previous = count


if __name__ == "__main__":
    unittest.main()
