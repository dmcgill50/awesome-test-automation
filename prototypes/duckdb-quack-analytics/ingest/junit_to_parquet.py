"""Convert JUnit XML reports to the Parquet schema used by this prototype.

CI runners (pytest, Jest, Maven Surefire, Go testify, etc.) all emit JUnit XML
with broadly the same structure:

    <testsuites>
      <testsuite name="auth" timestamp="..." ...>
        <testcase classname="auth" name="test_login" time="0.123" />
        <testcase classname="auth" name="test_logout" time="0.045">
          <failure message="..." type="...">stack...</failure>
        </testcase>
        <testcase classname="auth" name="test_2fa" time="0.000">
          <skipped/>
        </testcase>
      </testsuite>
    </testsuites>

This script walks every XML file matching a glob and writes one Parquet file
under <out>/tenant=<id>/date=<yyyy-mm-dd>/runs-<run_id>.parquet, matching the
shape of ``data/generate_test_runs.py`` so the same SQL works against real CI
output.

The tenant, branch, commit_sha and run_id aren't part of JUnit XML — they
come from CI environment variables and must be passed explicitly.

Usage:
    python ingest/junit_to_parquet.py \\
        --glob "test-results/**/*.xml" \\
        --tenant acme --run-id 12345 \\
        --branch main --commit abc1234567ab \\
        --out ./_data
"""

from __future__ import annotations

import argparse
import glob as globlib
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


def classify(testcase: ET.Element) -> str:
    """Map a JUnit <testcase> child element to our status enum."""
    if testcase.find("failure") is not None:
        return "failed"
    if testcase.find("error") is not None:
        return "error"
    if testcase.find("skipped") is not None:
        return "skipped"
    return "passed"


def parse_timestamp(suite: ET.Element, default: datetime) -> datetime:
    """JUnit timestamps are ISO-8601 without tz; fall back to now() if missing."""
    raw = suite.attrib.get("timestamp")
    if not raw:
        return default
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return default
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def iter_testsuites(root: ET.Element):
    """Yield <testsuite> elements. JUnit XML may have a <testsuites> wrapper or not."""
    if root.tag == "testsuite":
        yield root
        return
    yield from root.iter("testsuite")


def rows_from_file(
    path: Path,
    *,
    tenant: str,
    run_id: int,
    branch: str,
    commit_sha: str,
    fallback_ts: datetime,
) -> list[dict]:
    tree = ET.parse(path)
    root = tree.getroot()
    out: list[dict] = []
    for suite in iter_testsuites(root):
        suite_name = suite.attrib.get("name", path.stem)
        started_at = parse_timestamp(suite, fallback_ts)
        for case in suite.iter("testcase"):
            duration_s = float(case.attrib.get("time", "0") or 0)
            out.append(
                {
                    "run_id": run_id,
                    "tenant_id": tenant,
                    "suite": suite_name,
                    "test": case.attrib.get("name", ""),
                    "status": classify(case),
                    "duration_ms": int(duration_s * 1000),
                    "branch": branch,
                    "commit_sha": commit_sha,
                    "started_at": started_at,
                }
            )
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--glob", required=True, help="glob matching JUnit XML files")
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--run-id", type=int, required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--commit", required=True, dest="commit_sha")
    parser.add_argument("--out", type=Path, default=Path("./_data"))
    args = parser.parse_args()

    files = [Path(p) for p in globlib.glob(args.glob, recursive=True)]
    if not files:
        raise SystemExit(f"no files matched {args.glob}")

    fallback_ts = datetime.now(timezone.utc)
    rows: list[dict] = []
    for f in files:
        rows.extend(
            rows_from_file(
                f,
                tenant=args.tenant,
                run_id=args.run_id,
                branch=args.branch,
                commit_sha=args.commit_sha,
                fallback_ts=fallback_ts,
            )
        )
    if not rows:
        raise SystemExit(f"matched {len(files)} XML file(s) but no <testcase> elements")

    day = min(r["started_at"] for r in rows).date()
    partition = args.out / f"tenant={args.tenant}" / f"date={day.isoformat()}"
    partition.mkdir(parents=True, exist_ok=True)
    target = partition / f"runs-{args.run_id}.parquet"
    pq.write_table(pa.Table.from_pylist(rows), target, compression="zstd")
    print(f"wrote {len(rows)} rows from {len(files)} file(s) -> {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
