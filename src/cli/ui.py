"""Rich CLI using Typer."""
from __future__ import annotations

import asyncio
import json
import csv
import logging
from pathlib import Path
from typing import Optional

import typer
import yaml
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.logging import RichHandler
from rich.panel import Panel

from src.pipeline.pipeline import Pipeline


console = Console()
app = typer.Typer()
logger = logging.getLogger(__name__)


def load_config(path: str) -> dict:
    with open(path, "r") as f:
        return yaml.safe_load(f)


async def run_pipeline(config_path: str, output_file: Optional[str], fmt: str = "json"):
    cfg = load_config(config_path)
    pipeline_config = cfg["pipeline"]["stages"]
    
    # Progress feedback for the scraping stage only (others are instant)
    progress = Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    )
    scraper_progress = {}

    async def update_progress(name: str, count: int):
        if name not in scraper_progress:
            tid = progress.add_task(f"Scraping {name}...", total=None)
            scraper_progress[name] = tid
        else:
            tid = scraper_progress[name]
        progress.update(tid, description=f"Scraping {name} - found {count} jobs")

    pipeline = Pipeline(pipeline_config, progress_callback=update_progress)
    with progress:
        jobs, stage_summaries = await pipeline.run()

    for summary in stage_summaries:
        if not summary: continue
        text = ""
        for key, value in summary.items():
            text += f"[bold]{key}[/bold] {value}\n"
        console.print(Panel(text.strip(), title="Active Filters", border_style="cyan"))

    # Output
    console.print(f"\n[bold green]Total unique jobs after filtering: {len(jobs)}[/bold green]")
    table = Table(title="Filtered Jobs", show_lines=True)
    table.add_column("Company", style="cyan")
    table.add_column("Title")
    table.add_column("Location")
    table.add_column("URL", overflow="fold")
    for job in jobs:
        table.add_row(job.company, job.title, job.location, str(job.url))
    console.print(table)

    if output_file:
        out_path = Path(output_file)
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
                        "tags": ",".join(j.tags)
                    })
        console.print(f"[bold]Output saved to {out_path}[/bold]")


@app.command()
def search(
    config: str = typer.Option("config.yaml", help="Path to config file"),
    output: Optional[str] = typer.Option(None, help="Save results to JSON/CSV file"),
    format: str = typer.Option("json", help="Output format: json or csv"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed logs"),
):
    """
    Aggregate and filter game dev job listings.
    """
    logging.basicConfig(
        level=logging.INFO if verbose else logging.WARNING,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(console=console, show_time=False, markup=True)]
    )
    asyncio.run(run_pipeline(config, output, format))


@app.callback()
def main():
    pass