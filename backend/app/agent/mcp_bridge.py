"""Real MCP Streamable HTTP client bridge for the Genie agent runtime.

Connects to `/mcp` using the official Python MCP client SDK (`streamable_http_client`
+ `ClientSession`) authenticated with the user's Bearer JWT token, discovers tools
dynamically, converts JSON Schemas to `google.genai.types.FunctionDeclaration`, and
executes `call_tool` requests.
"""

from contextlib import asynccontextmanager
import json
from typing import Any, AsyncIterator

from google.genai import types
import httpx2
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client


def _convert_json_schema_to_gemini(schema: dict[str, Any]) -> dict[str, Any]:
    """Convert an MCP JSON Schema dict into a Gemini-compatible OpenAPI schema dict."""
    if not isinstance(schema, dict):
        return {"type": "STRING"}

    result: dict[str, Any] = {}
    if "description" in schema and schema["description"]:
        result["description"] = str(schema["description"])

    # Handle nullable `anyOf: [{"type": "..."}, {"type": "null"}]` from Pydantic v2
    if "anyOf" in schema and isinstance(schema["anyOf"], list):
        non_null = [s for s in schema["anyOf"] if isinstance(s, dict) and s.get("type") != "null"]
        has_null = any(isinstance(s, dict) and s.get("type") == "null" for s in schema["anyOf"])
        if non_null:
            converted = _convert_json_schema_to_gemini(non_null[0])
            if has_null:
                converted["nullable"] = True
            if "description" in result and "description" not in converted:
                converted["description"] = result["description"]
            return converted

    raw_type = schema.get("type", "string")
    if isinstance(raw_type, list):
        non_null_types = [t for t in raw_type if t != "null"]
        if "null" in raw_type:
            result["nullable"] = True
        raw_type = non_null_types[0] if non_null_types else "string"

    type_map = {
        "string": "STRING",
        "integer": "INTEGER",
        "number": "NUMBER",
        "boolean": "BOOLEAN",
        "array": "ARRAY",
        "object": "OBJECT",
    }
    gemini_type = type_map.get(str(raw_type).lower(), "STRING")
    result["type"] = gemini_type

    if "enum" in schema and isinstance(schema["enum"], list):
        result["enum"] = [str(v) for v in schema["enum"]]

    if gemini_type == "OBJECT":
        props = schema.get("properties") or {}
        if isinstance(props, dict) and props:
            result["properties"] = {
                k: _convert_json_schema_to_gemini(v) for k, v in props.items()
            }
        req = schema.get("required")
        if isinstance(req, list) and req:
            result["required"] = [str(r) for r in req]

    if gemini_type == "ARRAY":
        items = schema.get("items")
        result["items"] = (
            _convert_json_schema_to_gemini(items)
            if isinstance(items, dict)
            else {"type": "STRING"}
        )

    return result


def mcp_tools_to_gemini_declarations(mcp_tools: list[Any]) -> list[types.FunctionDeclaration]:
    """Convert discovered MCP Tool objects into Gemini FunctionDeclarations."""
    declarations: list[types.FunctionDeclaration] = []
    for tool in mcp_tools:
        raw_schema = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None) or {}
        gemini_schema = _convert_json_schema_to_gemini(raw_schema)
        declarations.append(
            types.FunctionDeclaration(
                name=tool.name,
                description=tool.description or "",
                parameters_json_schema=gemini_schema,
            )
        )
    return declarations


@asynccontextmanager
async def open_mcp_session(
    bearer_token: str,
    *,
    mcp_asgi_app: Any | None = None,
    mcp_url: str = "http://twiggy-mcp.local/mcp",
) -> AsyncIterator[ClientSession]:
    """Open an authenticated MCP ClientSession over Streamable HTTP.

    Uses `httpx2.ASGITransport` when `mcp_asgi_app` is supplied (in-process real
    `/mcp` Streamable HTTP transport without extra TCP sockets), or real HTTP if
    `mcp_asgi_app` is None.
    """
    headers = {"Authorization": f"Bearer {bearer_token}"}
    client_kwargs: dict[str, Any] = {
        "headers": headers,
        "timeout": 15.0,
        "trust_env": False,
    }
    if mcp_asgi_app is not None:
        client_kwargs["transport"] = httpx2.ASGITransport(app=mcp_asgi_app)

    async with httpx2.AsyncClient(**client_kwargs) as http_client:
        async with streamable_http_client(mcp_url, http_client=http_client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session


def parse_mcp_tool_result(result: Any) -> dict[str, Any]:
    """Extract the JSON payload returned by an MCP tool call."""
    if getattr(result, "structured_content", None):
        sc = result.structured_content
        if isinstance(sc, dict):
            return sc
    content = getattr(result, "content", None) or []
    if content:
        text = getattr(content[0], "text", "")
        if text:
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                return {"ok": not bool(getattr(result, "is_error", False)), "raw_text": text}
    return {"ok": not bool(getattr(result, "is_error", False))}
