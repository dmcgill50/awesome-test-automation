-- Daily pass rate per (tenant, suite) over the last 30 days. Feed this
-- straight into a line chart.

SELECT
    tenant_id,
    suite,
    date_trunc('day', started_at)                                       AS day,
    count(*)                                                            AS executions,
    count(*) FILTER (WHERE status = 'passed') * 1.0 / nullif(count(*), 0) AS pass_rate
FROM test_runs
WHERE started_at >= now() - INTERVAL 30 DAY
GROUP BY 1, 2, 3
ORDER BY tenant_id, suite, day;
