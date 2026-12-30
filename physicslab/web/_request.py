"""Shared, pooled HTTP transport for API, CDN, and multipart requests.

Calls make one transport attempt per URL, with at most three same-origin
redirects. There are no automatic error retries, including Retry-After retries;
callers decide whether an operation is safe to repeat. Cross-origin redirects
are rejected so API credentials and upload bodies cannot be forwarded elsewhere.

Each TLS-verification mode has a thread-safe pool with up to 16 connections per
host. Waiting for a connection is bounded by 30 seconds. ``timeout`` controls
connect and read inactivity separately, not the wall-clock duration of a call;
``None`` disables these socket timeouts, but not the pool wait bound. Responses
are preloaded and decoded by urllib3, which releases reusable connections before
returning and discards broken connections when reading fails. No I/O occurs on
import. Environment proxy settings are not implicitly consumed.

"""

import json
import math
import ssl
from urllib.parse import urljoin, urlsplit

import urllib3
from urllib3.response import BaseHTTPResponse

from physicslab._typing import Any, Dict, Optional, Union

_USER_AGENT = "physicslab API client"
_DEFAULT_TIMEOUT = 30.0
_POOL_TIMEOUT = 30.0
_MAX_REDIRECTS = 3
_REDIRECT_STATUSES = (301, 302, 303, 307, 308)

_SECURE_POOL = urllib3.PoolManager(maxsize=16, block=True, cert_reqs=ssl.CERT_REQUIRED)
_INSECURE_POOL = urllib3.PoolManager(
    maxsize=16, block=True, cert_reqs=ssl.CERT_NONE, assert_hostname=False
)


class HTTPStatusError(urllib3.exceptions.HTTPError):
    """An HTTP failure with the decoded response available to business callers."""

    def __init__(self, method: str, url: str, response: BaseHTTPResponse):
        self.method = method
        self.url = url
        self.status = response.status
        self.headers = dict(response.headers)
        self.body = response.data
        super().__init__(f"HTTP {self.status} returned by {method} {url}")


class RedirectError(urllib3.exceptions.HTTPError):
    """A redirect violated the same-origin policy or exceeded the limit."""


def _request_headers(header: Optional[Dict[str, str]]) -> Dict[str, str]:
    """Copy headers and supply a client identity without replacing custom ones."""
    if header is not None and not isinstance(header, dict):
        raise TypeError("header must be a dict or None")
    result = dict(header or {})
    if not any(name.lower() == "user-agent" for name in result):
        result["User-Agent"] = _USER_AGENT
    return result


def _origin(url: str) -> tuple:
    """Normalize an origin for redirect comparison."""
    parsed = urlsplit(url)
    return (
        parsed.scheme,
        parsed.hostname,
        parsed.port or (443 if parsed.scheme == "https" else 80),
    )


