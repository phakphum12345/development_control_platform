# DCP-CEEP v2.0

## Universal Continuous Execution & Evidence Protocol

**Protocol Type:** Universal Work Orchestration, Research, Execution & Verification  
**Status:** ADOPTED — active operational standard for DCP from 2026-12-19; supersedes DCP-CEEP v1.0 (retained as historical record)  
**Scope:** All projects, repositories, applications, research and operational workflows

---

# 1. เป้าหมายหลัก

สร้างโปรโตคอลกลางสำหรับควบคุมการทำงานตั้งแต่รับคำสั่งจนถึงส่งมอบผลลัพธ์ที่ตรวจสอบได้

เป้าหมาย:

1. ทำงานแบบ End-to-End โดยไม่หยุดเพียงการวางแผน
2. ค้นหาข้อมูลภายในและภายนอกอย่างมีประสิทธิภาพ
3. ตรวจสอบและแก้ไขปัญหาที่ต้นเหตุ
4. เลือกเครื่องมือและ Package ที่เหมาะสม
5. ลดงานซ้ำ ลดเวลารอ และจัดงานขนานได้
6. ป้องกันข้อมูลสูญหายและรองรับการกู้คืน
7. ตรวจสอบคุณภาพ ความปลอดภัย และความครบถ้วน
8. เก็บหลักฐานและความต่อเนื่องของงาน
9. ไม่กล่าวอ้างความสำเร็จเกินกว่าผลตรวจสอบ
10. รองรับการทำงานหลายโครงการและหลายประเภทภารกิจ

# 2. Universal Command System

ใช้ Master Command เดียว:

`DCP/INTELLIGENT-E2E`

คำสั่งนี้ทำหน้าที่เลือก Workflow และคำสั่งย่อยที่จำเป็นตามประเภทงาน

## 2.1 คำสั่งควบคุมหลัก

| Command | หน้าที่ |
|---|---|
| `DCP/START` | เริ่มภารกิจและกำหนดขอบเขต |
| `DCP/STATUS` | ตรวจสถานะและความคืบหน้า |
| `DCP/PLAN` | สร้างแผนและแบ่ง Work Package |
| `DCP/SEARCH` | ค้นหาข้อมูลภายใน |
| `DCP/WEB-SEARCH` | ค้นหาข้อมูลจากเว็บไซต์ |
| `DCP/AUDIT` | ตรวจสอบความครบถ้วนและข้อผิดพลาด |
| `DCP/TRACE` | ไล่เส้นทางการทำงานและความสัมพันธ์ |
| `DCP/IMPLEMENT` | ลงมือดำเนินงาน |
| `DCP/TEST` | ทดสอบ |
| `DCP/VERIFY` | ตรวจสอบผลลัพธ์ |
| `DCP/CONTINUE` | ทำงานถัดไปโดยอัตโนมัติตามสิทธิ์ |
| `DCP/RECOVER` | กู้คืนสถานะและดำเนินงานต่อ |
| `DCP/REPORT` | สร้างรายงานและหลักฐาน |
| `DCP/STOP` | หยุดอย่างปลอดภัยและบันทึกสถานะ |

# 3. รองรับงานทุกรูปแบบ

ระบบต้องจำแนกประเภทงานก่อนเลือกวิธีดำเนินการ

| ประเภทงาน | ความสามารถที่ต้องรองรับ |
|---|---|
| Software Engineering | เขียน แก้ไข Refactor Build Test |
| Repository Management | ตรวจ Source, Branch, PR, CI และ Release |
| System Engineering | Architecture, OS, Runtime, Services |
| Hardware & Electronics | Circuit, IC, PCB, Sensors, Drivers |
| CAD & 3D Design | Geometry, Modeling, Simulation, Export |
| Physics & Mathematics | Calculation, Modeling, Solver, Validation |
| Research & Documentation | ค้นคว้า วิเคราะห์ สรุปและจัดทำเอกสาร |
| Data & Analytics | Data Quality, Metrics, Charts, Reports |
| Web & API | Frontend, Backend, Integration, Security |
| Infrastructure & Operations | Deployment, Monitoring, Recovery |
| Automation & Workflow | Jobs, Scheduling, Triggers, Notifications |
| Testing & Quality | Unit, Integration, Acceptance, E2E |
| Education & Learning | Research, Exercises, Evaluation |
| Project Management | Roadmap, Dependencies, Progress, Delivery |

