from __future__ import annotations

import io
import unittest
from email.message import Message
from pathlib import Path

from tools.cloud_gateway.policy import PolicyDenied
from tools.cloud_gateway.server import make_handler as make_gateway_handler
from tools.http_json import StrictJSONError, strict_json_object
from tools.local_auth_proxy import make_handler as make_proxy_handler


class StrictJSONDecoderTests(unittest.TestCase):
    def test_accepts_unique_nested_json_object(self):
        self.assertEqual(
            strict_json_object(b'{"job":{"id":"abc","attempt":2},"enabled":true}'),
            {"job": {"id": "abc", "attempt": 2}, "enabled": True},
        )

    def test_rejects_duplicate_top_level_keys(self):
        with self.assertRaises(StrictJSONError):
            strict_json_object(b'{"role":"owner","role":"operator"}')

    def test_rejects_duplicate_nested_keys(self):
        with self.assertRaises(StrictJSONError):
            strict_json_object(b'{"job":{"id":"first","id":"second"}}')

    def test_rejects_non_finite_numbers(self):
        for raw in (
            b'{"value":NaN}',
            b'{"value":Infinity}',
            b'{"value":-Infinity}',
            b'{"value":1e999}',
            b'{"value":-1e999}',
        ):
            with self.subTest(raw=raw):
                with self.assertRaises(StrictJSONError):
                    strict_json_object(raw)

    def test_accepts_json_at_the_nesting_depth_limit(self):
        depth = 64
        raw = (b'{"nested":' * depth) + b'0' + (b'}' * depth)
        self.assertIsInstance(strict_json_object(raw), dict)

    def test_rejects_excessively_nested_json_before_recursive_decode(self):
        depth = 65
        raw = (b'{"nested":' * depth) + b'0' + (b'}' * depth)
        self.assertLessEqual(len(raw), 32768)
        with self.assertRaisesRegex(StrictJSONError, "nesting"):
            strict_json_object(raw)

    def test_nesting_scanner_ignores_brackets_inside_json_strings(self):
        self.assertEqual(
            strict_json_object(b'{"text":"[[[[{{{{]]]]}}}}"}'),
            {"text": "[[[[{{{{]]]]}}}}"},
        )

    def test_rejects_invalid_utf8_invalid_json_and_non_object_values(self):
        for raw in (b'{"value":"\xff"}', b'{"value":', b'[1,2]', b'null', b'"text"'):
            with self.subTest(raw=raw):
                with self.assertRaises(StrictJSONError):
                    strict_json_object(raw)

    def _handler_with_body(self, handler_type, raw: bytes, content_length=None):
        handler = object.__new__(handler_type)
        headers = Message()
        headers["Content-Length"] = str(len(raw) if content_length is None else content_length)
        handler.headers = headers
        handler.rfile = io.BytesIO(raw)
        return handler

    def test_gateway_http_body_uses_strict_decoder(self):
        handler_type = make_gateway_handler(None, "test-api-token")
        handler = self._handler_with_body(
            handler_type, b'{"worker_id":"runner-1","worker_id":"runner-2"}'
        )
        with self.assertRaises(PolicyDenied) as caught:
            handler.body()
        self.assertEqual(caught.exception.status_code, 400)

    def test_local_auth_proxy_http_body_uses_strict_decoder(self):
        handler_type = make_proxy_handler(None, Path("."))
        handler = self._handler_with_body(
            handler_type, b'{"job":{"id":"first","id":"second"}}'
        )
        with self.assertRaises(ValueError):
            handler.body()

    def test_gateway_and_proxy_reject_truncated_bodies(self):
        raw = b'{}'
        gateway_type = make_gateway_handler(None, "test-api-token")
        proxy_type = make_proxy_handler(None, Path("."))
        gateway_handler = self._handler_with_body(gateway_type, raw, content_length=8)
        proxy_handler = self._handler_with_body(proxy_type, raw, content_length=8)
        with self.assertRaises(PolicyDenied) as caught:
            gateway_handler.body()
        self.assertEqual(caught.exception.status_code, 400)
        with self.assertRaises(ValueError):
            proxy_handler.body()

    def test_gateway_and_proxy_reject_ambiguous_http_body_framing(self):
        raw = b'{}'
        gateway_type = make_gateway_handler(None, "test-api-token")
        proxy_type = make_proxy_handler(None, Path("."))
        for framing in ("duplicate-content-length", "transfer-encoding"):
            with self.subTest(framing=framing):
                for handler_type in (gateway_type, proxy_type):
                    handler = object.__new__(handler_type)
                    headers = Message()
                    headers.add_header("Content-Length", str(len(raw)))
                    if framing == "duplicate-content-length":
                        headers.add_header("Content-Length", str(len(raw)))
                    else:
                        headers.add_header("Transfer-Encoding", "chunked")
                    handler.headers = headers
                    handler.rfile = io.BytesIO(raw)
                    with self.assertRaises(ValueError):
                        handler.body()

    def test_gateway_and_proxy_accept_the_same_unambiguous_body(self):
        raw = b'{"confirmation":"CANCEL","metadata":{"attempt":1}}'
        gateway_type = make_gateway_handler(None, "test-api-token")
        proxy_type = make_proxy_handler(None, Path("."))
        gateway_handler = self._handler_with_body(gateway_type, raw)
        proxy_handler = self._handler_with_body(proxy_type, raw)
        expected = {"confirmation": "CANCEL", "metadata": {"attempt": 1}}
        self.assertEqual(gateway_handler.body(), expected)
        proxy_value, proxy_raw = proxy_handler.body()
        self.assertEqual(proxy_value, expected)
        self.assertEqual(proxy_raw, raw)


if __name__ == "__main__":
    unittest.main()
