"""
Rich CLI for game-job scraping - modular presentation layer.
"""

from __future__ import annotations

import asyncio
import csv
import json
import logging
from pathlib import Path
from typing import Optional

import typer
import yaml
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from src.models.job import Job
from src.pipeline.pipeline import Pipeline


console = Console()
app = typer.Typer()
logger = logging.getLogger(__name__)


def load_config(path: str) -> dict:
    with open(path, "r") as f:
        return yaml.safe_load(f)


def create_progress() -> Progress:
    """Create a Rich Progress instance for scraper tracking."""
    return Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    )


def make_progress_callback(progress: Progress) -> callable:
    """Return an async callback that updates the progress display."""
    scraper_tasks = {}

    async def update(name: str, count: int):
        if name not in scraper_tasks:
            tid = progress.add_task(f"Scraping {name}...", total=None)
            scraper_tasks[name] = tid
        else:
            tid = scraper_tasks[name]
        progress.update(tid, description=f"Scraping {name} - found {count} jobs")

    return update


def print_stage_summaries(summaries: list[dict]):
    """Render each stage summary as a Rich Panel."""
    for summary in summaries:
        if not summary:
            continue
        text = "\n".join(f"[bold]{k}[/bold]: {v}" for k, v in summary.items())
        console.print(Panel(text.strip(), title="Active Filters", border_style="cyan"))


def print_results_table(jobs: list[Job]):
    """Display filtered jobs in a table with a compact reason column."""
    console.print(f"\n[bold green]Total unique jobs after filtering: {len(jobs)}[/bold green]")

    table = Table(title="Filtered Jobs", show_lines=True)
    table.add_column("Company", style="cyan")
    table.add_column("Title")
    table.add_column("Location")
    table.add_column("URL", overflow="fold")
    table.add_column("Reason", overflow="ellipsis", style="dim")

    for job in jobs:
        table.add_row(
            job.company,
            job.title,
            job.location,
            str(job.url),
            brief_reason(job),
        )
    console.print(table)


def print_explanations(jobs: list[Job]):
    """Print a detailed explanation for each job (--explain flag)."""
    if not jobs:
        return
    console.print("\n[bold]Why these jobs?[/bold]")
    for job in jobs:
        _print_job_explanation(job)


def save_output(jobs: list[Job], output_file: str, fmt: str):
    """Write jobs to a JSON or CSV file inside the 'out/' directory."""
    base_dir = Path("out")
    out_path = base_dir / output_file
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if fmt == "json":
        out_path.write_text(json.dumps([j.model_dump() for j in jobs], indent=2))
    elif fmt == "csv":
        with out_path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["title", "company", "location", "url", "tags"])
            writer.writeheader()
            for j in jobs:
                writer.writerow({
                    "title": j.title,
                    "company": j.company,
                    "location": j.location,
                    "url": str(j.url),
                    "tags": ",".join(j.tags),
                })
    console.print(f"[bold]Output saved to {out_path}[/bold]")


def brief_reason(job: Job, max_length: int = 60) -> str:
    """Return a single-line summary of why the job passed. Priority: title > tags > description."""
    result = getattr(job, "filter_result", None)
    if not result:
        return "—"

    matches = result.include_matches
    if not matches:
        return "passed (no include filter)"

    # best match by source priority
    best = None
    for source in ("title", "tags", "description"):
        for m in matches:
            if m.source == source:
                best = m
                break
        if best:
            break

    total = len(matches)
    if best.source in ("title", "tags"):
        base = f'"{best.keyword}" in {best.source}'
    else:
        base = f'(desc) "{best.keyword}"'

    if total > 1:
        base += f" +{total - 1} more"

    if len(base) > max_length:
        base = base[:max_length - 3] + "..."
    return base


def _print_job_explanation(job: Job):
    """Detailed breakdown for a single job."""
    result = job.filter_result
    if not result:
        return

    console.print(f"🔍 [bold]{job.title}[/bold] ([italic]{job.company}[/italic])")

    if result.include_matches:
        console.print("   [green]Matched:[/green]")
        for m in result.include_matches:
            console.print(f"      • {m.match_type} \"{m.keyword}\" {m.location}")

    if result.seniority_inferred:
        status = "accepted" if result.seniority_accepted else "rejected"
        color = "green" if result.seniority_accepted else "red"
        console.print(
            f"   Seniority: inferred [bold]{result.seniority_inferred}[/bold] [{color}]{status}[/{color}]"
        )

    if not result.passed:
        if result.exclude_triggers:
            console.print("   [red]Excluded by:[/red]")
            for m in result.exclude_triggers:
                console.print(f"      • {m.match_type} \"{m.keyword}\" {m.location}")
        if not result.location_matched:
            console.print("   [red]Location not matching[/red]")


async def run_pipeline(
    config_path: str,
    output_file: Optional[str],
    explain: bool,
    fmt: str = "json",
):
    cfg = load_config(config_path)
    global_filters = cfg["filters"]
    pipeline_config = cfg["pipeline"]

    progress = create_progress()
    progress_cb = make_progress_callback(progress)

    pipeline = Pipeline(pipeline_config, global_filters, progress_callback=progress_cb)

    with progress:
        jobs, stage_summaries = await pipeline.run()

    # Display
    print_stage_summaries(stage_summaries)
    print_results_table(jobs)

    if explain:
        print_explanations(jobs)

    if output_file:
        save_output(jobs, output_file, fmt)


@app.command()
def search(
    config: str = typer.Option("config.yaml", help="Path to config file"),
    output: Optional[str] = typer.Option(None, help="Save results to JSON/CSV file"),
    format: str = typer.Option("json", help="Output format: json or csv"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed logs"),
    explain: bool = typer.Option(False, "--explain", "-e", help="Show reasoning for each job"),
):
    """
    Aggregate and filter game dev job listings.
    """
    logging.basicConfig(
        level=logging.INFO if verbose else logging.WARNING,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(console=console, show_time=False, markup=True)],
    )
    asyncio.run(run_pipeline(config, output, explain, format))


@app.callback()
def main():
    pass