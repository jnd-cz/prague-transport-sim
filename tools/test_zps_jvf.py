# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/zps_jvf.py: a JVF package of the street survey read as its GeoPackage is (#715), on a small package.

    python -P -E tools/test_zps_jvf.py
"""
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dtm_packages  # noqa: E402
import gpkg  # noqa: E402
import zps_jvf as J  # noqa: E402

# (JVF DTM 1.5.0.2 as DMVS gives it: one object type of areas, one of lines, one of points; namespaces as in the files)
XML = """<?xml version='1.0' encoding='UTF-8'?>
<objtyp:JVFDTM xmlns:objtyp="objtyp" xmlns:cmn="cmn" xmlns:atr="atr" xmlns:gml="http://www.opengis.net/gml/3.2"
    xmlns:chopol="chopol" xmlns:zedlin="zedlin" xmlns:vynast="vynast">
 <objtyp:DataJVFDTM><cmn:VerzeJVFDTM>1.5.0.2</cmn:VerzeJVFDTM><objtyp:Data>
  <objtyp:ChodnikPlocha>
   <chopol:ObjektovyTypNazev code_base="0100000007" code_suffix="03">chodník</chopol:ObjektovyTypNazev>
   <chopol:KategorieObjektu>Dopravní stavby</chopol:KategorieObjektu>
   <chopol:SkupinaObjektu>Silniční doprava</chopol:SkupinaObjektu>
   <chopol:ObsahovaCast>ZPS</chopol:ObsahovaCast>
   <chopol:ZaznamyObjektu>
    <chopol:ZaznamObjektuRefV>
     <chopol:AtributyObjektu>
      <chopol:SpolecneAtributyVsechObjektu><atr:ID>100087293746</atr:ID><atr:IDZmeny>101746</atr:IDZmeny>
       <atr:PopisObjektu></atr:PopisObjektu><atr:DatumVkladu>2024-12-17T00:00:00</atr:DatumVkladu></chopol:SpolecneAtributyVsechObjektu>
      <chopol:SpolecneAtributyObjektuZPS><atr:UrovenUmisteniObjektuZPS>1</atr:UrovenUmisteniObjektuZPS>
       <atr:TridaPresnostiVyska>3</atr:TridaPresnostiVyska></chopol:SpolecneAtributyObjektuZPS>
      <atr:PrevazujiciPovrch>99</atr:PrevazujiciPovrch>
     </chopol:AtributyObjektu>
     <chopol:GeometrieObjektu>
      <cmn:Plocha2D><gml:Polygon srsName="EPSG:5514" srsDimension="2">
       <gml:exterior><gml:LinearRing><gml:posList>-10 -20 -6 -20 -6 -16 -10 -16 -10 -20</gml:posList></gml:LinearRing></gml:exterior>
       <gml:interior><gml:LinearRing><gml:posList>-9 -19 -8 -19 -8 -18 -9 -19</gml:posList></gml:LinearRing></gml:interior>
      </gml:Polygon></cmn:Plocha2D>
      <cmn:Obvod3D><gml:LineString srsDimension="3"><gml:posList>-10 -20 200 -6 -20 200 -6 -16 201 -10 -16 201 -10 -20 200</gml:posList></gml:LineString></cmn:Obvod3D>
     </chopol:GeometrieObjektu>
    </chopol:ZaznamObjektuRefV>
   </chopol:ZaznamyObjektu>
  </objtyp:ChodnikPlocha>
  <objtyp:Plot>
   <zedlin:ObjektovyTypNazev code_base="0100000162" code_suffix="02">plot</zedlin:ObjektovyTypNazev>
   <zedlin:KategorieObjektu>Součásti a příslušenství staveb</zedlin:KategorieObjektu>
   <zedlin:SkupinaObjektu>Stavba společná pro více skupin</zedlin:SkupinaObjektu>
   <zedlin:ZaznamyObjektu>
    <zedlin:ZaznamObjektuRefV>
     <zedlin:AtributyObjektu><zedlin:SpolecneAtributyVsechObjektu><atr:ID>7</atr:ID></zedlin:SpolecneAtributyVsechObjektu>
      <atr:HraniceJinehoObjektu>true</atr:HraniceJinehoObjektu><atr:OznaceniCyklostezky>-1</atr:OznaceniCyklostezky></zedlin:AtributyObjektu>
     <zedlin:GeometrieObjektu><cmn:Linie3D><gml:curveProperty><gml:LineString srsDimension="3">
      <gml:posList>-1 -2 300.5 -3 -4 301.25</gml:posList></gml:LineString></gml:curveProperty></cmn:Linie3D></zedlin:GeometrieObjektu>
    </zedlin:ZaznamObjektuRefV>
   </zedlin:ZaznamyObjektu>
  </objtyp:Plot>
  <objtyp:Stojan>
   <vynast:ObjektovyTypNazev code_base="0100000068" code_suffix="01">stojan nabíjení, výdejní stojan</vynast:ObjektovyTypNazev>
   <vynast:KategorieObjektu>Dopravní stavby</vynast:KategorieObjektu>
   <vynast:SkupinaObjektu>Zařízení dopravních staveb</vynast:SkupinaObjektu>
   <vynast:ZaznamyObjektu>
    <vynast:ZaznamObjektuRefV>
     <vynast:AtributyObjektu><vynast:SpolecneAtributyVsechObjektu><atr:ID>8</atr:ID></vynast:SpolecneAtributyVsechObjektu>
      <atr:CisloBodu>000000000000003</atr:CisloBodu><atr:VyskaNaTerenu>219.60</atr:VyskaNaTerenu><atr:PopisObjektu>  OBR </atr:PopisObjektu></vynast:AtributyObjektu>
     <vynast:GeometrieObjektu><cmn:Bod3D><gml:pointProperty><gml:Point srsDimension="3"><gml:pos>-750997.91 -1045162.47 355.14</gml:pos>
      </gml:Point></gml:pointProperty></cmn:Bod3D></vynast:GeometrieObjektu>
    </vynast:ZaznamObjektuRefV>
   </vynast:ZaznamyObjektu>
  </objtyp:Stojan>
 </objtyp:Data></objtyp:DataJVFDTM>
