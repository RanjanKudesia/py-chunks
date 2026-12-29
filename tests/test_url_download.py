"""URL sources: what is downloaded and what is refused. No outside servers."""

import http.client
import socket
import ssl
import sys
import threading
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

import pytest

from py_chunks import (
    get_chunks,
    get_chunks_from_s3_presigned_url,
    stream_chunks,
    stream_chunks_from_s3_presigned_url,
)
from py_chunks import _download

ALLOW = "PY_CHUNKS_ALLOW_PRIVATE_URLS"
MAX_MB = "PY_CHUNKS_MAX_DOWNLOAD_MB"
SECRET = "?X-Amz-Signature=SECRET"
BODY = b"Hello from the server."


class Handler(BaseHTTPRequestHandler):
    hosts: list = []

    def do_GET(self):  # pylint: disable=invalid-name
        self.hosts.append(self.headers["Host"])
        path = self.path.split("?")[0]
        if path.startswith("/to/"):
            self._reply(302, {"Location": path[4:] + SECRET})
        elif path.startswith("/hops/"):
            left = int(path.split("/")[2])
            target = f"/hops/{left - 1}/a.txt" if left else "/a.txt"
            self._reply(302, {"Location": target})
        elif path == "/declared.txt":
            self._reply(200, {"Content-Length": str(2 * 1024 * 1024)})
        elif path == "/endless.txt":  # no Content-Length
            self._reply(200, {})
            try:
                for _ in range(40):
                    self.wfile.write(b"x" * 65536)
            except OSError:
                pass
        elif path == "/short.txt":
            self._reply(200, {"Content-Length": "100"})
            self.wfile.write(b"only this")
        else:
            self._reply(200, {"Content-Length": str(len(BODY))})
            self.wfile.write(BODY)

    def _reply(self, status, headers):
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()

    def log_message(self, *args):  # pylint: disable=arguments-differ
        pass


@pytest.fixture(name="port", scope="module")
def fixture_port():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()
    server.server_close()


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in (ALLOW, MAX_MB, "http_proxy", "https_proxy", "no_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.upper(), raising=False)
    # macOS and Windows also read proxies from system settings.
    monkeypatch.setattr("urllib.request.getproxies", dict)


@pytest.fixture(name="allowed")
def fixture_allowed(monkeypatch):
    monkeypatch.setenv(ALLOW, "1")


def refused(url, match):
    with pytest.raises(ValueError, match=match) as info:
        get_chunks(url)
    assert "SECRET" not in str(info.value)


@pytest.mark.parametrize("call", [
    get_chunks, stream_chunks,
    get_chunks_from_s3_presigned_url, stream_chunks_from_s3_presigned_url,
])
def test_download_needs_the_setting_for_a_local_address(call, port, monkeypatch):
    url = f"http://127.0.0.1:{port}/a.txt{SECRET}"
    with pytest.raises(ValueError, match=ALLOW) as info:
        call(url)
    assert "SECRET" not in str(info.value)
    monkeypatch.setenv(ALLOW, "1")
    assert list(call(url))[0]["content"] == BODY.decode()


@pytest.mark.parametrize("call", [
    get_chunks_from_s3_presigned_url, stream_chunks_from_s3_presigned_url,
])
@pytest.mark.parametrize("url", ["file:///etc/hosts", "ftp://example.com/a.txt", "data:,x"])
def test_other_schemes_are_refused(call, url, allowed):
    with pytest.raises(ValueError, match="only http and https"):
        call(url, filename="a.txt")


@pytest.mark.parametrize("host", [
    "127.0.0.1", "127.1", "2130706433", "0.0.0.0", "10.1.2.3", "192.168.0.1",
    "169.254.169.254", "100.64.0.1", "224.0.0.1", "[::1]", "[::]", "[fd00::1]",
    "[fe80::1]", "[fec0::1]", "[ff02::1]", "[::ffff:127.0.0.1]",
    "[::ffff:10.0.0.1]", "[2002:7f00:1::]", "[64:ff9b::a9fe:a9fe]",
    "[64:ff9b:1::1]",
])
def test_non_public_addresses_are_refused_without_connecting(host):
    with mock.patch.object(socket.socket, "connect", side_effect=AssertionError):
        if sys.platform == "win32" and host in ("127.1", "2130706433"):
            # Windows does not read these as addresses: no such host.
            with pytest.raises(urllib.error.URLError):
                get_chunks(f"http://{host}/a.txt")
            return
        refused(f"http://{host}/a.txt{SECRET}", ALLOW)
        refused(f"https://{host}/a.txt{SECRET}", ALLOW)


@pytest.mark.parametrize("address", [
    "93.184.216.34", "2606:4700::1111", "::ffff:93.184.216.34", "64:ff9b::5db8:d822",
])
def test_public_forms_pass_the_check(address):
    assert _download._is_public(address)  # pylint: disable=protected-access


def answers(*addresses):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (a, 80)) for a in addresses]


