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

"""Exception hierarchy for marchqueue."""

from __future__ import annotations


class MarchQueueError(Exception):
    """Base class for all exceptions raised by marchqueue."""


class InvalidTaskError(MarchQueueError, TypeError):
    """Raised when a task is not in the expected ``[callable, args]`` form."""


class InfiniteRetryError(MarchQueueError):
    """Raised when an infinitely retried task cannot make progress.

    This is only raised when the queue is shut down while a task with
    ``max_retries == -1`` is still pending.
    """
