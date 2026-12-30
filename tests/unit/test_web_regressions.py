"""Offline regression tests for API transport, errors, and deferred login."""

import gzip
import importlib
import json
import subprocess
import sys
import unittest
import urllib.error
from unittest import mock

from physicslab import Category, errors
from physicslab.web import User, _request, api


class TestRequestTransport(unittest.TestCase):
    def response(self, content=b'{"Status": 200}', encoding=None):
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = content
        response.info.return_value = {"Content-Encoding": encoding}
        return response

    def test_all_transports_identify_client_and_set_timeout(self):
        for name in ("get_http", "get_https", "post_http", "post_https"):
            with self.subTest(transport=name):
                response = self.response()
                kwargs = {"domain": "example.com", "path": "Users"}
                if name.startswith("post"):
                    kwargs.update(header={}, body={})
                with mock.patch.object(
                    _request.urllib.request, "urlopen", return_value=response
                ) as urlopen:
                    getattr(_request, name)(**kwargs)
                request = urlopen.call_args.args[0]
                self.assertEqual(
                    request.get_header("User-agent"), "physicslab API client"
                )
                self.assertEqual(urlopen.call_args.kwargs["timeout"], 30.0)
                response.__exit__.assert_called_once()

    def test_custom_timeouts(self):
        for name in ("get_http", "get_https", "post_http", "post_https"):
            with self.subTest(transport=name):
                kwargs = {"domain": "example.com", "path": "Users", "timeout": 60.0}
                if name.startswith("post"):
                    kwargs.update(header={}, body={})
                with mock.patch.object(
                    _request.urllib.request, "urlopen", return_value=self.response()
                ) as urlopen:
                    getattr(_request, name)(**kwargs)
                self.assertEqual(urlopen.call_args.kwargs["timeout"], 60.0)

    def test_post_preserves_headers_and_does_not_mutate_input(self):
        for name in ("post_http", "post_https"):
            for ua_key in ("User-Agent", "user-agent", "USER-AGENT"):
                with self.subTest(transport=name, ua_key=ua_key):
                    headers = {
                        ua_key: "custom client",
                        "Content-Type": "application/json",
                        "x-API-Token": "test-token",
                        "x-API-AuthCode": "test-auth",
                        "x-API-Version": "2411",
                    }
                    original = dict(headers)
                    with mock.patch.object(
                        _request.urllib.request, "urlopen", return_value=self.response()
                    ) as urlopen:
                        result = getattr(_request, name)(
                            "example.com", "Users", headers, {"Language": "Chinese"}
                        )
                    request = urlopen.call_args.args[0]
                    self.assertEqual(headers, original)
                    self.assertEqual(request.get_header("User-agent"), "custom client")
                    for key, value in original.items():
                        self.assertEqual(request.get_header(key.capitalize()), value)
                    self.assertEqual(json.loads(request.data), {"Language": "Chinese"})
                    self.assertEqual(result, {"Status": 200})

    def test_compressed_upload_and_response_are_preserved(self):
        body = gzip.compress(b'{"Workspace": {}}')
        for name in ("post_http", "post_https"):
            with self.subTest(transport=name):
                response = self.response(gzip.compress(b'{"Status": 200}'), "gzip")
                with mock.patch.object(
                    _request.urllib.request, "urlopen", return_value=response
                ) as urlopen:
                    result = getattr(_request, name)(
                        "example.com",
                        "Contents/SubmitExperiment",
                        {"Content-Type": "gzipped/json"},
                        body,
                    )
                request = urlopen.call_args.args[0]
                self.assertEqual(request.data, body)
                self.assertEqual(request.get_header("Content-type"), "gzipped/json")
                self.assertEqual(result["Status"], 200)

    def test_https_verifies_certificates_by_default(self):
        for name in ("get_https", "post_https"):
            for verify in (True, False):
                with self.subTest(transport=name, verify=verify):
                    kwargs = {
                        "domain": "example.com",
                        "path": "Users",
                        "verify": verify,
                    }
                    if name.startswith("post"):
                        kwargs.update(header={}, body={})
                    with (
                        mock.patch.object(
                            _request.urllib.request,
                            "urlopen",
                            return_value=self.response(),
                        ) as urlopen,
                        mock.patch.object(
                            _request.ssl, "_create_unverified_context"
                        ) as unverified,
                    ):
                        getattr(_request, name)(**kwargs)
                    if verify:
                        unverified.assert_not_called()
                        self.assertIsNone(urlopen.call_args.kwargs["context"])
                    else:
                        unverified.assert_called_once_with()
                        self.assertIs(
                            urlopen.call_args.kwargs["context"], unverified.return_value
                        )

    def test_responses_close_when_reading_or_decoding_fails(self):
        for name in ("get_http", "get_https", "post_http", "post_https"):
            with self.subTest(transport=name):
                response = self.response()
                response.read.side_effect = TimeoutError("body read timed out")
                kwargs = {"domain": "example.com", "path": "Users"}
                if name.startswith("post"):
                    kwargs.update(header={}, body={})
                with (
                    mock.patch.object(
                        _request.urllib.request, "urlopen", return_value=response
                    ),
                    self.assertRaises(TimeoutError),
                ):
                    getattr(_request, name)(**kwargs)
                response.__exit__.assert_called_once()
        for name in ("post_http", "post_https"):
            with self.subTest(transport=name, invalid_json=True):
                response = self.response(b"not JSON")
                with (
                    mock.patch.object(
                        _request.urllib.request, "urlopen", return_value=response
                    ),
                    self.assertRaises(json.JSONDecodeError),
                ):
                    getattr(_request, name)("example.com", "Users", {}, {})
                response.__exit__.assert_called_once()

    def test_transport_failures_propagate(self):
        for name in ("get_http", "get_https", "post_http", "post_https"):
            for error in (
                TimeoutError("timed out"),
                urllib.error.HTTPError(
                    "https://example.com", 403, "Forbidden", {}, None
                ),
            ):
                with self.subTest(transport=name, error=type(error).__name__):
                    kwargs = {"domain": "example.com", "path": "Users"}
                    if name.startswith("post"):
                        kwargs.update(header={}, body={})
                    with (
                        mock.patch.object(
                            _request.urllib.request, "urlopen", side_effect=error
                        ),
                        self.assertRaises(type(error)) as raised,
                    ):
                        getattr(_request, name)(**kwargs)
                    self.assertIs(raised.exception, error)
                    if isinstance(error, urllib.error.HTTPError):
                        error.close()


