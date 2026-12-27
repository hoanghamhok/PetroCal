#!/bin/bash
# Chép bảng marts và tài liệu của trợ lý sang một PostgreSQL trên mạng để API ở đó đọc.
#   PUBLISH_URL=postgresql://... bash warehouse/publish.sh
# Mỗi lần chạy thay toàn bộ trong một transaction. Lỗi giữa chừng thì bản cũ vẫn còn nguyên.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${PUBLISH_URL:?Đặt PUBLISH_URL là địa chỉ database đích}"
export PUBLISH_URL

# Chạy trong container vì ở đó có sẵn pg_dump, psql và MART_READER_PASSWORD.
docker compose exec -T -e PUBLISH_URL warehouse bash -euo pipefail -s <<'EOF_CONTAINER'
{
  echo 'SET client_min_messages = warning;'
  echo 'CREATE EXTENSION IF NOT EXISTS vector;'
  echo 'DROP SCHEMA IF EXISTS marts, rag CASCADE;'
  pg_dump -U warehouse -d warehouse -n marts -n rag --no-owner --no-privileges
  cat <<'SQL'
SELECT 'CREATE ROLE mart_reader LOGIN'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'mart_reader') \gexec
ALTER ROLE mart_reader PASSWORD :'password';
GRANT USAGE ON SCHEMA marts, rag TO mart_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA marts, rag TO mart_reader;
SQL
} | psql "$PUBLISH_URL" -v password="$MART_READER_PASSWORD" -v ON_ERROR_STOP=1 --single-transaction -qAt >/dev/null
psql "$PUBLISH_URL" -At -c "SELECT count(*) || ' xe, ' || (SELECT count(*) FROM rag.chunk) || ' đoạn tài liệu, giá ngày ' || (SELECT max(day) FROM marts.fact_fuel_price) FROM marts.dim_vehicle"
EOF_CONTAINER