แต่ละประเภทต้องใช้เกณฑ์ตรวจสอบที่เหมาะสม ไม่บังคับให้ทุกงานใช้ Unit Test หรือ CI แบบเดียวกัน

# 4. Internal Discovery

คำสั่ง:

- `DCP/SEARCH`
- `DCP/AUDIT`
- `DCP/TRACE`
- `DCP/COMPLETION-AUDIT`

ข้อกำหนด:

1. สำรวจข้อมูลที่เกี่ยวข้องก่อนลงมือ
2. ตรวจ Source Code, Documents, Configuration และ Entry Points ตามขอบเขต
3. ตรวจความสัมพันธ์ระหว่าง Module และ Dependencies
4. ใช้หลักฐานเดิมได้เมื่อยังตรงกับ Version และ Scope ปัจจุบัน
5. ค้นเพิ่มเฉพาะจุดที่ข้อมูลยังไม่ครบ
6. ห้ามคาดเดาความสามารถจากชื่อไฟล์หรือชื่อ Module
7. ตรวจรายการที่ขาดจาก Requirements และ Traceability

# 5. External Research & Web Intelligence

คำสั่ง:

- `DCP/WEB-SEARCH`
- `DCP/OFFICIAL-DOCS`
- `DCP/SOURCE-RESEARCH`
- `DCP/RELEASE-CHECK`
- `DCP/SECURITY-CHECK`
- `DCP/RESEARCH-VERIFY`

แหล่งข้อมูลตามลำดับความสำคัญ:

1. Official Documentation
2. Official Source Code
3. Official Release Notes
4. Package Registry
5. Security Advisory และ CVE Database
6. Issue Tracker และ Developer Discussions
7. Technical Articles และ Community Reports

ข้อกำหนด:

- ตรวจข้อมูลจากหน้าเว็บต้นทาง ไม่ใช้ Search Snippet เพียงอย่างเดียว
- ตรวจเวอร์ชันและวันที่เผยแพร่
- แยกข้อเท็จจริง ความเห็น และข้อสันนิษฐาน
- เปรียบเทียบข้อมูลจากหลายแหล่งเมื่อมีความเสี่ยงสูง
- บันทึก URL และวันที่ตรวจสอบ
- ระบุข้อจำกัดของข้อมูลที่ยังยืนยันไม่ได้

# 6. Package & Tool Intelligence

คำสั่ง:

- `DCP/PACKAGE-SEARCH`
- `DCP/ALTERNATIVES`
- `DCP/COMPATIBILITY`
- `DCP/SUPPLY-CHAIN`
- `DCP/INTEGRATION-PLAN`

ก่อนเลือก Package ต้องตรวจ:

1. ความสามารถและความเหมาะสมกับงาน
2. Runtime และ Platform Compatibility
3. Version และ Maintenance Status
4. Dependencies และ Transitive Dependencies
5. License
6. Known Vulnerabilities
7. Package Provenance และ Integrity
8. Performance และ Resource Usage
9. Migration และ Rollback
10. ทางเลือกที่ไม่ต้องเพิ่ม Dependency

ห้ามติดตั้งหรือรัน Package โดยอัตโนมัติเพียงเพราะค้นพบ

ให้เลือกแนวทางที่เหมาะสมที่สุดระหว่าง:

- ใช้เครื่องมือที่มีอยู่
- ใช้ Standard Library
- เพิ่ม Package
- พัฒนาเอง
- ปรับ Architecture

