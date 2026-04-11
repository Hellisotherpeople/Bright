"""Tests for Bright - GitHub repo brightness analyzer."""

import json
from unittest.mock import MagicMock, patch

import pytest

from bright import (
    BrightnessReport,
    RepoInfo,
    StargazerResult,
    analyze_repo,
    build_parser,
    display_report,
    report_to_json,
)
from rich.console import Console


# ---------------------------------------------------------------------------
# Fixtures & helpers
# ---------------------------------------------------------------------------


def _make_mock_github_repo(name, stars, description="A repo"):
    """Create a mock PyGithub Repository object."""
    repo = MagicMock()
    repo.full_name = name
    repo.name = name.split("/")[-1]
    repo.stargazers_count = stars
    repo.description = description
    repo.html_url = f"https://github.com/{name}"
    return repo


def _make_mock_user(login, name, owned_repos):
    """Create a mock PyGithub NamedUser with owned repos."""
    user = MagicMock()
    user.login = login
    user.name = name
    user.get_repos.return_value = owned_repos
    return user


def _make_mock_user_repo(name, stars):
    """Create a mock repo belonging to a user."""
    repo = MagicMock()
    repo.name = name
    repo.stargazers_count = stars
    repo.html_url = f"https://github.com/user/{name}"
    return repo


def _sample_report() -> BrightnessReport:
    """Return a BrightnessReport with hand-crafted data for display tests."""
    return BrightnessReport(
        repo_name="cool/project",
        repo_stars=42,
        repo_description="A cool project",
        stargazers=[
            StargazerResult(
                username="alice",
                name="Alice",
                total_stars=1500,
                repos=[
                    RepoInfo("awesome-lib", 1200, "https://github.com/alice/awesome-lib"),
                    RepoInfo("utils", 300, "https://github.com/alice/utils"),
                ],
            ),
            StargazerResult(
                username="bob",
                name="Bob",
                total_stars=300,
                repos=[
                    RepoInfo("bot-framework", 300, "https://github.com/bob/bot-framework"),
                ],
            ),
            StargazerResult(
                username="charlie",
                name="Charlie",
                total_stars=0,
                repos=[],
            ),
        ],
        total_brightness=1800,
        star_cutoff=0,
    )


# ---------------------------------------------------------------------------
# Data model tests
# ---------------------------------------------------------------------------


class TestBrightnessReport:
    def test_num_stargazers(self):
        report = _sample_report()
        assert report.num_stargazers == 3

    def test_brightness_per_stargazer(self):
        report = _sample_report()
        assert report.brightness_per_stargazer == pytest.approx(600.0)

    def test_brightness_per_stargazer_empty(self):
        report = BrightnessReport(
            repo_name="x/y", repo_stars=0, repo_description=None,
            stargazers=[], total_brightness=0, star_cutoff=0,
        )
        assert report.brightness_per_stargazer == 0.0

    def test_median_brightness_odd(self):
        report = _sample_report()
        # Stars: [0, 300, 1500] -> median = 300
        assert report.median_brightness == 300.0

    def test_median_brightness_even(self):
        report = BrightnessReport(
            repo_name="x/y", repo_stars=0, repo_description=None,
            stargazers=[
                StargazerResult("a", "A", 100, []),
                StargazerResult("b", "B", 200, []),
                StargazerResult("c", "C", 300, []),
                StargazerResult("d", "D", 400, []),
            ],
            total_brightness=1000, star_cutoff=0,
        )
        # Stars: [100, 200, 300, 400] -> median = (200+300)/2 = 250
        assert report.median_brightness == 250.0

    def test_median_brightness_empty(self):
        report = BrightnessReport(
            repo_name="x/y", repo_stars=0, repo_description=None,
            stargazers=[], total_brightness=0, star_cutoff=0,
        )
        assert report.median_brightness == 0.0

    def test_median_brightness_single(self):
        report = BrightnessReport(
            repo_name="x/y", repo_stars=0, repo_description=None,
            stargazers=[StargazerResult("a", "A", 42, [])],
            total_brightness=42, star_cutoff=0,
        )
        assert report.median_brightness == 42.0


