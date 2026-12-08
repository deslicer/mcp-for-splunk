"""DAI supplies the approved dial address and the DNS authority separately."""

import socket
import ssl
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from mcp_itsi.client.http_client import ITSIClient
from mcp_itsi.config.headers import extract_request_config
from mcp_itsi.config.settings import load_settings
from mcp_server_for_splunk.client.pinned_handler import pinned_handler
from mcp_server_for_splunk.client.splunk_client import PINNED_ADDRESS_KEY, get_splunk_config
from mcp_server_for_splunk.core.base import BaseTool
from mcp_server_for_splunk.core.client_config_cache import ClientConfigCacheKeyResolver
from mcp_server_for_splunk.core.client_identity import ClientConnectionManager
from mcp_server_for_splunk.core.utils import extract_client_config_from_headers

NAME = "search.example.test"
PIN = "127.0.0.1"


def sdk_config(headers):
    return get_splunk_config(extract_client_config_from_headers(headers))


def itsi_config(headers):
    return extract_request_config(headers, load_settings())


@pytest.fixture
def local_dns(monkeypatch):
    original = socket.getaddrinfo

    def resolve(host, port, *args, **kwargs):
        if host in (NAME, "other.example.test"):
            assert port is None, "logical host was resolved again for dialing"
            return [
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0)) for ip in ("127.0.0.2", PIN)
            ]
        return original(host, port, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    monkeypatch.setenv("SPLUNK_HOST_ALLOWLIST", "127.0.0.0/8")
    monkeypatch.setenv("SPLUNK_HOST", NAME)
    monkeypatch.setenv("SPLUNK_TOKEN", "operator")
    monkeypatch.setenv("SPLUNK_VERIFY_SSL", "true")


def headers(host=PIN, name=NAME):
    return {"X-Splunk-Host": host, "X-Splunk-Hostname": name, "X-Splunk-Token": "fixture"}


@pytest.mark.parametrize("build", [sdk_config, itsi_config])
@pytest.mark.parametrize(
    "changes",
    [
        {"X-Splunk-Host": "127.0.0.3"},
        {"X-Splunk-Host": NAME},
        {"X-Splunk-Hostname": PIN},
        {"X-Splunk-Hostname": ""},
        {"X-Splunk-Host": ""},
    ],
)
def test_bad_pair_is_refused(local_dns, build, changes):
    with pytest.raises(ValueError):
        build(headers() | changes)


@pytest.mark.parametrize("build", [sdk_config, itsi_config])
def test_pair_requires_own_credentials(local_dns, build):
    pair = headers()
    del pair["X-Splunk-Token"]
    with pytest.raises(ValueError):
        build(pair)


@pytest.mark.parametrize("build", [sdk_config, itsi_config])
def test_all_resolved_addresses_must_pass_policy(local_dns, build, monkeypatch):
    monkeypatch.setenv("SPLUNK_HOST_ALLOWLIST", "127.0.0.1/32")
    with pytest.raises(ValueError):
        build(headers())


def test_cache_partitions_authorities_for_same_address():
    cache = ClientConfigCacheKeyResolver()
    assert cache.resolve(headers(), None) != cache.resolve(headers(name="other.example.test"), None)


@pytest.fixture
def tls_endpoint(tmp_path, monkeypatch):
    cert, key = tmp_path / "cert.pem", tmp_path / "key.pem"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-nodes",
            "-newkey",
            "rsa:2048",
            "-days",
            "1",
            "-subj",
            f"/CN={NAME}",
            "-addext",
            f"subjectAltName=DNS:{NAME}",
            "-keyout",
            str(key),
            "-out",
            str(cert),
        ],
        check=True,
        capture_output=True,
    )
    observed = {"sni": [], "host": []}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            observed["host"].append(self.headers["Host"])
            self.send_response(200)
            self.end_headers()

    with ThreadingHTTPServer((PIN, 0), Handler) as server:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
        ctx.set_servername_callback(lambda sock, name, ctx: observed["sni"].append(name))
        server.socket = ctx.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        monkeypatch.setenv("SSL_CERT_FILE", str(cert))
        monkeypatch.setenv("NO_PROXY", "*")
        try:
            yield server.server_port, observed
        finally:
            server.shutdown()
            thread.join()


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["sdk", "itsi"])
@pytest.mark.parametrize("name", [NAME, "other.example.test"])
async def test_verified_tls_to_pinned_address(local_dns, tls_endpoint, mode, name):
    port, observed = tls_endpoint
    request_headers = headers(name=name) | {"X-Splunk-Port": str(port)}
    if mode == "sdk":
        cfg = sdk_config(request_headers)
        call = pinned_handler(
            pinned_host=cfg["host"],
            pinned_address=cfg[PINNED_ADDRESS_KEY],
            verify=cfg["verify"],
            timeout=3,
        )
        url = f"https://{cfg['host']}:{port}/"
        if name == NAME:
            assert call(url, {"headers": []})["status"] == 200
        else:
            with pytest.raises(ssl.SSLCertVerificationError):
                call(url, {"headers": []})
    else:
        async with ITSIClient(itsi_config(request_headers), timeout=3) as client:
            if name == NAME:
                assert (await client.request("GET", "/")).status_code == 200
            else:
                with pytest.raises(httpx.ConnectError, match="CERTIFICATE_VERIFY_FAILED"):
                    await client.request("GET", "/")
    assert observed["sni"] == [name]
    assert [value.split(":")[0] for value in observed["host"]] == ([name] if name == NAME else [])


class TargetTool(BaseTool):
    async def execute(self, ctx, **kwargs):
        return {}


@pytest.mark.asyncio
async def test_failed_pin_cannot_use_server_default(monkeypatch):
    cfg = extract_client_config_from_headers(headers())
    tool = TargetTool("test-target", "test-target")
    ctx = MagicMock()
    ctx.request_context.lifespan_context = {"is_connected": True, "service": object()}
    monkeypatch.setattr(tool, "_resolve_client_config_sync", lambda _: cfg)
    monkeypatch.setattr(tool, "get_client_config_from_context", AsyncMock(return_value=cfg))

    def fail(_config):
        raise ssl.SSLCertVerificationError("certificate mismatch")

    monkeypatch.setattr("mcp_server_for_splunk.client.splunk_client.get_splunk_service", fail)
    assert not tool.check_splunk_availability(ctx).available
    for explicit_config in (cfg, None):
        with pytest.raises(ssl.SSLCertVerificationError):
            await tool.get_splunk_service(ctx, explicit_config)


def test_pooled_connections_keep_tls_authorities_and_verify_settings_separate():
    manager = ClientConnectionManager()
    ctx = MagicMock()
    configs = [
        headers(),
        headers(name="other.example.test"),
        headers() | {"X-Splunk-Verify-SSL": "true"},
    ]
    identities = [
        manager.create_client_identity(ctx, extract_client_config_from_headers(h)).client_id
        for h in configs
    ]
    assert len(set(identities)) == len(configs)


@pytest.mark.asyncio
async def test_paired_request_revalidates_dns_when_reacquired(local_dns, monkeypatch):
    cfg = extract_client_config_from_headers(headers())
    manager = ClientConnectionManager()
    ctx = MagicMock()

    def connect(request):
        sdk = get_splunk_config(request)
        assert sdk[PINNED_ADDRESS_KEY] == PIN
        return MagicMock()

    monkeypatch.setattr("mcp_server_for_splunk.core.client_identity.get_splunk_service", connect)
    await manager.get_client_connection(ctx, cfg)
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: [])
    with pytest.raises(ConnectionError, match="not permitted"):
        await manager.get_client_connection(ctx, cfg)
