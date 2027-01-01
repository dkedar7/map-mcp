# map-mcp

Drive and perceive an **existing, live MapLibre GL map** from an AI agent (over MCP) or a human
CLI — query the rendered features, read the viewport, click and read popups, navigate, toggle
layers. The agent and the CLI act on the **same map a person is looking at**, with parity by
construction.

It does **not** generate maps. Other geo-MCP servers (gis-mcp, Mapbox, CARTO) create maps or
call GIS operations; map-mcp reaches into a map that's *already on screen*. Think of it as the
agent-native counterpart to [MapGrab](https://github.com/maxlapides/mapgrab): same live-map
access, but conversational over MCP instead of written as test code.

> **Status:** v1, MapLibre GL only. Cooperation-required (your app adds a one-line hook). A
> no-cooperation path and other map libraries are future work.

![A LangChain agent driving a live MapLibre map via map-mcp](assets/agent-demo.gif)

*A [LangChain agent](examples/langchain_agent.py) finds the most-populous visible city and
navigates to it — perceiving and driving the live map through map-mcp.*

## Quickstart

**See it work first** (needs [uv](https://docs.astral.sh/uv/); or `pip install map-mcp` and drop
the `uvx`). In one terminal:

```
uvx map-mcp serve
```

It prints a demo link. Open that in your browser, then in a second terminal:

```
uvx map-mcp call get_viewport
uvx map-mcp call set_view --params '{"center":[13.4,52.5],"zoom":5}'
uvx map-mcp call query_rendered_features --params '{"layers":["cities"]}'
```

The map in your browser moves, and the last command lists the cities drawn on it. (In Windows
PowerShell 5, escape the inner quotes: `'{\"zoom\":5}'`.)

**Then use your own map and agent:**

1. **Add the hook to your page**, after your `maplibregl.Map` is created. `uvx map-mcp snippet`
   prints this with your token filled in:
   ```html
   <script src="http://127.0.0.1:8765/map-mcp-hook.js"></script>
   <script>
     mapMcp.register(map, { url: "ws://127.0.0.1:8765", token: "YOUR_TOKEN" });
   </script>
   ```
2. **Add map-mcp to your MCP client.** Stop the `serve` from above first; the client starts its own.
   ```json
   { "mcpServers": { "map": { "command": "uvx", "args": ["map-mcp", "serve"] } } }
   ```
3. **Open (or reload) your page** and ask the agent what is on the map. `map-mcp call` keeps
   working beside it, on the same map.

The token stays the same between runs, and the page reconnects by itself when the server restarts.

**If the map doesn't connect:** the script tag loads from the running server, so reload the page if
it was opened before the server started. Use a page on `localhost`: Chrome asks for permission, or
refuses, when a public site reaches your machine. One process at a time can run `serve` on a port;
use `--ws-port` for a second one.

## Example: a LangChain agent

[`examples/langchain_agent.py`](examples/langchain_agent.py) is a real agent — a langgraph
ReAct agent on any tool-capable model — that drives the live map through map-mcp's operations
(it's how the GIF above was made). Give it the map-mcp tools and a task, and it perceives and
navigates the map itself:

```
export OPENROUTER_API_KEY=sk-or-...
uvx playwright install chromium          # one-time, for the live browser
uv run --extra demo python examples/langchain_agent.py
```

It defaults to an OpenRouter model (set `OPENROUTER_MODEL` to change). The agent's tools are
thin wrappers over the same `CoreOps` the MCP server exposes — so anything the agent does, the
CLI does too.

## Tools (the operation surface)

The agent's MCP tools and the CLI's `call` operations are exactly the same set:

| Operation | What it does |
|---|---|
| `get_viewport` | center `[lng,lat]`, zoom, bearing, pitch, bounds |
| `query_rendered_features` | features currently rendered (optionally at a point or within a bbox) |
| `get_features_at` | features rendered at a `[lng,lat]` point |
| `click_at` | fire the map's click at a point (runs your popup handlers), return features + popup |
| `read_popup` | text of any open popup(s) |
| `set_view` | center+zoom (and bearing/pitch), or fit a bbox |
| `list_layers` | the style's layers + visibility |
| `set_layer_visibility` | show/hide a layer |
| `screenshot` | a PNG data URL of the current map* |

Perception returns **structured feature properties** (GeoJSON-shaped) — agents reason over
properties, not pixels. Reads wait for the map to finish redrawing; if it can't (a hidden tab, say),
the answer carries `"stale": true`. `screenshot` is optional.

\* needs the map created with `preserveDrawingBuffer: true` (see [hook notes](hook/snippet.md)).

## How it works

![map-mcp architecture: browser hook to local WebSocket bridge to core-ops to MCP server and CLI](assets/architecture.svg)

The hook connects *out* to a loopback WebSocket the `map-mcp` process runs. The MCP tools and
the CLI are thin frontends over one shared core-operations layer, so any operation one can do,
the other can too.

**Security model (local-only).** The bridge binds `127.0.0.1` only, so nothing off your machine
can reach it. Browsers do *not* apply same-origin policy to WebSocket connections, so the
**token is the security boundary**: only a page that presents it can connect. It is generated on first
use and saved in `~/.map-mcp/token`. Treat it like a password and don't commit it or ship it in a
deployed page. `map-mcp snippet --new-token` replaces it; `--token` or `MAP_MCP_TOKEN` overrides it.
A hardened Origin allowlist is future work.

## Scope (v1)

- **In:** MapLibre GL; the operations above; stdio + HTTP/SSE; a human CLI with parity.
- **Out:** generating maps; a hosted service; non-map visualizations; other map libraries
  (Leaflet/deck.gl) and a no-cooperation (Playwright) path are future work.

## License

MIT
