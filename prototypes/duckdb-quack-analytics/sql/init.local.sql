-- Variant of init.sql for running queries against a local _data/ directory
-- (no MinIO, no Quack). Useful for quick iteration on the SQL.

CREATE OR REPLACE VIEW test_runs AS
SELECT *
FROM read_parquet(
    './_data/tenant=*/date=*/*.parquet',
    hive_partitioning = true,
    union_by_name = true
);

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
