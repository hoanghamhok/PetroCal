#!/usr/bin/env bash
# Giết job streaming khi đang chạy, bật lại, rồi so từng ô kết quả với cách tính batch.
#   bash spark/crash_test.sh files
#   bash spark/crash_test.sh kafka
set -euo pipefail
cd "$(dirname "$0")/.."
source=${1:?Chọn files hoặc kafka}
job=petrocal-stream

run() { docker compose run --rm --no-deps "$@" 2>&1; }
batches() { docker logs "$job" 2>&1 | grep -c '^BATCH' || true; }

docker rm -f "$job" > /dev/null 2>&1 || true
docker compose exec -T warehouse psql -q -U warehouse -c 'TRUNCATE raw.trip_window'
rm -rf data/stream
if [ "$source" = kafka ]; then
  # Kafka không có volume nên tạo lại container là có topic trống.
  docker compose --profile kafka rm -sf kafka
  docker compose --profile kafka up -d --wait kafka
fi

echo "== Phát lại dữ liệu và chạy job"
run spark spark/replay.py --to "$source" --pause 0.2 > data/replay.log &
replay=$!
# Kafka chỉ có topic sau khi producer tạo.
if [ "$source" = kafka ]; then
  until docker compose exec -T kafka /opt/kafka/bin/kafka-topics.sh \
    --bootstrap-server localhost:9092 --list 2> /dev/null | grep -q '^trips$'; do
    kill -0 "$replay" 2> /dev/null || { cat data/replay.log; exit 1; }
    sleep 1
  done
fi
docker compose run -d --no-deps --name "$job" spark spark/stream.py --source "$source" > /dev/null

until [ "$(batches)" -ge 4 ]; do
  [ "$(docker inspect -f '{{.State.Running}}' "$job")" = true ] || { docker logs "$job"; exit 1; }
  sleep 1
done
docker kill "$job" > /dev/null
echo "== Đã giết job sau $(batches) batch"
docker rm "$job" > /dev/null
wait "$replay"
grep KET_QUA data/replay.log

echo "== Bật lại job, xử lý nốt phần còn lại"
run spark spark/stream.py --source "$source" --drain | grep '^BATCH' | tail -1

echo "== So với cách tính batch"
run spark spark/compare.py | grep KET_QUA
