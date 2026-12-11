# VRAM-05 — Deterministic Preview Engine

## Purpose and boundary

The preview module evaluates an inert desired configuration against typed read-only capability evidence. It returns a deterministic preview identifier, configuration/evidence digests, capability states, blockers, warnings and risk classification.

It does not read or write files, databases, registries, services, kernel interfaces or host settings; invoke subprocesses or privileged APIs; apply ZRAM, swap, pagefile or cache changes; authenticate users; select tenants; grant permissions; approve changes; or emit authoritative audit events.

The calling DCP service must obtain the current revision from the trusted repository and enforce canonical identity, tenant authorization, policy and mandatory audit through approved DCP adapters. The preview function accepts no actor, role, tenant, grant, approval or execution argument. Caller-supplied identity/authority fields are rejected by the strict configuration contract.

## Evidence semantics

Only typed CapabilityEvidence values from the read-only discovery contract are accepted; arbitrary dictionaries and duplicate capability IDs fail closed. Evidence timestamps must be timezone-aware. Missing, unknown, unavailable, future-dated or stale evidence blocks the selected capability.

An available observation means DETECTED ONLY. It does not establish compatibility, configuration, activation, effectiveness, permission or approval. Advanced capabilities without evidence remain unknown and blocked. Evidence is canonicalized and hashed; callers supply a fixed evaluation timestamp so identical inputs produce byte-stable output.

## Result

The preview contains a stable preview_id, policy version and evaluation timestamp; config revision/digest and evidence digest; per-capability state, typed blockers and warnings; risk classification; empty required_approvals and apply_actions arrays; and explicit side_effects: none.

No output contains executable commands, arbitrary paths, elevation instructions or host-apply operations.

## Acceptance coverage

Unit tests cover stable serialization and digest, evidence-order invariance, stale configuration revision, missing/unknown/unavailable/stale/future evidence, detected-only semantics, inert automatic modes, untyped/duplicate evidence, caller-supplied authority fields, timestamp/limit validation and input immutability.

Hosted tests use synthetic fixtures only. They are not target-host acceptance and do not authorize a host probe or mutation.
