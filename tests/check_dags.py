"""Chạy trong image Airflow (xem CI): báo lỗi nếu một DAG không import được."""

from airflow.dag_processing.dagbag import DagBag

bag = DagBag("/opt/airflow/dags")
assert not bag.import_errors, bag.import_errors
tasks = {name: [t.task_id for t in dag.topological_sort()] for name, dag in bag.dags.items()}
assert tasks["fuel_prices"] == ["fetch", "load", "dbt_build"], tasks
assert tasks["fuel_prices_backfill"] == ["load_all", "dbt_build"], tasks
assert tasks["retrain_duration"] == ["has_new_month", "drift_report", "train"], tasks
print("DAG hợp lệ:", ", ".join(sorted(tasks)))
