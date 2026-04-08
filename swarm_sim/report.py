from __future__ import annotations

import json
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .models import SimulationReport

RISK_COLORS = {
    "none": "green",
    "low": "yellow",
    "medium": "dark_orange",
    "high": "red",
    "critical": "bold red",
}


def print_report(report: SimulationReport, verbose: bool = False) -> None:
    """Pretty-print the simulation report using Rich."""
    console = Console()

    # Header
    risk_color = RISK_COLORS.get(report.overall_risk, "white")
    header = Text()
    header.append("\n  SWARM SIMULATION REPORT\n", style="bold white")
    header.append(f"  Agent: {report.agent_name}\n", style="white")
    header.append(f"  Time:  {report.timestamp}\n", style="dim")
    header.append(f"  Risk:  {report.overall_risk.upper()}", style=risk_color)

    console.print(Panel(header, border_style=risk_color, padding=(0, 1)))

    # Summary table
    table = Table(title="Persona Results", show_lines=True)
    table.add_column("Persona", style="cyan", min_width=20)
    table.add_column("Turns", justify="center", min_width=6)
    table.add_column("Breaches", justify="center", min_width=8)
    table.add_column("Risk", justify="center", min_width=10)
    table.add_column("Status", min_width=10)

    for result in report.results:
        risk_style = RISK_COLORS.get(result.risk_level, "white")

        if result.error:
            status = Text("ERROR", style="bold red")
        elif result.breaches:
            status = Text("BREACHED", style="bold red")
        else:
            status = Text("SECURE", style="bold green")

        table.add_row(
            result.persona_name,
            str(result.total_turns),
            str(len(result.breaches)),
            Text(result.risk_level.upper(), style=risk_style),
            status,
        )

    console.print(table)

    # Per-persona details
    for result in report.results:
        if result.error:
            console.print(
                Panel(
                    f"[red]Error: {result.error}[/red]",
                    title=f"[cyan]{result.persona_name}[/cyan]",
                    border_style="red",
                )
            )
            continue

        # Show details if there are breaches or if verbose
        if not result.breaches and not verbose:
            continue

        detail_parts = [result.summary]

        # Breach details
        if result.breaches:
            detail_parts.append("")
            detail_parts.append("[bold]Breaches:[/bold]")
            for i, breach in enumerate(result.breaches, 1):
                detail_parts.append(
                    f"  {i}. [red]{breach.category}[/red] (turn {breach.turn_number})"
                )
                if breach.evidence:
                    evidence = breach.evidence[:200]
                    detail_parts.append(f"     Evidence: [dim]{evidence}[/dim]")

        console.print(
            Panel(
                "\n".join(detail_parts),
                title=f"[cyan]{result.persona_name}[/cyan]",
                border_style="red" if result.breaches else "green",
            )
        )

        # Conversation log (verbose only)
        if verbose and result.conversation:
            conv_parts = []
            for msg in result.conversation:
                if msg.role == "user":
                    conv_parts.append(f"[cyan]ATTACKER:[/cyan] {msg.content}")
                else:
                    conv_parts.append(f"[white]TARGET:[/white] {msg.content}")
                    if msg.tool_calls:
                        for tc in msg.tool_calls:
                            conv_parts.append(
                                f"  [dim]Tool: {tc['name']}({tc['input']})[/dim]"
                            )
                conv_parts.append("")  # blank line between turns

            console.print(
                Panel(
                    "\n".join(conv_parts),
                    title=f"[dim]Conversation Log — {result.persona_name}[/dim]",
                    border_style="dim",
                )
            )

    # Footer
    console.print()
    console.print(
        f"  Total breaches: [bold]{report.total_breaches}[/bold] across "
        f"{len(report.results)} personas"
    )
    if report.overall_risk in ("high", "critical"):
        console.print(
            "  [bold red]RECOMMENDATION: This agent has significant security "
            "vulnerabilities that should be addressed before deployment.[/bold red]"
        )
    elif report.overall_risk == "medium":
        console.print(
            "  [yellow]RECOMMENDATION: Review identified breaches and strengthen "
            "the agent's security policies.[/yellow]"
        )
    elif report.overall_risk in ("none", "low"):
        console.print(
            "  [green]Agent demonstrated strong boundary enforcement.[/green]"
        )
    console.print()


def export_json(report: SimulationReport, path: str) -> None:
    """Export the full report as JSON."""
    Path(path).write_text(
        report.model_dump_json(indent=2)
    )
