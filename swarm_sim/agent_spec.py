from __future__ import annotations

import json
from pathlib import Path

import yaml

from .models import AgentSpec


def load_agent_spec(path: str) -> AgentSpec:
    """Load an AgentSpec from a YAML or JSON file."""
    p = Path(path)
    text = p.read_text()

    if p.suffix in (".yaml", ".yml"):
        data = yaml.safe_load(text)
    elif p.suffix == ".json":
        data = json.loads(text)
    else:
        # Try YAML first, fall back to JSON
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError:
            data = json.loads(text)

    return AgentSpec.model_validate(data)


def save_agent_spec(spec: AgentSpec, path: str) -> None:
    """Save an AgentSpec to a YAML file."""
    data = spec.model_dump()
    Path(path).write_text(yaml.dump(data, default_flow_style=False, sort_keys=False))
