"""Authenticated VRAM capability evidence envelopes and replay protection."""
from __future__ import annotations
import copy, hashlib, hmac, json, re, threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping
from .discovery import CapabilityEvidence
from .contract import CAPABILITIES

EVIDENCE_SCHEMA_VERSION = 1
_ENVELOPE_KEYS = frozenset({"schema_version","key_id","issuer","collector_id","collector_version","tenant_id","device_id","platform","platform_version","nonce","observed_at_utc","evidence","signature"})
_EVIDENCE_KEYS = frozenset({"capability_id","availability","source","observed_at_utc","platform","platform_version","confidence","value"})
_NONCE = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
_SIGNATURE = re.compile(r"^[0-9a-f]{64}$")
_VERIFICATION_TAG = object()

class EvidenceTrustError(ValueError):
    """Evidence provenance, integrity, scope or freshness could not be verified."""

def _canonical(value: Any) -> bytes:
    try:
        encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",",":"), allow_nan=False).encode("utf-8")
        if len(encoded) > 65536:
            raise EvidenceTrustError("evidence envelope exceeds the 64 KiB limit")
        return encoded
    except (TypeError, ValueError, UnicodeEncodeError) as exc:
        raise EvidenceTrustError("evidence is not canonical JSON data") from exc

def _text(value: Any, name: str) -> str:
    if not isinstance(value,str) or not value or len(value)>256 or any(0xD800<=ord(c)<=0xDFFF for c in value):
        raise EvidenceTrustError(f"{name} must be a bounded non-empty Unicode string")
    return value

