"""Deterministic, side-effect-free Virtual RAM validation and preview."""
from __future__ import annotations
import copy
import hashlib
import json
from datetime import datetime, timezone
from typing import Any
from .contract import VirtualRAMConfigError, canonical_config_json, config_digest, parse_config, validate_config
from .discovery import AVAILABLE, UNAVAILABLE, UNKNOWN, CapabilityEvidence
from .evidence_trust import EvidenceVerifier, VerifiedCapabilityEvidence, is_verified_evidence

POLICY_VERSION = "vram-preview-v1"
_DEFAULT_MAX_EVIDENCE_AGE_SECONDS = 300


class VirtualRAMPreviewError(ValueError):
    """Raised when preview inputs are malformed or unsafe to evaluate."""


def _parse_timestamp(value: str, label: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise VirtualRAMPreviewError(f"{label} must be a non-empty ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise VirtualRAMPreviewError(f"{label} must be valid ISO-8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise VirtualRAMPreviewError(f"{label} must include a timezone")
    return parsed.astimezone(timezone.utc)


def _json(value: Any) -> str:
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise VirtualRAMPreviewError("preview input is not canonical JSON data") from exc


def _record(item: VerifiedCapabilityEvidence) -> dict[str, Any]:
    if not is_verified_evidence(item):
        raise VirtualRAMPreviewError("unverified capability evidence is not accepted")
    source = item.evidence
    try:
        checked = CapabilityEvidence(
            capability_id=source.capability_id, availability=source.availability, source=source.source,
            observed_at_utc=source.observed_at_utc, platform=source.platform,
            platform_version=source.platform_version, confidence=source.confidence,
            value=copy.deepcopy(source.value),
        )
    except (AttributeError, TypeError, ValueError) as exc:
        raise VirtualRAMPreviewError("capability evidence is malformed") from exc
    _parse_timestamp(checked.observed_at_utc, "evidence timestamp")
    record = {
        "capability_id": checked.capability_id, "availability": checked.availability,
        "source": checked.source, "observed_at_utc": checked.observed_at_utc,
        "platform": checked.platform, "platform_version": checked.platform_version,
        "confidence": checked.confidence, "value": copy.deepcopy(checked.value),
    }
    record["provenance"] = {
        "key_id": item.key_id, "issuer": item.issuer, "collector_id": item.collector_id,
        "collector_version": item.collector_version,
        "tenant_id": item.tenant_id, "device_id": item.device_id,
        "envelope_digest": item.envelope_digest,
    }
    _json(record)
    return record


def build_preview(
    config: dict[str, Any],
    evidence: list[VerifiedCapabilityEvidence] | tuple[VerifiedCapabilityEvidence, ...],
    *,
    current_revision: int,
    evaluated_at_utc: str,
    expected_tenant_id: str,
    expected_device_id: str,
    expected_platform: str,
    max_evidence_age_seconds: int = _DEFAULT_MAX_EVIDENCE_AGE_SECONDS,
) -> dict[str, Any]:
    """Build a deterministic preview; this function has no host or persistence effects.

    current_revision and expected tenant/device/platform scope must come from
    trusted repository and authenticated route context in the calling DCP service.
    The expected scope is mandatory; body claims cannot choose it. This API accepts
    no actor, role, grant, approval, command or execution argument and cannot confer authority.
    """
    try:
        normalized = validate_config(config)
        typed = parse_config(normalized)
        config_json = canonical_config_json(normalized)
        digest = config_digest(normalized)
    except (VirtualRAMConfigError, TypeError, ValueError) as exc:
        raise VirtualRAMPreviewError("desired configuration is invalid") from exc

    if isinstance(current_revision, bool) or not isinstance(current_revision, int) or current_revision < 0:
        raise VirtualRAMPreviewError("current_revision must be a non-negative integer")
    if isinstance(max_evidence_age_seconds, bool) or not isinstance(max_evidence_age_seconds, int) or not 1 <= max_evidence_age_seconds <= 86400:
        raise VirtualRAMPreviewError("max_evidence_age_seconds must be between 1 and 86400")
    evaluated = _parse_timestamp(evaluated_at_utc, "evaluated_at_utc")
    if not isinstance(evidence, (list, tuple)):
        raise VirtualRAMPreviewError("evidence must contain typed CapabilityEvidence values")

    if not all(isinstance(value, str) and value for value in (expected_tenant_id, expected_device_id, expected_platform)):
        raise VirtualRAMPreviewError("trusted tenant, device and platform scope is required")
    records = []
    seen = set()
    evidence_scopes = set()
    for item in evidence:
        if not is_verified_evidence(item):
            raise VirtualRAMPreviewError("unverified or caller-shaped evidence is not accepted")
        if (item.tenant_id != expected_tenant_id or item.device_id != expected_device_id
                or item.evidence.platform != expected_platform):
            raise VirtualRAMPreviewError("capability evidence does not match expected preview scope")
        record = _record(item)
        evidence_scopes.add((item.tenant_id, item.device_id, item.evidence.platform, item.evidence.platform_version))
        if record["capability_id"] in seen:
            raise VirtualRAMPreviewError("duplicate capability evidence is not accepted")
        seen.add(record["capability_id"])
        records.append(record)
    if len(evidence_scopes) > 1:
        raise VirtualRAMPreviewError("capability evidence from different tenant, device or platform scopes cannot be mixed")
    records.sort(key=lambda item: item["capability_id"])
    evidence_digest = hashlib.sha256(_json(records).encode("utf-8")).hexdigest()
    by_id = {item["capability_id"]: item for item in records}

    blockers: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    capability_results: list[dict[str, str]] = []
    if typed.revision != current_revision:
        blockers.append({"code": "stale_config_revision", "message": "Configuration revision does not match the current repository revision."})

    for capability_id in sorted(typed.capabilities):
        item = by_id.get(capability_id)
        if item is None:
            state = "unknown"
            blockers.append({"code": "capability_evidence_missing", "message": f"No read-only evidence is available for {capability_id}."})
        else:
            observed = _parse_timestamp(item["observed_at_utc"], "evidence timestamp")
            age = (evaluated - observed).total_seconds()
            if age < 0:
                state = "unknown"
                blockers.append({"code": "future_capability_evidence", "message": f"Evidence for {capability_id} is newer than evaluation time."})
            elif age > max_evidence_age_seconds:
                state = "stale"
                blockers.append({"code": "stale_capability_evidence", "message": f"Evidence for {capability_id} exceeds the freshness window."})
            elif item["availability"] == UNAVAILABLE:
                state = "unavailable"
                blockers.append({"code": "capability_unavailable", "message": f"{capability_id} is unavailable on this platform."})
            elif item["availability"] == UNKNOWN:
                state = "unknown"
                blockers.append({"code": "capability_unknown", "message": f"Evidence for {capability_id} is inconclusive."})
            elif item["availability"] == AVAILABLE:
                state = "detected_only"
                warnings.append({"code": "detection_is_not_compatibility_or_activation", "message": f"{capability_id} is detected only; compatibility, activation and effect remain unverified."})
            else:
                state = "unknown"
                blockers.append({"code": "invalid_capability_state", "message": f"Evidence state for {capability_id} is not recognized."})
        capability_results.append({"capability_id": capability_id, "state": state})

    if any(mode in {"automatic", "scheduled", "adaptive"} for mode in typed.modes):
        warnings.append({"code": "selected_modes_remain_inert", "message": "Automatic, scheduled and adaptive selections are intent only; execution is unavailable."})

    blockers.sort(key=lambda item: (item["code"], item["message"]))
    warnings.sort(key=lambda item: (item["code"], item["message"]))
    risk = "blocked" if blockers else ("review_required" if warnings else "informational")
    payload = {
        "policy_version": POLICY_VERSION,
        "evaluated_at_utc": evaluated.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "config_id": typed.config_id, "config_revision": typed.revision,
        "current_revision": current_revision, "config_digest": digest,
        "evidence_digest": evidence_digest,
        "platform": records[0]["platform"] if records else "unknown",
        "platform_version": records[0]["platform_version"] if records else "unknown",
        "proposed_configuration": json.loads(config_json),
        "capabilities": capability_results, "blockers": blockers, "warnings": warnings,
        "risk": risk, "required_approvals": [], "apply_actions": [], "side_effects": "none",
    }
    preview_id = hashlib.sha256(_json(payload).encode("utf-8")).hexdigest()
    return {"preview_id": preview_id, **payload}


def build_preview_from_envelopes(
    config: dict[str, Any], envelopes: list[dict[str, Any]] | tuple[dict[str, Any], ...],
    *, verifier: EvidenceVerifier, expected_tenant_id: str, expected_device_id: str,
    expected_platform: str, current_revision: int, evaluated_at_utc: str,
    max_evidence_age_seconds: int = _DEFAULT_MAX_EVIDENCE_AGE_SECONDS,
) -> dict[str, Any]:
    """Verify collector provenance and scope before building a deterministic preview."""
    try:
        verified = verifier.verify_many(
            envelopes, expected_tenant_id=expected_tenant_id,
            expected_device_id=expected_device_id, expected_platform=expected_platform,
            now_utc=evaluated_at_utc,
        )
    except (TypeError, ValueError) as exc:
        raise VirtualRAMPreviewError("capability evidence provenance verification failed") from exc
    return build_preview(
        config, verified, current_revision=current_revision,
        evaluated_at_utc=evaluated_at_utc, expected_tenant_id=expected_tenant_id,
        expected_device_id=expected_device_id, expected_platform=expected_platform,
        max_evidence_age_seconds=max_evidence_age_seconds,
    )


def canonical_preview_json(preview: dict[str, Any]) -> str:
    """Serialize a preview as deterministic canonical JSON."""
    if not isinstance(preview, dict) or not isinstance(preview.get("preview_id"), str):
        raise VirtualRAMPreviewError("preview must be returned by build_preview")
    return _json(preview)
