"""Lifecycle-wide Job lease and Runner liveness heartbeat for the local Runner."""

from __future__ import annotations

import threading


class JobHeartbeatError(RuntimeError):
    """The Runner can no longer confirm ownership of an active Job lease."""


class JobHeartbeat:
    """Keep a claimed Job lease alive across checkout, build, tests and artifact I/O.

    Heartbeats are serialized on one daemon thread. Before the terminal checkpoint,
    the thread is stopped and joined, then one final synchronous heartbeat pair
    confirms the lease without racing the finish request.
    """

    def __init__(self, client, job_id: str, interval_seconds: int, lease_seconds: int = 300):
        if (isinstance(interval_seconds, bool) or not isinstance(interval_seconds, int)
                or not 5 <= interval_seconds <= 60):
            raise ValueError("heartbeat interval must be between 5 and 60 seconds")
        if (isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int)
                or not 5 <= lease_seconds <= 300):
            raise ValueError("lease duration must be between 5 and 300 seconds")
        self.client = client
        self.job_id = job_id
        self.interval_seconds = interval_seconds
        self.lease_seconds = lease_seconds
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread = None
        self._failure = None
        self._cancel_requested = False

    def _heartbeat_once(self):
        try:
            job = self.client.heartbeat(self.job_id, lease_seconds=self.lease_seconds)
            if not isinstance(job, dict) or job.get("state") not in ("running", "cancel_requested"):
                raise JobHeartbeatError("Gateway did not confirm the active Job lease")
            runner = self.client.heartbeat_worker()
            if not isinstance(runner, dict):
                raise JobHeartbeatError("Gateway did not confirm Runner liveness")
            with self._lock:
                self._cancel_requested = job.get("state") == "cancel_requested"
        except Exception:
            failure = JobHeartbeatError("Job or Runner heartbeat could not be confirmed")
            with self._lock:
                if self._failure is None:
                    self._failure = failure
            self._stop.set()
            raise failure from None

    def start(self):
        if self._thread is not None:
            raise RuntimeError("Job heartbeat has already been started")
        # Confirm the lease immediately; do not wait one interval after claim.
        self._heartbeat_once()
        self._thread = threading.Thread(
            target=self._run,
            name="dcp-job-heartbeat",
            daemon=True,
        )
        self._thread.start()

    def _run(self):
        while not self._stop.wait(self.interval_seconds):
            try:
                self._heartbeat_once()
            except JobHeartbeatError:
                return

    def check_cancelled(self) -> bool:
        with self._lock:
            if self._failure is not None:
                raise JobHeartbeatError(str(self._failure)) from None
            return self._cancel_requested

    def stop_and_final_heartbeat(self) -> bool:
        """Stop periodic I/O, confirm one final lease, and return cancellation state."""
        self._stop.set()
        if self._thread is not None:
            timeout = getattr(getattr(self.client, "config", None), "timeout_seconds", 60)
            if isinstance(timeout, bool) or not isinstance(timeout, int) or not 1 <= timeout <= 60:
                timeout = 60
            self._thread.join(timeout=(2 * timeout) + 1)
            if self._thread.is_alive():
                raise JobHeartbeatError("Previous heartbeat request did not stop safely")
        with self._lock:
            if self._failure is not None:
                raise JobHeartbeatError(str(self._failure)) from None
        self._heartbeat_once()
        return self.check_cancelled()
