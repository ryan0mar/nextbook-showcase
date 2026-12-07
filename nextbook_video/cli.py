"""
Command-line interface for Nextbook Content Pipeline.

Usage:
    nextbook-video generate --course MAT08-01
    nextbook-video generate --course MAT08-01 --steps 6-10
    nextbook-video test-ndla
"""

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

from .adapters.ndla_adapter import NDLAAdapter
from .orchestrator.orchestrator import Orchestrator

app = typer.Typer(
    name="nextbook-pipeline",
    help="AI-driven course content generation pipeline for Nextbook",
    add_completion=False,
)
console = Console()
load_dotenv()


@app.command()
def generate(
    course: str = typer.Option(..., "--course", "-c", help="Course code (e.g., MAT1-01)"),
    steps: Optional[str] = typer.Option(None, "--steps", "-s", help="Step range (e.g., 1-5)"),
    skip_cache: bool = typer.Option(False, "--skip-cache", help="Skip cached steps"),
    skip_context_check: bool = typer.Option(False, "--skip-context-check", help="Skip course context validation"),
    output_dir: str = typer.Option("output", "--output-dir", "-o", help="Folder with one subfolder per course"),
):
    """
    Generate complete course content for a single course.

    Example:
        nextbook-video generate --course MAT08-01
        nextbook-video generate --course MAT08-01 --steps 6-10
    """
    console.print(f"\n[bold blue]🚀 Generating course: {course}[/bold blue]\n")

    try:
        # Validate course context file exists (unless skipped)
        if not skip_context_check:
            context_file = f"config/course_contexts/{course}_context.md"
            if not Path(context_file).exists():
                console.print(f"[bold red]❌ Course context file not found: {context_file}[/bold red]")
                console.print(f"[yellow]💡 Or skip this check with: --skip-context-check[/yellow]")
                raise typer.Exit(1)

        orchestrator = Orchestrator(course_code=course, output_root=output_dir)
        orchestrator.run(steps=steps, skip_cache=skip_cache)
        console.print(f"\n[bold green]✅ Course {course} generated successfully![/bold green]\n")
    except Exception as e:
        console.print(f"\n[bold red]❌ Error: {e}[/bold red]\n")
        raise typer.Exit(1)


@app.command(name="test-ndla")
def test_ndla():
    """
    Test NDLA API connectivity.
    """
    console.print("\n[bold blue]🧪 Testing NDLA API...[/bold blue]\n")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Validating NDLA connection...", total=None)
        
        adapter = NDLAAdapter()
        is_valid = adapter.validate_source()
        
        progress.update(task, completed=True)
    
    if is_valid:
        console.print("[bold green]✅ NDLA API is accessible[/bold green]\n")
    else:
        console.print("[bold red]❌ NDLA API is not accessible[/bold red]\n")
        raise typer.Exit(1)


@app.command()
def version():
    """
    Show pipeline version.
    """
    console.print("\n[bold blue]Nextbook Content Pipeline v2.0.0[/bold blue]\n")


if __name__ == "__main__":
    app()

