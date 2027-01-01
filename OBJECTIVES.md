# Objectives: map-mcp

**For:** Let an AI agent see and drive the live map a person is already looking at.

**Who uses it:** Developers with a MapLibre GL map who want an agent to use it.

**Won't do:** Making maps from scratch, or GIS analysis.

**Met when:** From a clean install, the README quickstart works end to end in a real browser.

| Date | Version | Result | Time |
|---|---|---|---|
| 2027-01-01 | 0.1.0 (PyPI) | Fail: no hook script in the package; `call` can't run beside `serve`; new token every run | - |
| 2027-01-01 | 0.2.0 (PyPI) | Pass: own page and demo, MCP client and CLI, server restart | about 1 minute, scripted; not yet timed with a person |

The check is `tests/test_quickstart.py::test_quickstart_in_a_real_browser`, run against an installed
wheel. Review by 2027-03-31.

## What else exists (checked 2027-01-01, from search results)

- Mapbox has a WebMCP plugin for Mapbox GL JS: tools live in the page, with no server. WebMCP is a
  Chrome origin trial and few agents read it yet.
- cesium-mcp uses the same bridge design for Cesium globes.
- maplibre-mcp checks and renders MapLibre styles; it doesn't drive a page someone has open.

The gap is MapLibre with any MCP client, today. If WebMCP becomes widely supported, offering the same
operations through it would remove the bridge and the token.

## Next steps, in order

1. Follow the README by hand from PyPI, on Windows PowerShell too, and time it.
2. Let two MCP clients share one map: a second `serve` should relay as `call` does.
3. When the newest tab closes, fall back to another connected tab.
4. Return screenshots as MCP images rather than base64 text, which agents can't see.
5. Test against MapLibre GL 5.
6. Optional Origin allowlist for the bridge.
7. Try registering the same operations through WebMCP.
