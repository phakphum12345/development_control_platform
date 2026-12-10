# DCP-CEEP v1.0

## Continuous Execution & Evidence Protocol

**Repository:** `phakphum12345/development_control_platform`  
**Protocol type:** End-to-End Execution / Evidence / Continuity  
**Status:** Adopted — Central operating protocol for all Work Packages and pull requests

---

## 1. เป้าหมาย

สร้างระบบการทำงานต่อเนื่องที่สามารถพัฒนา ตรวจสอบ แก้ไข ทดสอบ และส่งมอบงานทั้ง Repository โดยไม่ทำให้ข้อมูลระหว่างทางสูญหาย

หลักการสำคัญ:

- ไม่ลดระดับรายละเอียดของรายงานเมื่อทำงานต่อเนื่อง
- ไม่ถือว่างานเสร็จหากไม่มีหลักฐาน
- ไม่ทำงานเดิมซ้ำโดยไม่มีเหตุผล
- ไม่ข้ามงานที่ยัง FAIL, UNKNOWN หรือ SKIPPED
- ไม่สร้างความสำเร็จที่ไม่มีหลักฐานรองรับ
- ไม่ Merge โดยไม่มีการอนุมัติที่จำเป็น

## 2. Execution State Protocol

ทุก Work Package ต้องมีสถานะหนึ่งในห้าระดับเท่านั้น:

| Status | ความหมาย |
|---|---|
| PASS | ตรวจสอบและมีหลักฐานครบ |
| FAIL | ตรวจพบข้อผิดพลาด |
| SKIPPED | ไม่ได้ดำเนินการหรือทดสอบ |
| UNKNOWN | ไม่มีหลักฐานเพียงพอ |
| IN_PROGRESS | กำลังดำเนินงาน |

ห้ามแปลง SKIPPED หรือ UNKNOWN เป็น PASS

## 3. Repository Baseline Lock

ก่อนเริ่มทุก PR ต้องบันทึก:

- Repository และ branch
- Base SHA
- Head SHA
- PR number และสถานะ
- Mergeability
- Review approvals และ unresolved threads
- CI workflow และ job status
- Files changed และ change summary

เมื่อ Head SHA เปลี่ยน ต้องตรวจสอบ CI ใหม่บน SHA ล่าสุดเสมอ

## 4. Continuous Execution Loop

ดำเนินงานตามลำดับ:

1. Recon — ตรวจสถานะ Repository และงานค้าง
2. Inventory — สำรวจไฟล์ โมดูล API และระบบที่มีอยู่
3. Gap Analysis — ระบุสิ่งที่ยังขาดและข้อผิดพลาด
4. Planning — แบ่งงานเป็น Work Packages
5. Implementation — พัฒนาโดยไม่ทำลายระบบเดิม
6. Testing — ทดสอบ unit, integration, regression และ platform
7. Evidence — รวบรวมผลตรวจและบันทึกหลักฐาน
8. Review — ตรวจ diff, security, compatibility และ scope
9. PR — สร้างหรือปรับปรุง PR
10. Merge Gate — รอ CI ผ่านและการอนุมัติที่จำเป็น
11. Post-Merge — ตรวจ merge commit และ main branch
12. Next Work — เริ่ม Work Package ถัดไปทันทีเมื่อเงื่อนไขครบ

หากพบ FAIL ให้เข้าสู่ Failure Triage และ Root Cause Analysis ตามข้อ 6A ก่อนกำหนดวิธีแก้ไข ห้ามแก้จากการคาดเดา ห้าม retry แบบเดิมโดยไม่เปลี่ยนสมมติฐาน และต้องทดสอบซ้ำก่อนเดินหน้าผ่าน Gate นั้น

## 5. Resilience Protocol

ทุกกระบวนการที่เขียนไฟล์หรือเปลี่ยนสถานะต้องมี:

- Checkpoint ก่อนเริ่มงาน
- Atomic write เมื่อเหมาะสม
- ตรวจสอบไฟล์หลังเขียน
- Retry แบบจำกัดจำนวนครั้ง
- Backoff เมื่อพบ network หรือ connection error
- ตรวจสอบ idempotency ก่อน retry
- Recovery เมื่อ process หยุดกลางทาง
- บันทึก error และจุดที่หยุด
- ห้ามรายงานว่าสำเร็จหากยังไม่ได้ตรวจผลลัพธ์

การ reconnect ต้องกลับไปทำงานจาก checkpoint ที่ตรวจสอบได้ ไม่เริ่มซ้ำโดยไม่ตรวจสอบสถานะก่อน

## 6. Documentation Protocol

ทุก Work Package ต้องปรับปรุงเอกสารที่เกี่ยวข้อง:

- README
- Roadmap
- Implementation Status
- Requirements Traceability
- Architecture / Module / API documentation
- Test and Verification Evidence
- Documentation Index

