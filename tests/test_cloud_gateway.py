"""Gateway policy, budget, lifecycle, idempotency, and HTTP contract tests."""
import hashlib,hmac,json,tempfile,threading,time,unittest,uuid
import socket
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from tools.cloud_gateway.policy import GatewaySettings,PolicyDenied,PROFILES,validate_runner_request
from tools.cloud_gateway.service import GatewayService
from tools.cloud_gateway.server import make_handler
from tools.cloud_gateway.job_control import JobStore
from tools.document_workflow.gateway import DocumentWorkflowStore
from tools.local_runner_agent.local_project import LocalProjectRegistry
from tools.cloud_gateway.store import LifecycleConflict,RunnerStore
from tools.runner_backend.provider import RunnerInstance

REPO="phakphum12345/generated-A4-pdf"
def payload(os_name="linux"):
 p=PROFILES[os_name]
 return {"repository":REPO,"workflow_run_id":12,"commit_sha":"a"*40,"target_os":os_name,"image":p["image"],"labels":p["labels"],"ephemeral":True,"max_runtime_minutes":30,"network_policy":"restricted-egress","registration_token_handling":"provider-side-only"}
def settings(**kw):
 d=dict(provisioning_enabled=True,owner_approved=True,allowed_repositories=(REPO,),budget_limit_usd=20,current_spend_usd=0,projected_run_cost_usd=2,max_concurrent_runners=2,max_runtime_minutes=180,api_token="test-secret"); d.update(kw); return GatewaySettings(**d)
class FakeProvider:
 def __init__(self): self.calls=[]
 def provision(self,p): self.calls.append(("create",p)); return RunnerInstance("provider-1","provisioning","runner-1",tuple(p["labels"]),"accepted")
 def status(self,r): self.calls.append(("status",r)); return RunnerInstance(r,"online","runner-1",(),"online")
 def terminate(self,r): self.calls.append(("delete",r)); return RunnerInstance(r,"terminated",detail="destroyed")
class PolicyTests(unittest.TestCase):
 def test_defaults_deny_live_provisioning(self):
  with self.assertRaises(PolicyDenied) as e: GatewaySettings().authorize_provisioning(0)
  self.assertEqual(e.exception.status_code,503)
 def test_three_os_profiles_are_pinned(self):
  for os_name in PROFILES: self.assertEqual(validate_runner_request(payload(os_name),settings())["target_os"],os_name)
  bad=payload(); bad["image"]="custom"; self.assertRaises(PolicyDenied,validate_runner_request,bad,settings())
 def test_allowlist_unknown_fields_and_ephemeral_guards(self):
  bad=payload(); bad["repository"]="other/repo"; self.assertRaises(PolicyDenied,validate_runner_request,bad,settings())
  bad=payload(); bad["extra"]=1; self.assertRaises(PolicyDenied,validate_runner_request,bad,settings())
  bad=payload(); bad["ephemeral"]=False; self.assertRaises(PolicyDenied,validate_runner_request,bad,settings())
 def test_repository_dot_segments_are_rejected(self):
  for repository in ("../repo","owner/..","./repo","owner/."):
   with self.subTest(repository=repository):
    invalid_settings=settings(allowed_repositories=(repository,))
    with self.assertRaises(ValueError):
     invalid_settings.validate_configuration()
    bad=payload(); bad["repository"]=repository
    with self.assertRaises(PolicyDenied):
     validate_runner_request(bad,settings())
 def test_budget_approval_circuit_and_concurrency(self):
  for s,count,code in [(settings(owner_approved=False),0,403),(settings(circuit_breaker_tripped=True),0,503),(settings(budget_limit_usd=0),0,503),(settings(current_spend_usd=19),0,429),(settings(max_concurrent_runners=1),1,429)]:
   with self.subTest(code=code),self.assertRaises(PolicyDenied) as e: s.authorize_provisioning(count)
   self.assertEqual(e.exception.status_code,code)
 def test_dynamic_repository_authorizer_replaces_static_allowlist(self):
  dynamic_settings=settings(allowed_repositories=())
  self.assertEqual(
   validate_runner_request(payload(),dynamic_settings,lambda repository: repository==REPO)["repository"],
   REPO,
  )
  legacy_restricted=settings(allowed_repositories=("another/repo",))
  self.assertEqual(validate_runner_request(payload(),legacy_restricted,lambda repository: repository==REPO)["repository"],REPO)
  with self.assertRaises(PolicyDenied) as denied:
   validate_runner_request(payload(),dynamic_settings,lambda repository: False)
  self.assertEqual(denied.exception.status_code,403)
  with self.assertRaises(PolicyDenied) as unavailable:
   validate_runner_request(payload(),dynamic_settings,lambda repository: (_ for _ in ()).throw(RuntimeError("offline")))
  self.assertEqual(unavailable.exception.status_code,503)
 def test_runtime_network_and_token_policy(self):
  for key,value in [("max_runtime_minutes",181),("network_policy","public"),("registration_token_handling","client")]:
   bad=payload(); bad[key]=value
   with self.subTest(key=key),self.assertRaises(PolicyDenied): validate_runner_request(bad,settings())
class LifecycleTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.store=RunnerStore(str(Path(self.tmp.name)/"db.sqlite")); self.provider=FakeProvider(); self.service=GatewayService(settings(),self.store,self.provider)
 def tearDown(self): self.tmp.cleanup()
 def test_create_online_terminate(self):
  row,new=self.service.create(payload(),"idem-key-001"); self.assertTrue(new); self.assertEqual(row["state"],"provisioning")
  self.assertEqual(self.service.get(row["id"])["state"],"online")
  self.assertEqual(self.service.terminate(row["id"])["state"],"terminated")
  self.assertEqual([x[0] for x in self.provider.calls],["create","status","delete"])
  self.assertGreaterEqual(len(self.store.audit_events(row["id"])),3)
 def test_service_revalidates_dynamic_installation_membership(self):
  service=GatewayService(
   settings(allowed_repositories=()),self.store,self.provider,
   repository_authorizer=lambda repository: repository==REPO,
  )
  row,created=service.create(payload(),"idem-key-dynamic")
  self.assertTrue(created)
  self.assertEqual(row["state"],"provisioning")
  self.assertEqual(len(self.provider.calls),1)
 def test_replay_and_conflict(self):
  a,new=self.service.create(payload(),"idem-key-002"); b,replay=self.service.create(payload(),"idem-key-002")
  self.assertTrue(new); self.assertFalse(replay); self.assertEqual(a["id"],b["id"]); self.assertEqual(len(self.provider.calls),1)
  with self.assertRaises(LifecycleConflict): self.service.create(payload("windows"),"idem-key-002")
 def test_disabled_never_invokes_provider(self):
  service=GatewayService(GatewaySettings(allowed_repositories=(REPO,)),self.store,self.provider)
  with self.assertRaises(PolicyDenied): service.create(payload(),"idem-key-003")
  self.assertEqual(self.provider.calls,[])
 def test_provider_failure_recorded_without_exception_text(self):
  class Broken(FakeProvider):
   def provision(self,p): raise RuntimeError("sensitive endpoint token")
  service=GatewayService(settings(),self.store,Broken())
  with self.assertRaises(RuntimeError): service.create(payload(),"idem-key-004")
  row=self.store.get_by_key("idem-key-004"); self.assertEqual(row["state"],"failed")
  self.assertNotIn("sensitive endpoint token",json.dumps(self.store.audit_events(row["id"])))
class HTTPTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.provider=FakeProvider(); self.service=GatewayService(settings(),RunnerStore(str(Path(self.tmp.name)/"http.sqlite")),self.provider)
  self.server=ThreadingHTTPServer(("127.0.0.1",0),make_handler(self.service,"test-secret")); self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start(); self.url=f"http://127.0.0.1:{self.server.server_port}"
 def tearDown(self): self.server.shutdown(); self.server.server_close(); self.thread.join(timeout=2); self.tmp.cleanup()
 def test_auth_and_health(self):
  with urlopen(self.url+"/healthz") as r: self.assertEqual(r.status,200)
  req=Request(self.url+"/v1/runners",data=json.dumps(payload()).encode(),method="POST",headers={"Idempotency-Key":"http-key-001"})
  with self.assertRaises(HTTPError) as e: urlopen(req)
  try:
   self.assertEqual(e.exception.code,401)
  finally:
   e.exception.close()
 def test_authenticated_post_and_replay(self):
  req=Request(self.url+"/v1/runners",data=json.dumps(payload()).encode(),method="POST",headers={"Authorization":"Bearer test-secret","Idempotency-Key":"http-key-002"})
  with urlopen(req) as r: self.assertEqual(r.status,202); first=json.loads(r.read())
  with urlopen(req) as r: self.assertEqual(r.status,200); second=json.loads(r.read())
  self.assertEqual(first["id"],second["id"])
 def _seed_online_runner(self):
  row,created=self.service.create(payload(),"http-get-key-001")
  self.assertTrue(created)
  self.service.store.transition(row["id"],"online")
  self.provider.calls.clear()
  return row["id"]
 def _get_runner(self,path,authorized=True):
  headers={"Authorization":"Bearer test-secret"} if authorized else {}
  req=Request(self.url+path,method="GET",headers=headers)
  try:
   with urlopen(req) as response:
    return response.status,json.loads(response.read())
  except HTTPError as error:
   try: return error.code,json.loads(error.read())
   finally: error.close()
 def test_runner_get_requires_gateway_bearer(self):
  status,body=self._get_runner("/v1/runners/unknown",authorized=False)
  self.assertEqual(status,401)
  self.assertEqual(body,{"error":"unauthorized"})
  self.assertEqual(self.provider.calls,[])
 def test_runner_get_existing_returns_only_public_lifecycle_fields(self):
  runner_id=self._seed_online_runner()
  status,body=self._get_runner("/v1/runners/"+runner_id)
  self.assertEqual(status,200)
  self.assertEqual(body["id"],runner_id)
  self.assertEqual(body["state"],"online")
  self.assertEqual(body["target_os"],"linux")
  self.assertEqual(body["runner_name"],"runner-1")
  self.assertEqual(set(body),{"id","state","target_os","created_at","updated_at","expires_at","runner_name","labels"})
  self.assertFalse({"provider_id","registration_token","api_token","token","credentials","secret"} & set(body))
 def test_runner_get_unknown_id_returns_not_found(self):
  status,body=self._get_runner("/v1/runners/00000000-0000-4000-8000-000000000000")
  self.assertEqual(status,404)
  self.assertEqual(body,{"error":"not found"})
  self.assertEqual(self.provider.calls,[])
 def test_runner_get_rejects_extra_path_segment(self):
  status,body=self._get_runner("/v1/runners/runner-id/extra")
  self.assertEqual(status,400)
  self.assertEqual(body,{"error":"invalid runner id"})
  self.assertEqual(self.provider.calls,[])
 def test_runner_get_does_not_create_terminate_or_mutate_online_lifecycle(self):
  runner_id=self._seed_online_runner()
  before=self.service.store.get(runner_id)
  audit_before=self.service.store.audit_events(runner_id)
  status,body=self._get_runner("/v1/runners/"+runner_id)
  after=self.service.store.get(runner_id)
  audit_after=self.service.store.audit_events(runner_id)
  self.assertEqual(status,200)
  self.assertEqual(after["state"],before["state"])
  self.assertEqual(after["updated_at"],before["updated_at"])
  self.assertEqual(audit_after,audit_before)
  self.assertEqual([name for name,_ in self.provider.calls],["status"])

