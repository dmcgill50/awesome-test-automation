# Demo flow for the DuckDB + Quack analytics prototype.
#
# `make demo` is the one-shot entry point: it generates synthetic Parquet,
# brings up MinIO + the Quack server, and runs the four example queries.

PYTHON ?= python3
COMPOSE ?= docker compose -f docker/docker-compose.yml
DATA_DIR := _data
TENANTS ?= acme,globex
DAYS ?= 30

.PHONY: demo data ingest up down queries clean local

demo: data up queries

data:
	$(PYTHON) data/generate_test_runs.py --out $(DATA_DIR) --tenants $(TENANTS) --days $(DAYS)

# Convert the bundled JUnit fixture into Parquet under $(DATA_DIR). Useful for
# smoke-testing ingest/junit_to_parquet.py without a real CI run.
ingest:
	$(PYTHON) ingest/junit_to_parquet.py \
	    --glob "examples/*.xml" \
	    --tenant acme --run-id 999000001 \
	    --branch main --commit deadbeefcafe \
	    --out $(DATA_DIR)

up:
	$(COMPOSE) up -d --build
	@echo "waiting for quack on 127.0.0.1:4214..."
	@until curl -fsS http://127.0.0.1:4214/health >/dev/null 2>&1; do sleep 1; done
	@echo "quack is ready"

queries:
	@for q in sql/queries/*.sql; do \
		echo "" ; echo "==> $$q" ; \
		if grep -q '$$tenant' "$$q"; then \
			$(PYTHON) client/query.py "$$q" --param tenant=acme ; \
		else \
			$(PYTHON) client/query.py "$$q" ; \
		fi ; \
	done

down:
	$(COMPOSE) down -v

clean: down
	rm -rf $(DATA_DIR)

# Run the queries against local Parquet without Quack/MinIO. Handy for fast
# iteration on the SQL.
local: data
	@for q in sql/queries/*.sql; do \
		echo "" ; echo "==> $$q (local)" ; \
		duckdb -c ".read sql/init.local.sql" -c ".read $$q" ; \
	done
