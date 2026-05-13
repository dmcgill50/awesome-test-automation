-- Flaky tests: same (tenant, commit_sha, test) seen both passing and failing.
-- We rank by the number of distinct commits on which the test flipped state
-- over the last 14 days, which is a better signal than raw failure count.

WITH window_runs AS (
    SELECT *
    FROM test_runs
    WHERE started_at >= now() - INTERVAL 14 DAY
),
per_commit AS (
    SELECT
        tenant_id,
        suite,
        test,
        commit_sha,
        count(DISTINCT status) FILTER (WHERE status IN ('passed', 'failed')) AS distinct_statuses
    FROM window_runs
    GROUP BY 1, 2, 3, 4
)
SELECT
    tenant_id,
    suite,
    test,
    count(*) FILTER (WHERE distinct_statuses = 2) AS flaky_commits,
    count(*)                                      AS total_commits
FROM per_commit
GROUP BY 1, 2, 3
HAVING flaky_commits > 0
ORDER BY flaky_commits DESC, total_commits DESC
LIMIT 25;
