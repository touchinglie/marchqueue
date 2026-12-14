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

"""Internal type aliases used across marchqueue modules."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, Literal, TypeAlias

TaskFunc: TypeAlias = Callable[..., Any]
TaskArgs: TypeAlias = Sequence[Any]
Task: TypeAlias = tuple[TaskFunc, TaskArgs]

Attempt: TypeAlias = int
ExecutorKind: TypeAlias = Literal["process", "thread"]

# A queued entry is (task, attempt, preferred executor).
QueuedTask: TypeAlias = tuple[Task, Attempt, ExecutorKind | None]

# A failed entry is (task, attempt, error message).
FailedTask: TypeAlias = tuple[Task, Attempt, str]
