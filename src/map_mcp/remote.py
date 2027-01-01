"""Use the bridge of a map-mcp process that is already running.

Only one process can own the WebSocket port. When `map-mcp serve` has it, `map-mcp call`
connects as a client, presents the same token, and the server relays each request to the map.
"""

from __future__ import annotations

from typing import Any, Optional

from .bridge import MAX_FRAME, BridgeError
from .protocol import decode, encode, make_request


class RemoteBridge:
    """Same ``call``/``connected`` surface as ``Bridge``, over another process's bridge."""

    def __init__(self, port: int, token: str) -> None:
        from websockets.sync.client import connect

        try:
            self._connection = connect(f"ws://127.0.0.1:{port}", proxy=None, open_timeout=5,
                                       max_size=MAX_FRAME)
            self._ws = self._connection.__enter__()  # held open until close()
            self._ws.send(encode({"type": "hello", "role": "client", "token": token}))
        except Exception as e:
            raise BridgeError(
                f"port {port} is in use, but not by a map-mcp bridge ({e}); "
                "choose another with --ws-port") from e
        self.port = port
        self.connected  # fail now, not on the first operation, if the token is refused

    @property
    def connected(self) -> bool:
        return bool(self.call("bridge_status").get("connected"))

    def call(self, method: str, params: Optional[dict] = None, *, timeout: float = 10.0) -> Any:
        req = make_request(method, params)
        try:
            self._ws.send(encode(req))
            # the server applies `timeout` to the map itself, so allow a little longer here
            reply = decode(self._ws.recv(timeout=timeout + 2))
        except Exception as e:
            received = getattr(e, "rcvd", None)
            if received is not None and received.code == 4001:
                raise BridgeError(
                    "the running map-mcp uses a different token; pass the same --token "
                    "or MAP_MCP_TOKEN") from e
            raise BridgeError(f"lost the running map-mcp bridge: {e!r}") from e
        if not reply.get("ok"):
            raise BridgeError(reply.get("error") or "unknown error")
        return reply.get("result")

    def close(self) -> None:
        self._connection.__exit__(None, None, None)
