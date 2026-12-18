import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "dashboard" / "index.html").read_text(encoding="utf-8")


class RunnerCollaborationUiContractTests(unittest.TestCase):
    def test_runner_mode_selector_is_explicit_and_fail_closed(self):
        for expected in (
            'id="local-runner-fleet"',
            'id="rcep-mode-connect-only"',
            'id="rcep-mode-collaborative"',
            'id="rcep-mode-backend" disabled',
            'id="rcep-mode-disconnect" disabled',
            'id="rcep-mode-status"',
            'aria-pressed="true"',
            'CONNECT ONLY — read-only inspection mode selected',
            'proposal-only',
            'NO GRANT',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)

    def test_registry_rows_do_not_infer_install_enrollment_connection_or_authority(self):
        self.assertIn('<th>Host preflight (agent-reported)</th><th>Registry record</th><th>Connection</th><th>Authorization</th>', HTML)
        self.assertIn('const installed=report?"REPORTED ("', HTML)
        self.assertIn('const connection=worker.connection_state==="connected"?"CONNECTED":"DISCONNECTED"', HTML)
        self.assertIn('<td>RECORDED</td>', HTML)
        self.assertIn('<td>NO GRANT</td>', HTML)
        self.assertIn('Registry state</th>', HTML)
        self.assertIn('Scheduler admission</th>', HTML)

    def test_mode_selection_is_presentation_only_and_never_calls_backend(self):
        start = HTML.index("function localRunnerSetMode(mode){")
        end = HTML.index("\nasync function localRunnerRefresh(){", start)
        function = HTML[start:end]
        self.assertIn('connect_only:', function)
        self.assertIn('collaborative_development:', function)
        self.assertNotIn("fetch(", function)
        self.assertNotIn("runnerJson(", function)
        self.assertNotIn("/api/", function)
        self.assertIn('localRunnerSetMode("connect_only")', HTML)
        self.assertIn('localRunnerSetMode("collaborative_development")', HTML)

    def test_existing_drain_enable_remain_scheduler_controls_not_disconnect(self):
        self.assertIn('async function localRunnerControl(workerId,action)', HTML)
        self.assertIn('["drain","enable"].includes(action)', HTML)
        self.assertIn('data-local-runner-action=', HTML)
        self.assertIn('Scheduler admission', HTML)
        self.assertIn('Disconnect · Not available', HTML)


if __name__ == "__main__":
    unittest.main()
