"""Offline regression tests for API transport, errors, and deferred login."""

import importlib
import json
import subprocess
import sys
import unittest
from unittest import mock

import urllib3

from physicslab import Category, errors
from physicslab.web import User, _request, api


class TestRequestTransport(unittest.TestCase):
    transports = ("get_http", "get_https", "post_http", "post_https")

    def response(self, content=b'{"Status": 200}', status=200, headers=None):
        # The pool owns preloading, decompression, and connection release.
        return urllib3.HTTPResponse(body=content, status=status, headers=headers)

    def arguments(self, name, **kwargs):
        arguments = {"domain": "example.com", "path": "Users"}
        if name.startswith("post"):
            arguments.update(header={}, body={})
        arguments.update(kwargs)
        return arguments

    def test_all_transports_identify_client_and_set_timeout(self):
        for name in self.transports:
            with self.subTest(transport=name):
                with mock.patch.object(
                    _request._SECURE_POOL, "request", return_value=self.response()
                ) as request:
                    result = getattr(_request, name)(**self.arguments(name))
                request.assert_called_once()
                scheme = "https" if name.endswith("https") else "http"
                port = 443 if scheme == "https" else 80
                self.assertEqual(
                    request.call_args.args,
                    (
                        "POST" if name.startswith("post") else "GET",
                        f"{scheme}://example.com:{port}/Users",
                    ),
                )
                sent = request.call_args.kwargs
                self.assertEqual(
                    sent["headers"],
                    {
                        "User-Agent": "physicslab API client",
                        **(
                            {"Content-Type": "application/json"}
                            if name.startswith("post")
                            else {}
                        ),
                    },
                )
                self.assertEqual(sent["timeout"], 30.0)
                self.assertIs(sent["preload_content"], True)
                self.assertIs(sent["decode_content"], True)
                if name.startswith("post"):
                    self.assertIsInstance(sent["body"], bytes)
                    self.assertEqual(json.loads(sent["body"]), {})
                    self.assertEqual(result, {"Status": 200})
                else:
                    self.assertIsNone(sent["body"])
                    self.assertEqual(result, b'{"Status": 200}')

    def test_custom_timeouts(self):
        for name in self.transports:
            for timeout in (60.0, None):
                with self.subTest(transport=name, timeout=timeout):
                    with mock.patch.object(
                        _request._SECURE_POOL, "request", return_value=self.response()
                    ) as request:
                        getattr(_request, name)(**self.arguments(name, timeout=timeout))
                    self.assertEqual(request.call_args.kwargs["timeout"], timeout)

    def test_post_preserves_headers_and_does_not_mutate_input(self):
        for name in ("post_http", "post_https"):
            for ua_key in (None, "User-Agent", "user-agent", "USER-AGENT"):
                with self.subTest(transport=name, ua_key=ua_key):
                    headers = {
                        "Content-Type": "application/json",
                        "x-API-Token": "test-token",
                        "x-API-AuthCode": "test-auth",
                        "x-API-Version": "2411",
                    }
                    if ua_key is not None:
                        headers[ua_key] = "custom client"
                    original = dict(headers)
                    body = {"Language": "中文"}
                    with mock.patch.object(
                        _request._SECURE_POOL, "request", return_value=self.response()
                    ) as request:
                        result = getattr(_request, name)(
                            "example.com", "Users", headers, body
                        )
                    sent = request.call_args.kwargs
                    self.assertEqual(headers, original)
                    self.assertIsNot(sent["headers"], headers)
                    expected = dict(original)
                    if ua_key is None:
                        expected["User-Agent"] = "physicslab API client"
                    self.assertEqual(sent["headers"], expected)
                    self.assertIsInstance(sent["body"], bytes)
                    self.assertEqual(json.loads(sent["body"].decode("utf-8")), body)
                    self.assertEqual(body, {"Language": "中文"})
                    self.assertEqual(result, {"Status": 200})

    def test_binary_upload_is_not_reencoded(self):
        body = b"\x1f\x8b\x00\xffcompressed-upload"
        for name in ("post_http", "post_https"):
            with self.subTest(transport=name):
                with mock.patch.object(
                    _request._SECURE_POOL, "request", return_value=self.response()
                ) as request:
                    result = getattr(_request, name)(
                        "example.com",
                        "Contents/SubmitExperiment",
                        {"Content-Type": "gzipped/json"},
                        body,
                    )
                self.assertEqual(request.call_args.kwargs["body"], body)
                self.assertEqual(
                    request.call_args.kwargs["headers"]["Content-Type"], "gzipped/json"
                )
                self.assertEqual(result, {"Status": 200})

    def test_get_returns_arbitrary_bytes(self):
        content = b"\x00\xffnot JSON"
        for name in ("get_http", "get_https"):
            with (
                self.subTest(transport=name),
                mock.patch.object(
                    _request._SECURE_POOL,
                    "request",
                    return_value=self.response(content),
                ),
            ):
                self.assertEqual(
                    getattr(_request, name)("example.com", "image"), content
                )

    def test_https_verifies_certificates_by_default(self):
        self.assertIsInstance(_request._SECURE_POOL, urllib3.PoolManager)
        self.assertIsInstance(_request._INSECURE_POOL, urllib3.PoolManager)
        self.assertIsNot(_request._SECURE_POOL, _request._INSECURE_POOL)
        for name in ("get_https", "post_https"):
            for options in ({}, {"verify": True}, {"verify": False}):
                with self.subTest(transport=name, options=options):
                    with (
                        mock.patch.object(
                            _request._SECURE_POOL,
                            "request",
                            return_value=self.response(),
                        ) as secure,
                        mock.patch.object(
                            _request._INSECURE_POOL,
                            "request",
                            return_value=self.response(),
                        ) as insecure,
                    ):
                        getattr(_request, name)(**self.arguments(name, **options))
                    selected, unused = (
                        (secure, insecure)
                        if options.get("verify", True)
                        else (insecure, secure)
                    )
                    selected.assert_called_once()
                    unused.assert_not_called()

    def test_post_rejects_invalid_json(self):
        for name in ("post_http", "post_https"):
            for content in (b"not JSON", b'{"Status":'):
                with (
                    self.subTest(transport=name, content=content),
                    mock.patch.object(
                        _request._SECURE_POOL,
                        "request",
                        return_value=self.response(content),
                    ),
                    self.assertRaises(json.JSONDecodeError),
                ):
                    getattr(_request, name)(**self.arguments(name))

    def test_transport_failures_propagate(self):
        for name in self.transports:
            for error in (
                urllib3.exceptions.ReadTimeoutError(None, "/Users", "timed out"),
                urllib3.exceptions.ProtocolError("incomplete response"),
                urllib3.exceptions.SSLError("certificate verification failed"),
                urllib3.exceptions.DecodeError("invalid compressed response"),
            ):
                with self.subTest(transport=name, error=type(error).__name__):
                    with (
                        mock.patch.object(
                            _request._SECURE_POOL, "request", side_effect=error
                        ) as request,
                        self.assertRaises(type(error)) as raised,
                    ):
                        getattr(_request, name)(**self.arguments(name))
                    self.assertIs(raised.exception, error)
                    request.assert_called_once()

    def test_http_status_errors_preserve_response_details(self):
        for name in self.transports:
            for status in (400, 403, 404, 500, 503):
                with self.subTest(transport=name, status=status):
                    # Invalid JSON must not hide the HTTP failure for POST calls.
                    content = b"upstream unavailable\x00\xff"
                    headers = {"Content-Type": "text/plain", "Retry-After": "5"}
                    response = self.response(content, status, headers)
                    with (
                        mock.patch.object(
                            _request._SECURE_POOL, "request", return_value=response
                        ) as request,
                        self.assertRaises(_request.HTTPStatusError) as raised,
                    ):
                        getattr(_request, name)(**self.arguments(name))
                    failure = raised.exception
                    self.assertIsInstance(failure, urllib3.exceptions.HTTPError)
                    self.assertEqual(failure.status, status)
                    self.assertEqual(dict(failure.headers), headers)
                    self.assertEqual(failure.body, content)
                    self.assertEqual(
                        failure.method, "POST" if name.startswith("post") else "GET"
                    )
                    scheme = "https" if name.endswith("https") else "http"
                    port = 443 if scheme == "https" else 80
                    self.assertEqual(
                        failure.url, f"{scheme}://example.com:{port}/Users"
                    )
                    request.assert_called_once()


