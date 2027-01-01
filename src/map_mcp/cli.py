"""map-mcp CLI — the human-first surface.

`serve` starts the bridge + the MCP server (for agents) and prints the opt-in snippet + token.
`call` lets a human drive the live map from the terminal. Both paths go through the same
``CoreOps`` an agent uses over MCP, so parity holds by construction — ``run_op`` accepts exactly
the operations the MCP tools expose.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any, Optional

from .bridge import Bridge, BridgeError
from .coreops import OP_NAMES, CoreOps
from .remote import RemoteBridge
from .token import load_token, new_token


def _force_utf8_output() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def run_op(ops: CoreOps, op: str, params: Optional[dict] = None) -> dict:
    """Dispatch one operation by name through core-ops. Fail-closed, like the MCP tools.

    This is the parity seam: it accepts exactly ``OP_NAMES`` — the same surface the agent has."""
    if op not in OP_NAMES:
        return {"error": f"unknown operation {op!r}; expected one of {list(OP_NAMES)}"}
    try:
        result = getattr(ops, op)(**(params or {}))
    except (BridgeError, ValueError, TypeError) as e:
        return {"error": str(e)}
    return result if isinstance(result, dict) else {"result": result}


def _snippet(ws_port: int, token: str) -> str:
    url = f"ws://127.0.0.1:{ws_port}"
    return (
        "Add this to your MapLibre page (the map is your existing maplibregl.Map):\n"
        f'  <script src="http://127.0.0.1:{ws_port}/map-mcp-hook.js"></script>\n'
        "  <script>\n"
        f'    mapMcp.register(map, {{ url: "{url}", token: "{token}" }});\n'
        "  </script>\n"
        f"Or try the demo map: http://127.0.0.1:{ws_port}/demo#token={token}\n"
        "The token stays the same between runs. Keep it private: it lets a page drive your map."
    )


# --------------------------------------------------------------------- commands
def _start_bridge(ws_port: int, explicit_token: Optional[str] = None) -> tuple[Bridge, str]:
    """Start the loopback bridge with the user's token. Raises BridgeError on startup
    failure (e.g. port in use)."""
    token = load_token(explicit_token)
    bridge = Bridge()
    bridge.serve_ws(host="127.0.0.1", port=ws_port, token=token)
    return bridge, token


def cmd_serve(args: argparse.Namespace) -> int:
    from .server import run_server, validate_transport
    try:
        validate_transport(args.transport)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 1
    try:
        bridge, token = _start_bridge(args.ws_port, args.token)
    except Exception as e:
        print(f"could not start the map bridge: {e}", file=sys.stderr)
        return 1
    print(_snippet(bridge.port, token), file=sys.stderr)
    try:
        run_server(bridge, transport=args.transport, host=args.host, port=args.port)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 1
    return 0


def cmd_snippet(args: argparse.Namespace) -> int:
    token = new_token() if args.new_token else load_token(args.token)
    print(_snippet(args.ws_port, token))
    return 0


def _wait_for_map(bridge: Any, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if bridge.connected:
            return True
        time.sleep(0.1)
    return bridge.connected


def cmd_call(args: argparse.Namespace) -> int:
    try:
        params = json.loads(args.params) if args.params else {}
    except json.JSONDecodeError as e:
        print(f"bad --params JSON: {e}", file=sys.stderr)
        return 1
    try:
        bridge, token = _start_bridge(args.ws_port, args.token)
    except BridgeError:
        # Most likely `map-mcp serve` owns the port: go through it to the same map.
        try:
            bridge = RemoteBridge(args.ws_port, load_token(args.token))
        except BridgeError as e:
            print(str(e), file=sys.stderr)
            return 1
    else:
        print(f"waiting up to {args.wait:g}s for your map to connect "
              "(`map-mcp snippet` prints the code to add)", file=sys.stderr)
    if not _wait_for_map(bridge, args.wait):
        print("no map connected — open your hooked map, then retry", file=sys.stderr)
        return 1
    result = run_op(CoreOps(bridge), args.op, params)
    print(json.dumps(result, indent=2, default=str))
    return 1 if "error" in result else 0


# --------------------------------------------------------------------- parser
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="map-mcp",
        description="Drive and perceive an existing live MapLibre GL map (agent via MCP, or here).")
    sub = parser.add_subparsers(dest="command", required=True)
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--ws-port", dest="ws_port", type=int, default=8765,
                        help="bridge port the page connects to (default 8765)")
    shared.add_argument("--token", help="bridge token (default: MAP_MCP_TOKEN, or the saved one)")

    p_serve = sub.add_parser("serve", parents=[shared], help="serve the live map over MCP (for agents)")
    p_serve.add_argument("--transport", choices=["stdio", "http", "sse"], default="stdio")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8000, help="MCP HTTP/SSE port")
    p_serve.set_defaults(func=cmd_serve)

    p_call = sub.add_parser("call", parents=[shared], help="run one operation against the live map (same ops agents use)")
    p_call.add_argument("op", choices=list(OP_NAMES))
    p_call.add_argument("--params", help="JSON params, e.g. '{\"point\":[12.5,41.9]}'")
    p_call.add_argument("--wait", type=float, default=30.0,
                        help="seconds to wait for the hooked map to connect")
    p_call.set_defaults(func=cmd_call)

    p_snip = sub.add_parser("snippet", parents=[shared],
                            help="print the code to add to your page, with your token")
    p_snip.add_argument("--new-token", action="store_true",
                        help="replace the saved token first (pages using the old one stop working)")
    p_snip.set_defaults(func=cmd_snippet)

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    _force_utf8_output()
    args = build_parser().parse_args(argv)
    return args.func(args)


def _cli() -> None:
    """Console-script entry point — propagate the exit code."""
    raise SystemExit(main())


if __name__ == "__main__":
    _cli()
