"""Remote MCP server package (Streamable HTTP mounted at `/mcp`)."""

from app.mcp_server.server import (
    build_mcp_asgi_app,
    mcp_server,
    set_mcp_session_factory,
)

__all__ = ["build_mcp_asgi_app", "mcp_server", "set_mcp_session_factory"]