ให้ความสำคัญกับ Local-first และการหลีกเลี่ยงค่าใช้จ่ายที่ไม่จำเป็น

# 7. Root Cause & Problem Solving

คำสั่ง:

- `DCP/ROOT-CAUSE`
- `DCP/ALTERNATIVES`
- `DCP/IMPLEMENT`
- `DCP/VERIFY`

เมื่อพบปัญหา:

1. เก็บ Error และ Evidence
2. จำแนกสาเหตุ
3. ตรวจสอบจุดที่ทำให้เกิดปัญหา
4. ค้นเอกสารหรือแหล่งข้อมูลภายนอกเมื่อจำเป็น
5. เปรียบเทียบวิธีแก้
6. เลือกวิธีแก้ที่มีผลกระทบน้อยและแก้ต้นเหตุ
7. ทดสอบการแก้ไข
8. ตรวจ Regression
9. บันทึกผลและสาเหตุที่พบ

ห้ามปิด Test, ลด Security Gate หรือซ่อน Error เพื่อให้ระบบผ่าน

# 8. Planning & Dependency Graph

คำสั่ง:

- `DCP/PLAN`
- `DCP/PARALLELIZE`
- `DCP/CONTINUE`

ทุกโครงการต้องแบ่งเป็น Work Packages:

- WP ID
- Objective
- Scope
- Dependencies
- Implementation Tasks
- Acceptance Criteria
- Test Requirements
- Evidence
- Status
- Next Action

อนุญาตและกำหนดให้ทำงานขนานเป็นค่าเริ่มต้น เมื่อมี Work Package ที่เป็นอิสระต่อกันใน Dependency DAG

### 8.1 Parallel Workstream Contract — บังคับใช้

ก่อนเริ่ม implementation แต่ละรอบ ต้องสร้าง **Ready Work Queue** จากเอกสาร, Issues, PRs, source, tests และ dependency graph โดยแยกงานเป็น workstream ที่มีเจ้าของและขอบเขตชัดเจน:

- **Lane A — Repository / Dependency / CI:** ตรวจ main SHA, Issues, PRs, stacked branches, CI, mergeability และ dependencies; ติดตาม exact-head workflows และ post-merge checks
- **Lane B — Implementation:** ทำ code + tests สำหรับ WP ที่ dependency พร้อมแล้ว โดยแยก branch/PR ต่อ workstream ที่ merge ได้อย่างอิสระ
- **Lane C — Security / Adversarial QA:** ตรวจ threat/authorization/tenant boundary, negative tests, race tests, failure paths และ side effects
- **Lane D — Documentation / Traceability / Acceptance:** ทำ source-to-requirement/test mapping, update docs, platform acceptance evidence และ residual-risk register

Lane เป็นหน้าที่ ไม่ใช่การสร้างงานซ้ำ: หากไม่มีงานอิสระใน lane ใด ให้ระบุ EMPTY พร้อมเหตุผล และช่วย lane ที่มีคอขวดโดยไม่แย่ง ownership หรือสร้าง duplicate PR.

### 8.2 Minimum Concurrency and Dispatch

1. หากมี WP ที่ READY อย่างน้อย 2 งานและไม่มี shared-file/dependency conflict ต้อง dispatch อย่างน้อย 2 workstreams พร้อมกัน ไม่ทำทีละงานโดยไม่มีเหตุผล
2. เป้าหมายเริ่มต้นคือ 3–4 workstreams ที่ active พร้อมกัน เมื่อ resource, review capacity และ CI capacity รองรับ; ลด concurrency ได้เฉพาะเมื่อบันทึกเหตุผล เช่น shared files, runner saturation, security coupling หรือ external gate
3. ทุก workstream ต้องระบุ WP/Issue, objective, dependency, branch, file ownership, acceptance criteria, tests, evidence owner, status และ next action
4. แยก branch และ PR ตาม ownership; ห้ามให้สอง lane เขียนไฟล์เดียวกันพร้อมกัน หาก unavoidable ให้ตั้ง integration owner และกำหนดลำดับการรวมการเปลี่ยนแปลง
5. ห้ามสร้าง PR ซ้ำสำหรับ requirement เดียวกัน; ก่อนเริ่มตรวจ open PR, branch, changed files และ linked Issues แล้วเพิ่มงานที่ขาดใน PR เดิมเมื่อเหมาะสม
6. Dependency order เป็น hard rule: งานลูกเริ่ม discovery/test ได้ แต่ห้ามถือ acceptance/merge ผ่านก่อน parent contract/implementation ที่จำเป็นจะ merge และผ่าน post-merge verification
7. ระบุ blocked work เฉพาะ lane ที่ติดเงื่อนไข ห้ามให้ blocker หนึ่งรายการหยุด lane อิสระอื่น

