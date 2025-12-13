"""Main CLI application for CyberAgents."""

import asyncio
import json
from pathlib import Path
from typing import Optional
import sys

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

from ...core.orchestration import CyberAgentsPipeline
from ...core.orchestration.session import SessionManager
from ...core.domain.base import SecurityProfile
from ...core.logging_config import setup_logging

# Initialize Typer app
app = typer.Typer(
    name="cyberagents",
    help="Cybersecurity Multi-Agent Suite using OpenAI Agents SDK",
    add_completion=False
)

# Initialize Rich console
console = Console()

# Initialize session manager
session_manager = SessionManager()


def validate_repo_path(repo_path: str) -> Path:
    """Validate and resolve repository path."""
    path = Path(repo_path).resolve()
    if not path.exists():
        typer.echo(f"Error: Repository path does not exist: {repo_path}", err=True)
        raise typer.Exit(1)
    if not path.is_dir():
        typer.echo(f"Error: Repository path is not a directory: {repo_path}", err=True)
        raise typer.Exit(1)
    return path


def format_scan_result(result, format_type: str = "console"):
    """Format scan results for output."""
    if format_type == "json":
        return json.dumps({
            "run_id": result.run_id,
            "success": result.success,
            "repo_path": result.repo_path,
            "findings_count": len(result.findings),
            "critical_findings": len([f for f in result.findings if f.is_critical()]),
            "scan_duration": result.total_duration_seconds,
            "errors": result.errors
        }, indent=2)

    # Rich console output
    output = []

    # Header
    title = Text("CyberAgents Security Scan Results", style="bold blue")
    panel = Panel(title, border_style="blue")
    output.append(panel)

    # Summary
    table = Table(title="Scan Summary")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="magenta")

    table.add_row("Repository", str(result.repo_path))
    table.add_row("Run ID", result.run_id)
    table.add_row("Profile", result.scan_profile)
    table.add_row("Status", "✓ Completed" if result.success else "✗ Failed")
    table.add_row("Duration", ".2f")
    table.add_row("Total Findings", str(len(result.findings)))

    if result.findings:
        critical = len([f for f in result.findings if f.is_critical()])
        high = len([f for f in result.findings if f.severity.value == "HIGH"])
        medium = len([f for f in result.findings if f.severity.value == "MEDIUM"])
        low = len([f for f in result.findings if f.severity.value == "LOW"])

        table.add_row("Critical", str(critical))
        table.add_row("High", str(high))
        table.add_row("Medium", str(medium))
        table.add_row("Low", str(low))

    output.append(table)

    # Findings table
    if result.findings:
        findings_table = Table(title="Security Findings")
        findings_table.add_column("ID", style="cyan", no_wrap=True)
        findings_table.add_column("Type", style="yellow")
        findings_table.add_column("Severity", style="red")
        findings_table.add_column("Title", style="white")
        findings_table.add_column("File", style="blue")

        for finding in result.findings[:10]:  # Limit for display
            location = finding.get_primary_evidence_location() or "unknown"
            findings_table.add_row(
                finding.id[:8],
                finding.type.value.upper(),
                finding.severity.value.upper(),
                finding.title[:50] + "..." if len(finding.title) > 50 else finding.title,
                location
            )

        if len(result.findings) > 10:
            findings_table.add_row("...", "...", "...", f"+ {len(result.findings) - 10} more findings", "...")

        output.append(findings_table)

    # Errors
    if result.errors:
        error_table = Table(title="Errors", style="red")
        error_table.add_column("Error", style="red")
        for error in result.errors:
            error_table.add_row(error)
        output.append(error_table)

    return "\n\n".join(str(item) for item in output)


