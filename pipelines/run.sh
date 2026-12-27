#!/usr/bin/env bash
# Chạy toàn bộ phần thu thập: tải giá, rồi nạp giá và danh mục xe.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONUTF8=1

python=.venv/bin/python
[ -x "$python" ] || python=.venv/Scripts/python.exe

"$python" -m pipelines.fetch
"$python" -m pipelines.load
