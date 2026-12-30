"""Provide request related functionality."""

import json
import ssl
import urllib.request

from physicslab._typing import Dict, Union

_USER_AGENT = "physicslab API client"
_DEFAULT_TIMEOUT = 30.0


def _request_headers(header: Dict[str, str]) -> Dict[str, str]:
    """Copy headers and add a default client identity unless one was supplied."""
    result = dict(header)
    if not any(name.lower() == "user-agent" for name in result):
        result["User-Agent"] = _USER_AGENT
    return result


def get_http(
    domain: str, path: str, port: int = 80, timeout: float = _DEFAULT_TIMEOUT
) -> bytes:
    """Get HTTP bytes with a socket timeout in seconds."""
    if not isinstance(domain, str):
        raise TypeError(
            f"Parameter domain must be of type `str`, but got value {domain} of type `{type(domain).__name__}`"
        )
    if not isinstance(path, str):
        raise TypeError(
            f"Parameter path must be of type `str`, but got value {path} of type `{type(path).__name__}`"
        )
    if not isinstance(port, int):
        raise TypeError(
            f"Parameter port must be of type `int`, but got value {port} of type `{type(port).__name__}`"
        )

    url = f"http://{domain}:{port}/{path}"
    req = urllib.request.Request(url, headers=_request_headers({}))
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


def get_https(
    domain: str,
    path: str,
    port: int = 443,
    verify: bool = True,
    timeout: float = _DEFAULT_TIMEOUT,
) -> bytes:
    """Get HTTPS bytes with a socket timeout in seconds."""
    if not isinstance(domain, str):
        raise TypeError(
            f"Parameter domain must be of type `str`, but got value {domain} of type `{type(domain).__name__}`"
        )
    if not isinstance(path, str):
        raise TypeError(
            f"Parameter path must be of type `str`, but got value {path} of type `{type(path).__name__}`"
        )
    if not isinstance(port, int):
        raise TypeError(
            f"Parameter port must be of type `int`, but got value {port} of type `{type(port).__name__}`"
        )
    if not isinstance(verify, bool):
        raise TypeError(
            f"Parameter verify must be of type `bool`, but got value {verify} of type `{type(verify).__name__}`"
        )

    url = f"https://{domain}:{port}/{path}"
    req = urllib.request.Request(url, headers=_request_headers({}))
    context = None if verify else ssl._create_unverified_context()
    with urllib.request.urlopen(req, context=context, timeout=timeout) as response:
        return response.read()


def post_http(
    domain: str,
    path: str,
    header: Dict[str, str],
    body: Union[bytes, dict],
    port: int = 80,
    timeout: float = _DEFAULT_TIMEOUT,
) -> dict:
    """Post HTTP data with a socket timeout in seconds and decode JSON."""
    if not isinstance(domain, str):
        raise TypeError(
            f"Parameter domain must be of type `str`, but got value {domain} of type `{type(domain).__name__}`"
        )
    if not isinstance(path, str):
        raise TypeError(
            f"Parameter path must be of type `str`, but got value {path} of type `{type(path).__name__}`"
        )
    if not isinstance(header, dict):
        raise TypeError(
            f"Parameter header must be of type `dict`, but got value {header} of type `{type(header).__name__}`"
        )
    if not isinstance(body, (bytes, dict)):
        raise TypeError(
            f"Parameter body must be of type `bytes` or `dict`, but got value {body} of type `{type(body).__name__}`"
        )
    if not isinstance(port, int):
        raise TypeError(
            f"Parameter port must be of type `int`, but got value {port} of type `{type(port).__name__}`"
        )

    if isinstance(body, dict):
        final_body = json.dumps(body).encode("utf-8")
    else:
        final_body = body

    url = f"http://{domain}:{port}/{path}"
    req = urllib.request.Request(
        url, data=final_body, headers=_request_headers(header), method="POST"
    )

    with urllib.request.urlopen(req, timeout=timeout) as response:
        if response.info().get("Content-Encoding") == "gzip":
            import gzip

            content = gzip.decompress(response.read())
        else:
            content = response.read()
        return json.loads(content)


def post_https(
    domain: str,
    path: str,
    header: Dict[str, str],
    body: Union[bytes, dict],
    port: int = 443,
    verify: bool = True,
    timeout: float = _DEFAULT_TIMEOUT,
) -> dict:
    """Post HTTPS data with a socket timeout in seconds and decode JSON."""
    if not isinstance(domain, str):
        raise TypeError(
            f"Parameter domain must be of type `str`, but got value {domain} of type `{type(domain).__name__}`"
        )
    if not isinstance(path, str):
        raise TypeError(
            f"Parameter path must be of type `str`, but got value {path} of type `{type(path).__name__}`"
        )
    if not isinstance(header, dict):
        raise TypeError(
            f"Parameter header must be of type `dict`, but got value {header} of type `{type(header).__name__}`"
        )
    if not isinstance(body, (bytes, dict)):
        raise TypeError(
            f"Parameter body must be of type `bytes` or `dict`, but got value {body} of type `{type(body).__name__}`"
        )
    if not isinstance(port, int):
        raise TypeError(
            f"Parameter port must be of type `int`, but got value {port} of type `{type(port).__name__}`"
        )

    context = None
    if verify == False:
        context = ssl._create_unverified_context()

    if isinstance(body, dict):
        final_body = json.dumps(body).encode("utf-8")
    else:
        final_body = body

    url = f"https://{domain}:{port}/{path}"
    req = urllib.request.Request(
        url, data=final_body, headers=_request_headers(header), method="POST"
    )

    with urllib.request.urlopen(req, context=context, timeout=timeout) as response:
        if response.info().get("Content-Encoding") == "gzip":
            import gzip

            content = gzip.decompress(response.read())
        else:
            content = response.read()
        return json.loads(content)