@app.command()
def scan(
    repo_path: str = typer.Argument(..., help="Path to repository to analyze"),
    profile: str = typer.Option(
        "standard",
        "--profile",
        "-p",
        help="Security scanning profile (fast/standard/strict)"
    ),
    subdir: Optional[str] = typer.Option(
        None,
        "--subdir",
        help="Subdirectory to analyze within repository"
    ),
    session_id: Optional[str] = typer.Option(
        None,
        "--session",
        help="Custom session ID for this scan"
    ),
    output: Optional[str] = typer.Option(
        None,
        "--output",
        "-o",
        help="Output file path (JSON format)"
    ),
    format: str = typer.Option(
        "console",
        "--format",
        help="Output format (console/json)"
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose",
        "-v",
        help="Verbose output"
    ),
    log_level: str = typer.Option(
        "INFO",
        "--log-level",
        help="Logging level (DEBUG/INFO/WARNING/ERROR)"
    )
):
    """Run security analysis on a repository.

    This command executes the complete CyberAgents pipeline:
    inventory_agent → vulnerability_agent → implementation_agent
    """
    # Set up logging
    logger = setup_logging(log_level=log_level)

    # Validate inputs
    try:
        repo_path_obj = validate_repo_path(repo_path)
    except typer.Exit:
        return

    if profile not in ["fast", "standard", "strict"]:
        typer.echo(f"Error: Invalid profile '{profile}'. Must be one of: fast, standard, strict", err=True)
        raise typer.Exit(1)

    # Show progress
    with console.status("[bold green]Initializing CyberAgents pipeline...") as status:
        try:
            # Create pipeline
            pipeline = CyberAgentsPipeline(
                repo_path=str(repo_path_obj),
                profile=profile,
                subdir=subdir,
                session_id=session_id
            )

            status.update("[bold green]Running inventory analysis...")
            # Run pipeline
            result = asyncio.run(pipeline.run())

            status.update("[bold green]Generating report...")

        except Exception as e:
            console.print(f"[red]Error during scan: {e}[/red]")
            if verbose:
                import traceback
                console.print(traceback.format_exc())
            raise typer.Exit(1)

    # Format and output results
    formatted_result = format_scan_result(result, format)

    # Always save results to results/ folder automatically
    results_dir = Path("results")
    results_dir.mkdir(exist_ok=True)

    # Create run folder
    from datetime import datetime
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_folder = results_dir / f"run_{timestamp}"
    run_folder.mkdir(exist_ok=True)

    # Save to run folder
    auto_results_file = run_folder / f"scan_results.json"

    try:
        # Save detailed JSON results automatically
        scan_data = {
            "timestamp": datetime.now().isoformat(),
            "run_id": result.run_id,
            "repo_path": str(result.repo_path),
            "scan_profile": result.scan_profile,
            "success": result.success,
            "total_duration_seconds": result.total_duration_seconds,
            "findings_count": len(result.findings),
            "critical_findings": len([f for f in result.findings if f.is_critical()]),
            "findings": [
                {
                    "id": f.id,
                    "type": f.type.value,
                    "severity": f.severity.value,
                    "title": f.title,
                    "description": f.description,
                    "file_path": f.get_primary_evidence_location(),
                    "recommended_fix": f.recommended_fix
                } for f in result.findings
            ],
            "errors": result.errors
        }

        with open(auto_results_file, 'w') as f:
            json.dump(scan_data, f, indent=2)

        console.print(f"[green]📁 Results automatically saved to: {run_folder}[/green]")

    except Exception as e:
        console.print(f"[yellow]⚠️  Warning: Could not save automatic results file: {e}[/yellow]")

    # Handle user-specified output file
    if output:
        try:
            with open(output, 'w') as f:
                if format == "json":
                    f.write(formatted_result)
                else:
                    # Strip ANSI codes for file output
                    import re
                    clean_result = re.sub(r'\x1b\[[0-9;]*m', '', formatted_result)
                    f.write(clean_result)
            console.print(f"[green]💾 Custom output written to: {output}[/green]")
        except Exception as e:
            console.print(f"[red]Error writing to output file: {e}[/red]")
            raise typer.Exit(1)
    else:
        if format == "console":
            console.print(formatted_result)
        else:
            console.print(formatted_result)

    # Exit with appropriate code
    if not result.success or result.errors:
        raise typer.Exit(1)


@app.command()
def report(
    run_id: str = typer.Argument(..., help="Run ID to generate report for"),
    format: str = typer.Option(
        "console",
        "--format",
        help="Report format (console/json/sarif)"
    ),
    output: Optional[str] = typer.Option(
        None,
        "--output",
        "-o",
        help="Output file path"
    )
):
    """Generate reports from completed scans.

    Supports multiple formats: console (default), JSON, SARIF
    """
    # This would load results from persistent storage
    # For now, just show that the command exists
    console.print(f"[yellow]Report generation for run {run_id} (not yet implemented)[/yellow]")
    console.print("This feature requires persistent storage implementation")


