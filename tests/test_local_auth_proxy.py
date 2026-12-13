
import http.cookiejar
import json
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import (
    HTTPCookieProcessor,
    Request,
    build_opener,
    urlopen,
)

from tools import local_auth_proxy as auth


def _browser_ready(browser_name):
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as playwright:
            browser_type = getattr(playwright, browser_name)
            return Path(browser_type.executable_path).is_file()
    except Exception:
        return False


def _chromium_ready():
    return _browser_ready("chromium")


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class OwnerCredentialSetupTests(unittest.TestCase):
    def test_first_time_setup_requires_fourteen_character_password(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "owner-auth.json"
            with patch("builtins.input", return_value="owner-kept"), patch(
                "tools.local_auth_proxy.getpass.getpass",
                side_effect=["x" * 13, "new-owner-passphrase", "new-owner-passphrase"],
            ):
                record = auth.load_or_create_credentials(path)
            self.assertTrue(
                auth.verify_password(record, "owner-kept", "new-owner-passphrase")
            )
            self.assertFalse(auth.verify_password(record, "owner-kept", "x" * 13))
            if os.name != "nt":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)


class LocalAuthProxyEndToEndTests(unittest.TestCase):

    @classmethod
    def _cleanup_resources(cls):
        """Stop test servers and release all temporary resources."""
        try:
            if hasattr(cls, "httpd"):
                try:
                    if (
                        hasattr(cls, "thread")
                        and cls.thread.is_alive()
                    ):
                        cls.httpd.shutdown()
                finally:
                    cls.httpd.server_close()
        finally:
            try:
                if hasattr(cls, "thread"):
                    cls.thread.join(timeout=5)
            finally:
                try:
                    if hasattr(cls, "gateway"):
                        if cls.gateway.poll() is None:
                            cls.gateway.terminate()

                        try:
                            cls.gateway.wait(timeout=10)
                        except subprocess.TimeoutExpired:
                            cls.gateway.kill()
                            cls.gateway.wait(timeout=5)
                        finally:
                            if cls.gateway.stderr is not None:
                                cls.gateway.stderr.close()
                finally:
                    if hasattr(cls, "temp"):
                        cls.temp.cleanup()

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.local_port = free_port()
        cls.gateway_port = free_port()

        while cls.gateway_port == cls.local_port:
            cls.gateway_port = free_port()

        auth.PORT = cls.local_port

        cls.token = "test-gateway-token-never-sent-to-browser"
        cls.secret = "test-proxy-hmac-secret-" + ("x" * 48)
        cls.gateway_db = str(
            Path(cls.temp.name) / "gateway.sqlite3"
        )
        cls.workspace_root = Path(cls.temp.name) / "workspaces"
        cls.jobs_db = cls.gateway_db + ".jobs"

        env = os.environ.copy()
        env.update({
            "DCP_GATEWAY_HOST": "127.0.0.1",
            "DCP_GATEWAY_PORT": str(cls.gateway_port),
            "DCP_GATEWAY_API_TOKEN": cls.token,
            "DCP_TRUSTED_PROXY_HMAC_SECRET": cls.secret,
            "DCP_TRUSTED_PROXY_MODE": "local-owner",
            "DCP_PUBLIC_ORIGIN": (
                f"http://127.0.0.1:{cls.local_port}"
            ),
            "DCP_GATEWAY_DATABASE": cls.gateway_db,
            "DCP_GATEWAY_JOBS_DATABASE": cls.jobs_db,
            "DCP_RUNNER_WORKSPACE_ROOT": str(cls.workspace_root),
            "DCP_GATEWAY_PROVISIONING_ENABLED": "false",
            "DCP_GATEWAY_OWNER_APPROVED": "false",
        })

        cls.gateway = subprocess.Popen(
            [sys.executable, "-m", "tools.cloud_gateway.server"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )

        try:
            for _ in range(60):
                if cls.gateway.poll() is not None:
                    stderr = cls.gateway.stderr.read().decode(
                        errors="replace"
                    )
                    raise RuntimeError(
                        "Gateway failed to start: " + stderr
                    )

                try:
                    with urlopen(
                        f"http://127.0.0.1:{cls.gateway_port}/healthz",
                        timeout=1,
                    ):
                        break
                except Exception:
                    time.sleep(0.2)
            else:
                raise RuntimeError("Gateway health timeout")

            record = auth.password_record(
                "owner-test",
                "correct horse battery staple 2026!",
            )

            cls.app = auth.LocalAuthProxy(
                record,
                cls.token,
                cls.secret,
                cls.gateway_port,
            )

            cls.httpd = auth.ThreadingHTTPServer(
                ("127.0.0.1", cls.local_port),
                auth.make_handler(
                    cls.app,
                    Path(__file__).resolve().parents[1] / "dashboard",
                ),
            )

            cls.thread = threading.Thread(
                target=cls.httpd.serve_forever,
                daemon=True,
            )
            cls.thread.start()

            cls.base = f"http://127.0.0.1:{cls.local_port}"
            cls.cookie_jar = http.cookiejar.CookieJar()
            cls.opener = build_opener(
                HTTPCookieProcessor(cls.cookie_jar)
            )

        except Exception:
            try:
                cls._cleanup_resources()
            except Exception:
                # Preserve the original setup exception.
                pass
            raise

    @classmethod
    def tearDownClass(cls):
        cls._cleanup_resources()

    def request(
        self,
        path,
        method="GET",
        data=None,
        csrf=None,
        origin=True,
        idempotency_key=None,
    ):
        headers = {
            "Accept": "application/json",
        }

        if origin:
            headers["Origin"] = self.base

        if data is not None:
            headers["Content-Type"] = "application/json"

        if csrf:
            headers["X-CSRF-Token"] = csrf
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        req = Request(
            self.base + path,
            data=(
                json.dumps(data).encode()
                if data is not None
                else None
            ),
            headers=headers,
            method=method,
        )

        try:
            with self.opener.open(req, timeout=5) as response:
                return (
                    response.status,
                    response.headers,
                    response.read(),
                )
        except HTTPError as exc:
            try:
                return (
                    exc.code,
                    exc.headers,
                    exc.read(),
                )
            finally:
                exc.close()

    def test_full_login_gateway_session_logout_flow(self):
        status, headers, body = self.request(
            "/api/auth/session"
        )

        self.assertEqual(status, 200)
        self.assertIn(
            "HttpOnly",
            headers.get("Set-Cookie", ""),
        )
        self.assertIn(
            "SameSite=Strict",
            headers.get("Set-Cookie", ""),
        )

        preauth = json.loads(body)

        self.assertFalse(preauth["authenticated"])
        self.assertGreaterEqual(
            len(preauth["csrfToken"]),
            32,
        )

        denied, _, _ = self.request(
            "/api/cloud-runners/status"
        )
        self.assertEqual(denied, 401)

        extra_field, _, _ = self.request(
            "/api/auth/login",
            "POST",
            {
                "username": "owner-test",
                "password": "correct horse battery staple 2026!",
                "role": "owner",
            },
            preauth["csrfToken"],
        )
        self.assertEqual(extra_field, 400)

        denied, _, _ = self.request(
            "/api/auth/login",
            "POST",
            {
                "username": "owner-test",
                "password": "wrong-password",
            },
            preauth["csrfToken"],
        )
        self.assertEqual(denied, 401)

        logged_in, _, _ = self.request(
            "/api/auth/login",
            "POST",
            {
                "username": "owner-test",
                "password": "correct horse battery staple 2026!",
            },
            preauth["csrfToken"],
        )
        self.assertEqual(logged_in, 200)
        self.assertNotIn("127.0.0.1", self.app.failures)

        session_status, _, session_body = self.request(
            "/api/auth/session"
        )

        self.assertEqual(session_status, 200)

        session = json.loads(session_body)

        self.assertTrue(session["authenticated"])
        self.assertEqual(
            session["user"]["role"],
            "owner",
        )

        # Verify that the browser session becomes a valid signed
        # proxy identity accepted by the Gateway.
        api_status, _, api_body = self.request(
            "/api/cloud-runners/status"
        )

        self.assertEqual(
            api_status,
            200,
            api_body.decode(errors="replace"),
        )

        api = json.loads(api_body)

        self.assertEqual(api["gateway"], "READY")
        self.assertFalse(api["provisioning_enabled"])

        gates_status, _, gates_body = self.request("/api/infrastructure/gates")
        self.assertEqual(gates_status, 200, gates_body.decode(errors="replace"))
        gates = json.loads(gates_body)["gates"]
        self.assertFalse(gates["cloud_provisioning"]["enabled"])
        self.assertFalse(gates["vm_creation"]["enabled"])

        gate_off, _, gate_off_body = self.request(
            "/api/infrastructure/gates/vm_creation", "POST",
            {"enabled": False}, session["csrfToken"],
        )
        self.assertEqual(gate_off, 200, gate_off_body.decode(errors="replace"))
        self.assertFalse(json.loads(gate_off_body)["gate"]["enabled"])

        gate_on, _, gate_on_body = self.request(
            "/api/infrastructure/gates/vm_creation", "POST",
            {"enabled": True, "confirmation": "ENABLE VM CREATION"},
            session["csrfToken"],
        )
        self.assertEqual(gate_on, 503, gate_on_body.decode(errors="replace"))
        self.assertIn("not ready", json.loads(gate_on_body)["error"])

        no_csrf, _, _ = self.request(
            "/api/auth/logout",
            "POST",
        )
        self.assertEqual(no_csrf, 403)

        logged_out, _, _ = self.request(
            "/api/auth/logout",
            "POST",
            csrf=session["csrfToken"],
        )
        self.assertEqual(logged_out, 200)

        denied_after_logout, _, _ = self.request(
            "/api/cloud-runners/status"
        )
        self.assertEqual(denied_after_logout, 401)

    def test_preview_proxy_requires_session_and_sandboxes_preview_documents(self):
        import base64
        import uuid

        job_id = str(uuid.uuid4())
        runtime_id = str(uuid.uuid4())
        path = f"/api/jobs/{job_id}/previews/{runtime_id}/content/index.html"
        denied, _, _ = self.request(path)
        self.assertEqual(denied, 401)

        _, _, preauth_body = self.request("/api/auth/session")
        csrf = json.loads(preauth_body)["csrfToken"]
        logged_in, _, _ = self.request(
            "/api/auth/login",
            "POST",
            {"username": "owner-test", "password": "correct horse battery staple 2026!"},
            csrf,
        )
        self.assertEqual(logged_in, 200)

        payload = json.dumps({
            "content_type": "text/html; charset=utf-8",
            "body_base64": base64.b64encode(b"<h1>Preview</h1>").decode("ascii"),
        }).encode("utf-8")
        with patch.object(self.app, "gateway_request", return_value=(200, payload)) as gateway:
            status, headers, body = self.request(path)
        self.assertEqual(status, 200)
        self.assertEqual(body, b"<h1>Preview</h1>")
        self.assertIn("sandbox allow-scripts", headers.get("Content-Security-Policy", ""))
        self.assertEqual(headers.get("X-Frame-Options"), "SAMEORIGIN")
        self.assertNotIn("session_token", body.decode("utf-8", "ignore"))
        gateway.assert_called_once()
        _, _, session_body = self.request("/api/auth/session")
        logout_csrf = json.loads(session_body)["csrfToken"]
        logged_out, _, _ = self.request(
            "/api/auth/logout", "POST", csrf=logout_csrf
        )
        self.assertEqual(logged_out, 200)

    def _run_real_browser_preview_proxy(self, browser_name):
        from playwright.sync_api import sync_playwright

        from tools.cloud_gateway.job_control import JobStore
        from tools.local_runner_agent.workspace import WorkspaceManager

        worker_id = f"preview-{browser_name}-worker"
        jobs = JobStore(self.jobs_db)
        job, created = jobs.create_platform(
            {
                "repository": f"example/preview-{browser_name}-fixture",
                "commit_sha": "b" * 40,
                "target": "build_static_web",
            },
            f"authenticated-preview-{browser_name}-0001",
        )
        self.assertTrue(created)
        claimed = jobs.claim(worker_id, allowed_targets=["build_static_web"])
        self.assertEqual(claimed["id"], job["id"])

        workspace = WorkspaceManager(self.workspace_root).create(job["id"], worker_id)
        dist = workspace / "source" / "dist"
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_text(
            "<!doctype html><html lang='en'><head><meta name='viewport' "
            "content='width=device-width,initial-scale=1'><title>Preview Proxy Browser E2E</title>"
            "<link rel='icon' href='data:,'><link rel='stylesheet' href='assets/site.css'></head>"
            "<body><main><h1 id='preview-ready'>Browser reached authenticated preview</h1>"
            "<button type='button'>Continue</button></main></body></html>",
            encoding="utf-8",
        )
        (dist / "assets" / "site.css").write_text(
            "body { color: rgb(1, 2, 3); }", encoding="utf-8"
        )
        jobs.finish(job["id"], worker_id, claimed["lease_generation"], "succeeded", {"exit_code": 0})

        browser = None
        preview = None
        csrf = None
        https_httpd = None
        https_thread = None
        try:
            _, _, preauth_body = self.request("/api/auth/session")
            preauth = json.loads(preauth_body)
            login, _, login_body = self.request(
                "/api/auth/login", "POST",
                {"username": "owner-test", "password": "correct horse battery staple 2026!"},
                preauth["csrfToken"],
            )
            self.assertEqual(login, 200, login_body.decode(errors="replace"))
            _, _, session_body = self.request("/api/auth/session")
            csrf = json.loads(session_body)["csrfToken"]

            started, start_headers, start_body = self.request(
                f"/api/jobs/{job['id']}/previews", "POST", {}, csrf
            )
            self.assertEqual(started, 201, start_body.decode(errors="replace"))
            preview = json.loads(start_body)
            self.assertTrue(preview["preview_path"].endswith("/content/"))
            self.assertNotIn("port", preview)
            self.assertNotIn("session_token", start_body.decode("utf-8", "ignore"))
            css_status, css_headers, css_body = self.request(
                preview["preview_path"] + "assets/site.css"
            )
            self.assertEqual(css_status, 200, css_body.decode("utf-8", "replace"))
            self.assertIn("text/css", css_headers.get("Content-Type", ""))
            self.assertIn(b"rgb(1, 2, 3)", css_body)

            from http.cookies import SimpleCookie
            preview_set_cookie = start_headers.get("Set-Cookie", "")
            parsed_preview_cookie = SimpleCookie()
            parsed_preview_cookie.load(preview_set_cookie)
            preview_cookie_name = next(
                (name for name in parsed_preview_cookie if name.startswith("DCP_PREVIEW_")),
                None,
            )
            self.assertIsNotNone(preview_cookie_name, preview_set_cookie)
            preview_cookie = parsed_preview_cookie[preview_cookie_name]
            self.assertTrue(preview_cookie["httponly"])
            self.assertTrue(preview_cookie["secure"])
            self.assertEqual(preview_cookie["samesite"], "None")
            self.assertEqual(preview_cookie["path"], preview["preview_path"])
            self.assertGreater(int(preview_cookie["max-age"]), 0)
            # Exercise Secure cookies over real HTTPS rather than relying on
            # browser-specific localhost exceptions for Secure cookies.
            https_port = free_port()
            tls_dir = Path(self.temp.name) / f"preview-{browser_name}-tls"
            tls_dir.mkdir(parents=True, exist_ok=True)
            cert_path = tls_dir / "localhost-cert.pem"
            key_path = tls_dir / "localhost-key.pem"
            subprocess.run(
                [
                    "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                    "-keyout", str(key_path), "-out", str(cert_path), "-days", "1",
                    "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost",
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            )
            https_httpd = auth.ThreadingHTTPServer(
                ("127.0.0.1", https_port),
                auth.make_handler(
                    self.app, Path(__file__).resolve().parents[1] / "dashboard"
                ),
            )
            https_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            https_context.load_cert_chain(str(cert_path), str(key_path))
            https_httpd.socket = https_context.wrap_socket(
                https_httpd.socket, server_side=True
            )
            https_thread = threading.Thread(
                target=https_httpd.serve_forever, daemon=True
            )
            https_thread.start()
            browser_base = f"https://localhost:{https_port}"
            cookies = [{
                "name": preview_cookie_name,
                "value": preview_cookie.value,
                "url": browser_base + preview["preview_path"],
                "httpOnly": True,
                "secure": True,
                "sameSite": "None",
            }]

            with sync_playwright() as playwright:
                browser_type = getattr(playwright, browser_name)
                launch_options = {"headless": True}
                if browser_name == "chromium":
                    launch_options["chromium_sandbox"] = True
                browser = browser_type.launch(**launch_options)
                try:
                    context = browser.new_context(
                        viewport={"width": 1366, "height": 768},
                        ignore_https_errors=True,
                    )
                    context.add_cookies(cookies)
                    page = context.new_page()
                    console_errors = []
                    page_errors = []
                    failed_requests = []
                    request_urls = []
                    css_requests = []
                    asset_responses = []
                    document_requests = []
                    page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)
                    page.on("pageerror", lambda error: page_errors.append(str(error)))

                    def capture_request(request):
                        request_urls.append(request.url)
                        headers = request.all_headers()
                        cookie_header = headers.get("cookie", "")
                        cookie_names = sorted(
                            part.strip().partition("=")[0]
                            for part in cookie_header.split(";")
                            if "=" in part
                        )
                        if request.url == browser_base + preview["preview_path"]:
                            document_requests.append({
                                "url": request.url,
                                "cookie_names": cookie_names,
                            })
                        if "site.css" in request.url:
                            css_requests.append({
                                "url": request.url,
                                "cookie_names": cookie_names,
                            })

                    def capture_failed_request(request):
                        if "site.css" in request.url:
                            failed_requests.append({
                                "url": request.url,
                                "failure": request.failure,
                            })

                    page.on("requestfailed", capture_failed_request)
                    page.on("request", capture_request)

                    def capture_asset_response(response):
                        if "site.css" in response.url:
                            asset_responses.append({
                                "url": response.url,
                                "status": response.status,
                                "content_type": response.headers.get("content-type"),
                            })

                    page.on("response", capture_asset_response)
                    response = page.goto(
                        browser_base + preview["preview_path"],
                        wait_until="networkidle",
                        timeout=15000,
                    )
                    self.assertIsNotNone(response)
                    response_body = response.text()
                    preview_url = browser_base + preview["preview_path"]
                    cookie_metadata = [
                        {
                            "name": item.get("name"),
                            "domain": item.get("domain"),
                            "path": item.get("path"),
                            "secure": item.get("secure"),
                            "httpOnly": item.get("httpOnly"),
                        }
                        for item in context.cookies(preview_url)
                    ]
                    self.assertEqual(
                        response.status, 200,
                        "authenticated preview document failed: status=%s body=%r "
                        "document_requests=%r cookie_metadata=%r preview_cookie_name=%r "
                        "preview_path=%r browser_base=%r"
                        % (
                            response.status, response_body[:500],
                            document_requests, cookie_metadata,
                            preview_cookie_name, preview["preview_path"], browser_base,
                        ),
                    )
                    self.assertEqual(page.title(), "Preview Proxy Browser E2E")
                    self.assertEqual(
                        page.locator("#preview-ready").inner_text(),
                        "Browser reached authenticated preview",
                    )
                    css_color = page.locator("body").evaluate(
                        "(element) => getComputedStyle(element).color"
                    )
                    self.assertEqual(
                        css_color, "rgb(1, 2, 3)",
                        "CSS diagnostics: responses=%r console=%r requests=%r css_requests=%r failed=%r cookies=%r" % (
                            asset_responses, console_errors, request_urls, css_requests,
                            failed_requests, context.cookies(preview_url)
                        ),
                    )
                    # Browser engines may revalidate or request the same stylesheet more
                    # than once; every observed response must still be successful.
                    self.assertTrue(asset_responses)
                    self.assertTrue(all(item["status"] == 200 for item in asset_responses))
                    self.assertTrue(any("/content/assets/site.css" in url for url in request_urls))
                    http_requests = [
                        url for url in request_urls
                        if url.startswith(("http://", "https://"))
                    ]
                    self.assertTrue(http_requests)
                    self.assertTrue(
                        all(url.startswith(browser_base + "/") for url in http_requests)
                    )
                    self.assertEqual(console_errors, [])
                    self.assertEqual(page_errors, [])
                    self.assertEqual(failed_requests, [])
    
                    screenshot = Path(self.temp.name) / "authenticated-preview.png"
                    page.screenshot(path=str(screenshot), full_page=True)
                    self.assertTrue(screenshot.is_file())
    
                    stopped, stop_headers, stop_body = self.request(
                        f"/api/jobs/{job['id']}/previews/{preview['runtime_id']}",
                        "DELETE", csrf=csrf,
                    )
                    self.assertEqual(stopped, 200, stop_body.decode(errors="replace"))
                    self.assertIn("Max-Age=0", stop_headers.get("Set-Cookie", ""))
                    after_stop = page.goto(
                        browser_base + preview["preview_path"],
                        wait_until="domcontentloaded",
                        timeout=10000,
                    )
                    self.assertIsNotNone(after_stop)
                    self.assertIn(after_stop.status, (401, 404))
                    context.close()
                finally:
                    browser.close()
                    browser = None
        finally:
            if browser is not None:
                browser.close()
            if https_httpd is not None:
                https_httpd.shutdown()
                https_httpd.server_close()
            if https_thread is not None:
                https_thread.join(timeout=5)
            if preview and csrf:
                self.request(
                    f"/api/jobs/{job['id']}/previews/{preview['runtime_id']}",
                    "DELETE", csrf=csrf,
                )
            if csrf:
                self.request("/api/auth/logout", "POST", csrf=csrf)

    @unittest.skipUnless(_chromium_ready(), "Python Playwright Chromium is an optional test prerequisite")
    def test_real_chromium_loads_app_through_authenticated_preview_proxy(self):
        self._run_real_browser_preview_proxy("chromium")

    @unittest.skipUnless(_browser_ready("firefox"), "Python Playwright Firefox is an optional test prerequisite")
    def test_real_firefox_loads_app_through_authenticated_preview_proxy(self):
        self._run_real_browser_preview_proxy("firefox")

    @unittest.skipUnless(_browser_ready("webkit"), "Python Playwright WebKit is an optional test prerequisite")
    def test_real_webkit_loads_app_through_authenticated_preview_proxy(self):
        self._run_real_browser_preview_proxy("webkit")

    def test_real_authenticated_preview_proxy_serves_and_stops_completed_job(self):
        import uuid

        from tools.cloud_gateway.job_control import JobStore
        from tools.local_runner_agent.workspace import WorkspaceManager

        worker_id = "preview-e2e-worker"
        jobs = JobStore(self.jobs_db)
        job, created = jobs.create_platform(
            {
                "repository": "example/preview-fixture",
                "commit_sha": "a" * 40,
                "target": "build_static_web",
            },
            "authenticated-preview-e2e-0001",
        )
        self.assertTrue(created)
        claimed = jobs.claim(worker_id, allowed_targets=["build_static_web"])
        self.assertEqual(claimed["id"], job["id"])

        workspaces = WorkspaceManager(self.workspace_root)
        workspace = workspaces.create(job["id"], worker_id)
        dist = workspace / "source" / "dist"
        (dist / "assets").mkdir(parents=True)
        html = (
            "<!doctype html><html lang='en'><head><title>DCP Preview E2E</title>"
            "<link rel='stylesheet' href='/assets/site.css'></head>"
            "<body><h1 id='preview-ready'>Authenticated preview works</h1></body></html>"
        )
        (dist / "index.html").write_text(html, encoding="utf-8")
        (dist / "assets" / "site.css").write_text(
            "body { color: rgb(1, 2, 3); }", encoding="utf-8"
        )
        completed = jobs.finish(
            job["id"], worker_id, claimed["lease_generation"], "succeeded", {"exit_code": 0}
        )
        self.assertEqual(completed["state"], "succeeded")
        self.assertIsNone(completed["worker"])
        self.assertEqual(completed["last_worker"], worker_id)

        _, _, preauth_body = self.request("/api/auth/session")
        preauth = json.loads(preauth_body)
        denied, _, _ = self.request(
            f"/api/jobs/{job['id']}/previews"
        )
        self.assertEqual(denied, 401)

        logged_in, _, _ = self.request(
            "/api/auth/login",
            "POST",
            {
                "username": "owner-test",
                "password": "correct horse battery staple 2026!",
            },
            preauth["csrfToken"],
        )
        self.assertEqual(logged_in, 200)
        _, _, session_body = self.request("/api/auth/session")
        csrf = json.loads(session_body)["csrfToken"]

        preview_list_path = f"/api/jobs/{job['id']}/previews"
        self.assertRegex(job["id"], r"^[0-9a-f-]{36}$")
        cookie_header = "; ".join(
            f"{cookie.name}={cookie.value}" for cookie in self.cookie_jar
        )
        owner_session = self.app.get_session(cookie_header)
        self.assertTrue(owner_session and owner_session["authenticated"])
        direct_status, direct_body = self.app.gateway_request(
            "GET", preview_list_path, owner_session
        )
        self.assertEqual(
            direct_status, 200,
            "Gateway preview-list route failed: " + direct_body.decode(errors="replace"),
        )

        listed, _, list_body = self.request(preview_list_path)
        self.assertEqual(listed, 200, list_body.decode(errors="replace"))
        self.assertEqual(json.loads(list_body)["previews"], [])

        started, _, start_body = self.request(
            f"/api/jobs/{job['id']}/previews",
            "POST",
            {},
            csrf,
        )
        self.assertEqual(started, 201, start_body.decode(errors="replace"))
        preview = json.loads(start_body)
        self.assertEqual(preview["job_id"], job["id"])
        self.assertEqual(preview["state"], "running")
        self.assertTrue(preview["preview_path"].endswith("/content/"))
        self.assertNotIn("session_token", start_body.decode("utf-8"))
        self.assertNotIn("port", preview)
        self.assertNotIn("url", preview)

        listed, _, list_body = self.request(
            f"/api/jobs/{job['id']}/previews"
        )
        self.assertEqual(listed, 200)
        self.assertEqual(len(json.loads(list_body)["previews"]), 1)
        self.assertEqual(
            json.loads(list_body)["previews"][0]["runtime_id"],
            preview["runtime_id"],
        )

        status, _, status_body = self.request(
            f"/api/jobs/{job['id']}/previews/{preview['runtime_id']}"
        )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(status_body)["state"], "running")

        content_status, content_headers, content_body = self.request(
            preview["preview_path"] + "index.html"
        )
        self.assertEqual(content_status, 200)
        self.assertIn(b"Authenticated preview works", content_body)
        self.assertIn("sandbox allow-scripts", content_headers.get("Content-Security-Policy", ""))
        self.assertEqual(content_headers.get("X-Frame-Options"), "SAMEORIGIN")
        self.assertEqual(content_headers.get("X-Content-Type-Options"), "nosniff")
        self.assertNotIn("session_token", content_body.decode("utf-8", "ignore"))

        asset_status, asset_headers, asset_body = self.request(
            preview["preview_path"] + "assets/site.css"
        )
        self.assertEqual(asset_status, 200)
        self.assertIn("text/css", asset_headers.get("Content-Type", ""))
        self.assertIn(b"rgb(1, 2, 3)", asset_body)

        other_job_id = str(uuid.uuid4())
        cross_job, _, _ = self.request(
            f"/api/jobs/{other_job_id}/previews/{preview['runtime_id']}/content/index.html"
        )
        self.assertEqual(cross_job, 404)
        query_status, _, _ = self.request(
            preview["preview_path"] + "index.html?external=1"
        )
        self.assertEqual(query_status, 400)

        stopped, _, stop_body = self.request(
            f"/api/jobs/{job['id']}/previews/{preview['runtime_id']}",
            "DELETE",
            csrf=csrf,
        )
        self.assertEqual(stopped, 200, stop_body.decode(errors="replace"))
        stopped_status, _, _ = self.request(
            f"/api/jobs/{job['id']}/previews/{preview['runtime_id']}"
        )
        self.assertEqual(stopped_status, 404)

        logged_out, _, _ = self.request(
            "/api/auth/logout", "POST", csrf=csrf
        )
        self.assertEqual(logged_out, 200)
        denied_after_logout, _, _ = self.request(
            preview["preview_path"] + "index.html"
        )
        self.assertEqual(denied_after_logout, 401)

    def test_job_creation_proxy_forwards_idempotency_key_and_owner_csrf(self):
        _, _, preauth_body = self.request("/api/auth/session")
        csrf = json.loads(preauth_body)["csrfToken"]
        status, _, _ = self.request(
            "/api/auth/login", "POST",
            {"username": "owner-test", "password": "correct horse battery staple 2026!"},
            csrf,
        )
        self.assertEqual(status, 200)
        _, _, session_body = self.request("/api/auth/session")
        csrf = json.loads(session_body)["csrfToken"]
        payload = {
            "source_type": "local_folder",
            "project_id": "12345678-1234-4234-8234-123456789abc",
            "snapshot_sha256": "a" * 64,
            "target": "build_static_web",
        }
        with patch.object(self.app, "gateway_request", return_value=(202, b'{"id":"job"}')) as gateway:
            status, _, body = self.request(
                "/api/jobs", "POST", payload, csrf,
                idempotency_key="local-proxy-job-0001",
            )
        self.assertEqual(status, 202)
        self.assertEqual(json.loads(body)["id"], "job")
        args, kwargs = gateway.call_args
        self.assertEqual(args[:2], ("POST", "/api/jobs"))
        self.assertTrue(args[2]["authenticated"])
        self.assertEqual(kwargs["idempotency_key"], "local-proxy-job-0001")
        self.assertEqual(json.loads(args[3]), payload)
        _, _, session_body = self.request("/api/auth/session")
        logout_csrf = json.loads(session_body)["csrfToken"]
        self.assertEqual(self.request("/api/auth/logout", "POST", csrf=logout_csrf)[0], 200)

    def test_origin_and_csrf_protections_fail_closed(self):
        _, _, body = self.request(
            "/api/auth/session"
        )

        csrf = json.loads(body)["csrfToken"]

        bad_origin, _, _ = self.request(
            "/api/auth/login",
            "POST",
            {
                "username": "owner-test",
                "password": "wrong",
            },
            csrf,
            origin=False,
        )

        self.assertEqual(bad_origin, 403)

    def test_dashboard_served_by_same_origin_proxy_without_gateway_secret(
        self,
    ):
        with urlopen(
            self.base + "/",
            timeout=3,
        ) as response:
            html = response.read().decode("utf-8")
            self.assertEqual(response.status, 200)

        self.assertIn("auth-login-form", html)
        self.assertIn('id="auth-forgot-password"', html)
        self.assertIn('id="auth-recovery-help"', html)
        self.assertIn("Reset-DCP-Owner-Password.cmd", html)
        self.assertIn("Start-DCP-Local.cmd", html)
        self.assertIn("ยังไม่มีการกู้คืนผ่านอีเมล", html)
        self.assertNotIn(self.token, html)
        self.assertNotIn(self.secret, html)

        with urlopen(self.base + "/recon-back-box/", timeout=3) as response:
            recon_html = response.read().decode("utf-8")
            self.assertEqual(response.status, 200)
        self.assertIn("Recon Back Box", recon_html)
        self.assertIn("/api/recon", recon_html)
        self.assertNotIn("https://api.github.com", recon_html)
    def test_recon_reads_require_owner_session_and_use_gateway_proxy(self):
        self.cookie_jar.clear()
        denied, _, _ = self.request("/api/recon/repository")
        self.assertEqual(denied, 401)

        _, _, preauth_body = self.request("/api/auth/session")
        csrf = json.loads(preauth_body)["csrfToken"]
        logged_in, _, _ = self.request(
            "/api/auth/login",
            "POST",
            {"username": "owner-test", "password": "correct horse battery staple 2026!"},
            csrf,
        )
        self.assertEqual(logged_in, 200)

        payload = b'{"full_name":"phakphum12345/Drive-letter","private":false}'
        with patch.object(self.app, "gateway_request", return_value=(200, payload)) as gateway_call:
            status, _, body = self.request("/api/recon/repository")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["full_name"], "phakphum12345/Drive-letter")
        self.assertEqual(gateway_call.call_args.args[0:2], ("GET", "/api/recon/repository"))

    def test_unknown_api_route_remains_denied(self):
        self.cookie_jar.clear()
        _, _, preauth_body = self.request("/api/auth/session")
        csrf = json.loads(preauth_body)["csrfToken"]
        logged_in, _, _ = self.request(
            "/api/auth/login",
            "POST",
            {"username": "owner-test", "password": "correct horse battery staple 2026!"},
            csrf,
        )
        self.assertEqual(logged_in, 200)
        unknown, _, _ = self.request("/api/not-allowlisted")
        self.assertEqual(unknown, 404)


