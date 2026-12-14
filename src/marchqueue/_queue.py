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

"""Core implementation of :class:`MultiTaskQueue`."""

from __future__ import annotations

import os
import threading
import time
from collections import deque
from concurrent.futures import (
    Future,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
)
from concurrent.futures.process import BrokenProcessPool

from ._exceptions import InfiniteRetryError, InvalidTaskError
from ._pickle import can_pickle
from ._types import (
    Attempt,
    ExecutorKind,
    FailedTask,
    QueuedTask,
    Task,
)
from ._worker import worker


class MultiTaskQueue:
    """An unbounded FIFO task queue with mixed process/thread execution.

    Tasks are submitted as ``[func, args]`` pairs.  The scheduler alternates
    between a process pool and a thread pool in round-robin order, falling
    back to the thread pool when the process pool breaks or when a task
    cannot be pickled.

    Parameters
    ----------
    max_retries:
        Number of retries after a failed attempt.  ``0`` disables retries.
        ``-1`` means retry forever.
    process_workers:
        Size of the process pool.  Defaults to :func:`os.cpu_count`.
    thread_workers:
        Size of the thread pool.  Defaults to ``max(cpu * 2, 4)``.
    check_pickle:
        If ``True``, unpicklable tasks are routed directly to the thread
        pool instead of being submitted to the process pool and failing.
    """

    def __init__(
        self,
        max_retries: int = 3,
        process_workers: int | None = None,
        thread_workers: int | None = None,
        check_pickle: bool = True,
    ) -> None:
        cpu = os.cpu_count() or 1

        max_retries = int(max_retries)
        if max_retries < -1:
            raise ValueError("max_retries must be >= -1 (-1 means infinite retries)")

        self.max_retries = max_retries
        self.process_workers = process_workers or cpu
        self.thread_workers = thread_workers or max(cpu * 2, 4)
        self._check_pickle = check_pickle

        # Internal state, guarded by ``_cond``.
        self._tasks: deque[QueuedTask] = deque()
        self._running: dict[
            Future[tuple[bool, object]],
            tuple[Task, Attempt, ExecutorKind],
        ] = {}
        self._failed: list[FailedTask] = []
        self._pending = 0
        self._cond = threading.Condition()
        self._stop = threading.Event()
        self._round_robin = 0
        self._process_broken = False

        self._process_pool = ProcessPoolExecutor(max_workers=self.process_workers)
        self._thread_pool = ThreadPoolExecutor(max_workers=self.thread_workers)
        self._capacity = self.process_workers + self.thread_workers

        self._scheduler = threading.Thread(
            target=self._schedule_loop,
            name="MarchQueue-Scheduler",
            daemon=True,
        )
        self._scheduler.start()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def submit(self, task: Task) -> None:
        """Submit a single task in ``[func, args]`` form.

        Raises :class:`InvalidTaskError` if the task does not match the
        expected shape.
        """
        if not (isinstance(task, (list, tuple)) and len(task) == 2):
            raise InvalidTaskError("task must be a 2-item [func, args] pair")
        func, args = task
        if not callable(func):
            raise InvalidTaskError("task[0] must be callable")
        if not isinstance(args, (list, tuple)):
            raise InvalidTaskError("task[1] must be a sequence of arguments")

        with self._cond:
            self._tasks.append((tuple(task), 0, None))
            self._pending += 1
            self._cond.notify_all()

    def submit_many(self, tasks: list[Task] | tuple[Task, ...]) -> None:
        """Submit multiple tasks, in order."""
        for task in tasks:
            self.submit(task)

    def join(self, timeout: float | None = None) -> None:
        """Block until all submitted tasks (including retries) finish.

        Raises :class:`TimeoutError` if *timeout* elapses first.
        """
        deadline = None if timeout is None else time.monotonic() + timeout
        with self._cond:
            while self._pending > 0:
                if deadline is None:
                    self._cond.wait(timeout=0.1)
                else:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError("timed out waiting for tasks to complete")
                    self._cond.wait(timeout=min(remaining, 0.1))

    @property
    def failed(self) -> list[FailedTask]:
        """Return tasks that exhausted their retries.

        Each entry is ``(task, attempts, error_message)``.
        """
        with self._cond:
            return list(self._failed)

    @property
    def pending(self) -> int:
        """Number of tasks that have not yet finished or failed."""
        with self._cond:
            return self._pending

    def shutdown(self, wait: bool = True) -> None:
        """Stop the scheduler and shut down the pools.

        With ``wait=True`` (the default), the queue first waits for all
        tasks to finish.  With ``wait=False``, pending tasks are discarded
        and :attr:`pending` is decremented for each of them.
        """
        if wait:
            self.join()
        self._stop.set()
        with self._cond:
            if not wait:
                while self._tasks:
                    self._tasks.popleft()
                    self._pending -= 1
            self._cond.notify_all()
        if self._scheduler.is_alive():
            self._scheduler.join(timeout=5)
        self._process_pool.shutdown(wait=wait)
        self._thread_pool.shutdown(wait=wait)

    # ------------------------------------------------------------------
    # Scheduler loop
    # ------------------------------------------------------------------
    def _schedule_loop(self) -> None:
        while not self._stop.is_set():
            with self._cond:
                while not self._stop.is_set() and (
                    not self._tasks or len(self._running) >= self._capacity
                ):
                    self._cond.wait(timeout=0.1)
                if self._stop.is_set():
                    return
                task, attempt, preferred = self._tasks.popleft()

            func, args = task
            executor, kind = self._pick_executor(preferred, func, args)

            try:
                future = executor.submit(worker, func, args)
            except BrokenProcessPool as exc:
                with self._cond:
                    self._process_broken = True
                    self._enqueue_retry_locked(
                        task,
                        attempt,
                        f"BrokenProcessPool: {exc}",
                        "thread",
                    )
                continue
            except Exception as exc:  # noqa: BLE001 - pool submit errors
                with self._cond:
                    self._enqueue_retry_locked(
                        task,
                        attempt,
                        f"submit failed: {exc}",
                        "thread",
                    )
                continue

            with self._cond:
                self._running[future] = (task, attempt, kind)
            future.add_done_callback(self._make_callback(task, attempt, kind))

    def _pick_executor(
        self,
        preferred: ExecutorKind | None,
        func: Task,
        args: object,
    ) -> tuple[ProcessPoolExecutor | ThreadPoolExecutor, ExecutorKind]:
        if preferred == "process" and not self._process_broken:
            return self._process_pool, "process"
        if preferred == "thread":
            return self._thread_pool, "thread"
        if self._process_broken:
            return self._thread_pool, "thread"

        with self._cond:
            use_process = self._round_robin % 2 == 0
            self._round_robin += 1

        if use_process and self._check_pickle:
            if not (can_pickle(func) and can_pickle(args)):
                return self._thread_pool, "thread"

        if use_process:
            return self._process_pool, "process"
        return self._thread_pool, "thread"

    # ------------------------------------------------------------------
    # Completion callback
    # ------------------------------------------------------------------
    def _make_callback(
        self,
        task: Task,
        attempt: Attempt,
        kind: ExecutorKind,
    ):
        def _callback(future: Future[tuple[bool, object]]) -> None:
            try:
                ok, value = future.result()
            except BrokenProcessPool as exc:
                ok, value = False, f"BrokenProcessPool: {exc}"
            except Exception as exc:  # noqa: BLE001 - future can raise
                ok, value = False, f"{type(exc).__name__}: {exc}"

            with self._cond:
                self._running.pop(future, None)

                if ok:
                    self._pending -= 1
                    self._cond.notify_all()
                else:
                    next_preferred: ExecutorKind = (
                        "thread" if kind != "thread" else "process"
                    )
                    self._enqueue_retry_locked(
                        task, attempt, str(value), next_preferred
                    )

        return _callback

    # ------------------------------------------------------------------
    # Internal retry / failure handling
    # ------------------------------------------------------------------
    def _enqueue_retry_locked(
        self,
        task: Task,
        attempt: Attempt,
        error: str,
        next_preferred: ExecutorKind,
    ) -> None:
        """Re-enqueue *task* or record it as failed.

        The caller must hold ``self._cond``.
        """
        if self.max_retries == -1 or attempt < self.max_retries:
            self._tasks.append((task, attempt + 1, next_preferred))
        else:
            self._pending -= 1
            self._failed.append((task, attempt, error))
        self._cond.notify_all()
