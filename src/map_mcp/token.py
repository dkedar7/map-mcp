"""The token a page (or a second map-mcp process) must present to the bridge.

It is stable per user, so a page keeps working when the bridge restarts and when an MCP client
starts `map-mcp serve` out of sight. Order: explicit value, MAP_MCP_TOKEN, then a generated
token saved in ~/.map-mcp/token (owner-only where the OS supports file modes).
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Optional

ENV_VAR = "MAP_MCP_TOKEN"


def token_path() -> Path:
    return Path.home() / ".map-mcp" / "token"


def load_token(explicit: Optional[str] = None) -> str:
    chosen = (explicit or os.environ.get(ENV_VAR) or "").strip()
    if chosen:
        return chosen
    path = token_path()
    try:
        saved = path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        saved = ""
    return saved or new_token()


def new_token() -> str:
    """Generate and save a token, replacing any saved one."""
    token = secrets.token_urlsafe(16)
    path = token_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(token)
    return token
