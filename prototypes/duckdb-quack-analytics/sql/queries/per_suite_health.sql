-- Per-suite health snapshot for a single tenant. Parameterised so the client
-- can substitute :tenant when running it.

SELECT
    suite,
    count(DISTINCT run_id)                                                AS runs,
    count(*)                                                              AS executions,
    count(*) FILTER (WHERE status = 'passed') * 1.0 / nullif(count(*), 0) AS pass_rate,
    cast(quantile_cont(duration_ms, 0.50) AS INTEGER)                     AS median_ms,
    cast(quantile_cont(duration_ms, 0.95) AS INTEGER)                     AS p95_ms
FROM test_runs
WHERE tenant_id = $tenant
  AND started_at >= now() - INTERVAL 14 DAY
GROUP BY suite
ORDER BY pass_rate ASC, suite;