class RunnerPreflightHTTPTests(unittest.TestCase):
 def setUp(self):
  from tools.cloud_gateway.runner_registry import RunnerRegistry
  self.tmp=tempfile.TemporaryDirectory()
  self.service=GatewayService(settings(),RunnerStore(str(Path(self.tmp.name)/"gateway.sqlite3")),FakeProvider())
  from tools.cloud_gateway.job_control import JobStore
  self.service.job_store=JobStore(str(Path(self.tmp.name)/"jobs.sqlite3"))
  self.service.runner_registry=RunnerRegistry(Path(self.tmp.name)/"runners.sqlite3")
  self.runner_token="runner-preflight-secret-which-is-at-least-32"
  self.server=ThreadingHTTPServer(
   ("127.0.0.1",0),
   make_handler(self.service,"test-secret",runner_tokens={"runner-test":self.runner_token}),
  )
  self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
  self.url=f"http://127.0.0.1:{self.server.server_port}"
 def tearDown(self):
  self.server.shutdown(); self.server.server_close(); self.thread.join(timeout=2); self.tmp.cleanup()
 def request(self,path,payload=None,token=None):
  headers={"Accept":"application/json"}
  if token: headers["Authorization"]="Bearer "+token
  data=json.dumps(payload).encode() if payload is not None else None
  if data is not None: headers["Content-Type"]="application/json"
  req=Request(self.url+path,data=data,method="POST",headers=headers)
  try:
   with urlopen(req) as response: return response.status,json.loads(response.read())
  except HTTPError as error:
   try: return error.code,json.loads(error.read())
   finally: error.close()
 def report(self):
  return {
   "schema_version":1,"host_os":"linux",
   "tools":{
    "git":{"installed":True,"version":"git version 2.0"},
    "flutter":{"installed":True,"version":"Flutter 3.50.1"},
    "android_sdk":{"installed":True,"version":"/home/private-user/Android/Sdk"},
   },
   "detected_capabilities":["flutter","web","android"],
   "missing_required_tools":[],"minimum_agent_prerequisites_met":True,
   "execution_enabled":False,"gateway_contacted":False,
  }

 def _raw_runner_request(self, raw_request):
  with socket.create_connection(
   ("127.0.0.1", self.server.server_port), timeout=3
  ) as client:
   client.settimeout(3)
   client.sendall(raw_request)
   response = bytearray()

   while True:
    try:
     chunk = client.recv(4096)
    except socket.timeout:
     self.fail("server did not close malformed runner request")
    if not chunk:
     break
    response.extend(chunk)

   return bytes(response)

 def test_unauthenticated_runner_rejects_duplicate_content_length(self):
  response = self._raw_runner_request(
   b"POST /v1/runner/preflight HTTP/1.1\r\n"
   b"Host: localhost\r\n"
   b"Content-Length: 2\r\n"
   b"Content-Length: 2\r\n"
   b"Connection: keep-alive\r\n\r\n{}"
  )
  self.assertIn(b" 401 ", response.split(b"\r\n", 1)[0])

 def test_unauthenticated_runner_rejects_transfer_encoding(self):
  response = self._raw_runner_request(
   b"POST /v1/runner/preflight HTTP/1.1\r\n"
   b"Host: localhost\r\n"
   b"Transfer-Encoding: chunked\r\n"
   b"Connection: keep-alive\r\n\r\n"
   b"0\r\n\r\n"
  )
  self.assertIn(b" 401 ", response.split(b"\r\n", 1)[0])

 def test_unauthenticated_runner_rejects_oversized_body(self):
  response = self._raw_runner_request(
   b"POST /v1/runner/preflight HTTP/1.1\r\n"
   b"Host: localhost\r\n"
   b"Content-Length: 65537\r\n"
   b"Connection: keep-alive\r\n\r\n"
  )
  self.assertIn(b" 401 ", response.split(b"\r\n", 1)[0])

 def test_unauthenticated_runner_rejects_incomplete_body(self):
  response = self._raw_runner_request(
   b"POST /v1/runner/preflight HTTP/1.1\r\n"
   b"Host: localhost\r\n"
   b"Content-Length: 100\r\n"
   b"Connection: keep-alive\r\n\r\n"
   b"{}"
  )
  self.assertIn(b" 401 ", response.split(b"\r\n", 1)[0])

 def test_preflight_requires_runner_credential_and_prior_enrollment(self):
  status,_=self.request("/v1/runner/preflight",{"report":self.report()})
  self.assertEqual(status,401)
  status,_=self.request("/v1/runner/preflight",{"report":self.report()},self.runner_token)
  self.assertEqual(status,409)
 def test_enroll_then_authenticated_preflight_reports_inventory_without_authorizing(self):
  status,data=self.request(
   "/v1/runner/enroll",
   {"host_os":"linux","capabilities":["flutter","web"]},
   self.runner_token,
  )
  self.assertEqual(status,200); self.assertEqual(data["runner"]["state"],"offline")
  status,data=self.request("/v1/runner/preflight",{"report":self.report()},self.runner_token)
  self.assertEqual(status,200)
  runner=data["runner"]
  self.assertIsNotNone(runner["preflight_reported_at"])
  self.assertEqual(runner["preflight_report"]["tools"]["android_sdk"]["version"],"present")
  self.assertNotIn("/home/private-user",json.dumps(runner))
  self.assertEqual(runner["state"],"offline")
  self.assertEqual(runner["connection_state"],"disconnected")
  self.assertEqual(runner["preflight_evidence_state"],"fresh")
  self.assertGreaterEqual(runner["preflight_age_seconds"],0)
  self.assertEqual(runner["preflight_max_age_seconds"],86400)
  self.assertIn("status_observed_at",runner)
  self.assertNotIn("authorization",runner)
 def test_preflight_rejects_execution_enabled_claim(self):
  self.request(
   "/v1/runner/enroll",
   {"host_os":"linux","capabilities":["flutter","web"]},
   self.runner_token,
  )
  report=self.report(); report["execution_enabled"]=True
  status,_=self.request("/v1/runner/preflight",{"report":report},self.runner_token)
  self.assertEqual(status,400)


class DocumentWorkflowHTTPTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.base=Path(self.tmp.name)
  approved=self.base/"approved"; project=approved/"sample"; (project/"docs").mkdir(parents=True)
  self.registry=LocalProjectRegistry(self.base/"registry"/"projects.json")
  root=self.registry.enroll_root(approved)
  registered=self.registry.register_project(root["root_id"],project)
  self.project_id=registered["project_id"]
  self.workflow=DocumentWorkflowStore(self.base/"state"/"workflow.sqlite3",self.registry)
  self.service=GatewayService(settings(),RunnerStore(str(self.base/"gateway.sqlite3")),FakeProvider())
  self.service.local_project_registry=self.registry
  self.service.document_workflow_store=self.workflow
  self.secret="proxy-secret-for-document-workflow-tests-32"
  self.origin="https://dcp.example.test"
  self.server=ThreadingHTTPServer(("127.0.0.1",0),make_handler(
   self.service,"test-secret",proxy_secret=self.secret,public_origin=self.origin,
   identity_mode="test-legacy",
  ))
  self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
  self.url=f"http://127.0.0.1:{self.server.server_port}"
 def tearDown(self):
  self.server.shutdown(); self.server.server_close(); self.thread.join(timeout=2); self.tmp.cleanup()
 def headers(self,method,path,role="owner",csrf=True):
  subject="owner@example.test"; session="session-id-0123456789"; timestamp=str(int(time.time())); nonce=uuid.uuid4().hex
  canonical="\n".join((method,path,subject,role,session,timestamp,nonce)).encode()
  signature=hmac.new(self.secret.encode(),canonical,hashlib.sha256).hexdigest()
  headers={
   "Origin":self.origin,"X-DCP-User":subject,"X-DCP-Role":role,
   "X-DCP-Session":session,"X-DCP-Auth-Timestamp":timestamp,
   "X-DCP-Auth-Nonce":nonce,"X-DCP-Auth-Signature":signature,
   "Accept":"application/json",
  }
  if csrf:
   message="csrf\n"+subject+"\n"+session
   headers["X-CSRF-Token"]=hmac.new(self.secret.encode(),message.encode(),hashlib.sha256).hexdigest()
  return headers
 def request(self,method,path,payload=None,role="owner",csrf=True,extra=None):
  headers=self.headers(method,path.split("?",1)[0],role,csrf)
  if extra: headers.update(extra)
  data=json.dumps(payload).encode() if payload is not None else None
  if data is not None: headers["Content-Type"]="application/json"
  req=Request(self.url+path,data=data,method=method,headers=headers)
  try:
   with urlopen(req) as response: return response.status,json.loads(response.read())
  except HTTPError as error:
   try: return error.code,json.loads(error.read())
   finally: error.close()
 def test_owner_scope_proposal_approval_and_readback(self):
  status,data=self.request("POST","/api/document-workflow/grants",{
   "project_id":self.project_id,"allowed_paths":["docs"],
   "confirmation":"GRANT DOCUMENT WRITE SCOPE",
  })
  self.assertEqual(status,201); self.assertEqual(data["grant"]["status"],"ACTIVE")
  status,data=self.request("GET","/api/document-workflow/target?project_id="+self.project_id+"&path=docs/ROADMAP.md")
  self.assertEqual(status,200); self.assertEqual(data["target"]["write_scope"],"PASS")
  content="# Gateway Roadmap\n"
  key="gateway-document-operation-0001"
  status,data=self.request("POST","/api/document-workflow/proposals",{
   "project_id":self.project_id,"relative_path":"docs/ROADMAP.md",
   "content":content,"expected_sha256":None,
  },extra={"Idempotency-Key":key})
  self.assertEqual(status,201); proposal=data["proposal"]
  self.assertEqual(proposal["status"],"PENDING")
  status,data=self.request("POST","/api/document-workflow/proposals/"+proposal["proposal_id"]+"/approve",{
   "content_sha256":proposal["content_sha256"],"confirmation":"WRITE DOCUMENT",
  })
  self.assertEqual(status,200); self.assertEqual(data["write"]["status"],"PASS")
  self.assertTrue(data["write"]["read_back_verified"])
  self.assertEqual((self.base/"approved"/"sample"/"docs"/"ROADMAP.md").read_text(),content)
  status,data=self.request("GET","/api/document-workflow/proposals/"+proposal["proposal_id"])
  self.assertEqual(status,200); self.assertEqual(data["proposal"]["status"],"APPLIED")
 def test_document_write_api_requires_owner_same_origin_and_csrf(self):
  status,_=self.request("POST","/api/document-workflow/grants",{
   "project_id":self.project_id,"allowed_paths":["docs"],
   "confirmation":"GRANT DOCUMENT WRITE SCOPE",
  },role="operator")
  self.assertEqual(status,403)
  status,_=self.request("POST","/api/document-workflow/grants",{
   "project_id":self.project_id,"allowed_paths":["docs"],
   "confirmation":"GRANT DOCUMENT WRITE SCOPE",
  },csrf=False)
  self.assertEqual(status,403)
 def test_write_scope_is_empty_by_default(self):
  status,data=self.request("GET","/api/document-workflow/target?project_id="+self.project_id+"&path=docs/ROADMAP.md")
  self.assertEqual(status,200); self.assertEqual(data["target"]["write_scope"],"FAIL")


class AutomationWorkerHTTPTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.base=Path(self.tmp.name)
  self.jobs=JobStore(str(self.base/"gateway-jobs.sqlite3"))
  self.service=GatewayService(settings(),RunnerStore(str(self.base/"gateway.sqlite3")),FakeProvider())
  self.service.job_store=self.jobs
  self.secret="proxy-secret-for-automation-tests-32"
  self.origin="https://dcp.example.test"
  self.server=ThreadingHTTPServer(("127.0.0.1",0),make_handler(
   self.service,"test-secret",proxy_secret=self.secret,public_origin=self.origin,
   identity_mode="test-legacy",
  ))
  self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
  self.url=f"http://127.0.0.1:{self.server.server_port}"
  self.github_issues={
   42: {
    "number":42,"title":"Implement safe queue checkpoint",
    "html_url":"https://github.com/phakphum12345/development_control_platform/issues/42",
    "state":"open","updated_at":"2026-12-07T10:00:00Z",
    "body":"## Acceptance Criteria\n- [ ] Server verifies GitHub state.\n\n## Dependencies\n- #40\n- #41\n",
    "labels":[{"name":"dcp:automation-ready"}],
   },
   40: {"number":40,"title":"Dependency 40","state":"closed","html_url":"https://github.com/phakphum12345/development_control_platform/issues/40","updated_at":"2026-12-07T09:00:00Z","body":"","labels":[]},
   41: {"number":41,"title":"Dependency 41","state":"closed","html_url":"https://github.com/phakphum12345/development_control_platform/issues/41","updated_at":"2026-12-07T09:00:00Z","body":"","labels":[]},
  }
  def fake_github(path):
   if path=="/git/ref/heads/main": return {"object":{"sha":"a"*40}}
   if path.startswith("/issues/"):
    number=int(path.rsplit("/",1)[1])
    if number not in self.github_issues:
     from tools.cloud_gateway.playlist_verifier import PlaylistVerificationError
     raise PlaylistVerificationError("missing",409)
    return self.github_issues[number]
   if path.startswith("/pulls?"): return []
   raise AssertionError("unexpected GitHub path: "+path)
  self.verifier_patch=patch("tools.cloud_gateway.playlist_verifier._request_json",side_effect=fake_github)
  self.verifier_patch.start()
  self.queue={
   "schema_version":1,"mode":"read-only-planning",
   "policy":{"ready_label":"dcp:automation-ready","mutations_enabled":False,
             "code_execution_enabled":False,"merge_enabled":False},
   "summary":{"ready_candidates":1},
   "ready_queue":[{
    "number":42,"title":"Implement safe queue checkpoint",
    "url":"https://github.com/phakphum12345/development_control_platform/issues/42",
    "revision":"2026-12-07T10:00:00Z","dependencies":[40,41],
    "labels":["dcp:automation-ready"],"status":"READY",
    "hasAcceptanceCriteria":True,"openDependencies":[],
    "missingDependencies":[],"pullRequests":[],
   }],
  }
 def tearDown(self):
  self.verifier_patch.stop()
  self.server.shutdown(); self.server.server_close(); self.thread.join(timeout=2); self.tmp.cleanup()
 def headers(self,method,path,role="owner",csrf=True):
  subject="owner@example.test"; session="session-id-0123456789"; timestamp=str(int(time.time())); nonce=uuid.uuid4().hex
  canonical="\n".join((method,path,subject,role,session,timestamp,nonce)).encode()
  signature=hmac.new(self.secret.encode(),canonical,hashlib.sha256).hexdigest()
  headers={"Origin":self.origin,"X-DCP-User":subject,"X-DCP-Role":role,
   "X-DCP-Session":session,"X-DCP-Auth-Timestamp":timestamp,"X-DCP-Auth-Nonce":nonce,
   "X-DCP-Auth-Signature":signature,"Accept":"application/json"}
  if csrf:
   message="csrf\n"+subject+"\n"+session
   headers["X-CSRF-Token"]=hmac.new(self.secret.encode(),message.encode(),hashlib.sha256).hexdigest()
  return headers
 def request(self,method,path,payload=None,role="owner",csrf=True,origin=None):
  headers=self.headers(method,path,role,csrf)
  if origin is not None: headers["Origin"]=origin
  data=json.dumps(payload).encode() if payload is not None else None
  if data is not None: headers["Content-Type"]="application/json"
  req=Request(self.url+path,data=data,method=method,headers=headers)
  try:
   with urlopen(req) as response: return response.status,json.loads(response.read())
  except HTTPError as error:
   try: return error.code,json.loads(error.read())
   finally: error.close()
 def test_owner_can_enqueue_only_explicitly_ready_dry_run_tasks(self):
  status,data=self.request("POST","/api/automation/tasks/plan",{
   "source_sha":"a"*40,"queue":self.queue,
  })
  self.assertEqual(status,200); self.assertEqual(data["accepted"],1)
  self.assertFalse(data["execution_enabled"])
  self.assertEqual(data["tasks"][0]["state"],"ELIGIBLE")
  status,listed=self.request("GET","/api/automation/tasks")
  self.assertEqual(status,200); self.assertEqual(len(listed["tasks"]),1)
  self.assertFalse(listed["execution_enabled"])
  public_task=listed["tasks"][0]
  self.assertIn("attempt_count",public_task)
  self.assertIn("max_attempts",public_task)
  self.assertIn("retry_after",public_task)
  self.assertIn("last_error_code",public_task)
  self.assertIn("dead_lettered_at",public_task)
  self.assertIn("cancel_requested_at",public_task)
  self.assertNotIn("worker",public_task)
  self.assertNotIn("fingerprint",public_task)
  self.assertNotIn("checkpoint",public_task)

 def test_planning_is_idempotent_for_replayed_request(self):
  payload={"source_sha":"a"*40,"queue":self.queue}
  first_status,first=self.request("POST","/api/automation/tasks/plan",payload)
  second_status,second=self.request("POST","/api/automation/tasks/plan",payload)
  self.assertEqual((first_status,second_status),(200,200))
  self.assertEqual(first["tasks"][0]["task_id"],second["tasks"][0]["task_id"])
  self.assertEqual(len(self.service.worker_task_store.list_recent()),1)
 def test_non_owner_missing_csrf_and_wrong_origin_are_denied(self):
  payload={"source_sha":"a"*40,"queue":self.queue}
  self.assertEqual(self.request("POST","/api/automation/tasks/plan",payload,role="operator")[0],403)
  self.assertEqual(self.request("POST","/api/automation/tasks/plan",payload,csrf=False)[0],403)
  self.assertEqual(self.request("POST","/api/automation/tasks/plan",payload,origin="https://evil.example")[0],403)
  self.assertEqual(self.request("GET","/api/automation/tasks",role="operator")[0],403)
 def test_unready_issue_and_invalid_source_sha_are_rejected(self):
  invalid_queue={**self.queue,"ready_queue":[{**self.queue["ready_queue"][0],"labels":[]}]}
  self.github_issues[42]["labels"]=[]
  self.assertEqual(self.request("POST","/api/automation/tasks/plan",{
   "source_sha":"a"*40,"queue":invalid_queue,
  })[0],409)
  self.assertEqual(self.request("POST","/api/automation/tasks/plan",{
   "source_sha":"bad","queue":self.queue,
  })[0],400)
 def test_zero_ready_queue_is_a_valid_noop(self):
  empty={**self.queue,"summary":{"ready_candidates":0},"ready_queue":[]}
  status,data=self.request("POST","/api/automation/tasks/plan",{
   "source_sha":"a"*40,"queue":empty,
  })
  self.assertEqual(status,200); self.assertEqual(data["accepted"],0); self.assertEqual(data["tasks"],[])



