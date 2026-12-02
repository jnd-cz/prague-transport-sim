# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whose files a ground build reads (#715 step 4, stage C): a line's (data/lineN.<ext>) or the city's
(data/city.<ext>), by the name the build was given.

The ground's tools take `ln`, a line's number, and form its files' names from it. The city's build gives CITY in its
place: the survey (city.dtm.json), the survey's lines (city.zps.json) and the sidecars to come are read where a line's
are. What has no file of the city's, a tile's slice of it in a line's shape (tools/city_tile.py), is held here by that
name and given where the line's file would be read (tools/ground_partition.py `load`).
"""
import os

CITY = "city"   # (tools/dtm.py CITY: the city in a line's place)
HELD = {}       # {str(ln): (the line's data, its survey)} given in the place of data/lineN.json and its dtm.json


def data(root, ln, ext):
    """The path of `ln`'s file data/lineN.<ext>, the city's data/city.<ext> for CITY."""
    return os.path.join(root, "data", f"city.{ext}" if str(ln) == CITY else f"line{ln}.{ext}")
