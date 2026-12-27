# SPDX-License-Identifier: AGPL-3.0-or-later
"""Checked intermediate city results: python -P -E tools/test_city_cache.py"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
import city_cache  # noqa: E402


class Checks(unittest.TestCase):
    def test_partial_or_misplaced_result_is_a_miss(self):
        with tempfile.TemporaryDirectory() as d:
            store = city_cache.Store(d, (), ["roads"])
            key, other = store.key(1), store.key(2)
            self.assertIsNone(store.get(key))
            store.put(key, b"record")
            self.assertEqual(store.get(key), b"record")
            path = Path(d) / key[:2] / key
            (Path(d) / other[:2]).mkdir(exist_ok=True)
            (Path(d) / other[:2] / other).write_bytes(path.read_bytes())
            self.assertIsNone(store.get(other))
            path.write_bytes(path.read_bytes()[:-1])
            self.assertIsNone(store.get(key))
            self.assertNotEqual(city_cache.Store(d, (), ["other"]).key(1), key)

    def test_off(self):
        with patch.dict(os.environ, TRAMDATA_CACHE="cache", TRAM_CITY_CACHE="0"):
            self.assertIsNone(city_cache.directory("network"))


if __name__ == "__main__":
    unittest.main()
