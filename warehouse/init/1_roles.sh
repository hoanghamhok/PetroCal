#!/bin/bash
# Chạy một lần khi tạo kho dữ liệu. Mỗi role chỉ có quyền cho đúng việc của nó, xem 2_schemas.sql.
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v raw_writer="$RAW_WRITER_PASSWORD" \
  -v dbt_runner="$DBT_RUNNER_PASSWORD" \
  -v mart_reader="$MART_READER_PASSWORD" <<'SQL'
CREATE ROLE raw_writer  LOGIN PASSWORD :'raw_writer';
CREATE ROLE dbt_runner  LOGIN PASSWORD :'dbt_runner';
CREATE ROLE mart_reader LOGIN PASSWORD :'mart_reader';
CREATE DATABASE airflow;
SQL
