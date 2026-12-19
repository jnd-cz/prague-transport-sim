# SPDX-License-Identifier: AGPL-3.0-or-later
"""Checked intermediate results for directed track paths and network tiles (#1381)."""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import shapely

from atomic import replacing

TOOLS = Path(__file__).resolve().parent


def digest(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def file_hash(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def directory(kind):
    base = os.environ.get("TRAMDATA_CACHE")
    if base and os.environ.get("TRAM_CITY_CACHE") != "0":
        return Path(base) / kind
    return None


class Store:
    """The digest covers both key and contents. Neither a partial nor a misplaced file can give a hit."""

    def __init__(self, path, modules, inputs):
        self.path = Path(path)
        versions = [sys.version, np.__version__, shapely.__version__, shapely.geos_version,
                    os.environ.get("OPENBLAS_NUM_THREADS"), os.environ.get("OMP_NUM_THREADS")]
        code = {m: file_hash(TOOLS / (m + ".py")) for m in ("city_cache", *modules)}
        self.prefix = digest([versions, code, inputs])

    def key(self, *parts):
        return digest([self.prefix, parts])

    def get(self, key):
        try:
            with open(self.path / key[:2] / key, "rb") as f:
                check, body = f.read(32), f.read()
        except OSError:
            return None
        return body if hashlib.sha256(key.encode() + body).digest() == check else None

    def put(self, key, body):
        path = self.path / key[:2] / key
        path.parent.mkdir(parents=True, exist_ok=True)
        with replacing(path, "wb") as f:
            f.write(hashlib.sha256(key.encode() + body).digest())
            f.write(body)
