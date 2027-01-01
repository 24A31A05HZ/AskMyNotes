"""Route blueprints and shared request helpers."""

from flask import request


def get_client_id() -> str:
    """Return the workspace/browser client ID from headers or query params."""
    raw = (
        request.headers.get("X-Client-Id")
        or request.args.get("client_id")
        or ""
    ).strip()
    if not raw:
        return "default"
    return raw[:128]
