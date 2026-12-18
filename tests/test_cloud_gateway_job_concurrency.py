"""Deterministic races for Runner lease fencing and cancellation semantics."""
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.cloud_gateway.artifacts import ArtifactError, ArtifactStore
from tools.cloud_gateway.job_control import JobConflict, JobStore


class BlockingStream:
    def __init__(self, payload, started, release):
        self.payload = payload
        self.started = started
        self.release = release
        self.read_once = False

    def read(self, size):
        if not self.read_once:
            self.read_once = True
            self.started.set()
            if not self.release.wait(timeout=5):
                raise TimeoutError('test did not release blocked artifact stream')
        chunk = self.payload[:size]
        self.payload = self.payload[len(chunk):]
        return chunk


class RunnerLeaseConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.jobs = JobStore(root / 'jobs.sqlite3')
        self.artifacts = ArtifactStore(root / 'artifacts', max_artifact_bytes=1024 * 1024)
        self.payload = {'repository': 'owner/repo', 'commit_sha': 'a' * 40, 'target': 'test'}

    def tearDown(self):
        self.temp.cleanup()

    def claim(self, key, worker):
        job, _ = self.jobs.create_platform(self.payload, key)
        lease = self.jobs.claim(worker, 30)
        self.assertIsNotNone(lease)
        self.assertEqual(lease['id'], job['id'])
        return job, lease['lease_generation']

    def test_inflight_artifact_upload_cannot_publish_after_lease_reclaim(self):
        job, first_generation = self.claim('artifact-race-job-001', 'worker-one')
        self.jobs.checkpoint(job['id'], 'worker-one', first_generation, 1, {
            'version': 1, 'step': 'ready-to-finish', 'safe_to_resume': True,
            'data': {'outcome': 'succeeded', 'result': {'exit_code': 0}},
        })

        started = threading.Event()
        release = threading.Event()
        stream = BlockingStream(b'concurrent artifact payload', started, release)
        errors = []

        def upload():
            return self.artifacts.store(
                self.jobs, job['id'], 'worker-one', first_generation,
                'result.bin', stream, len(b'concurrent artifact payload'),
            )

        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(upload)
            self.assertTrue(started.wait(timeout=5), 'upload did not reach the streaming boundary')
            try:
                with self.jobs.db() as db:
                    db.execute(
                        'UPDATE jobs SET lease_until=? WHERE id=?',
                        ('2000-01-01T00:00:00+00:00', job['id']),
                    )
                recovered = self.jobs.recover_expired_leases()
                self.assertEqual(recovered[0]['state'], 'retry_wait')
                with self.jobs.db() as db:
                    db.execute(
                        'UPDATE jobs SET retry_after=? WHERE id=?',
                        ('2000-01-01T00:00:00+00:00', job['id']),
                    )
                second = self.jobs.claim('worker-two', 30)
                self.assertEqual(second['id'], job['id'])
                self.assertGreater(second['lease_generation'], first_generation)
            finally:
                release.set()
            with self.assertRaises(ArtifactError):
                future.result(timeout=5)

        self.assertEqual(self.artifacts.list_for_job(job['id']), [])
        self.assertFalse(list(self.artifacts.root.rglob('*.tmp')))
        self.assertFalse(list(self.artifacts.root.rglob('*.blob')))

    def test_cancel_vs_success_race_has_one_terminal_authority(self):
        job, generation = self.claim('cancel-finish-race-001', 'race-worker')
        barrier = threading.Barrier(3)

        def cancel():
            barrier.wait(timeout=5)
            return self.jobs.cancel(job['id'])

        def finish():
            barrier.wait(timeout=5)
            try:
                return ('finished', self.jobs.finish(
                    job['id'], 'race-worker', generation, 'succeeded', {'exit_code': 0},
                ))
            except JobConflict:
                return ('rejected', None)

        with ThreadPoolExecutor(max_workers=2) as pool:
            cancel_future = pool.submit(cancel)
            finish_future = pool.submit(finish)
            barrier.wait(timeout=5)
            cancel_future.result(timeout=5)
            finish_result, _ = finish_future.result(timeout=5)

        current = self.jobs.get(job['id'])
        event_names = [row['event'] for row in self.jobs.events(job['id'])]
        self.assertIn(current['state'], ('succeeded', 'cancel_requested'))
        if current['state'] == 'succeeded':
            self.assertEqual(finish_result, 'finished')
            self.assertIn('succeeded', event_names)
            self.assertNotIn('cancel_requested', event_names)
        else:
            self.assertEqual(finish_result, 'rejected')
            self.assertIn('cancel_requested', event_names)
            self.assertNotIn('succeeded', event_names)


if __name__ == '__main__':
    unittest.main()