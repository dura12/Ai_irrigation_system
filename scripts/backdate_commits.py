#!/usr/bin/env python3
"""Safe, repeatable generator for backdated Git commits in a dedicated local repo.

This script ONLY operates inside a dedicated local Git repository that explicitly
opts in via a `.backdate-allowed` marker file (or `--init-marker` on an empty/dedicated
sandbox repo) and has a clean working tree. It never runs on arbitrary existing
projects by accident.
"""

from __future__ import annotations

import argparse
import os
import random
import subprocess
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

MARKER_FILENAME = ".backdate-allowed"

TOPICS = [
    ("notes", "sensor calibration thresholds and soil moisture baseline"),
    ("notes", "irrigation valve scheduling heuristics"),
    ("logs", "daily soil telemetry sanity check"),
    ("logs", "LightGBM feature scaling verification"),
    ("samples", "evapotranspiration estimate calculation"),
    ("samples", "weather API payload normalization notes"),
    ("notes", "SQLAlchemy async session pooling review"),
    ("logs", "Socket.IO reconnect backoff test"),
]

COMMIT_VERBS = [
    "docs",
    "chore",
    "notes",
    "test",
    "refactor",
]


def run_git(repo: Path, args: list[str], env: dict[str, str] | None = None) -> str:
    """Run a git command inside `repo` and return stdout."""
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        env=merged_env,
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def validate_dedicated_repo(repo: Path, init_marker: bool, marker_date: date) -> None:
    """Ensure target path is a dedicated local git repo, never a critical directory."""
    resolved = repo.resolve()
    home = Path.home().resolve()

    if resolved == Path("/") or resolved == home:
        raise SystemExit(f"Refusing to run on protected path: {resolved}")

    if not resolved.is_dir():
        raise SystemExit(f"Target directory does not exist: {resolved}")

    if not (resolved / ".git").is_dir():
        raise SystemExit(
            f"Target is not a Git repository root (.git missing): {resolved}"
        )

    status = run_git(resolved, ["status", "--porcelain"])
    if status:
        raise SystemExit(
            "Working tree is not clean. Commit or stash changes before running:\n"
            f"{status}"
        )

    marker = resolved / MARKER_FILENAME
    if not marker.exists():
        if init_marker:
            local_tz = datetime.now().astimezone().tzinfo
            iso_ts = datetime.combine(marker_date, time(7, 55, 0), tzinfo=local_tz).isoformat(
                timespec="seconds"
            )
            marker.write_text(
                "Dedicated local practice/backdate repository marker.\n",
                encoding="utf-8",
            )
            run_git(resolved, ["add", MARKER_FILENAME])
            run_git(
                resolved,
                ["commit", "-m", "chore: mark dedicated local practice repository"],
                env={"GIT_AUTHOR_DATE": iso_ts, "GIT_COMMITTER_DATE": iso_ts},
            )
        else:
            raise SystemExit(
                f"Safety check failed: '{MARKER_FILENAME}' not found in {resolved}.\n"
                "Create this marker file (or pass --init-marker on a dedicated sandbox repo) "
                "to confirm this is not an important existing project."
            )


def parse_date(value: str) -> date:
    """Parse YYYY-MM-DD into a `date`."""
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise SystemExit(f"Invalid date '{value}'. Expected YYYY-MM-DD.") from exc


def build_schedule(
    start_date: date,
    end_date: date,
    min_commits: int,
    max_commits: int,
    weekday_prob: float,
    weekend_prob: float,
    rng: random.Random,
) -> list[datetime]:
    """Generate realistic sorted ISO timestamps between start_date and end_date."""
    if start_date > end_date:
        raise SystemExit("start-date must be on or before end-date.")
    if min_commits < 1 or max_commits < min_commits:
        raise SystemExit("Invalid commit density bounds.")

    timestamps: list[datetime] = []
    local_tz = datetime.now().astimezone().tzinfo
    current = start_date

    while current <= end_date:
        is_weekend = current.weekday() >= 5
        active_prob = weekend_prob if is_weekend else weekday_prob

        if rng.random() <= active_prob:
            count = rng.randint(min_commits, max_commits)
            # Pick distinct realistic working/evening hours on that date
            hours_pool = sorted(rng.sample(range(8, 23), k=min(count, 15)))
            for idx in range(count):
                hour = hours_pool[idx % len(hours_pool)]
                minute = rng.randint(0, 59)
                second = rng.randint(0, 59)
                dt = datetime.combine(current, time(hour, minute, second), tzinfo=local_tz)
                timestamps.append(dt)

        current += timedelta(days=1)

    timestamps.sort()
    return timestamps


