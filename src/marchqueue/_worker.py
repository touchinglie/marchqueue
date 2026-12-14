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

"""Module-level worker entry point for process and thread pools.

The function must stay at module level so that it can be pickled when
submitted to a :class:`~concurrent.futures.ProcessPoolExecutor`.
"""

from __future__ import annotations

from typing import Any

from ._types import TaskArgs, TaskFunc


def worker(func: TaskFunc, args: TaskArgs) -> tuple[bool, Any]:
    """Execute *func* with *args* and return a ``(success, value)`` pair.

    Exceptions are converted to ``(False, "TypeName: message")`` instead of
    being propagated.  This keeps the worker process alive and lets the
    scheduler treat failures uniformly, regardless of whether the task ran
    in a process or a thread.
    """
    try:
        return True, func(*args)
    except BaseException as exc:  # noqa: BLE001 - deliberately broad
        return False, f"{type(exc).__name__}: {exc}"
