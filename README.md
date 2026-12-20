<p align="center">
  <h1 align="center">Bright</h1>
  <p align="center">
    <strong>Measure how bright your GitHub repo shines.</strong>
  </p>
  <p align="center">
    Not all stars are created equal. A star from a developer with 50,000 stars of their own
    means more than one from a throwaway bot account with zero.
    <br/>
    Bright computes a <em>Brightness Score</em> for any GitHub repo by summing the cumulative
    stars of every stargazer's own repositories.
  </p>
</p>

---

<p align="center">
  <img src="assets/demo.svg" alt="Bright demo output" width="800"/>
</p>

## The Idea

Repositories with thousands of stars from fake bot accounts (whose accounts would have 0
cumulative stars) would have a brightness score near **zero**. But a small repo starred by a
handful of highly experienced developers would have a **massive** brightness score.

| Metric | What it tells you |
|---|---|
| **Brightness Score** | Sum of all stars across every stargazer's repos |
| **Brightness / Stargazer** | Average quality of each star |
| **Median Brightness** | Typical stargazer quality (resistant to outliers) |

Bright also generates a **tree visualization** showing each stargazer and their top
repositories, so you can discover interesting work from the people who starred a project.

## Quick Start

### Run Directly with `uvx` (no clone required)

Create a [Personal Access Token](https://github.com/settings/tokens) (no special scopes needed -- public repo access is enough), then run in one command:

```bash
export GITHUB_TOKEN=ghp_your_token_here
uvx --from git+https://github.com/Hellisotherpeople/Bright bright pallets/flask
```

### Local Development

```bash
git clone https://github.com/Hellisotherpeople/Bright.git
cd Bright
export GITHUB_TOKEN=ghp_your_token_here
uv run bright pallets/flask
```

That's it. Bright will analyze every stargazer and display a full report.

## Usage

```
bright [-h] [--token TOKEN] [--cutoff CUTOFF] [--limit LIMIT]
       [--no-tree] [--json] repo
```

| Flag | Short | Description |
|---|---|---|
| `repo` | | Repository in `owner/repo` format |
| `--token` | `-t` | GitHub token (default: `GITHUB_TOKEN` env var) |
| `--cutoff` | `-c` | Only show repos with at least N stars (default: 0) |
| `--limit` | `-l` | Cap number of stargazers to analyze |
| `--no-tree` | | Skip the tree visualization |
| `--json` | | Output results as JSON |

### Examples

Analyze a repo, only showing stargazer repos with 100+ stars:

```bash
python bright.py torvalds/linux --cutoff 100
```

Quick analysis of a large repo (limit to first 50 stargazers):

```bash
python bright.py facebook/react --limit 50
```

Get machine-readable JSON output:

```bash
python bright.py pallets/flask --json > report.json
```

<p align="center">
  <img src="assets/json_output.svg" alt="JSON output" width="700"/>
</p>

## How It Works

1. Fetch all stargazers for the target repository
2. For each stargazer, retrieve their public repositories
3. Sum the star counts across all of their repos
4. Rank stargazers by their cumulative stars
5. Compute aggregate metrics (total, mean, median brightness)
6. Display a rich summary table, ranked leaderboard, and tree visualization

## Running Tests

```bash
uv run pytest -v
```

## License

See [LICENSE](LICENSE).