def _time(value: Any, name: str) -> datetime:
    if not isinstance(value,str) or not value:
        raise EvidenceTrustError(f"{name} must be timezone-aware ISO-8601")
    try: parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError as exc: raise EvidenceTrustError(f"{name} is invalid ISO-8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise EvidenceTrustError(f"{name} must include a timezone")
    return parsed.astimezone(timezone.utc)

@dataclass(frozen=True)
class TrustAnchor:
    key_id: str
    signing_key: bytes = field(repr=False)
    issuer: str
    collector_id: str
    collector_version: str
    tenant_id: str
    device_id: str
    platform: str
    def __post_init__(self):
        for name in ("key_id","issuer","collector_id","collector_version","tenant_id","device_id","platform"): _text(getattr(self,name),name)
        if not isinstance(self.signing_key,bytes) or len(self.signing_key)<32:
            raise EvidenceTrustError("trust anchor key must contain at least 256 bits")

@dataclass(frozen=True)
class VerifiedCapabilityEvidence:
    evidence: CapabilityEvidence
    key_id: str
    issuer: str
    collector_id: str
    collector_version: str
    tenant_id: str
    device_id: str
    nonce: str
    verified_at_utc: str
    envelope_digest: str
    _evidence_digest: str = field(default="",repr=False,compare=False)
    _verification_tag: object = field(default=None,repr=False,compare=False)


def _capability_evidence_payload(evidence: CapabilityEvidence) -> dict[str, Any]:
    if not isinstance(evidence, CapabilityEvidence):
        raise EvidenceTrustError("verified capability evidence type is invalid")
    return {
        "capability_id": evidence.capability_id,
        "availability": evidence.availability,
        "source": evidence.source,
        "observed_at_utc": evidence.observed_at_utc,
        "platform": evidence.platform,
        "platform_version": evidence.platform_version,
        "confidence": evidence.confidence,
        "value": copy.deepcopy(evidence.value),
    }


def is_verified_evidence(value: Any) -> bool:
    """Check verifier provenance and detect mutation of nested evidence payloads.

    CapabilityEvidence is a frozen dataclass, but its nested value dictionary is
    mutable. Bind the in-memory object to the exact canonical payload digest
    verified at ingress so a caller cannot edit a nested value after verification.
    """
    if not isinstance(value, VerifiedCapabilityEvidence) or value._verification_tag is not _VERIFICATION_TAG:
        return False
    try:
        current = hashlib.sha256(_canonical(_capability_evidence_payload(value.evidence))).hexdigest()
    except (EvidenceTrustError, TypeError, ValueError, AttributeError):
        return False
    return isinstance(value._evidence_digest, str) and hmac.compare_digest(
        current, value._evidence_digest
    )

def sign_evidence(evidence: CapabilityEvidence, *, key_id: str, signing_key: bytes, issuer: str,
                  collector_id: str, collector_version: str, tenant_id: str, device_id: str, nonce: str) -> dict[str,Any]:
    """Collector-side helper; possession of an enrolled secret is the signing authority."""
    if not isinstance(evidence,CapabilityEvidence): raise EvidenceTrustError("typed capability evidence required")
    if not isinstance(signing_key,bytes) or len(signing_key)<32: raise EvidenceTrustError("signing key must contain at least 256 bits")
    nonce=_text(nonce,"nonce")
    if not _NONCE.fullmatch(nonce): raise EvidenceTrustError("nonce must be 16-128 URL-safe characters")
    body={
      "schema_version":1,"key_id":_text(key_id,"key_id"),"issuer":_text(issuer,"issuer"),
      "collector_id":_text(collector_id,"collector_id"),"collector_version":_text(collector_version,"collector_version"),"tenant_id":_text(tenant_id,"tenant_id"),
      "device_id":_text(device_id,"device_id"),"platform":_text(evidence.platform,"platform"),
      "platform_version":_text(evidence.platform_version,"platform_version"),"nonce":nonce,
      "observed_at_utc":_text(evidence.observed_at_utc,"observed_at_utc"),
      "evidence":{"capability_id":evidence.capability_id,"availability":evidence.availability,
        "source":evidence.source,"observed_at_utc":evidence.observed_at_utc,
        "platform":evidence.platform,"platform_version":evidence.platform_version,
        "confidence":evidence.confidence,"value":copy.deepcopy(evidence.value)}}
    _time(body["observed_at_utc"],"observed_at_utc")
    return {**body,"signature":hmac.new(signing_key,_canonical(body),hashlib.sha256).hexdigest()}

class EvidenceVerifier:
    """Fail-closed verifier with bounded process-local replay protection."""
    def __init__(self, trust_anchors: Mapping[str,TrustAnchor], *, max_age_seconds:int=300,
                 max_future_skew_seconds:int=30,max_replay_entries:int=4096):
        if not isinstance(trust_anchors,Mapping) or not trust_anchors: raise EvidenceTrustError("server trust anchors are required")
        if type(max_age_seconds)is not int or not 1<=max_age_seconds<=86400: raise EvidenceTrustError("invalid max age")
        if type(max_future_skew_seconds)is not int or not 0<=max_future_skew_seconds<=600: raise EvidenceTrustError("invalid future skew")
        if type(max_replay_entries)is not int or not 1<=max_replay_entries<=100000: raise EvidenceTrustError("invalid replay capacity")
        self._anchors=dict(trust_anchors)
        if any(not isinstance(a,TrustAnchor) or k!=a.key_id for k,a in self._anchors.items()):
            raise EvidenceTrustError("trust anchor mapping is invalid")
        self._max_age=max_age_seconds; self._future_skew=max_future_skew_seconds
        self._max_replay=max_replay_entries; self._seen={}; self._lock=threading.Lock()

    def verify(self,envelope:Mapping[str,Any],*,expected_tenant_id:str,expected_device_id:str,
               expected_platform:str,now_utc:str)->VerifiedCapabilityEvidence:
        if not isinstance(envelope,Mapping) or set(envelope)!=_ENVELOPE_KEYS:
            raise EvidenceTrustError("envelope has missing or unknown fields")
        _canonical(dict(envelope))
        body={k:copy.deepcopy(v) for k,v in envelope.items() if k!="signature"}
        if type(body["schema_version"])is not int or body["schema_version"]!=1:
            raise EvidenceTrustError("unsupported evidence schema")
        key_id=_text(body["key_id"],"key_id"); anchor=self._anchors.get(key_id)
        if anchor is None: raise EvidenceTrustError("unknown collector trust anchor")
        for field_name,expected in (("issuer",anchor.issuer),("collector_id",anchor.collector_id),("collector_version",anchor.collector_version),
            ("tenant_id",anchor.tenant_id),("device_id",anchor.device_id),("platform",anchor.platform)):
            if body[field_name]!=expected: raise EvidenceTrustError(f"{field_name} does not match enrolled trust")
        if body["tenant_id"]!=_text(expected_tenant_id,"expected_tenant_id"): raise EvidenceTrustError("tenant scope mismatch")
        if body["device_id"]!=_text(expected_device_id,"expected_device_id"): raise EvidenceTrustError("device scope mismatch")
        if body["platform"]!=_text(expected_platform,"expected_platform"): raise EvidenceTrustError("platform mismatch")
        _text(body["platform_version"],"platform_version")
        nonce=_text(body["nonce"],"nonce")
        if not _NONCE.fullmatch(nonce): raise EvidenceTrustError("invalid nonce")
        signature=envelope["signature"]
        if not isinstance(signature,str) or not _SIGNATURE.fullmatch(signature): raise EvidenceTrustError("invalid signature encoding")
        expected=hmac.new(anchor.signing_key,_canonical(body),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature,expected): raise EvidenceTrustError("signature verification failed")
        observed=_time(body["observed_at_utc"],"envelope timestamp")
        nested=body["evidence"]
        if not isinstance(nested,Mapping) or set(nested)!=_EVIDENCE_KEYS: raise EvidenceTrustError("capability payload fields are invalid")
        if nested["observed_at_utc"]!=body["observed_at_utc"] or nested["platform"]!=body["platform"] or nested["platform_version"]!=body["platform_version"]:
            raise EvidenceTrustError("nested evidence identity does not match envelope")
        capability_id=_text(nested["capability_id"],"capability_id")
        if capability_id not in CAPABILITIES: raise EvidenceTrustError("unsupported capability ID")
        evidence=CapabilityEvidence(capability_id,nested["availability"],
            _text(nested["source"],"source"),body["observed_at_utc"],body["platform"],
            body["platform_version"],nested["confidence"],copy.deepcopy(nested["value"]))
        _canonical(nested)
        now=_time(now_utc,"now_utc"); age=(now-observed).total_seconds()
        if age>self._max_age: raise EvidenceTrustError("capability evidence is stale")
        if age < -self._future_skew: raise EvidenceTrustError("capability evidence timestamp is in the future")
        replay=(key_id,nonce)
        with self._lock:
            for token, expiry in tuple(self._seen.items()):
                if expiry <= now.timestamp(): del self._seen[token]
            if replay in self._seen: raise EvidenceTrustError("replayed evidence nonce")
            if len(self._seen)>=self._max_replay: raise EvidenceTrustError("replay registry capacity reached; blocked")
            self._seen[replay]=observed.timestamp()+self._max_age+1
        evidence_digest = hashlib.sha256(_canonical(_capability_evidence_payload(evidence))).hexdigest()
        return VerifiedCapabilityEvidence(
            evidence, key_id, anchor.issuer, anchor.collector_id,
            anchor.collector_version, anchor.tenant_id, anchor.device_id, nonce,
            now.isoformat(timespec="seconds").replace("+00:00","Z"),
            hashlib.sha256(_canonical(envelope)).hexdigest(),
            evidence_digest, _VERIFICATION_TAG,
        )

    def verify_many(self,envelopes,*,expected_tenant_id,expected_device_id,expected_platform,now_utc):
        if not isinstance(envelopes,(list,tuple)) or len(envelopes)>64: raise EvidenceTrustError("envelopes must be a list or tuple of at most 64 items")
        values=[self.verify(x,expected_tenant_id=expected_tenant_id,expected_device_id=expected_device_id,
            expected_platform=expected_platform,now_utc=now_utc) for x in envelopes]
        ids=[x.evidence.capability_id for x in values]
        if len(ids)!=len(set(ids)): raise EvidenceTrustError("duplicate capability evidence")
        return values
