# SPDX-License-Identifier: GPL-2.0-only
# Copyright (C) 2026 marchqueue contributors
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; version 2 of the License only.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program; if not, write to the Free Software
# Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301, USA.

"""Pickle-serializability check used by the scheduler.

The check is intentionally conservative: a ``True`` result only means the
object *can* be pickled, not that pickling is cheap.  The scheduler uses it
to avoid sending obviously unpicklable callables to the process pool, where
they would fail and consume a retry.
"""

from __future__ import annotations

import pickle
from typing import Any


def can_pickle(obj: Any) -> bool:
    """Return ``True`` if *obj* can be serialized with :mod:`pickle`."""
    try:
        pickle.dumps(obj)
        return True
    except Exception:
        return False
