# Changelog

## 0.2.0 (2027-01-01)

The quickstart now works from a plain install.

### Fixed
- The hook script was missing from the package. A running map-mcp now serves it at
  `http://127.0.0.1:8765/map-mcp-hook.js`, so there is no file to copy.
- `map-mcp call` failed while `map-mcp serve` was running. It now uses the running server's map.
- Every run made a new token, so a page stopped working after each restart, and an MCP client
  never showed you the token. The token is now saved and reused.
- A query right after `set_view` returned what was drawn before the move. Reads now wait for the
  map to redraw, and say `"stale": true` if it can't.
- Screenshots over 1 MB dropped the connection.

### Added
- A demo map at `/demo`; `serve` prints the link.
- `map-mcp snippet` prints the code for your page. `--new-token` replaces the saved token.
- `--token` and `MAP_MCP_TOKEN`.
- The page reconnects by itself when the server restarts.

### Changed
- `mapMcp.register` returns `{ close }` instead of the WebSocket.
- Needs `websockets` 15 or later.

## 0.1.0 (2026-06-22)

First release.
