# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/dtm_months.py: what counts as a change between two months of the survey (#63).

    python -P -E tools/test_dtm_months.py
"""
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dtm_months as dm  # noqa: E402

LINE = (((0.0, 0.0), (10.0, 0.0)),)
ELSEWHERE = (((50.0, 0.0), (60.0, 0.0)),)


def rec(plan=LINE, z=(200.0, 201.0), **at):
    return plan, list(z), {"TridaPresnostiVyska": 5} | at


def kinds(old, new):
    return sorted(k for k, *_ in dm.compare(old, new))


class Compare(unittest.TestCase):
    def test_each_kind_of_change(self):
        self.assertEqual(kinds({1: rec()}, {1: rec()}), [])
        self.assertEqual(kinds({}, {1: rec()}), ["came"])
        self.assertEqual(kinds({1: rec()}, {}), ["gone"])
        self.assertEqual(kinds({1: rec()}, {1: rec(ELSEWHERE)}), ["moved"])
        self.assertEqual(kinds({1: rec()}, {1: rec(z=(200.0, 201.5))}), ["heights"])
        self.assertEqual(kinds({1: rec()}, {1: rec(TridaPresnostiVyska=3)}), ["attributes"])

    def test_a_record_entered_again_under_a_new_id_is_no_change_of_the_place(self):
        self.assertEqual(kinds({1: rec()}, {2: rec()}), ["re-entered"])
        # (two gone and one come at the same place: one of them is really gone)
        self.assertEqual(kinds({1: rec(), 2: rec()}, {3: rec()}), ["gone", "re-entered"])

    def test_an_attribute_the_new_schema_lacks_is_no_change(self):
        self.assertEqual(kinds({1: rec(TypZdi=1)}, {1: rec()}), [])

    def test_a_height_within_the_survey_s_centimetre_is_the_same(self):
        self.assertEqual(kinds({1: rec()}, {1: rec(z=(200.004, 201.0))}), [])

    def test_the_accuracy_classes_go_from_one_to_five_and_nine_is_unknown(self):
        self.assertEqual([dm.better(5, 3), dm.better(3, 5), dm.better(9, 5), dm.better(3, 3), dm.better(None, 3)], [1, -1, 1, 0, 0])


class Shapes(unittest.TestCase):
    def test_the_plan_and_the_heights_come_apart(self):
        self.assertEqual(dm.shape(("LineString", [(0, 0, 5), (1, 0, 6)])), ((((0, 0), (1, 0)),), [5, 6]))
        self.assertEqual(dm.shape(("Point", (3, 4, 5))), ((((3, 4),),), [5]))
        self.assertEqual(dm.shape(("Polygon", [[(0, 0), (1, 0), (0, 0)]])), ((((0, 0), (1, 0), (0, 0)),), []))
        self.assertEqual(dm.shape(("MultiLineString", [("LineString", [(0, 0, 5), (1, 0, 6)])])), ((((0, 0), (1, 0)),), [5, 6]))

    def test_how_many_records_have_heights(self):
        c = dm.heights_of({1: rec(), 2: rec(z=(0.0, 0.0)), 3: rec(z=(200.0, 0.0)), 4: rec(z=())})
        self.assertEqual(dict(c), {"all": 1, "none": 1, "some": 1})


OLD = """<objtyp:JVFDTM xmlns:objtyp="objtyp" xmlns:o="osktra" xmlns:atr="atr" xmlns:cmn="cmn" xmlns:gml="http://www.opengis.net/gml/3.2">
<objtyp:DataJVFDTM><objtyp:Data><objtyp:OsaKolejeTramvajoveDrahy><cmn:ZaznamyObjektu>{}</cmn:ZaznamyObjektu>
</objtyp:OsaKolejeTramvajoveDrahy></objtyp:Data></objtyp:DataJVFDTM></objtyp:JVFDTM>"""
RECORD = """<o:{name}><atr:ID>7</atr:ID><atr:NeuplnaData>{part}</atr:NeuplnaData>
<gml:LineString srsDimension="3"><gml:posList>1 2 {z} 3 4 {z}</gml:posList></gml:LineString></o:{name}>"""


class Tracks(unittest.TestCase):
    def package(self, folder, file, **kw):
        path = os.path.join(folder, file)
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("a.xml", OLD.format(RECORD.format(**kw)))
        return path

    def test_a_track_that_got_its_heights_between_the_two_versions_of_the_format(self):
        with tempfile.TemporaryDirectory() as d:
            a = dm.read_di(self.package(d, "a.zip", name="ZaznamObjektu", part="true", z="0.0"))
            b = dm.read_di(self.package(d, "b.zip", name="ZaznamObjektuRefV", part="1", z="200.5"))
        self.assertEqual(list(a), ["OsaKolejeTramvajoveDrahy"])
        layer = "OsaKolejeTramvajoveDrahy"
        self.assertEqual(a[layer][7][0], ((((1.0, 2.0), (3.0, 4.0)),)))
        self.assertEqual(kinds(a[layer], b[layer]), ["heights"])
        self.assertEqual((dict(dm.heights_of(a[layer])), dict(dm.heights_of(b[layer]))), ({"none": 1}, {"all": 1}))


if __name__ == "__main__":
    unittest.main()
