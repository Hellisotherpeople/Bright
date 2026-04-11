#!/usr/bin/env python3
"""
Bright - Measure how bright your GitHub repo shines.

Analyzes stargazers of a GitHub repository and computes a "Brightness Score"
based on the cumulative stars across all of their repositories. The idea:
a star from a developer with 10,000 stars of their own means more than one
from a throwaway bot account with zero.
"""

import argparse
import json
import os
import sys
from dataclasses import dataclass, field

from github import Auth, Github
from github.GithubException import GithubException, RateLimitExceededException
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)
from rich.table import Table
from rich.text import Text
from rich.tree import Tree


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class RepoInfo:
    """A single repository belonging to a stargazer."""

    name: str
    stars: int
    url: str


@dataclass
class StargazerResult:
    """Aggregated info about one stargazer."""

    username: str
    name: str
    total_stars: int
    repos: list[RepoInfo] = field(default_factory=list)


@dataclass
class BrightnessReport:
    """Full analysis result for a repository."""

    repo_name: str
    repo_stars: int
    repo_description: str | None
    stargazers: list[StargazerResult]
    total_brightness: int
    star_cutoff: int

    @property
    def num_stargazers(self) -> int:
        return len(self.stargazers)

    @property
    def brightness_per_stargazer(self) -> float:
        if self.num_stargazers == 0:
            return 0.0
        return self.total_brightness / self.num_stargazers

    @property
    def median_brightness(self) -> float:
        if not self.stargazers:
            return 0.0
        stars = sorted(sg.total_stars for sg in self.stargazers)
        n = len(stars)
        if n % 2 == 1:
            return float(stars[n // 2])
        return (stars[n // 2 - 1] + stars[n // 2]) / 2.0


# ---------------------------------------------------------------------------
# GitHub analysis
# ---------------------------------------------------------------------------


def get_github_client(token: str | None = None) -> Github:
    """Create an authenticated GitHub client."""
    token = token or os.environ.get("GITHUB_TOKEN")
    if not token:
        console = Console(stderr=True)
        console.print(
            Panel(
                "[bold red]No GitHub token provided.[/bold red]\n\n"
                "Set the [cyan]GITHUB_TOKEN[/cyan] environment variable:\n"
                "  [dim]export GITHUB_TOKEN=ghp_your_token_here[/dim]\n\n"
                "Or pass it with [cyan]--token[/cyan]:\n"
                "  [dim]bright pallets/flask --token ghp_...[/dim]\n\n"
                "Create a token at: [link]https://github.com/settings/tokens[/link]\n"
                "(No special scopes needed -- public repo access is enough.)",
                title="Authentication Required",
                border_style="red",
            )
        )
        sys.exit(1)
    return Github(auth=Auth.Token(token), per_page=100)


def analyze_repo(
    repo_name: str,
    token: str | None = None,
    star_cutoff: int = 0,
    limit: int | None = None,
    console: Console | None = None,
) -> BrightnessReport:
    """
    Analyze the stargazers for *repo_name* and return a BrightnessReport.

    Parameters
    ----------
    repo_name : str
        Repository in ``"owner/repo"`` format.
    token : str, optional
        GitHub personal access token.  Falls back to ``GITHUB_TOKEN`` env var.
    star_cutoff : int
        Only include repos with at least this many stars in per-user breakdowns.
    limit : int, optional
        Cap the number of stargazers to analyze (useful for large repos / testing).
    console : Console, optional
        Rich console for output.  A default is created if not provided.
    """
    console = console or Console()
    gh = get_github_client(token)

    # ------------------------------------------------------------------
    # Fetch the target repo
    # ------------------------------------------------------------------
    try:
        repo = gh.get_repo(repo_name)
    except GithubException as exc:
        msg = getattr(exc, "data", {})
        if isinstance(msg, dict):
            msg = msg.get("message", str(exc))
        console.print(f"[bold red]Error:[/bold red] Could not access '{repo_name}': {msg}")
        sys.exit(1)

    stargazer_count = repo.stargazers_count
    analyze_count = min(stargazer_count, limit) if limit else stargazer_count

    # ------------------------------------------------------------------
    # Walk stargazers with a progress bar
    # ------------------------------------------------------------------
    stargazers: list[StargazerResult] = []
    total_brightness = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=30),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        console=console,
        transient=True,
    ) as progress:
        task = progress.add_task("Analyzing stargazers", total=analyze_count)

        for i, user in enumerate(repo.get_stargazers()):
            if limit and i >= limit:
                break

            username = user.login
            if not username:
                progress.advance(task)
                continue

            display_name = user.name or username
            user_stars = 0
            user_repos: list[RepoInfo] = []

            try:
                for r in user.get_repos(type="owner"):
                    stars = r.stargazers_count
                    user_stars += stars
                    if stars >= star_cutoff:
                        user_repos.append(RepoInfo(name=r.name, stars=stars, url=r.html_url))
            except RateLimitExceededException:
                console.print(
                    "[yellow]Rate limit hit.[/yellow] Results so far will be displayed."
                )
                break
            except GithubException:
                pass  # private profiles, etc.

            user_repos.sort(key=lambda r: r.stars, reverse=True)
            total_brightness += user_stars
            stargazers.append(
                StargazerResult(
                    username=username,
                    name=display_name,
                    total_stars=user_stars,
                    repos=user_repos,
                )
            )
            progress.advance(task)

    stargazers.sort(key=lambda sg: sg.total_stars, reverse=True)

    return BrightnessReport(
        repo_name=repo_name,
        repo_stars=repo.stargazers_count,
        repo_description=repo.description,
        stargazers=stargazers,
        total_brightness=total_brightness,
        star_cutoff=star_cutoff,
    )


# ---------------------------------------------------------------------------
# Display
# ---------------------------------------------------------------------------


def display_report(report: BrightnessReport, show_tree: bool = True, console: Console | None = None) -> None:
    """Render a BrightnessReport to the terminal with Rich."""
    console = console or Console()

    # ---- Summary panel ---------------------------------------------------
    summary = Table(show_header=False, box=box.SIMPLE, padding=(0, 2))
    summary.add_column("key", style="bold")
    summary.add_column("value")
    summary.add_row("Repository", f"[link=https://github.com/{report.repo_name}]{report.repo_name}[/link]")
    if report.repo_description:
        summary.add_row("Description", report.repo_description)
    summary.add_row("Stars", f"{report.repo_stars:,}")
    summary.add_row("Stargazers Analyzed", f"{report.num_stargazers:,}")
    summary.add_row("Brightness Score", f"[bold green]{report.total_brightness:,}[/bold green]")
    summary.add_row(
        "Brightness / Stargazer",
        f"[bold cyan]{report.brightness_per_stargazer:,.1f}[/bold cyan]",
    )
    summary.add_row(
        "Median Brightness",
        f"[bold cyan]{report.median_brightness:,.1f}[/bold cyan]",
    )
    if report.star_cutoff > 0:
        summary.add_row("Star Cutoff", str(report.star_cutoff))

    console.print()
    console.print(Panel(summary, title="[bold] Bright Analysis[/bold]", border_style="yellow"))

    # ---- Top stargazers table --------------------------------------------
    if report.stargazers:
        table = Table(title="Top Stargazers", box=box.ROUNDED, title_style="bold")
        table.add_column("#", style="dim", justify="right", width=4)
        table.add_column("Stargazer", style="cyan", min_width=18)
        table.add_column("Total Stars", justify="right", style="yellow")
        table.add_column("Top Repository", style="green")

        display_count = min(len(report.stargazers), 20)
        for i, sg in enumerate(report.stargazers[:display_count], 1):
            top = sg.repos[0] if sg.repos else None
            top_str = f"{top.name} ({top.stars:,})" if top else "-"
            table.add_row(str(i), sg.name, f"{sg.total_stars:,}", top_str)

        if len(report.stargazers) > display_count:
            table.add_row(
                "...",
                f"[dim]and {len(report.stargazers) - display_count} more[/dim]",
                "",
                "",
            )

        console.print(table)

    # ---- Tree visualization ----------------------------------------------
    if show_tree and report.stargazers:
        tree = Tree(f"[bold yellow]{report.repo_name}[/bold yellow]")
        shown = 0
        max_users_in_tree = 30
        max_repos_per_user = 5
        for sg in report.stargazers:
            if sg.total_stars == 0:
                continue
            if shown >= max_users_in_tree:
                tree.add(
                    f"[dim]... and {len(report.stargazers) - shown} more stargazers[/dim]"
                )
                break
            branch = tree.add(
                f"[cyan]{sg.name}[/cyan]  [dim]({sg.total_stars:,} total stars)[/dim]"
            )
            for repo in sg.repos[:max_repos_per_user]:
                branch.add(f"[green]{repo.name}[/green] [yellow]{repo.stars:,}[/yellow]")
            if len(sg.repos) > max_repos_per_user:
                branch.add(f"[dim]... and {len(sg.repos) - max_repos_per_user} more[/dim]")
            shown += 1

        console.print(Panel(tree, title="[bold]Stargazer Tree[/bold]", border_style="green"))

    console.print()


def report_to_json(report: BrightnessReport) -> dict:
    """Convert a BrightnessReport to a JSON-serializable dict."""
    return {
        "repository": report.repo_name,
        "description": report.repo_description,
        "stars": report.repo_stars,
        "brightness_score": report.total_brightness,
        "stargazers_analyzed": report.num_stargazers,
        "brightness_per_stargazer": round(report.brightness_per_stargazer, 2),
        "median_brightness": round(report.median_brightness, 2),
        "star_cutoff": report.star_cutoff,
        "stargazers": [
            {
                "username": sg.username,
                "name": sg.name,
                "total_stars": sg.total_stars,
                "repos": [
                    {"name": r.name, "stars": r.stars, "url": r.url} for r in sg.repos
                ],
            }
            for sg in report.stargazers
        ],
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bright",
        description="Measure how bright your GitHub repo shines.",
        epilog=(
            "Authenticate with GITHUB_TOKEN env var or --token.  "
            "Create a token at https://github.com/settings/tokens "
            "(no special scopes needed)."
        ),
    )
    parser.add_argument(
        "repo",
        help='GitHub repository in "owner/repo" format (e.g. pallets/flask)',
    )
    parser.add_argument(
        "--token", "-t",
        help="GitHub personal access token (default: GITHUB_TOKEN env var)",
    )
    parser.add_argument(
        "--cutoff", "-c",
        type=int,
        default=0,
        help="Only show repos with at least this many stars (default: 0)",
    )
    parser.add_argument(
        "--limit", "-l",
        type=int,
        default=None,
        help="Max number of stargazers to analyze (useful for large repos)",
    )
    parser.add_argument(
        "--no-tree",
        action="store_true",
        help="Skip the tree visualization",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="output_json",
        help="Output results as JSON",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    console = Console()

    report = analyze_repo(
        repo_name=args.repo,
        token=args.token,
        star_cutoff=args.cutoff,
        limit=args.limit,
        console=console,
    )

    if args.output_json:
        print(json.dumps(report_to_json(report), indent=2))
    else:
        display_report(report, show_tree=not args.no_tree, console=console)


if __name__ == "__main__":
    main()
