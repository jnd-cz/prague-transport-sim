# SPDX-License-Identifier: AGPL-3.0-or-later
"""IPR Budovy 3D (the 3D buildings, LOD2) for the whole city: the layer's every leaf mesh, for the city's landmarks
(#715 stage D step 4: #610's rule over the city's buildings, not over one line's or the tracks' corridor).

Usage:  python -I tools/budovy3d.py fetch      # downloads into raw/geoportal/budovy3d/ (then snapshot publish)
        python -P -E tools/budovy3d.py stats   # leaf meshes, features, triangles, the files' MB

The lines' and the city corridor's answers stay where tools/geoportal.py keeps them (raw/geoportal/lineN/, city/): the
store keeps a file once by its hash, so the meshes they share with this layer cost nothing there. The geometry layout
and the reader are tools/mosty3d.py's (fetch_layer, load).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -I / -P leave it out)
import mosty3d  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'raw', 'geoportal', 'budovy3d')
SERVICE = 'https://services5.arcgis.com/SBTXIEUGWbqzUecw/arcgis/rest/services/Budovy_3D_WSL1/SceneServer/layers/0'
WORKERS = 4  # (meshes fetched at a time)


def fetch(raw=RAW, service=SERVICE, workers=WORKERS):
    return mosty3d.fetch_layer(service, raw, workers)


def stats(raw=RAW):
    feats = mosty3d.load(raw)
    files = [f for f in os.listdir(raw) if f.startswith('g') and f.endswith('.bin')]
    mb = sum(os.path.getsize(os.path.join(raw, f)) for f in files) / 1e6
    tris = sum(len(t) for t in feats.values())
    print(f'{len(files)} leaf meshes, {len(feats)} features, {tris} triangles, {mb:.0f} MB')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'fetch':
        fetch()
    elif cmd == 'stats':
        stats()
    else:
        print(__doc__)