เอกสารต้องบอกทั้งสิ่งที่ทำแล้ว สิ่งที่ยังขาด ข้อจำกัด และหลักฐานอ้างอิง

ห้ามเขียนว่า Complete หากยังมี operational acceptance หรือ platform validation ที่ไม่ได้ทำ

## 6A. Failure Triage, Web Research and Documentation Quality Protocol

ข้อกำหนดนี้เป็นส่วนบังคับของทุก Work Package, CI failure, test failure, build/deploy-preview failure, security finding, documentation defect และ acceptance failure ที่อยู่ในขอบเขตงาน

### 6A.1 Failure evidence capture

เมื่อพบ FAIL ให้บันทึกก่อนแก้ไข:
- Repository, branch, base/head/merge SHA และ PR/Issue ที่เกี่ยวข้อง
- Workflow run ID, job, step, attempt, runner/OS, runtime/toolchain และ dependency versions (ถ้ามี)
- คำสั่งหรือขั้นตอนที่ทำให้เกิดปัญหา, exit code, error/stack trace และ log/artifact URL ที่เข้าถึงได้
- Expected vs actual behavior, acceptance criterion ที่ไม่ผ่าน และผลกระทบ/ขอบเขตที่ได้รับผล
- การเกิดซ้ำ: deterministic, intermittent/flaky, environment-specific หรือยังไม่ทราบ
- สถานะ PASS/FAIL/SKIPPED/UNKNOWN/IN_PROGRESS/BLOCKED แยกตามหลักฐานจริง

ห้ามบันทึก secrets, tokens, private keys, personal data หรือข้อมูลอ่อนไหวลง Issue, comment, artifact หรือเอกสารสาธารณะ ให้ redact ก่อนอ้างอิง log

### 6A.2 Root cause before remediation

- แยก observed facts, hypotheses และ confirmed root cause ให้ชัดเจน
- ไล่จาก failure point ย้อนผ่าน test → caller/route → service → store/schema → configuration/dependency → workflow/runner เมื่อเกี่ยวข้อง
- ตรวจ regression range, recent commits, version/API changes, environment drift, race/timing, fixture/test isolation และ external service assumptions ตามชนิดปัญหา
- ระบุหลักฐานที่ยืนยันหรือหักล้างแต่ละสมมติฐาน และระบุ UNKNOWN หากข้อมูลยังไม่พอ
- แยก root cause ออกจาก symptom และ contributing factors; ห้ามใช้คำว่า root cause เมื่อมีเพียงการคาดเดา
- หากยังระบุสาเหตุไม่ได้ ให้สร้าง bounded diagnostic task ที่ระบุข้อมูลที่ต้องเก็บและเกณฑ์หยุด ไม่สร้าง fix แบบสุ่ม

### 6A.3 Required website and primary-source research

ก่อนเลือก remediation สำหรับ failure ที่เกี่ยวข้องกับ framework, language/runtime, API, SDK, package, platform, security, protocol, browser, database หรือ CI provider ให้ค้นเอกสารบนเว็บไซต์ตามความจำเป็น โดยเรียงลำดับความน่าเชื่อถือ:
1. Official product/framework/API documentation และ release notes ของเวอร์ชันที่ใช้งานจริง
2. Official source repository, issue tracker, changelog และ maintainer discussion
3. Official security advisories, CVE records และ standards/specifications ที่เกี่ยวข้อง
4. Vendor/platform documentation และ upstream dependency documentation
5. แหล่งชุมชน/บทความภายนอก ใช้เป็นเบาะแสเท่านั้นและต้องยืนยันกับแหล่งปฐมภูมิเมื่อเป็นไปได้

สำหรับแต่ละแหล่งที่มีผลต่อการตัดสินใจ ให้บันทึก title, canonical URL, publisher, version/release หรือวันที่เผยแพร่ (ถ้ามี), วันที่เข้าถึง, section/ข้อความที่เกี่ยวข้อง และข้อสรุปที่นำมาใช้ พร้อมแยกข้อเท็จจริงจากข้ออนุมาน

- ตรวจว่าเอกสารตรงกับเวอร์ชัน/runtime/platform ที่ repository ใช้ ไม่ใช้เอกสาร latest แทนเวอร์ชันจริงโดยไม่ตรวจ compatibility
- ตรวจ deprecation, breaking changes, known issues, security advisories, supported configurations และ migration notes
- หากแหล่งทางการขัดแย้งกัน ให้บันทึกความขัดแย้งและยึดเอกสารที่ตรงกับเวอร์ชัน/ผลิตภัณฑ์จริง พร้อมระบุความไม่แน่นอน
- ห้ามสร้าง URL, citation, API behavior หรือข้อสรุปที่ไม่ได้ตรวจสอบ; ห้ามคัดลอกเนื้อหาที่มีลิขสิทธิ์เป็นจำนวนมาก
- ถ้าไม่มีแหล่งที่เชื่อถือได้หรือเว็บเข้าถึงไม่ได้ ให้ระบุข้อจำกัดและคงสถานะ UNKNOWN/BLOCKED ตามจริง

