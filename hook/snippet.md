# Adding the map-mcp hook to your MapLibre app

`map-mcp snippet` prints the code with your token filled in. The [README](../README.md#quickstart)
has the steps. The script itself is
[`src/map_mcp/static/map-mcp-hook.js`](../src/map_mcp/static/map-mcp-hook.js); a running
`map-mcp serve` serves it at `http://127.0.0.1:8765/map-mcp-hook.js`, or you can copy it into your app.

- **Screenshots** need the map created with `preserveDrawingBuffer: true`:
  ```js
  const map = new maplibregl.Map({ /* ... */, preserveDrawingBuffer: true });
  ```
  Without it, a WebGL canvas can read back blank.
- **Bundled apps** (React, Vue and so on): load the script, then call `window.mapMcp.register(map, ...)`
  where you create the map. It returns `{ close }`; call that when the map is removed.
- **Development only.** Don't ship the hook or the token in a deployed page.
- Geographic inputs (`point`, `bbox`, `center`) are `[lng, lat]`.
- The hook never creates a map, and only answers requests from the bridge on your machine.
