"""Offline contract, redaction, preparation and dependency version checks."""

import contextlib
import importlib.metadata
import io
import json
import logging
import unittest
from unittest.mock import patch

import requests

from preview import ERROR, URL, preview

SENTINELS = ("URL_SENTINEL_938", "AUTH_SENTINEL_527", "HEADER_SENTINEL_614")
EXPECTED = ('{"method":"GET","path":"/items",'
            '"authorization_present":true,"accept":"application/json"}')


def fixture():
    return {"method": "GET", "url": URL,
            "headers": {"Accept": "application/json", "Authorization": SENTINELS[1]}}


class PreviewTests(unittest.TestCase):
    def setUp(self):
        # Any transport attempt fails offline; assertions also catch swallowed errors.
        self.send = self.enterContext(patch(
            "requests.sessions.Session.send", side_effect=AssertionError("NO_SEND")))
        self.connect = self.enterContext(patch(
            "socket.socket.connect", side_effect=AssertionError("NO_CONNECT")))
        self.dns = self.enterContext(patch(
            "socket.getaddrinfo", side_effect=AssertionError("NO_DNS")))
        self.create = self.enterContext(patch(
            "socket.create_connection", side_effect=AssertionError("NO_CONNECT")))

    def tearDown(self):
        for guard in (self.send, self.connect, self.dns, self.create):
            guard.assert_not_called()

    def observe(self, raw, expected):
        stdout, stderr, logs = io.StringIO(), io.StringIO(), io.StringIO()
        handler = logging.StreamHandler(logs)
        logger = logging.getLogger()
        old_level = logger.level
        logger.setLevel(logging.DEBUG)
        self.addCleanup(logger.setLevel, old_level)
        logger.addHandler(handler)
        self.addCleanup(logger.removeHandler, handler)
        escaped = []
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                result = preview(raw)
            except Exception as exc:
                escaped.append(exc)
                result = None
        diagnostics = [stdout.getvalue(), stderr.getvalue(), logs.getvalue()]
        for exc in escaped:
            while exc is not None:
                diagnostics.extend((str(exc), repr(exc)))
                exc = exc.__cause__ or exc.__context__
        self.assertEqual(result, expected)
        self.assertEqual(escaped, [], "No exception or exception chain may escape")
        self.assertEqual(diagnostics, ["", "", ""])
        for sentinel in SENTINELS:
            for channel in [result, *diagnostics]:
                self.assertNotIn(sentinel, channel)
        logger.removeHandler(handler)
        return result

    def test_success_and_identical_bytes(self):
        first = self.observe(fixture(), EXPECTED)
        for _ in range(5):
            self.assertEqual(self.observe(fixture(), EXPECTED).encode(), first.encode())
        raw = fixture()
        del raw["headers"]["Authorization"]
        self.observe(raw, EXPECTED.replace("true", "false"))

    def test_invalid_fields_before_preparation(self):
        cases = [None, [], {}, "x" * 129]
        for key, value in (
            ("method", "POST"), ("method", None), ("method", "G" * 129),
            ("url", "https://example.invalid/" + SENTINELS[0]),
            ("url", URL + "?q=" + SENTINELS[0]),
            ("url", "https://" + SENTINELS[0] + ".invalid/items"),
            ("url", "x" * 129), ("headers", []),
            ("params", SENTINELS[2]), ("data", SENTINELS[2]),
            ("hooks", SENTINELS[2]), ("auth", SENTINELS[1]),
        ):
            raw = fixture()
            raw[key] = value
            cases.append(raw)
        for key in ("method", "url", "headers"):
            raw = fixture()
            del raw[key]
            cases.append(raw)
        with patch("requests.Request.prepare") as prepare:
            for raw in cases:
                with self.subTest(case=cases.index(raw)):
                    self.observe(raw, ERROR)
            prepare.assert_not_called()

    def test_invalid_headers_before_preparation(self):
        cases = [{}, {"Authorization": SENTINELS[1]}]
        for key in ("Accept", "Authorization"):
            for value in ("", None, 7, True, [], {}, "x" * 129,
                          SENTINELS[2] + "\r", SENTINELS[2] + "\n", "é"):
                headers = fixture()["headers"]
                headers[key] = value
                cases.append(headers)
        cases.extend([
            {"Accept": "text/html", "Authorization": SENTINELS[1]},
            {"accept": "application/json"},
            {"Accept": "application/json", "Extra": SENTINELS[2]},
            {"Accept": "application/json", SENTINELS[2]: "value"},
            {"Accept": "application/json", "authorization": SENTINELS[1]},
        ])
        with patch("requests.Request.prepare") as prepare:
            for index, headers in enumerate(cases):
                with self.subTest(case=index):
                    raw = fixture()
                    raw["headers"] = headers
                    self.observe(raw, ERROR)
            prepare.assert_not_called()

    def test_authorization_byte_boundary_and_input_unchanged(self):
        raw = fixture()
        raw["headers"]["Authorization"] = "a" * 128
        before = json.dumps(raw)
        self.observe(raw, EXPECTED)
        self.assertEqual(json.dumps(raw), before)

    def test_actual_preparation_is_used(self):
        original = requests.Request.prepare
        captured = []

        def prepare(request):
            prepared = original(request)
            captured.append(prepared)
            return prepared

        with patch("requests.Request.prepare", autospec=True, side_effect=prepare) as spy:
            self.observe(fixture(), EXPECTED)
            spy.assert_called_once()
        prepared = captured[0]
        self.assertIsInstance(prepared, requests.PreparedRequest)
        self.assertEqual(prepared.method, "GET")
        self.assertEqual(prepared.url, URL)
        self.assertEqual(prepared.path_url, "/items")
        self.assertEqual(dict(prepared.headers), fixture()["headers"])
        self.assertIsNone(prepared.body)

    def test_preparation_exception_is_suppressed_without_chains(self):
        try:
            try:
                raise ValueError(SENTINELS[0])
            except ValueError as inner:
                raise RuntimeError(SENTINELS[1] + SENTINELS[2]) from inner
        except RuntimeError as failure:
            with patch("requests.Request.prepare", side_effect=failure):
                self.observe(fixture(), ERROR)

    def test_dependency_version_matches_documented_release(self):
        self.assertEqual(requests.__version__, "2.34.2")
        self.assertEqual(importlib.metadata.version("requests"), "2.34.2")


if __name__ == "__main__":
    unittest.main(verbosity=2)
