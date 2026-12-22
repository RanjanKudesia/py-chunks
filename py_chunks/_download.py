"""The one place a URL is downloaded: http(s) only, public addresses, bounded size.

A source may come from an application's own users, so the address is checked
before any connection is made, on the first request and on every redirect.
"""

from __future__ import annotations

import http.client
import ipaddress
import os
import socket
from urllib import request
from urllib.parse import unquote, urljoin, urlsplit

_ALLOW_PRIVATE = "PY_CHUNKS_ALLOW_PRIVATE_URLS"
_MAX_MB = "PY_CHUNKS_MAX_DOWNLOAD_MB"
_DEFAULT_MAX_MB = 200
_MAX_REDIRECTS = 5
_SCHEMES = ("http", "https")
_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_NAT64_LOCAL = ipaddress.ip_network("64:ff9b:1::/48")


def _private_allowed() -> bool:
    return os.environ.get(_ALLOW_PRIVATE) == "1"


def _max_megabytes() -> int:
    value = os.environ.get(_MAX_MB) or str(_DEFAULT_MAX_MB)
    if not value.isdecimal() or int(value) == 0:
        raise ValueError(f"{_MAX_MB} must be a whole number of megabytes above 0")
    return int(value)


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    if ip.version == 6:
        # IPv6 forms that carry an IPv4 address are judged by that address.
        inner = ip.ipv4_mapped or ip.sixtofour
        if inner is None and ip in _NAT64:
            inner = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        if inner is not None:
            return _is_public(str(inner))
        if ip in _NAT64_LOCAL or ip.is_site_local:
            return False
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


def _refused(host: str) -> ValueError:
    return ValueError(
        f"refused to download from {host!r}: it is not a public address "
        f"(set {_ALLOW_PRIVATE}=1 to allow it)"
    )


def _connect_checked(address, timeout, source_address=None):
    """`socket.create_connection`, but only to addresses that passed the check.

    The name is resolved once and the socket connects to what was checked, so a
    second DNS answer cannot change the destination. The caller keeps the real
    name for the Host header and the TLS certificate check.
    """
    host, port = address
    found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not all(_is_public(info[4][0]) for info in found):
        raise _refused(host)
    error: OSError = OSError(f"no address found for {host!r}")
    for family, kind, proto, _, sockaddr in found:
        sock = None
        try:
            sock = socket.socket(family, kind, proto)
            sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect(sockaddr)
            return sock
        except OSError as exc:
            error = exc
            if sock is not None:
                sock.close()
    raise error


def _check_literal(host: str) -> None:
    """With a proxy the proxy resolves names; refuse what is private as written."""
    name = host.rstrip(".").lower()
    if name == "localhost" or name.endswith(".localhost"):
        raise _refused(host)
    literals = []
    try:
        literals.append(socket.getaddrinfo(host, None, flags=socket.AI_NUMERICHOST)[0][4][0])
    except (OSError, UnicodeError):
        pass
    try:  # short, octal and hex IPv4 spellings
        literals.append(socket.inet_ntoa(socket.inet_aton(host)))
    except (OSError, UnicodeError):
        pass
    if not all(map(_is_public, literals)):
        raise _refused(host)


def _open_checked(handler, connection_class, req):
    proxied = bool(req._tunnel_host) or req.has_proxy()  # pylint: disable=protected-access
    if _private_allowed():
        return handler.do_open(connection_class, req)
    if proxied:
        _check_literal(unquote(urlsplit(req.full_url).hostname or ""))
        return handler.do_open(connection_class, req)

    def connect(host, **kwargs):
        connection = connection_class(host, **kwargs)
        connection._create_connection = _connect_checked  # pylint: disable=protected-access
        return connection

    return handler.do_open(connect, req)


class _HTTPHandler(request.HTTPHandler):
    def http_open(self, req):
        return _open_checked(self, http.client.HTTPConnection, req)


class _HTTPSHandler(request.HTTPSHandler):
    def https_open(self, req):
        return _open_checked(self, http.client.HTTPSConnection, req)


class _RedirectHandler(request.HTTPRedirectHandler):
    max_redirections = _MAX_REDIRECTS

    # The check comes before the standard handler, whose own error for another
    # scheme quotes the whole target URL.
    def http_error_302(self, req, fp, code, msg, headers):
        target = headers.get("location") or headers.get("uri")
        if target:
            scheme = urlsplit(urljoin(req.full_url, target)).scheme
            if scheme not in _SCHEMES:
                raise ValueError(
                    f"refused a redirect to a {scheme!r} address: only http and https"
                )
            if req.type == "https" and scheme == "http":
                raise ValueError("refused a redirect from https to http")
        return super().http_error_302(req, fp, code, msg, headers)

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302


def _opener() -> request.OpenerDirector:
    # Built by hand: the standard opener would also serve file:, ftp: and data:.
    opener = request.OpenerDirector()
    for handler in (
        request.ProxyHandler(),
        request.UnknownHandler(),
        _HTTPHandler(),
        _HTTPSHandler(),
        request.HTTPDefaultErrorHandler(),
        _RedirectHandler(),
        request.HTTPErrorProcessor(),
    ):
        opener.add_handler(handler)
    return opener


def download(url: str, timeout: float) -> bytes:
    """The body at an http(s) URL.

    Raises ValueError for another scheme, a non-public address, an unsafe
    redirect or a body over the size limit; `urllib.error` errors otherwise.
    """
    scheme = urlsplit(url).scheme
    if scheme not in _SCHEMES:
        raise ValueError(f"only http and https URLs can be downloaded, not {scheme!r}")
    megabytes = _max_megabytes()
    limit = megabytes * 1024 * 1024
    host = urlsplit(url).hostname
    too_large = ValueError(
        f"refused to download from {host!r}: larger than {megabytes} MB "
        f"(set {_MAX_MB} to allow more)"
    )
    data = bytearray()
    try:
        with _opener().open(url, timeout=timeout) as response:
            if (response.length or 0) > limit:  # Content-Length, when sent
                raise too_large
            while block := response.read(65536):
                data += block
                if len(data) > limit:
                    raise too_large
            # A sized read returns quietly when the connection drops early.
            if response.length:
                raise http.client.IncompleteRead(bytes(data), response.length)
    except http.client.InvalidURL:
        # Its message quotes the path and query.
        raise ValueError(f"the URL for {host!r} is not valid") from None
    return bytes(data)