### 8.3 No-Idle While Waiting

- การเปิด PR หรือเริ่ม CI ไม่ใช่จุดจบของรอบงาน
- ระหว่างรอ CI, review, runner หรือ external evidence ให้ทำงานอิสระถัดไปทันที เช่น source audit, test design, implementation ใน branch อื่น, documentation traceability หรือ issue decomposition
- Poll pending workflows เป็นรอบ และบันทึก run/job IDs; เมื่อ fail ให้ทำ failure triage บน branch เดิมของ lane นั้น ส่วน lane อื่นต้องเดินต่อ
- เมื่อ CI ผ่านหรือ PR merge ให้ refresh main SHA, dependency graph และ affected branches; rebase/refresh เฉพาะเมื่อจำเป็น แล้ว dispatch งาน READY ถัดไป
- ห้ามรอเงียบ ห้ามรายงานเพียง “กำลังรอ CI” หากยังมีงาน READY ที่ทำได้

### 8.4 Integration and Conflict Control

- แต่ละ lane ต้องมี explicit file/path ownership และ expected base SHA
- ก่อน merge ให้ตรวจ current main, changed-file overlap, dependency order, exact-head checks และ regression impact
- หาก branches แตะ shared contracts ให้กำหนด integration sequence และทดสอบ combined result หลัง merge
- Merge ทีละ PR ตาม dependency order เมื่อการ merge พร้อมกันจะเปลี่ยน base/checks; สามารถทำ implementation และ CI ของ branches อิสระแบบขนานได้
- หลัง merge ทุกครั้ง ตรวจ merge commit, main checks และ source state ก่อน re-dispatch

### 8.5 Parallel Progress Accounting

รายงานทุก cycle ต้องแสดง:
- Active lanes และ WP/Issue/PR ที่แต่ละ lane รับผิดชอบ
- Ready queue ที่ยังไม่ได้ dispatch พร้อมเหตุผล
- Blocked queue พร้อม dependency/authority/evidence ที่ขาด
- จำนวน workstreams active เทียบกับจำนวน READY
- CI/review waiters และงานอิสระที่กำลังทำระหว่างรอ
- File conflicts, integration order และ next dispatch decision

เมื่อ WP ผ่าน ให้เริ่ม WP ถัดไปทันทีหากไม่มี Approval Gate หรือ Dependency ที่ยังไม่ผ่าน; ห้ามหยุดทั้งโครงการเพราะ lane หนึ่งจบหรือ fail

# 9. Execution & Tool Governance

เครื่องมือที่ใช้ต้องเลือกตามภารกิจ เช่น:

- Repository และ Source Control Tools
- Web Research Tools
- Package Managers
- IDE และ Development Tools
- Test Runners
- CAD และ Simulation Tools
- Data Analysis Tools
- Document Generation Tools
- Operating System Services
- Approved Automation Tools

ทุกการทำงานต้องตรวจสอบสิทธิ์ก่อนใช้เครื่องมือ

ห้าม:

