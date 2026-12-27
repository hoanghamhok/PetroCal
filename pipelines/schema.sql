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

-- Kết quả của job streaming: chuyến taxi mỗi 15 phút theo khu vực đón.
CREATE TABLE IF NOT EXISTS raw.trip_window (
  window_start timestamp,
  pickup_zone  int,
  trips        int NOT NULL,
  revenue      numeric(12, 2) NOT NULL,
  PRIMARY KEY (window_start, pickup_zone)
);

-- Một tháng chuyến taxi, dùng để đo hiệu quả của index (warehouse/tuning.py).
CREATE TABLE IF NOT EXISTS raw.trip (
  pickup_at      timestamp NOT NULL,
  dropoff_at     timestamp NOT NULL,
  pickup_zone    int NOT NULL,
  dropoff_zone   int NOT NULL,
  passengers     int,
  distance_miles real NOT NULL,
  total_amount   real NOT NULL,
  minutes        real NOT NULL
);
