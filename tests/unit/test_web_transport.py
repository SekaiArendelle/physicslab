"""Exercise the real pooled transport against an isolated loopback HTTP server."""

import concurrent.futures
import gzip
import json
import pathlib
import ssl
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

import urllib3

from physicslab import errors
from physicslab.web import _request, api, webutils


class TestPooledTransport(unittest.TestCase):
    def setUp(self):
        self.records = []
        self.barrier = None
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def handle(self):
                try:
                    super().handle()
                except ConnectionResetError, ConnectionAbortedError:
                    pass

            def do_POST(self):
                self.do_GET()

            def do_GET(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                owner.records.append(
                    (
                        self.path,
                        self.client_address[1],
                        self.command,
                        dict(self.headers),
                        body,
                    )
                )
                status, data, extra = 200, b'{"Status":200}', {}
                if self.path == "/wave":
                    owner.barrier.wait(timeout=10)
                elif self.path == "/gzip":
                    data = gzip.compress(data)
                    extra["Content-Encoding"] = "gzip"
                elif self.path == "/error":
                    status, data = 503, b'{"error":"unavailable"}'
                    extra["Retry-After"] = "0"
                elif self.path == "/missing":
                    status, data = 404, b"<Error>missing</Error>"
                elif self.path == "/slow":
                    time.sleep(0.15)
                elif self.path == "/broken":
                    self.send_response(200)
                    self.send_header("Content-Length", "100")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(b"short")
                    self.close_connection = True
                    return
                elif self.path.startswith("/redirect/"):
                    status = int(self.path.rsplit("/", 1)[1])
                    extra["Location"] = "/done"
                elif self.path == "/loop":
                    status, extra["Location"] = 302, "/loop"
                elif self.path == "/external":
                    status, extra["Location"] = 307, "http://localhost:1/forbidden"
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                for key, value in extra.items():
                    self.send_header(key, value)
                self.end_headers()
                try:
                    self.wfile.write(data)
                except BrokenPipeError, ConnectionResetError, ConnectionAbortedError:
                    pass

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.pool = urllib3.PoolManager(maxsize=4, block=True)
        self.patch = mock.patch.object(_request, "_SECURE_POOL", self.pool)
        self.patch.start()
        self.addCleanup(self.cleanup_server)
        self.port = self.server.server_address[1]

    def cleanup_server(self):
        self.patch.stop()
        self.pool.clear()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def get(self, path, **kwargs):
        return _request.get_http("127.0.0.1", path, port=self.port, **kwargs)

    def test_serial_and_concurrent_waves_reuse_connections(self):
        for _ in range(3):
            self.get("serial")
        self.assertEqual(len({r[1] for r in self.records}), 1)
        self.records.clear()
        self.barrier = threading.Barrier(4)
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            for _ in range(2):
                list(executor.map(lambda _: self.get("wave"), range(4)))
        self.assertEqual(len(self.records), 8)
        self.assertEqual(len({r[1] for r in self.records}), 4)
        self.assertTrue(
            all(r[3]["User-Agent"] == "physicslab API client" for r in self.records)
        )

    def test_gzip_and_precompressed_upload(self):
        body = gzip.compress(b'{"Workspace":{}}')
        result = _request.post_http(
            "127.0.0.1", "gzip", {"Content-Type": "gzipped/json"}, body, port=self.port
        )
        self.assertEqual(result, {"Status": 200})
        self.assertEqual(self.records[0][4], body)
        self.assertEqual(self.records[0][3]["Content-Type"], "gzipped/json")

    def test_http_failure_is_not_retried_and_keeps_response(self):
        with self.assertRaises(_request.HTTPStatusError) as raised:
            self.get("error")
        self.assertEqual(len(self.records), 1)
        self.assertEqual(raised.exception.status, 503)
        self.assertEqual(raised.exception.headers["Retry-After"], "0")
        self.assertEqual(json.loads(raised.exception.body), {"error": "unavailable"})
        port = self.records[0][1]
        self.get("ok")
        self.assertEqual(self.records[-1][1], port)

    def test_redirect_policy_and_post_method_semantics(self):
        for status in (301, 302, 303, 307, 308):
            with self.subTest(status=status):
                _request.post_http(
                    "127.0.0.1",
                    f"redirect/{status}",
                    {
                        "Content-Type": "application/octet-stream",
                        "x-API-Token": "test-token",
                    },
                    b"payload",
                    port=self.port,
                )
                record = self.records[-1]
                preserve = status in (307, 308)
                self.assertEqual(record[2], "POST" if preserve else "GET")
                self.assertEqual(record[4], b"payload" if preserve else b"")
                self.assertEqual(record[3]["x-API-Token"], "test-token")
                if not preserve:
                    self.assertNotIn("Content-Type", record[3])
                    self.assertNotIn("Content-Length", record[3])
        self.records.clear()
        with self.assertRaises(_request.RedirectError):
            self.get("external")
        self.assertEqual(len(self.records), 1)
        self.records.clear()
        with self.assertRaises(_request.RedirectError):
            self.get("loop")
        self.assertEqual(len(self.records), 4)

    def test_read_timeout_and_broken_response_do_not_poison_pool(self):
        pool = urllib3.PoolManager(maxsize=1, block=True)
        self.addCleanup(pool.clear)
        with (
            mock.patch.object(_request, "_SECURE_POOL", pool),
            mock.patch.object(_request, "_POOL_TIMEOUT", 0.1),
        ):
            for _ in range(3):
                with self.assertRaises(urllib3.exceptions.ReadTimeoutError):
                    self.get("slow", timeout=0.03)
                with self.assertRaises(urllib3.exceptions.ProtocolError):
                    self.get("broken")
                self.assertEqual(self.get("ok"), b'{"Status":200}')

    def test_pool_wait_is_bounded(self):
        pool = urllib3.PoolManager(maxsize=1, block=True)
        self.addCleanup(pool.clear)
        connection_pool = pool.connection_from_url(f"http://127.0.0.1:{self.port}")
        connection = connection_pool._get_conn()
        try:
            with (
                mock.patch.object(_request, "_SECURE_POOL", pool),
                mock.patch.object(_request, "_POOL_TIMEOUT", 0.03),
                self.assertRaises(urllib3.exceptions.EmptyPoolError),
            ):
                self.get("ok", timeout=None)
        finally:
            connection_pool._put_conn(connection)
        self.assertEqual(self.records, [])

    def test_multipart_wire_format(self):
        _request.post_multipart(
            "127.0.0.1",
            "form",
            {
                "policy": "test-policy",
                "authorization": "test-auth",
                "file": ("temp.jpg", b"image-bytes", None),
            },
            port=self.port,
        )
        record = self.records[-1]
        self.assertIn("multipart/form-data; boundary=", record[3]["Content-Type"])
        for part in (
            b'name="policy"',
            b"test-policy",
            b'name="authorization"',
            b"test-auth",
            b'name="file"; filename="temp.jpg"',
            b"image-bytes",
        ):
            self.assertIn(part, record[4])

    def test_missing_avatar_preserves_index_error(self):
        actual = _request.get_http
        with (
            mock.patch.object(
                _request,
                "get_http",
                side_effect=lambda *args, **kwargs: actual(
                    "127.0.0.1", "missing", port=self.port
                ),
            ),
            self.assertRaises(IndexError),
        ):
            api.get_avatar("0" * 24, 1, "users", "full")


class TestTransportValidation(unittest.TestCase):
    def test_pool_configuration_is_bounded_and_tls_isolated(self):
        secure = _request._SECURE_POOL.connection_pool_kw
        insecure = _request._INSECURE_POOL.connection_pool_kw
        self.assertEqual(secure["maxsize"], 16)
        self.assertIs(secure["block"], True)
        self.assertEqual(secure["cert_reqs"], ssl.CERT_REQUIRED)
        self.assertEqual(insecure["cert_reqs"], ssl.CERT_NONE)
        self.assertIs(insecure["assert_hostname"], False)

    def test_unsafe_redirects_do_not_forward_credentials_or_bodies(self):
        for location in (
            "https://example.test:80/target",
            "http://example.test:81/target",
            "http://other.test:80/target",
            "http://user:password@example.test:80/target",
        ):
            response = urllib3.HTTPResponse(
                status=307, body=b"", headers={"Location": location}
            )
            with (
                self.subTest(location=location),
                mock.patch.object(
                    _request._SECURE_POOL, "request", return_value=response
                ) as request,
                self.assertRaises(_request.RedirectError),
            ):
                _request.post_http(
                    "example.test",
                    "source",
                    {"x-API-Token": "test-token"},
                    b"private-body",
                )
            request.assert_called_once()
            self.assertEqual(request.call_args.args[1], "http://example.test:80/source")

    def test_invalid_domain_constraints_fail_before_network(self):
        cases = [
            ({"method": "DELETE"}, ValueError),
            ({"fields": {}, "body": b"data"}, ValueError),
            ({"port": True}, TypeError),
            ({"port": 0}, ValueError),
            ({"port": 65536}, ValueError),
            ({"timeout": True}, TypeError),
            ({"timeout": 0}, ValueError),
            ({"timeout": -1}, ValueError),
            ({"timeout": float("nan")}, ValueError),
            ({"timeout": float("inf")}, ValueError),
        ]
        with mock.patch.object(_request._SECURE_POOL, "request") as request:
            for options, error in cases:
                with self.subTest(options=options), self.assertRaises(error):
                    arguments = {
                        "domain": "example.test",
                        "path": "test",
                        "method": "GET",
                    }
                    arguments.update(options)
                    _request._request(**arguments)
            request.assert_not_called()

    def test_post_responses_require_json_objects(self):
        for name in ("post_http", "post_https", "post_multipart"):
            for payload in (b"[]", b"null", b'"text"', b"42", b"true"):
                response = urllib3.HTTPResponse(status=200, body=payload)
                arguments = {"domain": "example.test", "path": "test"}
                if name == "post_multipart":
                    arguments["fields"] = {}
                else:
                    arguments.update(header={}, body={})
                with (
                    self.subTest(transport=name, payload=payload),
                    mock.patch.object(
                        _request._SECURE_POOL, "request", return_value=response
                    ) as request,
                    self.assertRaisesRegex(TypeError, "JSON object"),
                ):
                    getattr(_request, name)(**arguments)
                request.assert_called_once()


class TestUploadImage(unittest.TestCase):
    def test_field_mapping_and_business_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "image.jpg"
            path.write_bytes(b"test-image-bytes")
            for status in (200, 403):
                result = {"code": status, "message": "test-response"}
                with (
                    self.subTest(status=status),
                    mock.patch.object(
                        _request, "post_multipart", return_value=result
                    ) as upload,
                ):
                    if status == 200:
                        self.assertIs(
                            api.User.upload_image(
                                None, "test-policy", "test-auth", path
                            ),
                            result,
                        )
                    else:
                        with self.assertRaises(errors.ResponseFail) as raised:
                            api.User.upload_image(
                                None, "test-policy", "test-auth", path
                            )
                        self.assertEqual(raised.exception.err_code, 403)
                    upload.assert_called_once_with(
                        "v0.api.upyun.com",
                        "qphysics",
                        {
                            "policy": "test-policy",
                            "authorization": "test-auth",
                            "file": ("temp.jpg", b"test-image-bytes", None),
                        },
                    )


class TestIteratorRetryPolicy(unittest.TestCase):
    def failure(self, status):
        return _request.HTTPStatusError(
            "GET",
            "http://example.test",
            urllib3.HTTPResponse(status=status, body=b"error"),
        )

    def test_retry_counts_and_backoff(self):
        for limit in (0, 1, 3):
            with (
                self.subTest(limit=limit),
                mock.patch.object(webutils.time, "sleep") as sleep,
            ):
                task = mock.Mock(side_effect=self.failure(503))
                with self.assertRaises(
                    _request.HTTPStatusError if limit == 0 else errors.MaxRetryError
                ):
                    webutils._run_task(limit, task)
                self.assertEqual(task.call_count, limit + 1)
                self.assertEqual(sleep.call_count, limit)

    def test_unlimited_retry_can_recover(self):
        task = mock.Mock(side_effect=[self.failure(429), TimeoutError(), "ok"])
        with mock.patch.object(webutils.time, "sleep") as sleep:
            self.assertEqual(webutils._run_task(None, task), "ok")
        self.assertEqual(sleep.call_args_list, [mock.call(0.25), mock.call(0.5)])

    def test_permanent_failures_are_not_retried(self):
        for failure in (
            self.failure(400),
            self.failure(403),
            self.failure(404),
            urllib3.exceptions.SSLError("bad certificate"),
            _request.RedirectError("unsafe"),
            errors.ResponseFail(403, "denied"),
        ):
            with (
                self.subTest(error=type(failure).__name__),
                mock.patch.object(webutils.time, "sleep") as sleep,
            ):
                task = mock.Mock(side_effect=failure)
                with self.assertRaises(type(failure)):
                    webutils._run_task(None, task)
                task.assert_called_once()
                sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