# ---------------------------------------------------------------------------
# Analysis tests (mocked GitHub API)
# ---------------------------------------------------------------------------


class TestAnalyzeRepo:
    @patch("bright.get_github_client")
    def test_basic_analysis(self, mock_get_client):
        """Full integration: mock GitHub returns known data, verify report."""
        # Set up mock repos for users
        alice_repos = [
            _make_mock_user_repo("awesome-lib", 500),
            _make_mock_user_repo("tiny-tool", 10),
        ]
        bob_repos = [
            _make_mock_user_repo("framework", 200),
        ]

        # Set up mock users
        alice = _make_mock_user("alice", "Alice", alice_repos)
        bob = _make_mock_user("bob", "Bob", bob_repos)

        # Set up mock target repo
        target = _make_mock_github_repo("owner/target", 2, "Target repo")
        target.get_stargazers.return_value = [alice, bob]

        # Wire up mock client
        mock_client = MagicMock()
        mock_client.get_repo.return_value = target
        mock_get_client.return_value = mock_client

        console = Console(file=open("/dev/null", "w"))
        report = analyze_repo("owner/target", token="fake", console=console)

        assert report.repo_name == "owner/target"
        assert report.num_stargazers == 2
        assert report.total_brightness == 710  # 500+10 + 200
        assert report.stargazers[0].name == "Alice"  # sorted by stars desc
        assert report.stargazers[0].total_stars == 510
        assert report.stargazers[1].total_stars == 200

    @patch("bright.get_github_client")
    def test_analysis_with_cutoff(self, mock_get_client):
        """Star cutoff filters repos from per-user breakdown."""
        user_repos = [
            _make_mock_user_repo("big", 100),
            _make_mock_user_repo("small", 2),
        ]
        user = _make_mock_user("dev", "Dev", user_repos)

        target = _make_mock_github_repo("owner/repo", 1)
        target.get_stargazers.return_value = [user]

        mock_client = MagicMock()
        mock_client.get_repo.return_value = target
        mock_get_client.return_value = mock_client

        console = Console(file=open("/dev/null", "w"))
        report = analyze_repo("owner/repo", token="fake", star_cutoff=50, console=console)

        # Total brightness still counts all stars
        assert report.total_brightness == 102
        # But the stargazer's repo list only includes repos >= cutoff
        assert len(report.stargazers[0].repos) == 1
        assert report.stargazers[0].repos[0].name == "big"

    @patch("bright.get_github_client")
    def test_analysis_with_limit(self, mock_get_client):
        """Limit caps the number of stargazers analyzed."""
        users = [
            _make_mock_user(f"user{i}", f"User {i}", [_make_mock_user_repo(f"repo{i}", i * 10)])
            for i in range(5)
        ]

        target = _make_mock_github_repo("owner/repo", 5)
        target.get_stargazers.return_value = users

        mock_client = MagicMock()
        mock_client.get_repo.return_value = target
        mock_get_client.return_value = mock_client

        console = Console(file=open("/dev/null", "w"))
        report = analyze_repo("owner/repo", token="fake", limit=2, console=console)

        assert report.num_stargazers == 2

    @patch("bright.get_github_client")
    def test_null_login_skipped(self, mock_get_client):
        """Users with no login are skipped."""
        null_user = MagicMock()
        null_user.login = None

        good_user = _make_mock_user("real", "Real", [_make_mock_user_repo("proj", 5)])

        target = _make_mock_github_repo("owner/repo", 2)
        target.get_stargazers.return_value = [null_user, good_user]

        mock_client = MagicMock()
        mock_client.get_repo.return_value = target
        mock_get_client.return_value = mock_client

        console = Console(file=open("/dev/null", "w"))
        report = analyze_repo("owner/repo", token="fake", console=console)

        assert report.num_stargazers == 1
        assert report.stargazers[0].username == "real"

    @patch("bright.get_github_client")
    def test_no_stargazers(self, mock_get_client):
        """Repo with no stargazers produces valid empty report."""
        target = _make_mock_github_repo("owner/empty", 0)
        target.get_stargazers.return_value = []

        mock_client = MagicMock()
        mock_client.get_repo.return_value = target
        mock_get_client.return_value = mock_client

        console = Console(file=open("/dev/null", "w"))
        report = analyze_repo("owner/empty", token="fake", console=console)

        assert report.num_stargazers == 0
        assert report.total_brightness == 0
        assert report.brightness_per_stargazer == 0.0