def _request(
    domain: str,
    path: str,
    *,
    method: str,
    header: Optional[Dict[str, str]] = None,
    body: Optional[Union[bytes, dict]] = None,
    fields: Optional[Dict[str, Any]] = None,
    port: int = 443,
    verify: bool = True,
    timeout: Optional[float] = _DEFAULT_TIMEOUT,
    use_https: bool = True,
) -> bytes:
    """Send one request with bounded same-origin redirects and no error retries."""
    for name, value in (("domain", domain), ("path", path), ("method", method)):
        if not isinstance(value, str):
            raise TypeError(f"{name} must be a str")
    if method not in ("GET", "POST"):
        raise ValueError("method must be GET or POST")
    if not isinstance(port, int) or isinstance(port, bool):
        raise TypeError("port must be an int")
    if not 1 <= port <= 65535:
        raise ValueError("port must be between 1 and 65535")
    if not isinstance(verify, bool) or not isinstance(use_https, bool):
        raise TypeError("verify and use_https must be bools")
    if timeout is not None:
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
            raise TypeError("timeout must be a number or None")
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
    if body is not None and not isinstance(body, (bytes, dict)):
        raise TypeError("body must be bytes, dict, or None")
    if fields is not None and not isinstance(fields, dict):
        raise TypeError("fields must be a dict or None")
    if fields is not None and body is not None:
        raise ValueError("body and fields cannot be combined")
    headers = _request_headers(header)
    if isinstance(body, dict):
        body = json.dumps(body).encode("utf-8")
        if not any(name.lower() == "content-type" for name in headers):
            headers["Content-Type"] = "application/json"
    if fields is not None:
        body, content_type = urllib3.encode_multipart_formdata(fields)
        headers["Content-Type"] = content_type
    scheme = "https" if use_https else "http"
    url = f"{scheme}://{domain}:{port}/{path}"
    pool = _SECURE_POOL if verify else _INSECURE_POOL
    for redirects in range(_MAX_REDIRECTS + 1):
        response = pool.request(
            method,
            url,
            body=body,
            headers=headers,
            timeout=timeout,
            pool_timeout=_POOL_TIMEOUT,
            retries=False,
            redirect=False,
            preload_content=True,
            decode_content=True,
        )
        if response.status >= 400:
            raise HTTPStatusError(method, url, response)
        location = response.headers.get("Location")
        if response.status not in _REDIRECT_STATUSES or not location:
            return response.data
        target = urljoin(url, location)
        if _origin(target) != _origin(url) or urlsplit(target).username is not None:
            raise RedirectError("Cross-origin redirects are not allowed")
        if redirects == _MAX_REDIRECTS:
            raise RedirectError("Too many redirects")
        if response.status == 303 or (
            response.status in (301, 302) and method == "POST"
        ):
            method, body = "GET", None
            headers = {
                key: value
                for key, value in headers.items()
                if key.lower()
                not in ("content-type", "content-length", "transfer-encoding")
            }
        url = target
    raise AssertionError("Unreachable redirect state")


def get_http(
    domain: str, path: str, port: int = 80, timeout: Optional[float] = _DEFAULT_TIMEOUT
) -> bytes:
    """Get HTTP bytes with connect/read inactivity timeouts in seconds."""
    return _request(
        domain, path, method="GET", port=port, timeout=timeout, use_https=False
    )


def get_https(
    domain: str,
    path: str,
    port: int = 443,
    verify: bool = True,
    timeout: Optional[float] = _DEFAULT_TIMEOUT,
) -> bytes:
    """Get HTTPS bytes, verifying certificates unless explicitly disabled."""
    return _request(
        domain, path, method="GET", port=port, verify=verify, timeout=timeout
    )


def post_http(
    domain: str,
    path: str,
    header: Dict[str, str],
    body: Union[bytes, dict],
    port: int = 80,
    timeout: Optional[float] = _DEFAULT_TIMEOUT,
) -> dict:
    """Post HTTP bytes or JSON and decode the JSON response."""
    return json.loads(
        _request(
            domain,
            path,
            method="POST",
            header=header,
            body=body,
            port=port,
            timeout=timeout,
            use_https=False,
        )
    )


def post_https(
    domain: str,
    path: str,
    header: Dict[str, str],
    body: Union[bytes, dict],
    port: int = 443,
    verify: bool = True,
    timeout: Optional[float] = _DEFAULT_TIMEOUT,
) -> dict:
    """Post HTTPS bytes or JSON and decode the JSON response."""
    return json.loads(
        _request(
            domain,
            path,
            method="POST",
            header=header,
            body=body,
            port=port,
            verify=verify,
            timeout=timeout,
        )
    )


def post_multipart(
    domain: str,
    path: str,
    fields: Dict[str, Any],
    port: int = 80,
    timeout: Optional[float] = 60.0,
) -> dict:
    """Post an in-memory HTTP multipart form and decode the JSON response."""
    return json.loads(
        _request(
            domain,
            path,
            method="POST",
            fields=fields,
            port=port,
            timeout=timeout,
            use_https=False,
        )
    )
