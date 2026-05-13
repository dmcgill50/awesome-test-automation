-- Initialise a DuckDB+Quack server that serves test-run analytics from
-- s3://test-runs/tenant=<id>/date=<yyyy-mm-dd>/*.parquet.
--
-- This script is loaded by the Quack server's entrypoint on startup. It is
-- idempotent: re-running it after a config change is safe.

INSTALL httpfs;
LOAD httpfs;

-- One S3-compatible secret. In production each tenant gets its own; here we
-- point at the in-cluster MinIO endpoint that the docker-compose stack
-- provisions.
CREATE OR REPLACE SECRET object_store (
    TYPE s3,
    KEY_ID 'quack',
    SECRET 'quackquack',
    ENDPOINT 'minio:9000',
    URL_STYLE 'path',
    USE_SSL false,
    REGION 'us-east-1'
);

-- Hive-partitioned view across every tenant's Parquet. The tenant_id and
-- run_date columns are auto-extracted from the path layout.
CREATE OR REPLACE VIEW test_runs AS
SELECT *
FROM read_parquet(
    's3://test-runs/tenant=*/date=*/*.parquet',
    hive_partitioning = true,
    union_by_name = true
);

-- Convenience: one row per (run_id, tenant) with aggregate run health.
CREATE OR REPLACE VIEW run_summary AS
SELECT
    run_id,
    tenant_id,
    any_value(branch)                                     AS branch,
    any_value(commit_sha)                                 AS commit_sha,
    min(started_at)                                       AS started_at,
    count(*)                                              AS total_tests,
    count(*) FILTER (WHERE status = 'passed')             AS passed,
    count(*) FILTER (WHERE status = 'failed')             AS failed,
    count(*) FILTER (WHERE status = 'skipped')            AS skipped,
    count(*) FILTER (WHERE status = 'error')              AS errored,
    sum(duration_ms)                                      AS total_duration_ms
FROM test_runs
GROUP BY run_id, tenant_id;
