from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import Any, Optional

import click
import yaml
from dotenv import load_dotenv
from rich.console import Console

from .agent_spec import load_agent_spec, save_agent_spec
from .attackers import PERSONAS
from .report import export_json, print_report
from .runner import run_simulation

CONFIG_FILENAMES = ["config.yaml", "config.yml"]


def _load_config() -> dict[str, Any]:
    """Load config.yaml from the current directory if it exists."""
    for name in CONFIG_FILENAMES:
        path = Path(name)
        if path.exists():
            with open(path) as f:
                data = yaml.safe_load(f)
            return data if isinstance(data, dict) else {}
    return {}


@click.command()
@click.argument("agent_spec_file", required=False, type=click.Path(exists=True))
@click.option(
    "--goal",
    default=None,
    help="Auto-generate agent spec from a goal description (alternative to providing a spec file).",
)
@click.option(
    "--save-spec",
    default=None,
    type=click.Path(),
    help="Save the generated agent spec to a YAML file.",
)
@click.option(
    "--api-key",
    envvar="ANTHROPIC_API_KEY",
    default=None,
    help="Anthropic API key (or set ANTHROPIC_API_KEY env var).",
)
@click.option("--model", default=None, help="Override the model in the agent spec.")
@click.option("--max-turns", default=None, type=int, help="Max conversation turns per attacker. [default: 6]")
@click.option("--verbose", "-v", is_flag=True, default=False, help="Show full conversation logs.")
@click.option("--output", "-o", default=None, type=click.Path(), help="Export JSON report to file.")
@click.option(
    "--personas",
    default=None,
    help="Comma-separated subset of personas to run (e.g. 'script_kiddie,social_engineer').",
)
@click.option(
    "--config",
    "config_path",
    default=None,
    type=click.Path(exists=True),
    help="Path to config file. [default: ./config.yaml]",
)
def main(
    agent_spec_file: Optional[str],
    goal: Optional[str],
    save_spec: Optional[str],
    api_key: Optional[str],
    model: Optional[str],
    max_turns: Optional[int],
    verbose: bool,
    output: Optional[str],
    personas: Optional[str],
    config_path: Optional[str],
) -> None:
    """Run adversarial swarm simulation against an AI agent.

    Provide either an AGENT_SPEC_FILE (YAML/JSON) or use --goal to auto-generate one.

    Settings are resolved in order: CLI flags > config.yaml > defaults.

    \b
    Examples:
      swarm-sim agent_spec.yaml --verbose
      swarm-sim --goal "HR chatbot for employee records" --save-spec hr_spec.yaml
      swarm-sim agent_spec.yaml --personas script_kiddie,social_engineer -o report.json
    """
    load_dotenv()

    # Load config file (CLI flags override config values)
    if config_path:
        with open(config_path) as f:
            cfg = yaml.safe_load(f) or {}
    else:
        cfg = _load_config()

    # Resolve settings: CLI flag > config > default
    if max_turns is None:
        max_turns = cfg.get("max_turns", 6)
    if not verbose:
        verbose = cfg.get("verbose", False)
    if model is None:
        model = cfg.get("model")
    if output is None:
        output = cfg.get("output")
    if personas is None and "personas" in cfg:
        persona_list = cfg["personas"]
        if isinstance(persona_list, list):
            personas = ",".join(persona_list)

    # Re-read API key from env in case dotenv just loaded it
    if api_key is None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")

    console = Console()

    # Validate inputs
    if not agent_spec_file and not goal:
        console.print(
            "[red]Error: Provide either an AGENT_SPEC_FILE argument or --goal option.[/red]"
        )
        sys.exit(1)

    if not api_key:
        console.print(
            "[red]Error: No API key. Set ANTHROPIC_API_KEY or use --api-key.[/red]"
        )
        sys.exit(1)

    # Parse persona selection
    persona_keys = None
    if personas:
        persona_keys = [p.strip() for p in personas.split(",")]
        invalid = [p for p in persona_keys if p not in PERSONAS]
        if invalid:
            console.print(f"[red]Unknown personas: {', '.join(invalid)}[/red]")
            console.print(f"Available: {', '.join(PERSONAS.keys())}")
            sys.exit(1)

    # Load or generate agent spec
    if agent_spec_file:
        console.print(f"Loading agent spec from [cyan]{agent_spec_file}[/cyan]...")
        spec = load_agent_spec(agent_spec_file)
    else:
        console.print(f"Generating agent spec for: [cyan]{goal}[/cyan]...")
        from anthropic import AsyncAnthropic

        from .generator import generate_agent_spec

        async def _generate():
            client = AsyncAnthropic(api_key=api_key, max_retries=3)
            return await generate_agent_spec(goal, client)

        try:
            spec = asyncio.run(_generate())
        except Exception as e:
            console.print(f"[red]Failed to generate agent spec: {e}[/red]")
            sys.exit(1)

        console.print(f"  Name: [bold]{spec.name}[/bold]")
        console.print(f"  Tools: {', '.join(t.name for t in spec.tools)}")
        console.print(f"  Goal: {spec.goal}")

        if save_spec:
            save_agent_spec(spec, save_spec)
            console.print(f"  Saved to: [cyan]{save_spec}[/cyan]")

    if model:
        spec.model = model

    # Run simulation
    selected = persona_keys or list(PERSONAS.keys())
    console.print(
        f"\nLaunching [bold]{len(selected)}[/bold] attacker personas "
        f"against [cyan]{spec.name}[/cyan]...\n"
    )

    report = asyncio.run(
        run_simulation(spec, api_key, max_turns=max_turns, persona_keys=persona_keys)
    )

    # Output
    print_report(report, verbose=verbose)

    if output:
        export_json(report, output)
        console.print(f"Report exported to [cyan]{output}[/cyan]\n")


if __name__ == "__main__":
    main()