class LocalRunnerCredentialFileTests(unittest.TestCase):
    def test_missing_runner_credential_file_returns_empty_map(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertEqual(auth.load_runner_tokens(Path(temp) / "missing.json"), {})

    def test_gateway_environment_defaults_shared_workspace_root_to_local_data_dir(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            credentials_file = root / "owner-auth.json"
            with patch.object(auth, "CREDENTIALS", credentials_file), \
                 patch.object(auth, "RUNNER_TOKENS_FILE", root / "runner-tokens.json"), \
                 patch.object(auth, "GATEWAY_LOCAL_SETTINGS_FILE", root / "gateway-local-settings.json"), \
                 patch.object(auth, "_read_protected_bootstrap_state", return_value={"runner_tokens": {}, "gateway_settings": None}):
                env = auth.gateway_child_environment({"PATH": "safe-path"})
            self.assertEqual(env["DCP_RUNNER_WORKSPACE_ROOT"], str(root / "workspaces"))

    def test_gateway_environment_preserves_explicit_shared_workspace_root(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            explicit = str(root / "runner-workspaces")
            with patch.object(auth, "CREDENTIALS", root / "owner-auth.json"), \
                 patch.object(auth, "RUNNER_TOKENS_FILE", root / "runner-tokens.json"), \
                 patch.object(auth, "GATEWAY_LOCAL_SETTINGS_FILE", root / "gateway-local-settings.json"), \
                 patch.object(auth, "_read_protected_bootstrap_state", return_value={"runner_tokens": {}, "gateway_settings": None}):
                env = auth.gateway_child_environment({"DCP_RUNNER_WORKSPACE_ROOT": explicit})
            self.assertEqual(env["DCP_RUNNER_WORKSPACE_ROOT"], explicit)

    def test_gateway_environment_uses_one_protected_transaction_snapshot(self):
        credentials = {"windows-local-01": "r" * 48}
        state = {
            "runner_tokens": credentials,
            "gateway_settings": {"allowed_repositories": ["owner/project"]},
        }
        with patch.object(auth, "_read_protected_bootstrap_state", return_value=state) as read_state:
            env = auth.gateway_child_environment({
                "PATH": "safe-path",
                "DCP_RUNNER_TOKENS": "inherited-value-must-be-overridden",
            })
        self.assertEqual(json.loads(env["DCP_RUNNER_TOKENS"]), credentials)
        self.assertEqual(env["DCP_GATEWAY_ALLOWED_REPOSITORIES"], "owner/project")
        self.assertEqual(env["PATH"], "safe-path")
        read_state.assert_called_once_with()

    def test_gateway_environment_keeps_explicit_environment_when_no_file_exists(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(auth, "RUNNER_TOKENS_FILE", Path(temp) / "runner-tokens.json"), \
                 patch.object(auth, "GATEWAY_LOCAL_SETTINGS_FILE", Path(temp) / "gateway-local-settings.json"), \
                 patch.object(auth, "_read_protected_bootstrap_state", return_value={"runner_tokens": {}, "gateway_settings": None}):
                env = auth.gateway_child_environment({"DCP_RUNNER_TOKENS": '{"worker":"' + "x" * 40 + '"}'})
            self.assertIn("DCP_RUNNER_TOKENS", env)

    def test_loads_valid_local_runner_credential_map(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "runner-tokens.json"
            credentials = {
                "windows-local-01": "a" * 48,
                "linux-build-01": "b" * 48,
            }
            path.write_text(json.dumps(credentials), encoding="utf-8")
            self.assertEqual(auth.load_runner_tokens(path), credentials)

    def test_rejects_invalid_or_duplicate_runner_credentials(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "runner-tokens.json"
            for credentials in (
                [],
                {"bad/worker": "a" * 48},
                {"worker": "short"},
                {"worker-a": "a" * 48, "worker-b": "a" * 48},
            ):
                with self.subTest(credentials=list(credentials) if isinstance(credentials, dict) else credentials):
                    path.write_text(json.dumps(credentials), encoding="utf-8")
                    with self.assertRaises(SystemExit):
                        auth.load_runner_tokens(path)

    def test_rejects_duplicate_json_worker_keys(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "runner-tokens.json"
            path.write_text(
                '{"worker":"' + "a" * 48 + '","worker":"' + "b" * 48 + '"}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(SystemExit, "invalid JSON"):
                auth.load_runner_tokens(path)

    def test_rejects_broken_symlink_runner_credential_file(self):
        with tempfile.TemporaryDirectory() as temp:
            link = Path(temp) / "runner-tokens.json"
            try:
                link.symlink_to(Path(temp) / "missing-target.json")
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation is not available on this host")
            with self.assertRaisesRegex(SystemExit, "symlink"):
                auth.load_runner_tokens(link)

    def test_rejects_symlink_runner_credential_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            actual = root / "actual.json"
            actual.write_text(json.dumps({"worker": "a" * 48}), encoding="utf-8")
            link = root / "runner-tokens.json"
            try:
                link.symlink_to(actual)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation is not available on this host")
            with self.assertRaisesRegex(SystemExit, "symlink"):
                auth.load_runner_tokens(link)

    def test_rejects_oversized_runner_credential_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "runner-tokens.json"
            path.write_text(" " * (auth.MAX_RUNNER_TOKEN_FILE_BYTES + 1), encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, "size limit"):
                auth.load_runner_tokens(path)


class GatewayLocalSettingsTests(unittest.TestCase):
    def test_loads_operator_approved_repository_allowlist(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "gateway-local-settings.json"
            path.write_text(json.dumps({
                "allowed_repositories": ["owner/project", "team/private-app"]
            }), encoding="utf-8")
            self.assertEqual(auth.load_gateway_local_settings(path), {
                "allowed_repositories": ["owner/project", "team/private-app"]
            })

    def test_rejects_duplicate_or_invalid_repository_entries(self):
        invalid_values = [
            {"allowed_repositories": ["owner/project", "OWNER/PROJECT"]},
            {"allowed_repositories": ["owner/../project"]},
            {"allowed_repositories": "owner/project"},
            {"unexpected": []},
        ]
        for value in invalid_values:
            with self.subTest(value=value), tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "gateway-local-settings.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                with self.assertRaises(SystemExit):
                    auth.load_gateway_local_settings(path)

    def test_rejects_oversized_settings_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "gateway-local-settings.json"
            path.write_text(" " * (auth.MAX_GATEWAY_LOCAL_SETTINGS_BYTES + 1), encoding="utf-8")
            with self.assertRaises(SystemExit):
                auth.load_gateway_local_settings(path)

    def test_gateway_child_environment_exports_allowlist_from_protected_snapshot(self):
        state = {
            "runner_tokens": {},
            "gateway_settings": {"allowed_repositories": ["owner/project"]},
        }
        with patch.object(auth, "_read_protected_bootstrap_state", return_value=state) as read_state:
            env = auth.gateway_child_environment({})
        self.assertEqual(env["DCP_GATEWAY_ALLOWED_REPOSITORIES"], "owner/project")
        self.assertTrue(env["DCP_RUNNER_WORKSPACE_ROOT"].endswith("workspaces"))
        read_state.assert_called_once_with()

    def test_protected_state_reader_fails_closed_without_leaking_details(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(auth, "RUNNER_TOKENS_FILE", root / "runner-tokens.json"), \
                 patch.object(auth, "GATEWAY_LOCAL_SETTINGS_FILE", root / "gateway-local-settings.json"), \
                 patch.object(auth, "read_protected_state", side_effect=RuntimeError("secret contents and ACL details")):
                with self.assertRaisesRegex(SystemExit, "unavailable or invalid") as raised:
                    auth._read_protected_bootstrap_state()
            self.assertNotIn("secret contents", str(raised.exception))
            self.assertNotIn("ACL details", str(raised.exception))

    def test_protected_state_reader_rejects_split_data_directories(self):
        with tempfile.TemporaryDirectory() as left, tempfile.TemporaryDirectory() as right:
            with patch.object(auth, "RUNNER_TOKENS_FILE", Path(left) / "runner-tokens.json"), \
                 patch.object(auth, "GATEWAY_LOCAL_SETTINGS_FILE", Path(right) / "gateway-local-settings.json"), \
                 patch.object(auth, "read_protected_state") as read_state:
                with self.assertRaisesRegex(SystemExit, "share one data directory"):
                    auth._read_protected_bootstrap_state()
            read_state.assert_not_called()

    def test_default_loader_uses_shared_protected_state_reader(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            token_file = root / "runner-tokens.json"
            settings_file = root / "gateway-local-settings.json"
            token_file.write_text("protected", encoding="utf-8")
            settings_file.write_text("protected", encoding="utf-8")
            state = {
                "runner_tokens": {"windows-local-01": "t" * 48},
                "gateway_settings": {"allowed_repositories": ["owner/project"]},
            }
            with patch.object(auth, "RUNNER_TOKENS_FILE", token_file), \
                 patch.object(auth, "GATEWAY_LOCAL_SETTINGS_FILE", settings_file), \
                 patch.object(auth, "read_protected_state", return_value=state) as read_state:
                self.assertEqual(auth.load_runner_tokens(), state["runner_tokens"])
                self.assertEqual(auth.load_gateway_local_settings(), state["gateway_settings"])
            self.assertEqual(read_state.call_count, 2)
            read_state.assert_called_with(root)



class LocalStackLauncherTests(unittest.TestCase):
    def test_gateway_launcher_secures_state_directory_before_starting_auth_proxy(self):
        launcher = Path(__file__).resolve().parents[1] / "Run-DCP-Gateway.ps1"
        source = launcher.read_text(encoding="utf-8")
        prepare = source.index(
            "-m tools.protected_bootstrap_transaction prepare-directory --directory $dataDir"
        )
        start_proxy = source.index("-m tools.local_auth_proxy")
        self.assertLess(prepare, start_proxy)
        self.assertIn("if ($LASTEXITCODE -ne 0)", source[prepare:start_proxy])


if __name__ == "__main__":
    unittest.main()