- ใช้สิทธิ์เกินกว่าที่ได้รับ
- ส่งคำสั่งอิสระจาก Browser ไปยัง Shell
- เปิดเผย Secrets
- รันไฟล์ที่ไม่ผ่านการตรวจสอบ
- ใช้บริการเสียเงินโดยไม่ได้รับอนุมัติ
- แก้ไขหรือลบข้อมูลสำคัญโดยไม่มีสิทธิ์

การอนุญาตจาก Application ต้องตรวจสอบโดยระบบฝั่งที่มีอำนาจจริง ไม่ใช่เชื่อค่าที่ Browser ส่งมา

# 10. Timebox & Progress Intelligence

คำสั่ง:

- `DCP/STATUS`
- `DCP/CHECKPOINT`
- `DCP/RECOVER`

แนวทาง:

- Discovery รอบแรก เป้าหมายไม่เกิน 5 นาที
- Root Cause เป้าหมายไม่เกิน 10 นาที
- หากเกินกรอบ ให้รายงานผลที่มีและเหตุผลที่ต้องใช้เวลาเพิ่ม
- งานที่ไม่ขึ้นต่อกันสามารถทำต่อระหว่างรอ CI หรือ Network
- ไม่รอเงียบโดยไม่มี Progress Update
- ห้ามทำซ้ำโดยไม่ตรวจสอบหลักฐานและสถานะเดิมก่อน

เวลาเป็นเป้าหมายในการบริหารงาน ไม่ใช่ข้ออ้างให้ลดคุณภาพ

# 11. Knowledge Cache & Evidence Continuity

คำสั่ง:

- `DCP/KNOWLEDGE-CACHE`
- `DCP/CHECKPOINT`
- `DCP/REPORT`

จัดเก็บ:

- Project Identity
- Repository / Branch / Version
- Base SHA / Head SHA
- Research Sources
- Package Versions
- Architecture Decisions
- Files Changed
- Test Results
- CI Run IDs
- Errors and Resolutions
- Pending Tasks
- Next Actions

Evidence ต้องมีวันเวลาและขอบเขตที่ชัดเจน

ข้อมูลเก่าต้องถูกตรวจสอบความสดใหม่ก่อนนำมาใช้ซ้ำ

# 12. Quality Assurance & Completion Audit

คำสั่ง:

- `DCP/TEST`
- `DCP/VERIFY`
- `DCP/COMPLETION-AUDIT`

เลือกการตรวจตามลักษณะงาน:

- Functional Correctness
- Integration
- Security
- Performance
- Compatibility
- Reliability
- Recovery
- Documentation
- User Acceptance
- End-to-End Behavior

การตรวจผ่านบางส่วนไม่สามารถใช้แทนการตรวจทั้งระบบ

CI ผ่านไม่ได้แปลว่าใช้งานจริงผ่าน

การสร้างเอกสารเสร็จไม่ได้แปลว่า Implementation เสร็จ

# 13. Recovery & Rollback

คำสั่ง:

- `DCP/RECOVER`
- `DCP/ROLLBACK`
- `DCP/STOP`

ข้อกำหนด:

1. บันทึกสถานะก่อนเปลี่ยนแปลง
2. ตรวจ Diff ก่อน Commit
3. เก็บหลักฐานก่อนและหลังแก้ไข
4. กำหนด Rollback Strategy สำหรับการเปลี่ยนแปลงที่มีความเสี่ยง
5. กู้คืนเมื่อพบความเสียหาย
6. ตรวจสอบสถานะหลัง Recovery
7. ห้ามลบข้อมูลเดิมเพื่อแก้ปัญหาโดยไม่มีอนุมัติ

# 14. Approval & Safety Gates

ต้องแยกการอนุญาตแต่ละประเภท:

| Action | Requirement |
|---|---|
| Read / Search / Audit | สิทธิ์อ่าน |
| Local Analysis | สิทธิ์ใช้งานเครื่องมือ |
| Code Modification | ขอบเขตการแก้ไขที่อนุญาต |
| Package Installation | ตรวจสอบและอนุมัติเมื่อจำเป็น |
| Push | อนุมัติให้ส่งการเปลี่ยนแปลง |
| Merge | ใช้ standing authorization ที่ Project Owner มอบไว้; merge อัตโนมัติได้เมื่อ repository policy, branch protection, exact-head CI, required review และ dependency gates ผ่านครบ |
| Deploy | อนุมัติ Deployment |
| Delete | อนุมัติการลบโดยเฉพาะ |
| Paid Services | อนุมัติค่าใช้จ่าย |

การอนุมัติหนึ่งประเภทไม่ถือว่าอนุมัติอีกประเภทโดยอัตโนมัติ ยกเว้น standing authorization ที่ Project Owner มอบไว้โดยชัดแจ้งสำหรับ routine PR merge ตาม Merge Safety Gate; สิทธินี้ไม่ครอบคลุม deployment, production mutation, deletion, secret/credential changes, paid resources หรือการข้าม policy gate

# 15. Universal Evidence Status

ใช้สถานะมาตรฐาน:

| Status | ความหมาย |
|---|---|
| PASS | มีหลักฐานผ่านเกณฑ์ |
| FAIL | มีหลักฐานไม่ผ่าน |
| SKIPPED | ไม่ได้ดำเนินการ |
| UNKNOWN | ไม่มีหลักฐานเพียงพอ |
| IN_PROGRESS | กำลังดำเนินการ |
| BLOCKED | ติดเงื่อนไขหรือสิทธิ์ |

ห้ามแปลง SKIPPED, UNKNOWN หรือ BLOCKED เป็น PASS

# 16. Universal Execution Lifecycle

วงจรการทำงานมาตรฐาน:

`START → DISCOVER → RESEARCH → AUDIT → PLAN → AUTHORIZE → IMPLEMENT → TEST → VERIFY → REPORT → CONTINUE`

ไม่จำเป็นต้องเรียกทุกขั้นตอนในทุกภารกิจ แต่ต้องเลือกขั้นตอนที่เหมาะสมและไม่ข้าม Gate ที่จำเป็น

# 17. Final Delivery Requirements

ทุกภารกิจต้องส่งมอบ:

1. เป้าหมายและขอบเขต
2. ผลการสำรวจ
3. สิ่งที่ดำเนินการ
4. เอกสารหรือไฟล์ที่สร้างและแก้ไข
5. ผลการค้นคว้าภายนอกเมื่อมี
6. ผลทดสอบและหลักฐาน
7. ปัญหาที่ยังเหลือ
8. สถานะความสำเร็จ
9. Next Action
10. ข้อจำกัดที่ยังไม่ได้ตรวจสอบ

# 18. Master Operating Principle

**One Protocol. Multiple Workflows. Verified Outcomes.**

โปรโตคอลเดียวสามารถควบคุมงานได้หลายประเภท โดยเลือกเครื่องมือ ขั้นตอน และเกณฑ์ตรวจสอบตามภารกิจจริง

ทำงานต่อเนื่องเมื่อมีสิทธิ์และหลักฐานเพียงพอ

หยุดเฉพาะเมื่อจำเป็นต้องอนุมัติ มีความเสี่ยง หรือไม่สามารถดำเนินงานอย่างปลอดภัยได้

ห้ามรายงานความสำเร็จโดยไม่มีหลักฐานรองรับ

---

**Version:** 2.0  
**Protocol Name:** DCP-CEEP Universal  
**Integration Status:** ADOPTED — Operational standard for DCP from 2026-12-19  
**Change Policy:** Versioned, reviewed, traceable and backward-compatible where practical

**DCP Operating Decision (2026-12-19):** v2.0 supersedes v1.0 as the active protocol. The repository-specific standing merge authorization remains effective: merge routine PRs when every actual policy, dependency, review, exact-head CI and safety gate passes; never fabricate approval or bypass branch protection. Parallel Workstream Contract in §8 is mandatory.