</objtyp:JVFDTM>
"""

SIDEWALK = "Dopravní_stavby#Silniční_doprava#010000000703_Chodník"
FENCE = "Součásti_a_příslušenství_staveb#Stavba_společná_pro_více_skupin#010000016202_Plot"
STAND = "Dopravní_stavby#Zařízení_dopravních_staveb#010000006801_Stojan_nabíjení,_výdejní_stojan"


class JVF(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        os.environ["TRAMDATA_CACHE"] = os.path.join(self.dir.name, "cache")
        self.zip = os.path.join(self.dir.name, "VS_CZ010_MOMC_539678_20261130_ZPS_OPL.jvf.zip")
        with zipfile.ZipFile(self.zip, "w") as z:
            z.writestr("VS_CZ010_MOMC_539678_20261130_ZPS_OPL.jvf.xml", XML)

    def tearDown(self):
        os.environ.pop("TRAMDATA_CACHE", None)
        self.dir.cleanup()

    def test_layers_are_the_geopackages_by_name_and_type(self):
        L = gpkg.layers(self.zip)
        self.assertEqual(set(L), {SIDEWALK, FENCE, STAND})
        self.assertEqual((L[SIDEWALK]["type"], L[SIDEWALK]["z"]), ("POLYGON", 0))
        self.assertEqual((L[FENCE]["type"], L[FENCE]["z"]), ("LINESTRING", 1))
        self.assertEqual((L[STAND]["type"], L[STAND]["z"]), ("POINT", 1))

    def test_records_read_as_the_geopackage_has_them(self):
        (f,) = gpkg.features(self.zip, SIDEWALK)
        self.assertEqual((f["ID"], f["IDZmeny"], f["PopisObjektu"], f["DatumVkladu"]), (100087293746, "101746", None, "2024-12-17"))
        self.assertEqual((f["UrovenUmisteniObjektuZPS"], f["TridaPresnostiVyska"], f["PrevazujiciPovrch"]), (1, 3, 99))
        kind, rings = f["geom"]
        self.assertEqual((kind, len(rings), rings[0][0], rings[1][1]), ("Polygon", 2, (-10.0, -20.0), (-8.0, -19.0)))
        (f,) = gpkg.features(self.zip, FENCE)
        self.assertEqual((f["HraniceJinehoObjektu"], f["OznaceniCyklostezky"]), (1, "-1"))
        self.assertEqual(f["geom"], ("LineString", [(-1.0, -2.0, 300.5), (-3.0, -4.0, 301.25)]))
        (f,) = gpkg.features(self.zip, STAND)
        # (#63: a point's number and a height's label are text as written, not numbers)
        self.assertEqual((f["CisloBodu"], f["VyskaNaTerenu"], f["PopisObjektu"]), ("000000000000003", "219.60", "  OBR "))
        self.assertEqual(f["geom"], ("Point", (-750997.91, -1045162.47, 355.14)))

    def test_compare_takes_the_geopackages_utc_day_as_the_same(self):
        """#63: the GeoPackage holds midnight's UTC day, one earlier; a record so dated is unchanged, not a changed one."""
        def other(**change):
            layers = J.read(self.zip)
            attrs, _ = layers[SIDEWALK]["rows"][0]
            attrs.update(change)
            dst = os.path.join(self.dir.name, "other.gpkg")
            J.write_gpkg(layers, dst)
            rows, tot, differ = J.compare(self.zip, dst)
            return tot["unchanged"], tot["same attributes"], tot["same geometry"], differ
        self.assertEqual(other(), (3, 3, 3, {}))
        self.assertEqual(other(DatumVkladu="2024-12-16", PopisObjektu=""), (3, 3, 3, {}))
        self.assertEqual(other(DatumVkladu="2024-12-15"), (3, 2, 3, {"DatumVkladu": 1}))   # (two days: another date)
        self.assertEqual(other(DatumVkladu="2024-12-18"), (3, 2, 3, {"DatumVkladu": 1}))   # (never a day later)
        self.assertEqual(other(IDZmeny="101747"), (2, 2, 2, {}))                          # (another change: not compared)
        self.assertEqual(J._same_day("2008-03-10", "2008-03-09"), True)

    def test_converted_once_and_read_with_a_keep(self):
        a = J.gpkg_of(self.zip)
        self.assertEqual(J.gpkg_of(self.zip), a)                     # (the same file: kept in the cache)
        n = list(gpkg.features(self.zip, SIDEWALK, keep=lambda boxes: boxes[:, 0] > 0))
        self.assertEqual(n, [])                                       # (a keep() as for a GeoPackage)

    def test_a_district_takes_its_geopackage_pair_else_its_jvf_pair(self):
        root = Path(self.dir.name) / "root"
        dtm = root / "raw" / "dtm"
        dtm.mkdir(parents=True)
        for kind in ("OPL", "KR"):
            (dtm / f"VS_CZ010_MOMC_539678_20261130_ZPS_{kind}.jvf.zip").write_bytes(b"")
            (dtm / f"VS_CZ010_MOMC_539694_20261130_ZPS_{kind}.jvf.zip").write_bytes(b"")
            d = dtm / f"VS_CZ010_MOMC_539694_20261130_ZPS_{kind}.gpkg"
            d.mkdir()
            (d / f"ZPS_{kind}.gpkg").write_bytes(b"")
        got = {p.district: (p.opl.name, p.kr.name) for p in dtm_packages.select_packages(root)}
        self.assertEqual(got["539678"], ("VS_CZ010_MOMC_539678_20261130_ZPS_OPL.jvf.zip", "VS_CZ010_MOMC_539678_20261130_ZPS_KR.jvf.zip"))
        self.assertEqual(got["539694"], ("ZPS_OPL.gpkg", "ZPS_KR.gpkg"))


if __name__ == "__main__":
    unittest.main()
