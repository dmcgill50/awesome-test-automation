# DuckDB + Quack: test-automation analytics prototype

A minimal, self-contained reference that shows how to do **per-tenant analytics
over test-automation results** with [DuckDB] and the [Quack remote protocol],
backed by object storage (here MinIO, standing in for Cloudflare R2 or S3).

The use case is generic enough to map to a real CI pipeline: every test run
produces a JUnit-style record (suite, test, status, duration, branch, commit,
run id, tenant). Records land in object storage as Parquet, partitioned per
tenant, and a Quack server exposes a SQL endpoint over them.

```
[ CI runners ]                                 [ analyst / dashboard ]
      │  upload run.parquet                              ▲ quack://
      ▼                                                  │
[ object store (MinIO/R2) ]  ◀───── attach ─────▶ [ DuckDB + Quack server ]
   tenant_id/year/month/*.parquet
```

## Layout

| Path                            | What it is                                          |
| ------------------------------- | --------------------------------------------------- |
| `data/generate_test_runs.py`    | Synthesizes per-tenant JUnit-style Parquet files.   |
| `ingest/junit_to_parquet.py`    | Converts real JUnit XML reports into the same schema. |
| `examples/junit-pytest.xml`     | A fixture the ingester (and CI) chew on.            |
| `sql/init.sql`                  | Creates the S3/R2 secret and the `test_runs` view.  |
| `sql/queries/*.sql`             | Example analytics (flakiness, slowest, trends).     |
| `docker/docker-compose.yml`     | MinIO + a DuckDB+Quack server + an init job.        |
| `docker/Dockerfile.quack`       | Builds the DuckDB image with the Quack extension.   |
| `client/query.py`               | Connects via `quack://` and runs a query.           |
| `Makefile`                      | `make demo` runs the whole flow end-to-end.         |

## Quick start

```bash
cd prototypes/duckdb-quack-analytics
make demo                # generate data, bring up the stack, run sample queries
make queries             # re-run the analytics queries against the live server
make down                # tear everything down
```

If you don't have Docker, you can run the analytics directly against local
Parquet without Quack:

```bash
python data/generate_test_runs.py --out ./_data --tenants acme,globex --days 30
duckdb -c "$(cat sql/init.local.sql sql/queries/flaky_tests.sql)"
```

## Ingesting real JUnit XML

`ingest/junit_to_parquet.py` turns a directory of JUnit XML reports (pytest,
Jest, Maven Surefire, Go testify, etc.) into the same Parquet schema as the
synthetic generator. The tenant, run id, branch, and commit_sha aren't in
JUnit XML — pass them from the CI environment:

```bash
python ingest/junit_to_parquet.py \
    --glob "test-results/**/*.xml" \
    --tenant acme \
    --run-id "$GITHUB_RUN_ID" \
    --branch "$GITHUB_REF_NAME" \
    --commit "$GITHUB_SHA" \
    --out ./_data
```

The output lands under `./_data/tenant=<id>/date=<yyyy-mm-dd>/runs-<run_id>.parquet`,
so the existing `test_runs` view picks it up with no SQL changes.

## CI

`.github/workflows/duckdb-quack-prototype.yml` runs on every PR that touches
this folder: it regenerates a small dataset, ingests the fixture in
`examples/`, runs every SQL query, and asserts the panels return rows.
That catches the kind of generator/query drift we shipped in #2.

## What each query shows

- **flaky_tests.sql** — tests that pass and fail on the same commit; ranked by
  flip count over the last N days.
- **pass_rate_trend.sql** — daily pass rate per suite over the window, useful
  for trend dashboards.
- **slowest_tests.sql** — p95 duration per test, scoped to the latest week.
- **per_suite_health.sql** — pass rate, run count and median duration grouped
  by suite, scoped to one tenant.

## Tenant isolation

The prototype uses **path-prefix isolation** inside one bucket
(`s3://test-runs/tenant=<id>/...`) and one Quack process serving all tenants.
For stronger isolation in production, run one Quack container per tenant and
give each its own bucket credentials — see the architecture notes at the top
of `docker/docker-compose.yml`.

## Why DuckDB + Quack here?

Test-run analytics is **read-mostly, columnar, and bursty** — exactly DuckDB's
sweet spot. Quack turns a local DuckDB into a remote endpoint so dashboards
and ad-hoc CLIs can hit the same warehouse without each client re-downloading
Parquet. Combined with cheap object storage, you get an analytics tier that
costs ~nothing at rest and scales horizontally by adding more Quack workers.

[DuckDB]: https://duckdb.org
[Quack remote protocol]: https://duckdb.org/quack/
