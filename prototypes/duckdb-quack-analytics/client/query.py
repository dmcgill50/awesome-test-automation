"""Run a SQL file against the Quack server and print the result as a table.

Usage:
    python client/query.py sql/queries/flaky_tests.sql
    python client/query.py sql/queries/per_suite_health.sql --param tenant=acme

The Quack remote protocol is exposed through DuckDB's normal connect() call by
giving it a quack:// URL, so this client doubles as a sanity check that the
server is reachable.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import duckdb


def parse_params(raw: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in raw:
        if "=" not in item:
            raise SystemExit(f"--param expects key=value, got: {item}")
        k, v = item.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sql_file", type=Path)
    parser.add_argument(
        "--url",
        default=os.environ.get("QUACK_URL", "quack://quack:quackquack@127.0.0.1:4214/warehouse"),
        help="quack:// connection URL",
    )
    parser.add_argument("--param", action="append", default=[], help="key=value bind parameter")
    args = parser.parse_args()

    sql = args.sql_file.read_text()
    params = parse_params(args.param)

    with duckdb.connect(args.url) as con:
        result = con.execute(sql, params).fetchdf() if params else con.execute(sql).fetchdf()

    if result.empty:
        print("(no rows)")
        return 0

    # Avoid pandas truncating wide tables in the terminal.
    import pandas as pd

    with pd.option_context("display.max_rows", 100, "display.max_columns", None, "display.width", 200):
        print(result.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
