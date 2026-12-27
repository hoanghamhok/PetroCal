-- Vùng raw: giữ đúng những gì đã thu thập. dbt làm sạch và dựng bảng phân tích từ đây.
CREATE TABLE IF NOT EXISTS raw.fuel_price (
  snapshot_id text,                    -- đường dẫn file HTML gốc
  product     text,
  zone        smallint,
  day         date NOT NULL,           -- ngày giá có hiệu lực
  price       int NOT NULL,            -- đồng/lít
  fetched_at  timestamptz NOT NULL,
  PRIMARY KEY (snapshot_id, product, zone)
);

CREATE TABLE IF NOT EXISTS raw.vehicle (
  id       text PRIMARY KEY,
  kind     text NOT NULL,
  brand    text NOT NULL,
  model    text NOT NULL,
  version  text,
  year     int,
  cc       real,
  tank     real,
  fuel     text NOT NULL,
  combined real,                       -- lít/100 km
  urban    real,
  extra    real,
  source   text NOT NULL,
  checked  date NOT NULL
);
