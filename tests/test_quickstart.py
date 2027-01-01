"""The README quickstart: stable token, files served by the bridge, `call` beside `serve`,
and (when Playwright is installed) the whole thing in a real browser."""

from __future__ import annotations

import asyncio
import http.server
import json
import os
import re
import socket
import subprocess
import sys
import threading
import urllib.error
import urllib.request

import pytest

from map_mcp import token as token_mod
from map_mcp.bridge import Bridge, BridgeError
from map_mcp.cli import main
from map_mcp.remote import RemoteBridge


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.delenv(token_mod.ENV_VAR, raising=False)
    monkeypatch.setattr(token_mod.Path, "home", lambda: tmp_path)
    return tmp_path


@pytest.fixture
def bridge():
    b = Bridge()
    b.serve_ws(port=0, token="secret")
    return b


def test_token_is_stable_until_replaced(home):
    first = token_mod.load_token()
    assert token_mod.load_token() == first
    assert token_mod.new_token() != first
    assert token_mod.load_token() != first


def test_token_precedence(home, monkeypatch):
    monkeypatch.setenv(token_mod.ENV_VAR, "from-env")
    assert token_mod.load_token() == "from-env"
    assert token_mod.load_token("explicit") == "explicit"
    assert not token_mod.token_path().exists()  # nothing saved when one is supplied


def test_bridge_serves_hook_and_demo_without_the_token(bridge):
    for path, expected in (("/map-mcp-hook.js", "mapMcp"), ("/demo", "maplibregl.Map")):
        with urllib.request.urlopen(f"http://127.0.0.1:{bridge.port}{path}", timeout=5) as r:
            body = r.read().decode()
        assert expected in body and "secret" not in body
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(f"http://127.0.0.1:{bridge.port}/../cli.py", timeout=5)
    assert e.value.code == 404


def test_second_process_reaches_the_same_map(bridge):
    bridge.attach_sender(lambda text: bridge._on_message(
        json.dumps({"id": json.loads(text)["id"], "ok": True, "result": {"zoom": 7}})))
    remote = RemoteBridge(bridge.port, "secret")
    try:
        assert remote.connected
        assert remote.call("get_viewport") == {"zoom": 7}
        bridge.detach()
        assert not remote.connected
        with pytest.raises(BridgeError, match="no map connected"):
            remote.call("get_viewport")
    finally:
        remote.close()


def test_second_process_with_wrong_token_is_refused(bridge):
    with pytest.raises(BridgeError, match="different token"):
        RemoteBridge(bridge.port, "wrong")


def test_call_explains_a_port_taken_by_something_else(home, capsys):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()

        def drop():
            conn, _ = s.accept()
            conn.close()
        threading.Thread(target=drop, daemon=True).start()
        assert main(["call", "get_viewport", "--ws-port", str(s.getsockname()[1])]) == 1
    assert "not by a map-mcp bridge" in capsys.readouterr().err


# --- a real browser, a real MCP client, and the CLI on one map ---------------------------------
# A page of the user's own, on its own origin, with the code `map-mcp snippet` prints.
PAGE = """<!doctype html><div id="map" style="width:800px;height:600px"></div>
<script src="https://unpkg.com/maplibre-gl@4/dist/maplibre-gl.js"></script>
<script>
const point = (name, c) => ({type: "Feature", properties: {name},
                             geometry: {type: "Point", coordinates: c}});
const map = new maplibregl.Map({container: "map", center: [0, 0], zoom: 5, style: {version: 8,
  sources: {p: {type: "geojson", data: {type: "FeatureCollection",
    features: [point("here", [0, 0]), point("far", [100, 40])]}}},
  layers: [{id: "p", type: "circle", source: "p", paint: {"circle-radius": 9}}]}});
</script>
%s"""


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _serve_page(html: str) -> str:
    """A stand-in for the user's dev server."""
    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(html.encode())

        def log_message(self, *args):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://localhost:{server.server_port}/"


def test_quickstart_in_a_real_browser():
    pytest.importorskip("playwright")
    from fastmcp import Client
    from fastmcp.client.transports import StdioTransport
    from playwright.async_api import async_playwright

    port = str(_free_port())
    env = {**os.environ, token_mod.ENV_VAR: "quickstart-token"}
    cli = [sys.executable, "-m", "map_mcp.cli"]

    async def call(op, params=None):
        """`map-mcp call` in its own process, as typed in a second terminal."""
        out = await asyncio.to_thread(
            subprocess.run, [*cli, "call", op, "--ws-port", port, "--params",
                             json.dumps(params or {})],
            env=env, capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stderr + out.stdout
        return json.loads(out.stdout)

    def agent():
        """The server as an MCP client starts it: over stdio, its output unseen."""
        return Client(StdioTransport(cli[0], [*cli[1:], "serve", "--ws-port", port], env=env,
                                     keep_alive=False))

    async def connected(client):
        for _ in range(100):
            result = (await client.call_tool("get_viewport")).data
            if "error" not in result:
                return result
            await asyncio.sleep(0.2)
        raise AssertionError(result)

    async def run():
        snippet = subprocess.run([*cli, "snippet", "--ws-port", port], env=env,
                                 capture_output=True, text=True, check=True).stdout
        code = re.search(r"<script src=.*</script>", snippet, re.S).group(0)
        demo = re.search(r"http\S+/demo#\S+", snippet).group(0)

        site = _serve_page(PAGE % code)
        async with async_playwright() as p:
            browser = await p.chromium.launch(channel=os.environ.get("MAP_MCP_TEST_BROWSER"))
            page = await browser.new_page()
            async with agent() as client:
                await page.goto(site)
                assert round((await connected(client))["zoom"]) == 5

                # the agent moves the map; the terminal sees the same map, already redrawn
                await client.call_tool("set_view", {"center": [100, 40], "zoom": 6})
                found = (await client.call_tool("query_rendered_features")).data["features"]
                assert [f["properties"]["name"] for f in found] == ["far"]
                assert [round(x) for x in (await call("get_viewport"))["center"]] == [100, 40]

            # the client restarted the server: the open page comes back by itself
            async with agent() as client:
                assert round((await connected(client))["zoom"]) == 6
                await page.close()

                page = await browser.new_page()
                await page.goto(demo)
                await connected(client)
                await page.wait_for_function("map.loaded()", timeout=30000)
                clicked = await call("click_at", {"point": [12.5, 41.9]})
                assert any("Rome" in t for t in clicked["popup"]), clicked
                shot = (await client.call_tool("screenshot")).data
                assert shot["image"].startswith("data:image/png"), shot
            await browser.close()

    asyncio.run(run())