class DocumentWorkflowSymlinkHTTPTests(unittest.TestCase):
 # Reuse the existing isolated HTTP fixture without inheriting its test cases.
 setUp=DocumentWorkflowHTTPTests.setUp
 tearDown=DocumentWorkflowHTTPTests.tearDown
 headers=DocumentWorkflowHTTPTests.headers
 request=DocumentWorkflowHTTPTests.request

 def test_proposal_rejects_symlink_inserted_after_project_refresh(self):
  outside=self.base/"outside"
  outside.mkdir()
  protected=outside/"must-remain-unchanged.md"
  protected.write_text("# outside sentinel\n",encoding="utf-8")
  link=self.base/"approved"/"sample"/"docs"/"escape"
  probe=self.base/"symlink-capability-probe"
  try:
   probe.symlink_to(outside,target_is_directory=True)
   probe.unlink()
  except (OSError,NotImplementedError) as error:
   self.skipTest("directory symlinks are unavailable on this host: "+str(error))

  # Establish the grant while the registered project still has a valid snapshot.
  status,data=self.request("POST","/api/document-workflow/grants",{
   "project_id":self.project_id,"allowed_paths":["docs"],
   "confirmation":"GRANT DOCUMENT WRITE SCOPE",
  })
  self.assertEqual(status,201)

  before=protected.read_bytes()
  with self.workflow._db() as db:
   before_count=db.execute(
    "SELECT COUNT(*) FROM document_write_proposals"
   ).fetchone()[0]

  # Inject a symlink after _project() refreshes the registered tree but
  # immediately before _target() resolves the requested path.
  original_target=DocumentWorkflowStore._target
  def insert_symlink_then_validate(root,relative,require_parent=True):
   link.symlink_to(outside,target_is_directory=True)
   return original_target(root,relative,require_parent)

  with patch.object(
   DocumentWorkflowStore,"_target",side_effect=insert_symlink_then_validate
  ):
   status,data=self.request("POST","/api/document-workflow/proposals",{
    "project_id":self.project_id,
    "relative_path":"docs/escape/must-remain-unchanged.md",
    "content":"# attacker write\n",
    "expected_sha256":None,
   },extra={"Idempotency-Key":"symlink-escape-http-operation-0001"})

  self.assertEqual(status,400)
  self.assertEqual(protected.read_bytes(),before)
  self.assertEqual(protected.read_text(encoding="utf-8"),"# outside sentinel\n")
  with self.workflow._db() as db:
   after_count=db.execute(
    "SELECT COUNT(*) FROM document_write_proposals"
   ).fetchone()[0]
  self.assertEqual(after_count,before_count)

if __name__=="__main__": unittest.main()