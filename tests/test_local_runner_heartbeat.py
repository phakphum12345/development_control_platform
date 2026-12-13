"""Tests for lifecycle-wide local Runner heartbeat and lease fencing."""

import unittest

from tools.local_runner_agent.heartbeat import JobHeartbeat, JobHeartbeatError


class _HeartbeatClient:
    def __init__(self, state="running", fail_job=False, fail_worker=False):
        self.state = state
        self.fail_job = fail_job
        self.fail_worker = fail_worker
        self.job_calls = 0
        self.worker_calls = 0

    def heartbeat(self, job_id, lease_seconds):
        self.job_calls += 1
        if self.fail_job:
            raise OSError("private transport detail")
        return {"id": job_id, "state": self.state}

    def heartbeat_worker(self):
        self.worker_calls += 1
        if self.fail_worker:
            raise OSError("private transport detail")
        return {"state": "online"}


class JobHeartbeatTests(unittest.TestCase):
    def test_confirms_job_and_worker_immediately_and_before_finish(self):
        client = _HeartbeatClient()
        heartbeat = JobHeartbeat(client, "job-1", 5)
        heartbeat.start()

        self.assertFalse(heartbeat.check_cancelled())
        self.assertFalse(heartbeat.stop_and_final_heartbeat())
        self.assertEqual(client.job_calls, 2)
        self.assertEqual(client.worker_calls, 2)

    def test_surfaces_cancellation_from_gateway_heartbeat(self):
        client = _HeartbeatClient(state="cancel_requested")
        heartbeat = JobHeartbeat(client, "job-2", 5)
        heartbeat.start()
        self.assertTrue(heartbeat.check_cancelled())
        self.assertTrue(heartbeat.stop_and_final_heartbeat())

    def test_rejects_a_lost_or_terminal_job_lease(self):
        client = _HeartbeatClient(state="succeeded")
        heartbeat = JobHeartbeat(client, "job-3", 5)
        with self.assertRaises(JobHeartbeatError):
            heartbeat.start()

    def test_fails_closed_when_worker_liveness_cannot_be_confirmed(self):
        client = _HeartbeatClient(fail_worker=True)
        heartbeat = JobHeartbeat(client, "job-4", 5)
        with self.assertRaises(JobHeartbeatError):
            heartbeat.start()

    def test_does_not_expose_transport_exception_details(self):
        client = _HeartbeatClient(fail_job=True)
        heartbeat = JobHeartbeat(client, "job-5", 5)
        with self.assertRaises(JobHeartbeatError) as raised:
            heartbeat.start()
        self.assertNotIn("private transport detail", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
