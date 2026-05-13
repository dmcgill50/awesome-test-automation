#!/bin/sh
# Boot a DuckDB+Quack server.
#
# Args: $1 = path to init.sql to load before serving.

set -eu

INIT_SQL="${1:-/sql/init.sql}"

exec duckdb /var/lib/duckdb/warehouse.db \
    -c ".read ${INIT_SQL}" \
    -c "CALL quack_serve(host => '0.0.0.0', port => 4214);"