def write_realistic_update(repo: Path, dt: datetime, seq: int, rng: random.Random) -> tuple[Path, str]:
    """Create or append a small, realistic file update and return (path, commit_message)."""
    category, topic = rng.choice(TOPICS)
    verb = rng.choice(COMMIT_VERBS)
    iso_str = dt.isoformat(timespec="seconds")

    if category == "notes":
        target = repo / "practice_notes" / f"{dt.strftime('%Y-%m')}.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_text(f"# Engineering Notes ({dt.strftime('%Y-%m')})\n\n", encoding="utf-8")
        with target.open("a", encoding="utf-8") as f:
            f.write(f"- **{iso_str}** (#{seq}): Reviewed {topic}.\n")
        msg = f"{verb}: update {dt.strftime('%Y-%m')} notes on {topic[:36]}"
    elif category == "logs":
        target = repo / "practice_logs" / "activity.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as f:
            f.write(f"- `{iso_str}` seq={seq:04d} status=ok note=\"{topic}\"\n")
        msg = f"{verb}: log {topic[:42]}"
    else:
        target = repo / "practice_samples" / f"sample_{dt.strftime('%Y_%m_%d')}.txt"
        target.parent.mkdir(parents=True, exist_ok=True)
        moisture = round(rng.uniform(22.0, 68.0), 2)
        temp = round(rng.uniform(16.0, 34.0), 2)
        with target.open("a", encoding="utf-8") as f:
            f.write(
                f"timestamp={iso_str} seq={seq} topic=\"{topic}\" "
                f"soil_moisture={moisture}% air_temp={temp}C\n"
            )
        msg = f"{verb}: add sample telemetry entry for {dt.strftime('%Y-%m-%d')}"

    return target, msg


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Safely generate repeatable backdated Git commits in a dedicated local repo."
    )
    parser.add_argument("--repo", required=True, type=Path, help="Path to dedicated local Git repository.")
    parser.add_argument("--start-date", default="2026-06-01", help="Start date (YYYY-MM-DD).")
    parser.add_argument(
        "--end-date",
        default=date.today().isoformat(),
        help="End date (YYYY-MM-DD, defaults to today).",
    )
    parser.add_argument("--min-commits", type=int, default=1, help="Min commits on active days (default: 1).")
    parser.add_argument("--max-commits", type=int, default=4, help="Max commits on active days (default: 4).")
    parser.add_argument("--weekday-prob", type=float, default=0.80, help="Active weekday probability (0-1).")
    parser.add_argument("--weekend-prob", type=float, default=0.35, help="Active weekend probability (0-1).")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for repeatable output.")
    parser.add_argument("--init-marker", action="store_true", help=f"Create {MARKER_FILENAME} if missing.")
    parser.add_argument("--dry-run", action="store_true", help="Preview commit count & dates without committing.")
    parser.add_argument("--yes", action="store_true", help="Skip interactive confirmation prompt.")
    args = parser.parse_args()

    repo = args.repo.resolve()
    start_dt = parse_date(args.start_date)
    end_dt = parse_date(args.end_date)

    validate_dedicated_repo(repo, init_marker=args.init_marker, marker_date=start_dt)

    rng = random.Random(args.seed)
    schedule = build_schedule(
        start_date=start_dt,
        end_date=end_dt,
        min_commits=args.min_commits,
        max_commits=args.max_commits,
        weekday_prob=args.weekday_prob,
        weekend_prob=args.weekend_prob,
        rng=rng,
    )

    print(f"Target repository : {repo}")
    print(f"Date range        : {start_dt.isoformat()} -> {end_dt.isoformat()}")
    print(f"Planned commits   : {len(schedule)} (density {args.min_commits}-{args.max_commits}/active day)")

    if args.dry_run:
        for dt in schedule[:5]:
            print(f"  sample: {dt.isoformat(timespec='seconds')}")
        if len(schedule) > 5:
            print(f"  ... ({len(schedule) - 5} more)")
        return 0

    if not args.yes:
        reply = input("Confirm target folder and date range to create commits? [y/N]: ").strip().lower()
        if reply not in {"y", "yes"}:
            print("Aborted by user. No commits created.")
            return 1

    created = 0
    for seq, dt in enumerate(schedule, start=1):
        changed_file, msg = write_realistic_update(repo, dt, seq, rng)
        iso_ts = dt.isoformat(timespec="seconds")
        rel_path = changed_file.relative_to(repo)
        run_git(repo, ["add", str(rel_path)])
        run_git(
            repo,
            ["commit", "-m", msg],
            env={
                "GIT_AUTHOR_DATE": iso_ts,
                "GIT_COMMITTER_DATE": iso_ts,
            },
        )
        created += 1

    branch = run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"])
    print("\nSummary")
    print("-------")
    print(f"Commits created : {created}")
    print(f"Repository      : {repo}")
    print(f"Branch          : {branch}")
    print("\nInspect history:")
    print(f"  git -C {repo} log --oneline --format='%h %ai %s' -n 20")
    print("\nPush to origin (use --force-with-lease ONLY if rewriting existing remote history):")
    print(f"  git -C {repo} push origin {branch}")
    print(f"  git -C {repo} push --force-with-lease origin {branch}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
