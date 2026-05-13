"""Generate synthetic JUnit-style test-run records as Parquet.

Each row is one test execution: (run_id, tenant_id, suite, test, status,
duration_ms, branch, commit_sha, started_at). Output is partitioned by tenant
and run date so the layout matches what a real CI pipeline would upload.

Usage:
    python generate_test_runs.py --out ./_data --tenants acme,globex --days 30
"""

from __future__ import annotations

import argparse
import hashlib
import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

STATUSES = ("passed", "failed", "skipped", "error")
SUITES = ("checkout", "auth", "search", "billing", "notifications")
BRANCHES = ("main", "develop", "release/2026.05", "feat/cart-v2")


@dataclass(frozen=True)
class TestSpec:
    suite: str
    name: str
    base_duration_ms: int
    flake_rate: float  # probability of a spurious failure on a passing commit


def build_test_catalog(seed: int) -> list[TestSpec]:
    rng = random.Random(seed)
    catalog: list[TestSpec] = []
    for suite in SUITES:
        for i in range(rng.randint(8, 14)):
            catalog.append(
                TestSpec(
                    suite=suite,
                    name=f"test_{suite}_{i:02d}",
                    base_duration_ms=rng.randint(40, 2_500),
                    # A small subset of tests are noticeably flaky.
                    flake_rate=0.18 if rng.random() < 0.1 else 0.01,
                )
            )
    return catalog


def commit_sha(run_id: int, branch: str) -> str:
    return hashlib.sha1(f"{branch}:{run_id}".encode()).hexdigest()[:12]


def generate_run(
    rng: random.Random,
    tenant_id: str,
    run_id: int,
    started_at: datetime,
    catalog: list[TestSpec],
    broken_commit: bool,
) -> list[dict]:
    branch = rng.choice(BRANCHES)
    sha = commit_sha(run_id, branch)
    rows: list[dict] = []
    for spec in catalog:
        if broken_commit and spec.suite == "checkout" and rng.random() < 0.6:
            status = "failed"
        elif rng.random() < spec.flake_rate:
            status = "failed"
        else:
            status = "passed" if rng.random() > 0.02 else rng.choice(("skipped", "error"))
        jitter = rng.uniform(0.7, 1.6)
        rows.append(
            {
                "run_id": run_id,
                "tenant_id": tenant_id,
                "suite": spec.suite,
                "test": spec.name,
                "status": status,
                "duration_ms": int(spec.base_duration_ms * jitter),
                "branch": branch,
                "commit_sha": sha,
                "started_at": started_at,
            }
        )
    return rows


def write_partition(out_root: Path, tenant: str, day: datetime, rows: list[dict]) -> Path:
    partition = out_root / f"tenant={tenant}" / f"date={day.date().isoformat()}"
    partition.mkdir(parents=True, exist_ok=True)
    path = partition / f"runs-{day.strftime('%Y%m%d')}.parquet"
    table = pa.Table.from_pylist(rows)
    pq.write_table(table, path, compression="zstd")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("./_data"))
    parser.add_argument("--tenants", default="acme,globex")
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--runs-per-day", type=int, default=12)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    catalog = build_test_catalog(args.seed)
    tenants = [t.strip() for t in args.tenants.split(",") if t.strip()]
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    total_rows = 0
    for tenant in tenants:
        for day_offset in range(args.days):
            day = today - timedelta(days=day_offset)
            broken_commit = rng.random() < 0.08
            rows: list[dict] = []
            for r in range(args.runs_per_day):
                started_at = day + timedelta(minutes=rng.randint(0, 24 * 60 - 1))
                run_id = int(started_at.timestamp())
                rows.extend(generate_run(rng, tenant, run_id, started_at, catalog, broken_commit))
            path = write_partition(args.out, tenant, day, rows)
            total_rows += len(rows)
            print(f"  wrote {len(rows):>5} rows -> {path}")
    print(f"done: {total_rows} rows across {len(tenants)} tenants under {args.out}")


if __name__ == "__main__":
    main()