# ---------------------------------------------------------------------------
# Display tests
# ---------------------------------------------------------------------------


class TestDisplay:
    def test_display_report_no_crash(self):
        """display_report runs without errors on sample data."""
        report = _sample_report()
        console = Console(file=open("/dev/null", "w"), width=120)
        display_report(report, show_tree=True, console=console)

    def test_display_report_no_tree(self):
        """display_report runs without tree."""
        report = _sample_report()
        console = Console(file=open("/dev/null", "w"), width=120)
        display_report(report, show_tree=False, console=console)

    def test_display_empty_report(self):
        """display_report handles empty stargazers."""
        report = BrightnessReport(
            repo_name="x/y", repo_stars=0, repo_description=None,
            stargazers=[], total_brightness=0, star_cutoff=0,
        )
        console = Console(file=open("/dev/null", "w"), width=120)
        display_report(report, console=console)


# ---------------------------------------------------------------------------
# JSON output tests
# ---------------------------------------------------------------------------


class TestReportToJson:
    def test_structure(self):
        report = _sample_report()
        data = report_to_json(report)

        assert data["repository"] == "cool/project"
        assert data["stars"] == 42
        assert data["brightness_score"] == 1800
        assert data["stargazers_analyzed"] == 3
        assert data["brightness_per_stargazer"] == 600.0
        assert data["median_brightness"] == 300.0
        assert len(data["stargazers"]) == 3

    def test_serializable(self):
        report = _sample_report()
        data = report_to_json(report)
        # Must be JSON-serializable
        result = json.dumps(data)
        assert isinstance(result, str)
        # Round-trip
        parsed = json.loads(result)
        assert parsed["repository"] == "cool/project"

    def test_stargazer_repos(self):
        report = _sample_report()
        data = report_to_json(report)
        alice = data["stargazers"][0]
        assert alice["username"] == "alice"
        assert len(alice["repos"]) == 2
        assert alice["repos"][0]["name"] == "awesome-lib"
        assert alice["repos"][0]["stars"] == 1200


# ---------------------------------------------------------------------------
# CLI parser tests
# ---------------------------------------------------------------------------


class TestCLI:
    def test_minimal_args(self):
        parser = build_parser()
        args = parser.parse_args(["pallets/flask"])
        assert args.repo == "pallets/flask"
        assert args.cutoff == 0
        assert args.limit is None
        assert args.no_tree is False
        assert args.output_json is False

    def test_all_args(self):
        parser = build_parser()
        args = parser.parse_args([
            "pallets/flask",
            "--token", "ghp_fake",
            "--cutoff", "10",
            "--limit", "50",
            "--no-tree",
            "--json",
        ])
        assert args.repo == "pallets/flask"
        assert args.token == "ghp_fake"
        assert args.cutoff == 10
        assert args.limit == 50
        assert args.no_tree is True
        assert args.output_json is True

    def test_short_flags(self):
        parser = build_parser()
        args = parser.parse_args(["owner/repo", "-t", "tok", "-c", "5", "-l", "20"])
        assert args.token == "tok"
        assert args.cutoff == 5
        assert args.limit == 20