### 6A.4 Remediation issue quality gate

สร้างหรือปรับปรุง Issue เมื่อ failure ต้องใช้การเปลี่ยนแปลงที่ไม่สามารถแก้จบในรอบปัจจุบัน, ต้องมี dependency/ผู้รับผิดชอบแยก, ต้องมีการตัดสินใจ, หรือเป็น defect ที่ต้องติดตามข้าม PR ห้ามสร้าง Issue ซ้ำ: ค้นหา open/closed Issues และ PR ที่เกี่ยวข้องก่อน แล้วเพิ่มข้อมูลในงานเดิมหากเป็นเรื่องเดียวกัน

ทุก remediation Issue ต้องมี:
- Title ที่ระบุ subsystem + failure/defect + expected outcome
- Parent/workstream, dependencies (`Blocked by` / `Blocks`) และ scope ที่รวม/ไม่รวม
- Failure evidence พร้อม exact SHA, run/job/step, log/artifact links และ reproduction steps
- Root cause ที่ยืนยันแล้ว หรือสมมติฐานที่ติดป้ายชัดเจนพร้อม diagnostic plan
- Research references: official docs/source/advisories พร้อม version/date และเหตุผลที่เกี่ยวข้อง
- User impact, severity/priority และ security/privacy/data-integrity implications
- Proposed fix และ alternatives ที่พิจารณา รวม risk/compatibility/rollback
- Atomic implementation tasks และไฟล์/โมดูลที่คาดว่าจะได้รับผล (หากทราบ)
- Measurable acceptance criteria, positive/negative/regression tests และ platform/version matrix
- Documentation updates ที่ต้องทำ รวม docs site/source/index และ link validation เมื่อเกี่ยวข้อง
- Safety boundaries, migration/deployment/host acceptance gates และ explicit non-goals
- Definition of Done ที่กำหนด exact-head CI, review/security checks และ post-merge verification ตามความเหมาะสม

ห้ามปิด Issue เพียงเพราะสร้าง PR, เพิ่มเอกสาร, workflow ถูก SKIPPED หรือมี workaround; ปิดเมื่อ acceptance criteria ผ่านและมีหลักฐานล่าสุดเท่านั้น

### 6A.5 Documentation and website correction

เมื่อพบเอกสารผิด ล้าสมัย ขาดขั้นตอน ลิงก์เสีย ตัวอย่างไม่ทำงาน หรือขัดแย้งกับ source:
- แก้ที่ canonical source document ก่อน แล้วปรับ website/navigation/index หรือ generated site source ตามโครงสร้างจริงของ repository
- ระบุเวอร์ชัน/วันที่/ขอบเขตที่เอกสารใช้ได้ และแยก current, historical, proposal, design-only และ acceptance evidence
- ตรวจ code/API/config examples กับ implementation หรือ test ที่เกี่ยวข้อง; ห้ามเขียนพฤติกรรมที่ยังไม่ implement ว่าใช้งานได้
- ตรวจ internal links, anchors, external URLs, spelling/formatting, code blocks และ build/lint ของ docs site เมื่อมี workflow รองรับ
- หากเว็บไซต์เผยแพร่แยกจาก repository ให้ตรวจสถานะ preview/deploy และ URL ที่เผยแพร่ได้เมื่อมีสิทธิ์และ workflow รองรับ; ห้ามอ้างว่าเผยแพร่แล้วหากยังไม่ได้ตรวจ
- สำรวจ docs generator, Pages artifact path, workflow trigger, environment approval และ deployment target จริงก่อนแก้หน้าเว็บ; การมี GitHub Pages ไม่ได้แปลว่าโฟลเดอร์ `docs/` ถูกเผยแพร่
- หาก workflow เผยแพร่เฉพาะ Dashboard (เช่น artifact path เป็น `dashboard/`) ให้ถือว่า Markdown ใน repository เป็นเอกสาร canonical แต่ยังไม่ใช่หน้าเอกสารบนเว็บไซต์; การเพิ่ม/เปลี่ยน docs publishing ต้องเป็น PR แยกพร้อม build/link checks และ deployment approval ที่ชัดเจน
- เก็บ historical audit/checkpoint แบบ append-only; แก้ข้อความที่ stale ด้วยการระบุ superseded/current baseline ไม่เขียนทับหลักฐานในอดีต

### 6A.6 Fix verification and learning loop

