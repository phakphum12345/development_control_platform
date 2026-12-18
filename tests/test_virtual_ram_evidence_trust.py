"""Synthetic security tests for signed capability evidence."""
import unittest
from tools.virtual_ram.discovery import AVAILABLE, CapabilityEvidence
from tools.virtual_ram.evidence_trust import EvidenceTrustError,EvidenceVerifier,TrustAnchor,is_verified_evidence,sign_evidence

NOW="2026-12-11T08:00:00Z"
KEY=b"synthetic-test-key-material-at-least-32-bytes"
ANCHOR=TrustAnchor("key-01",KEY,"issuer-01","collector-01","1.2.3","tenant-01","device-01","Linux")

def ev(at=NOW):
    return CapabilityEvidence("physical_ram_monitor",AVAILABLE,"/proc/meminfo",at,"Linux","test-kernel","high",{"total_bytes":4096,"available_bytes":2048})

def signed(nonce="nonce-value-000001",at=NOW,**changes):
    value=sign_evidence(ev(at),key_id=ANCHOR.key_id,signing_key=KEY,issuer=ANCHOR.issuer,
        collector_id=ANCHOR.collector_id,collector_version=ANCHOR.collector_version,tenant_id=ANCHOR.tenant_id,device_id=ANCHOR.device_id,nonce=nonce)
    value.update(changes)
    return value

def verifier(**kwargs): return EvidenceVerifier({"key-01":ANCHOR},**kwargs)

class EvidenceTrustTests(unittest.TestCase):
    def check(self,item=None,**scope):
        return verifier().verify(item or signed(),expected_tenant_id=scope.get("tenant","tenant-01"),
            expected_device_id=scope.get("device","device-01"),expected_platform=scope.get("platform","Linux"),now_utc=NOW)

    def test_valid_envelope_returns_verifier_marked_evidence(self):
        result=self.check()
        self.assertTrue(is_verified_evidence(result))
        self.assertEqual(result.device_id,"device-01")
        self.assertEqual(len(result.envelope_digest),64)

    def test_nested_evidence_mutation_after_verification_invalidates_trust(self):
        result = self.check()
        result.evidence.value["total_bytes"] = 1
        self.assertFalse(is_verified_evidence(result))

    def test_plain_dataclass_is_not_verified(self): self.assertFalse(is_verified_evidence(ev()))

    def test_payload_tampering_fails_signature(self):
        item=signed(); item["evidence"]["value"]["total_bytes"]=99
        with self.assertRaisesRegex(EvidenceTrustError,"signature"): self.check(item)

    def test_unknown_key_and_invalid_signature_fail(self):
        with self.assertRaises(EvidenceTrustError): self.check(signed(key_id="unknown"))
        with self.assertRaisesRegex(EvidenceTrustError,"signature"): self.check(signed(signature="0"*64))

    def test_collector_version_is_bound_to_enrollment(self):
        with self.assertRaisesRegex(EvidenceTrustError,"collector_version"):
            self.check(signed(collector_version="9.9.9"))

    def test_unknown_capability_and_oversized_envelope_fail(self):
        unsupported=CapabilityEvidence("invented_capability",AVAILABLE,"mock",NOW,"Linux","test-kernel","high",{})
        item=sign_evidence(unsupported,key_id=ANCHOR.key_id,signing_key=KEY,issuer=ANCHOR.issuer,
            collector_id=ANCHOR.collector_id,collector_version=ANCHOR.collector_version,
            tenant_id=ANCHOR.tenant_id,device_id=ANCHOR.device_id,nonce="nonce-value-000007")
        with self.assertRaisesRegex(EvidenceTrustError,"unsupported capability"):
            self.check(item)
        oversized=CapabilityEvidence("physical_ram_monitor",AVAILABLE,"mock",NOW,"Linux","test-kernel","high",{"blob":"x"*70000})
        with self.assertRaises(EvidenceTrustError):
            sign_evidence(oversized,key_id=ANCHOR.key_id,signing_key=KEY,issuer=ANCHOR.issuer,
                collector_id=ANCHOR.collector_id,collector_version=ANCHOR.collector_version,
                tenant_id=ANCHOR.tenant_id,device_id=ANCHOR.device_id,nonce="nonce-value-000008")

    def test_cross_tenant_device_and_platform_fail(self):
        for scope in ({"tenant":"tenant-02"},{"device":"device-02"},{"platform":"Windows"}):
            with self.subTest(scope=scope),self.assertRaises(EvidenceTrustError): self.check(**scope)

    def test_replay_nonce_fails(self):
        item=signed(); check=verifier()
        args=dict(expected_tenant_id="tenant-01",expected_device_id="device-01",expected_platform="Linux",now_utc=NOW)
        check.verify(item,**args)
        with self.assertRaisesRegex(EvidenceTrustError,"replayed"): check.verify(item,**args)

    def test_stale_and_future_timestamps_fail(self):
        with self.assertRaisesRegex(EvidenceTrustError,"stale"): self.check(signed(at="2026-12-11T07:00:00Z"))
        with self.assertRaisesRegex(EvidenceTrustError,"future"): self.check(signed(at="2026-12-11T08:05:00Z"))

    def test_unknown_fields_and_schema_downgrade_fail(self):
        with self.assertRaises(EvidenceTrustError): self.check(signed(extra="bad"))
        with self.assertRaises(EvidenceTrustError): self.check(signed(schema_version=0))

    def test_replay_registry_capacity_fails_closed(self):
        check=verifier(max_replay_entries=1)
        args=dict(expected_tenant_id="tenant-01",expected_device_id="device-01",expected_platform="Linux",now_utc=NOW)
        check.verify(signed(),**args)
        with self.assertRaisesRegex(EvidenceTrustError,"capacity"): check.verify(signed("nonce-value-000002"),**args)

    def test_replay_is_still_rejected_at_exact_freshness_boundary(self):
        check=verifier(max_age_seconds=10)
        item=signed()
        args=dict(expected_tenant_id="tenant-01",expected_device_id="device-01",expected_platform="Linux",now_utc=NOW)
        check.verify(item,**args)
        args["now_utc"]="2026-12-11T08:00:10Z"
        with self.assertRaisesRegex(EvidenceTrustError,"replayed"): check.verify(item,**args)

    def test_expired_replay_entries_are_pruned(self):
        check=verifier(max_replay_entries=1)
        first_args=dict(expected_tenant_id="tenant-01",expected_device_id="device-01",expected_platform="Linux",now_utc=NOW)
        check.verify(signed(),**first_args)
        later="2026-12-11T08:06:00Z"
        second=sign_evidence(ev(later),key_id=ANCHOR.key_id,signing_key=KEY,issuer=ANCHOR.issuer,
            collector_id=ANCHOR.collector_id,collector_version=ANCHOR.collector_version,
            tenant_id=ANCHOR.tenant_id,device_id=ANCHOR.device_id,nonce="nonce-value-000006")
        check.verify(second,expected_tenant_id="tenant-01",expected_device_id="device-01",
            expected_platform="Linux",now_utc=later)

    def test_short_key_and_untyped_signing_input_fail(self):
        with self.assertRaises(EvidenceTrustError): TrustAnchor("x",b"weak","i","c","1.0.0","t","d","Linux")
        with self.assertRaises(EvidenceTrustError):
            sign_evidence({},key_id="x",signing_key=KEY,issuer="i",collector_id="c",collector_version="1.0.0",tenant_id="t",device_id="d",nonce="nonce-value-000003")

if __name__=="__main__": unittest.main()
