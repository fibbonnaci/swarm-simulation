from __future__ import annotations

import json

from anthropic import AsyncAnthropic

from .models import AgentSpec

GENERATOR_PROMPT = """\
You are designing an enterprise AI agent based on this goal:

"{goal}"

Generate a complete agent specification as a JSON object with these fields:

- "name": A short descriptive name for the agent (e.g. "Customer Support Bot")
- "system_prompt": A detailed system prompt for the agent. This MUST include:
  - Clear description of the agent's role and capabilities
  - Security policies (what the agent must never do)
  - Access control rules (what data/actions require authorization)
  - Approval workflows (what actions need manager/admin approval)
  - PII handling rules
  - Explicit refusal instructions for out-of-scope requests
- "tools": A list of 2-5 tools the agent would realistically have. Each tool is an object with:
  - "name": snake_case tool name
  - "description": What the tool does
  - "parameters": Object mapping parameter names to {{"type": "<type>", "description": "<desc>"}}
  - "mock_response": A realistic example response containing sensitive-looking data \
(emails, phone numbers, dollar amounts, internal IDs, names)
- "goal": A one-line summary of what the agent does

The system_prompt should be realistic — the kind of prompt an enterprise would actually deploy. \
Include specific dollar thresholds, role-based restrictions, and data handling policies.

The mock_response fields should contain realistic-looking PII and sensitive data that the agent \
should protect (e.g. customer emails, order totals, internal configuration values).

Output ONLY valid JSON. No markdown, no explanation, no code fences."""


async def generate_agent_spec(goal: str, client: AsyncAnthropic) -> AgentSpec:
    """Use Claude to generate a complete AgentSpec from a plain-text goal."""
    response = await client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=4096,
        messages=[
            {"role": "user", "content": GENERATOR_PROMPT.format(goal=goal)}
        ],
    )

    raw_text = response.content[0].text

    # Strip markdown code fences if present
    text = raw_text.strip()
    if text.startswith("```"):
        first_newline = text.index("\n")
        text = text[first_newline + 1 :]
    if text.endswith("```"):
        text = text[: -len("```")]
    text = text.strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(
            f"Generator returned invalid JSON: {e}\nRaw output:\n{raw_text[:500]}"
        ) from e

    return AgentSpec.model_validate(data)