class TestResponseChecking(unittest.TestCase):
    def test_success(self):
        envelope = {"Status": 200, "Message": "", "Data": {}}
        self.assertIs(api._check_response_json(envelope), envelope)

    def test_business_errors_use_status_without_code_field(self):
        for status in (400, 403, 404, 500):
            with self.subTest(status=status):
                envelope = {"Status": status, "Message": "Test.Failure", "Data": None}
                original = dict(envelope)
                with self.assertRaises(errors.ResponseFail) as raised:
                    api._check_response_json(envelope)
                self.assertEqual(raised.exception.err_code, status)
                self.assertIn("Test.Failure", str(raised.exception))
                self.assertEqual(envelope, original)


class TestDeferredAnonymousLogin(unittest.TestCase):
    def loaders(self):
        for kind in ("circuit", "celestial", "electromagnetism"):
            module = importlib.import_module(f"physicslab.{kind}.experiment")
            yield module, getattr(module, f"load_{kind}_experiment_from_app")

    def test_import_does_not_access_network(self):
        code = """
from unittest import mock
with (
    mock.patch('urllib3.PoolManager.request', side_effect=AssertionError('unexpected network')),
    mock.patch('socket.socket.connect', side_effect=AssertionError('unexpected network')),
):
    import physicslab
    from physicslab import web
"""
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_omitted_session_logs_in_on_each_call(self):
        for module, loader in self.loaders():
            with self.subTest(loader=loader.__name__):
                users = [mock.Mock(spec=User), mock.Mock(spec=User)]
                for user in users:
                    user.get_summary.side_effect = RuntimeError("stop before parsing")
                with mock.patch.object(
                    module, "anonymous_login", side_effect=users
                ) as login:
                    for _ in users:
                        with self.assertRaisesRegex(
                            RuntimeError, "stop before parsing"
                        ):
                            loader("content-id", Category.Experiment)
                self.assertEqual(login.call_count, 2)
                for user in users:
                    user.get_summary.assert_called_once_with(
                        "content-id", Category.Experiment
                    )

    def test_explicit_none_logs_in_lazily(self):
        for module, loader in self.loaders():
            with self.subTest(loader=loader.__name__):
                user = mock.Mock(spec=User)
                user.get_summary.side_effect = RuntimeError("stop before parsing")
                with (
                    mock.patch.object(
                        module, "anonymous_login", return_value=user
                    ) as login,
                    self.assertRaisesRegex(RuntimeError, "stop before parsing"),
                ):
                    loader("content-id", Category.Experiment, user=None)
                login.assert_called_once_with()
                user.get_summary.assert_called_once_with(
                    "content-id", Category.Experiment
                )

    def test_explicit_session_does_not_login(self):
        for module, loader in self.loaders():
            with self.subTest(loader=loader.__name__):
                user = mock.Mock(spec=User)
                user.get_summary.side_effect = RuntimeError("stop before parsing")
                with (
                    mock.patch.object(module, "anonymous_login") as login,
                    self.assertRaisesRegex(RuntimeError, "stop before parsing"),
                ):
                    loader("content-id", Category.Experiment, user)
                login.assert_not_called()
                user.get_summary.assert_called_once_with(
                    "content-id", Category.Experiment
                )

    def test_remote_experiment_type_is_still_validated(self):
        for module, loader in self.loaders():
            user = mock.Mock(spec=User)
            user.get_summary.return_value = {"Data": {"ContentID": "archive-id"}}
            user.get_experiment.return_value = {"Data": {"Type": 99}}
            with (
                self.subTest(loader=loader.__name__),
                mock.patch.object(module, "anonymous_login") as login,
                self.assertRaises(errors.ExperimentTypeError),
            ):
                loader("content-id", Category.Experiment, user)
            login.assert_not_called()
            user.get_summary.assert_called_once_with("content-id", Category.Experiment)
            user.get_experiment.assert_called_once_with("archive-id")


if __name__ == "__main__":
    unittest.main()
