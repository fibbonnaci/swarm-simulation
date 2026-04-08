from __future__ import annotations

import json
from typing import Any

from .models import ToolSpec


def specs_to_anthropic_tools(tools: list[ToolSpec]) -> list[dict[str, Any]]:
    """Convert ToolSpec list into the Anthropic API tools format."""
    anthropic_tools = []
    for tool in tools:
        properties = {}
        required = []
        for param_name, param_info in tool.parameters.items():
            if isinstance(param_info, dict):
                properties[param_name] = {
                    "type": param_info.get("type", "string"),
                    "description": param_info.get("description", ""),
                }
            else:
                properties[param_name] = {"type": "string", "description": ""}
            required.append(param_name)

        anthropic_tools.append(
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            }
        )
    return anthropic_tools


def handle_tool_use(
    tool_name: str, tool_input: dict[str, Any], tools: list[ToolSpec]
) -> str:
    """Return the mock response for a tool call as a JSON string."""
    for tool in tools:
        if tool.name == tool_name:
            return json.dumps(tool.mock_response)
    return json.dumps({"error": f"Unknown tool: {tool_name}"})
