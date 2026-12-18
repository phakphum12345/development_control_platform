# DCP Incident Response and Postmortem Policy

**Status:** GOVERNANCE / IN_PROGRESS

## 1. Objectives

Contain security and availability incidents, preserve evidence, protect tenant boundaries and restore service safely. Incident response must not destroy user data or erase audit evidence.

## 2. Severity and triggers

Define severity using impact, affected tenants, data sensitivity, integrity, availability and exploitability. Triggers include suspected cross-tenant access, credential compromise, stale lease acceptance, artifact tampering, audit loss, unauthorized provisioning, OS isolation failure and migration corruption.

## 3. Response stages

1. Detect and declare; assign incident commander and scope.
2. Preserve relevant logs, audit events, workflow runs, artifact digests and exact commit/configuration versions.
3. Contain: revoke credentials, suspend workers, disable affected routes or stop new jobs using the narrowest safe control.
4. Assess affected tenants/resources and legal/security notification obligations.
5. Eradicate root cause through reviewed changes; do not hot-edit protected main or bypass checks.
6. Recover from verified backups or forward-fix with integrity checks.
7. Verify tenant isolation, identity revocation, lease fencing and artifact integrity before restoring access.
8. Communicate status and known unknowns without exposing another tenant's data.
9. Publish postmortem and track corrective actions.

## 4. Evidence preservation

Retain exact SHAs, workflow/run IDs, check results, audit sequence, relevant resource IDs, timestamps, policy versions and recovery actions. Redact credentials and unnecessary personal data. Restrict incident evidence by need-to-know and tenant ownership.

## 5. Postmortem requirements

Include summary, timeline, impact, detection, root cause, contributing factors, containment, recovery, evidence, what worked, what failed, corrective actions, owners, due dates and verification criteria. Blameless analysis does not remove accountability for control failures.

## 6. Exercises and acceptance

Run tabletop and technical exercises for credential compromise, tenant data exposure, worker compromise, artifact tampering, migration interruption and backup restore. Record actual response times and gaps. No incident process is considered operational until exercised.