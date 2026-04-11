#!/usr/bin/env python3
"""
Generate demo screenshots for Bright's README.

Uses Rich's SVG export to create beautiful terminal screenshots with
realistic mock data -- no GitHub token needed.
"""

import os

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.tree import Tree

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")
os.makedirs(ASSETS_DIR, exist_ok=True)


def generate_main_demo():
    """Generate the primary demo screenshot showing full Bright output."""
    console = Console(record=True, width=100)

    # --- Summary panel ---
    summary = Table(show_header=False, box=box.SIMPLE, padding=(0, 2))
    summary.add_column("key", style="bold")
    summary.add_column("value")
    summary.add_row("Repository", "[link]pallets/flask[/link]")
    summary.add_row("Description", "The Python Micro Framework")
    summary.add_row("Stars", "69,420")
    summary.add_row("Stargazers Analyzed", "1,247")
    summary.add_row("Brightness Score", "[bold green]8,432,105[/bold green]")
    summary.add_row("Brightness / Stargazer", "[bold cyan]6,762.3[/bold cyan]")
    summary.add_row("Median Brightness", "[bold cyan]342.0[/bold cyan]")

    console.print()
    console.print(
        Panel(summary, title="[bold] Bright Analysis[/bold]", border_style="yellow")
    )

    # --- Top stargazers table ---
    table = Table(title="Top Stargazers", box=box.ROUNDED, title_style="bold")
    table.add_column("#", style="dim", justify="right", width=4)
    table.add_column("Stargazer", style="cyan", min_width=18)
    table.add_column("Total Stars", justify="right", style="yellow")
    table.add_column("Top Repository", style="green")

    stargazers = [
        ("Guido van Rossum", "312,847", "cpython (52,100)"),
        ("Dan Abramov", "287,320", "react (228,000)"),
        ("Evan You", "198,450", "vue (215,000)"),
        ("Sindre Sorhus", "156,200", "awesome (335,000)"),
        ("TJ Holowaychuk", "142,100", "express (66,400)"),
        ("Andrej Karpathy", "128,900", "nanoGPT (39,200)"),
        ("Harrison Chase", "95,300", "langchain (101,000)"),
        ("Wes McKinney", "87,600", "pandas (44,800)"),
        ("Sebastian Ramirez", "72,400", "fastapi (81,300)"),
        ("Miguel Grinberg", "45,200", "flasky (8,500)"),
    ]

    for i, (name, stars, top_repo) in enumerate(stargazers, 1):
        table.add_row(str(i), name, stars, top_repo)

    table.add_row("...", "[dim]and 1,237 more[/dim]", "", "")
    console.print(table)

    # --- Tree ---
    tree = Tree("[bold yellow]pallets/flask[/bold yellow]")

    guido = tree.add("[cyan]Guido van Rossum[/cyan]  [dim](312,847 total stars)[/dim]")
    guido.add("[green]cpython[/green] [yellow]52,100[/yellow]")
    guido.add("[green]peps[/green] [yellow]4,200[/yellow]")
    guido.add("[green]mypy[/green] [yellow]18,900[/yellow]")
    guido.add("[dim]... and 12 more[/dim]")

    dan = tree.add("[cyan]Dan Abramov[/cyan]  [dim](287,320 total stars)[/dim]")
    dan.add("[green]react[/green] [yellow]228,000[/yellow]")
    dan.add("[green]redux[/green] [yellow]61,200[/yellow]")
    dan.add("[green]create-react-app[/green] [yellow]102,900[/yellow]")

    evan = tree.add("[cyan]Evan You[/cyan]  [dim](198,450 total stars)[/dim]")
    evan.add("[green]vue[/green] [yellow]215,000[/yellow]")
    evan.add("[green]vite[/green] [yellow]72,300[/yellow]")
    evan.add("[green]petite-vue[/green] [yellow]9,100[/yellow]")

    sindre = tree.add("[cyan]Sindre Sorhus[/cyan]  [dim](156,200 total stars)[/dim]")
    sindre.add("[green]awesome[/green] [yellow]335,000[/yellow]")
    sindre.add("[green]got[/green] [yellow]14,400[/yellow]")

    tree.add("[dim]... and 1,243 more stargazers[/dim]")

    console.print(Panel(tree, title="[bold]Stargazer Tree[/bold]", border_style="green"))
    console.print()

    svg = console.export_svg(title="bright pallets/flask")
    with open(os.path.join(ASSETS_DIR, "demo.svg"), "w") as f:
        f.write(svg)
    print(f"  Wrote assets/demo.svg")


def generate_json_demo():
    """Generate a screenshot showing JSON output mode."""
    console = Console(record=True, width=90)

    console.print()
    console.print("[dim]$[/dim] bright pallets/flask --json --limit 3 | jq '.stargazers[:2]'")
    console.print()

    json_text = """\
[
  {
    "username": "gvanrossum",
    "name": "Guido van Rossum",
    "total_stars": 312847,
    "repos": [
      { "name": "cpython", "stars": 52100, "url": "https://github.com/python/cpython" },
      { "name": "mypy", "stars": 18900, "url": "https://github.com/python/mypy" }
    ]
  },
  {
    "username": "dan_abramov",
    "name": "Dan Abramov",
    "total_stars": 287320,
    "repos": [
      { "name": "react", "stars": 228000, "url": "https://github.com/facebook/react" },
      { "name": "redux", "stars": 61200, "url": "https://github.com/reduxjs/redux" }
    ]
  }
]"""

    from rich.syntax import Syntax

    syntax = Syntax(json_text, "json", theme="monokai", line_numbers=False)
    console.print(syntax)
    console.print()

    svg = console.export_svg(title="bright --json output")
    with open(os.path.join(ASSETS_DIR, "json_output.svg"), "w") as f:
        f.write(svg)
    print(f"  Wrote assets/json_output.svg")


def generate_help_demo():
    """Generate a screenshot of the help text."""
    console = Console(record=True, width=90)

    console.print()
    console.print("[dim]$[/dim] bright --help")
    console.print()
    console.print(
        """\
[bold]usage:[/bold] bright [-h] [--token TOKEN] [--cutoff CUTOFF] [--limit LIMIT]
              [--no-tree] [--json] repo

Measure how bright your GitHub repo shines.

[bold]positional arguments:[/bold]
  repo                  GitHub repository in "owner/repo" format
                        (e.g. pallets/flask)

[bold]options:[/bold]
  -h, --help            show this help message and exit
  --token TOKEN, -t TOKEN
                        GitHub personal access token
                        (default: GITHUB_TOKEN env var)
  --cutoff CUTOFF, -c CUTOFF
                        Only show repos with at least this many stars
                        (default: 0)
  --limit LIMIT, -l LIMIT
                        Max number of stargazers to analyze
                        (useful for large repos)
  --no-tree             Skip the tree visualization
  --json                Output results as JSON

Authenticate with GITHUB_TOKEN env var or --token.
Create a token at https://github.com/settings/tokens (no special scopes needed).\
"""
    )
    console.print()

    svg = console.export_svg(title="bright --help")
    with open(os.path.join(ASSETS_DIR, "help.svg"), "w") as f:
        f.write(svg)
    print(f"  Wrote assets/help.svg")


if __name__ == "__main__":
    print("Generating demo assets...")
    generate_main_demo()
    generate_json_demo()
    generate_help_demo()
    print("Done!")
