-- p95 duration per test in the last 7 days, only for tests that actually
-- passed (so we don't reward fast-failing tests).

SELECT
    tenant_id,
    suite,
    test,
    count(*)                                          AS sample_size,
    cast(quantile_cont(duration_ms, 0.50) AS INTEGER) AS p50_ms,
    cast(quantile_cont(duration_ms, 0.95) AS INTEGER) AS p95_ms,
    max(duration_ms)                                  AS max_ms
FROM test_runs
WHERE status = 'passed'
  AND started_at >= now() - INTERVAL 7 DAY
GROUP BY 1, 2, 3
HAVING count(*) >= 10
ORDER BY p95_ms DESC
LIMIT 25;
