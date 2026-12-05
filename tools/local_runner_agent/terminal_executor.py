"""Fixed-template, read-only Terminal executor for registered Project Workspaces.

The browser never supplies an executable, argv, cwd, environment, or shell.
The executor resolves a trusted catalog entry and receives a path only from the
Runner's LocalProjectRegistry after workspace/snapshot verification.
"""
from __future__ import annotations

import codecs
import os
import queue
import re
import shutil
import tempfile
import signal
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from tools.cloud_gateway.terminal_catalog import preview_template
from tools.cloud_gateway.terminal_execution_contract import template_version_digest
from tools.local_runner_agent.terminal_isolation import (
    assess_isolation_backend,
    require_verified_isolation,
)
from tools.local_runner_agent.linux_sandbox import (
    LinuxBubblewrapLauncher,
    LinuxSandboxError,
)
from tools.local_runner_agent.windows_psec_launcher import (
    WindowsPsecLauncher,
    WindowsPsecError,
)
from tools.local_runner_agent.windows_psec_projection import create_workspace_projection


class TerminalExecutionError(RuntimeError):
    """A Terminal job was rejected or failed its bounded execution policy."""


@dataclass(frozen=True)
class TerminalExecutionResult:
    outcome: str
    command: tuple[str, ...]
    return_code: int | None
    duration_seconds: float
    output_bytes: int
    error_code: str | None = None


_EXECUTABLES = frozenset({"git", "python", "node"})
_SECRET_ASSIGNMENT = re.compile(
    r"(?i)\b(api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|"
    r"password|passwd|secret|token|private[_-]?key)\b(\s*[:=]\s*)([^\s,;]+)"
)
_SECRET_TOKEN = re.compile(
    r"(?i)(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"sk-[A-Za-z0-9_-]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|"
    r"AKIA[0-9A-Z]{16}|Bearer\s+[A-Za-z0-9._~+/-]{16,})"
)
_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
    re.DOTALL,
)
_INCOMPLETE_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*\Z",
    re.DOTALL,
)
_TAIL_SECRET_PREFIX = re.compile(
    r"(?i)(?:gh[pousr]_[A-Za-z0-9]{0,19}|github_pat_[A-Za-z0-9_]{0,19}|"
    r"sk-[A-Za-z0-9_-]{0,19}|xox[baprs]-[A-Za-z0-9-]{0,9}|"
    r"Bearer\s+[A-Za-z0-9._~+/-]{0,15})$"
)


def redact_terminal_output(value: str) -> str:
    """Redact complete credentials and partial credential prefixes at bounded EOF."""
    text = _PRIVATE_KEY.sub("[REDACTED PRIVATE KEY]", value)
    text = _INCOMPLETE_PRIVATE_KEY.sub("[REDACTED PRIVATE KEY]", text)
    text = _SECRET_ASSIGNMENT.sub(lambda match: match.group(1) + match.group(2) + "[REDACTED]", text)
    text = _SECRET_TOKEN.sub("[REDACTED TOKEN]", text)
    return _TAIL_SECRET_PREFIX.sub("[REDACTED TOKEN PREFIX]", text)


class TerminalOutputRedactor:
    """Redact complete output lines so secrets split across pipe chunks are not leaked."""

    def __init__(self):
        self._buffer = ""
        self._inside_private_key = False

    def feed(self, value: str, *, final: bool = False) -> str:
        self._buffer += value
        lines = self._buffer.splitlines(keepends=True)
        self._buffer = ""
        if not final and lines and not lines[-1].endswith(("\n", "\r")):
            self._buffer = lines.pop()
        output = []
        for line in lines:
            if self._inside_private_key:
                if "-----END " in line and "PRIVATE KEY-----" in line:
                    self._inside_private_key = False
                continue
            if "-----BEGIN " in line and "PRIVATE KEY-----" in line:
                output.append("[REDACTED PRIVATE KEY]\n")
                if not ("-----END " in line and "PRIVATE KEY-----" in line):
                    self._inside_private_key = True
                continue
            output.append(redact_terminal_output(line))
        if final and self._buffer:
            line, self._buffer = self._buffer, ""
            if self._inside_private_key:
                if "-----END " in line and "PRIVATE KEY-----" in line:
                    self._inside_private_key = False
            elif "-----BEGIN " in line and "PRIVATE KEY-----" in line:
                output.append("[REDACTED PRIVATE KEY]")
                if not ("-----END " in line and "PRIVATE KEY-----" in line):
                    self._inside_private_key = True
            else:
                output.append(redact_terminal_output(line))
        return "".join(output)