หลังแก้ไขให้รันทดสอบที่ reproduce failure ก่อน จากนั้น targeted tests, regression suite และ cross-platform/version checks ที่เกี่ยวข้อง ตรวจ exact head SHA และ workflow results ใหม่ทุกครั้งที่ commit เปลี่ยน หากยัง FAIL ให้กลับไป triage โดยใช้หลักฐานใหม่และเปลี่ยน hypothesis/strategy อย่างมีเหตุผล บันทึกสาเหตุที่แท้จริง, fix, prevention, tests และ documentation changes ใน Issue/PR/continuity ledger

## 7. Reporting Protocol — ห้ามลดรายละเอียด

ทุกครั้งที่รายงานต้องมีหัวข้อดังนี้:

1. Repository Overview
2. Overall Progress
3. Completed Work Packages
4. Current Work Package
5. PR and Commit Evidence
6. CI Matrix and Test Results
7. FAIL / UNKNOWN / SKIPPED
8. Blockers and Root Causes
9. Corrective Actions
10. Remaining Roadmap
11. Merge Authorization Status
12. Next Execution Step

ห้ามย่อรายงานเหลือเพียงบรรทัดเดียวเมื่อมีงานที่กำลังดำเนินการหรือมีประเด็นที่ต้องติดตาม

## 8. Merge Safety Gate

อนุญาต Merge เมื่อ:

- PR เป็น PR ที่ตรวจสอบแล้ว
- Base และ Head SHA ถูกต้อง
- Mergeability เป็น TRUE
- CI ที่จำเป็นผ่านบน Head SHA ล่าสุด
- ไม่มี unresolved review thread ที่ยังต้องแก้
- ไม่มี review request หรือ approval requirement ที่ยังไม่ครบ
- ไม่มีการเปลี่ยนแปลงนอก scope ที่ไม่ได้ตรวจสอบ
- มีการอนุมัติ Merge จากผู้ใช้ตามขอบเขตที่กำหนด

ห้าม Merge เพียงเพราะ PR เปิดอยู่หรือมีบาง workflow ผ่าน

## 9. Scope and Safety

- ห้ามลบข้อมูลหรือไฟล์โดยไม่มีการอนุมัติ
- ห้ามเปิดเผย secrets หรือ credentials
- ห้ามสร้าง billable cloud resources โดยไม่มีการอนุมัติ
- ใช้ local-first และ self-hosted เมื่อเหมาะสม
- ห้ามกล่าวอ้างว่า CI แทนการทดสอบบนเครื่องจริงได้
- ห้ามรายงาน process cleanup หรือ OS isolation ว่าผ่าน หากไม่มีหลักฐานจริง

## 10. Continuity Ledger

ทุกครั้งที่จบหนึ่งรอบ ต้องบันทึก:

- Last completed Work Package
- Current Work Package
- Last verified Head SHA
- Last verified CI run
- Outstanding blockers
- Pending approvals
- Next exact action

การเริ่มรอบใหม่ต้องอ่าน Continuity Ledger ก่อนเริ่มดำเนินงาน

## 10A. Adaptive Reasoning and Problem-Solving

For tasks that encounter a failed implementation path, contradictory evidence, unavailable dependencies, or a technical dead end, use the ARPS requirements in [DCP Adaptive Reasoning & Problem-Solving System](DCP-ADAPTIVE-REASONING-PROBLEM-SOLVING.md).

Required behavior:
- Preserve the original user outcome, measurable acceptance criteria, security constraints and authorized scope.
- Establish facts and root causes before changing strategy; distinguish evidence from hypotheses.
- Consider materially different alternatives when they exist; compare correctness, risk, reversibility, compatibility, maintainability and cost.
- Prefer bounded, reversible experiments with checkpoints; verify the original acceptance criteria after a workaround.
- Detect repeated failures and require a changed hypothesis or strategy; never retry blindly or loop indefinitely.
- Escalate only when authority, clarification, external evidence or a human decision is genuinely required.
- Never weaken security, skip required tests, expand permissions, or claim success to escape a blocker.

ARPS extends AI-01 and this protocol. It does not create a second execution engine, permission system, scheduler, or merge authority. Existing approval and safety gates remain authoritative.

## 11. Completion Definition

Repository จะถือว่า End-to-End Complete ได้เมื่อ:

- ทุก roadmap item มีผลตรวจสอบ
- ไม่มีงานสำคัญที่ถูกละทิ้งโดยไม่ระบุเหตุผล
- Critical tests ผ่าน
- Security และ safety gates ผ่าน
- Documentation ครบและสอดคล้องกับ implementation
- Operational limitations ถูกเปิดเผย
- Main branch และ merge history ตรวจสอบได้
- Remaining work ถูกระบุอย่างชัดเจน

**หลักการสุดท้าย: งานต้องเดินหน้าด้วยหลักฐาน ไม่ใช่เดินหน้าด้วยคำรายงาน**