class TestResponseChecking(unittest.TestCase):
    def test_success(self):
        envelope = {"Status": 200, "Message": "", "Data": {}}
        self.assertIs(api._check_response_json(envelope), envelope)
        response = mock.Mock()
        response.json.return_value = envelope
        self.assertIs(api._check_response(response), envelope)
        response.raise_for_status.assert_called_once_with()

    def test_business_errors_use_status_without_code_field(self):
        for status in (400, 403, 404, 500):
            for helper in (api._check_response_json, api._check_response):
                with self.subTest(status=status, helper=helper.__name__):
                    envelope = {
                        "Status": status,
                        "Message": "Test.Failure",
                        "Data": None,
                    }
                    argument = envelope
                    if helper is api._check_response:
                        argument = mock.Mock()
                        argument.json.return_value = envelope
                    with self.assertRaises(errors.ResponseFail) as raised:
                        helper(argument)
                    self.assertEqual(raised.exception.err_code, status)
                    self.assertIn("Test.Failure", str(raised.exception))

    def test_http_failure_precedes_business_response_processing(self):
        response = mock.Mock()
        failure = urllib.error.HTTPError(
            "https://example.com", 403, "Forbidden", {}, None
        )
        response.raise_for_status.side_effect = failure
        callback = mock.Mock()
        with self.assertRaises(urllib.error.HTTPError) as raised:
            api._check_response(response, callback)
        self.assertIs(raised.exception, failure)
        failure.close()
        response.json.assert_not_called()
        callback.assert_not_called()

    def test_callback_receives_business_status(self):
        response = mock.Mock()
        response.json.return_value = {"Status": 403, "Message": "Login.Required"}
        callback = mock.Mock()
        with self.assertRaises(errors.ResponseFail):
            api._check_response(response, callback)
        callback.assert_called_once_with(403)
        callback.side_effect = PermissionError("login failed")
        with self.assertRaises(PermissionError):
            api._check_response(response, callback)


class TestDeferredAnonymousLogin(unittest.TestCase):
    def loaders(self):
        for kind in ("circuit", "celestial", "electromagnetism"):
            module = importlib.import_module(f"physicslab.{kind}.experiment")
            yield module, getattr(module, f"load_{kind}_experiment_from_app")

    def test_import_does_not_access_network(self):
        code = """
from unittest import mock
with (
    mock.patch('urllib.request.urlopen', side_effect=AssertionError('unexpected network')),
    mock.patch('requests.api.request', side_effect=AssertionError('unexpected network')),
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

    def test_invalid_arguments_fail_before_login(self):
        for module, loader in self.loaders():
            for args in (
                (123, Category.Experiment),
                ("content-id", "Experiment"),
                ("content-id", Category.Experiment, "not a user"),
            ):
                with self.subTest(loader=loader.__name__, args=args):
                    with (
                        mock.patch.object(module, "anonymous_login") as login,
                        self.assertRaises(TypeError),
                    ):
                        loader(*args)
                    login.assert_not_called()


if __name__ == "__main__":
    unittest.main()
