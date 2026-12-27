"""Huấn luyện lại mô hình dự đoán thời gian chuyến đi, mỗi tháng một lần.

has_new_month   Dừng ở đây nếu mô hình đang dùng đã được thi trên tháng mới nhất.
                Chạy tay với {"force": true} để bỏ qua bước này.
drift_report    So dữ liệu mới với dữ liệu mô hình đã học, ghi vào data/reports.
train           Học lại trên ba tháng mới nhất. Chỉ thay mô hình đang dùng khi mô hình mới tốt hơn.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task

from pipelines.alerts import notify_failure

DATA = Path("/opt/petrocal/data")
PYTHON = "cd /opt/petrocal && /home/airflow/ml/bin/python"


@dag(
    schedule="@monthly",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    max_active_runs=1,
    # Học lại rất tốn CPU, còn lỗi dữ liệu thì chạy lại cũng không hết, nên không retry.
    default_args={
        "retries": 0,
        "execution_timeout": timedelta(hours=1),
        "on_failure_callback": notify_failure,
    },
    params={"force": False},
    tags=["petrocal"],
    doc_md=__doc__,
)
def retrain_duration():
    @task.short_circuit
    def has_new_month(params: dict | None = None) -> bool:
        current = DATA / "models" / "current"
        if params["force"] or not current.exists():
            return True
        info = DATA / "models" / current.read_text("utf-8").strip() / "info.json"
        newest = max(path.name for path in (DATA / "lake" / "trips").glob("month=*"))
        return newest.removeprefix("month=") > json.loads(info.read_text("utf-8"))["test"]

    drift = BashOperator(task_id="drift_report", bash_command=f"{PYTHON} -m ml.drift")
    train = BashOperator(task_id="train", bash_command=f"{PYTHON} -m ml.train")
    has_new_month() >> drift >> train


retrain_duration()