@app.command()
def fix(
    run_id: str = typer.Argument(..., help="Run ID to generate fixes for"),
    auto_patch: bool = typer.Option(
        False,
        "--auto-patch",
        help="Automatically apply patches"
    ),
    create_pr: bool = typer.Option(
        False,
        "--create-pr",
        help="Create pull request with fixes"
    ),
    output: Optional[str] = typer.Option(
        None,
        "--output",
        "-o",
        help="Output directory for patches"
    )
):
    """Generate and apply remediation fixes.

    Creates patches and optionally applies them or creates PRs.
    """
    # This would generate fixes from stored results
    console.print(f"[yellow]Fix generation for run {run_id} (not yet implemented)[/yellow]")
    console.print("This feature requires remediation implementation")


@app.command("ci-gate")
def ci_gate(
    repo_path: str = typer.Argument(..., help="Path to repository to check"),
    fail_on: str = typer.Option(
        "critical,high",
        "--fail-on",
        help="Severities that should fail the gate (comma-separated)"
    ),
    profile: str = typer.Option(
        "fast",
        "--profile",
        help="Scanning profile for CI gate"
    ),
    max_time: int = typer.Option(
        300,
        "--max-time",
        help="Maximum time allowed for scan (seconds)"
    )
):
    """CI/CD gate for security scanning.

    Fails the build if security findings exceed thresholds.
    Optimized for fast CI/CD integration.
    """
    # Parse fail_on severities
    fail_severities = set(s.strip().lower() for s in fail_on.split(","))

    try:
        repo_path_obj = validate_repo_path(repo_path)

        with console.status("[bold green]Running CI security gate..."):
            # Run fast scan
            pipeline = CyberAgentsPipeline(str(repo_path_obj), profile=profile)
            result = asyncio.run(pipeline.run())

        # Check for failures
        should_fail = False
        fail_reasons = []

        for finding in result.findings:
            severity = finding.severity.value.lower()
            if severity in fail_severities:
                should_fail = True
                fail_reasons.append(f"{severity.upper()}: {finding.title}")

        if should_fail:
            console.print("[red]❌ CI Gate FAILED[/red]")
            console.print("Blocking issues found:")
            for reason in fail_reasons:
                console.print(f"  • {reason}")
            raise typer.Exit(1)
        else:
            console.print("[green]✅ CI Gate PASSED[/green]")
            console.print(f"No blocking findings (scanned {len(result.findings)} issues)")

    except Exception as e:
        console.print(f"[red]CI Gate failed with error: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def sessions(
    action: str = typer.Argument(
        ...,
        help="Action to perform (list/cleanup/delete)"
    ),
    session_id: Optional[str] = typer.Option(
        None,
        "--session-id",
        help="Session ID for delete action"
    ),
    max_age: int = typer.Option(
        30,
        "--max-age",
        help="Maximum age in days for cleanup"
    )
):
    """Manage scan sessions.

    Actions:
    - list: Show all stored sessions
    - cleanup: Remove old sessions
    - delete: Remove specific session
    """
    try:
        if action == "list":
            sessions = session_manager.list_sessions()
            if not sessions:
                console.print("No sessions found")
                return

            table = Table(title="Stored Sessions")
            table.add_column("Session ID", style="cyan")
            table.add_column("Created", style="blue")
            table.add_column("Size", style="green")

            for sid, info in sessions.items():
                table.add_row(
                    sid,
                    info["created"][:19],  # Truncate ISO format
                    ".1f"
                )

            console.print(table)

        elif action == "cleanup":
            cleaned = session_manager.cleanup_old_sessions(max_age)
            console.print(f"Cleaned up {cleaned} old sessions")

        elif action == "delete":
            if not session_id:
                console.print("[red]--session-id required for delete action[/red]")
                raise typer.Exit(1)

            success = session_manager.delete_session(session_id)
            if success:
                console.print(f"[green]Deleted session: {session_id}[/green]")
            else:
                console.print(f"[red]Failed to delete session: {session_id}[/red]")
                raise typer.Exit(1)

        else:
            console.print(f"[red]Unknown action: {action}[/red]")
            console.print("Available actions: list, cleanup, delete")
            raise typer.Exit(1)

    except Exception as e:
        console.print(f"[red]Session management failed: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def version():
    """Show CyberAgents version."""
    from ... import __version__
    console.print(f"CyberAgents v{__version__}")


if __name__ == "__main__":
    app()