class TerminalScriptExecutor:
    """Run only catalog-defined read-only scripts in a trusted project directory."""

    def __init__(
        self, *, enabled: bool = False, timeout_ceiling_seconds: int = 60,
        output_ceiling_bytes: int = 1024 * 1024,
        log: Callable[[str, str], None] | None = None,
    ):
        if not isinstance(enabled, bool):
            raise ValueError("enabled must be boolean")
        if (isinstance(timeout_ceiling_seconds, bool)
                or not isinstance(timeout_ceiling_seconds, int)
                or not 1 <= timeout_ceiling_seconds <= 300):
            raise ValueError("timeout ceiling must be between 1 and 300 seconds")
        if (isinstance(output_ceiling_bytes, bool)
                or not isinstance(output_ceiling_bytes, int)
                or not 1024 <= output_ceiling_bytes <= 5 * 1024 * 1024):
            raise ValueError("output ceiling must be between 1 KiB and 5 MiB")
        self.enabled = enabled
        self.timeout_ceiling_seconds = timeout_ceiling_seconds
        self.output_ceiling_bytes = output_ceiling_bytes
        self.log = log or (lambda stream, message: None)

    @staticmethod
    def _trusted_directory(value: str | os.PathLike) -> Path:
        raw = Path(value).expanduser()
        if not raw.is_absolute():
            raise TerminalExecutionError("Project Workspace path must be absolute")
        current = Path(raw.anchor)
        for part in raw.parts[1:]:
            current = current / part
            try:
                if current.is_symlink() or (
                    hasattr(current, "is_junction") and current.is_junction()
                ):
                    raise TerminalExecutionError("Project Workspace path contains a link")
            except OSError:
                raise TerminalExecutionError("Project Workspace path cannot be inspected") from None
        try:
            resolved = raw.resolve(strict=True)
        except (OSError, RuntimeError):
            raise TerminalExecutionError("Project Workspace is unavailable") from None
        if resolved != raw or not resolved.is_dir():
            raise TerminalExecutionError("Project Workspace is not a canonical directory")
        return resolved

    @staticmethod
    def _safe_path(workspace: Path) -> str:
        entries = []
        for raw_entry in os.environ.get("PATH", "").split(os.pathsep):
            if not raw_entry:
                continue
            try:
                candidate = Path(raw_entry).expanduser().resolve(strict=True)
                if not candidate.is_dir():
                    continue
                candidate.relative_to(workspace)
                continue
            except ValueError:
                pass
            except (OSError, RuntimeError):
                continue
            entries.append(str(candidate))
        return os.pathsep.join(entries)

    @staticmethod
    def _environment(template: dict, job_home: Path, safe_path: str) -> dict[str, str]:
        allowed = set(template.get("environment_allowlist", []))
        if not allowed.issubset({"PATH", "HOME", "USERPROFILE", "SYSTEMROOT"}):
            raise TerminalExecutionError("Terminal template requests an unsupported environment variable")
        env: dict[str, str] = {}
        for name in allowed:
            if name == "PATH":
                if safe_path:
                    env[name] = safe_path
            elif name in ("HOME", "USERPROFILE"):
                env[name] = str(job_home)
            elif name == "SYSTEMROOT":
                value = os.environ.get("SYSTEMROOT") or os.environ.get("SystemRoot")
                if value:
                    env[name] = value
        # Fixed, non-user-controlled safety settings for read-only Git inspection.
        if template["executable"] == "git":
            env["GIT_OPTIONAL_LOCKS"] = "0"
            env["GIT_TERMINAL_PROMPT"] = "0"
            env["GIT_CONFIG_NOSYSTEM"] = "1"
            env["GIT_ATTR_NOSYSTEM"] = "1"
            env["GIT_PAGER"] = "cat"
            env["PAGER"] = "cat"
            # Environment config is applied after repository-local config. This
            # prevents a project-controlled fsmonitor hook or external diff/pager
            # helper from running during otherwise read-only Git inspection.
            git_config = (
                ("core.fsmonitor", "false"),
                ("diff.external", ""),
                ("core.pager", "cat"),
                ("pager.diff", "false"),
                ("pager.log", "false"),
                ("pager.show", "false"),
            )
            env["GIT_CONFIG_COUNT"] = str(len(git_config))
            for index, (key, value) in enumerate(git_config):
                env[f"GIT_CONFIG_KEY_{index}"] = key
                env[f"GIT_CONFIG_VALUE_{index}"] = value
        system_root = os.environ.get("SYSTEMROOT") or os.environ.get("SystemRoot")
        if system_root:
            env["SYSTEMROOT"] = system_root
        env["CI"] = "true"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONNOUSERSITE"] = "1"
        return env

    @staticmethod
    def _build_command(resolved: str, executable: str, argv: list[str]) -> list[str]:
        """Build fixed argv while disabling external diff and textconv helpers."""
        if executable != "git":
            return [resolved, *argv]
        if not argv:
            raise TerminalExecutionError("Git template did not provide a subcommand")
        command_args = list(argv)
        if command_args[0] in {"diff", "show"}:
            command_args = [
                command_args[0], "--no-ext-diff", "--no-textconv",
                *(arg for arg in command_args[1:] if arg not in {"--no-ext-diff", "--no-textconv"}),
            ]
        return [resolved, *command_args]

    @staticmethod
    def _sandbox_environment(env: dict[str, str]) -> dict[str, str]:
        """Return only fixed/template-approved workload variables for bubblewrap."""
        return {
            name: value for name, value in env.items()
            if name not in {"PATH", "HOME", "USERPROFILE", "SYSTEMROOT"}
        }

    @staticmethod
    def _disable_repository_filters(
        resolved: str,
        workspace: Path,
        env: dict[str, str],
        *,
        launcher: LinuxBubblewrapLauncher,
        scratch: Path,
    ) -> None:
        """Inspect repository filter names inside the same OS sandbox as the job."""
        sandbox = None
        try:
            sandbox = launcher.build(
                executable=resolved,
                argv=["config", "--name-only", "--null", "--list"],
                workspace=workspace,
                scratch=scratch,
                environment=TerminalScriptExecutor._sandbox_environment(env),
            )
            result = subprocess.run(
                list(sandbox.argv),
                cwd=str(workspace),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                shell=False,
                close_fds=True,
                timeout=5,
                check=False,
                pass_fds=(sandbox.seccomp_fd,) if os.name == "posix" else (),
            )
        except (OSError, subprocess.TimeoutExpired, LinuxSandboxError, ValueError):
            raise TerminalExecutionError(
                "Git repository filter configuration could not be inspected safely"
            ) from None
        finally:
            if sandbox is not None:
                sandbox.close()
        if result.returncode != 0:
            raise TerminalExecutionError(
                "Git repository filter configuration could not be inspected safely"
            )

        drivers: dict[str, str] = {}
        for raw_key in result.stdout.split(b"\0"):
            if not raw_key:
                continue
            key = raw_key.decode("utf-8", "replace")
            section, separator, setting = key.rpartition(".")
            if not separator or setting.casefold() not in {"clean", "smudge", "process", "required"}:
                continue
            if not section.casefold().startswith("filter."):
                continue
            driver = section[len("filter."):]
            if driver:
                drivers.setdefault(driver, driver)

        index = int(env.get("GIT_CONFIG_COUNT", "0"))
        for driver in drivers.values():
            for setting, value in (
                ("clean", ""), ("smudge", ""), ("process", ""), ("required", "false")
            ):
                env[f"GIT_CONFIG_KEY_{index}"] = f"filter.{driver}.{setting}"
                env[f"GIT_CONFIG_VALUE_{index}"] = value
                index += 1
        env["GIT_CONFIG_COUNT"] = str(index)

    @staticmethod
    def _cleanup_execution_workspace(*, projection, private_parent, job_home):
        """Delete only after the caller has proven the Windows Job Object drained."""
        if private_parent is not None:
            if projection is not None:
                projection.close()
            if private_parent.exists():
                remaining = list(private_parent.iterdir())
                if remaining:
                    raise TerminalExecutionError(
                        "Windows PSEC private parent contains unverified orphan entries; "
                        f"preserving {private_parent}"
                    )
                private_parent.rmdir()
            if private_parent.exists():
                raise TerminalExecutionError(
                    f"Windows PSEC private parent cleanup incomplete: {private_parent}"
                )
            return
        if job_home is not None and job_home.exists():
            shutil.rmtree(job_home)
        if job_home is not None and job_home.exists():
            raise TerminalExecutionError(
                f"Terminal temporary HOME cleanup incomplete: {job_home}"
            )

    @staticmethod
    def _disable_repository_filters_windows(
        resolved: str,
        workspace: Path,
        env: dict[str, str],
        *,
        launcher: WindowsPsecLauncher,
        scratch: Path,
        cleanup_state: dict | None = None,
    ) -> None:
        """Inspect Git filter names inside a PSEC process before the main Git command."""
        cleanup_state = cleanup_state if cleanup_state is not None else {"safe_to_cleanup": True}
        process = None
        chunks: queue.Queue[bytes | None] = queue.Queue(maxsize=8)
        output = bytearray()
        reader = None
        try:
            cleanup_state["safe_to_cleanup"] = False
            process = launcher.launch(
                [resolved, "config", "--name-only", "--null", "--list"],
                workspace=workspace,
                scratch=scratch,
                environment=env,
            )

            def read_output():
                try:
                    while True:
                        chunk = process.stdout.read(4096)
                        if not chunk:
                            break
                        chunks.put(chunk)
                finally:
                    chunks.put(None)

            reader = threading.Thread(target=read_output, name="dcp-git-filter-config", daemon=True)
            reader.start()
            deadline = time.monotonic() + 5
            reader_done = False
            while not reader_done:
                if time.monotonic() >= deadline:
                    process.terminate_tree()
                    raise TerminalExecutionError(
                        "Git repository filter configuration could not be inspected safely"
                    )
                try:
                    chunk = chunks.get(timeout=0.05)
                except queue.Empty:
                    continue
                if chunk is None:
                    reader_done = True
                    continue
                if len(output) + len(chunk) > 65536:
                    process.terminate_tree()
                    raise TerminalExecutionError(
                        "Git repository filter configuration exceeded its output limit"
                    )
                output.extend(chunk)
            if process.wait(timeout=5) != 0:
                raise TerminalExecutionError(
                    "Git repository filter configuration could not be inspected safely"
                )
        except (OSError, subprocess.TimeoutExpired, WindowsPsecError, ValueError):
            if process is not None:
                try:
                    process.terminate_tree()
                except Exception:
                    pass
            raise TerminalExecutionError(
                "Git repository filter configuration could not be inspected safely"
            ) from None
        finally:
            if reader is not None:
                reader.join(timeout=2)
            if process is not None:
                process.close()
                cleanup_state["safe_to_cleanup"] = True

        drivers: dict[str, str] = {}
        for raw_key in bytes(output).split(b"\0"):
            if not raw_key:
                continue
            key = raw_key.decode("utf-8", "replace")
            section, separator, setting = key.rpartition(".")
            if not separator or setting.casefold() not in {"clean", "smudge", "process", "required"}:
                continue
            if not section.casefold().startswith("filter."):
                continue
            driver = section[len("filter."):]
            if driver:
                drivers.setdefault(driver, driver)

        index = int(env.get("GIT_CONFIG_COUNT", "0"))
        for driver in drivers.values():
            for setting, value in (
                ("clean", ""), ("smudge", ""), ("process", ""), ("required", "false")
            ):
                env[f"GIT_CONFIG_KEY_{index}"] = f"filter.{driver}.{setting}"
                env[f"GIT_CONFIG_VALUE_{index}"] = value
                index += 1
        env["GIT_CONFIG_COUNT"] = str(index)

    @staticmethod
    def _log_chunks(value: str, max_bytes: int = 7000):
        current = []
        current_bytes = 0
        for char in value:
            size = len(char.encode("utf-8"))
            if current and current_bytes + size > max_bytes:
                yield "".join(current)
                current = []
                current_bytes = 0
            current.append(char)
            current_bytes += size
        if current:
            yield "".join(current)

    @staticmethod
    def _linux_process_identity(pid: int) -> tuple[str, str, int] | None:
        """Return process state, start time and parent PID from /proc."""
        try:
            raw = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
        except (FileNotFoundError, ProcessLookupError, PermissionError, OSError):
            return None
        fields = raw[raw.rfind(")") + 2 :].split()
        if len(fields) <= 19:
            return None
        try:
            parent_pid = int(fields[1])
        except ValueError:
            return None
        return fields[0], fields[19], parent_pid

    @staticmethod
    def _linux_descendants(
        root_pid: int,
        root_start_time: str,
        known: dict[int, tuple[str, int]] | None = None,
    ) -> dict[int, tuple[str, int]]:
        """Pin each discovered child with a pidfd and verify its parent identity."""
        pidfd_open = getattr(os, "pidfd_open", None)
        if not callable(pidfd_open):
            raise TerminalExecutionError("Safe Linux descendant cleanup requires pidfd_open")
        known = known or {}
        descendants: dict[int, tuple[str, int]] = {}
        pending = [(root_pid, root_start_time)]
        visited = {root_pid}
        while pending:
            current, current_start = pending.pop()
            parent_before = TerminalScriptExecutor._linux_process_identity(current)
            if (
                parent_before is None
                or parent_before[1] != current_start
                or parent_before[0] in {"Z", "X"}
            ):
                continue
            children_file = Path(f"/proc/{current}/task/{current}/children")
            try:
                child_pids = [
                    int(value)
                    for value in children_file.read_text(encoding="ascii").split()
                ]
            except (FileNotFoundError, ProcessLookupError, PermissionError, OSError, ValueError):
                continue
            parent_after = TerminalScriptExecutor._linux_process_identity(current)
            if (
                parent_after is None
                or parent_after[1] != current_start
                or parent_after[0] in {"Z", "X"}
            ):
                continue
            for child_pid in child_pids:
                if child_pid in visited:
                    continue
                visited.add(child_pid)
                existing = known.get(child_pid)
                if existing is not None:
                    child_start, _child_pidfd = existing
                    pending.append((child_pid, child_start))
                    continue
                try:
                    child_pidfd = pidfd_open(child_pid, 0)
                except ProcessLookupError:
                    continue
                except OSError as exc:
                    raise TerminalExecutionError(
                        "Unable to pin a discovered Linux descendant"
                    ) from exc
                child_identity = TerminalScriptExecutor._linux_process_identity(child_pid)
                parent_verify = TerminalScriptExecutor._linux_process_identity(current)
                if (
                    child_identity is None
                    or child_identity[0] in {"Z", "X"}
                    or child_identity[2] != current
                    or parent_verify is None
                    or parent_verify[1] != current_start
                    or parent_verify[0] in {"Z", "X"}
                ):
                    os.close(child_pidfd)
                    continue
                child_start = child_identity[1]
                descendants[child_pid] = (child_start, child_pidfd)
                pending.append((child_pid, child_start))
        return descendants

    @staticmethod
    def _linux_descendants_if_identity_matches(
        root_pid: int,
        expected_start_time: str,
        known: dict[int, tuple[str, int]] | None = None,
    ) -> dict[int, tuple[str, int]]:
        """Enumerate children only while the root PID still names the pinned process."""
        identity = TerminalScriptExecutor._linux_process_identity(root_pid)
        if (
            identity is None
            or identity[1] != expected_start_time
            or identity[0] in {"Z", "X"}
        ):
            return {}
        return TerminalScriptExecutor._linux_descendants(
            root_pid, expected_start_time, known
        )

    @staticmethod
    def _signal_linux_pid(
        pid: int, start_time: str, signum: int, pidfd: int | None = None
    ) -> None:
        """Signal only the process object pinned during descendant discovery."""
        pidfd_send_signal = getattr(signal, "pidfd_send_signal", None)
        if not callable(pidfd_send_signal):
            raise TerminalExecutionError(
                "Safe Linux descendant cleanup requires pidfd_send_signal"
            )
        owned_pidfd = pidfd is None
        if pidfd is None:
            pidfd_open = getattr(os, "pidfd_open", None)
            if not callable(pidfd_open):
                raise TerminalExecutionError(
                    "Safe Linux descendant cleanup requires pidfd_open"
                )
            try:
                pidfd = pidfd_open(pid, 0)
            except ProcessLookupError:
                return
            except OSError as exc:
                raise TerminalExecutionError(
                    "Unable to open a stable process handle for Linux descendant cleanup"
                ) from exc
        try:
            identity = TerminalScriptExecutor._linux_process_identity(pid)
            if identity is None or identity[1] != start_time or identity[0] in {"Z", "X"}:
                return
            try:
                pidfd_send_signal(pidfd, signum)
            except ProcessLookupError:
                return
            except OSError as exc:
                raise TerminalExecutionError(
                    "Unable to signal the pinned Linux descendant process"
                ) from exc
        finally:
            if owned_pidfd:
                os.close(pidfd)

    @staticmethod
    def _terminate_tree(process) -> None:
        terminate_tree = getattr(process, "terminate_tree", None)
        if callable(terminate_tree):
            terminate_tree()
            return
        if os.name == "nt":
            if process.poll() is not None:
                return
            raise TerminalExecutionError(
                "Windows Terminal process is not owned by a PSEC Job Object"
            )

        # The leader identity and pidfd are captured immediately after spawn,
        # before any caller can poll/reap the child. Keep the pidfd open until
        # run() finishes so cleanup never has to rediscover the leader by PID.
        leader_pidfd = getattr(process, "_dcp_linux_pidfd", None)
        leader_start_time = getattr(process, "_dcp_linux_start_time", None)
        descendants: dict[int, tuple[str, int]] = getattr(
            process, "_dcp_linux_descendants", None
        )
        if descendants is None:
            descendants = {}
            process._dcp_linux_descendants = descendants

        def collect_tree() -> None:
            roots: list[tuple[int, str]] = []
            if leader_start_time is not None:
                roots.append((process.pid, leader_start_time))
            roots.extend(
                (pid, identity[0]) for pid, identity in list(descendants.items())
            )
            for root_pid, expected_start_time in roots:
                children = TerminalScriptExecutor._linux_descendants_if_identity_matches(
                    root_pid, expected_start_time, descendants
                )
                for child_pid, identity in children.items():
                    if child_pid in descendants:
                        os.close(identity[1])
                    else:
                        descendants[child_pid] = identity

        def signal_descendants(signum: int) -> None:
            for child_pid, (start_time, pidfd) in reversed(list(descendants.items())):
                TerminalScriptExecutor._signal_linux_pid(
                    child_pid, start_time, signum, pidfd
                )

        def signal_original_process_group(signum: int) -> None:
            if leader_pidfd is None:
                return
            try:
                signal.pidfd_send_signal(leader_pidfd, signum)
            except ProcessLookupError:
                pass
            except OSError as exc:
                raise TerminalExecutionError(
                    "Unable to signal the pinned Linux Terminal leader"
                ) from exc

        collect_tree()
        signal_descendants(signal.SIGTERM)
        signal_original_process_group(signal.SIGTERM)

        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            collect_tree()
            signal_descendants(signal.SIGTERM)
            signal_original_process_group(signal.SIGTERM)
            try:
                process.wait(timeout=0.02)
            except subprocess.TimeoutExpired:
                pass
            alive = any(
                (identity := TerminalScriptExecutor._linux_process_identity(pid)) is not None
                and identity[1] == start_time
                and identity[0] not in {"Z", "X"}
                for pid, (start_time, _pidfd) in descendants.items()
            )
            if process.poll() is not None and not alive:
                return
            time.sleep(0.02)

        # Stop all known descendants and the original process group before the
        # final scan/kill. Every PID traversal and signal is identity-pinned.
        for _ in range(3):
            collect_tree()
            signal_descendants(signal.SIGSTOP)
            signal_original_process_group(signal.SIGSTOP)
            time.sleep(0.01)
        collect_tree()
        signal_descendants(signal.SIGKILL)
        signal_original_process_group(signal.SIGKILL)
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired as exc:
            # Never hold the Runner worker indefinitely if the leader is stuck
            # in uninterruptible sleep even after SIGKILL.
            raise TerminalExecutionError(
                "Linux Terminal process did not drain within the final cleanup deadline"
            ) from exc

    def run(
        self, job_id: str, worker_id: str, workspace_path: str | os.PathLike,
        template_id: str, parameters: dict, expected_template_digest: str,
        *, cancel_requested: Callable[[], bool] | None = None,
    ) -> TerminalExecutionResult:
        if not self.enabled:
            raise TerminalExecutionError("Terminal execution is disabled on this Runner")
        assessment = assess_isolation_backend()
        try:
            require_verified_isolation(assessment)
        except RuntimeError:
            raise TerminalExecutionError(
                "Terminal execution is blocked: verified OS isolation is unavailable"
            ) from None
        if assessment.platform not in {"linux", "windows"}:
            raise TerminalExecutionError(
                "Terminal execution is blocked: this Runner has no integrated isolation launcher for the host platform"
            )
        workspace = self._trusted_directory(workspace_path)
        try:
            template = preview_template(template_id, parameters)
        except (ValueError, TypeError) as exc:
            raise TerminalExecutionError(str(exc)) from None
        if (template.get("execution_enabled") is not True
                or template.get("mutation_class") != "read-only"
                or template.get("network") != "denied"
                or template.get("approval_required") is not False
                or template.get("working_directory_policy") != "assigned_workspace_required"):
            raise TerminalExecutionError("Terminal template is not enabled for the read-only execution policy")
        if template_version_digest(template_id, parameters) != expected_template_digest:
            raise TerminalExecutionError("Terminal template version changed after authorization")
        executable = template.get("executable")
        argv = template.get("argv")
        if (executable not in _EXECUTABLES or not isinstance(argv, list)
                or len(argv) > 32 or any(not isinstance(arg, str) or "\x00" in arg for arg in argv)):
            raise TerminalExecutionError("Terminal template resolved an unsafe command")
        safe_path = self._safe_path(workspace)
        if assessment.platform == "linux":
            # bubblewrap exposes only the system-managed /usr/bin runtime tree.
            # Do not select tools from /usr/local, a user PATH, or the project.
            linux_names = {
                "git": ("git",),
                "python": ("python", "python3"),
                "node": ("node",),
            }
            resolved = next(
                (
                    candidate
                    for name in linux_names[executable]
                    if (candidate := shutil.which(name, path="/usr/bin"))
                ),
                None,
            )
            if not resolved:
                raise TerminalExecutionError(
                    "Required Terminal executable is unavailable in the approved /usr/bin runtime"
                )
        else:
            resolved = shutil.which(executable, path=safe_path)
            if not resolved:
                raise TerminalExecutionError("Required Terminal executable is unavailable")
        resolved_path = Path(resolved).resolve(strict=True)
        if (not resolved_path.is_file()
                or resolved_path.suffix.lower() in (".bat", ".cmd")
                or (assessment.platform == "windows" and resolved_path.suffix.lower() != ".exe")):
            raise TerminalExecutionError("Terminal executable is not a trusted native binary")
        try:
            resolved_path.relative_to(workspace)
            raise TerminalExecutionError("Terminal executable cannot be loaded from the Project Workspace")
        except ValueError:
            pass
        resolved = str(resolved_path)
        projection = None
        private_parent = None
        execution_workspace = workspace
        job_home = None
        if assessment.platform == "windows":
            try:
                private_parent = Path(tempfile.mkdtemp(prefix="dcp-terminal-private-"))
                projection = create_workspace_projection(workspace, private_parent)
                execution_workspace = projection.workspace
                job_home = projection.scratch
                self.log(
                    "system",
                    "Windows PSEC projection created; "
                    f"manifest={projection.manifest_sha256}; entries={len(projection.manifest)}",
                )
            except Exception as exc:
                if private_parent is not None:
                    try:
                        self._cleanup_execution_workspace(
                            projection=None, private_parent=private_parent, job_home=None
                        )
                    except Exception as cleanup_exc:
                        self.log("system", f"Preserving failed projection parent: {cleanup_exc}")
                raise TerminalExecutionError(
                    "Windows PSEC workspace projection could not be created safely"
                ) from exc
        else:
            job_home = Path(tempfile.mkdtemp(prefix="dcp-terminal-home-"))

        try:
            job_home = job_home.resolve(strict=True)
            try:
                job_home.relative_to(workspace)
            except ValueError:
                pass
            else:
                self._cleanup_execution_workspace(
                    projection=projection, private_parent=private_parent, job_home=job_home
                )
                raise TerminalExecutionError(
                    "Temporary Terminal HOME must be outside the Project Workspace"
                )
            if os.name == "posix":
                os.chmod(job_home, 0o700)
        except OSError as exc:
            try:
                self._cleanup_execution_workspace(
                    projection=projection, private_parent=private_parent, job_home=job_home
                )
            except Exception as cleanup_exc:
                self.log("system", f"Temporary Terminal cleanup blocked: {cleanup_exc}")
            raise TerminalExecutionError(
                "Temporary Terminal environment could not be secured"
            ) from exc
        env = self._environment(template, job_home, safe_path)
        launcher = None
        if assessment.platform == "linux":
            try:
                launcher = LinuxBubblewrapLauncher()
            except (LinuxSandboxError, OSError, ValueError):
                self._cleanup_execution_workspace(
                    projection=projection, private_parent=private_parent, job_home=job_home
                )
                raise TerminalExecutionError(
                    "Linux bubblewrap sandbox could not be constructed safely"
                ) from None
        else:
            try:
                launcher = WindowsPsecLauncher()
            except (WindowsPsecError, OSError, ValueError):
                self._cleanup_execution_workspace(
                    projection=projection, private_parent=private_parent, job_home=job_home
                )
                raise TerminalExecutionError(
                    "Windows PSEC sandbox could not be constructed safely"
                ) from None
        if executable == "git":
            try:
                if assessment.platform == "linux":
                    self._disable_repository_filters(
                        resolved, workspace, env, launcher=launcher, scratch=job_home
                    )
                else:
                    filter_cleanup_state = {"safe_to_cleanup": True}
                    self._disable_repository_filters_windows(
                        resolved,
                        execution_workspace,
                        env,
                        launcher=launcher,
                        scratch=job_home,
                        cleanup_state=filter_cleanup_state,
                    )
            except (TerminalExecutionError, WindowsPsecError) as exc:
                if (
                    assessment.platform != "windows"
                    or filter_cleanup_state.get("safe_to_cleanup", True)
                ):
                    self._cleanup_execution_workspace(
                        projection=projection,
                        private_parent=private_parent,
                        job_home=job_home,
                    )
                else:
                    self.log(
                        "system",
                        "PSEC Git-filter Job Object drain not proven; preserving "
                        f"workspace projection at {projection.root if projection else private_parent}",
                    )
                if isinstance(exc, TerminalExecutionError):
                    raise
                raise TerminalExecutionError(
                    "Git repository filter configuration cleanup was not verified"
                ) from exc
        timeout = min(int(template["timeout_seconds"]), self.timeout_ceiling_seconds)
        output_limit = min(int(template["max_output_bytes"]), self.output_ceiling_bytes)
        command = self._build_command(resolved, executable, argv)
        sandbox_command = None
        if assessment.platform == "linux":
            try:
                sandbox_command = launcher.build(
                    executable=resolved,
                    argv=command[1:],
                    workspace=workspace,
                    scratch=job_home,
                    environment=self._sandbox_environment(env),
                )
            except (LinuxSandboxError, OSError, ValueError):
                self._cleanup_execution_workspace(
                    projection=projection, private_parent=private_parent, job_home=job_home
                )
                raise TerminalExecutionError(
                    "Linux bubblewrap sandbox could not be constructed safely"
                ) from None

        # The Windows launcher applies PSEC before CreateProcessW and assigns the
        # suspended process to a kill-on-close Job Object before resuming it.
        process_drained = True
        started = time.monotonic()
        try:
            if assessment.platform == "linux":
                creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
                process = subprocess.Popen(
                    list(sandbox_command.argv), cwd=str(workspace), env=env,
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, shell=False, close_fds=True,
                    start_new_session=True, creationflags=creationflags,
                    bufsize=0, pass_fds=(sandbox_command.seccomp_fd,),
                )
                pidfd_open = getattr(os, "pidfd_open", None)
                pidfd_send_signal = getattr(signal, "pidfd_send_signal", None)
                if not callable(pidfd_open) or not callable(pidfd_send_signal):
                    process.kill()
                    process.wait(timeout=2)
                    raise TerminalExecutionError(
                        "Safe Linux Terminal cleanup requires pidfd support"
                    )
                try:
                    process._dcp_linux_pidfd = pidfd_open(process.pid, 0)
                    leader_identity = self._linux_process_identity(process.pid)
                    if leader_identity is None:
                        raise TerminalExecutionError(
                            "Linux Terminal leader identity could not be pinned after spawn"
                        )
                    process._dcp_linux_start_time = leader_identity[1]
                except Exception:
                    if getattr(process, "_dcp_linux_pidfd", None) is not None:
                        os.close(process._dcp_linux_pidfd)
                        process._dcp_linux_pidfd = None
                    process.kill()
                    process.wait(timeout=2)
                    raise
            else:
                process = launcher.launch(
                    command,
                    workspace=execution_workspace,
                    scratch=job_home,
                    environment=env,
                )
            process_drained = False
        except (OSError, ValueError, WindowsPsecError, TerminalExecutionError) as exc:
            if projection is not None:
                self.log(
                    "system",
                    "Windows PSEC launch cleanup not proven; preserving workspace projection at "
                    f"{projection.root}",
                )
            else:
                self._cleanup_execution_workspace(
                    projection=projection, private_parent=private_parent, job_home=job_home
                )
            raise TerminalExecutionError(
                "OS isolation launcher could not be started"
            ) from exc
        finally:
            if sandbox_command is not None:
                # The child inherited only the explicitly passed seccomp descriptor.
                sandbox_command.close()

        chunks: queue.Queue[bytes | None] = queue.Queue(maxsize=8)

        def read_output():
            try:
                while True:
                    chunk = process.stdout.read(4096)
                    if not chunk:
                        break
                    chunks.put(chunk)
            finally:
                chunks.put(None)

        reader = threading.Thread(target=read_output, name="dcp-terminal-output", daemon=True)
        reader.start()
        output_bytes = 0
        decoder = codecs.getincrementaldecoder("utf-8")()
        redactor = TerminalOutputRedactor()
        output_exceeded = False
        timed_out = False
        cancelled = False
        reader_done = False
        deadline = started + timeout
        try:
            while not reader_done or process.poll() is None:
                if process.poll() is None:
                    try:
                        should_cancel = cancel_requested is not None and cancel_requested()
                    except Exception:
                        raise TerminalExecutionError("Runner could not renew the active Job lease") from None
                    if should_cancel:
                        cancelled = True
                        self._terminate_tree(process)
                    elif time.monotonic() >= deadline:
                        timed_out = True
                        self._terminate_tree(process)
                try:
                    chunk = chunks.get(timeout=0.05)
                except queue.Empty:
                    continue
                if chunk is None:
                    reader_done = True
                    continue
                remaining = max(0, output_limit - output_bytes)
                accepted = chunk[:remaining]
                output_bytes += len(accepted)
                if accepted:
                    # The decoder preserves UTF-8 across pipe chunks. The redactor
                    # buffers incomplete lines/private-key blocks before emitting
                    # safe text, so credentials split across chunks are never logged.
                    decoded = decoder.decode(accepted, final=False)
                    safe_text = redactor.feed(decoded)
                    for message in self._log_chunks(safe_text, max_bytes=4096):
                        self.log("stdout", message)
                if len(accepted) != len(chunk):
                    output_exceeded = True
                    self._terminate_tree(process)
            try:
                return_code = process.wait(timeout=5)
                process_drained = True
            except subprocess.TimeoutExpired:
                self._terminate_tree(process)
                return_code = process.wait(timeout=5)
                process_drained = True
            reader.join(timeout=2)
            decoded_tail = decoder.decode(b"", final=True)
            safe_tail = redactor.feed(decoded_tail, final=True)
            for message in self._log_chunks(safe_tail, max_bytes=4096):
                self.log("stdout", message)
            duration = round(time.monotonic() - started, 3)
            if cancelled:
                outcome, error = "cancelled", "TERMINAL_CANCELLED"
            elif timed_out:
                outcome, error = "failed", "TERMINAL_TIMEOUT"
            elif output_exceeded:
                outcome, error = "failed", "TERMINAL_OUTPUT_LIMIT"
            elif return_code != 0:
                outcome, error = "failed", "TERMINAL_EXIT_NONZERO"
            else:
                outcome, error = "succeeded", None
            self.log("system", f"Terminal execution {outcome}; exit={return_code}; duration={duration}s; output={output_bytes} bytes")
            return TerminalExecutionResult(
                outcome=outcome, command=tuple(command), return_code=return_code,
                duration_seconds=duration, output_bytes=output_bytes, error_code=error,
            )
        except Exception:
            self._terminate_tree(process)
            try:
                process.wait(timeout=5)
                process_drained = True
            except subprocess.TimeoutExpired:
                process_drained = False
            while reader.is_alive():
                try:
                    chunks.get(timeout=0.05)
                except queue.Empty:
                    pass
            reader.join(timeout=1)
            raise
        finally:
            close_error = None
            close_process = getattr(process, "close", None)
            try:
                if callable(close_process):
                    close_process()
                elif projection is not None:
                    raise TerminalExecutionError(
                        "Windows PSEC process facade lacks Job Object drain verification"
                    )
                elif process.stdout is not None and not process.stdout.closed:
                    process.stdout.close()
            except Exception as exc:
                close_error = exc

            if projection is not None and close_error is not None:
                self.log(
                    "system",
                    "PSEC Job Object drain/close not verified; preserving workspace "
                    f"projection at {projection.root}: {type(close_error).__name__}: {close_error}",
                )
                raise TerminalExecutionError(
                    "PSEC Job Object drain/close was not verified; workspace projection preserved"
                ) from close_error

            descendant_pidfds = getattr(process, "_dcp_linux_descendants", {})
            for _descendant_pid, (_start_time, descendant_pidfd) in list(descendant_pidfds.items()):
                try:
                    os.close(descendant_pidfd)
                except OSError as exc:
                    if close_error is None:
                        close_error = exc
            descendant_pidfds.clear()

            leader_pidfd = getattr(process, "_dcp_linux_pidfd", None)
            if leader_pidfd is not None:
                try:
                    os.close(leader_pidfd)
                    process._dcp_linux_pidfd = None
                except OSError as exc:
                    if close_error is None:
                        close_error = exc

            if projection is None and not process_drained:
                self.log(
                    "system",
                    f"Terminal process drain not verified; preserving temporary HOME {job_home}",
                )
                raise TerminalExecutionError(
                    "Terminal process drain was not verified; temporary HOME preserved"
                )

            if close_error is not None:
                self.log("system", f"Terminal stdout close warning: {close_error}")

            try:
                self._cleanup_execution_workspace(
                    projection=projection,
                    private_parent=private_parent,
                    job_home=job_home,
                )
            except Exception as exc:
                self.log(
                    "system",
                    f"Terminal execution workspace cleanup failed: {type(exc).__name__}: {exc}",
                )
                raise TerminalExecutionError(
                    "Terminal execution workspace cleanup could not be verified"
                ) from exc
