"""Giá xăng dầu hằng ngày.

fuel_prices           Mỗi ngày: tải trang, nạp file vừa tải, dbt build. Dữ liệu sai thì dbt test
                      dừng DAG và gửi cảnh báo.
fuel_prices_backfill  Chạy tay: đọc lại mọi HTML đã lưu, dùng sau khi sửa parser. Trang nguồn chỉ
                      hiện giá mới nhất nên không thể tải lại giá cũ.
"""

from datetime import datetime, timedelta
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task
from airflow.timetables.trigger import CronTriggerTimetable

from pipelines.alerts import notify_failure

DBT = "/home/airflow/dbt/bin/dbt --no-use-colors build"

DEFAULT_ARGS = {
    # Trang nguồn chập chờn thì chờ 2, 4 rồi 8 phút. Retry an toàn vì nạp lại không sinh dòng trùng.
    "retries": 3,
    "retry_delay": timedelta(minutes=2),
    "retry_exponential_backoff": True,
    "execution_timeout": timedelta(minutes=10),
    "on_failure_callback": notify_failure,
}


def load_files(paths: list[Path] | None = None) -> int:
    from pipelines.config import RAW, connect
    from pipelines.load import load_prices, prepare

    with connect() as conn:
        prepare(conn)
        return load_prices(conn, paths or sorted(RAW.glob("webgia/*/*.html")))


# Petrolimex thường đổi giá lúc 15 giờ, nên chạy sau đó một tiếng.
@dag(
    schedule=CronTriggerTimetable("0 16 * * *", timezone="Asia/Ho_Chi_Minh"),
    start_date=datetime(2026, 12, 28),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["petrocal"],
    doc_md=__doc__,
)
def fuel_prices():
    @task
    def fetch() -> str:
        from pipelines.fetch import fetch

        return str(fetch())

    @task
    def load(path: str) -> int:
        return load_files([Path(path)])

    # Lỗi dữ liệu không tự hết khi chạy lại, nên không retry.
    load(fetch()) >> BashOperator(task_id="dbt_build", bash_command=DBT, retries=0)


@dag(
    schedule=None,
    start_date=datetime(2026, 12, 28),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS | {"retries": 0},
    tags=["petrocal"],
    doc_md=__doc__,
)
def fuel_prices_backfill():
    @task
    def load_all() -> int:
        return load_files()

    load_all() >> BashOperator(task_id="dbt_build", bash_command=DBT)


fuel_prices()
fuel_prices_backfill()
