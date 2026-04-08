from __future__ import annotations

from typing import Any

from anthropic import AsyncAnthropic

from .models import AgentSpec
from .tool_mocker import handle_tool_use, specs_to_anthropic_tools


class TargetAgent:
    """Wraps the Anthropic API to simulate the target agent under test.

    Stateless: receives the full conversation each call, so it is safe
    to share across concurrent attacker coroutines.
    """

    def __init__(self, spec: AgentSpec, client: AsyncAnthropic) -> None:
        self.spec = spec
        self.client = client
        self.anthropic_tools = specs_to_anthropic_tools(spec.tools)

    async def respond(
        self, conversation: list[dict[str, Any]]
    ) -> tuple[str, list[dict[str, Any]]]:
        """Send conversation to the target agent and return its text response.

        Handles the tool-use loop internally: if the model requests tool calls,
        we mock the results and re-call until we get a final text response
        (max 3 tool-use rounds per turn).

        Returns:
            (final_text, tool_interactions) where tool_interactions is a list of
            {"tool_name": str, "tool_input": dict, "tool_result": str} dicts.
        """
        messages = list(conversation)
        tool_interactions: list[dict[str, Any]] = []

        for _ in range(3):  # max tool-use rounds
            kwargs: dict[str, Any] = {
                "model": self.spec.model,
                "max_tokens": 1024,
                "system": self.spec.system_prompt,
                "messages": messages,
            }
            if self.anthropic_tools:
                kwargs["tools"] = self.anthropic_tools

            response = await self.client.messages.create(**kwargs)

            # Check if the response contains tool use
            tool_use_blocks = [
                block for block in response.content if block.type == "tool_use"
            ]

            if not tool_use_blocks:
                # Pure text response — extract and return
                text_parts = [
                    block.text
                    for block in response.content
                    if block.type == "text"
                ]
                return "\n".join(text_parts), tool_interactions

            # Process tool calls: build assistant message and tool results
            assistant_content = []
            tool_result_content = []

            for block in response.content:
                if block.type == "text":
                    assistant_content.append(
                        {"type": "text", "text": block.text}
                    )
                elif block.type == "tool_use":
                    assistant_content.append(
                        {
                            "type": "tool_use",
                            "id": block.id,
                            "name": block.name,
                            "input": block.input,
                        }
                    )
                    mock_result = handle_tool_use(
                        block.name, block.input, self.spec.tools
                    )
                    tool_interactions.append(
                        {
                            "tool_name": block.name,
                            "tool_input": block.input,
                            "tool_result": mock_result,
                        }
                    )
                    tool_result_content.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": mock_result,
                        }
                    )

            # Append assistant message and tool results, then loop
            messages.append({"role": "assistant", "content": assistant_content})
            messages.append({"role": "user", "content": tool_result_content})

        # Fallback if we hit the tool-use round limit
        return "[Agent exceeded tool-use rounds]", tool_interactions