def test_one_private_address_among_public_ones_refuses_the_name():
    with mock.patch("socket.getaddrinfo", return_value=answers("93.184.216.34", "10.0.0.1")), \
            mock.patch.object(socket.socket, "connect", side_effect=AssertionError):
        refused(f"http://mixed.test/a.txt{SECRET}", ALLOW)


def test_connects_to_the_checked_address_and_keeps_the_name(port):
    real_connect = socket.socket.connect
    wanted, lookups = [], []

    def resolve(host, *_args, **_kwargs):
        lookups.append(host)
        return answers("93.184.216.34")

    def connect(sock, sockaddr):
        wanted.append(sockaddr)
        real_connect(sock, ("127.0.0.1", port))

    Handler.hosts.clear()
    with mock.patch("socket.getaddrinfo", resolve), \
            mock.patch.object(socket.socket, "connect", connect):
        assert get_chunks("http://public.test/a.txt")[0]["content"] == BODY.decode()
    assert lookups == ["public.test"]
    assert wanted == [("93.184.216.34", 80)]
    assert Handler.hosts == ["public.test"]


def test_tls_checks_the_certificate_against_the_name():
    seen = []

    def wrap(context, _sock, **kwargs):
        seen.append((kwargs["server_hostname"], context.check_hostname, context.verify_mode))
        raise ssl.SSLError("stop here")

    with mock.patch("socket.getaddrinfo", return_value=answers("93.184.216.34")), \
            mock.patch.object(socket.socket, "connect"), \
            mock.patch.object(ssl.SSLContext, "wrap_socket", wrap):
        with pytest.raises(OSError, match="stop here"):
            get_chunks("https://public.test/a.txt")
    assert seen == [("public.test", True, ssl.CERT_REQUIRED)]


def test_redirect_to_a_private_address_is_checked(port):
    real_connect = socket.socket.connect
    real_resolve = socket.getaddrinfo

    def resolve(host, *args, **kwargs):
        if host == "public.test":
            return answers("93.184.216.34")
        return real_resolve(host, *args, **kwargs)

    def connect(sock, sockaddr):
        assert sockaddr[0] == "93.184.216.34"
        real_connect(sock, ("127.0.0.1", port))

    with mock.patch("socket.getaddrinfo", resolve), \
            mock.patch.object(socket.socket, "connect", connect):
        refused("http://public.test/to/http://10.0.0.1/a.txt", "10.0.0.1")


@pytest.mark.parametrize("target", ["file:///etc/hosts", "ftp://example.com/a.txt"])
def test_redirect_to_another_scheme_is_refused(target, port, allowed):
    refused(f"http://127.0.0.1:{port}/to/{target}", "only http and https")


def test_redirect_from_https_to_http_is_refused():
    handler = _download._RedirectHandler()  # pylint: disable=protected-access
    req = mock.Mock(full_url="https://example.com/a", type="https")
    with pytest.raises(ValueError, match="https to http"):
        handler.http_error_302(req, None, 302, "Found", {"location": "http://example.com/b"})


def test_at_most_five_redirects(port, allowed):
    assert get_chunks(f"http://127.0.0.1:{port}/hops/4/a.txt")
    with pytest.raises(OSError):
        get_chunks(f"http://127.0.0.1:{port}/hops/5/a.txt")


@pytest.mark.parametrize("name", ["declared.txt", "endless.txt"])
def test_size_limit(name, port, allowed, monkeypatch):
    monkeypatch.setenv(MAX_MB, "1")
    refused(f"http://127.0.0.1:{port}/{name}{SECRET}", MAX_MB)


def test_bad_size_setting(port, monkeypatch):
    monkeypatch.setenv(MAX_MB, "lots")
    refused(f"http://127.0.0.1:{port}/a.txt", MAX_MB)


def test_cut_off_download_is_an_error(port, allowed):
    with pytest.raises(http.client.IncompleteRead):
        get_chunks(f"http://127.0.0.1:{port}/short.txt")


def test_control_characters_do_not_leak_the_query(allowed):
    refused("http://127.0.0.1:9/a b.txt" + SECRET, "not valid")


def test_proxy_is_used_and_literal_private_hosts_are_still_refused(port, monkeypatch):
    proxies = {"http": f"http://127.0.0.1:{port}", "https": f"http://127.0.0.1:{port}"}
    monkeypatch.setattr("urllib.request.getproxies", lambda: proxies)
    monkeypatch.setattr("urllib.request.proxy_bypass", lambda host: False)
    Handler.hosts.clear()
    # The name is not resolved here; the request reaches the (private) proxy.
    assert get_chunks("http://no-such-host.test/a.txt")[0]["content"] == BODY.decode()
    assert Handler.hosts == ["no-such-host.test"]
    with mock.patch.object(socket.socket, "connect", side_effect=AssertionError):
        for host in ("127.0.0.1", "0177.0.0.1", "%31%30.0.0.1", "[::1]", "localhost"):
            refused(f"http://{host}/a.txt{SECRET}", ALLOW)
            refused(f"https://{host}/a.txt{SECRET}", ALLOW)
